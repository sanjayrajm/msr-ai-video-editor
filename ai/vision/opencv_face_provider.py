"""Optional CPU Haar-cascade face detector using OpenCV's bundled cascade file."""
from __future__ import annotations
from pathlib import Path
from ai.models import ModelInfo
from ai.vision.detection import Detection

class OpenCVFaceProvider:
    def __init__(self, scale_factor: float = 1.1, min_neighbors: int = 5):
        try: import cv2
        except ImportError as exc: raise RuntimeError("Install optional OpenCV with: pip install -e '.[ai-vision]'") from exc
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        self._cascade = cv2.CascadeClassifier(str(cascade_path))
        if self._cascade.empty(): raise RuntimeError("OpenCV face cascade could not be loaded")
        self.cv2 = cv2; self.scale_factor = scale_factor; self.min_neighbors = min_neighbors
        self._info = ModelInfo("opencv-haar-face", "OpenCV Haar face detector", getattr(cv2, "__version__", "unknown"), "OpenCV", "Apache-2.0", ("cpu",), True, "Face detection only; no identity recognition")
    @property
    def model_info(self) -> ModelInfo: return self._info
    def detect(self, video_path: str, sample_every_seconds: float = 1.0) -> list[Detection]:
        path = Path(video_path).expanduser()
        if not path.is_file(): raise FileNotFoundError(path)
        if sample_every_seconds <= 0: raise ValueError("sample_every_seconds must be positive")
        cap = self.cv2.VideoCapture(str(path))
        if not cap.isOpened(): raise ValueError(f"Cannot open video: {path}")
        fps = cap.get(self.cv2.CAP_PROP_FPS) or 0.0
        if fps <= 0: cap.release(); raise ValueError("Video reports an invalid frame rate")
        step = max(1, round(fps * sample_every_seconds)); results = []; index = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok: break
                if index % step == 0:
                    gray = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2GRAY)
                    height, width = gray.shape[:2]
                    faces = self._cascade.detectMultiScale(gray, scaleFactor=self.scale_factor, minNeighbors=self.min_neighbors)
                    for x, y, w, h in faces:
                        results.append(Detection(index / fps, "face", 0.5, (x / width, y / height, w / width, h / height)))
                index += 1
        finally: cap.release()
        return results
