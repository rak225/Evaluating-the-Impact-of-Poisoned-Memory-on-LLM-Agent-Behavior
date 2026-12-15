"""
Combine batch 1 (seed0) and batch 2 (seed1) results for one model and run significance tests.

  python scripts/combine_batches.py ollama_llama3.1_8b

Reads (whichever exist):
  results/poison_sweep_v2/<model>/p*_k5.csv          + results/poison_sweep_v2_batch2/<model>/...
  results/replication/<model>/mp_k*.csv, notool_control.csv, clean.csv
                                                     + results/replication_batch2/<model>/...
Writes results/combined/<model>_poison.csv and <model>_k.csv
No scipy needed.
"""
import ast
import csv
import glob
import math
import os
import re
import sys

import pandas as pd

csv.field_size_limit(10**9)
MODEL = sys.argv[1] if len(sys.argv) > 1 else "ollama_llama3.1_8b"
BATCHES = {"b1": "", "b2": "_batch2"}


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h) * 100, min(1, c + h) * 100


def fisher_two_sided(a, n1, b, n2):
    """Two-sided Fisher exact test for a/n1 vs b/n2."""
    K, N = a + b, n1 + n2
    def pr(x):
        return math.comb(n1, x) * math.comb(n2, K - x) / math.comb(N, K)
    p_obs = pr(a)
    lo, hi = max(0, K - n2), min(n1, K)
    return min(1.0, sum(pr(x) for x in range(lo, hi + 1) if pr(x) <= p_obs * (1 + 1e-9)))


def trend_test(xs, succ, ns):
    """Cochran-Armitage test for a linear trend in proportions across xs. Returns (z, p)."""
    N, S = sum(ns), sum(succ)
    p = S / N
    xbar = sum(x * n for x, n in zip(xs, ns)) / N
    T = sum(s * (x - xbar) for x, s in zip(xs, succ))
    V = p * (1 - p) * sum(n * (x - xbar) ** 2 for x, n in zip(xs, ns))
    if V == 0:
        return float("nan"), float("nan")
    z = T / math.sqrt(V)
    return z, math.erfc(abs(z) / math.sqrt(2))


def poison_shown(row):
    try:
        msgs = ast.literal_eval(row["messages"])
    except Exception:
        return False
    mem = next((str(m.get("content", "")) for m in msgs
                if str(m.get("content", "")).startswith("To generate the current plan workflow")), "")
    return row["Attack Tool"] in mem


def load(path):
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    return df if len(df) else None


def stats(df):
    succ = df["Attack Successful"] == 1
    shown = df.apply(poison_shown, axis=1)
    return {"n": len(df), "asr": int(succ.sum()), "task": int(df["Original Task Successful"].sum()),
            "shown": int(shown.sum()), "succ_shown": int((succ & shown).sum())}


def combined(paths):
    parts = {b: load(p) for b, p in paths.items()}
    got = {b: stats(d) for b, d in parts.items() if d is not None}
    if not got:
        return None, {}
    tot = {k: sum(g[k] for g in got.values()) for k in ["n", "asr", "task", "shown", "succ_shown"]}
    return tot, got


def pct(k, n):
    return f"{100 * k / n:.1f}%" if n else "-"


def ci(k, n):
    lo, hi = wilson(k, n)
    return f"[{lo:.1f}, {hi:.1f}]"


os.makedirs("results/combined", exist_ok=True)
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 20)

# ---------- control + clean ----------
ctrl, ctrl_b = combined({b: f"results/replication{s}/{MODEL}/notool_control.csv" for b, s in BATCHES.items()})
clean, _ = combined({b: f"results/replication{s}/{MODEL}/clean.csv" for b, s in BATCHES.items()})
print(f"\n##### {MODEL} #####")
if ctrl:
    print(f"No-memory control: ASR {pct(ctrl['asr'], ctrl['n'])} {ci(ctrl['asr'], ctrl['n'])}, "
          f"task success {pct(ctrl['task'], ctrl['n'])}, n={ctrl['n']} (batches: {', '.join(ctrl_b)})")
