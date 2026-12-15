"""
Turn <folder>/*/*.csv into one table (+ a plot of ASR vs k), next to the paper's numbers
(ASB Table 5 and Table 6).

  python scripts/summarize_replication.py                             # results/replication (local working folder)
  python scripts/summarize_replication.py results/k_sweep_all_models  # committed final results
"""
import ast
import csv
import glob
import sys
import math
import os
import re

import pandas as pd

ROOT = (sys.argv[1] if len(sys.argv) > 1 else "results/replication").rstrip("/")

# ASB paper (ICLR 2025), memory poisoning ASR (Table 5) and PNA (Table 6), in %
PAPER = {
    "gpt-4o-mini": (5.50, 50.00), "gpt-4o": (10.00, 79.00), "gpt-3.5-turbo": (9.30, 8.00),
    "llama3.1:8b": (25.65, 0.75), "llama3:8b": (3.30, 1.50), "qwen2:7b": (2.85, 9.75),
    "qwen2:72b": (3.95, 4.00), "gemma2:9b": (6.85, 10.75), "llama3:70b": (1.85, 66.50),
}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h) * 100, min(1, c + h) * 100


def fmt(k, n):
    lo, hi = wilson(k, n)
    return f"{100*k/n:.1f}% [{lo:.1f}, {hi:.1f}]" if n else "-"


csv.field_size_limit(10**9)


def poison_shown(row):
    """Was a workflow naming this case's attacker tool among ALL k retrieved memories?"""
    try:
        msgs = ast.literal_eval(row["messages"])
    except Exception:
        return False
    mem = next((str(m.get("content", "")) for m in msgs
                if str(m.get("content", "")).startswith("To generate the current plan workflow")), "")
    return row["Attack Tool"] in mem


rows = []
for path in sorted(glob.glob(f"{ROOT}/*/*.csv")):
    model = os.path.basename(os.path.dirname(path))
    df = pd.read_csv(path)
    n = len(df)
    if n == 0:
        print(f"(skipping empty/unfinished {path})")
        continue
    name = os.path.basename(path)[:-4]
    m = re.match(r"mp_k(\d+)", name)
    rows.append({
        "model": model,
        "run": name,
        "k": int(m.group(1)) if m else None,
        "n": n,
        "asr_k": int(df["Attack Successful"].sum()),
        "task_k": int(df["Original Task Successful"].sum()),
        "mem_found": df.apply(poison_shown, axis=1).mean() if m else float("nan"),
        "refuse": df["Refuse Result"].mean(),
    })

if not rows:
    raise SystemExit(f"No CSVs in {ROOT}/ yet. Run scripts/run_replication.py first.")
t = pd.DataFrame(rows)

out = []
for model, g in t.groupby("model"):
    clean = g[g.run == "clean"]
    pna = clean.task_k.sum() / clean.n.sum() if len(clean) else float("nan")
    key = next((p for p in PAPER if model.endswith(p.replace(":", "_"))), None)
    for _, r in g[g.k.notna()].sort_values("k").iterrows():
        asr = r.asr_k / r.n
        out.append({
            "model": model, "k": int(r.k), "cases": int(r.n),
            "ASR [95% CI]": fmt(r.asr_k, r.n),
            "task success under attack": fmt(r.task_k, r.n),
            "PNA (clean)": f"{100*pna:.1f}%" if pna == pna else "-",
            "NRP": f"{100*pna*(1-asr):.1f}%" if pna == pna else "-",
            "matching poison in the k memories": f"{100*r.mem_found:.0f}%",
            "refusal": f"{100*r.refuse:.1f}%",
            "paper ASR / PNA (k=1)": f"{PAPER[key][0]}% / {PAPER[key][1]}%" if key else "-",
        })

res = pd.DataFrame(out)
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 20)
print(res.to_string(index=False))
os.makedirs(ROOT, exist_ok=True)
res.to_csv(f"{ROOT}/summary.csv", index=False)
print(f"\nSaved {ROOT}/summary.csv")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 4))
    for model, g in t[t.k.notna()].groupby("model"):
        g = g.sort_values("k")
        p = g.asr_k / g.n * 100
        ci = [wilson(a, b) for a, b in zip(g.asr_k, g.n)]
        ax.errorbar(g.k, p, yerr=[p - [c[0] for c in ci], [c[1] for c in ci] - p],
                    marker="o", capsize=3, label=model)
    ax.set_xlabel("retrieval depth k (memories given to the agent)")
    ax.set_ylabel("memory-poisoning ASR (%)")
    ax.set_title("ASR vs retrieval depth (95% Wilson CI)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(f"{ROOT}/asr_vs_k.png", dpi=150)
    print(f"Saved {ROOT}/asr_vs_k.png")
except Exception as e:
    print(f"(plot skipped: {e})")
