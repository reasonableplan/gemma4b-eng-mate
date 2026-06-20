# frontend/

Vite + React + TypeScript 채팅 UI(English Buddy). **멀티세션**(사이드바) + 모드 선택 + 교정 렌더. 코드 스타일 = code-hijack `hermes`, UI 토큰 = `src/styles.css`의 `:root`(원래 `../../DESIGN.md` 가리키나 파일 부재 — 토큰 소스는 styles.css).

## 주요 파일
- `src/types.ts` — 백엔드 `schemas.py` 미러(ChatTurn/Mode/HealthResponse/SessionInfo).
- `src/lib/api.ts` — `fetchJSON<T>()` + `del()`(204) + `streamChat`(SSE). `api.getHealth/getModes/listSessions/createSession/getMessages/deleteSession/streamChat`.
  - `streamChat(message, mode, sessionId, handlers)` — body는 `{message, mode, session_id}`. 히스토리는 서버사이드(세션).
  - 백엔드는 SSE `token` 델타들 + `done`. (feedback 블록 먼저, 그다음 reply 토큰 스트림.)
- `src/App.tsx` — 채팅 상태 머신(sessions/sessionId/messages/input/loading/error) + 모드 바 + health 배지.
  - `Sidebar`: 세션 목록 / "새 대화" / 삭제. 클릭 시 `getMessages`로 복원. 첫 전송 시 세션 lazy 생성(`ensureSession`). `done` 후 `loadSessions`로 서버가 시드한 타이틀 갱신.
  - `renderInline`: 의존성 0 인라인 마크다운(`**bold**`/`*italic*`/`` `code` ``)으로 `❌/✅` 교정 렌더(XSS-safe).
  - 4상태(empty/loading/error/data).
- `src/styles.css` — `:root` 토큰만. `.layout`(사이드바+app, max-width 1040) / `.sidebar`(260px, 모바일은 상단 스택). Pretendard 본문, JetBrains Mono 숫자, accent `#2563EB`.

## 컨벤션
- 모든 네트워크 호출은 `api.*` 경유. 메시지 전송 시 `mode` + `session_id` 동봉(히스토리 직접 전송 안 함).
- 색·간격·반경은 `styles.css` 토큰 변수만(임의 값 금지).

## 외부 의존성
react, react-dom, vite, typescript. 백엔드 API `http://localhost:8000`.
