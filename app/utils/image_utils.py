import io
import warnings

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.exceptions import ReceiptImageError
from app.core.config import get_settings

SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP"}


def decode_image(contents: bytes) -> np.ndarray:
    if not contents:
        raise ReceiptImageError("The uploaded file is empty.", code="empty_image", status_code=400)

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(contents))
            image_format = image.format
            if image_format not in SUPPORTED_FORMATS:
                raise ReceiptImageError(
                    "Supported image formats are JPEG, PNG, WEBP, and BMP.",
                    code="unsupported_image_format",
                    status_code=415,
                )
            if image.width * image.height > get_settings().max_image_pixels:
                raise ReceiptImageError(
                    "The image dimensions exceed the configured pixel limit.",
                    code="image_too_large",
                    status_code=413,
                )
            image.verify()

        image = Image.open(io.BytesIO(contents))
        image = ImageOps.exif_transpose(image).convert("RGB")
        return np.asarray(image)
    except ReceiptImageError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ReceiptImageError(
            "The uploaded file is not a readable image.",
            code="invalid_image",
            status_code=400,
        ) from exc
