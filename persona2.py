# persona2.py
import asyncio
import os   
import pandas as pd
from typing import Any, Iterable, Dict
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

PERSONA_SYSTEM = """Based on the information below, create a user persona that best captures the user’s behavioral characteristics.
Describe the persona in one paragraph, using the first person (“I”).
Include demographics (age, sex, education, income, employ, fam_no, generation).
Include psychology (anxiety, subjective_health).
Include health (influenza, illness).
Reflect HBM (susceptibility, severity, benefits, barriers, self-efficacy) narratively.
Keep it concise and coherent.
"""

async def _generate_single_persona(row_id: Any, demo_hbm: str) -> Dict[str, Any]:
    text = await _retryable_chat_create(
        messages=[
            {"role": "system", "content": PERSONA_SYSTEM},
            {"role": "user", "content": demo_hbm}
        ],
        temperature=1.0,
        max_tokens=1024
    )
    return {"id": row_id, "persona": text.strip()}

async def generate_personas_for_ids(df_ids: pd.DataFrame, ids: Iterable[Any]) -> pd.DataFrame:
    """
    df_ids: columns ["id","demo_hbm"]
    ids: iterable of ids to generate
    returns: DataFrame ["id","persona"]
    """
    id_set = set(str(i) for i in ids)
    sub = df_ids[df_ids["id"].astype(str).isin(id_set)][["id","demo_hbm"]].copy()
    tasks = [_generate_single_persona(row["id"], row["demo_hbm"]) for _, row in sub.iterrows()]
    results = await tqdm_asyncio.gather(*tasks, desc="Generating personas")
    return pd.DataFrame(results)

def log_personas_csv(personas_df: pd.DataFrame, round_idx: int):
    print(f"Logging personas to output_persona_5000_round{round_idx}.csv")
    personas_df.to_csv(f"output_persona_5000_round{round_idx}.csv", index=False, encoding="utf-8-sig")