# RUNBOOK: сегментация изображений DeepLabV3 в Torchvision на CPU

## Окружение

- Docker с плагином Compose v2.
- Доступ в интернет: PyPI, `download.pytorch.org` (колёса torch и веса моделей).
- Свободно около 4 ГБ памяти для контейнера и 2–3 ГБ на диске.
- В контейнере: Python 3.12.7, torch 2.14.0, torchvision 0.29.0 (CPU).

Файлы в одной папке: `compose.yaml`, `demo_segmentation.py`. Команды выполняются из этой папки.

## Шаг 1. Поднять контейнер

Запускаем сервис. Он ставит torch и torchvision и сообщает о готовности.

```bash
docker compose -p wiki-segmentation_image up -d --wait
```

В выводе сервис `py` в состоянии `Healthy`. Установка занимает несколько минут. Шаг прошёл, если команда вернула 0.

## Шаг 2. Скопировать демо в контейнер и запустить

Папка с хоста в контейнер не монтируется, файл копируем командой `cp`.

```bash
docker compose -p wiki-segmentation_image cp demo_segmentation.py py:/work/demo_segmentation.py
docker compose -p wiki-segmentation_image exec -T py python /work/demo_segmentation.py
```

При первом запуске скачиваются веса. Ожидаем в выводе:

- версии torch и torchvision;
- форму входа `(1, 3, H, W)` и форму `out['out']` вида `(1, 21, H, W)`;
- строку `форма выхода совпадает со входом по H и W: True`;
- форму маски `(1, H, W)` и долю пикселей по классам;
- число параметров LRASPP и DeepLabV3_ResNet50 рядом со значениями из `weights.meta`.

Входная картинка синтетическая, поэтому большую часть пикселей модель отнесёт к `background`. Шаг прошёл, если скрипт завершился с кодом 0 и вывел обе части.

## Шаг 3. Убрать стенд

```bash
docker compose -p wiki-segmentation_image down -v
```

## Если не так

- **Не скачались колёса или веса.** Проверьте доступ к `download.pytorch.org` и PyPI. Без сети прогон не пройдёт.
- **`up --wait` завершился по таймауту или контейнер unhealthy.** Посмотрите `docker compose -p wiki-segmentation_image logs py`. Часто причина в версиях: если пары torch 2.14.0 и torchvision 0.29.0 нет в индексе, подберите совместимые версии по таблице совместимости в репозитории pytorch/vision.
- **`cp` не нашёл файл.** Запускайте команду из папки, где лежит `demo_segmentation.py`.
- **Контейнер убит по памяти (код 137).** Поднимите `mem_limit` в `compose.yaml`.
- **Числа параметров не совпали с `meta`.** Проверьте, что DeepLabV3_ResNet50 собран с `aux_loss=True`, как в готовых весах.
