# onnxruntime 1.28.0, onnx 1.23.2, torch 2.13.0, Python 3.12.13, прогнано на стенде 2026-12-12
"""Запускаем classifier.onnx в ONNX Runtime: сверка с PyTorch, оптимизация графа, задержка."""
import statistics
import time
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "classifier.onnx"
ref = np.load(HERE / "reference.npz")
X_ref, probs_ref = ref["x"], ref["probs"]

# 1. Какие Execution Providers собраны в этом колесе onnxruntime
print("onnxruntime", ort.__version__, "providers:", ort.get_available_providers())

# 2. Сессия на CPU: имена и формы берём из самой модели, а не из кода экспорта
session = ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
inp, out = session.get_inputs()[0], session.get_outputs()[0]
print(f"вход {inp.name} {inp.type} {inp.shape}, выход {out.name} {out.type} {out.shape}")

# 3. Динамическая ось batch: один и тот же файл принимает 1 и 1000 строк
for n in (1, 1000):
    probs = session.run([out.name], {inp.name: X_ref[:n]})[0]
    print(f"batch={n}: выход {probs.shape}, сумма вероятностей первой строки {probs[0].sum():.6f}")

# 4. Сверка с PyTorch на тех же 1000 строках
probs_ort = session.run(None, {inp.name: X_ref})[0]
diff = np.abs(probs_ort - probs_ref).max()
same_class = (probs_ort.argmax(1) == probs_ref.argmax(1)).mean()
print(f"max |ORT - PyTorch| = {diff:.2e}, совпадение классов {same_class:.3f}")
print("np.testing.assert_allclose(rtol=1e-4, atol=1e-5):", end=" ")
np.testing.assert_allclose(probs_ort, probs_ref, rtol=1e-4, atol=1e-5)
print("ok")

# 5. Неверная форма входа рантайм отклоняет до вычислений
try:
    session.run(None, {inp.name: X_ref[:2, :7]})
except Exception as exc:  # onnxruntime бросает свой класс ошибки
    print("форма (2, 7):", type(exc).__name__, str(exc).splitlines()[0][:160])

# 6. Оптимизация графа: сохраняем граф после каждого уровня и считаем узлы
for name, level in [
    ("ORT_DISABLE_ALL", ort.GraphOptimizationLevel.ORT_DISABLE_ALL),
    ("ORT_ENABLE_BASIC", ort.GraphOptimizationLevel.ORT_ENABLE_BASIC),
    ("ORT_ENABLE_EXTENDED", ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED),
    ("ORT_ENABLE_ALL", ort.GraphOptimizationLevel.ORT_ENABLE_ALL),
]:
    so = ort.SessionOptions()
    so.graph_optimization_level = level
    so.optimized_model_filepath = str(HERE / f"optimized_{name.lower()}.onnx")
    ort.InferenceSession(str(MODEL_PATH), so, providers=["CPUExecutionProvider"])
    g = onnx.load(so.optimized_model_filepath).graph
    domains = sorted({n.domain or "ai.onnx" for n in g.node})
    print(f"{name}: узлов {len(g.node)}, {dict(Counter(n.op_type for n in g.node))}, домены {domains}")


# 7. Задержка одного запроса (batch=1): PyTorch eager против ONNX Runtime
class Classifier(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(8, 64), nn.ReLU(),
            nn.Linear(64, 64), nn.ReLU(),
            nn.Linear(64, 3),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.softmax(self.net(x), dim=-1)


model = Classifier()
model.load_state_dict(torch.load(HERE / "classifier.pt"))
model.eval()
x1_np = X_ref[:1]
x1_t = torch.from_numpy(x1_np)


def bench(fn, repeats: int = 2000) -> float:
    for _ in range(200):  # прогрев
        fn()
    samples = []
    for _ in range(repeats):
        t = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t)
    return statistics.median(samples) * 1e6  # микросекунды


with torch.inference_mode():
    t_torch = bench(lambda: model(x1_t))
t_ort = bench(lambda: session.run(None, {inp.name: x1_np}))
print(f"медиана batch=1: PyTorch {t_torch:.1f} мкс, ONNX Runtime {t_ort:.1f} мкс, "
      f"ускорение {t_torch / t_ort:.1f}x")
