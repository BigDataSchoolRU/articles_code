# torch 2.13.0, onnx 1.23.2, onnxscript 0.7.2, Python 3.12.13, прогнано на стенде 2026-12-12
"""Обучаем маленький классификатор PyTorch, экспортируем его в ONNX и разбираем граф файла."""
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "classifier.onnx"
REFERENCE_PATH = HERE / "reference.npz"

torch.manual_seed(42)
rng = np.random.default_rng(42)


class Classifier(nn.Module):
    """MLP на 8 признаков и 3 класса, на выходе вероятности."""

    def __init__(self) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(8, 64), nn.ReLU(),
            nn.Linear(64, 64), nn.ReLU(),
            nn.Linear(64, 3),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.softmax(self.net(x), dim=-1)


# 1. Синтетический датасет: класс зависит от суммы первых признаков
X = rng.normal(size=(3000, 8)).astype(np.float32)
y = np.digitize(X[:, :3].sum(axis=1), bins=[-1.0, 1.0])
X_t, y_t = torch.from_numpy(X), torch.from_numpy(y)

# 2. Короткое обучение, чтобы веса были осмысленными, а не случайными
model = Classifier()
opt = torch.optim.Adam(model.parameters(), lr=1e-2)
loss_fn = nn.NLLLoss()
for epoch in range(150):
    opt.zero_grad()
    loss = loss_fn(torch.log(model(X_t) + 1e-9), y_t)
    loss.backward()
    opt.step()
model.eval()
with torch.inference_mode():
    acc = (model(X_t).argmax(dim=1) == y_t).float().mean().item()
print(f"обучение: loss={loss.item():.4f}, accuracy на train={acc:.3f}")

# 3. Экспорт через TorchDynamo-экспортёр, ось batch объявлена динамической
example = (X_t[:4],)
batch = torch.export.Dim("batch", min=1, max=100_000)
onnx_program = torch.onnx.export(
    model,
    example,
    dynamo=True,
    input_names=["features"],
    output_names=["probs"],
    dynamic_shapes={"x": {0: batch}},
)
onnx_program.save(str(MODEL_PATH))
print(f"экспорт: {MODEL_PATH.name}, {MODEL_PATH.stat().st_size} байт")

# 4. Проверка файла по спецификации ONNX
proto = onnx.load(str(MODEL_PATH))
onnx.checker.check_model(proto, full_check=True)
print("onnx.checker: модель валидна")

# 5. Что лежит внутри: версия IR, opset, входы, выходы, операторы, веса
print(f"ir_version={proto.ir_version}, producer={proto.producer_name} {proto.producer_version}")
print("opset_import:", [(o.domain or "ai.onnx", o.version) for o in proto.opset_import])


def describe(value_info) -> str:
    dims = [d.dim_param or d.dim_value for d in value_info.type.tensor_type.shape.dim]
    elem = onnx.TensorProto.DataType.Name(value_info.type.tensor_type.elem_type)
    return f"{value_info.name} {elem} {dims}"


print("входы:", [describe(v) for v in proto.graph.input])
print("выходы:", [describe(v) for v in proto.graph.output])
ops = Counter(node.op_type for node in proto.graph.node)
print(f"узлов в графе: {len(proto.graph.node)}, типы: {dict(ops)}")
n_params = sum(int(np.prod(t.dims)) for t in proto.graph.initializer)
print(f"initializers (веса): {len(proto.graph.initializer)} тензоров, {n_params} чисел")

# 6. Эталон для сверки в рантайме: вход и ответ PyTorch
X_ref = rng.normal(size=(1000, 8)).astype(np.float32)
with torch.inference_mode():
    probs_ref = model(torch.from_numpy(X_ref)).numpy()
np.savez(REFERENCE_PATH, x=X_ref, probs=probs_ref)
torch.save(model.state_dict(), HERE / "classifier.pt")
print(f"эталон: {REFERENCE_PATH.name}, вход {X_ref.shape}, выход {probs_ref.shape}")
