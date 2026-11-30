from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_host: str = "127.0.0.1"
    app_port: int = 8000
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_image_pixels: int = Field(default=20_000_000, gt=0)
    ocr_language: str = "ar"
    ocr_device: str = "cpu"
    ocr_enable_mkldnn: bool = False
    ocr_min_confidence: float = Field(default=0.35, ge=0, le=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
