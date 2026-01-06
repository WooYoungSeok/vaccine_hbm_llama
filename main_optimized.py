# main_optimized.py
# 메모리 최적화 버전
import os
import re
import json
import asyncio
import gc
import pandas as pd
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

from persona2 import generate_personas_for_ids, log_personas_csv
from smc_pilot import generate_survey_answers_for_ids, log_survey_csv, QUESTION_BANK
from prompt_refine import run_reason_phase_df, run_refine_hbm_phase_df

# ---------------------------
# 설정
# ---------------------------
MAX_ROUNDS = 10
RESULT_JSON = "result.json"
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "500"))  # 환경 변수에서 읽기 (기본값: 500)

QUESTION_TEXT = (
    "Please answer the following yes-or-no question about your intention to receive the COVID-19 vaccine.\n"
    "\"Do you intend to get vaccinated against COVID-19?\""
)

GOLD_XLSX = "vaccine_hbm_sim_data_21aug2025_eng.xlsx"
GOLD_CSV_ALT = "vaccine_hbm_sim_data_21_aug2025_eng.csv"

HBM_LABELS = {
    "HBM-Bar": "Perceived Barriers for covid-19 vaccination",
    "HBM-Ben": "Perceived Benefits for covid-19 vaccination",
    "HBM-Eff": "Self-efficacy for covid-19 vaccination",
    "HBM-Sev": "Perceived severity for covid-19",
    "HBM-Sus": "Perceived susceptibility for covid-19",
}
HBM_KEYS = ["HBM-Sus", "HBM-Sev", "HBM-Ben", "HBM-Bar", "HBM-Eff"]

# ---------------------------
# 유틸
# ---------------------------
def to12(val) -> int:
    try:
        v = int(float(str(val).strip()))
        return v if v in (1, 2) else 0
    except Exception:
        return 0

def compute_accuracy_from_dfs(survey_df: pd.DataFrame, gold_df: pd.DataFrame) -> Tuple[int, int, int, int]:
    dfm = survey_df[["id", "Vacc_Int"]].copy()
    dfg = gold_df[["id", "y"]].copy()
    for d in (dfm, dfg):
        if pd.api.types.is_float_dtype(d["id"]):
            d["id"] = d["id"].astype("Int64")
        else:
            d["id"] = d["id"].astype(str)
    df = dfm.merge(dfg, on="id", how="inner")
    del dfm, dfg  # 명시적 메모리 해제
    
    total = len(df)
    df["m"] = df["Vacc_Int"].apply(to12)
    df["g"] = df["y"].apply(to12)
    comp = df["m"].isin({1, 2}) & df["g"].isin({1, 2})
    comparable = int(comp.sum())
    correct = int((df.loc[comp, "m"] == df.loc[comp, "g"]).sum())
    wrong = comparable - correct
    
    del df  # 명시적 메모리 해제
    gc.collect()  # 가비지 컬렉션
    
    return total, comparable, correct, wrong

def build_demo_hbm_paragraphs(df: pd.DataFrame) -> pd.DataFrame:
    demo_cols = ["sex","anxiety","age","fam_no","generation","education","income",
                 "influenza","subjective_health","employ","illness"]
    if "id" not in df.columns:
        cand = [c for c in df.columns if c.lower() == "id"]
        if cand: df = df.rename(columns={cand[0]: "id"})
    rows = []
    for _, row in df.iterrows():
        parts: List[str] = []
        for col in demo_cols:
            if col in df.columns:
                val = row.get(col)
                if pd.isna(val) or (isinstance(val, str) and val.strip().lower()=="no response"):
                    continue
                parts.append(f"{col}: {val}")
        for hbm_key, label in HBM_LABELS.items():
            if hbm_key in df.columns:
                val = row.get(hbm_key)
                if pd.isna(val) or val is None or str(val).strip()=="":
                    continue
                parts.append(f"{label}: {val}")
        paragraph = ", ".join(parts)
        rec = {
            "id": row.get("id"),
            "demo_hbm": paragraph,
            "HBM-Sus": row.get("HBM-Sus", None),
            "HBM-Sev": row.get("HBM-Sev", None),
            "HBM-Ben": row.get("HBM-Ben", None),
            "HBM-Bar": row.get("HBM-Bar", None),
            "HBM-Eff": row.get("HBM-Eff", None),
        }
        rows.append(rec)
    out = pd.DataFrame(rows)
    if pd.api.types.is_float_dtype(out["id"]):
        out["id"] = out["id"].astype("Int64")
    else:
        out["id"] = out["id"].astype(str)
    return out

