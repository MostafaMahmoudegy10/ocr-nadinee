import cv2
import numpy as np


def _rotate(image: np.ndarray, angle: float) -> np.ndarray:
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    return cv2.warpAffine(
        image,
        matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _estimate_skew(image: np.ndarray) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    points = cv2.findNonZero(edges)
    if points is None or len(points) < 20:
        return 0.0
    angle = cv2.minAreaRect(points)[-1]
    if angle < -45:
        angle = 90 + angle
    else:
        angle = angle
    return -float(angle)


def preprocess_image(image: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    if width > 2400:
        scale = 2400 / width
        image = cv2.resize(image, (2400, round(height * scale)), interpolation=cv2.INTER_AREA)
    elif width < 1000:
        scale = min(2.0, 1000 / width)
        image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_CUBIC)

    skew = _estimate_skew(image)
    if 0.5 <= abs(skew) <= 12:
        image = _rotate(image, skew)

    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    contrast = float(gray.std())
    if contrast < 38:
        denoised = cv2.fastNlMeansDenoising(gray, None, h=8, templateWindowSize=7, searchWindowSize=21)
        enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(denoised)
        background_variation = float(cv2.GaussianBlur(gray, (0, 0), sigmaX=15).std())
        block_size = min(31, min(gray.shape) // 2 * 2 - 1)
        if background_variation > 12 and block_size >= 3:
            enhanced = cv2.adaptiveThreshold(
                enhanced,
                255,
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY,
                block_size,
                11,
            )
        return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)
