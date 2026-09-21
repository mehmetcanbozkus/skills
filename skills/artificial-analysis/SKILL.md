---
name: artificial-analysis
description: Compare AI model benchmarks, pricing, and speed using Artificial Analysis data. Use for model rankings, price/performance comparisons, provider comparisons, or requests for benchmark data from artificialanalysis.ai.
---

# Artificial Analysis Data

Download and decrypt the encrypted (AES-GCM + gzip) manifests published on known
Artificial Analysis pages. Query model benchmarks, pricing, speed, provider endpoints,
coding agents, and media/speech data. Coverage is limited to `KNOWN_PAGES` in
`aa_fetch.py`; complete coverage of the website is not guaranteed. Run
`aa_query.py stats` to see the current cache contents. Changes to the site's internal
format may require script updates.

## Setup (once)

Change into the actual directory containing this `SKILL.md` before running the
commands below. No desktop or agent installation path is assumed. Requires Python 3
and macOS/Linux (the fetch lock uses `fcntl`).

```bash
SKILL_DIR="$PWD"
python3 -m venv "$SKILL_DIR/.venv"
"$SKILL_DIR/.venv/bin/python" -m pip install cryptography
```

## 1) Fetch data

```bash
SKILL_DIR="$PWD"  # run from the directory containing this SKILL.md
PYTHON="$SKILL_DIR/.venv/bin/python"

# Download, decrypt, and cache datasets from known pages (~/.cache/aa-data/)
"$PYTHON" "$SKILL_DIR/scripts/aa_fetch.py" all

# Selected pages, including newly discovered sections
"$PYTHON" "$SKILL_DIR/scripts/aa_fetch.py" /models /trends

# Cache status: dataset sizes, fetch times, and source pages
"$PYTHON" "$SKILL_DIR/scripts/aa_fetch.py" list
```

Each `all` run:

- Downloads new hashes and updates their aliases. Files are written to temporary files
  and replaced atomically. A second fetch targeting the same cache is rejected.
- Treats an unrecognized structure or a missing expected dataset as an error. An old
  alias already on disk does not count as a successful refresh.
- **Prunes** obsolete raw files only after a **complete, successful** scan. If any page
  fails, pruning is skipped to avoid deleting hashes that are still in use.
- Records the last attempt (`last_run`) separately from the last successful full scan
  (`last_successful_full_run`) in `_meta.json`. `aa_query.py stats` warns when that full
  scan is at least seven days old, its date is unknown, or the last fetch had errors.
  Partial scans do not advance the full-scan date. Page failures return exit code `1`.
- Retries transient network failures up to three attempts. A `KNOWN_PAGES` entry
  returning no manifests is an error because these pages were verified to contain them.

Run `all` again when AA updates its data. A new hash is downloaded and its alias replaced.
When a hash is already cached, the alias is regenerated from that raw cache even if it
already exists, repairing stale or corrupt aliases without another download.

## 2) Query data

Do not store an entire command in a string such as `Q="python3 ..."` and invoke `$Q stats`:
zsh does not split variables into words. Use the explicit command and quoted script path.

```bash
AAQ="$PWD/scripts/aa_query.py"  # run from the skill directory

python3 "$AAQ" stats                     # cache summary and available datasets
python3 "$AAQ" models --top 25           # top 25 active models by Intelligence Index
python3 "$AAQ" models --top 15 --open-weights --sort hle
python3 "$AAQ" models --min-ii 40 --sort price1mBlended0To3To1 --asc  # cheapest with II >= 40
python3 "$AAQ" models --sort timescaleData.medianOutputSpeed --top 10  # fastest
python3 "$AAQ" models --all              # all active models, without a row limit
python3 "$AAQ" model fable-5-1           # complete fields for the first three matches
python3 "$AAQ" fp                        # price/performance tiers: II/$ and $/task
python3 "$AAQ" fp --tier mid --top 30    # top | mid | budget | all
python3 "$AAQ" benchmarks                # benchmark fields and coverage
python3 "$AAQ" providers                 # model/provider endpoints ranked by speed
python3 "$AAQ" providers --model gpt-oss-120b  # providers, prices, speed, and accuracy
python3 "$AAQ" agents                    # coding agent rankings
python3 "$AAQ" media textToImage         # textToImage|imageEditing|textToVideoAudio|imageToVideoAudio|videoEditing
python3 "$AAQ" speech tts                # tts|ttsControlledVoice|sttNonStreaming|sttStreaming|sts
python3 "$AAQ" changelog                 # recent updates
python3 "$AAQ" search grok               # search model names
```

### Model flags

| Flag | Meaning |
|---|---|
| `--sort <field>` | Accepts dotted paths such as `timescaleData.medianOutputSpeed` or `intelligenceIndexCostPerTask.cost.total`. Exits with an error if no selected model has a numeric value. A sort field not in the default table appears as an extra column. |
| `--asc` | Sort ascending. **Required for lowest price, latency (TTFC), or cost per task.** The default is descending. |
| `--top N` / `--all` | Limit rows / show all rows. |
| `--min-ii X` | Minimum Intelligence Index. |
| `--open-weights` | Include only open-weight models. |

## Analysis guidance

- **II/$ price/performance:** `intelligenceIndex / price1mBlended0To3To1` (3:1 blend).
  Smaller models naturally rank higher. Compare top (II >= 40), mid (25–40), and
  budget (<25) tiers separately.
- **Cost per task:** `intelligenceIndexCostPerTask.cost.total`; lower is better.
  `intelligenceIndexCost.total` is the total evaluation cost, not cost per task.
  `fp` shows four decimal places, `-` for missing data, and `0.0000` for zero cost.
- **Speed:** `timescaleData.medianOutputSpeed` (tokens/s) and `medianTimeToFirstChunk`
  (ms). The p05–p95 distributions are in `outputSpeedVariance`/`timeToFirstChunkVariance`.
- **Speed/intelligence/price tradeoff:** use a Pareto filter with II↑, tokens/s↑,
  blended price↓; report models that are not dominated across these dimensions.
- **Model merging:** `models.json` contains base scores; `models_detail.json` adds
  breakdowns such as math500, mmluPro, cweBench, opennessIndex, and evaluation subscores.
  Join by slug.
- **Provider comparison:** use `providers.json` for speed/price differences between
  hosts such as Cerebras, Bedrock, and Vertex. Endpoint accuracy (`acc`) is a separate
  dataset in `master.json → hostModels`, matched by slug. In the observed snapshot,
  AA measured only `gpt-oss-120b` across 16 hosts; `providers.json.endpointAccuracy`
  was empty for all 966 endpoints. `compositeRelativeToReference` is relative to
  self-hosted SGLang = 100; `significance` is `matches` (no significant difference)
  or `below` (lower than the reference). Blank accuracy means no data, not low accuracy.
- **Score scales:** benchmark fractions use 0–1 (multiply by 100 for percentages),
  `gdpval` uses Elo, and capability indices use 0–100. `aa_query.py` infers scales
  per column, treating a maximum <=1.5 as fractional. This is a heuristic, not a schema
  guarantee. It works with the current columns; recheck raw values if scales change or mix.
- When `models_detail.json` is missing, `models`/`model`/`fp` still work without the
  breakdown fields and print a warning to stderr.

## Dataset reference and maintenance

Read [references/datasets.md](references/datasets.md) when inspecting raw schemas,
locating a dataset, or adding support for a new page. It contains the observed
page mapping, schema notes, and manifest inspection procedure.
