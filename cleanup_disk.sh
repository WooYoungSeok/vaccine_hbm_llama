#!/bin/bash
# quick_cleanup.sh
# 즉시 공간 확보 (70B 모델 유지)

echo "======================================"
echo "즉시 디스크 공간 확보"
echo "======================================"
echo ""

echo "현재 상태:"
df -h / | grep -v Filesystem
echo ""

echo "공간을 확보할 항목:"
echo "  1. pip 캐시: ~6GB"
echo "  2. Python 캐시 파일: ~500MB"
echo "  3. 임시 파일: ~200MB"
echo ""
echo "예상 확보: ~7GB"
echo ""

read -p "진행하시겠습니까? (y/n): " proceed
if [ "$proceed" != "y" ]; then
    echo "취소되었습니다."
    exit 0
fi

echo ""
echo "1. pip 캐시 정리 중..."
rm -rf ~/.cache/pip
echo "   ✓ 완료 (~6GB 확보)"

echo ""
echo "2. Python 캐시 파일 정리 중..."
find ~/vaccine_hbm_llama -name "*.pyc" -delete 2>/dev/null
find ~/vaccine_hbm_llama -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
find ~/llm_tutee_tutor -name "*.pyc" -delete 2>/dev/null
find ~/llm_tutee_tutor -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
echo "   ✓ 완료"

echo ""
echo "3. 임시 파일 정리 중..."
find /tmp -user $(whoami) -type f -delete 2>/dev/null
echo "   ✓ 완료"

echo ""
echo "4. apt 캐시 정리 (sudo 필요, 선택)..."
read -p "   apt 캐시도 정리하시겠습니까? (sudo 필요) (y/n): " apt_clean
if [ "$apt_clean" == "y" ]; then
    sudo apt-get clean
    echo "   ✓ 완료 (~1-2GB 추가 확보)"
fi

echo ""
echo "======================================"
echo "정리 완료!"
echo "======================================"
echo ""
df -h / | grep -v Filesystem
echo ""

available=$(df -BG / | tail -1 | awk '{print $4}' | sed 's/G//')
echo "확보된 공간: ${available}GB"

if [ "$available" -gt "5" ]; then
    echo ""
    echo "✓ 충분한 공간이 확보되었습니다!"
    echo ""
    echo "이제 다음을 실행하세요:"
    echo "  ./start_vllm_70B_no_compile.sh"
else
    echo ""
    echo "⚠️  공간이 여전히 부족합니다."
    echo ""
    echo "추가 옵션:"
    echo "  1) --enforce-eager로 실행 (디스크 불필요)"
    echo "     ./start_vllm_70B_no_compile.sh"
    echo ""
    echo "  2) 또는 관리자에게 디스크 확장 요청"
fi