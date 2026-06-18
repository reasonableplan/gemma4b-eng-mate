# English Buddy

외국인과 채팅하듯 영어로 대화하면서, 사용자가 문법 오류·어색한 표현을 쓰면 그 자리에서
교정(❌ 틀림 → ✅ 자연스러운 표현 + 이유)해주는 로컬 튜터. 모든 모델은 Ollama로 로컬 구동
(gemma3:4b). 한국어로 써도 답변은 항상 영어(몰입식).

> 이력: 초기엔 RAG 사전이었으나 **대화+교정 파트너**로 피벗 → 다시 **2단계 구조화 출력**으로
> 재설계. 자세한 결정 이력은 `worklog.md`.

## 구조
- `backend/` — FastAPI. 2단계 엔진(구조화 판단 + 자유텍스트 답변). 코드 스타일 = code-hijack `fastapi-v3`.
- `frontend/` — Vite + React + TS 채팅 UI(모드 선택 + 교정 렌더). 코드 스타일 = code-hijack `hermes`, UI 토큰 = `DESIGN.md`.
- `backend/experiments/` — DSPy 프롬프트 자동최적화 실험(앱 런타임 아님).

## 핵심 아키텍처 (2단계 구조화)
1. **판단(Phase 1)**: 짧은 JSON `{feedback_type, corrections, english}`을 Ollama `format`으로 강제.
   한국어는 Python 한글 정규식으로 라우팅(LLM 오분류 우회).
2. **답변(Phase 2)**: 자유텍스트 reply(스키마 없음 → 토큰 폭주 없음).
3. 백엔드가 `❌/✅/💬` 포맷을 결정론적으로 조립 → 포맷 혼란 구조적으로 불가능.

## 알려진 한계
- 교정 **정확도**는 gemma-4b 판단력에 묶임(포맷은 100% 안정하나 가끔 엉뚱한 데를 짚거나 멀쩡한
  문장을 살짝 고침). 천장 돌파는 ORPO 파인튜닝(Colab) 또는 더 큰 모델 영역.

## 외부 의존성
Ollama(gemma3:4b), FastAPI/uvicorn/httpx/pydantic-settings, React/Vite. (RAG·임베딩·벡터DB 없음.)

## 실행
백엔드: `uvicorn app.main:app`(8000) / 프론트: `npm run dev`(5173). 인덱싱 단계 없음.
