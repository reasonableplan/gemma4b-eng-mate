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
    # Pin the context window so every gemma call loads the model at the same
    # size (mismatched num_ctx forces Ollama to reload). 8192 fits 6GB once KV
    # cache quantization is on (OLLAMA_FLASH_ATTENTION=1, OLLAMA_KV_CACHE_TYPE=q8_0);
    # without an explicit value Ollama defaults to 4k on <24GiB VRAM.
    num_ctx: int = 8192
    # Recent turns kept verbatim in the reply prompt, capped by an estimated
    # token budget (not a turn count — turns vary wildly in length). Older turns
    # that scroll past this are folded into the session's fact memory instead.
    history_token_budget: int = 3000
    # SQLite file (created on startup). Relative to the backend working dir.
    db_path: str = "chat.sqlite3"
    # Personal spelling allow-list (your name, friends' names) merged with the
    # built-in Korean name/place seed in grammar.py so LanguageTool stops flagging
    # them as misspellings. Comma-separated.
    ignore_words: str = "juwon"

    @property
    def ignore_word_set(self) -> set[str]:
        return {w.strip().lower() for w in self.ignore_words.split(",") if w.strip()}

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
