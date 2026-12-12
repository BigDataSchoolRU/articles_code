# Пины: onnx==1.23.2, onnxruntime==1.23.2, Python 3.12. Происхождение: код по API onnxruntime.InferenceSession; то, что ORT 1.23.2 отвергает IR 14 (максимум 11), установлено прогоном selfcheck.sh, а не документацией
import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

# onnx 1.23.2 по умолчанию пишет ir_version=14 и opset 28 (видно в прогоне build_check.py),
# а ORT 1.23.2 принимает IR не выше 11. Поэтому версии формата фиксируем явно и с запасом:
# IR 10 и opset 21 — пара, которую ORT 1.23.x читает (проверяется этим же прогоном)
IR_VERSION = 10
OPSET = 21

W = np.arange(6, dtype=np.float32).reshape(3, 2)
B = np.array([0.5, -0.5], dtype=np.float32)

graph = helper.make_graph(
    [helper.make_node("MatMul", ["X", "W"], ["XW"]), helper.make_node("Add", ["XW", "B"], ["Y"])],
    "linear",
    inputs=[helper.make_tensor_value_info("X", TensorProto.FLOAT, [None, 3])],
    outputs=[helper.make_tensor_value_info("Y", TensorProto.FLOAT, [None, 2])],
    initializer=[numpy_helper.from_array(W, "W"), numpy_helper.from_array(B, "B")],
)
# Явный opset_imports и ir_version вместо значений по умолчанию библиотеки
model = helper.make_model(
    graph,
    opset_imports=[helper.make_opsetid("", OPSET)],
    ir_version=IR_VERSION,
)
onnx.checker.check_model(model)
print("model ir_version:", model.ir_version, "opset:", model.opset_import[0].version)

print("onnxruntime:", ort.__version__, "providers:", ort.get_available_providers())

# ONNX Runtime отдельный движок: получает байты protobuf и строит свой план исполнения
sess = ort.InferenceSession(model.SerializeToString(), providers=["CPUExecutionProvider"])

x = np.array([[1, 2, 3], [0, 0, 1]], dtype=np.float32)
(y,) = sess.run(["Y"], {"X": x})
print("Y from ORT:\n", y)

# Сверяем с тем же вычислением в numpy
expected = x @ W + B
print("match numpy:", bool(np.allclose(y, expected)))
assert np.allclose(y, expected)
