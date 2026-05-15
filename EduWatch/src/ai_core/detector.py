from pathlib import Path
from typing import Any


class EduWatchDetector:
    """YOLO detector wrapper. The real model is loaded later when weights are ready."""

    def __init__(self, model_path: str | Path = "AI_model/yolo_eduwatch.pt") -> None:
        self.model_path = Path(model_path)
        self.model: Any | None = None

    def load(self) -> bool:
        try:
            from ultralytics import YOLO

            self.model = YOLO(str(self.model_path))
            return True
        except Exception:
            self.model = None
            return False

    def detect(self, frame: Any) -> list[dict[str, Any]]:
        if self.model is None:
            return []

        results = self.model(frame, imgsz=640)
        detections: list[dict[str, Any]] = []
        for result in results:
            for box in getattr(result, "boxes", []):
                cls_id = int(box.cls[0]) if getattr(box, "cls", None) is not None else -1
                confidence = float(box.conf[0]) if getattr(box, "conf", None) is not None else 0.0
                detections.append({"class_id": cls_id, "confidence": confidence, "box": box.xyxy[0].tolist()})
        return detections


Detector = EduWatchDetector
