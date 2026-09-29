---
name: artificial-analysis
description: Compares AI model benchmarks, pricing, and speed using Artificial Analysis data, covering LLMs, coding agents, provider endpoints, and image/video/speech models. Use for model rankings, price/performance comparisons, provider comparisons, or requests for benchmark data from artificialanalysis.ai.
---

# Artificial Analysis Data

Downloads the encrypted data manifests published on known Artificial Analysis pages,
caches them in `~/.cache/aa-data/`, and queries them. Coverage is limited to the pages
listed in `aa_fetch.py`.

## Workflow

1. Run `aa_query.py stats`. It warns if the cache is missing, stale (7+ days), or incomplete.
2. If it warns, run `aa_fetch.py all`. Exit code `1` means a page failed; rerun it.
   A corrupt cache is repaired by the same command.
3. Answer with `aa_query.py` commands.
4. State the data date (the last full scan shown by `stats`) in the answer.

## Setup (once)

Run every command from the directory containing this `SKILL.md`. Works on macOS, Linux,
and Windows with Python 3.8+. Only fetching needs `cryptography`.

```bash
python3 -m venv .venv                          # Windows: python -m venv .venv
.venv/bin/python -m pip install cryptography   # Windows: .venv/Scripts/python.exe -m pip install cryptography
```

## Fetch data

Use the venv interpreter (`.venv/Scripts/python.exe` on Windows):

```bash
.venv/bin/python scripts/aa_fetch.py all       # all known pages
.venv/bin/python scripts/aa_fetch.py models trends evaluations/omniscience  # selected pages
.venv/bin/python scripts/aa_fetch.py list      # cache status
```

Pass page names without a leading slash: Git Bash on Windows rewrites `/models` into a
filesystem path.

## Query data

Any Python 3 works (`python` on Windows, `python3` elsewhere).

```bash
AAQ=scripts/aa_query.py

python3 "$AAQ" stats                     # cache freshness and available datasets
python3 "$AAQ" models --top 25           # top active models by Intelligence Index
python3 "$AAQ" models --top 15 --open-weights --sort hle
python3 "$AAQ" models --min-ii 40 --sort price1mBlended0To3To1 --asc  # cheapest with II >= 40
python3 "$AAQ" models --sort timescaleData.medianOutputSpeed --top 10  # fastest
python3 "$AAQ" models --all              # all active models, without a row limit
python3 "$AAQ" model fable-5-1           # complete fields for the first three matches
python3 "$AAQ" fp                        # price/performance: II/$ and $/task
python3 "$AAQ" fp --tier mid --top 30    # top | mid | budget | all
python3 "$AAQ" benchmarks                # benchmark fields and coverage
python3 "$AAQ" providers --model gpt-oss-120b  # endpoints: price, speed, accuracy
python3 "$AAQ" agents                    # coding agents by AA index, with $/task
python3 "$AAQ" media textToImage         # textToImage|imageEditing|textToVideoAudio|imageToVideoAudio|videoEditing
python3 "$AAQ" speech tts                # tts|ttsControlledVoice|sttNonStreaming|sttStreaming|sts
python3 "$AAQ" changelog                 # recent updates
python3 "$AAQ" search gpt 5              # find model slugs
```

`models` flags: `--sort <field>` (dotted paths allowed; a field outside the default
table becomes an extra column), `--asc` (**needed for lowest price, latency, or cost per
task**; the default is descending), `--top N`, `--all`, `--min-ii X`, `--open-weights`.

## Analysis guidance

- **Price/performance:** II/$ is `intelligenceIndex / price1mBlended0To3To1` (3:1 blend).
  Smaller models rank higher, so compare the top (II >= 40), mid (25–40), and budget
  (<25) tiers separately. `fp` excludes models without a positive price and says how many.
- **Cost per task:** `intelligenceIndexCostPerTask.cost.total` (lower is better).
  `intelligenceIndexCost.total` is the whole evaluation's cost, not per task.
- **Speed:** `timescaleData.medianOutputSpeed` (tokens/s) and `medianTimeToFirstChunk`
  (ms); p05–p95 ranges are in `outputSpeedVariance` / `timeToFirstChunkVariance`.
- **Three-way tradeoff:** report the Pareto set on II↑, tokens/s↑, blended price↓.
- **Providers:** endpoint accuracy (`acc`) is relative to self-hosted SGLang = 100 and
  covers only a few reference models. `significance` is `matches` (no significant
  difference) or `below`. Blank accuracy means no data, not low accuracy.
- **Speech:** TTS uses Elo (higher is better), STT uses word error rate (lower is
  better, shown as %), STS uses `stsIndex`.
- **Scales:** 0–1 benchmark fractions are shown as %, capability indices are 0–100, and
  `gdpval` is Elo. `models` already merges the `models_detail.json` breakdowns by slug.

## Dataset reference and maintenance

Read [references/datasets.md](references/datasets.md) to inspect raw schemas, locate a
dataset, understand how the fetcher behaves, or add support for a new page.
