# backend/

FastAPI 서비스: 로컬 gemma3:4b로 영어 대화 + 문법 교정. **2단계 구조화 출력** 엔진. 코드 스타일 = code-hijack `fastapi-v3` + `shared`.

## 주요 파일
- `app/main.py` — FastAPI 앱 생성, CORS, `include_router`.
- `app/config.py` — `Settings`(@lru_cache DI). `cors_origins`(localhost+127.0.0.1), `temperature`/`repeat_penalty`(모델 옵션).
- `app/ollama_client.py` — async httpx 클라이언트. `chat`(options/format 인자 지원), `list_models`. 실패는 `OllamaError`.
- `app/modes.py` — `FEEDBACK_SCHEMA`(Phase1 JSON 스키마), `feedback_prompt()`(판단 프롬프트+few-shot), `reply_prompt(mode)`(답변 프롬프트), `MODES`(일상/비즈니스).
- `app/conversation.py` — `ConversationEngine`(2단계):
  - `_analyze` = 한글 정규식 라우팅 + 구조화 판단(format, temp 0)
  - `_translate` = 한국어→영어
  - `_generate_reply` = 자유텍스트 답변
  - `_format` = `❌/✅/💬` + reply 조립
- `app/schemas.py` — API 계약(ChatTurn/ChatRequest{message,mode,history}/ChatResponse{answer}/ModeInfo).
- `app/routers/` — `chat.py`(`/api/chat`, `/api/chat/stream`, `/api/modes`), `health.py`.
- `experiments/dspy_optimize.py` — DSPy 프롬프트 자동최적화(실험, `pip install dspy`).

## 컨벤션
- `X | None` 유니온, keyword-only, `Annotated[T, Depends()]` 주입.
- 에러는 `raise HTTPException(status_code=HTTP_xxx, detail=...)`. Ollama 실패 → `OllamaError` → 503.
- 모듈 `logger`, private helper `_` 프리픽스.

## 설계 원칙 (중요)
- **긴 자유텍스트를 JSON 스키마로 묶지 말 것** — gemma-4b가 쓰레기 토큰 폭주. 그래서 답변은 Phase2 자유텍스트로 분리.
- **기계적 판별(한국어 등)은 LLM에 맡기지 말 것** — Python으로 라우팅.

## 외부 의존성
fastapi, uvicorn, httpx, pydantic-settings. Ollama HTTP API(`/api/chat` with `format`, `/api/tags`).
