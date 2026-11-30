from io import BytesIO

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.core.exceptions import OCREngineError
from app.main import app
from app.services.ocr_engine import OCRLine

client = TestClient(app)


class FakeEngine:
    def recognize(self, image: np.ndarray) -> list[OCRLine]:
        return [OCRLine("Amount: EGP 50.00", 0.99)]


def png_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (200, 300), "white").save(output, format="PNG")
    return output.getvalue()


def test_rejects_missing_image():
    response = client.post("/api/v1/ocr/receipts")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "missing_image"


def test_rejects_corrupted_image():
    response = client.post("/api/v1/ocr/receipts", files={"receipt": ("bad.png", b"not an image", "image/png")})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_image"


def test_rejects_oversized_upload(monkeypatch):
    class SmallLimit:
        max_upload_bytes = 10
        ocr_min_confidence = 0.35

    monkeypatch.setattr("app.api.routes.ocr.get_settings", lambda: SmallLimit())
    response = client.post(
        "/api/v1/ocr/receipts",
        files={"receipt": ("receipt.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_rejects_unsupported_image_format():
    output = BytesIO()
    Image.new("RGB", (20, 20), "white").save(output, format="TIFF")
    response = client.post(
        "/api/v1/ocr/receipts",
        files={"receipt": ("receipt.tiff", output.getvalue(), "image/tiff")},
    )
    assert response.status_code == 415


def test_returns_structured_response_with_stubbed_engine(monkeypatch):
    monkeypatch.setattr("app.api.routes.ocr.get_ocr_engine", lambda: FakeEngine())
    response = client.post(
        "/api/v1/ocr/receipts",
        files={"receipt": ("receipt.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["amount"] == 50.0
    assert body["rawText"] == ["Amount: EGP 50.00"]


def test_no_text_is_reported_as_warning(monkeypatch):
    class EmptyEngine:
        def recognize(self, image):
            return []

    monkeypatch.setattr("app.api.routes.ocr.get_ocr_engine", lambda: EmptyEngine())
    response = client.post(
        "/api/v1/ocr/receipts",
        files={"receipt": ("receipt.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    assert response.json()["warnings"] == ["No text was detected in the image."]


def test_hides_ocr_engine_errors(monkeypatch):
    class BrokenEngine:
        def recognize(self, image):
            raise OCREngineError("private engine details")

    monkeypatch.setattr("app.api.routes.ocr.get_ocr_engine", lambda: BrokenEngine())
    response = client.post(
        "/api/v1/ocr/receipts",
        files={"receipt": ("receipt.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 503
    assert "private engine details" not in response.text
