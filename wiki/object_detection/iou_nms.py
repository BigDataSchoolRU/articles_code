# Пин: Python 3.12, torch 2.9.0, torchvision 0.24.0. Происхождение: код написан по документации torchvision.ops (box_iou, nms); вывод появится только после прогона. Сеть не нужна.
import torch
from torchvision.ops import box_iou, nms

# Формат боксов (x1, y1, x2, y2). Первые два сильно перекрываются (один объект,
# два кандидата), третий лежит отдельно.
boxes = torch.tensor(
    [
        [100.0, 100.0, 200.0, 200.0],
        [110.0, 105.0, 210.0, 205.0],
        [300.0, 300.0, 380.0, 400.0],
    ]
)
scores = torch.tensor([0.90, 0.75, 0.80])

# IoU = площадь пересечения / площадь объединения, матрица для всех пар
iou = box_iou(boxes, boxes)
print("матрица IoU:")
print(iou.numpy().round(3))

# Проверка вручную для пары 0-1: пересечение 90x95, объединение 2*100*100 - пересечение
inter = 90 * 95
print("IoU(0,1) вручную:", round(inter / (2 * 100 * 100 - inter), 3))

# NMS: идём по убыванию score, выбрасываем боксы с IoU выше порога относительно уже выбранных
for thr in (0.5, 0.8):
    keep = nms(boxes, scores, iou_threshold=thr)
    print(f"NMS iou_threshold={thr}: оставлены индексы {keep.tolist()}")
