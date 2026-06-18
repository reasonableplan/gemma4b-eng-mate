# english-rag

비즈니스 어휘 + 문법을 영어로만 가르치는 로컬 RAG. 모든 모델은 Ollama로 로컬 구동
(RTX 4050 6GB). 한국어로 물어도 답변은 항상 영어(몰입식).

## 구조
- `backend/` — FastAPI 서비스. RAG 검색·생성, Chroma 인덱싱. 코드 스타일 = code-hijack `fastapi-v3`.
- `frontend/` — Vite + React + TypeScript 채팅 UI. 코드 스타일 = code-hijack `hermes`, UI 토큰 = `../DESIGN.md`.
- `data/raw/` — 코퍼스 입력(.txt/.csv/.tsv/.md/.pdf). `data/chroma/` — 벡터 스토어(생성물).

## 핵심 컨벤션
- 백엔드: `X | None` 유니온, keyword-only(`*,`), `Annotated[T, Depends()]` + `@lru_cache` DI,
  `APIRouter`+`include_router`, `HTTPException`+named status 상수, 모듈 `logger`, `_`프리픽스 헬퍼.
- 프론트: `fetchJSON<T>()` 타입드 헬퍼(타입=API 계약), path param에 `encodeURIComponent`.
- UI: Pretendard, accent `#2563EB`, 4px 간격, radius sm6/md10/lg14, 그라데이션·AI슬롭 금지, 4상태.

## 외부 의존성
- Ollama (생성 `gemma3:4b`, 임베딩 `bge-m3`), Chroma, FastAPI/uvicorn/httpx/pypdf, React/Vite.

## 실행
백엔드: `uvicorn app.main:app`(8000) / 프론트: `npm run dev`(5173) / 인덱싱: `python ingest.py`.
