# 실행 코드
# 1. 서버 시작 (터미널 1)
```bash
chmod +x ./start_vllm_70B_no_compile.sh
./start_vllm_70B_no_compile.sh
```

# 2. 코드 실행 (터미널 2)
```bash
export MAX_CONCURRENCY=50 && export BATCH_SIZE=1000 && export SAMPLE_N=5000 && python3 main_optimized.py
```
# 코드 흐름 (main_optimized.py 기준)

## 1️⃣ 초기화
- **환경 변수 로드**: `config_memory_optimized.env` 파일에서 설정값 불러오기
- **필요 라이브러리 임포트**: `pandas`, `asyncio`, `gc`, `psutil` 등

## 2️⃣ 데이터 준비
- **샘플 로드**: 입력 데이터셋 불러오기 (`SAMPLE_N`만큼)
- **전처리**: 필요한 컬럼 필터링 및 정렬

## 3️⃣ 배치 처리
- **배치 크기 설정**: `BATCH_SIZE`에 따라 데이터 나누기
- **비동기 처리**: 각 배치에 대해 비동기로 작업 수행
   - `async def process(batch)` 함수 호출
   - GPU inference 및 결과 저장

## 4️⃣ 메모리 관리
- **명시적 해제**: 각 배치 완료 후 `del` 및 `gc.collect()` 호출
- **모니터링**: `memory_monitor.py`를 사용해 실시간 메모리 사용량 확인

## 5️⃣ 결과 저장
- **결과 병합**: 모든 배치 결과를 하나의 DataFrame으로 합치기
- **파일 저장**: 최종 결과를 CSV 또는 JSON 파일로 저장

## 6️⃣ 종료
- **리소스 정리**: 모든 작업 종료 후 메모리 및 파일 핸들러 해제
- **로그 기록**: 실행 시간, 메모리 사용량 등 로그 저장
- **결과 확인**: 최적화 성능 비교 및 검증

---
위 코드는 메모리 효율성을 극대화하면서도 대량 데이터를 안정적으로 처리하도록 설계되었습니다.