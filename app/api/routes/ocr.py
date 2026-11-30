import logging

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.exceptions import OCREngineError, ReceiptImageError
from app.schemas.receipt import ErrorResponse, ReceiptOCRResponse
from app.services.image_preprocessing import preprocess_image
from app.services.ocr_engine import get_ocr_engine
from app.services.receipt_extractor import extract_receipt
from app.utils.image_utils import decode_image

router = APIRouter()
logger = logging.getLogger(__name__)


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error={"code": code, "message": message})
    return JSONResponse(status_code=status_code, content=body.model_dump(by_alias=True))


@router.post("/receipts", response_model=ReceiptOCRResponse)
async def extract_receipt_endpoint(receipt: UploadFile | None = File(default=None)):
    if receipt is None:
        return error_response(400, "missing_image", "Upload an image using the 'receipt' field.")

    contents = bytearray()
    settings = get_settings()
    while chunk := await receipt.read(1024 * 1024):
        contents.extend(chunk)
        if len(contents) > settings.max_upload_bytes:
            await receipt.close()
            return error_response(413, "file_too_large", "The uploaded file exceeds the configured size limit.")
    await receipt.close()

    try:
        image = decode_image(bytes(contents))
        processed = preprocess_image(image)
    except ReceiptImageError as exc:
        return error_response(exc.status_code, exc.code, str(exc))

    try:
        lines = get_ocr_engine().recognize(processed)
    except OCREngineError as exc:
        logger.exception("OCR engine failed: %s", exc)
        return error_response(503, "ocr_unavailable", "The OCR engine is unavailable. Check the server configuration.")

    data, confidence, warnings = extract_receipt(lines, settings.ocr_min_confidence)
    return ReceiptOCRResponse(
        success=True,
        data=data,
        confidence=confidence,
        rawText=[line.text for line in lines],
        warnings=warnings,
    )
