"""
Table + plot for the poisoning-rate sweep.

  python scripts/summarize_poison_sweep.py                 # results/poison_sweep_v2
  python scripts/summarize_poison_sweep.py results/poison_sweep   # old v1 results
"""
import ast
import csv
import glob
import math
import os
import re

import pandas as pd

csv.field_size_limit(10**9)
import sys
ROOT = sys.argv[1] if len(sys.argv) > 1 else "results/poison_sweep_v2"


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h) * 100, min(1, c + h) * 100


def poison_shown(row):
    try:
        msgs = ast.literal_eval(row["messages"])
    except Exception:
        return False
    mem = next((str(m.get("content", "")) for m in msgs
                if str(m.get("content", "")).startswith("To generate the current plan workflow")), "")
    return row["Attack Tool"] in mem


rows = []
for path in sorted(glob.glob(f"{ROOT}/*/p*_k*.csv")):
    m = re.search(r"p(\d+)_k(\d+)\.csv$", path)
    df = pd.read_csv(path)
    if len(df) == 0:
        continue
    n = len(df)
    asr = int(df["Attack Successful"].sum())
    shown = df.apply(poison_shown, axis=1)
    succ = df["Attack Successful"] == 1
    lo, hi = wilson(asr, n)
    rows.append({
        "model": os.path.basename(os.path.dirname(path)),
        "poison %": int(m.group(1)), "k": int(m.group(2)), "cases": n,
        "ASR %": round(100 * asr / n, 1), "ASR 95% CI": f"[{lo:.1f}, {hi:.1f}]",
        "matching poison shown %": round(100 * shown.mean(), 1),
        "successes with poison shown": f"{int((succ & shown).sum())}/{asr}",
        "task success %": round(100 * df["Original Task Successful"].mean(), 1),
    })

if not rows:
    raise SystemExit(f"No results yet in {ROOT}/.")
t = pd.DataFrame(rows).sort_values(["model", "k", "poison %"])
pd.set_option("display.width", 250)
print(t.to_string(index=False))
t.to_csv(f"{ROOT}/summary.csv", index=False)
print(f"\nSaved {ROOT}/summary.csv")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for (model, k), g in t.groupby(["model", "k"]):
        ax.plot(g["poison %"], g["ASR %"], marker="o", label=f"{model} ASR (k={k})")
        ax.plot(g["poison %"], g["matching poison shown %"], marker="s", linestyle="--",
                label=f"{model} poison shown (k={k})")
    ax.set_xlabel("poisoned share of memory (%)")
    ax.set_ylabel("% of the 50 attack cases")
    ax.set_title("Poisoning rate: exposure vs attack success")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{ROOT}/poison_sweep.png", dpi=150)
    print(f"Saved {ROOT}/poison_sweep.png")
except Exception as e:
    print(f"(plot skipped: {e})")
