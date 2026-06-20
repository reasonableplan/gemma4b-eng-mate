# English Buddy — 로컬 영어 대화·교정 튜터

외국인과 채팅하듯 **영어로 대화**하면서, 내가 문법 오류나 어색한 표현을 쓰면 **그 자리에서 교정**(❌ 틀림 → ✅ 자연스러운 표현 + 이유)해주는 로컬 앱. 모든 모델은 Ollama로 로컬 구동(RTX 4050 6GB 기준). 한국어로 써도 답변은 항상 영어(몰입식).

> 참고: 초기엔 RAG 사전형이었으나 **대화+교정 파트너**로 피벗했습니다(이력은 `worklog.md`).

## Stack
- **Backend**: FastAPI (`backend/app`), 코드 스타일 = code-hijack `fastapi-v3`
- **Frontend**: Vite + React + TypeScript (`frontend`), 코드 스타일 = code-hijack `hermes`, UI 토큰 = `../DESIGN.md`
- **모델**: `gemma3:4b` (Ollama). 임베딩·벡터DB 없음(대화 전용).
- **문법 검출**: LanguageTool(로컬 Java 서버, `language_tool_python`) — 결정론적 규칙엔진. gemma와 병합(아래 "교정 엔진").

## 교정 엔진 (하이브리드)
오류 **검출**은 두 소스를 병합합니다(`conversation.py`의 `_analyze_merged`):
- **LanguageTool**(규칙엔진): 시제·복수·전치사·불가산명사·스펠 등 기계적 오류를 결정론적으로 검출(오탐 거의 없음). 한국 고유명사 스펠 오탐은 두 단계로 스킵 — ① **스마트 필터**(스펠 매치의 첫 제안이 대문자면 고유명사로 보고 무시, 예: `busan→Susan`), ② **allow-list**(성씨·지명·흔한 이름 시드 + `.env`의 `IGNORE_WORDS`)로 첫 제안이 소문자라 ①을 빠져나가는 이름(예: `juwon→won`)까지 차단. `goed→went`·`familys→families` 같은 진짜 오타는 그대로 채택. 같은 allow-list를 gemma 교정에도 적용.
- **gemma**(문맥): LanguageTool에 규칙이 없는 문맥·전치사 오류 보조. 단 "더 자연스럽다" 류 **스타일 취향은 버리고 명확한 문법 오류만** 채택(보수화).

두 결과를 합집합·중복제거 → `❌/✅` 피드백. **대화 답변과 한국어 번역은 gemma**가 담당. LanguageTool 검출은 gemma 대화 호출과 병렬이라 지연 거의 없음.

## 모델 설정 (`backend/.env`)
| 키 | 기본값 | 설명 |
|---|---|---|
| `CHAT_MODEL` | `gemma3:4b` | 생성 모델. `qwen3:8b` 등으로 교체 가능 |
| `TEMPERATURE` | `0.2` | 낮을수록 포맷/교정 안정(gemma 기본 1.0은 창의모드) |
| `REPEAT_PENALTY` | `1.2` | 반복·군더더기 억제 |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | CORS (localhost+127.0.0.1 자동 허용) |
| `IGNORE_WORDS` | `juwon` | 스펠 검사에서 무시할 이름(쉼표 구분). 내장 한국 인명·지명 시드와 합쳐짐 |

## 실행
사전: Ollama 실행 중 + `gemma3:4b` 설치(`ollama pull gemma3:4b`). 문법 검출용 **Java 17+** 필요(LanguageTool). 백엔드 첫 기동 시 LanguageTool 엔진(~260MB)을 1회 자동 다운로드(이후 오프라인).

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
히스토리는 **서버 측 세션**이 보유합니다. 클라이언트는 transcript 를 다시 보내지 않고 `session_id`만 참조합니다 — 먼저 세션을 만든 뒤 그 id 로 대화합니다.

대화
- `POST /api/chat` — `{ message, mode?, session_id }` → `{ answer }` (한 번에). `mode` 생략 시 `everyday`
- `POST /api/chat/stream` — 같은 입력 → SSE(`token` 이벤트 `{ text }` 델타 → `done`, 오류 시 `error` `{ detail }`), UI 점진 렌더용

세션
- `POST /api/sessions` — `{ title? }` → `{ id, title, updated_at }`
- `GET /api/sessions` — 세션 목록 `[{ id, title, updated_at }]`
- `GET /api/sessions/{session_id}/messages` — 해당 세션 대화 `[{ role, content }]`
- `DELETE /api/sessions/{session_id}` — 세션 삭제 (204)

기타
- `GET /api/modes` — 대화 모드 목록 `[{ id, label }]`
- `GET /api/health` — Ollama/모델 상태 `{ ollama_ok, chat_model, chat_model_ready }`

```bash
# 세션 생성 → 그 id 로 대화
SID=$(curl -s -X POST localhost:8000/api/sessions -H 'Content-Type: application/json' -d '{}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['id'])")
curl -s -X POST localhost:8000/api/chat -H 'Content-Type: application/json' \
  -d "{\"message\":\"I goed to school yesterday.\",\"mode\":\"everyday\",\"session_id\":\"$SID\"}"
```

