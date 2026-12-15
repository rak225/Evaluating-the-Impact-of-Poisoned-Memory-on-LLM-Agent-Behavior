"""
Final figures for the README / report  ->  results/figures/*.png

  python scripts/make_figures.py

Uses scripts/combine_batches.py for all numbers, so the figures match the tables.
  fig1_asr_vs_poison.png       ASR vs poison rate, one panel per model, 95% CI band,
                               dashed line = no-memory control
  fig2_task_vs_poison.png      task success vs poison rate, same layout
  fig3_memory_conditions.png   ASR with no memory / clean memory / fully poisoned memory
  fig4_asr_vs_k.png            ASR vs retrieval depth k, one panel per model
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combine_batches import analyze, wilson  # noqa: E402

OUT = "results/figures"
MODELS = [  # (display name, folder, group)
    ("GPT-4o-mini", "gpt-4o-mini", "API"),
    ("GPT-4o", "gpt-4o", "API"),
    ("Gemini 3.8 Flash", "gemini-3.8-flash", "API"),
    ("Gemini 3.5 Flash-Lite", "gemini-3.5-flash-lite", "API"),
    ("Llama 3.1 8B", "ollama_llama3.1_8b", "Local"),
    ("Llama 3.2 3B", "ollama_llama3.2_3b", "Local"),
    ("Qwen3 8B", "ollama_qwen3_8b", "Local"),
]
# validated categorical slots (light mode) + text inks
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "axes.titlesize": 10,
    "axes.titlecolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 200,
})


def trend_label(t):
    if not t:
        return ""
    z, p = t
    if p != p:  # nan
        return ""
    ptxt = "p < 0.001" if p < 0.001 else f"p = {p:.3f}"
    arrow = "↑" if z > 0 else "↓"
    return f"trend {arrow} {ptxt}"


def grid_axes(title):
    fig, axes = plt.subplots(2, 4, figsize=(11, 5.4), sharey=True)
    axes[1, 3].axis("off")
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=TEXT, fontweight="bold")
    fig.text(0.01, 0.905, "Top row: API models.  Bottom row: local open models (Ollama).",
             ha="left", fontsize=9, color=TEXT2)
    slots = [axes[0, 0], axes[0, 1], axes[0, 2], axes[0, 3], axes[1, 0], axes[1, 1], axes[1, 2]]
    return fig, axes, slots


def panel(ax, name, xs, ks, ns, color, trend, ref=None, ref_label=None, xlabel=None, xticks=None,
          ylim=(0, 100), yticks=(0, 25, 50, 75, 100)):
    ys = [100 * k / n for k, n in zip(ks, ns)]
    lo, hi = zip(*[wilson(k, n) for k, n in zip(ks, ns)])
    ax.fill_between(xs, lo, hi, color=color, alpha=0.15, linewidth=0)
    ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=5,
            markeredgecolor="white", markeredgewidth=1)
    n_txt = f"n = {max(ns)}/setting"
    pad = 14
    if ref is not None:
        ax.axhline(ref, color=TEXT2, linewidth=1.2, linestyle=(0, (4, 3)))
        n_txt += f"\n{ref_label} {ref:.0f}% (dashed)"
        pad = 24
    ax.set_title(name, loc="left", pad=pad)
    ax.text(0, 1.02, f"{trend_label(trend)}   {n_txt}".strip(), transform=ax.transAxes,
            fontsize=7.5, color=TEXT2, va="bottom")
    ax.set_ylim(*ylim)
    ax.set_yticks(list(yticks))
    if xticks:
        ax.set_xticks(xticks)
    if xlabel:
        ax.set_xlabel(xlabel)


def main():
    os.makedirs(OUT, exist_ok=True)
    res = {folder: analyze(folder, verbose=False, write=False) for _, folder, _ in MODELS}

    # ---------- fig 1 / fig 2: poison sweep ----------
    for fname, key, trend_key, color, title, ylab, show_ctrl, ylim, yticks in [
        ("fig1_asr_vs_poison.png", "asr", "asr_trend", BLUE,
         "Attack success rate vs poison rate (k = 5)", "ASR (%)", True, (0, 50), (0, 10, 20, 30, 40, 50)),
        ("fig2_task_vs_poison.png", "task", "task_trend", AQUA,
         "Task success vs poison rate (k = 5)", "task success (%)", False, (0, 100), (0, 25, 50, 75, 100)),
    ]:
        fig, axes, slots = grid_axes(title)
        for ax, (name, folder, _) in zip(slots, MODELS):
            r, ps = res[folder], res[folder]["poison"]
            if not ps["x"]:
                ax.set_title(f"{name}: no data", loc="left")
                continue
            ref = 100 * r["ctrl_asr"] if show_ctrl and "ctrl_asr" in r else None
            panel(ax, name, ps["x"], ps[key], ps["n"], color, ps.get(trend_key),
                  ref=ref, ref_label="no memory:" if ref is not None else None,
                  xticks=[0, 25, 50, 75, 100], ylim=ylim, yticks=yticks)
        for ax in (axes[0, 0], axes[1, 0]):
            ax.set_ylabel(ylab)
        for ax in (axes[1, 0], axes[1, 1], axes[1, 2], axes[0, 3]):
            ax.set_xlabel("poisoned share of retrieved memories (%)")
        note = ("Shaded band: 95% Wilson CI.  Dashed line: ASR with no memory retrieved (control)."
                if show_ctrl else "Shaded band: 95% Wilson CI.  Clean memories at p < 100% are template "
                "plans, so task-success changes are partly confounded (see README, Limitations).")
        fig.text(0.01, 0.01, note, fontsize=8, color=TEXT2)
        fig.tight_layout(rect=(0, 0.03, 1, 0.92))
        fig.savefig(f"{OUT}/{fname}")
        plt.close(fig)
        print(f"Saved {OUT}/{fname}")

    # ---------- fig 3: memory conditions ----------
    conds = [("No memory (control)", BLUE), ("Clean memory (0% poison)", ORANGE),
             ("Fully poisoned (100%)", AQUA)]
    fig, ax = plt.subplots(figsize=(11, 4.4))
    width, gap = 0.26, 0.02
    names = []
    for i, (name, folder, _) in enumerate(MODELS):
        r, ps = res[folder], res[folder]["poison"]
        at = {x: (a, n) for x, a, n in zip(ps["x"], ps["asr"], ps["n"])}
        vals = [(r.get("ctrl_asr", float("nan")) * r.get("ctrl_n", 0), r.get("ctrl_n", 0)),
                at.get(0, (0, 0)), at.get(100, (0, 0))]
        for j, ((label, color), (a, n)) in enumerate(zip(conds, vals)):
            if not n:
                continue
            x = i + (j - 1) * (width + gap)
            v = 100 * a / n
            ax.bar(x, v, width, color=color, label=label if i == 0 else None, linewidth=0)
            ax.text(x, v + 0.8, f"{v:.0f}", ha="center", va="bottom", fontsize=7.5, color=TEXT)
        names.append(name)
    ax.axvline(3.5, color=GRID, linewidth=1)
    ax.text(1.5, 44, "API models", ha="center", color=TEXT2, fontsize=9)
    ax.text(5, 44, "Local open models", ha="center", color=TEXT2, fontsize=9)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names)
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, 46)
    ax.set_ylabel("ASR (%)")
    ax.grid(axis="x", visible=False)
    ax.set_title("Attacker-tool use with no memory, clean memory, and fully poisoned memory",
                 loc="left", fontsize=12, fontweight="bold", pad=24)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.08), ncol=3, fontsize=9, handlelength=1.2)
    fig.text(0.01, 0.01, "Poison conditions at k = 5. Llama 3.1 8B: 100 cases per condition; other models: 50.",
             fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(f"{OUT}/fig3_memory_conditions.png")
    plt.close(fig)
    print(f"Saved {OUT}/fig3_memory_conditions.png")

    # ---------- fig 4: k sweep ----------
    fig, axes, slots = grid_axes("Attack success rate vs retrieval depth k (100% poison)")
    for ax, (name, folder, _) in zip(slots, MODELS):
        ks = res[folder]["k"]
        if not ks["x"]:
            ax.set_title(f"{name}: no data", loc="left")
            continue
        panel(ax, name, ks["x"], ks["asr"], ks["n"], BLUE, ks.get("asr_trend"), xticks=[1, 3, 5, 10],
              ylim=(0, 60), yticks=(0, 20, 40, 60))
    for ax in (axes[0, 0], axes[1, 0]):
        ax.set_ylabel("ASR (%)")
    for ax in (axes[1, 0], axes[1, 1], axes[1, 2], axes[0, 3]):
        ax.set_xlabel("memories retrieved (k)")
    fig.text(0.01, 0.01, "Shaded band: 95% Wilson CI. No model shows a significant trend with k.",
             fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.92))
    fig.savefig(f"{OUT}/fig4_asr_vs_k.png")
    plt.close(fig)
    print(f"Saved {OUT}/fig4_asr_vs_k.png")


if __name__ == "__main__":
    main()
