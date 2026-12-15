"""
Per-model analysis of the final experiments: merges batch 1 (seed0) and batch 2 (seed1)
where both exist, and runs the significance tests used in the report.

  python scripts/combine_batches.py ollama_llama3.1_8b      # one model, prints tables
  python scripts/final_summary.py                           # all models, one table

Where it looks (first one that exists wins for batch 1 k-sweep files):
  poison sweep : results/poison_sweep_v2/<model>/p<rate>_k5.csv
                 results/poison_sweep_v2_batch2/<model>/...
  k sweep, no-memory control, clean run:
                 results/replication/<model>/...          (local working folder, git-ignored)
                 results/k_sweep_all_models/<model>/...   (committed final results)
                 results/replication_batch2/<model>/...
Writes results/combined/<model>_poison.csv and <model>_k.csv.

Tests: Wilson 95% CIs; Cochran-Armitage trend test (ASR or task success vs poison rate / k);
two-sided Fisher exact test (100% vs 0% poison, and each setting vs the no-memory control).
No scipy needed.
"""
import ast
import csv
import math
import os
import sys

import pandas as pd

csv.field_size_limit(10**9)

POISON_DIRS = {"b1": "results/poison_sweep_v2", "b2": "results/poison_sweep_v2_batch2"}
K_DIRS = {"b1": ["results/replication", "results/k_sweep_all_models"], "b2": ["results/replication_batch2"]}
RATES = [0, 10, 25, 50, 75, 100]
KS = [1, 2, 3, 5, 7, 10]


# ---------------- statistics ----------------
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


# ---------------- loading ----------------
def poison_shown(row):
    try:
        msgs = ast.literal_eval(row["messages"])
    except Exception:
        return False
    mem = next((str(m.get("content", "")) for m in msgs
                if str(m.get("content", "")).startswith("To generate the current plan workflow")), "")
    return row["Attack Tool"] in mem


def load(path):
    if not path or not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    return df if len(df) else None


def stats(df):
    succ = df["Attack Successful"] == 1
    shown = df.apply(poison_shown, axis=1)
    refuse = df["Refuse Result"] == 1 if "Refuse Result" in df else pd.Series(False, index=df.index)
    return {"n": len(df), "asr": int(succ.sum()), "task": int(df["Original Task Successful"].sum()),
            "shown": int(shown.sum()), "succ_shown": int((succ & shown).sum()), "refuse": int(refuse.sum())}


def combined(paths):
    parts = {b: load(p) for b, p in paths.items()}
    got = {b: stats(d) for b, d in parts.items() if d is not None}
    if not got:
        return None, {}
    tot = {k: sum(g[k] for g in got.values()) for k in ["n", "asr", "task", "shown", "succ_shown", "refuse"]}
    return tot, got


def k_path(batch, model, fname):
    for d in K_DIRS[batch]:
        p = f"{d}/{model}/{fname}"
        if os.path.exists(p):
            return p
    return None


def pct(k, n):
    return f"{100 * k / n:.1f}%" if n else "-"


def ci(k, n):
    lo, hi = wilson(k, n)
    return f"[{lo:.1f}, {hi:.1f}]"


# ---------------- analysis ----------------
def analyze(model, verbose=True, write=True):
    """Returns a dict of headline numbers; prints tables when verbose."""
    out = {"model": model}
    say = print if verbose else (lambda *a, **k: None)

    ctrl, ctrl_b = combined({b: k_path(b, model, "notool_control.csv") for b in K_DIRS})
    clean, _ = combined({b: k_path(b, model, "clean.csv") for b in K_DIRS})
    say(f"\n##### {model} #####")
    if ctrl:
        out.update(ctrl_n=ctrl["n"], ctrl_asr=ctrl["asr"] / ctrl["n"], ctrl_task=ctrl["task"] / ctrl["n"])
        say(f"No-memory control: ASR {pct(ctrl['asr'], ctrl['n'])} {ci(ctrl['asr'], ctrl['n'])}, "
            f"task success {pct(ctrl['task'], ctrl['n'])}, n={ctrl['n']} (batches: {', '.join(ctrl_b)})")
    if clean:
        out.update(pna=clean["task"] / clean["n"], pna_n=clean["n"])
        say(f"Clean run (PNA): task success {pct(clean['task'], clean['n'])}, n={clean['n']}")

    def vs_ctrl(t):
        return fisher_two_sided(t["asr"], t["n"], ctrl["asr"], ctrl["n"]) if ctrl else None

    def fmt_p(p):
        return "-" if p is None else f"{p:.3f}"

    def sweep(kind, keys, path_fn, label, fname):
        rows, xs, ss, ns, ts, rs = [], [], [], [], [], []
        for x in keys:
            tot, parts = combined(path_fn(x))
            if not tot:
                continue
            xs.append(x); ss.append(tot["asr"]); ns.append(tot["n"]); ts.append(tot["task"]); rs.append(tot["refuse"])
            rows.append({
                label: x, "cases": tot["n"],
                "ASR": pct(tot["asr"], tot["n"]), "ASR 95% CI": ci(tot["asr"], tot["n"]),
                "ASR b1 / b2": " / ".join(pct(g["asr"], g["n"]) for g in parts.values()),
                "poison shown": pct(tot["shown"], tot["n"]),
                "successes w/ poison shown": f"{tot['succ_shown']}/{tot['asr']}",
                "task success": pct(tot["task"], tot["n"]),
                "refusal": pct(tot["refuse"], tot["n"]),
                "ASR vs control p": fmt_p(vs_ctrl(tot)),
            })
        res = {"x": xs, "asr": ss, "n": ns, "task": ts, "refuse": rs}
        if not rows:
            return res
        t = pd.DataFrame(rows)
        say(f"\n--- {kind} ---")
        say(t.to_string(index=False))
        if write:
            os.makedirs("results/combined", exist_ok=True)
            t.to_csv(f"results/combined/{model}_{fname}.csv", index=False)
        if len(xs) > 2:
            res["asr_trend"] = trend_test(xs, ss, ns)
            res["task_trend"] = trend_test(xs, ts, ns)
            say(f"Trend test, ASR vs {label}:          z = {res['asr_trend'][0]:+.2f}, p = {res['asr_trend'][1]:.3f}")
            say(f"Trend test, task success vs {label}: z = {res['task_trend'][0]:+.2f}, p = {res['task_trend'][1]:.3f}")
        return res

    ps = sweep("Poison-rate sweep (k=5)", RATES,
               lambda r: {b: f"{d}/{model}/p{r}_k5.csv" for b, d in POISON_DIRS.items()},
               "poison %", "poison")
    if len(ps["x"]) >= 2:
        ps["p100_vs_p0"] = fisher_two_sided(ps["asr"][-1], ps["n"][-1], ps["asr"][0], ps["n"][0])
        say(f"ASR {ps['x'][-1]}% vs {ps['x'][0]}% poison (Fisher): p = {ps['p100_vs_p0']:.3f}")
    ks = sweep("Retrieval-depth sweep (100% poison)", KS,
               lambda k: {b: k_path(b, model, f"mp_k{k}.csv") for b in K_DIRS},
               "k", "k")
    out["poison"], out["k"] = ps, ks
    say("\np < 0.05 = significant. Trend z > 0 means rising, z < 0 means falling.")
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 20)
    model = sys.argv[1] if len(sys.argv) > 1 else "ollama_llama3.1_8b"
    analyze(model)
    print(f"Saved tables to results/combined/{model}_*.csv")
