# backend/

FastAPI 서비스: 로컬 Ollama로 RAG 검색(bge-m3) + 생성(gemma3:4b). 코드 스타일 = code-hijack `fastapi-v3` + `shared`.

## 주요 파일
- `app/main.py` — FastAPI 앱 생성, CORS, `include_router`.
- `app/config.py` — `Settings`(pydantic-settings) + `get_settings()` `@lru_cache` (DI 주입용 싱글톤).
- `app/ollama_client.py` — async httpx 클라이언트. `embed_texts`/`chat`/`list_models`. 실패는 `OllamaError`(RuntimeError)로 래핑.
- `app/rag.py` — `RagEngine`(Chroma 컬렉션 보유) + `get_rag_engine()` 싱글톤. 영어전용 시스템 프롬프트.
- `app/schemas.py` — 요청/응답 Pydantic 모델(프론트와의 API 계약).
- `app/routers/` — `health.py`(`GET /api/health`), `chat.py`(`POST /api/chat`). 각 `APIRouter(prefix="/api")`.
- `ingest.py` — `data/raw/*` → 청킹 → 임베딩 → Chroma upsert(idempotent).

## 컨벤션
- `X | None` 유니온, keyword-only 파라미터, `Annotated[T, Depends(factory)]` 주입.
- 에러는 `raise HTTPException(status_code=HTTP_xxx, detail=...)` — 200 바디에 에러 금지.
- 외부 서비스(Ollama) 실패 → `OllamaError` → 라우터에서 503으로 변환.
- 모듈 레벨 `logger = logging.getLogger(__name__)`, private helper `_` 프리픽스.

## 외부 의존성
fastapi, uvicorn, httpx, chromadb, pypdf, pydantic-settings. Ollama HTTP API(`/api/embed`, `/api/chat`, `/api/tags`).
