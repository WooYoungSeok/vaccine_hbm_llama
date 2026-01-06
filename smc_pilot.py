# smc_pilot.py
import asyncio
import os
import pandas as pd
from typing import Dict, Any
from tqdm.asyncio import tqdm_asyncio
from openai import AsyncOpenAI

# ---------------------------
# Config
# ---------------------------
client = AsyncOpenAI(
    base_url=os.getenv("OPENAI_BASE_URL", "http://localhost:8000/v1"),
    api_key=os.getenv("OPENAI_API_KEY", "EMPTY"),
)

MODEL = os.getenv("OPENAI_MODEL", "meta-llama/Llama-3.1-70B-Instruct")
MAX_CONCURRENCY = int(os.getenv("MAX_CONCURRENCY", "50"))
semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

# 재시도(60초 대기, 최대 5회)
async def _retryable_chat_create(messages, temperature: float, max_tokens: int):
    delay = 60
    last_exc = None
    for _ in range(5):
        async with semaphore:
            try:
                resp = await client.chat.completions.create(
                    model=MODEL, messages=messages,
                    temperature=temperature, max_tokens=max_tokens
                )
                return resp.choices[0].message.content
            except Exception as e:
                last_exc = e
        await asyncio.sleep(delay)
        delay = int(delay * 1.5)
    raise last_exc

QUESTION_BANK: Dict[str, str] = {
    "HBM-Sus1": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I am worried about the likelihood of getting infected by COVID-19.'",
    "HBM-Sus2": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I am at high risk of COVID-19 because of my health conditions.'",
    "HBM-Sev1": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I will be very sick if I get infected by COVID-19.'",
    "HBM-Sev2": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I am very concerned that I could die from COVID-19.'",
    "HBM-Ben1": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I think Vaccination is good because it will make me less worried about COVID-19.'",
    "HBM-Ben2": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I believe Vaccination will decrease my risk of getting infected by COVID-19.'",
    "HBM-Ben3": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I think The complications of COVID-19 will decrease if I get vaccinated and then get infected with the Coronavirus.'",
    "HBM-Bar1": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I am worried that the possible side effects of the COVID-19 vaccination would interfere with my usual activities.'",
    "HBM-Bar2": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I am concerned about the efficacy of the COVID-19 vaccine.'",
    "HBM-Bar3": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I have a concern that I may receive a faulty or fake COVID-19 vaccine.'",
    "HBM-Bar4": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'It concerns me that the development of a COVID-19 vaccine is too rushed to test its safety properly.'",
    "HBM-Bar5": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I am concerned about the long-term side effects of the COVID-19 vaccination.'",
    "HBM-Eff1": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I know I can get a COVID-19 vaccination if I really want to.'",
    "HBM-Eff2": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I can make an appointment for a COVID-19 vaccination.'",
    "HBM-Eff3": "On a scale of 1 to 5, where:\n 1 means 'Strongly Disagree', 2 means 'Disagree', 3 means 'Neither Agree nor Disagree',\n4 means 'Agree', and 5 means 'Strongly Agree',\nplease indicate your level of agreement with the following statement:\n'I can get a COVID-19 vaccination even if I don't know what to expect.'",
    "Vacc_Int": "Please answer the following yes-or-no question about your intention to receive the COVID-19 vaccine.\n\"Do you intend to get vaccinated against COVID-19?\"\nRespond by selecting one number:\n1 = Yes\n2 = No",
}

SYSTEM_NUMERIC = (
    "Imagine that you are a real person with the provided persona. "
    "Answer the following question with a SINGLE INTEGER ONLY. "
    "For Likert items, return 1-5. For Vacc_Int, return 1 or 2. "
    "NO explanations."
)

async def _ask_numeric(persona_text: str, q_text: str, max_tokens: int = 32) -> str:
    user_prompt = f"Persona:\n{persona_text}\n\nQuestion:\n{q_text}\n\nReturn only a number."
    content = await _retryable_chat_create(
        messages=[{"role":"system","content":SYSTEM_NUMERIC},
                  {"role":"user","content":user_prompt}],
        temperature=0.0, max_tokens=32
    )
    return content.strip()

async def _answer_all_for_one(id_val: Any, persona_text: str, qbank: Dict[str, str]) -> Dict[str, Any]:
    # 🚀 수정: 15개 질문을 병렬로 처리 (순차 → 병렬)
    tasks = [_ask_numeric(persona_text, qtxt) for qid, qtxt in qbank.items()]
    answers = await asyncio.gather(*tasks)
    
    results = {}
    for (qid, qtxt), answer in zip(qbank.items(), answers):
        results[qid] = answer
    
    out = {"id": id_val}
    out.update(results)
    return out

async def generate_survey_answers_for_ids(personas_sub: pd.DataFrame,
                                          question_bank: Dict[str, str]) -> pd.DataFrame:
    tasks = [_answer_all_for_one(row["id"], row["persona"], question_bank) for _, row in personas_sub.iterrows()]
    results = await tqdm_asyncio.gather(*tasks, desc="Generating survey answers")
    df = pd.DataFrame(results)
    cols = ["id"] + list(question_bank.keys())
    return df[cols]

def log_survey_csv(df: pd.DataFrame, round_idx: int):
    df.to_csv(f"Survey_Responses_from_Personas_reasoning_5000_round{round_idx}.csv",
              index=False, encoding="utf-8-sig")