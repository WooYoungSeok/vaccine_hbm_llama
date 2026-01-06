#!/bin/bash
# quick_speed_boost.sh
# 서버 재시작 없이 즉시 속도 향상

echo "======================================"
echo "즉시 속도 향상 (재시작 불필요)"
echo "======================================"
echo ""

# 현재 설정
echo "현재 설정:"
echo "  MAX_CONCURRENCY: ${MAX_CONCURRENCY:-50}"
echo "  BATCH_SIZE: ${BATCH_SIZE:-5000}"
echo ""

# 최적화 설정
echo "최적화 설정:"
echo "  MAX_CONCURRENCY: 200 (4배 증가!)"
echo "  BATCH_SIZE: 5000 (유지)"
echo ""

echo "예상 효과:"
echo "  - 처리 속도: 30-50% 향상"
echo "  - 5000 샘플: 60분 → 35-40분"
echo ""

read -p "적용하고 실행하시겠습니까? (y/n): " apply
if [ "$apply" != "y" ]; then
    echo ""
    echo "수동 적용 방법:"
    echo "  export MAX_CONCURRENCY=200"
    echo "  python3 main_optimized.py"
    exit 0
fi

echo ""
echo "환경 변수 설정 중..."
export MAX_CONCURRENCY=200
export BATCH_SIZE=5000
export OPENAI_BASE_URL="http://localhost:8000/v1"
export OPENAI_API_KEY="EMPTY"
export OPENAI_MODEL="meta-llama/Llama-3.1-70B-Instruct"

echo "✓ 설정 완료"
echo ""

# 실행 모드 선택
echo "실행 모드:"
echo "  1) 테스트 (500 샘플) - 약 3-5분"
echo "  2) 중간 (2000 샘플) - 약 15-20분"
echo "  3) 전체 (5000 샘플) - 약 35-40분"
read -p "선택 (1-3): " mode

case $mode in
    1) export SAMPLE_N=500 ;;
    2) export SAMPLE_N=2000 ;;
    3) export SAMPLE_N=5000 ;;
    *)
        echo "기본값 500 사용"
        export SAMPLE_N=500
        ;;
esac

export SAMPLE_MODE="head"

echo ""
echo "======================================"
echo "실행 시작"
echo "======================================"
echo "  샘플 수: $SAMPLE_N"
echo "  동시성: $MAX_CONCURRENCY"
echo ""

# 시작 시간
start_time=$(date +%s)

# 실행
python3 main_optimized.py

# 종료 시간
end_time=$(date +%s)
elapsed=$((end_time - start_time))
minutes=$((elapsed / 60))
seconds=$((elapsed % 60))

echo ""
echo "======================================"
echo "완료!"
echo "======================================"
echo "소요 시간: ${minutes}분 ${seconds}초"
echo ""

# GPU 상태 표시
echo "최종 GPU 상태:"
nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader
