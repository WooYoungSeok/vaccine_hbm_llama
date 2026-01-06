# prompt_refine.py
import json
import os
import asyncio
import pandas as pd
from typing import Any, Dict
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

# ---------------------------
# Reasoner
# ---------------------------
REASON_SYSTEM = """You are an evaluation analyst. Given (A) a short demographic+HBM description, (B) the current first-person persona, and (C) a pair of numeric answers (model vs. ground truth) to the same yes/no item about COVID-19 vaccination intention, explain concisely and analytically WHY the model’s persona answered differently from the real respondent.

Requirements:
- Reason at the HBM level (susceptibility, severity, benefits, barriers, self-efficacy), demographics, prior experiences, and plausible context effects.
- Distinguish between (i) persona misalignment, (ii) instruction-following bias / LLM priors, and (iii) wording confounds.
- Output JSON:
  {
    "summary_reason": str,
    "hbm_analysis": { "susceptibility": str, "severity": str, "benefits": str, "barriers": str, "self_efficacy": str },
    "contributing_factors": [str, ...],
    "confidence": number
  }
"""

def _safe_json_loads(s: str) -> Dict[str, Any]:
    s = (s or "").strip()
    try:
        return json.loads(s)
    except Exception:
        start = s.find("{"); end = s.rfind("}")
        if start != -1 and end != -1 and end > start:
            try: return json.loads(s[start:end+1])
            except Exception: pass
        return {
            "summary_reason": s[:800],
            "hbm_analysis": {"susceptibility":"","severity":"","benefits":"","barriers":"","self_efficacy":""},
            "contributing_factors": [],
            "confidence": 0.0
        }

async def _reason_one(demo_hbm: str, persona: str, model_answer: Any, gold_answer: Any, question_text: str) -> Dict[str, Any]:
    user = (
        f"(A) Demographic+HBM:\n{demo_hbm}\n\n"
        f"(B) Persona (first-person):\n{persona}\n\n"
        f"(C) Answers:\n- Model persona answer (1=Yes,2=No): {model_answer}\n- Ground-truth answer (1=Yes,2=No): {gold_answer}\n"
        f"Survey item: {question_text}\n\n"
        "Produce JSON."
    )
    txt = await _retryable_chat_create(
        messages=[{"role": "system", "content": REASON_SYSTEM},
                  {"role": "user", "content": user}],
        temperature=0.2, max_tokens=900
    )
    return _safe_json_loads(txt)

async def run_reason_phase_df(wrong_df: pd.DataFrame) -> Dict[Any, Dict[str, Any]]:
    coros = [
        _reason_one(row["demo_hbm"], row["persona"], row["m"], row["g"],
                    "Do you intend to get vaccinated against COVID-19?")
        for _, row in wrong_df.iterrows()
    ]
    reason_results = await tqdm_asyncio.gather(*coros, desc="Reasoning (wrong-only)")
    return {rid: rjson for rid, rjson in zip(wrong_df["id"].tolist(), reason_results)}

# ---------------------------
# Refiner → HBM5 숫자
# ---------------------------
REFINE_SYSTEM = """You are a careful editor for survey simulation. Based on the diagnostic reason and the provided demographic+HBM and current persona, propose numeric adjustments for the five HBM components (1–5 Likert):
- HBM-Sus (Perceived susceptibility)
- HBM-Sev (Perceived severity)
- HBM-Ben (Perceived benefits)
- HBM-Bar (Perceived barriers)
- HBM-Eff (Self-efficacy)

Rules:
- Output JSON:
  {
    "refined_hbm": {
      "HBM-Sus": number (1-5),
      "HBM-Sev": number (1-5),
      "HBM-Ben": number (1-5),
      "HBM-Bar": number (1-5),
      "HBM-Eff": number (1-5)
    },
    "notes": [str, ...]
  }
- Keep identity anchors intact; change only what the reason justifies.
- Do NOT regenerate persona here; numeric HBM only.
"""

def _clamp_1_5(x):
    try:
        v = float(x)
        if v < 1: v = 1
        if v > 5: v = 5
        return round(v, 2)
    except Exception:
        return None

def _extract_refined_hbm(json_obj: Dict[str, Any]) -> Dict[str, Any]:
    rh = (json_obj or {}).get("refined_hbm", {})
    return {
        "HBM-Sus": _clamp_1_5(rh.get("HBM-Sus")),
        "HBM-Sev": _clamp_1_5(rh.get("HBM-Sev")),
        "HBM-Ben": _clamp_1_5(rh.get("HBM-Ben")),
        "HBM-Bar": _clamp_1_5(rh.get("HBM-Bar")),
        "HBM-Eff": _clamp_1_5(rh.get("HBM-Eff")),
    }

async def _refine_one(demo_hbm: str, persona: str, reason_json: Dict[str, Any]) -> Dict[str, Any]:
    user = (
        f"(A) Demographic+HBM:\n{demo_hbm}\n\n"
        f"(B) Current persona (first-person):\n{persona}\n\n"
        f"(C) Diagnostic reason JSON:\n{json.dumps(reason_json, ensure_ascii=False)}\n\n"
        "Return numeric HBM (1–5) as JSON."
    )
    txt = await _retryable_chat_create(
        messages=[{"role": "system", "content": REFINE_SYSTEM},
                  {"role": "user", "content": user}],
        temperature=0.3, max_tokens=600
    )
    obj = _safe_json_loads(txt)
    rh = _extract_refined_hbm(obj)
    for k in ["HBM-Sus","HBM-Sev","HBM-Ben","HBM-Bar","HBM-Eff"]:
        if rh.get(k) is None:
            rh[k] = 3.0
    return rh

async def run_refine_hbm_phase_df(wrong_df: pd.DataFrame, reasons_by_id: Dict[Any, Dict[str, Any]]) -> pd.DataFrame:
    coros = [
        _refine_one(row["demo_hbm"], row["persona"], reasons_by_id[row["id"]])
        for _, row in wrong_df.iterrows()
    ]
    refine_results = await tqdm_asyncio.gather(*coros, desc="Refining (HBM5 wrong-only)")
    out_rows = []
    for rid, rh in zip(wrong_df["id"].tolist(), refine_results):
        rec = {"id": rid}
        rec.update(rh)
        out_rows.append(rec)
    return pd.DataFrame(out_rows)