# Пин: Python 3.12, torch 2.9.0, torchvision 0.24.0. Происхождение: код написан по документации torchvision (models.html, раздел Object Detection); в прогоне images.cocodataset.org отдал сертификат с другим именем хоста, поэтому изображение берётся с raw.githubusercontent.com (pytorch/hub), проверку TLS не отключаем; вывод появится только после прогона.
import os
import urllib.request

import torch
from PIL import Image
from torchvision.models.detection import (
    FasterRCNN_MobileNet_V3_Large_FPN_Weights,
    fasterrcnn_mobilenet_v3_large_fpn,
)
from torchvision.transforms.functional import pil_to_tensor

# Источники по порядку: если первый недоступен, пробуем следующий (проверка TLS всегда включена)
IMG_URLS = [
    "https://raw.githubusercontent.com/pytorch/hub/master/images/dog.jpg",
    "https://ultralytics.com/images/bus.jpg",
]
IMG_PATH = "/tmp/test.jpg"
THRESHOLD = 0.5  # порог уверенности: всё ниже отбрасываем


def readable(n: float) -> str:
    # Читаемые единицы с шагом 1024
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.2f} {unit}"
        n /= 1024


def download(urls, path):
    errors = []
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            with open(path, "wb") as f:
                f.write(data)
            return url
        except Exception as e:  # сетевая или TLS-ошибка: идём к следующему источнику
            errors.append(f"{url}: {e}")
            print("источник недоступен:", url, "->", type(e).__name__)
    raise RuntimeError("не удалось скачать изображение:\n" + "\n".join(errors))


if not os.path.exists(IMG_PATH):
    used = download(IMG_URLS, IMG_PATH)
    print("источник изображения:", used)
print("изображение:", readable(os.path.getsize(IMG_PATH)))

# Веса COCO через API weights: вместе с ними приходят transforms и meta
weights = FasterRCNN_MobileNet_V3_Large_FPN_Weights.COCO_V1
model = fasterrcnn_mobilenet_v3_large_fpn(weights=weights).eval()
categories = weights.meta["categories"]
n_params = sum(p.numel() for p in model.parameters())
print(f"параметров: {n_params / 1e6:.2f} млн, классов в meta: {len(categories)}")

# Препроцессинг, который требуют веса (uint8 -> float [0, 1])
preprocess = weights.transforms()
img = preprocess(pil_to_tensor(Image.open(IMG_PATH).convert("RGB")))
print("вход:", tuple(img.shape), img.dtype)

# Инференс: на вход список тензоров, на выходе список словарей boxes/labels/scores
with torch.inference_mode():
    out = model([img])[0]
print("кандидатов до фильтра:", len(out["scores"]))

# Фильтр по порогу; боксы в формате (x1, y1, x2, y2) в пикселях
keep = out["scores"] >= THRESHOLD
for box, label, score in zip(out["boxes"][keep], out["labels"][keep], out["scores"][keep]):
    x1, y1, x2, y2 = (round(v, 1) for v in box.tolist())
    print(f"{categories[label]:<10} score={score:.3f} box=({x1}, {y1}, {x2}, {y2})")
print(f"после фильтра score >= {THRESHOLD}: {int(keep.sum())}")