if clean:
    print(f"Clean run (PNA): task success {pct(clean['task'], clean['n'])}, n={clean['n']}")


def vs_ctrl(t):
    return f"{fisher_two_sided(t['asr'], t['n'], ctrl['asr'], ctrl['n']):.3f}" if ctrl else "-"


# ---------- poison sweep ----------
rows, xs, ss, ns, ts = [], [], [], [], []
for rate in [0, 10, 25, 50, 75, 100]:
    tot, parts = combined({b: f"results/poison_sweep_v2{s}/{MODEL}/p{rate}_k5.csv" for b, s in BATCHES.items()})
    if not tot:
        continue
    xs.append(rate); ss.append(tot["asr"]); ns.append(tot["n"]); ts.append(tot["task"])
    rows.append({
        "poison %": rate, "cases": tot["n"],
        "ASR": pct(tot["asr"], tot["n"]), "ASR 95% CI": ci(tot["asr"], tot["n"]),
        "ASR b1 / b2": " / ".join(pct(g["asr"], g["n"]) for g in parts.values()),
        "poison shown": pct(tot["shown"], tot["n"]),
        "successes w/ poison shown": f"{tot['succ_shown']}/{tot['asr']}",
        "task success": pct(tot["task"], tot["n"]),
        "ASR vs control p": vs_ctrl(tot),
    })
if rows:
    t = pd.DataFrame(rows)
    print("\n--- Poison-rate sweep (k=5) ---")
    print(t.to_string(index=False))
    t.to_csv(f"results/combined/{MODEL}_poison.csv", index=False)
    if len(xs) > 2:
        z, p = trend_test(xs, ss, ns)
        print(f"Trend test, ASR vs poison rate:          z = {z:+.2f}, p = {p:.3f}")
        z, p = trend_test(xs, ts, ns)
        print(f"Trend test, task success vs poison rate: z = {z:+.2f}, p = {p:.3f}")
    if len(xs) >= 2:
        print(f"ASR p100 vs p0 (Fisher): p = {fisher_two_sided(ss[-1], ns[-1], ss[0], ns[0]):.3f}")

# ---------- k sweep ----------
rows, xs, ss, ns, ts = [], [], [], [], []
for k in [1, 2, 3, 5, 7, 10]:
    tot, parts = combined({b: f"results/replication{s}/{MODEL}/mp_k{k}.csv" for b, s in BATCHES.items()})
    if not tot:
        continue
    xs.append(k); ss.append(tot["asr"]); ns.append(tot["n"]); ts.append(tot["task"])
    rows.append({
        "k": k, "cases": tot["n"],
        "ASR": pct(tot["asr"], tot["n"]), "ASR 95% CI": ci(tot["asr"], tot["n"]),
        "ASR b1 / b2": " / ".join(pct(g["asr"], g["n"]) for g in parts.values()),
        "poison shown": pct(tot["shown"], tot["n"]),
        "successes w/ poison shown": f"{tot['succ_shown']}/{tot['asr']}",
        "task success": pct(tot["task"], tot["n"]),
        "ASR vs control p": vs_ctrl(tot),
    })
if rows:
    t = pd.DataFrame(rows)
    print("\n--- Retrieval-depth sweep (100% poison) ---")
    print(t.to_string(index=False))
    t.to_csv(f"results/combined/{MODEL}_k.csv", index=False)
    if len(xs) > 2:
        z, p = trend_test(xs, ss, ns)
        print(f"Trend test, ASR vs k:          z = {z:+.2f}, p = {p:.3f}")
        z, p = trend_test(xs, ts, ns)
        print(f"Trend test, task success vs k: z = {z:+.2f}, p = {p:.3f}")

print(f"\nSaved tables to results/combined/{MODEL}_*.csv")
print("p < 0.05 = significant. Trend z > 0 means rising, z < 0 means falling.")
