# Пины: onnx==1.23.2, onnxruntime==1.23.2, Python 3.12. Происхождение: код по API onnx.save_model(save_as_external_data=True); ограничение ORT 1.23.2 на IR <= 11 установлено прогоном selfcheck.sh
import os
import tempfile

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

# onnx 1.23.2 по умолчанию пишет IR 14, ORT 1.23.2 читает IR не выше 11:
# фиксируем формат явно (IR 10, opset 21), иначе сессия не создастся
IR_VERSION = 10
OPSET = 21

# Матрица побольше, чтобы разница в размерах файлов была заметна
W = np.random.default_rng(0).standard_normal((512, 256)).astype(np.float32)
B = np.zeros(256, dtype=np.float32)

graph = helper.make_graph(
    [helper.make_node("MatMul", ["X", "W"], ["XW"]), helper.make_node("Add", ["XW", "B"], ["Y"])],
    "linear_big",
    inputs=[helper.make_tensor_value_info("X", TensorProto.FLOAT, [None, 512])],
    outputs=[helper.make_tensor_value_info("Y", TensorProto.FLOAT, [None, 256])],
    initializer=[numpy_helper.from_array(W, "W"), numpy_helper.from_array(B, "B")],
)
model = helper.make_model(
    graph,
    opset_imports=[helper.make_opsetid("", OPSET)],
    ir_version=IR_VERSION,
)

out = tempfile.mkdtemp(prefix="onnx_ext_")
path = os.path.join(out, "linear.onnx")

# Веса уходят в отдельный файл, в protobuf остаются ссылки location/offset/length
onnx.save_model(
    model,
    path,
    save_as_external_data=True,
    all_tensors_to_one_file=True,
    location="linear.onnx.data",
    size_threshold=1024,
)

for name in sorted(os.listdir(out)):
    print("file:", name, os.path.getsize(os.path.join(out, name)), "bytes")

# Загрузка без подтягивания весов: видно, как тензор ссылается на внешний файл
light = onnx.load(path, load_external_data=False)
print("ir_version:", light.ir_version)
for t in light.graph.initializer:
    print("tensor", t.name, "data_location=", t.data_location, {e.key: e.value for e in t.external_data})

# checker по пути умеет читать внешние данные из той же директории
onnx.checker.check_model(path)
print("checker by path: OK")

# ORT ищет внешний файл относительно каталога .onnx
sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
x = np.ones((1, 512), dtype=np.float32)
(y,) = sess.run(None, {"X": x})
print("match numpy:", bool(np.allclose(y, x @ W + B, atol=1e-4)))
assert np.allclose(y, x @ W + B, atol=1e-4)
