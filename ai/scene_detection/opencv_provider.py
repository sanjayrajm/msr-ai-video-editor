"""OpenCV video-file scene detector using normalized HSV histogram distances."""
from __future__ import annotations
from pathlib import Path
from ai.models import ModelInfo
from ai.scene_detection.detector import SceneBoundary, detect_scene_boundaries

class OpenCVSceneProvider:
    def __init__(self, threshold: float = 0.35, min_gap: float = 0.5, sample_every_seconds: float = 0.25):
        if sample_every_seconds <= 0: raise ValueError("sample_every_seconds must be positive")
        try: import cv2
        except ImportError as exc: raise RuntimeError("Install optional OpenCV with: pip install -e '.[ai-vision]'") from exc
        self.cv2 = cv2; self.threshold = threshold; self.min_gap = min_gap; self.sample_every_seconds = sample_every_seconds
        self._info = ModelInfo("opencv-hsv-scene", "OpenCV HSV scene detector", getattr(cv2, "__version__", "unknown"), "OpenCV", "Apache-2.0", ("cpu",), True, "Classical histogram scene detector; no neural weights")
    @property
    def model_info(self) -> ModelInfo: return self._info
    def detect(self, video_path: str | Path) -> list[SceneBoundary]:
        path = Path(video_path).expanduser()
        if not path.is_file(): raise FileNotFoundError(path)
        cap = self.cv2.VideoCapture(str(path))
        if not cap.isOpened(): raise ValueError(f"Cannot open video: {path}")
        fps = cap.get(self.cv2.CAP_PROP_FPS) or 0.0
        if fps <= 0: cap.release(); raise ValueError("Video reports an invalid frame rate")
        step = max(1, round(fps * self.sample_every_seconds)); descriptors = []; index = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok: break
                if index % step == 0:
                    hsv = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2HSV)
                    hist = self.cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
                    self.cv2.normalize(hist, hist)
                    descriptors.append((index / fps, tuple(float(v) for v in hist.flatten())))
                index += 1
        finally: cap.release()
        return detect_scene_boundaries(descriptors, self.threshold, self.min_gap)
