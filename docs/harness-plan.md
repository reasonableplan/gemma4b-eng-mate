---
harness_version: 2
schema_version: 1
project_name: english-rag
created_at: '2026-06-18T06:48:57+00:00'
updated_at: '2026-06-18T06:56:41+00:00'
project_type: 로컬 Ollama 기반 영어학습 RAG (FastAPI + React/Vite)
scale: small
scale_axes:
  user_scale: small
  data_sensitivity: none
  team_size: solo
  availability: standard
  monetization: none
  lifecycle: mvp
user_description_original: 비즈니스 어휘+문법을 영어로만 가르치는 로컬 RAG. Ollama(gemma3:4b 생성, bge-m3
  임베딩)+Chroma. FastAPI 백엔드 + Vite/React/TS 프론트.
profiles:
- id: fastapi
  path: backend/
  status: confirmed
- id: react-vite
  path: frontend/
  status: confirmed
skeleton_sections:
  required:
  - overview
  - stack
  - errors
  - interface.http
  - core.logic
  - tasks
  - notes
  optional:
  - requirements
  - configuration
  - auth
  - persistence
  - integrations
  - state.flow
  - observability
  - deployment
  - test_strategy
  - ci_cd
  - rate_limiting
  - environments
  included:
  - overview
  - requirements
  - stack
  - configuration
  - environments
  - errors
  - interface.http
  - rate_limiting
  - state.flow
  - core.logic
  - deployment
  - test_strategy
  - ci_cd
  - view.screens
  - view.components
  - error_ux
  - tasks
  - notes
pipeline:
  steps:
  - ha-init
  - ha-design
  - ha-plan
  - ha-build
  - ha-verify
  - ha-review
  current_step: reviewed
  completed_steps:
  - ha-init
  - ha-design
  - ha-plan
  - ha-build
  - ha-verify
  - ha-review
  skipped_steps: []
  gstack_mode: manual
verify_history:
- step: ha-verify
  at: '2026-06-18T06:51:42+00:00'
  passed: true
  summary: 'frontend tsc --noEmit clean; backend modules import OK + runtime-verified
    (/api/health, /api/chat). 주의: pytest/ruff/pyright/uv 미설정 — harness toolchain은
    uv/pnpm/src 가정이라 verbatim 실행 시 가짜 FAIL. test/lint 인프라 부재가 실제 결함.'
- step: smoke
  at: '2026-06-18T06:53:47+00:00'
  passed: true
  summary: backend HTTP 200 @ /api/health (uvicorn 부팅 + Ollama 연결 확인); frontend HTTP
    200 @ / (vite ready 283ms, --host 127.0.0.1로 IPv4 바인딩)
- step: ha-review
  at: '2026-06-18T06:56:41+00:00'
  passed: true
  summary: BLOCK 0, WARN 1(FP). dependency-check가 react-dom/client를 flagged하나 react-dom은
    React18 필수 코어 의존성(package.json 명시)으로 FALSE POSITIVE. fail-open 시크릿 없음(인증/시크릿 자체
    부재). 프론트 Pretendard+JetBrains Mono·그라데이션0으로 DESIGN.md 준수. 백엔드 fastapi-v3 컨벤션(X|None,
    keyword-only, Annotated DI, HTTPException+named status) 준수. AI슬롭 0.
redesign_history: []
backups: []
last_activity: '2026-06-18T06:56:41+00:00'
activation_trace:
  ci_cd: lifecycle in [mvp, ga]
  configuration: has.env_config
  core.logic: always
  deployment: has.production_concerns
  environments: has.http_server or has.ui or has.navigation or has.cli_entrypoint
  error_ux: has.ui
  errors: scale.small_or_larger
  interface.http: has.http_server
  notes: always
  overview: always
  rate_limiting: has.http_server
  requirements: scale.small_or_larger
  stack: scale.small_or_larger
  state.flow: has.complex_state
  tasks: always
  test_strategy: lifecycle in [mvp, ga]
  view.components: has.ui and scale.small_or_larger
  view.screens: has.ui
---

# english-rag

## 원본 설명
비즈니스 어휘+문법을 영어로만 가르치는 로컬 RAG. Ollama(gemma3:4b 생성, bge-m3 임베딩)+Chroma. FastAPI 백엔드 + Vite/React/TS 프론트.

## 판단 근거
- 타입: 로컬 Ollama 기반 영어학습 RAG (FastAPI + React/Vite)
- 규모(legacy): small
- 6축:
  - user_scale: small
  - data_sensitivity: none
  - team_size: solo
  - availability: standard
  - monetization: none
  - lifecycle: mvp
- 활성 프로파일: fastapi@., react-vite@frontend/

## 다음 단계
- /ha-design — skeleton 채우기
