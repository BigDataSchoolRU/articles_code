# ONNX

Код к Wiki-статье «ONNX»: https://bigdataschool.ru/wiki/onnx/

## Файлы

- `export_to_onnx.py` обучает маленький классификатор PyTorch, экспортирует его в `classifier.onnx` с динамической осью batch, проверяет `onnx.checker` и печатает устройство графа (IR, opset, входы, выходы, операторы, веса).
- `onnxruntime_inference.py` запускает модель в ONNX Runtime на CPU, сверяет ответы с PyTorch, показывает отказ на неверной форме входа, число узлов графа на разных уровнях оптимизации и задержку одного запроса.
- `requirements.txt` пины версий.
- `RUNBOOK.md` пошаговый запуск с ожидаемым выводом.

## Окружение

Python 3.12, torch 2.13.0, onnx 1.23.2, onnxscript 0.7.2, onnxruntime 1.28.0, только CPU.

## Запуск

```bash
pip install -r requirements.txt
python export_to_onnx.py
python onnxruntime_inference.py
```
