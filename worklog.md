# 작업일지 — english-rag

## 2026-06-18

### 구축
- 비즈니스 어휘+문법 영어 몰입 RAG. FastAPI(backend) + Vite/React/TS(frontend) + Ollama(gemma3:4b 생성, bge-m3 임베딩) + Chroma.
- 코드 스타일: backend=code-hijack `fastapi-v3`, frontend=code-hijack `hermes`. UI=DESIGN.md 토큰.
- 시드 코퍼스(비즈니스 예문 30개)로 end-to-end 동작 확인. 한국어 질문 → 영어 답변(몰입) + RAG 근거 인용.

### 평가 (gstack + harnessai)
- harnessai: ha-verify ✅(tsc clean, import OK / test·lint 인프라 부재) · ha-smoke ✅(백·프론트 HTTP 200) · ha-review ✅ **APPROVE**(BLOCK 0, WARN 1=FP).
- gstack: qa-only ⚠️ **90/100** · design-review ✅ **9/10**(DESIGN.md 토큰 준수).
- harness 인프라 셋업됨: AGENTS.md(루트/backend/frontend) + docs/harness-plan.md(fastapi+react-vite 프로파일).

### 발견된 결함 3건
1. [High] CORS origin 불일치 — `127.0.0.1:5173`에서 앱 死(badge offline). `allow_origins`가 `localhost`만 허용.
2. [Med] 응답 ~45초 + 정적 "Thinking…" — 스트리밍/진행표시 없음(6GB 실측 레이턴시).
3. [Low] 마크다운 미렌더 — 답변에 `**bold**` 그대로 노출.

### 결정
- 재생성(하네스 풀 파이프라인) 대신 **직접 수정** 선택. 이유: 세 결함 모두 국소적·비구조적이고 코드는 이미 ha-review APPROVE. 재생성은 검증된 코드를 버려 동일 결과를 재생산하는 손해.
- 하네스 파이프라인은 **신규 기능**(퀴즈 모드, 실데이터 인제스트) 추가 시 사용 예정.

### 수정 작업 (완료)
- [x] CORS: `config.cors_origins`로 localhost + 127.0.0.1 둘 다 허용 → preflight 200 + allow-origin 헤더 검증.
- [x] 마크다운: App.tsx `renderInline`(의존성 0, XSS-safe) **bold**/*italic*/`code` → `<strong>` 렌더, 리터럴 `**` 제거 검증.
- [x] 스트리밍: `ollama_client.chat_stream` + `rag.generate_stream` + `/api/chat/stream` SSE + api.ts `streamChat` → 8초 내 부분 렌더(전 45초 정지).

### 검증
- API: CORS preflight 200, SSE(sources→token→done) 정상.
- 브라우저(127.0.0.1:5173, 전엔 死): 배지 online, "Leverage" 볼드 렌더, references(5), 점진 스트리밍 확인.
- frontend tsc clean, backend import OK.

### 미커밋
- 수정분은 워킹트리에 있고 아직 커밋 안 함(요청 시 커밋).

### 다음(선택)
- 퀴즈/플래시카드 모드, 실데이터(NGSL/BSL) 인제스트 → `/ha-design`부터 하네스 파이프라인.

## 2026-06-18 — 제품 피벗: RAG 사전 → 대화+교정 파트너

### 배경
- 사용자 실제 의도: "외국인과 일상 대화하듯 채팅 + 내가 틀리면(문법·어색한 표현) 전부 교정".
- 기존 RAG 튜터는 "hello"에도 corpus 예문을 억지 주입("Please follow up with the client") → 부적합.

### 변경
- **시스템 프롬프트**: 대화 파트너 + 모든 오류 교정(❌ 틀림 → ✅ 자연 + 이유) 후 대화 지속. corpus 강제 제거.
- **모드 시스템**(`app/modes.py`): 일상/비즈니스. 모드 추가 = dict 한 줄(확장형). `/api/modes`로 노출.
- **멀티턴 기억**: `ChatRequest.history` + `conversation.py`가 `[system]+최근 12턴+message` 조립(이전 stateless).
- **RAG 제거**: `rag.py`/`ingest.py` 삭제, chromadb·pypdf 의존성 제거, config의 embed/chroma/data 설정 제거. (시드 데이터는 향후 단어연습 모드용으로 보존.)
- 프론트: 모드 선택 바, history 전송, sources UI 제거, 타이틀 "English Buddy".

### 검증
- `/api/modes` → [일상, 비즈니스]. "hello?" → 대화체("✅ Sounds natural! Hi there!...") — 사전식 X.
- 오류문장 → ❌→✅ 다중 교정 + 대화 지속. 멀티턴 history로 직전 맥락 반영 확인.
- 브라우저: 모드 버튼·교정 렌더·스트리밍 동작. frontend tsc clean, backend import OK.