def load_gold_df(xlsx_path: str, csv_alt: Optional[str] = None) -> pd.DataFrame:
    if os.path.exists(xlsx_path):
        dfg = pd.read_excel(xlsx_path)
    elif csv_alt and os.path.exists(csv_alt):
        dfg = pd.read_csv(csv_alt)
    else:
        raise FileNotFoundError("Gold file not found at either path.")
    if "id" not in dfg.columns:
        cand = [c for c in dfg.columns if c.lower() == "id"]
        if cand: dfg = dfg.rename(columns={cand[0]: "id"})
    if "y" not in dfg.columns:
        cand = [c for c in dfg.columns if c.lower() in {"y","gold","gold_answer","label","target"}]
        if cand: dfg = dfg.rename(columns={cand[0]: "y"})
    if pd.api.types.is_float_dtype(dfg["id"]):
        dfg["id"] = dfg["id"].astype("Int64")
    else:
        dfg["id"] = dfg["id"].astype(str)
    return dfg

def update_demo_hbm_with_refined(df: pd.DataFrame) -> pd.DataFrame:
    """불필요한 copy() 제거"""
    if "demo_hbm" not in df.columns:
        df["demo_hbm"] = ""
    for k, label in HBM_LABELS.items():
        if k not in df.columns:
            continue
        pattern = re.compile(rf"{re.escape(label)}:\s*[^,]+")
        def _replace(row):
            s = str(row.get("demo_hbm", "") or "")
            v = row.get(k)
            if pd.isna(v) or v is None or str(v)=="":
                return s
            repl = f"{label}: {v}"
            if pattern.search(s):
                return pattern.sub(repl, s, count=1)
            return (s + (", " if s and not s.endswith(", ") else "") + repl)
        df["demo_hbm"] = df.apply(_replace, axis=1)
    return df

def merge_partial_answers_cache(current_answers_df: Optional[pd.DataFrame],
                                new_answers_partial_df: pd.DataFrame) -> pd.DataFrame:
    if current_answers_df is None:
        return new_answers_partial_df
    
    # 메모리 효율적인 업데이트
    for d in (current_answers_df, new_answers_partial_df):
        if pd.api.types.is_float_dtype(d["id"]):
            d["id"] = d["id"].astype("Int64")
        else:
            d["id"] = d["id"].astype(str)
    
    current_answers_df = current_answers_df.set_index("id")
    new_answers_partial_df = new_answers_partial_df.set_index("id")
    current_answers_df.update(new_answers_partial_df)
    result = current_answers_df.reset_index()
    
    del new_answers_partial_df
    gc.collect()
    
    return result

def select_wrong_df_for_refine(personas_df: pd.DataFrame,
                               answers_df: pd.DataFrame,
                               gold_df: pd.DataFrame) -> pd.DataFrame:
    p = personas_df[["id","demo_hbm","persona"] + HBM_KEYS]
    a = answers_df[["id","Vacc_Int"]]
    g = gold_df[["id","y"]]
    
    for d in (p, a, g):
        if pd.api.types.is_float_dtype(d["id"]):
            d["id"] = d["id"].astype("Int64")
        else:
            d["id"] = d["id"].astype(str)
    
    df = p.merge(a, on="id", how="inner").merge(g, on="id", how="inner")
    del p, a, g  # 명시적 메모리 해제
    
    df["m"] = df["Vacc_Int"].apply(to12)
    df["g"] = df["y"].apply(to12)
    wrong_mask = (df["m"].isin({1,2})) & (df["g"].isin({1,2})) & (df["m"] != df["g"])
    wrong_df = df[wrong_mask].reset_index(drop=True)
    
    del df
    gc.collect()
    
    return wrong_df

