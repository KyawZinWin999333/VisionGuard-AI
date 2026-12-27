import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict


ROOT_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    app_name: str = "VisionGuard AI"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"

    database_url: str
    serve_frontend: bool = False

    inference_size: Literal[640, 960] = 960

    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


@lru_cache
def get_settings() -> Settings:
    load_dotenv(ROOT_DIR / ".env", override=False)

    database_path = ROOT_DIR / "data" / "visionguard.db"

    default_database_url = (
        f"sqlite:///{database_path.as_posix()}"
    )

    cors_origins = tuple(
        origin.strip()
        for origin in os.getenv(
            "VISIONGUARD_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )

    return Settings(
        serve_frontend=os.getenv("VISIONGUARD_SERVE_FRONTEND", "false"),
        database_url=os.getenv(
            "VISIONGUARD_DATABASE_URL",
            default_database_url,
        ),
        inference_size=int(
            os.getenv("VISIONGUARD_INFERENCE_SIZE", "960")
        ),
        cors_origins=cors_origins,
    )