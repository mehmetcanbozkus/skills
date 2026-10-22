---
name: artificial-analysis
description: Fetches and analyzes Artificial Analysis (artificialanalysis.ai) data — Intelligence Index, benchmarks (HLE, GPQA, SciCode, Terminal-Bench), prices, output speed/TTFT, provider endpoints, coding agents, and image/video/speech model Elo. Use whenever the user asks which LLM is best, cheapest, or fastest, wants model or provider comparisons, price/performance, or leaderboard data, even if artificialanalysis.ai is not named.
compatibility: Requires Python 3.8+ (macOS, Linux, or Windows) and network access to artificialanalysis.ai.
---

# Artificial Analysis Data

Downloads the data manifests behind known Artificial Analysis pages into
`~/.cache/aa-data/` and queries them. Run every command below from the directory
containing this `SKILL.md`. On Windows use `python` and `.venv/Scripts/python.exe` in place of
`python3` and `.venv/bin/python`. Do not wrap commands in `timeout` (absent on macOS); the
fetcher has its own network timeouts and finishes in about 10 seconds.

Not cached (read the page on artificialanalysis.ai instead): music `/music/leaderboard/instrumental`
and `/music/leaderboard/vocals`, hardware `/hardware-inference-stack`, chatbot apps
`/agents/chatbots`, search APIs `/agents/search-api`.

## Workflow

1. Before any query, run `python3 scripts/aa_query.py stats`. If it reports missing data,
   `STALE`, an unknown scan date, or failed pages, you MUST fetch (below) before querying;
   the fetch prints the new scan date. If pages still fail, do not retry: answer from the
   cache and name the failed datasets.
2. Query with `scripts/aa_query.py`.
3. In the answer, state the last successful full scan date and that the data is from
   Artificial Analysis.

## Fetch

```bash
# Once: create the venv for the decryption dependency
python3 -m venv .venv && .venv/bin/python -m pip install cryptography

.venv/bin/python scripts/aa_fetch.py all
```

A failed page exits with code `1` and leaves the previous cache in place.

## Query

```bash
python3 scripts/aa_query.py models --top 25           # top active models by Intelligence Index
python3 scripts/aa_query.py models --top 15 --open-weights --sort hle
python3 scripts/aa_query.py models --min-ii 40 --sort price1mBlended0To3To1 --asc  # cheapest with II >= 40
python3 scripts/aa_query.py models --sort timescaleData.medianOutputSpeed --top 10  # fastest
python3 scripts/aa_query.py models --creator openai --vision --min-context 1000000 --group
python3 scripts/aa_query.py compare claude-opus-5-5 gpt-6-1-sol  # side by side: II, price, speed, TTFC, $/task, s/task, tokens/task
python3 scripts/aa_query.py model gpt-oss-120b        # all non-null fields, up to three matches
python3 scripts/aa_query.py fp --tier mid --top 30 --group  # II per $ and $/task (unpriced models excluded, counted)
python3 scripts/aa_query.py benchmarks                # benchmark fields and coverage
python3 scripts/aa_query.py providers --model gpt-oss-120b --sort price  # speed (default)|price|ttfc, best-first
python3 scripts/aa_query.py providers --model glm-5-3 --function-calling --json-mode  # also price-only hosts
python3 scripts/aa_query.py agents                    # coding agents by AA index, with $/task
python3 scripts/aa_query.py media textToImage         # textToImage|imageEditing|textToVideo|imageToVideo|videoEditing
python3 scripts/aa_query.py speech tts                # tts|ttsControlledVoice|sttNonStreaming|sttStreaming|sts
python3 scripts/aa_query.py cyber                     # Cyber Index: cybersecurity task score, refusal rate
python3 scripts/aa_query.py decision                  # Decision Index: accuracy, non-hallucination, when to call tools, safety
python3 scripts/aa_query.py changelog                 # recent updates
python3 scripts/aa_query.py search gpt 5              # find model slugs (multi-word ok)
```

`models` flags: `--sort <field>` accepts dotted paths (e.g.
`intelligenceIndexCostPerTask.cost.total`); a field outside the default table appears as
an extra column. Sorting is descending; **add `--asc` for lowest price, latency, or cost
per task.** Also `--top N`, `--all`, `--min-ii X`, `--open-weights`, `--creator <name>`,
`--reasoning`/`--no-reasoning`, `--vision`, `--min-context N`. Most models appear once per
effort variant (Max, Xhigh, High...); `--group` (also on `fp`) keeps the best variant per model.

`compare`: an exact slug selects one variant; any other slug or name fragment selects every
active match (up to 6), so `compare "Opus 5.5" "GPT-6.1 Sol"` lists all their variants.

More `--sort` fields (higher is better unless noted):
- Domain indexes: `capabilities.legal`, `.financeAndAccounting`, `.healthcareAndMedical`,
  `.engineering`, `.economics`, `.strategyAndOps`.
- Per language: `globalMmluLiteScoreByLanguage.<code>` (ar bn de en es fr hi id it ja ko my pt
  sw yo zh; no Turkish), sparse for current models.
- `healthbench`, `healthbenchProfessional`, `deepsecBench`, `cybergymE2e`, `cweBench`,
  `enterpriseOpsGym`, `harveyLab`, `aa3dElo`, `opennessIndex`, `omniscienceHallucinationRate`
  (lower is better).

For analyses the CLI does not cover (e.g. Pareto), use the merged model list in Python:
`sys.path.insert(0, "scripts"); from aa_query import merged_models`.

## Analysis guidance

- **Price/performance:** `intelligenceIndex / price1mBlended0To3To1` (3:1 input:output
  blend). Small models naturally rank higher, so compare tiers separately: top (II >= 40),
  mid (25–40), budget (< 25).
- **Cost per task:** `intelligenceIndexCostPerTask.cost.total`, lower is better.
  `intelligenceIndexCost.total` is the whole evaluation's cost, not per task.
- **Speed:** `timescaleData.medianOutputSpeed` (tokens/s) and `medianTimeToFirstChunk`
  (seconds; includes reasoning time). p05–p95 ranges are in
  `outputSpeedVariance`/`timeToFirstChunkVariance`.
- **Speed/intelligence/price tradeoff:** use a Pareto filter (II↑, tokens/s↑, blended
  price↓) and report the non-dominated models.
- **Providers:** compare speed, price, and features (function calling, JSON mode, context).
  Endpoints with `-` speed are listed with prices but not benchmarked. Per-endpoint accuracy
  is not published, so do not claim one host is more accurate than another.
- **Speech:** `tts`, `ttsControlledVoice`, and `sts` rank by Elo (higher is better);
  `sttNonStreaming` and `sttStreaming` rank by WER index (lower is better).
- **Scales:** 0–1 benchmark fractions are shown as %, `gdpval` is Elo, capability indices
  are 0–100. `models` already merges the `models_detail.json` breakdowns by slug.

## Reference

Read [references/datasets.md](references/datasets.md) to inspect raw schemas, debug the
fetch cache, or add support for a new page.
