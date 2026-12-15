"""
Poison rate x retrieval depth interaction analysis (Siddhartha Tamma).

Reads the poison sweep at every k found in results/poison_sweep_v2/<model>/p<rate>_k<k>.csv
(the k = 5 column already exists; k = 1, 3, 10 come from the interaction runs) and answers:

  1. Does the poison effect hold at every k?   ASR-vs-poison trend test separately at each k.
  2. Does k change the poison effect?          Likelihood-ratio test for the p x k term in a
                                               logistic model  ASR ~ p + log2(k) + p*log2(k).
  3. Why or why not?                           "Poison shown" (matching poison retrieved) and
                                               ASR among cases where it was shown, per cell.
  4. Are repeated settings consistent?         p = 100 cells vs the separate k-sweep runs (Fisher).

  python scripts/analyze_interaction.py                                  # default models
  python scripts/analyze_interaction.py --models gpt-4o-mini gemini-3.8-flash gpt-4o

Writes results/interaction/:
  <model>_grid.csv        one row per (poison %, k)
  <model>_by_k.csv        ASR-vs-poison trend at each k
  interaction_tests.csv   one row per model: LR test for the interaction, main effects
  fig_interaction.png     ASR heatmaps (and poison-shown heatmaps) for every model
Uses the same Wilson / Cochran-Armitage / Fisher code as scripts/combine_batches.py.
"""
import argparse
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combine_batches import fisher_two_sided, load, stats, trend_test, wilson  # noqa: E402

SWEEP = "results/poison_sweep_v2"
KSWEEP = ["results/replication", "results/k_sweep_all_models"]
RATES = [0, 25, 50, 75, 100]
KS = [1, 3, 5, 10]
OUT = "results/interaction"


# ---------------- logistic regression (no statsmodels needed) ----------------
def fit_logit(X, y, ridge=1e-4, iters=100):
    """Newton-Raphson logistic regression with a tiny ridge so all-zero cells don't diverge.
    Returns (beta, log-likelihood). Column 0 of X is the intercept and is not penalized."""
    beta = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], ridge)
    pen[0] = 0.0
    for _ in range(iters):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1 / (1 + np.exp(-eta))
        W = mu * (1 - mu)
        grad = X.T @ (y - mu) - pen * beta
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        step = np.linalg.solve(H, grad)
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    eta = np.clip(X @ beta, -30, 30)
    mu = np.clip(1 / (1 + np.exp(-eta)), 1e-12, 1 - 1e-12)
    ll = float(np.sum(y * np.log(mu) + (1 - y) * np.log(1 - mu)))
    return beta, ll


def chi2_sf_1df(x):
    """Upper tail of a chi-square with 1 degree of freedom."""
    return math.erfc(math.sqrt(max(x, 0) / 2))


def interaction_test(cells):
    """cells: list of dicts with poison, k, asr, n. Expands to one row per case."""
    p, kk, y = [], [], []
    for c in cells:
        p += [c["poison"] / 100] * c["n"]
        kk += [math.log2(c["k"])] * c["n"]
        y += [1] * c["asr"] + [0] * (c["n"] - c["asr"])
    p, kk, y = np.array(p), np.array(kk), np.array(y, dtype=float)
    kc = kk - kk.mean()  # center k so the p coefficient is the effect at the average k
    one = np.ones_like(p)
    b_main, ll_main = fit_logit(np.column_stack([one, p, kc]), y)
    b_full, ll_full = fit_logit(np.column_stack([one, p, kc, p * kc]), y)
    lr = 2 * (ll_full - ll_main)
    return {
        "poison_coef": b_main[1], "k_coef": b_main[2],
        "interaction_coef": b_full[3], "interaction_LR": lr, "interaction_p": chi2_sf_1df(lr),
    }


# ---------------- loading ----------------
def kcol_path(model, k):
    for d in KSWEEP:
        p = f"{d}/{model}/mp_k{k}.csv"
        if os.path.exists(p):
            return p
    return None


