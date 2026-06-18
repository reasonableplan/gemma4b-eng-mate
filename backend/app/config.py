"""Application settings.

Settings are injected via `Annotated[Settings, Depends(get_settings)]` so tests
can override them with `app.dependency_overrides`; `@lru_cache` gives the
singleton property without a module-level global::

    settings: Annotated[Settings, Depends(get_settings)]
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://localhost:11434"
    chat_model: str = "gemma3:4b"
    embed_model: str = "bge-m3"
    chroma_dir: str = "../data/chroma"
    data_dir: str = "../data/raw"
    top_k: int = 5
    frontend_origin: str = "http://localhost:5173"

    @property
    def chroma_path(self) -> str:
        return str((_BACKEND_DIR / self.chroma_dir).resolve())

    @property
    def data_path(self) -> str:
        return str((_BACKEND_DIR / self.data_dir).resolve())


@lru_cache
def get_settings() -> Settings:
    return Settings()
