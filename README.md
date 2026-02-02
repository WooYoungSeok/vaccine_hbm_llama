# 실행 코드
# 프로젝트 개요

이 프로젝트는 COVID-19 백신 접종 의도를 예측하기 위해 Health Belief Model(HBM)을 활용한 대규모 AI 시뮬레이션 시스템입니다. 메모리 최적화와 배치 처리를 통해 효율적인 데이터 처리를 구현합니다.

## 주요 기능

- **페르소나 생성**: 인구통계학적 정보와 HBM 요소를 기반으로 AI 페르소나 생성
- **설문조사 시뮬레이션**: 생성된 페르소나를 통한 백신 접종 의도 예측
- **반복 개선**: 틀린 예측에 대해 HBM 요소를 개선하고 페르소나를 재생성
- **메모리 최적화**: 대규모 데이터셋 처리를 위한 배치 처리 및 메모리 관리

## 시스템 구성요소

### 핵심 모듈
- `main_optimized.py`: 메인 실행 파일 (메모리 최적화 버전)
- `persona2.py`: 페르소나 생성 모듈
- `smc_pilot.py`: 설문조사 답변 생성 모듈
- `prompt_refine.py`: HBM 요소 개선 모듈

### HBM (Health Belief Model) 요소
- **HBM-Sus**: 코로나19에 대한 인지된 취약성
- **HBM-Sev**: 코로나19에 대한 인지된 심각성  
- **HBM-Ben**: 코로나19 백신의 인지된 이익
- **HBM-Bar**: 코로나19 백신의 인지된 장벽
- **HBM-Eff**: 코로나19 백신에 대한 자기효능감

## 환경 변수 설정

```bash
# 필수 환경 변수
export MAX_CONCURRENCY=50    # 최대 동시 처리 수
export BATCH_SIZE=1000       # 배치 크기
export SAMPLE_N=5000         # 처리할 샘플 수
export SAMPLE_MODE=head      # 샘플링 모드 (head/random)
```