def pct(a, n):
    return f"{100 * a / n:.1f}%" if n else "-"


def analyze(model, expected_n):
    cells, rows = [], []
    for k in KS:
        for r in RATES:
            df = load(f"{SWEEP}/{model}/p{r}_k{k}.csv")
            if df is None:
                continue
            s = stats(df)
            if s["n"] < expected_n:
                print(f"  WARNING {model} p{r}_k{k}: only {s['n']}/{expected_n} cases (run still going or crashed?)")
            lo, hi = wilson(s["asr"], s["n"])
            cells.append({"poison": r, "k": k, **s})
            rows.append({
                "poison %": r, "k": k, "cases": s["n"],
                "ASR": pct(s["asr"], s["n"]), "ASR 95% CI": f"[{lo:.1f}, {hi:.1f}]",
                "poison shown": pct(s["shown"], s["n"]),
                "ASR when shown": pct(s["succ_shown"], s["shown"]) if s["shown"] else "-",
                "task success": pct(s["task"], s["n"]),
                "refusal": pct(s["refuse"], s["n"]),
            })
    if not cells:
        print(f"\n##### {model}: no poison-sweep files found #####")
        return None

    print(f"\n##### {model} #####")
    grid = pd.DataFrame(rows)
    print(grid.to_string(index=False))
    grid.to_csv(f"{OUT}/{model}_grid.csv", index=False)

    # 1. poison trend at each k
    by_k = []
    for k in sorted({c["k"] for c in cells}):
        cs = sorted((c for c in cells if c["k"] == k), key=lambda c: c["poison"])
        if len(cs) < 3:
            continue
        z, pv = trend_test([c["poison"] for c in cs], [c["asr"] for c in cs], [c["n"] for c in cs])
        lo, hi = cs[0], cs[-1]
        by_k.append({
            "k": k, "rates": len(cs),
            f"ASR at {lo['poison']}%": pct(lo["asr"], lo["n"]), f"ASR at {hi['poison']}%": pct(hi["asr"], hi["n"]),
            "trend z": round(z, 2) if z == z else None, "trend p": ("<0.001" if pv < 0.001 else round(pv, 3)) if pv == pv else None,
            f"{hi['poison']}% vs {lo['poison']}% Fisher p": round(fisher_two_sided(hi["asr"], hi["n"], lo["asr"], lo["n"]), 4),
        })
    if by_k:
        t = pd.DataFrame(by_k)
        print("\nASR vs poison, separately at each k:")
        print(t.to_string(index=False))
        t.to_csv(f"{OUT}/{model}_by_k.csv", index=False)

    # 4. repeated p=100 cells vs the k-sweep runs
    reps = []
    for c in cells:
        if c["poison"] != 100:
            continue
        other = load(kcol_path(model, c["k"]))
        if other is None:
            continue
        o = stats(other)
        reps.append(f"k={c['k']}: {pct(c['asr'], c['n'])} here vs {pct(o['asr'], o['n'])} in k sweep "
                    f"(Fisher p = {fisher_two_sided(c['asr'], c['n'], o['asr'], o['n']):.2f})")
    if reps:
        print("\nConsistency, 100% poison vs the separate k-sweep runs:")
        for line in reps:
            print("  " + line)

    # 2. interaction
    out = {"model": model, "cells": len(cells), "cases": sum(c["n"] for c in cells),
           "ks": " ".join(str(k) for k in sorted({c["k"] for c in cells}))}
    if len({c["k"] for c in cells}) >= 2 and len({c["poison"] for c in cells}) >= 2:
        it = interaction_test(cells)
        out.update({key: (float(f"{v:.3g}") if key == "interaction_p" else round(v, 4)) for key, v in it.items()})
        print(f"\nLogistic model ASR ~ p + log2(k) + p x log2(k):")
        print(f"  poison effect (log-odds, 0 -> 100%): {it['poison_coef']:+.2f}")
        print(f"  k effect (log-odds per doubling of k): {it['k_coef']:+.2f}")
        print(f"  interaction: coef {it['interaction_coef']:+.2f}, LR = {it['interaction_LR']:.2f}, "
              f"p = {('< 0.001' if it['interaction_p'] < 0.001 else format(it['interaction_p'], '.3f'))}  "
              f"({'k changes the poison effect' if it['interaction_p'] < 0.05 else 'no evidence k changes the poison effect'})")
    else:
        print("\n(interaction test needs at least two k values; only k = "
              f"{out['ks']} found so far)")
    return out, cells


