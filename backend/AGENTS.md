# backend/

FastAPI 서비스: 로컬 gemma3:4b로 영어 대화 + 문법 교정. **2단계 구조화 출력** 엔진. **session-aware**: 히스토리는 SQLite에 살고, 클라는 `session_id`만 보낸다. 코드 스타일 = code-hijack `fastapi-v3` + `shared`.

## 주요 파일
- `app/main.py` — FastAPI 앱 생성, `db.init_db`, CORS, `include_router`.
- `app/config.py` — `Settings`(@lru_cache DI). `cors_origins`(localhost+127.0.0.1), `temperature`/`repeat_penalty`, `num_ctx`(8192, 모든 gemma 호출 동일), `history_token_budget`(3000), `db_path`.
- `app/ollama_client.py` — async httpx 클라이언트. `chat`(options/format 인자 지원), `list_models`. 실패는 `OllamaError`.
- `app/modes.py` — `FEEDBACK_SCHEMA`(Phase1 JSON 스키마), `feedback_prompt()`(판단 프롬프트+few-shot), `reply_prompt(mode)`(답변 프롬프트), `MODES`(일상/비즈니스).
- `app/db.py` — SQLite(표준 sqlite3, 의존성 0). `sessions`(facts JSON + `facts_upto`) + `messages`. 커넥션은 호출당 open/close(`_connect` contextmanager — `with conn:`은 안 닫음).
- `app/memory.py` — 컨텍스트 윈도우 메모리: `estimate_tokens`(~3자/토큰 과대추정), `select_window`(예산 내 최근 턴만 verbatim, 나머지 overflow), `FACTS_SCHEMA`/`facts_prompt`/`render_facts`(사실 프로파일).
- `app/conversation.py` — `ConversationEngine`(2단계):
  - `_analyze` = 한글 정규식 라우팅 + 구조화 판단(format, temp 0)
  - `_translate` = 한국어→영어
  - `_generate_reply` = 자유텍스트 답변(system에 `render_facts` 주입, history는 라우터가 이미 윈도잉)
  - `extract_facts` = overflow 턴을 FACTS_SCHEMA JSON으로 fold(증분 merge, 실패 시 prior 유지)
  - `_format` = `❌/✅/💬` + reply 조립
- `app/schemas.py` — API 계약. `ChatRequest{message,mode,session_id}`, `ChatResponse{answer}`, `ModeInfo`, `CreateSessionRequest`, `SessionInfo`, `MessageOut`, `ChatTurn`.
- `app/routers/` — `chat.py`(`/api/chat`, `/api/chat/stream`, `/api/modes`: session_id 로드→윈도우→생성→저장→fold), `sessions.py`(`/api/sessions` CRUD + `/{id}/messages`), `health.py`.
- `experiments/dspy_optimize.py` — DSPy 프롬프트 자동최적화(실험, `pip install dspy`).

## 히스토리 로직 (핵심)
턴마다: ① DB에서 메시지+facts 로드 → ② `select_window`로 최근만 verbatim → ③ system(mode+facts)+윈도우+현재메시지로 생성 → ④ user/assistant 저장 → ⑤ 예산 밖으로 새로 밀린 턴(id > `facts_upto`)만 `extract_facts`로 fold. **요약 안 함**(gemma-4b는 자유서술 요약 못함) — 짧은 구조화 JSON으로만 압축.

## 컨벤션
- `X | None` 유니온, keyword-only, `Annotated[T, Depends()]` 주입.
- 에러는 `raise HTTPException(status_code=HTTP_xxx, detail=...)`. Ollama 실패 → `OllamaError` → 503. 없는 세션 → 404.
- 모듈 `logger`, private helper `_` 프리픽스.

## 설계 원칙 (중요)
- **긴 자유텍스트를 JSON 스키마로 묶지 말 것** — gemma-4b가 쓰레기 토큰 폭주. 그래서 답변은 Phase2 자유텍스트로 분리.
- **기계적 판별(한국어 등)은 LLM에 맡기지 말 것** — Python으로 라우팅.
- **num_ctx는 모든 gemma 호출에 동일** — 값이 다르면 Ollama가 모델 리로드. 8192는 KV 양자화(`OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`) 켜야 6GB에 안전.

## 외부 의존성
fastapi, uvicorn, httpx, pydantic-settings, sqlite3(표준). Ollama HTTP API(`/api/chat` with `format`, `/api/tags`).
