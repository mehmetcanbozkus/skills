# Additional Artificial Analysis queries

Use the same working directory and Python interpreter as in SKILL.md.

## Models and endpoints

```bash
python3 scripts/aa_query.py models --top 10 --open-weights --group
python3 scripts/aa_query.py models --creator openai --vision --min-context 1000000 --group
python3 scripts/aa_query.py models --sort headline.outputSpeed --top 10
python3 scripts/aa_query.py models --sort headline.timeToFirstAnswerToken --asc --top 10
python3 scripts/aa_query.py models --sort intelligenceIndexCostPerTask.cost.total --asc --min-ii 40
python3 scripts/aa_query.py providers --model gpt-oss-120b --function-calling --json-mode --sort ttfa
python3 scripts/aa_query.py cyber
python3 scripts/aa_query.py decision
python3 scripts/aa_query.py changelog
```

- `models` sorts descending. Add `--asc` for the cheapest, lowest latency or lowest
  hallucination rate. `--all` removes the row limit. Use `--reasoning` or `--no-reasoning`
  to separate modes. For domain scores sort by `capabilities.legal`, `.financeAndAccounting`,
  `.healthcareAndMedical`, `.engineering`, `.economics` or `.strategyAndOps`.
- `model` prints raw fields for up to three matches. For custom analyses import
  `merged_models` and `numeric` from `scripts.aa_query`. Filter deprecated records.
  Raw benchmark fractions use 0–1, capability scores use 0–100 and `gdpval` uses Elo.
  `intelligenceIndexCost.total` covers the whole evaluation.
- `fp --tier` selects II bands (top ≥40, mid 25 to <40, budget <25). Grouping keeps
  the highest II/$ on `fp` and highest II before the frontier calculation on `pareto`.
- `providers` sorts best-first by `speed`, `price`, `ttft` or `ttfa`. An exact release
  slug includes its effort variants. Check labels for fragment matches. Price-only
  endpoints have no speed measurement. Check providers even when a new model lacks II.
  For input length use `workloads.1k.timeToFirstToken` (also 10k and 100k).
- `cyber` reports scores, refusal rates and task cost. `decision` reports Decision
  Index scores and cost per decision task. Keep these workloads separate from II.

## Media and speech

```bash
python3 scripts/aa_query.py media textToImage
python3 scripts/aa_query.py media imageEditing
python3 scripts/aa_query.py media textToVideo
python3 scripts/aa_query.py media imageToVideo
python3 scripts/aa_query.py media videoEditing
python3 scripts/aa_query.py speech tts
python3 scripts/aa_query.py speech ttsControlledVoice
python3 scripts/aa_query.py speech sttNonStreaming
python3 scripts/aa_query.py speech sttStreaming
python3 scripts/aa_query.py speech sts
```

Higher Elo is better. Use `tts` for general TTS and `ttsControlledVoice` for controlled
voice comparisons. If 95% intervals overlap, describe the uncertainty without
inferring a statistical tie. For speech recognition report batch and streaming separately
unless the user specifies one. Lower WER wins (0.04 corresponds to 4%).

## Live pages

For data outside the cache, read the relevant page on https://artificialanalysis.ai
and cite it. Skip the cache workflow for requests that only need these pages.

- Music uses separate `/music/leaderboard/instrumental` and `/music/leaderboard/vocals` rankings.
- Hardware, chatbot apps and search APIs use `/hardware-inference-stack`, `/agents/chatbots`
  and `/agents/search-api`.
- For retired detail fields check the dedicated evaluation page, e.g.
  `/evaluations/global-mmlu-lite`, `/evaluations/math-500` or `/evaluations/mmlu-pro`.
  Check which languages and models were actually evaluated.

If live access fails, give the link and identify the missing evidence. Avoid recalling winners from memory.
