#!/bin/bash
# start_vllm_70B_no_compile.sh
# 디스크 공간 절약 - compilation 비활성화

echo "======================================"
echo "vLLM 70B (디스크 절약 모드)"
echo "======================================"
echo ""

# 환경 변수
export CUDA_VISIBLE_DEVICES=0,1
export OMP_NUM_THREADS=16
export TOKENIZERS_PARALLELISM=true
export VLLM_WORKER_MULTIPROC_METHOD=spawn

echo "설정:"
echo "  - Compilation: 비활성화 (디스크 절약)"
echo "  - GPU 메모리: 0.95"
echo "  - Tensor Parallel: 2"
echo ""

read -p "시작하시겠습니까? (y/n): " start
if [ "$start" != "y" ]; then
    exit 0
fi

echo ""
echo "서버 시작 중..."
echo ""

# compilation 비활성화로 디스크 공간 절약
vllm serve meta-llama/Llama-3.1-70B-Instruct \
  --host 0.0.0.0 \
  --port 8000 \
  --tensor-parallel-size 2 \
  --max-model-len 8192 \
  --gpu-memory-utilization 0.95 \
  --dtype auto \
  --disable-log-requests \
  --enforce-eager
