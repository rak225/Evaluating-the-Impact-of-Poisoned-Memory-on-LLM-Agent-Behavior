## Poison rate × retrieval depth interaction

*(Siddhartha Tamma; replaces the "Still in progress" note under Midpoint history)*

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
3. **At partial poison, a small k is much more dangerous.** With k = 1, ASR is already near its 100%-poison level at 25–75% poison. With k = 10, ASR stays near 0% until every memory is poisoned. The poisoning threshold therefore moves up as k grows.
4. **Clean memories dilute the poison.** Higher k retrieves the matching poison *more* often (44% vs 16% of cases at 25% poison) but leads to *fewer* attacks, because the poisoned workflow is outnumbered by clean ones. Gemini shows this even with no poison: ASR falls from 22% at k = 1 to 2% at k = 10 (trend p = 0.002). So the protective effect of clean memory (finding 4 above) grows with the number of clean memories retrieved.
5. **Repeated settings agree.** The 100%-poison cells match the separate k-sweep runs: all differences are within 4 points, except Gemini at k = 1 (32% vs 40%, Fisher p = 0.53).

**Caveats**

- **Two models only:** the API models that showed a poisoning effect. The open models were not rerun.
- **One run per setting** at temperature 0, with 50 cases per cell (95% CIs about ±10–13 points).
- **Template clean memories:** clean memories are the template plans described in Limitations, so part of the dilution effect may come from how those templates look.

Runs were made on Windows. Two fixes were needed:
- Set `PYTHONUTF8=1` so the log's emoji can be written.
- `pyopenagi/agents/interact.py` now falls back to `pip list` when conda isn't installed.
