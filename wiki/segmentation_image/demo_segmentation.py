# torch 2.14.0 / torchvision 0.29.0, CPU, Python 3.12. Происхождение: API по документации https://docs.pytorch.org/vision/stable/models.html; пара версий проверена реальным прогоном selfcheck.sh на стенде 16.12.2026: скрипт печатает torch 2.14.0+cpu и torchvision 0.29.0+cpu.
import os
import tempfile

import torch
from torchvision.io import decode_image, write_png
from torchvision.models.segmentation import (
    DeepLabV3_MobileNet_V3_Large_Weights,
    LRASPP_MobileNet_V3_Large_Weights,
    DeepLabV3_ResNet50_Weights,
    deeplabv3_mobilenet_v3_large,
    deeplabv3_resnet50,
    lraspp_mobilenet_v3_large,
)

print("torch", torch.__version__)
import torchvision
print("torchvision", torchvision.__version__)

# ---------- Часть 1. Инференс DeepLabV3-MobileNetV3 на CPU ----------

# Входная картинка синтетическая (сети на стенде для фото нет):
# градиент и два цветных прямоугольника. Реальных объектов Pascal VOC на ней нет,
# поэтому ждём в основном класс background; цель - показать формы и механику argmax.
h, w = 480, 640
img = torch.zeros(3, h, w, dtype=torch.uint8)
img[0] = torch.linspace(0, 255, w).to(torch.uint8).repeat(h, 1)
img[1] = torch.linspace(0, 255, h).to(torch.uint8).unsqueeze(1).repeat(1, w)
img[:, 100:250, 100:300] = torch.tensor([200, 30, 30], dtype=torch.uint8).view(3, 1, 1)
img[:, 300:420, 350:600] = torch.tensor([30, 30, 200], dtype=torch.uint8).view(3, 1, 1)
path = os.path.join(tempfile.mkdtemp(), "synthetic.png")
write_png(img, path)

# decode_image возвращает uint8-тензор [C, H, W]
image = decode_image(path)
print("вход после decode_image:", tuple(image.shape), image.dtype)

# Веса скачиваются с download.pytorch.org при первом запуске
weights = DeepLabV3_MobileNet_V3_Large_Weights.COCO_WITH_VOC_LABELS_V1
model = deeplabv3_mobilenet_v3_large(weights=weights)
model.eval()  # отключаем dropout и обучающее поведение BatchNorm

# Препроцессинг берём из весов: resize, перевод в float, нормализация
preprocess = weights.transforms()
batch = preprocess(image).unsqueeze(0)  # [1, 3, H', W']
print("вход модели:", tuple(batch.shape), batch.dtype)

with torch.no_grad():
    out = model(batch)["out"]  # карта логитов: [1, num_classes, H', W']
print("out['out']:", tuple(out.shape))
print("форма выхода совпадает со входом по H и W:", out.shape[-2:] == batch.shape[-2:])

# argmax по каналу классов даёт маску: каждому пикселю - индекс класса
mask = out.argmax(dim=1)  # [1, H', W']
print("маска:", tuple(mask.shape), mask.dtype)

categories = weights.meta["categories"]
counts = torch.bincount(mask.flatten(), minlength=len(categories))
total = mask.numel()
print("доля пикселей по классам (только ненулевые):")
for idx, cnt in enumerate(counts.tolist()):
    if cnt:
        print(f"  {categories[idx]:<12} {100 * cnt / total:6.2f}%")

# ---------- Часть 2. Число параметров для сверки с таблицей ----------
# Веса не качаем: считаем параметры архитектуры. aux_loss=True, чтобы совпасть
# с конфигурацией готовых весов (со вспомогательной головой у DeepLabV3).
print()
print("параметры (архитектура) против weights.meta['num_params']:")
items = [
    ("LRASPP_MobileNet_V3_Large",
     lraspp_mobilenet_v3_large(weights=None, weights_backbone=None),
     LRASPP_MobileNet_V3_Large_Weights.COCO_WITH_VOC_LABELS_V1),
    ("DeepLabV3_ResNet50",
     deeplabv3_resnet50(weights=None, weights_backbone=None, aux_loss=True),
     DeepLabV3_ResNet50_Weights.COCO_WITH_VOC_LABELS_V1),
]
for name, m, wts in items:
    n = sum(p.numel() for p in m.parameters())
    print(f"  {name}: посчитано {n:,} ({n / 1e6:.2f} млн), в meta {wts.meta['num_params']:,}")
