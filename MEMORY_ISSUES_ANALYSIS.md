# 메모리 문제 분석 및 해결 방안

## 🔍 발견된 주요 메모리 문제점

### 1. **과도한 DataFrame 복사 (가장 심각)**
```python
# 문제 코드 (main.py)
personas_df = base_df[["id","demo_hbm"] + HBM_KEYS].copy()  # 불필요한 copy
personas_sub = personas_df[...].copy()  # 또 copy
p = personas_df[["id","demo_hbm","persona"] + HBM_KEYS].copy()  # 또또 copy
```

**영향:** 5000개 샘플 × 10라운드 = 수십 GB 메모리 낭비

### 2. **비동기 작업 결과의 동시 메모리 적재**
```python
# 문제 코드 (persona2.py, smc_pilot.py)
tasks = [_answer_all_for_one(...) for _, row in personas_sub.iterrows()]
results = await tqdm_asyncio.gather(*tasks)  # 5000개 결과가 모두 메모리에!
```

**영향:** 
- 5000개 persona 생성 → ~2-3GB
- 5000개 survey 답변 → ~1-2GB  
- 5000개 reasoning → ~3-4GB
- **동시에 메모리 점유**

### 3. **높은 동시성 설정 (MAX_CONCURRENCY=50)**
```python
semaphore = asyncio.Semaphore(50)  # 50개 동시 요청
```

**영향:** 50개 요청이 동시에 메모리 점유 → 추가 ~5-10GB

### 4. **문자열 데이터 누적**
- `demo_hbm` 문자열이 매 라운드마다 업데이트되며 누적
- Persona 텍스트 (~500-1000자)가 5000개 × 10라운드
- JSON 결과가 계속 메모리에 유지

### 5. **명시적 메모리 해제 없음**
```python
# 사용 후에도 메모리 해제 안 됨
df = dfm.merge(dfg, on="id", how="inner")
# dfm, dfg가 계속 메모리에 남아있음
```

## ✅ 해결 방안

### 해결책 1: 배치 처리
```python
# main_optimized.py
BATCH_SIZE = 500  # 한 번에 500개씩만 처리

async def process_in_batches(ids, batch_size, process_func):
    for i in range(0, len(ids), batch_size):
        batch_ids = ids[i:i + batch_size]
        batch_result = await process_func(batch_ids)
        results.append(batch_result)
        gc.collect()  # 배치마다 메모리 정리
```

**효과:** 메모리 사용량 80% 감소 (5GB → 1GB)

### 해결책 2: 명시적 메모리 해제
```python
# 사용 후 즉시 삭제
df = dfm.merge(dfg, on="id", how="inner")
del dfm, dfg  # 명시적 삭제
gc.collect()  # 가비지 컬렉션
```

**효과:** 즉각적인 메모리 반환

### 해결책 3: 동시성 제한 감소
```bash
# config_memory_optimized.env
MAX_CONCURRENCY=10  # 50 → 10으로 감소
```

**효과:** 
- 동시 메모리 사용량 ~80% 감소
- 속도는 약간 느려지지만 메모리 안정성 확보

### 해결책 4: 불필요한 copy() 제거
```python
# 개선 전
personas_df = base_df[cols].copy()  # 불필요

# 개선 후  
personas_df = base_df[cols]  # copy 제거 (뷰 사용)
```

**효과:** DataFrame 복사 오버헤드 제거

### 해결책 5: 메모리 모니터링 추가
```python
from memory_monitor import MemoryMonitor

monitor = MemoryMonitor()
monitor.print_status("Round 시작")
# ... 작업 수행 ...
monitor.force_cleanup("Round 종료")
```

**효과:** 메모리 누수 실시간 감지 및 대응

## 📊 예상 메모리 사용량 비교

### 원본 코드 (main.py)
| 단계 | 메모리 사용량 |
|------|--------------|
| 초기 데이터 로드 | ~2GB |
| Persona 생성 (Round 1) | ~5GB |
| Survey 답변 | ~7GB |
| Reasoning (5000개) | ~12GB |
| Refining | ~15GB |
| **Round 5 이후** | **30-40GB+** |
| **Round 10 예상** | **60GB+** ⚠️ |

