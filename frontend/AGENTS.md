# frontend/

Vite + React + TypeScript 단일 채팅 화면. 코드 스타일 = code-hijack `hermes`, UI 토큰 = `../../DESIGN.md`.

## 주요 파일
- `src/types.ts` — 백엔드 `schemas.py`를 미러링한 API 타입(계약).
- `src/lib/api.ts` — `fetchJSON<T>()` 제네릭 헬퍼. 실패 throw, 성공 시 T 추론. `api.getHealth`/`api.sendMessage`.
- `src/App.tsx` — 채팅 상태 머신(messages/input/loading/error) + health 배지. 4상태(empty/loading/error/data).
- `src/styles.css` — DESIGN.md 토큰만 사용(`:root` 변수). Pretendard 본문, JetBrains Mono 숫자.
- `index.html` — Pretendard/JetBrains Mono CDN 로드.

## 컨벤션
- 모든 네트워크 호출은 `fetchJSON<T>()` 경유 — raw `fetch().then(r=>r.json())` 금지(타입 any 회피).
- URL path param은 `encodeURIComponent`(현재 path param 없음, 추가 시 적용).
- 색·간격·반경은 `styles.css`의 토큰 변수만. 임의 값(`13px`, 임의 hex) 금지.

## 외부 의존성
react, react-dom, vite, @vitejs/plugin-react, typescript. 백엔드 API `http://localhost:8000`.
