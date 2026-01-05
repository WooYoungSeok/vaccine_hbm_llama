#!/bin/bash
# quick_start_optimized.sh
# 메모리 최적화 버전 실행 가이드

echo "======================================"
echo "메모리 최적화 버전 실행 스크립트"
echo "======================================"
echo ""

# 1. 환경 변수 설정
echo "1. 환경 변수 설정 중..."
export MAX_CONCURRENCY=10
export BATCH_SIZE=500
export OPENAI_BASE_URL=${OPENAI_BASE_URL:-"http://localhost:8000/v1"}
export OPENAI_API_KEY=${OPENAI_API_KEY:-"EMPTY"}
export OPENAI_MODEL=${OPENAI_MODEL:-"meta-llama/Llama-3.1-8B-Instruct"}

echo "   MAX_CONCURRENCY: $MAX_CONCURRENCY"
echo "   BATCH_SIZE: $BATCH_SIZE"
echo ""

# 2. Python 패키지 확인
echo "2. 필수 패키지 확인 중..."
python3 -c "import psutil" 2>/dev/null || {
    echo "   psutil 설치 필요: pip install psutil"
    exit 1
}
echo "   ✓ 패키지 확인 완료"
echo ""

# 3. 메모리 상태 확인
echo "3. 현재 메모리 상태:"
free -h | head -2
echo ""

# 4. 실행 옵션 선택
echo "4. 실행 모드를 선택하세요:"
echo "   1) 테스트 모드 (500 샘플)"
echo "   2) 중간 모드 (2000 샘플)"  
echo "   3) 전체 모드 (5000 샘플)"
read -p "선택 (1-3): " mode

case $mode in
    1)
        SAMPLE_N=500
        ;;
    2)
        SAMPLE_N=2000
        ;;
    3)
        SAMPLE_N=5000
        ;;
    *)
        echo "잘못된 선택. 기본값(500) 사용"
        SAMPLE_N=500
        ;;
esac

echo ""
echo "5. 실행 시작 (샘플 수: $SAMPLE_N)"
echo "======================================"
echo ""

# SAMPLE_N을 환경 변수로 전달
export SAMPLE_N=$SAMPLE_N
export SAMPLE_MODE="head"

# 실행
python3 main_optimized.py

echo ""
echo "======================================"
echo "실행 완료!"
echo "======================================"