### 미반영
- README는 아직 RAG 기준(갱신 필요). 수정분 미커밋.
- 추가 모드 후보(한 줄씩): 여행 / 면접 / 토론(의견).

## 2026-06-18 — 교정 품질 튜닝 (20턴 + 12케이스 반복 테스트)

### 테스트 방법
- 학습자 역할로 일상/비즈니스 각 10턴 대화 + 진단용 12케이스(놓친 오류 9 + 정상문장 2 + 한국어 1) 단발.

### 발견 & 시도 (순서대로)
1. 초기 프롬프트("모든 오류 교정") → 오류는 잘 잡으나 **정상문장 과교정**("Hi!"도 리라이트), 한국어를 ❌로 프레이밍.
2. 프롬프트 완화("애매하면 통과") → 과교정 해결됐으나 **오류 9개 중 5개 놓침**(역효과). + `PART 1` 헤더 echo, `💬` 영어 누수.
3. 프롬프트 정밀화(오류 유형 명시 + 💬는 한국어만) → **오류 9/9 회복**, 단 정상문장 2개(#10 💬누수, #11 과교정)는 여전히 실패.
4. **temperature 0.2 + repeat_penalty 1.2** (기본 1.0이 창의모드라 포맷 흔들림의 주범) → 오류 9/9 유지, 정상문장 2개는 여전히 실패. **킵.**
5. **모델 비교**: qwen3.5:4b는 정상문장 2개는 잘하나 **일부 입력에 빈 답(추론형이 4096 컨텍스트 소진)** + 장황 + 체감 느림 → 부적합. gemma 종합 승.
6. **few-shot 3개 + 길이제한** → 정상문장 #10·#11 **해결**, 그러나 오류 5개 재차 놓침(관대 쪽으로 또 튕김).

### 결론 (근본 원인)
프롬프트를 엄격↔관대 어디로 기울여도 **과교정↔과소교정**이 시소처럼 맞바뀜.
→ 포맷 문제가 아니라 **gemma-4b의 "이 문장이 틀렸나" 문법 판단력 천장**. 6GB 4B의 한계.

### 최종 결정 (사용자: "gemma로 계속")
- 교정 튜터에선 **오류 놓침 > 과교정** 이 더 나쁨(학습 자체가 안 됨) → **strict 채택**.
- 최종 설정: **gemma3:4b + temperature 0.2 + repeat_penalty 1.2 + strict 프롬프트(오류 유형 명시, 1~3문장)**.
- 트레이드오프 수용: 오류는 대부분 잡되 가끔 엉뚱한 데를 짚거나 멀쩡한 문장을 살짝 고침(확률적).
- 향후 판단력 천장을 풀고 싶으면: qwen3:8b(5.2GB, 더 큰 판단력) 또는 JSON `format` 구조화 출력 검토.

## 2026-06-18~19 — 기법 리서치 + DSPy + 구조화 출력(2단계) 도입

### 리서치 (프롬프트 너머 강화법)
- LLM 강화 5레버: ①입력/컨텍스트 ②가중치(파인튜닝) ③디코딩 ④도구/하네스 ⑤test-time.
- 파인튜닝 계열(QLoRA/SFT/ORPO·DPO/증류/QAT), DSPy(프롬프트 자동최적화), 구조화 디코딩(Outlines/GBNF/Ollama format), 도구(LanguageTool) 등.
- 6GB 제약: 4B QLoRA 학습은 8~10GB 필요 → 로컬 학습 불가, Colab 학습→로컬 추론.
- QAT 모델 `gemma3:4b-it-qat` 받아둠(추론용 품질 카드, 미적용).

### DSPy 자동 최적화 (experiments/dspy_optimize.py)
- 구조화 signature(message→feedback_type/correction/reply) + 19개 라벨 + 자동채점(과/과소교정 점수화).
- BootstrapFewShot: **baseline 75% → 83.3%** (손튜닝 0). 구조화 출력이 짧아 ~1분.
- 교훈: 최적화는 평가셋이 연료. few-shot 자동 선별이 효과. (지시문까지는 MIPRO 필요.)

### 구조화 출력 2단계 엔진 (B 채택) — 핵심 변경
- **문제**: 자유텍스트 `❌/✅/💬`를 모델이 포맷 → 💬 누수·헤더 echo·(JSON 제약 시) 쓰레기 폭주.
- **해결**: 2단계.
  - Phase1 `_analyze`: 짧은 구조화 JSON(`feedback_type/corrections/english`)을 Ollama `format`으로 강제(temp 0). 긴 자유텍스트는 스키마에 안 넣음(그게 쓰레기 원인).
  - Phase2 `_generate_reply`: 자유텍스트 답변(스키마 없음 → 항상 깨끗).
  - 한국어 판별은 **Python 한글 정규식**으로 라우팅(LLM 오분류 우회) → 💬 보장.
  - 백엔드가 `❌/✅/💬` 포맷을 **결정론적으로 조립**.
- **결과(12케이스)**: 포맷 **12/12 완벽**(누수·echo·쓰레기 0). 판단력은 여전히 gemma 천장(#4 오류 놓침, #11 가벼운 과교정).
- 파일: modes.py(FEEDBACK_SCHEMA/feedback_prompt/reply_prompt), conversation.py(2단계), ollama_client.chat(format 인자), chat_stream 제거. 프론트 무변경(SSE 완성본 1회 emit).
- 트레이드오프: 토큰 스트리밍 빠짐(완성 후 표시). 추후 "피드백 먼저+답변 스트리밍" 2-emit로 복원 가능.

### 미반영
- 변경분 미커밋(구조화 엔진·DSPy 실험·QAT). README는 갱신됨.
- 사소한 흠: 가끔 reason 끝에 JSON 조각 leak(#9 `}],`). 판단력은 ORPO 파인튜닝이 정공법.

## 2026-06-20 — 렌더링 버그 정리 + LanguageTool 하이브리드(검출) 도입

### 실행·테스트
- 앱 기동 검증: Ollama 0.30.10 + gemma3:4b, 백(8000)/프론트(5173) 정상. 일상·비즈니스 각 7턴 학습자 역할 대화로 교정 품질 확인.
- API 계약 갱신: README가 옛 `{message,mode,history[]}` 기준 → 실제는 서버 세션(`session_id`). 세션 엔드포인트(POST/GET/DELETE `/api/sessions`) + SSE 형식 + health 스키마 + 동작 예시(python)로 README 수정.

### 렌더링 버그 4건 수정 (`conversation.py` `_feedback_text`)
- 원인 전부 "모델 천장"이 아니라 **렌더링 가드 부재** → 화면에 깨진 출력 누수.
1. `💬 In English: ""` — 영어를 korean으로 오분류 + english 빈 값 → english 비면 생략.
2. `✅ ****` — 교정 필터가 `wrong`만 보고 빈 `fixed` 통과 → `fixed`도 non-empty 요구.
3. 거짓 `✅ Sounds natural!` — 위 빈 교정 거른 뒤 `correction`인데 0개면 fall-through → "" 반환으로 차단.
4. `}],` reason 누수 — gemma가 reason **문자열 값 안에** JSON 조각 흘림(파싱은 통과) → `_clean_field`(`_JSON_TAIL` 정규식)로 필드 끝 JSON 꼬리 제거.
- 결과: 추한 아티팩트 3종(`****`,`}],`,빈 💬) 전부 제거. 진짜 교정·한국어 힌트·정상문장 유지.

### LanguageTool 하이브리드 (검출 정확도 = gemma 천장 정공법)
- 컨셉: "오류 찾기"를 규칙엔진(LanguageTool)에 아웃소싱, gemma는 잘하는 설명·대화만. (지금 앱은 사실 RAG 아님 — `main.py` 명칭·`ollama_client.embed_texts`는 잔재/죽은 코드.)
- 검증: Java OpenJDK 17.0.18 보유 / `language_tool_python` 3.4.0 + LanguageTool 6.8 오프라인 구동(최초 1회 ~260MB, 이후 무인터넷). Java≥17 요구 충족.
- PoC: gemma가 놓친 `informations`·`explain me`·`familys`를 LT가 잡음. 단 노이즈 2종 — 대소문자 잔소리(룰 off로 해결), 고유명사 스펠 오탐(`busan→Susan`).
- **고유명사 결정(사용자: 스마트 필터)**: TYPOS 규칙 매치인데 첫 제안이 대문자면 고유명사 오탐으로 보고 스킵. → `goed/familys`(소문자 제안)는 잡고 `busan`(대문자 제안)은 스킵.

### 구현 (merge 방식)
- 신규 `app/grammar.py`: `GrammarChecker`(LanguageTool 래퍼, 노이즈 룰 off + 스마트 필터), `@lru_cache get_grammar_checker()`. Java 서버는 `main.py` lifespan에서 부팅 시 워밍·종료 시 close.
- `conversation.py` `_analyze_merged`: gemma 1콜 + LT를 `asyncio.gather`(LT는 `to_thread`)로 동시 실행 → `_merge_corrections`로 합집합·중복제거(LT 주, gemma 보조). 한국어는 LT 스킵. LT 실패는 gemma-only로 graceful.
- `requirements.txt`에 `language_tool_python>=2.8` 추가.

### A/B 실측: focused gemma ×4 vs LT 하이브리드 (라벨 10문장)
- **A=LT 하이브리드: recall 9/10(90%), 오탐 4, 1.9s/턴.**
- B=focused gemma 4콜(시제/일치/전치사/명사): recall 8/10(80%), 오탐 11, 6.1s/턴.
- **A가 3축 전부 우세.** 결정타: B는 **focused 프롬프트의 예시(goed→went 등)를 입력에 없는데도 "오류"로 환각** → 오탐 폭증. 비결정성도 그대로. → 검출은 LT 하이브리드 확정.

### gemma 기여 보수화 (오탐 더 감축)
- A 오탐 4개는 전부 gemma 쪽(LT는 0). 전부 "more natural/formal" 류 **스타일 취향**.
- `_is_style_nitpick`: gemma 교정의 reason에 스타일 마커 있고 문법 마커(tense/plural/preposition…) 없으면 버림 → 문법 언급 있으면 보존.
- 결과: `need→require`·`could you please→can you`(FP) 제거, gemma 유일 진짜 catch `responsible to→for`(reason="preposition") 유지. 단위+라이브 검증 통과.

### 최종 상태
- 검출 = LT(결정론적·오탐0) + gemma(문맥, 스타일 보수화) 병합. 대화·번역 = gemma. 속도 ~2s/턴(LT는 대화와 병렬).
- 변경 파일: `app/grammar.py`(신규), `conversation.py`, `main.py`, `requirements.txt`, `README.md`. 미커밋(현재 git repo 아님). 백엔드 가동 중.
- 남은 것: `recommend→recommended`는 LT·gemma 둘 다 못 잡음(향후 과제). 프론트 체감 테스트 미실시.

### 고유명사 스펠 오탐 수정 (allow-list, B+C)
- 문제: 대화 녹화 중 발견 — LT 스펠 검사가 사용자 이름 `juwon`을 `won`으로 "교정". 기존 스마트 필터는 **제안이 대문자일 때만**(busan→Susan) 스킵 → 1순위 제안이 소문자인 이름(`juwon→won`, `jiwon→won`)은 빠져나감.
- 검증: 한국 이름·지명 9개 실측. `busan/seoul/gangnam/incheon` 등은 기존 필터가 처리(대문자 제안), `juwon/jiwon`만 누수. `goed`(God 제안)·`familys` 등 진짜 오타와 휴리스틱만으론 구분 불가 결론. LT 래퍼에 per-word 네이티브 무시 API 없음(`disable_spellchecking` 전체뿐) → 클라 측 allow-list가 정석.
- 방법 비교: A(네이티브 사전) 불가 / **B(allow-list 필터)** 채택 / **C(한국 인명·지명 시드)** 결합 / D(대문자-재검사)는 juwon 미해결 / E(NER)·F(gemma 분류)는 과함·비결정. G(프론트 "사전 추가" UX)는 정답이나 범위 큼 → 향후.
- 구현(4파일): `config.py`(`ignore_words` + `.env IGNORE_WORDS`), `grammar.py`(`_PROPER_NOUN_SEED` 52개=성씨+지명+흔한 given name, TYPOS 매치가 allow-list에 있으면 스킵), `conversation.py`(**gemma 교정에도 동일 allow-list** — LT 필터가 gemma 경로는 못 막으므로), `.env.example`.
- 검증(라이브): `hi i am juwon` → ✅ Sounds natural!(전엔 ❌ juwon→won), `jiwon lives in busan` → 깨끗, `goed/familys` → 그대로 교정. LT+gemma 양쪽 경로 커버.
- 한계: allow-list는 등록된 단어만 — 미등록 새 이름은 1회 플래그(.env 추가로 영구 해결). 시드에 진짜 영단어 오타와 겹치는 단어는 넣지 않음.

### 공개 + 리브랜드 (English Buddy → eng-mate)
- GitHub 공개: `reasonableplan/gemma4b-eng-mate` (public). `.gitignore`에 `*.sqlite3` 추가해 대화 DB 제외 후 푸시.
- 제품명 통일: README/AGENTS/프론트 타이틀·헤더(`index.html`, `App.tsx`)/백엔드 FastAPI title·docstring을 `eng-mate`로 교체. (이 worklog의 과거 "English Buddy" 기록 라인 및 ORPO 노트북 제목은 history/실험 산출물이라 보존.)