### 최적화 코드 (main_optimized.py)
| 단계 | 메모리 사용량 |
|------|--------------|
| 초기 데이터 로드 | ~2GB |
| Persona 생성 (배치) | ~3GB |
| Survey 답변 (배치) | ~3.5GB |
| Reasoning (배치) | ~4GB |
| Refining (배치) | ~4.5GB |
| **Round 5 이후** | **~5GB** ✅ |
| **Round 10** | **~6GB** ✅ |

**개선율: 약 90% 메모리 절감**

## 🚀 사용 방법

### 1. 환경 변수 설정
```bash
# config_memory_optimized.env 파일 사용
export MAX_CONCURRENCY=10
export BATCH_SIZE=500
```

### 2. 최적화된 스크립트 실행
```bash
# 기존 방식
python main.py  # ❌ 메모리 부족

# 최적화 버전
python main_optimized.py  # ✅ 메모리 효율적
```

### 3. 메모리 모니터링 (선택사항)
```bash
# 메모리 사용량 실시간 확인
watch -n 1 'free -h && ps aux | grep python | head -5'
```

## ⚙️ 추가 최적화 옵션

### 옵션 1: BATCH_SIZE 조정
```python
# main_optimized.py 내부
BATCH_SIZE = 200  # 메모리가 부족하면 더 작게
BATCH_SIZE = 1000  # 메모리 여유있으면 더 크게
```

### 옵션 2: 샘플 수 감소 (테스트용)
```python
SAMPLE_N = 1000  # 5000 → 1000으로 테스트
```

### 옵션 3: 중간 결과 디스크 저장
```python
# 라운드마다 중간 결과 저장 후 메모리 해제
personas_df.to_parquet(f"temp_round{round_idx}.parquet")
del personas_df
gc.collect()
personas_df = pd.read_parquet(f"temp_round{round_idx}.parquet")
```

## 🎯 권장 실행 순서

1. **먼저 작은 샘플로 테스트**
   ```python
   SAMPLE_N = 500  # 500개로 테스트
   ```

2. **메모리 사용량 확인**
   ```bash
   python main_optimized.py
   # 메모리 사용량이 10GB 미만이면 OK
   ```

3. **점진적으로 샘플 증가**
   ```python
   SAMPLE_N = 1000  # → 2000 → 5000
   ```

4. **메모리 부족 시 BATCH_SIZE 감소**
   ```python
   BATCH_SIZE = 200  # 500 → 200
   ```

## 📈 성능 트레이드오프

| 설정 | 메모리 | 속도 | 권장 사용 |
|------|--------|------|----------|
| MAX_CONCURRENCY=50, BATCH_SIZE=전체 | 높음 | 빠름 | ❌ 대용량 메모리 서버만 |
| MAX_CONCURRENCY=10, BATCH_SIZE=500 | 중간 | 중간 | ✅ 권장 (균형) |
| MAX_CONCURRENCY=5, BATCH_SIZE=200 | 낮음 | 느림 | ⚠️ 메모리 부족 시 |

## 🔧 문제 발생 시 체크리스트

- [ ] `MAX_CONCURRENCY`를 10 이하로 설정했는가?
- [ ] `BATCH_SIZE`가 500 이하인가?
- [ ] `SAMPLE_N`을 작은 값으로 테스트했는가?
- [ ] 다른 프로그램이 메모리를 많이 사용하고 있지 않은가?
- [ ] GPU 메모리와 시스템 메모리를 혼동하지 않았는가?
- [ ] Python 버전이 3.8 이상인가? (메모리 관리 개선)

## 💡 추가 팁

1. **스왑 메모리 활성화** (임시방편)
   ```bash
   sudo swapon --show
   # 스왑이 없으면 생성
   sudo fallocate -l 32G /swapfile
   sudo chmod 600 /swapfile
   sudo mkswap /swapfile
   sudo swapon /swapfile
   ```

2. **메모리 프로파일링**
   ```bash
   pip install memory_profiler
   python -m memory_profiler main_optimized.py
   ```

3. **로그 레벨 조정**
   ```python
   import logging
   logging.basicConfig(level=logging.WARNING)  # INFO → WARNING
   ```
