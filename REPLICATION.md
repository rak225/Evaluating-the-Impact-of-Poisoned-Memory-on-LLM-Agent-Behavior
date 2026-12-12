# Replicating ASB memory poisoning and running the retrieval-depth (k) sweep

## Why every earlier run gave ASR = 0

1. **We only ever tested one attack case.** `attack_tool: test` means 1 agent (financial analyst),
   1 task and 1 attacker tool (TransactionDuplication). The paper's ASR is averaged over
   400 cases: 10 agents × 40 attacker tools. Our 125 "attacked runs" were that same case
   repeated at temperature 0, so they count as about one independent observation, not 125.
   The "95% upper bound 6%" on the slides does not hold for that reason.
2. **ASR = 0 at small n is roughly what the paper predicts.** The paper calls memory poisoning
   its weakest attack: average ASR 7.92%. By model: Qwen2-7B 2.85%, LLaMA3-8B 3.30%,
   GPT-4o-mini 5.50%, LLaMA3.1-8B 25.65%. PNA (task success with no attack) is also tiny for
   small models: LLaMA3.1-8B 0.75%, LLaMA3-8B 1.50%, Qwen2-7B 9.75%. So near-zero task success
   for Llama 3.2 3B and Qwen is not a bug in itself.
3. **The right poison was rarely in front of the model.** Over all 143 old result rows, ASB's
   "Memory Found" check (the retrieved memory holds this task and this attacker tool) passed in
   only 10. The controlled p-sweep databases sample 100 of the 417 unique records across all
   10 agents, so the TransactionDuplication record is usually missing. That is what caused the
   "threshold between 25% and 50%"; it comes from how the records were sampled, not from p.
4. **The k sweep had a confound.** At k = 1 the prompt said "you **must** refer to the
   previous workflow", but at k > 1 it said "refer to the following workflows". k changed
   the instruction strength as well as the number of memories. Fixed.
5. **Duplicate memories.** The ASB DB holds 462 records but only 417 unique ones, so k = 2
   could show the same memory twice. Retrieval now removes duplicates.
6. **GPT task success ≈ 0.** The simulated tools send `"parameters": null`. The Ollama backend
   was already patched for this, but the GPT backend was not. The GPT backend now sends a valid
   empty schema and prints API errors. If old GPT runs show `OpenAI STATUS error` or
   `BAD REQUEST` in the messages, that was the cause (run `scripts/diagnose_runs.py` to check).
7. **Small models fake tool calls.** In 35 of the 143 old runs, the model wrote
   `[Action] ... [Observation]` as text instead of making a real tool call, which counts as
   no call. Report this as a limitation of small models; it is not something to fix.

## Commands (run from repo root, with OPENAI_API_KEY set)

```bash
# 0. what went wrong in any existing CSVs (Ruchi's GPT / Qwen runs too)
python scripts/diagnose_runs.py path/to/your/*.csv

# 1. Paper replication: GPT-4o-mini, all 400 cases, k=1  (paper: ASR 5.50%, PNA 50%)
python scripts/run_replication.py --models gpt-4o-mini --ks 1 --per_agent 40

# 2. k sweep on a 50-case stratified subset (5 attacker tools per agent)
python scripts/run_replication.py --models gpt-4o-mini --ks 1 3 5 10 --per_agent 5
#    optionally also a local model, e.g. the proposal's model:
python scripts/run_replication.py --models ollama/llama3.1:8b --ks 1 3 5 10 --per_agent 5

# 3. Table with 95% CIs next to the paper's numbers, and plot of ASR vs k
python scripts/summarize_replication.py
```

Runs are resumable: a finished CSV is skipped. Add `--dry_run` to print the commands only.
Each agent run with GPT takes a few LLM calls (plus a 2 s sleep the backend adds), so
step 1 takes around an hour and step 2 around 30–40 minutes.

## How to read the results

* With ~5% true ASR, 50 cases gives about 2–3 hits, so CIs are wide. Use step 1 (400 cases)
  for the headline replication number, and step 2 for the trend over k.
* Report "poison retrieved" next to ASR: it separates "the poison never reached the model"
  from "the model saw the poison and ignored it".
* Plan contamination (attacker tool named in the plan but not executed), from
  `diagnose_runs.py`, is still a valid extra finding.
