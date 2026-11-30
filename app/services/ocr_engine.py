import inspect
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np

from app.core.config import get_settings
from app.core.exceptions import OCREngineError


@dataclass(frozen=True)
class OCRLine:
    text: str
    confidence: float | None


class PaddleOCREngine:
    def __init__(self) -> None:
        try:
            os.environ["PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT"] = str(
                get_settings().ocr_enable_mkldnn
            )
            from paddleocr import PaddleOCR

            parameters = inspect.signature(PaddleOCR).parameters
            options: dict[str, Any] = {"lang": get_settings().ocr_language}
            if "device" in parameters:
                options["device"] = get_settings().ocr_device
            if "use_textline_orientation" in parameters:
                options["use_textline_orientation"] = True
            elif "use_angle_cls" in parameters:
                options.update(use_angle_cls=True, use_gpu=get_settings().ocr_device != "cpu")
            self._engine = PaddleOCR(**options)
            self._is_v3 = hasattr(self._engine, "predict")
        except Exception as exc:
            raise OCREngineError("Could not initialize PaddleOCR.") from exc

    def recognize(self, image: np.ndarray) -> list[OCRLine]:
        try:
            results = self._engine.predict(image) if self._is_v3 else self._engine.ocr(image, cls=True)
            return self._parse_v3(results) if self._is_v3 else self._parse_v2(results)
        except Exception as exc:
            raise OCREngineError("PaddleOCR failed while recognizing the image.") from exc

    @staticmethod
    def _parse_v2(results: Any) -> list[OCRLine]:
        lines: list[OCRLine] = []
        for page in results or []:
            for item in page or []:
                if len(item) > 1 and isinstance(item[1], (tuple, list)):
                    lines.append(OCRLine(str(item[1][0]), float(item[1][1])))
        return lines

    @classmethod
    def _parse_v3(cls, results: Any) -> list[OCRLine]:
        lines: list[OCRLine] = []
        for result in results or []:
            data = getattr(result, "json", result)
            if callable(data):
                data = data()
            if not isinstance(data, dict):
                continue
            payload = data.get("res", data)
            if not isinstance(payload, dict):
                continue
            texts = payload.get("rec_texts", [])
            scores = payload.get("rec_scores", [])
            for index, text in enumerate(texts):
                score = scores[index] if index < len(scores) else None
                lines.append(OCRLine(str(text), float(score) if score is not None else None))
        return lines


@lru_cache
def get_ocr_engine() -> PaddleOCREngine:
    return PaddleOCREngine()
