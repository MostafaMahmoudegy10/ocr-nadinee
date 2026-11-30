import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes.ocr import router
from app.schemas.receipt import ErrorResponse

app = FastAPI(
    title="InstaPay Receipt OCR",
    description="Extracts receipt text and candidate transaction fields. It does not verify payment or authenticity.",
    version="1.0.0",
)
app.include_router(router, prefix="/api/v1/ocr")
logger = logging.getLogger(__name__)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    response = ErrorResponse(error={"code": "invalid_request", "message": "The request does not match the API schema."})
    return JSONResponse(status_code=422, content=response.model_dump(by_alias=True))


@app.exception_handler(Exception)
async def unexpected_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled API exception: %s", exc)
    response = ErrorResponse(error={"code": "internal_error", "message": "An unexpected server error occurred."})
    return JSONResponse(status_code=500, content=response.model_dump(by_alias=True))