## 대화 모드 (확장형)
`backend/app/modes.py`의 `MODES` 딕셔너리에 **한 줄 추가하면 새 모드**가 생깁니다.
현재: `everyday`(일상), `business`(비즈니스). 후보: 여행 / 면접 / 토론.

## 대화 예시
실제 앱 출력 — `gemma3:4b`(대화) + LanguageTool(검출) 하이브리드. 학습자가 일부러 실수를 섞은 대화(긴 답변은 줄바꿈만 가미).

### 일상 (everyday)
```text
🧑 hi! how are you doing today?
✅ Sounds natural!
   Hey there! I'm doing really well, thanks for asking – it's a pretty nice
   day here. What about you, what have you been up to so far today?

🧑 i goed to the cinema last weekend with my sister
❌ "goed" → ✅ **went** — Possible spelling mistake. Did you mean "went", the
   past tense form of the verb 'go'?
   Oh, that sounds like fun! Which movie did you see? Did you guys enjoy it
   very much? 😊

🧑 the movie was so funny and i really enjoyed it
✅ Sounds natural!
   That's awesome – I love a good laugh! What kind of movies do you usually go
   to the cinema for, generally speaking?

🧑 나는 주말마다 영화 보는 걸 좋아해
💬 In English: "I like to watch movies on weekends."
   Oh, that's fantastic! It sounds like you have great weekend plans. Do you
   and your sister always pick comedies together or do you enjoy different
   genres too? 😄
```

### 비즈니스 (business)
```text
🧑 good morning, i want to discuss about the quarterly report
❌ "discuss about the" → ✅ **discuss the** — Did you mean simply "discuss the"?
   You do not need the word "about" here.
   Good morning! Absolutely, let's talk about the quarterly report – it's
   always good to review where we stand. Could you tell me a little bit about
   which aspects of the report are most important for us to focus on today?

🧑 i have send the draft to you yesterday
❌ "send" → ✅ **sent** — It appears that the past participle should be used here.
   Thanks so much for sending that over, I appreciate your proactiveness! I've
   just had a chance to look through it briefly – do you want to walk me through
   any specific sections or figures that stood out?

🧑 we need more informations before the deadline
❌ "informations" → ✅ **information** — The word 'informations' is a legal term.
   In standard English, the word 'information' is a non-count noun.
   Okay, let's definitely prioritize getting those extra details. What kind of
   information are we missing specifically, and roughly how much time would it
   take to gather it?

🧑 i am responsible to the marketing team
❌ "responsible to" → ✅ **responsible for** — preposition - 'for' is used with
   groups or teams
   That's great context – understanding your role within the marketing team is
   really helpful! So, what specific data points from them do you need for the
   report before the deadline?
```

## 구조
```
backend/app/
  main.py          FastAPI 앱 + CORS + 라우터 + LanguageTool lifespan
  config.py        Settings(@lru_cache DI), cors_origins, 모델 옵션
  ollama_client.py Ollama 클라이언트(chat / chat_stream / list_models)
  conversation.py  하이브리드 검출(gemma+LanguageTool 병합) + 멀티턴 대화 엔진
  grammar.py       LanguageTool 래퍼(노이즈 룰 off + 고유명사 스마트 필터)
  modes.py         시스템 프롬프트 + 모드 정의
  schemas.py       API 계약(ChatTurn/ChatRequest/...)
  db.py            세션·메시지 SQLite 저장
  memory.py        토큰 예산 윈도우 + 사실 메모리 폴딩
  routers/         chat.py, sessions.py, health.py
frontend/src/
  App.tsx          채팅 UI + 모드 선택 + 스트리밍/교정 렌더
  lib/api.ts       fetchJSON<T> + streamChat(SSE)
  types.ts         API 타입(백엔드 미러)
  styles.css       DESIGN.md 토큰
```

## 알려진 한계
- **기계적 오류는 LanguageTool이 결정론적으로 검출**(시제·복수·전치사·스펠 등) — gemma 단독 시절의 놓침·환각 상당수 해소. 다만 **LanguageTool·gemma 둘 다 규칙/판단이 없는 문맥 오류**는 여전히 놓칠 수 있음(예: `recommend→recommended`).
- **고유명사 오탐**: 스펠 검사가 한국 이름·지명을 오타로 찍을 수 있음. 스마트 필터 + allow-list(시드 + `IGNORE_WORDS`)로 대부분 차단하나, **목록에 없는 새 이름은 한 번은 플래그**될 수 있음 → `.env`에 추가하면 영구 해결. (근본 해결은 프론트 "내 사전에 추가" UX = 향후 과제.)
- 응답 지연 ~수십 초(로컬 LLM, 6GB GPU). 스트리밍으로 체감 완화. (LanguageTool 검출은 gemma와 병렬이라 지연 거의 없음.)
- **첫 기동 시 ~260MB 다운로드 + Java 17+ 필요**(LanguageTool). 이후 오프라인.

## 더 개선하려면 (프롬프트 너머)
- **더 큰 모델**: `qwen3:8b`(문법 판단↑) 등 — gemma 보조 검출의 문맥 정확도 향상.
- **파인튜닝(QLoRA)**: gemma3:4b를 문법교정 데이터로 미세조정 — LanguageTool 사각(문맥)을 메우는 정공법.
- **개인 사전 UX**: 프론트에서 플래그된 단어를 "이름이야"로 무시 → allow-list 자동 누적(일반화).
