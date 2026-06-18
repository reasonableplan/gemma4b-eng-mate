# frontend/

Vite + React + TypeScript 채팅 UI(English Buddy). 모드 선택 + 교정 렌더. 코드 스타일 = code-hijack `hermes`, UI 토큰 = `../../DESIGN.md`.

## 주요 파일
- `src/types.ts` — 백엔드 `schemas.py` 미러(ChatTurn/Mode/HealthResponse).
- `src/lib/api.ts` — `fetchJSON<T>()` + `streamChat`(SSE). `api.getHealth/getModes/streamChat`.
  - 백엔드가 답변을 SSE `token` 1회 + `done`으로 보내므로 streamChat이 완성본을 한 번에 받음(현재 토큰 스트리밍 아님).
- `src/App.tsx` — 채팅 상태 머신(messages/input/loading/error) + 모드 선택 바 + health 배지.
  - `renderInline`: 의존성 0 인라인 마크다운(`**bold**`/`*italic*`/`` `code` ``)으로 `❌/✅` 교정 렌더(XSS-safe).
  - 4상태(empty/loading/error/data).
- `src/styles.css` — DESIGN.md 토큰만. Pretendard 본문, JetBrains Mono 숫자, accent `#2563EB`, 모드 버튼 스타일.

## 컨벤션
- 모든 네트워크 호출은 `api.*` 경유. 메시지 전송 시 `mode` + `history` 동봉.
- 색·간격·반경은 `styles.css` 토큰 변수만(임의 값 금지).

## 외부 의존성
react, react-dom, vite, typescript. 백엔드 API `http://localhost:8000`.
