# English Study — Immersion RAG

비즈니스 어휘 + 문법을 **영어로만** 가르치는 로컬 RAG. 모든 모델은 Ollama로 로컬 구동
(RTX 4050 6GB 기준). 한국어로 질문해도 답변은 항상 영어로 나온다(몰입식).

## Stack
- **Backend**: FastAPI (`backend/app`), 코드 스타일 = code-hijack `fastapi-v3`
- **Frontend**: Vite + React + TypeScript (`frontend`), 코드 스타일 = code-hijack `hermes`, UI 토큰 = `../DESIGN.md`
- **생성 모델**: `gemma3:4b` (`.env`의 `CHAT_MODEL`로 교체 가능 — 예: `qwen3.5:4b`)
- **임베딩**: `bge-m3`
- **벡터DB**: Chroma (`data/chroma`)

## 실행
사전: Ollama 실행 중 + `gemma3:4b`, `bge-m3` 설치됨.

```bash
# 1) 백엔드
cd backend
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
python ingest.py            # data/raw/* 를 인덱싱
./.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000

# 2) 프론트 (새 터미널)
cd frontend
npm install
npm run dev                 # http://localhost:5173
```

설정을 바꾸려면 `backend/.env.example` → `backend/.env` 복사 후 수정.

## 코퍼스 추가 (실데이터)
`data/raw/` 에 파일을 넣고 `python ingest.py` 재실행하면 된다. 지원 형식:
- `.txt/.csv/.tsv/.md` → 한 줄 = 한 청크 (단어 리스트, 예문 모음)
- `.pdf` → ~600자 단락 청크 (문법 교재)

권장 자료 (전부 개인 학습용으로 사용, 재배포·상업화 금지):
1. **비즈니스 어휘 (효과의 핵심)** — NGSL + BSL 빈도 리스트, CC BY-SA
   https://www.newgeneralservicelist.org/bsl-business-service-list
   → 다운받은 `.txt`를 `data/raw/`에 저장.
2. **예문 (맥락 학습)** — Tatoeba 영어 문장, CC-BY
   https://tatoeba.org/en/downloads → 영어 문장만 추출한 `.tsv`/`.txt`.
3. **문법 (현대 OER 교재)** — College ESL Writers: Applied Grammar, CC BY-NC-SA
   https://oer.galileo.usg.edu/english-textbooks/14/ → PDF를 `data/raw/`에 저장.

현재는 `seed_business_examples.txt`(직접 작성한 비즈니스 예문 30개)만 들어 있어
바로 테스트 가능하다. 실데이터를 넣은 뒤에는 이 시드 파일을 지워도 된다.

## API
- `POST /api/chat` — `{ "message": str }` → `{ answer, sources[] }`
- `GET  /api/health` — Ollama/모델/인덱스 상태

## 검증된 동작
- 한국어 질문 → 영어 답변 (몰입) ✓
- 검색된 예문을 근거로 단어 설명 + sources 표시 ✓
