# RUNBOOK. ONNX, экспорт модели PyTorch и инференс в ONNX Runtime

Код к статье https://bigdataschool.ru/wiki/onnx/

## Окружение

- Python 3.12 (проверено на 3.12.13), macOS arm64 или Linux x86_64, только CPU.
- Пакеты с пинами из `requirements.txt`: torch 2.13.0, onnx 1.23.2, onnxscript 0.7.2, onnxruntime 1.28.0, numpy 2.5.2.
- Docker, GPU и внешние сервисы не нужны. Интернет нужен только для `pip install`.

## Шаг 1. Виртуальное окружение и зависимости

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -c "import torch, onnx, onnxruntime; print(torch.__version__, onnx.__version__, onnxruntime.__version__)"
```

Ожидаемо: `2.13.0 1.23.2 1.28.0`. Пакет `onnxscript` обязателен: без него `torch.onnx.export(..., dynamo=True)` падает на импорте.

## Шаг 2. Обучение и экспорт в ONNX

```bash
python export_to_onnx.py
```

Что должно быть в выводе:

- `onnx.checker: модель валидна`;
- `opset_import: [('ai.onnx', 20)]`;
- `входы: ["features FLOAT ['batch', 8]"]`, то есть ось batch динамическая;
- `узлов в графе: 6, типы: {'Gemm': 3, 'Relu': 2, 'Softmax': 1}`.

Рядом появятся `classifier.onnx`, `classifier.pt` и `reference.npz` (эталонный вход и ответ PyTorch). Строки `W... torchvision is not installed` это предупреждение экспортёра, на демо не влияет.

## Шаг 3. Инференс в ONNX Runtime

```bash
python onnxruntime_inference.py
```

Что должно быть в выводе:

- `batch=1` и `batch=1000` проходят на одном и том же файле;
- `max |ORT - PyTorch|` порядка 1e-6 и `assert_allclose ... ok`;
- `форма (2, 7): InvalidArgument ... Got invalid dimensions for input: features`;
- `ORT_ENABLE_EXTENDED` и `ORT_ENABLE_ALL`: узлов 4, узлы `FusedGemm` (домен `com.microsoft`) вместо пар Gemm + Relu;
- строка с медианой задержки для PyTorch и ONNX Runtime. Абсолютные числа зависят от процессора.

## Если не так

- `ModuleNotFoundError: No module named 'onnxscript'`. Поставьте `pip install onnxscript==0.7.2`.
- `ImportError` у onnxruntime на старом Linux. Колёса onnxruntime 1.28 собраны под свежий glibc, обновите pip (`pip install -U pip`) и проверьте платформу.
- Предупреждение `Serializing optimized model with Graph Optimization level greater than ORT_ENABLE_EXTENDED`. Это нормально: сохранённый после ORT_ENABLE_ALL граф содержит аппаратно-зависимые узлы и переносить его на другую машину нельзя, переносить надо исходный `classifier.onnx`.
- Расхождение больше 1e-5. Проверьте, что `reference.npz` и `classifier.onnx` созданы одним запуском `export_to_onnx.py`.
