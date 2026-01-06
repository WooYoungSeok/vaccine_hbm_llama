#!/usr/bin/env python3
# simple_inference_server.py
# vLLM이 없을 때 사용하는 간단한 OpenAI 호환 inference 서버

import os
import json
import time
import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional
import uvicorn
from transformers import AutoTokenizer, AutoModelForCausalLM

# 설정
MODEL_NAME = os.getenv("MODEL_NAME", "meta-llama/Llama-3.1-70B-Instruct")
PORT = int(os.getenv("PORT", "8000"))
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

print("=" * 60)
print("Simple Inference Server")
print("=" * 60)
print(f"Model: {MODEL_NAME}")
print(f"Device: {DEVICE}")
print(f"Port: {PORT}")
print("=" * 60)
print()

# FastAPI 앱
app = FastAPI(title="Simple Inference Server")

# 전역 변수
model = None
tokenizer = None

# Pydantic 모델
class Message(BaseModel):
    role: str
    content: str

class ChatCompletionRequest(BaseModel):
    model: str
    messages: List[Message]
    temperature: Optional[float] = 1.0
    max_tokens: Optional[int] = 512
    top_p: Optional[float] = 1.0

@app.on_event("startup")
async def load_model():
    """모델 로드"""
    global model, tokenizer
    
    print(f"Loading model: {MODEL_NAME}...")
    try:
        tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        model = AutoModelForCausalLM.from_pretrained(
            MODEL_NAME,
            torch_dtype=torch.float16 if DEVICE == "cuda" else torch.float32,
            device_map="auto" if DEVICE == "cuda" else None,
        )
        
        if DEVICE == "cpu":
            model = model.to(DEVICE)
        
        model.eval()
        print("✓ Model loaded successfully!")
        print()
        
    except Exception as e:
        print(f"❌ Failed to load model: {e}")
        print()
        raise

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "model": MODEL_NAME, "device": DEVICE}

@app.get("/v1/models")
async def list_models():
    """List available models (OpenAI compatible)"""
    return {
        "object": "list",
        "data": [
            {
                "id": MODEL_NAME,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "local",
            }
        ]
    }

@app.post("/v1/chat/completions")
async def chat_completions(request: ChatCompletionRequest):
    """Chat completions endpoint (OpenAI compatible)"""
    
    if model is None or tokenizer is None:
        raise HTTPException(status_code=500, detail="Model not loaded")
    
    try:
        # 메시지를 프롬프트로 변환
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        
        # Llama 3.1 chat template 적용
        prompt = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        # 토큰화
        inputs = tokenizer(prompt, return_tensors="pt").to(DEVICE)
        
        # 생성
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=request.max_tokens,
                temperature=request.temperature,
                top_p=request.top_p,
                do_sample=request.temperature > 0,
                pad_token_id=tokenizer.eos_token_id,
            )
        
        # 디코딩
        generated_text = tokenizer.decode(
            outputs[0][inputs.input_ids.shape[1]:],
            skip_special_tokens=True
        )
        
        # OpenAI 형식 응답
        response = {
            "id": f"chatcmpl-{int(time.time())}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": request.model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": generated_text.strip(),
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": inputs.input_ids.shape[1],
                "completion_tokens": outputs.shape[1] - inputs.input_ids.shape[1],
                "total_tokens": outputs.shape[1],
            }
        }
        
        return JSONResponse(content=response)
        
    except Exception as e:
        print(f"Error during generation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    print("Starting server...")
    print(f"Visit http://localhost:{PORT}/docs for API documentation")
    print()
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=PORT,
        log_level="info"
    )
