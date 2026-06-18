# English Buddy — 로컬 영어 대화·교정 튜터

외국인과 채팅하듯 **영어로 대화**하면서, 내가 문법 오류나 어색한 표현을 쓰면 **그 자리에서 교정**(❌ 틀림 → ✅ 자연스러운 표현 + 이유)해주는 로컬 앱. 모든 모델은 Ollama로 로컬 구동(RTX 4050 6GB 기준). 한국어로 써도 답변은 항상 영어(몰입식).

> 참고: 초기엔 RAG 사전형이었으나 **대화+교정 파트너**로 피벗했습니다(이력은 `worklog.md`).

## Stack
- **Backend**: FastAPI (`backend/app`), 코드 스타일 = code-hijack `fastapi-v3`
- **Frontend**: Vite + React + TypeScript (`frontend`), 코드 스타일 = code-hijack `hermes`, UI 토큰 = `../DESIGN.md`
- **모델**: `gemma3:4b` (Ollama). 임베딩·벡터DB 없음(대화 전용).

## 모델 설정 (`backend/.env`)
| 키 | 기본값 | 설명 |
|---|---|---|
| `CHAT_MODEL` | `gemma3:4b` | 생성 모델. `qwen3:8b` 등으로 교체 가능 |
| `TEMPERATURE` | `0.2` | 낮을수록 포맷/교정 안정(gemma 기본 1.0은 창의모드) |
| `REPEAT_PENALTY` | `1.2` | 반복·군더더기 억제 |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | CORS (localhost+127.0.0.1 자동 허용) |

## 실행
사전: Ollama 실행 중 + `gemma3:4b` 설치(`ollama pull gemma3:4b`).

```bash
# 1) 백엔드
cd backend
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt      # Windows
./.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000

# 2) 프론트 (새 터미널)
cd frontend
npm install
npm run dev        # http://localhost:5173
```

인덱싱 단계 없음(대화 전용). 설정 바꾸려면 `backend/.env.example` → `backend/.env` 복사 후 수정.

## API
- `POST /api/chat` — `{ message, mode, history[] }` → `{ answer }` (한 번에)
- `POST /api/chat/stream` — 같은 입력 → SSE(`token` 델타 → `done`), UI 점진 렌더용
- `GET /api/modes` — 대화 모드 목록 `[{ id, label }]`
- `GET /api/health` — Ollama/모델 상태

## 대화 모드 (확장형)
`backend/app/modes.py`의 `MODES` 딕셔너리에 **한 줄 추가하면 새 모드**가 생깁니다.
현재: `everyday`(일상), `business`(비즈니스). 후보: 여행 / 면접 / 토론.

## 구조
```
backend/app/
  main.py          FastAPI 앱 + CORS + 라우터
  config.py        Settings(@lru_cache DI), cors_origins, 모델 옵션
  ollama_client.py Ollama 클라이언트(chat / chat_stream / list_models)
  conversation.py  멀티턴 대화 엔진([system]+최근 12턴+메시지)
  modes.py         시스템 프롬프트 + 모드 정의
  schemas.py       API 계약(ChatTurn/ChatRequest/...)
  routers/         chat.py, health.py
frontend/src/
  App.tsx          채팅 UI + 모드 선택 + 스트리밍/교정 렌더
  lib/api.ts       fetchJSON<T> + streamChat(SSE)
  types.ts         API 타입(백엔드 미러)
  styles.css       DESIGN.md 토큰
```

## 알려진 한계
- **교정 정확도는 gemma-4b 판단력에 묶임**: 대부분의 오류를 잡지만, 가끔 엉뚱한 부분을 짚거나 멀쩡한 문장을 살짝 고칩니다(6GB·4B 모델의 문법 판단 천장). 프롬프트로는 더 개선 안 됨 — 개선 방향은 `worklog.md` 및 아래 참고.
- 응답 지연 ~수십 초(로컬 LLM, 6GB GPU). 스트리밍으로 체감 완화.

## 더 개선하려면 (프롬프트 너머)
- **하이브리드**: LanguageTool 같은 로컬 문법엔진으로 오류를 정확히 검출하고, gemma는 "설명+대화"만 담당.
- **JSON 구조화 출력**(Ollama `format`): 포맷 100% 보장.
- **더 큰 모델**: `qwen3:8b`(문법 판단↑) 등.
- **파인튜닝(QLoRA)**: gemma3:4b를 문법교정 데이터로 미세조정.
