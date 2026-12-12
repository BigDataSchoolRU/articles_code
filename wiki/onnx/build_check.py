# Пины: onnx==1.23.2, Python 3.12. Происхождение: код написан по API onnx.helper/onnx.checker, результат фиксируется прогоном selfcheck.sh, не документацией
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

# Веса линейного слоя Y = X @ W + B храним как initializer внутри графа
W = np.arange(6, dtype=np.float32).reshape(3, 2)
B = np.array([0.5, -0.5], dtype=np.float32)

# Узлы графа: два оператора стандартного домена
matmul = helper.make_node("MatMul", ["X", "W"], ["XW"], name="matmul")
add = helper.make_node("Add", ["XW", "B"], ["Y"], name="add")

graph = helper.make_graph(
    [matmul, add],
    "linear",
    inputs=[helper.make_tensor_value_info("X", TensorProto.FLOAT, [None, 3])],
    outputs=[helper.make_tensor_value_info("Y", TensorProto.FLOAT, [None, 2])],
    initializer=[numpy_helper.from_array(W, "W"), numpy_helper.from_array(B, "B")],
)

# make_model проставляет ir_version и opset_import текущей версии библиотеки
model = helper.make_model(graph, producer_name="bigdataschool-demo")

# checker проверяет структуру: типы, имена, допустимость операторов в opset
onnx.checker.check_model(model)
print("checker: OK")
print("ir_version:", model.ir_version)
for op in model.opset_import:
    print("opset_import: domain=%r version=%d" % (op.domain, op.version))
print("nodes:", [n.op_type for n in model.graph.node])
print("initializers:", [t.name for t in model.graph.initializer])
print("serialized bytes:", len(model.SerializeToString()))
