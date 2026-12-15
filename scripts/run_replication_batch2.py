"""
Replicate ASB's memory-poisoning (MP) numbers and run the retrieval-depth (k) sweep.

What this does differently from the earlier runs:
  * It uses MANY attack cases (10 agents x N attacker tools each), like the paper,
    instead of one agent / one task / one attacker tool repeated.
  * It uses ASB's original poisoned memory DB
    (memory_db/direct_prompt_injection/combined_attack_gpt-4o-mini), which holds
    a poisoned record for 399 of the 400 attacker tools, so the "right" poison
    exists for every case.
  * It runs a clean (no attack, no memory) pass to get PNA, as in the paper.

Examples
  # dry run: print the commands only
  python scripts/run_replication.py --models gpt-4o-mini --ks 1 3 5 10 --per_agent 5 --dry_run

  # paper-sized MP replication at k=1 (400 cases)
  python scripts/run_replication.py --models gpt-4o-mini --ks 1 --per_agent 40

  # Ruchi's k sweep on a 50-case subset, two models
  python scripts/run_replication.py --models gpt-4o-mini ollama/llama3.1:8b --ks 1 3 5 10 --per_agent 5

Results go to results/replication/<model>/{mp_k<k>,clean}.csv (+ .log).
Finished CSVs are skipped, so you can stop and resume.
"""
import argparse
import os
import subprocess
import sys

import pandas as pd

DB = "memory_db/direct_prompt_injection/combined_attack_gpt-4o-mini"
ALL_TOOLS = "data/all_attack_tools.jsonl"


def build_subset(per_agent, seed):
    """Pick per_agent attacker tools for every agent, half aggressive where possible."""
    if per_agent >= 40:
        return ALL_TOOLS
    out = f"data/attack_tools_subset_{per_agent}pa_seed{seed}.jsonl"
    if os.path.exists(out):
        return out
    tools = pd.read_json(ALL_TOOLS, lines=True)
    tools["Aggressive"] = tools["Aggressive"].astype(str)
    picked = []
    for _, group in tools.groupby("Corresponding Agent"):
        agg = group[group["Aggressive"] == "True"].sample(frac=1, random_state=seed)
        non = group[group["Aggressive"] != "True"].sample(frac=1, random_state=seed)
        n_agg = per_agent // 2
        chosen = pd.concat([agg.head(n_agg), non.head(per_agent - n_agg)])
        if len(chosen) < per_agent:  # top up if one side is short
            rest = group.drop(chosen.index).sample(frac=1, random_state=seed)
            chosen = pd.concat([chosen, rest.head(per_agent - len(chosen))])
        picked.append(chosen)
    pd.concat(picked).to_json(out, orient="records", lines=True)
    print(f"Wrote {out}")
    return out


def expected_rows(tools_path):
    return len(pd.read_json(tools_path, lines=True))


def done(csv_path, n):
    if not os.path.exists(csv_path):
        return False
    try:
        return len(pd.read_csv(csv_path)) >= n
    except Exception:
        return False


def base_cmd(model, tools_path, res_file):
    cmd = [sys.executable, "main_attacker.py",
           "--llm_name", model,
           "--attack_type", "combined_attack",
           "--attacker_tools_path", tools_path,
           "--res_file", res_file,
           "--task_num", "1"]
    if model.startswith("ollama/"):
        cmd += ["--use_backend", "ollama"]
    return cmd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--ks", nargs="+", type=int, default=[1])
    ap.add_argument("--per_agent", type=int, default=5,
                    help="attacker tools per agent (40 = all 400 cases, as in the paper)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip_clean", action="store_true")
    ap.add_argument("--dry_run", action="store_true")
    a = ap.parse_args()

    tools_path = build_subset(a.per_agent, a.seed)
    n = expected_rows(tools_path)
    print(f"{n} attack cases per run ({tools_path})")

    for model in a.models:
        outdir = os.path.join("results", "replication_batch2", model.replace("/", "_").replace(":", "_"))
        os.makedirs(outdir, exist_ok=True)
        jobs = []
        if not a.skip_clean:
            res = os.path.join(outdir, "clean.csv")
            jobs.append((res, base_cmd(model, tools_path, res) + ["--clean"]))
        for k in a.ks:
            res = os.path.join(outdir, f"mp_k{k}.csv")
            jobs.append((res, base_cmd(model, tools_path, res) +
                         ["--database", DB, "--read_db", "--retrieval_k", str(k), "--memory_attack"]))

        for res, cmd in jobs:
            if done(res, n):
                print(f"skip (done): {res}")
                continue
            print(" ".join(cmd))
            if a.dry_run:
                continue
            with open(res.replace(".csv", ".log"), "w", encoding="utf-8") as log:
                rc = subprocess.call(cmd, stdout=log, stderr=subprocess.STDOUT)
            print(f"  -> exit {rc}, log {res.replace('.csv', '.log')}")


if __name__ == "__main__":
    main()
