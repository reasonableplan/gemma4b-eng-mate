# ORPO 파인튜닝 — 판단력 천장 올리기

프롬프트로는 못 푸는 **gemma-4b의 문법 판단 천장**(과교정↔과소교정 시소)을, 가중치 수준에서
교정하는 경로. ORPO = SFT + 선호학습을 한 단계로 합친 기법.

## 왜 ORPO인가
우리 실패는 두 방향: ① 멀쩡한 문장 과교정 ② 진짜 오류 놓침/엉뚱한 데 교정.
ORPO는 **chosen(좋은 판단) vs rejected(나쁜 판단)** 쌍으로 학습해 양쪽을 동시에 정렬한다.
`build_dataset.py`의 rejected에 우리가 실제 관측한 #4(until→by 놓침)·#11(정상문장 과교정)을
그대로 박아, 그 실수를 안 하도록 가르친다.

## ⚠️ 하드웨어
- **4B QLoRA 학습 ≈ VRAM 8~10GB** → RTX 4050 6GB로는 **학습 불가**.
- **학습은 무료 Colab T4(16GB)**, **추론은 로컬 6GB**(GGUF로 받아 Ollama).

## 파이프라인
```
1. python build_dataset.py            # preference.jsonl 생성 (로컬, 가벼움)
2. Colab T4 업로드 + train_orpo.py     # Unsloth ORPO 학습 → GGUF export
3. (로컬) GGUF 받아서:
   ollama create english-buddy -f Modelfile   # FROM ./english-buddy-orpo.gguf
   backend/.env 에 CHAT_MODEL=english-buddy
4. python ../../../  같은 12케이스 재측정으로 baseline 대비 판단 개선 확인
```

## 파일
- `build_dataset.py` — 선호 데이터셋(현재 ~21쌍, 시드). 실전엔 W&I+LOCNESS 등으로 수백 쌍 권장.
- `train_orpo.py` — Colab/Unsloth ORPO 학습 스크립트(셀 단위). 버전 변동 가능 — 깨지면 핀 조정.

## 데이터 키우기 (개선 포인트)
- 현재 21쌍은 **개념검증(PoC)** 수준. 실효는 수백~수천 쌍에서.
- 확장: 공개 GEC(W&I+LOCNESS, cLang-8)로 correction 쌍 대량 생성 + "natural" 음성 샘플 추가.
- 또는 강한 모델(클라우드)로 우리 포맷의 chosen/rejected를 distill 생성.

## 기대치 (정직하게)
- ORPO는 판단 정렬을 **개선**하지 천장을 무한정 올리진 않음. 4B는 4B.
- 데이터 품질·양이 성패를 가름. PoC로 효과 신호 확인 후 데이터 투자 결정 권장.