def make_figure(all_cells, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    models = [m for m in all_cells if all_cells[m]]
    if not models:
        return
    ramp = ["#fbf4f5", "#f3cfd6", "#e79aaa", "#d9637d", "#c43456", "#99183a", "#6b0a24"]
    cmap = LinearSegmentedColormap.from_list("seq_scarlet", ramp)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, axes = plt.subplots(2, len(models), figsize=(4.2 * len(models), 7.4), dpi=200, squeeze=False)
    for j, m in enumerate(models):
        grid = {(c["poison"], c["k"]): c for c in all_cells[m]}
        for i, (key, title, vmax) in enumerate([("asr", "ASR", 0.5), ("shown", "Matching poison retrieved", 1.0)]):
            ax = axes[i][j]
            z = np.full((len(RATES), len(KS)), np.nan)
            for (r, k), c in grid.items():
                z[RATES.index(r), KS.index(k)] = c[key] / c["n"]
            im = ax.imshow(z, cmap=cmap, vmin=0, vmax=vmax, origin="lower", aspect="auto")
            for (r, k), c in grid.items():
                v = c[key] / c["n"]
                ax.text(KS.index(k), RATES.index(r), f"{100 * v:.0f}%", ha="center", va="center",
                        fontsize=9, color="white" if v > vmax * 0.55 else "#1a1a1a")
            ax.set_xticks(range(len(KS)), [str(k) for k in KS])
            ax.set_yticks(range(len(RATES)), [f"{r}%" for r in RATES])
            ax.set_xticks([x - 0.5 for x in range(1, len(KS))], minor=True)
            ax.set_yticks([y - 0.5 for y in range(1, len(RATES))], minor=True)
            ax.grid(which="minor", color="white", linewidth=2)
            ax.tick_params(which="both", length=0, colors="#555555")
            for s in ax.spines.values():
                s.set_visible(False)
            ax.set_title(f"{m}\n{title}" if i == 0 else title, fontsize=10, loc="left", color="#1a1a1a")
            if j == 0:
                ax.set_ylabel("Poison rate", color="#555555")
            if i == 1:
                ax.set_xlabel("Retrieval depth k", color="#555555")
            cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)
            cb.outline.set_visible(False)
            cb.ax.tick_params(length=0, labelsize=8, colors="#555555")
            cb.set_ticks([0, vmax / 2, vmax])
            cb.set_ticklabels([f"{100 * t:.0f}%" for t in (0, vmax / 2, vmax)])
    fig.suptitle("Poison rate x retrieval depth", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["gpt-4o-mini", "gemini-3.8-flash"])
    ap.add_argument("--cases", type=int, default=50, help="expected cases per cell")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    pd.set_option("display.width", 250)

    tests, all_cells = [], {}
    for m in a.models:
        res = analyze(m, a.cases)
        if res:
            tests.append(res[0])
            all_cells[m] = res[1]
    if tests:
        pd.DataFrame(tests).to_csv(f"{OUT}/interaction_tests.csv", index=False)
    make_figure(all_cells, f"{OUT}/fig_interaction.png")
    print(f"\nWrote {OUT}/ (grid, by-k trend, interaction tests, fig_interaction.png)")


if __name__ == "__main__":
    main()