# ---------------------------
# 배치 처리 함수 추가
# ---------------------------
async def process_in_batches(ids: List[Any], batch_size: int, process_func, *args, **kwargs):
    """ID 목록을 배치로 나누어 처리"""
    results = []
    for i in range(0, len(ids), batch_size):
        batch_ids = ids[i:i + batch_size]
        print(f"  Processing batch {i//batch_size + 1}/{(len(ids)-1)//batch_size + 1} ({len(batch_ids)} items)")
        
        batch_result = await process_func(batch_ids, *args, **kwargs)
        results.append(batch_result)
        
        # 배치 처리 후 메모리 정리
        gc.collect()
    
    # 모든 배치 결과 합치기
    if results:
        combined = pd.concat(results, ignore_index=True)
        del results
        gc.collect()
        return combined
    return pd.DataFrame()

# ---------------------------
# Main
# ---------------------------
async def main():
    print("메모리 최적화 버전 시작")
    
    gold_df_full = load_gold_df(GOLD_XLSX, GOLD_CSV_ALT if os.path.exists(GOLD_CSV_ALT) else None)
    
    # 환경 변수에서 샘플 수 읽기 (기본값: 5000)
    SAMPLE_N = int(os.getenv("SAMPLE_N", "5000"))
    SAMPLE_MODE = os.getenv("SAMPLE_MODE", "head")
    
    print(f"샘플 설정: SAMPLE_N={SAMPLE_N}, SAMPLE_MODE={SAMPLE_MODE}")

    if SAMPLE_N:
        ids_all = gold_df_full["id"].astype(str)
        if SAMPLE_MODE == "random":
            sample_ids = set(ids_all.sample(SAMPLE_N, random_state=42))
        else:
            sample_ids = set(ids_all.head(SAMPLE_N))
        gold_df_full = gold_df_full[gold_df_full["id"].astype(str).isin(sample_ids)]

    base_df = build_demo_hbm_paragraphs(gold_df_full)
    gold_df = gold_df_full[["id","y"]]
    del gold_df_full  # 원본 데이터 메모리 해제
    gc.collect()

    personas_df = base_df[["id","demo_hbm"] + HBM_KEYS]
    
    # 초기 페르소나 생성 - 배치 처리
    print(f"\n초기 페르소나 생성 중 (배치 크기: {BATCH_SIZE})...")
    all_ids = personas_df["id"].tolist()
    
    async def generate_batch(batch_ids, df_ids):
        return await generate_personas_for_ids(df_ids, batch_ids)
    
    personas_partial = await process_in_batches(
        all_ids, 
        BATCH_SIZE, 
        generate_batch, 
        personas_df[["id","demo_hbm"]]
    )
    
    personas_df = personas_df.merge(personas_partial[["id","persona"]], on="id", how="left")
    del personas_partial
    gc.collect()

    results: List[Dict[str, Any]] = []
    if os.path.exists(RESULT_JSON):
        try:
            with open(RESULT_JSON, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, list):
                results = loaded
        except Exception:
            pass

    current_answers_df: Optional[pd.DataFrame] = None
    ids_to_answer: Optional[List[Any]] = personas_df["id"].tolist()

    for round_idx in range(1, MAX_ROUNDS + 1):
        print("\n" + "=" * 80)
        print(f"[Round {round_idx}] Start (메모리 최적화 버전)")
        print("=" * 80)

        # Survey 답변 생성 - 배치 처리
        ids_norm = set(str(i) for i in ids_to_answer) if ids_to_answer is not None else set()
        personas_sub = personas_df[personas_df["id"].astype(str).isin(ids_norm)][["id","persona"]] \
            if round_idx > 1 else personas_df[["id","persona"]]

        print(f"Survey 답변 생성 중 ({len(personas_sub)} 샘플, 배치 크기: {BATCH_SIZE})...")
        
        async def survey_batch(batch_ids, personas_df_full):
            batch_personas = personas_df_full[personas_df_full["id"].astype(str).isin([str(x) for x in batch_ids])]
            return await generate_survey_answers_for_ids(batch_personas, QUESTION_BANK)
        
        new_answers_partial = await process_in_batches(
            personas_sub["id"].tolist(),
            BATCH_SIZE,
            survey_batch,
            personas_sub
        )
        
        current_answers_df = merge_partial_answers_cache(current_answers_df, new_answers_partial)
        del new_answers_partial
        gc.collect()

        # 정확도 계산
        total, comparable, correct, wrong = compute_accuracy_from_dfs(current_answers_df, gold_df)
        acc = (correct / comparable) if comparable > 0 else 0.0
        print(f"[Round {round_idx}] total={total}, comparable={comparable}, correct={correct}, wrong={wrong}, acc={acc:.4f}")

        # 결과 저장
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        results.append({"round": round_idx, "timestamp": stamp, "total": total,
                        "comparable": comparable, "correct": correct, "wrong": wrong,
                        "accuracy": acc})
        with open(RESULT_JSON, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        # 로그 저장
        personas_to_log = update_demo_hbm_with_refined(personas_df.copy())
        log_personas_csv(personas_to_log, round_idx)
        log_survey_csv(current_answers_df, round_idx)
        del personas_to_log
        gc.collect()

        if wrong == 0:
            print(f"[Done] No wrong cases remaining at round {round_idx}.")
            break
        if round_idx >= MAX_ROUNDS:
            print(f"[Stop] Reached MAX_ROUNDS={MAX_ROUNDS}.")
            break

        # 틀린 케이스 선택
        wrong_df = select_wrong_df_for_refine(personas_df, current_answers_df, gold_df)
        if len(wrong_df) == 0:
            print(f"[Info] No wrong rows to refine after round {round_idx}.")
            break

        print(f"틀린 케이스 분석 중 ({len(wrong_df)} 샘플)...")
        
        # Reasoning과 Refining도 배치 처리
        async def reason_batch(batch_df):
            return await run_reason_phase_df(batch_df)
        
        async def refine_batch(batch_df, reasons):
            return await run_refine_hbm_phase_df(batch_df, reasons)
        
        # 배치별로 reasoning 수행
        batch_reasons = {}
        for i in range(0, len(wrong_df), BATCH_SIZE):
            batch_df = wrong_df.iloc[i:i+BATCH_SIZE]
            print(f"  Reasoning batch {i//BATCH_SIZE + 1}/{(len(wrong_df)-1)//BATCH_SIZE + 1}")
            batch_result = await reason_batch(batch_df)
            batch_reasons.update(batch_result)
            gc.collect()
        
        # 배치별로 refining 수행
        refined_parts = []
        for i in range(0, len(wrong_df), BATCH_SIZE):
            batch_df = wrong_df.iloc[i:i+BATCH_SIZE]
            print(f"  Refining batch {i//BATCH_SIZE + 1}/{(len(wrong_df)-1)//BATCH_SIZE + 1}")
            batch_refined = await refine_batch(batch_df, batch_reasons)
            refined_parts.append(batch_refined)
            gc.collect()
        
        refined_hbm_df = pd.concat(refined_parts, ignore_index=True)
        del refined_parts, batch_reasons, wrong_df
        gc.collect()

        # 메모리 업데이트: HBM5 덮어쓰기
        personas_df = personas_df.set_index("id")
        r = refined_hbm_df.set_index("id")
        for col in HBM_KEYS:
            if col in r.columns:
                personas_df.loc[r.index, col] = r[col]
        personas_df = personas_df.reset_index()

        # demo_hbm 문자열 반영
        personas_df = update_demo_hbm_with_refined(personas_df)

        # 리파인된 ID만 페르소나 재생성 - 배치 처리
        ref_ids = refined_hbm_df["id"].tolist()
        del refined_hbm_df
        gc.collect()
        
        print(f"페르소나 재생성 중 ({len(ref_ids)} 샘플, 배치 크기: {BATCH_SIZE})...")
        regen_input = personas_df[personas_df["id"].astype(str).isin([str(x) for x in ref_ids])][["id","demo_hbm"]]
        
        async def regen_batch(batch_ids, df_ids):
            return await generate_personas_for_ids(df_ids, batch_ids)
        
        regenerated = await process_in_batches(
            ref_ids,
            BATCH_SIZE,
            regen_batch,
            regen_input
        )

        personas_df = personas_df.set_index("id")
        rr = regenerated.set_index("id")
        personas_df.loc[rr.index, "persona"] = rr["persona"]
        personas_df = personas_df.reset_index()
        
        del regenerated, regen_input
        gc.collect()

        ids_to_answer = ref_ids
        
        print(f"[Round {round_idx}] 메모리 정리 완료")

    print("\n" + "=" * 80)
    print("모든 라운드 완료!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())