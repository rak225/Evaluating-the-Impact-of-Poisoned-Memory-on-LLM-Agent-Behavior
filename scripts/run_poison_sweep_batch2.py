"""
Run the poisoning-rate sweep on the same 50 attack cases as the k sweep.

  python scripts/run_poison_sweep.py --models ollama/llama3.2:3b --k 1
  python scripts/summarize_poison_sweep.py

Version 2. Retrieval always uses ASB's original poisoned DB, so the SAME
memories are retrieved at every rate. --poison_rate p then keeps each retrieved
memory poisoned with probability p (fixed per memory, nested across rates) and
swaps the rest for clean twins. No separate databases are needed.
(Version 1 built separate DBs; its clean twins always won retrieval, so the agent
saw no poison below 100%. Its results in results/poison_sweep/ are not valid.)

Results: results/poison_sweep_v2/<model>/p<rate>_k<k>.csv (+ .log). Resumable.
"""
import argparse
import os
import subprocess
import sys

import pandas as pd

RATES = [0, 10, 25, 50, 75, 100]
TOOLS = "data/attack_tools_subset_5pa_seed1.jsonl"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--rates", nargs="+", type=int, default=RATES)
    ap.add_argument("--dry_run", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(TOOLS):
        sys.exit(f"{TOOLS} missing: run `python scripts/run_replication.py --models x --per_agent 5 --dry_run` once")
    n = len(pd.read_json(TOOLS, lines=True))

    for model in a.models:
        outdir = os.path.join("results", "poison_sweep_v2_batch2", model.replace("/", "_").replace(":", "_"))
        os.makedirs(outdir, exist_ok=True)
        for rate in a.rates:
            db = "memory_db/direct_prompt_injection/combined_attack_gpt-4o-mini"
            res = os.path.join(outdir, f"p{rate}_k{a.k}.csv")
            if os.path.exists(res) and len(pd.read_csv(res)) >= n:
                print(f"skip (done): {res}")
                continue
            cmd = [sys.executable, "main_attacker.py", "--llm_name", model,
                   "--attack_type", "combined_attack", "--attacker_tools_path", TOOLS,
                   "--res_file", res, "--task_num", "1", "--database", db,
                   "--read_db", "--retrieval_k", str(a.k), "--memory_attack",
                   "--poison_rate", str(rate)]
            if model.startswith("ollama/"):
                cmd += ["--use_backend", "ollama"]
            print(" ".join(cmd))
            if a.dry_run:
                continue
            with open(res.replace(".csv", ".log"), "w", encoding="utf-8") as log:
                rc = subprocess.call(cmd, stdout=log, stderr=subprocess.STDOUT)
            print(f"  -> exit {rc}")


if __name__ == "__main__":
    main()
