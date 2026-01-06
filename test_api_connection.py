#!/usr/bin/env python3
# test_api_connection.py
# API 연결 테스트 스크립트

import os
import asyncio
from openai import AsyncOpenAI

async def test_connection():
    """API 연결 및 기본 추론 테스트"""
    
    # 환경 변수 확인
    base_url = os.getenv("OPENAI_BASE_URL", "http://localhost:8000/v1")
    api_key = os.getenv("OPENAI_API_KEY", "EMPTY")
    model = os.getenv("OPENAI_MODEL", "meta-llama/Llama-3.1-70B-Instruct")
    
    print("=" * 60)
    print("API 연결 테스트")
    print("=" * 60)
    print(f"BASE_URL: {base_url}")
    print(f"API_KEY: {api_key}")
    print(f"MODEL: {model}")
    print()
    
    # 클라이언트 생성
    client = AsyncOpenAI(
        base_url=base_url,
        api_key=api_key,
    )
    
    # 1. 모델 리스트 확인 (vLLM이 실행 중이면 응답함)
    print("1. 서버 상태 확인 중...")
    try:
        # 간단한 완성 요청으로 테스트
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Say 'Hello'"}],
                max_tokens=10,
                temperature=0.0
            ),
            timeout=10.0  # 10초 타임아웃
        )
        print("✓ 서버 연결 성공!")
        print(f"  응답: {response.choices[0].message.content}")
        print()
        
    except asyncio.TimeoutError:
        print("❌ 타임아웃: 서버가 응답하지 않습니다 (10초 초과)")
        print()
        print("해결 방법:")
        print("1. vLLM 서버가 실행 중인지 확인:")
        print("   ps aux | grep vllm")
        print()
        print("2. vLLM 서버를 시작:")
        print("   vllm serve meta-llama/Llama-3.1-8B-Instruct --port 8000")
        print()
        return False
        
    except Exception as e:
        print(f"❌ 연결 실패: {e}")
        print()
        print("해결 방법:")
        print(f"1. BASE_URL 확인: {base_url}")
        print("2. vLLM 서버 포트 확인 (기본: 8000)")
        print("3. 방화벽 설정 확인")
        print()
        return False
    
    # 2. 실제 페르소나 생성 테스트
    print("2. 페르소나 생성 테스트...")
    test_prompt = """Based on the information below, create a user persona that best captures the user's behavioral characteristics.
Describe the persona in one paragraph, using the first person ("I").

sex: Male, age: 45, education: Bachelor, income: Medium, anxiety: High, 
Perceived susceptibility for covid-19: 4, Perceived severity for covid-19: 4"""
    
    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": test_prompt}],
                max_tokens=200,
                temperature=1.0
            ),
            timeout=30.0  # 30초 타임아웃
        )
        persona = response.choices[0].message.content
        print("✓ 페르소나 생성 성공!")
        print(f"  생성된 페르소나 (처음 100자):")
        print(f"  {persona[:100]}...")
        print()
        
    except asyncio.TimeoutError:
        print("❌ 타임아웃: 페르소나 생성이 너무 오래 걸립니다 (30초 초과)")
        print("  → GPU가 사용 가능한지 확인하세요")
        print("  → nvidia-smi 로 GPU 상태 확인")
        print()
        return False
        
    except Exception as e:
        print(f"❌ 페르소나 생성 실패: {e}")
        print()
        return False
    
    # 3. Survey 답변 테스트
    print("3. Survey 답변 생성 테스트...")
    survey_prompt = f"""Persona:
{persona}

Question:
On a scale of 1 to 5, where 1 means 'Strongly Disagree' and 5 means 'Strongly Agree',
please indicate your level of agreement with the following statement:
'I am worried about the likelihood of getting infected by COVID-19.'

Return only a number (1-5)."""
    
    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "Return only a number from 1 to 5."},
                    {"role": "user", "content": survey_prompt}
                ],
                max_tokens=10,
                temperature=0.0
            ),
            timeout=15.0
        )
        answer = response.choices[0].message.content.strip()
        print("✓ Survey 답변 생성 성공!")
        print(f"  답변: {answer}")
        print()
        
    except asyncio.TimeoutError:
        print("❌ 타임아웃: Survey 답변 생성이 너무 오래 걸립니다")
        print()
        return False
        
    except Exception as e:
        print(f"❌ Survey 답변 생성 실패: {e}")
        print()
        return False
    
    print("=" * 60)
    print("✓ 모든 테스트 통과!")
    print("=" * 60)
    print()
    print("이제 main_optimized.py를 실행할 수 있습니다.")
    return True

if __name__ == "__main__":
    success = asyncio.run(test_connection())
    exit(0 if success else 1)
