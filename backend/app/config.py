"""Application settings.

Settings are injected via `Annotated[Settings, Depends(get_settings)]` so tests
can override them with `app.dependency_overrides`; `@lru_cache` gives the
singleton property without a module-level global::

    settings: Annotated[Settings, Depends(get_settings)]
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://localhost:11434"
    chat_model: str = "gemma3:4b"
    frontend_origin: str = "http://localhost:5173"
    # Low temperature for format/instruction adherence (Gemma's default 1.0 is
    # tuned for creative output and made the correction format inconsistent);
    # repeat_penalty curbs redundant "no change needed" echoes.
    temperature: float = 0.2
    repeat_penalty: float = 1.2

    @property
    def cors_origins(self) -> list[str]:
        """Allow both `localhost` and `127.0.0.1` variants of the frontend origin.

        Browsers treat `localhost` and `127.0.0.1` as distinct origins, so the
        dev server opened on one host is CORS-blocked if only the other is
        allowed. Deriving both from `frontend_origin` makes the app work either
        way::

            "http://localhost:5173" -> ["http://127.0.0.1:5173", "http://localhost:5173"]
        """
        origins = {
            self.frontend_origin,
            self.frontend_origin.replace("localhost", "127.0.0.1"),
            self.frontend_origin.replace("127.0.0.1", "localhost"),
        }
        return sorted(origins)


@lru_cache
def get_settings() -> Settings:
    return Settings()
