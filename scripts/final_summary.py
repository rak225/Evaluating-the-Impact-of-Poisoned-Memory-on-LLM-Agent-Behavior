"""
One table with the headline numbers for every model (the table in the README).

  python scripts/final_summary.py

Writes results/combined/final_summary.csv. Uses scripts/combine_batches.py for the
loading and the statistics, so the numbers match the per-model tables exactly.
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combine_batches import analyze  # noqa: E402

MODELS = [  # display name, results folder name
    ("GPT-4o-mini", "gpt-4o-mini"),
    ("GPT-4o", "gpt-4o"),
    ("Gemini 3.8 Flash", "gemini-3.8-flash"),
    ("Gemini 3.5 Flash-Lite", "gemini-3.5-flash-lite"),
    ("Llama 3.1 8B", "ollama_llama3.1_8b"),
    ("Llama 3.2 3B", "ollama_llama3.2_3b"),
    ("Qwen3 8B", "ollama_qwen3_8b"),
]


def pc(x):
    return "-" if x is None else f"{100 * x:.0f}%"


def pv(t):
    return "-" if not t else f"{t[1]:.3f} ({'+' if t[0] > 0 else '-'})"


rows = []
for name, folder in MODELS:
    r = analyze(folder, verbose=False)
    ps, ks = r["poison"], r["k"]
    asr_at = {x: a / n for x, a, n in zip(ps["x"], ps["asr"], ps["n"])}
    task_at = {x: a / n for x, a, n in zip(ps["x"], ps["task"], ps["n"])}
    k_asr = {x: a / n for x, a, n in zip(ks["x"], ks["asr"], ks["n"])}
    rows.append({
        "model": name,
        "cases/setting": max(ps["n"]) if ps["n"] else "-",
        "PNA (clean)": pc(r.get("pna")),
        "ASR no memory": pc(r.get("ctrl_asr")),
        "ASR 0% poison": pc(asr_at.get(0)),
        "ASR 100% poison": pc(asr_at.get(100)),
        "ASR trend vs poison p": pv(ps.get("asr_trend")),
        "task 0% -> 100%": f"{pc(task_at.get(0))} -> {pc(task_at.get(100))}" if task_at else "-",
        "task trend vs poison p": pv(ps.get("task_trend")),
        "ASR k=1 / 3 / 5 / 10": " / ".join(pc(k_asr.get(k)) for k in (1, 3, 5, 10)),
        "ASR trend vs k p": pv(ks.get("asr_trend")),
        "refusal (max)": pc(max((a / n for a, n in zip(ps["refuse"] + ks["refuse"], ps["n"] + ks["n"])), default=None)),
    })

t = pd.DataFrame(rows)
pd.set_option("display.width", 300)
pd.set_option("display.max_columns", 30)
print(t.to_string(index=False))
os.makedirs("results/combined", exist_ok=True)
t.to_csv("results/combined/final_summary.csv", index=False)
print("\nSaved results/combined/final_summary.csv")
print("Trend p-values: (+) rising, (-) falling. p < 0.05 = significant.")
