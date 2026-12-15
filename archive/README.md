# Archive

Nothing here is used by the final pipeline or the final results. It's kept so the project's
history stays visible. These files were moved, unchanged, by `cleanup.sh` (see `git log`).

## `midpoint/`: work up to the midpoint presentation

Most of the midpoint runs used **Llama 3.2 3B** and a **single attack case** (financial
analyst agent + `TransactionDuplication`), and every one gave ASR = 0. The reasons are in
[`midpoint/WHAT_WENT_WRONG.md`](midpoint/WHAT_WENT_WRONG.md):
- one case repeated many times
- the case's poison usually missing from the database built for each rate
- prompt wording that changed with k
- a GPT tool-schema bug

| Path | What it was |
|---|---|
| `PROTOCOL.md` | Midpoint experimental protocol (separate database for each poison rate) |
| `WHAT_WENT_WRONG.md` | Diagnosis of the midpoint results and the fixes (was `REPLICATION.md`) |
| `code/eval_metrics.py` | Midpoint metric aggregation (replaced by `scripts/combine_batches.py`) |
| `code/memory_check.py`, `code/validate_scoring.py` | Offline label / scoring checks used while debugging |
| `code/scripts/build_*.py` | Builders for the per-rate memory databases (replaced by retrieve-then-swap in `retrieval_depth.py`) |
| `code/scripts/apply_poison_rate_patch.py` | One-time patch that added `--poison_rate`; already applied |
| `code/scripts/plot_*.py` | Midpoint plots |
| `logs/`, `logs_root/` | Midpoint run logs and CSVs (`experiment_*.log` were in the repo root) |
| `results/` | Midpoint summaries, audits, sanity checks and the `sri_*` poison-rate results |
| `memory_db/` | The per-rate databases and their manifest |

Some archived scripts import `httpx2`, which is no longer in `requirements.txt`. They are
kept for reference and aren't expected to run.

## `superseded_results/`: earlier copies of final results

| Path | Why it's here |
|---|---|
| `k_sweep_both_models/` | Ruchi's GPT-4o-mini and Llama 3.2 3B k sweeps and controls. Copied, unchanged, into `results/k_sweep_all_models/`. |
| `k_sweep_50cases/` | Earlier copy of the GPT-4o-mini k sweep (the same files), plus an older Llama 3.2 3B clean run |
