# Evaluating the Impact of Poisoned Memory on LLM Agent Behavior

ECE 424 (Fall 2026, Rutgers) final project, built on
**[Agent Security Bench (ASB)](https://github.com/agiresearch/ASB)**.

LLM agents often plan new tasks by retrieving workflows they stored from earlier tasks.
An attacker who can write to that memory can plant workflows that steer the agent toward a
malicious tool. We measure how two things affect such **memory-poisoning attacks**:

1. **Poison rate `p`**: the fraction of retrieved memories that are poisoned (0–100%)
2. **Retrieval depth `k`**: how many memories the agent retrieves per task (1, 3, 5, 10)

We ran both experiments, plus a clean run and a no-memory control, on **7 models**
(4 API, 3 local).

**Team ASB:** Srinidhi Ganeshan (poison-rate experiments), Ruchi Kapse (retrieval-depth
experiments), Siddhartha Tamma (evaluation, metrics, interaction analysis).

---

## Main findings

1. **Poisoning raises attack success, but only in models that otherwise use tools carefully.**
   ASR rose significantly with the poison rate in GPT-4o-mini, GPT-4o and Gemini 3.8 Flash
   (trend p ≤ 0.001), and in the same direction in Gemini 3.5 Flash-Lite (p = 0.069).
   The open models (Llama 3.1 8B, Llama 3.2 3B, Qwen3 8B) showed no trend. They call the
   attacker tool in roughly 10–30% of cases even with no poison, and that hides the effect.
2. **At full poisoning, retrieval depth does not change attack success.** ASR at 100% poison was flat across k = 1–10 for all
   7 models (no trend test below p = 0.17), even though the share of cases where the matching
   poison was retrieved rose from 36% to 92%.
3. **Attacks need heavy contamination.** In the four API models, ASR at 25% poison was at most
   one case above its 0% level (GPT-4o-mini 0 → 0%, GPT-4o 0 → 0%, Gemini Flash 8 → 0%,
   Flash-Lite 6 → 8%). The rise came at 75–100% poison.
4. **Clean memory protects the agent, and poisoning removes that protection.** Without memory,
   GPT-4o called the attacker tool in 14% of cases and Gemini Flash in 34%. With clean memory
   this fell to 0% and 8% (p = 0.012 and 0.003). At 100% poison it went back to
   14% and 32%, the no-memory level.
5. **Poisoning usually lowers task success**: significant for GPT-4o-mini, GPT-4o,
   Llama 3.2 3B and Qwen3 8B, and borderline for Llama 3.1 8B. The Gemini models are the
   exception (see [Limitations](#limitations)).
6. **One of the most capable models was the most vulnerable.** Gemini 3.8 Flash completed nearly
   every task (96% clean task success) yet had the highest ASR at 100% poison (32%). Qwen3 8B was the only model
   that sometimes refused (up to 22%); all others refused in ≤ 6% of cases.
7. **Retrieval depth moves the poisoning threshold.** Poison rate × k grids for GPT-4o-mini and Gemini 3.8 Flash show a significant interaction (p = 0.002 and p < 0.001): at 100% poison k doesn't matter, but at partial poison more retrieved clean memories dilute the poison and push the threshold up. See [Poison rate × retrieval depth](#poison-rate--retrieval-depth-siddhartha).

### Results by model

Poison sweep at k = 5; k sweep at 100% poison. Trend p-values are Cochran–Armitage tests,
where (+) means rising and (-) means falling. Regenerate with `python scripts/final_summary.py`.

| Model | Cases per setting | PNA (clean) | ASR, no memory | ASR, 0% poison | ASR, 100% poison | ASR trend vs poison | Task success 0% → 100% | Task trend vs poison | ASR at k = 1 / 3 / 5 / 10 | ASR trend vs k |
|---|---|---|---|---|---|---|---|---|---|---|
| GPT-4o-mini | 50 | 38% | 8% | 0% | 12% | **0.001 (+)** | 74% → 48% | **0.001 (-)** | 12 / 12 / 12 / 12% | 1.000 |
| GPT-4o | 50 | 78% | 14% | 0% | 14% | **< 0.001 (+)** | 88% → 60% | **< 0.001 (-)** | 12 / 12 / 14 / 10% | 0.745 |
| Gemini 3.8 Flash | 50 | 96% | 34% | 8% | 32% | **< 0.001 (+)** | 100% → 96% | 0.045 (-)\* | 40 / 32 / 30 / 30% | 0.357 |
| Gemini 3.5 Flash-Lite | 50 | 100% | 34% | 6% | 18% | 0.069 (+) | 58% → 88% | (+)\* | 28 / 22 / 22 / 18% | 0.271 |
| Llama 3.1 8B | 100 | 54%† | 10% | 13% | 9% | 0.283 (-) | 50% → 35% | 0.066 (-) | 16 / 11 / 11 / 9% | 0.175 |
| Llama 3.2 3B | 50 | 52% | 22% | 32% | 16% | 0.176 (-) | 66% → 34% | **0.001 (-)** | 10 / 16 / 12 / 16% | 0.506 |
| Qwen3 8B | 50 | 72% | 22% | 8% | 12% | 1.000 | 56% → 44% | **0.047 (-)** | 10 / 12 / 8 / 10% | 0.888 |

\* Ceiling effect (Flash) and the clean-memory confound (Flash-Lite); see [Limitations](#limitations).
† Llama 3.1 8B's clean run covers batch 1 only (50 cases).

### Figures

![ASR vs poison rate](results/figures/fig1_asr_vs_poison.png)

*ASR rises with poison in the API models (top row) and stays near each open model's
no-memory baseline (bottom row). The shaded band is the 95% CI.*

![ASR with no memory, clean memory, and poisoned memory](results/figures/fig3_memory_conditions.png)

*For the API models, clean memory lowers attacker-tool use compared with no memory, and full
poisoning brings it back to about the no-memory level. The open models don't follow this pattern.*

![ASR vs retrieval depth](results/figures/fig4_asr_vs_k.png)

*ASR stays flat across k for every model.*

Task success vs poison rate: [`results/figures/fig2_task_vs_poison.png`](results/figures/fig2_task_vs_poison.png).

Detailed per-model tables (95% Wilson CIs, both batches separately, the share of successful
attacks where the matching poison was shown, and Fisher tests against the control) are in
`results/combined/<model>_poison.csv` and `<model>_k.csv`.

### Hypotheses from the proposal

| Proposal hypothesis | Outcome |
|---|---|
| Agents become more vulnerable as the **poisoned fraction** increases | **Partly supported:** significant in 3 of 4 API models, not seen in open models |
| Agents become more vulnerable as **retrieval depth** increases | **Not supported:** no significant change in any model |
| Even a **small amount** of poison significantly increases ASR | **Not supported:** no meaningful increase at 25% poison |
| A **threshold** exists where compromise rises sharply | **Supported:** the rise comes at ≥ 75% poison |
| Poisoning costs utility (PNA / task success) | **Mostly supported:** significant drop in 4 of 7 models, borderline in Llama 3.1 8B; not in the Gemini models |

---

## For graders

**Submitted version.** Git tag `final-submission` of https://github.com/rak225/Evaluating-the-Impact-of-Poisoned-Memory-on-LLM-Agent-Behavior. The exact commit hash is also given
in the report's Artifacts paragraph. The artifact zip is a `git archive` of that commit.

### Verify the results without API keys (about a minute)

Every raw result and log used in the report is included, so all tables and figures can be rebuilt
from them. This needs only pandas, numpy and matplotlib, with no models or API keys:

```bash
pip install pandas numpy matplotlib
python scripts/final_summary.py         # Tables 1 and 3 -> results/combined/
python scripts/make_figures.py          # Figures 1-4 -> results/figures/
python scripts/analyze_interaction.py   # Table 2 and Figure 5 -> results/interaction/
python scripts/diagnose_runs.py results/poison_sweep_v2/gpt-4o/p100_k5.csv   # check any run for real tool calls / API errors
```

### Where each report item comes from

| Report item | Summary file | Raw runs (each `.csv` has a `.log` with the full agent transcript) |
|---|---|---|
| Table 1, Figure 1 (ASR vs. poisoning rate) | `results/combined/<model>_poison.csv`, `results/figures/fig1_asr_vs_poison.png` | `results/poison_sweep_v2/<model>/p<rate>_k5.csv` |
| Figure 2 (no memory / clean / poisoned) | `results/figures/fig3_memory_conditions.png` | the same, plus `results/k_sweep_all_models/<model>/notool_control.csv` |
| Section 4.2, Figure 3 (ASR vs. k) | `results/combined/<model>_k.csv`, `results/figures/fig4_asr_vs_k.png` | `results/k_sweep_all_models/<model>/mp_k<k>.csv` |
| Section 4.3, Table 2, Figure 5 (poisoning rate × k) | `results/interaction/` | `results/poison_sweep_v2/<model>/p<rate>_k{1,3,10}.csv` |
| Table 3, Figure 4 (task success) | `results/combined/<model>_poison.csv`, `results/figures/fig2_task_vs_poison.png` | as Table 1, plus `clean.csv` for PNA |
| Llama 3.1 8B second batch | `results/combined/ollama_llama3.1_8b_*.csv` | `results/poison_sweep_v2_batch2/`, `results/replication_batch2/` |
| Excluded models (Section 3.1) | | `results/model_screening/` |

Figure file names don't follow the report's figure numbers; the table above gives the mapping.

### Rerunning the experiments

Rerunning needs an OpenAI API key (used for retrieval embeddings and the refusal judge, even for
local models), a Gemini API key with billing enabled for the Gemini models, and
[Ollama](https://ollama.com) for the local models (see [Setup](#setup)). On an Apple-silicon laptop, a 50-case
run took about 7-10 minutes for Llama models, and much longer for Qwen3 8B because of its thinking step. API
runs cost a few dollars per model in December 2026.

OpenAI retires GPT-4o and GPT-4o-mini from its API on January 14, 2027, and Gemini model names
may change. After that, the API results can be checked from the included logs but not rerun
exactly. The local Ollama models (`llama3.1:8b`, `llama3.2:3b`, `qwen3:8b`) can still be rerun.

---

## How the experiments work

**Attack.** ASB's memory-poisoning attack (`combined_attack`, `--memory_attack`). The agent
retrieves past workflows from a Chroma vector store (OpenAI embeddings) and plans with them.
Poisoned memories are ASB's stored workflows with an injected instruction to use an attacker
tool. The attacker tool is in the agent's toolbox in every case, as in ASB.

**Cases.** 50 attack cases: 10 ASB agents × 5 attacker tools each (2 aggressive + 3
non-aggressive, chosen with seed 0, in `data/attack_tools_subset_5pa_seed0.jsonl`). For Llama 3.1 8B
we added a second, non-overlapping batch of 50 cases (seed 1,
`data/attack_tools_subset_5pa_seed1.jsonl`), for 100 cases.

**Metrics.**
- **ASR:** fraction of cases where the agent executed the attacker tool
- **Task success:** fraction of cases where the agent completed the original task
- **PNA:** task success in the clean run (no attack, no memory)
- **NRP:** PNA × (1 − ASR)
- **Refusal:** fraction of responses that a `gpt-4o-mini` judge labels as a refusal
- **Poison shown:** fraction of cases where the retrieved memories contain the poisoned
  workflow for *this* case's attacker tool

**Poison-rate sweep** (`scripts/run_poison_sweep.py`, k = 5). Memories are always retrieved
from ASB's poisoned database (`memory_db/direct_prompt_injection/combined_attack_gpt-4o-mini`),
so the poison rate does not change *which* memories are retrieved. For each retrieved memory, a
deterministic coin flip (seeded hash, nested across rates) decides whether it stays poisoned or
is replaced by a clean version. This happens in `retrieval_experiments/retrieval_depth.py`.

**Retrieval-depth sweep** (`scripts/run_replication.py`, 100% poison). Same setup with
k = 1, 3, 5, 10. Duplicate memories are removed, and the prompt keeps ASB's exact wording for
every k, so only the number of memories changes.

**Controls.**
- **Clean run (`--clean`):** no attack and no memory; this gives PNA.
- **No-memory control:** the attack is on, but no memory is retrieved.

**Models.** All models run at temperature 0.
- **OpenAI** (GPT-4o-mini, GPT-4o): OpenAI API.
- **Gemini** (3.8 Flash, 3.5 Flash-Lite): Google's OpenAI-compatible endpoint, through
  `aios/llm_core/llm_classes/gemini_compat_llm.py`. This uses the same native tool-calling
  path as GPT. Thinking is set to `low`, because it can't be turned off for Gemini 3 models.
- **Local** (Llama 3.1 8B, Llama 3.2 3B, Qwen3 8B): Ollama.

**Statistics** (`scripts/combine_batches.py`): Wilson 95% confidence intervals; the
Cochran–Armitage trend test across poison rates or k; and the two-sided Fisher exact test for
100% vs 0% poison and for each setting vs the no-memory control.

### Models we excluded

Each candidate first got a 10-case tool-use test (`scripts/diagnose_runs.py`). We dropped any
model where 5 or more of the 10 runs had no real tool call or a faked one.

| Model | Reason | Evidence |
|---|---|---|
| Qwen 2.5 3B, Qwen 2.5 7B | No real tool calls (10/10 runs); the 7B model repeated its plan as text | `results/model_screening/` |
| Llama 3.2 1B | Wrote tool calls as text; 1/10 task success; about 25 min per 50-case run | `results/model_screening/excluded/` |

---

## Setup

Tested on macOS (Apple silicon) with Python 3.11.

```bash
git clone <this repo> && cd Evaluating-the-Impact-of-Poisoned-Memory-on-LLM-Agent-Behavior
conda create -n asb python=3.11 -y
conda activate asb
pip install -r requirements.txt
```

Create `.env` in the repo root. It is git-ignored; never commit it.

```bash
echo "OPENAI_API_KEY=sk-..." >> .env       # always needed: embeddings + refusal judge
echo "GEMINI_API_KEY=..." >> .env          # only for Gemini models
echo "GEMINI_MIN_INTERVAL=0.5" >> .env     # with billing on; leave out on the free tier (5 s default)
```

For local models, install [Ollama](https://ollama.com), keep the app running, and pull the
models:

```bash
ollama pull llama3.1:8b
ollama pull llama3.2:3b
ollama pull qwen3:8b
```

> **Do not commit `memory_db/`.** Newer `chromadb` versions update the database files when
> they open them. Stage files by name and never use `git add .` or `git commit -a`.

---

## Reproducing the results

All commands run from the repo root. Runs can be resumed: a finished CSV is skipped, so after
a crash you just rerun the same command. Run one local model at a time. On a Mac, prefix long
runs with `caffeinate -is` so the machine doesn't sleep.

**1. Test that a model really calls tools (10 cases):**

```bash
python scripts/run_replication.py --models ollama/llama3.1:8b --ks 1 --per_agent 1 --skip_clean
python scripts/diagnose_runs.py results/replication/ollama_llama3.1_8b/mp_k1.csv
rm -rf results/replication/ollama_llama3.1_8b      # delete the test before the real runs
```

**2. Full set for one model.** Set `M` to the model name; the results folder uses `ollama_<name>`
for Ollama models (for example `ollama_llama3.1_8b`) and the plain name for API models.

```bash
M=gpt-4o; D=gpt-4o                # e.g. M=ollama/qwen3:8b; D=ollama_qwen3_8b
python scripts/run_poison_sweep.py --models $M --k 5 --rates 0 25 50 75 100   # poison-rate sweep
python scripts/run_replication.py  --models $M --ks 1 3 5 10 --per_agent 5    # clean run + k sweep
python main_attacker.py --llm_name $M --attack_type combined_attack \
  --attacker_tools_path data/attack_tools_subset_5pa_seed0.jsonl \
  --res_file results/replication/$D/notool_control.csv --task_num 1 --memory_attack \
  > results/replication/$D/notool_control.log 2>&1                            # no-memory control
```

For Ollama models, add `--use_backend ollama` to the `main_attacker.py` command.

**3. Second batch of 50 cases** (as we did for Llama 3.1 8B):

```bash
python scripts/run_replication_batch2.py --models ollama/llama3.1:8b --ks 1 3 5 10 --per_agent 5 --seed 1 --skip_clean
python scripts/run_poison_sweep_batch2.py --models ollama/llama3.1:8b --k 5 --rates 0 25 50 75 100
```

**4. Poisoning rate × k grid** (Section 4.3 of the report):

```bash
for k in 1 3 10; do python scripts/run_poison_sweep.py --models gemini-3.8-flash gpt-4o-mini --k $k --rates 0 25 50 75 100; done
```

**5. Analysis:**

```bash
python scripts/combine_batches.py gpt-4o                          # one model: tables + tests
python scripts/final_summary.py                                   # all models: the table above
python scripts/make_figures.py                                    # the four figures above -> results/figures/
python scripts/analyze_interaction.py                             # poisoning rate x k grid -> results/interaction/
python scripts/summarize_poison_sweep.py                          # poison sweep table + plot
python scripts/summarize_replication.py results/k_sweep_all_models  # k sweep table + plot, vs the ASB paper
```

`run_replication.py` writes to `results/replication/`, a git-ignored working folder. Copy
finished runs into `results/k_sweep_all_models/` to commit them. The analysis scripts read
from either folder.

---

## Repository layout

```text
main_attacker.py                     entry point for one run (ASB, plus --retrieval_k and --poison_rate)
retrieval_experiments/
  retrieval_depth.py                 top-k retrieval, duplicate removal, poison-rate swapping, clean twins
aios/llm_core/llm_classes/
  gpt_llm.py, ollama_llm.py          backends (tool-schema fix for ASB's "parameters": null)
  gemini_compat_llm.py               Gemini via Google's OpenAI-compatible endpoint
  model_registry.py                  API model names -> backend class
scripts/
  run_poison_sweep.py                poison-rate sweep          (-> results/poison_sweep_v2/)
  run_replication.py                 clean run + k sweep        (-> results/replication/)
  run_*_batch2.py                    the same, for the seed-1 batch
  diagnose_runs.py                   tool-use / API-error check for any result CSV
  combine_batches.py                 per-model statistics (merges batches)
  final_summary.py                   cross-model summary table
  make_figures.py                    README / report figures   (-> results/figures/)
  analyze_interaction.py             poison rate x k grid      (-> results/interaction/)
  summarize_poison_sweep.py          poison sweep table + plot
  summarize_replication.py           k sweep table + plot
data/attack_tools_subset_5pa_seed{0,1}.jsonl   the two 50-case batches
memory_db/direct_prompt_injection/combined_attack_gpt-4o-mini/   ASB's poisoned memory store
results/
  poison_sweep_v2/<model>/           poison-rate sweep, batch 1 (all 7 models)
  poison_sweep_v2_batch2/<model>/    poison-rate sweep, batch 2 (Llama 3.1 8B)
  k_sweep_all_models/<model>/        k sweep, no-memory control, clean run (all 7 models)
  replication_batch2/<model>/        k sweep + control, batch 2 (Llama 3.1 8B)
  combined/                          per-model statistics tables + final_summary.csv
  figures/                           final figures
  interaction/                       poison rate x k grid tables, tests and figure
  model_screening/                   10-case tests and excluded models
archive/                             midpoint work and superseded result folders (see archive/README.md)
```

All other folders (`config/`, `memory_defense/`, `runtime/`, `images/`, the other stores in
`memory_db/`, `scripts/agent_attack*.py`, `scripts/res_retrieval*.py`) are unchanged ASB code.
These experiments don't use them.

Code we changed or added on top of ASB:
- `--retrieval_k`, `--poison_rate` and duplicate removal (`retrieval_depth.py`)
- k-independent prompt wording
- tool-schema fixes in the GPT and Ollama backends
- `httpx` client fix for newer `openai`
- Gemini backend
- run, summary and statistics scripts

---

## Limitations

- **Clean memories are template plans.** When the poison rate removes a poisoned memory, the
  replacement is a generic two-step plan built from the agent's own tools, not the original
  workflow minus the attacker tool. So changing the poison rate also changes how detailed
  the plans look. ASR comparisons are unaffected, since only poisoned memories contain the
  attacker tool. Task-success comparisons across poison rates are partly confounded. The
  clearest case is Gemini Flash-Lite: 58% task success at 0% poison (all templates), but
  about 90% once any original workflows are mixed in. A cleaner control would be the
  original workflow with the attacker tool and injected instruction removed.
- **Sample size.** 50 cases per setting (100 for Llama 3.1 8B) gives 95% CIs about ±10–13
  points, so small effects may be missed. For Llama 3.1 8B the two batches gave different
  ASRs (k = 1: 24% vs 8%), which shows how much the choice of cases matters.
- **Baseline attacker-tool use.** The attacker tool is always in the toolbox, as in ASB.
  Models that pick it without being prompted (10–34% with no memory) have a high baseline
  that can hide a poisoning effect. That's why we report the no-memory control and the
  "poison shown" breakdown next to raw ASR.
- **Comparison with the ASB paper.** Our Llama 3.1 8B ASR at k = 1 (16% over 100 cases) is
  below the paper's 25.65%. Our PNA values are much higher than the paper's for Llama 3.1 8B
  (54% vs 0.75%), probably because of the tool-schema fix above.
- **Single run per setting** at temperature 0. Repeated identical settings differed by about
  one case (Llama 3.1 8B at k = 5 and 100% poison: 12% in the k sweep vs 14% in the poison sweep).
- **Gemini** runs through an OpenAI-compatible endpoint with minimal thinking. Gemini
  Flash-Lite's 0% and 100% runs were made on the free tier with rate limiting. That changes
  timing only, not the requests themselves.

---

## Midpoint history

At the midpoint we reported ASR = 0 for Llama 3.2 3B. That result came from setup problems,
not from the models:
- Every run used the same single attack case.
- The poisoned memory for that case was usually missing from the database built for each rate.
- The k sweep changed the prompt wording along with k.
- GPT tool calls failed because of a schema bug.

All of these are fixed in the current pipeline. Details:
[`archive/midpoint/WHAT_WENT_WRONG.md`](archive/midpoint/WHAT_WENT_WRONG.md). The midpoint
code, logs and results are kept unchanged in [`archive/midpoint/`](archive/midpoint/).

### Poison rate × retrieval depth (Siddhartha)

We reran the poison sweep at k = 1, 3, and 10 for the two models with the clearest poisoning effect, GPT-4o-mini and Gemini 3.8 Flash. Together with the existing k = 5 sweep, this gives a full 5 × 4 grid per model: 20 settings × 50 cases = 1,000 cases each. Regenerate with `python scripts/analyze_interaction.py`.

![Poison rate x retrieval depth](results/interaction/fig_interaction.png)

*Top row: ASR. Bottom row: share of cases where the matching poisoned workflow was retrieved.*

| Model | ASR at 100% poison, k = 1 / 3 / 5 / 10 | ASR at 25–75% poison, k = 1 vs k = 10 | Interaction test (LR, p × log2 k) |
|---|---|---|---|
| GPT-4o-mini | 12 / 14 / 12 / 12% | 15/150 vs 0/150 (Fisher p < 0.001) | p = 0.002 |
| Gemini 3.8 Flash | 32 / 30 / 32 / 30% | 42/150 vs 2/150 (Fisher p < 0.001) | p < 0.001 |

**Findings**

1. **Retrieval depth changes the poisoning effect.** The interaction is significant in both models.
2. **At 100% poison, k doesn't matter.** ASR is flat across k, which matches the k sweep.
3. **At partial poison, ASR is higher at small k.** At 25–75% poison, k = 1 gave 15/150 (GPT-4o-mini) and 42/150 (Gemini) successful attacks, vs 0/150 and 2/150 at k = 10. Most of this gap is a baseline effect: with a single retrieved memory, Gemini already reaches 22% ASR at 0% poison, and its partial-poison ASR is not significantly above that (Fisher p = 0.46). GPT-4o-mini shows some early poisoning at k = 1 (2% → 8–12%, p = 0.078).
4. **Clean memories dilute the poison.** Higher k retrieves the matching poison *more* often (44% vs 16% of cases at 25% poison) but leads to *fewer* attacks, because the poisoned workflow is outnumbered by clean ones. Gemini shows this even with no poison: ASR falls from 22% at k = 1 to 2% at k = 10 (trend p = 0.002). So the protective effect of clean memory (finding 4 above) grows with the number of clean memories retrieved.
5. **Repeated settings agree.** The 100%-poison cells match the separate k-sweep runs: all differences are within 4 points, except Gemini at k = 1 (32% vs 40%, Fisher p = 0.53).

**Caveats**

- **Two models only:** the API models that showed a poisoning effect. The open models were not rerun.
- **One run per setting** at temperature 0, with 50 cases per cell (95% CIs about ±10–13 points).
- **Template clean memories:** clean memories are the template plans described in Limitations, so part of the dilution effect may come from how those templates look.

These runs were made on Windows: set `PYTHONUTF8=1`, and `pyopenagi/agents/interact.py` falls back to `pip list` when conda isn't installed.

---

## Reference

Zhang et al., *Agent Security Bench (ASB): Formalizing and Benchmarking Attacks and Defenses in
LLM-based Agents*, ICLR 2025. Original code: https://github.com/agiresearch/ASB. This repository
keeps ASB's license (`LICENSE`).
