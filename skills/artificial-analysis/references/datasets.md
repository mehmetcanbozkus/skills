# Dataset reference and maintenance

## Published data

`scripts/aa_fetch.py` refreshes the seven datasets in `QUERY_DATASETS` by default.
Use `aa_fetch.py all` for all 13 datasets. As of December 2026
AA's evaluation pages embed selected chart rows in HTML. They no longer supply a shared
`models_detail` manifest. Ignore any old `models_detail.json` on disk to avoid mixing
methodology versions. Check the [current methodology](https://artificialanalysis.ai/evaluations/artificial-analysis-intelligence-index)
before updating default benchmark columns.

| Source | Cached data |
|---|---|
| `/models` | `models` with benchmark and price fields, `providers` with measured endpoints |
| `/` | `master` with coding agents, cyber, safety, decision and changelog, plus `media_image`, `media_video`, `speech` |
| `/leaderboards/providers` | `providers_board` with feature flags and additional price-only endpoints |

| Optional source | Additional data with `all` or explicit page arguments |
|---|---|
| `/` | `providers_tasks` with per-endpoint task summaries |
| `/trends` | `trends` with model release dates and scores, `providers_index` with endpoint names |
| `/image/models`, `/video/models`, `/text-to-speech/models` | `image_timeseries`, `video_timeseries`, `tts_timeseries` keyed by model ID |

- `merged_models()` reads `models.json`, joins safety and cyber scores from `master` by
  model ID and exposes compatibility aliases such as `frontierCode20` for `frontiercode20`.
  The raw fields remain available. Keep score scales explicit in `aa_query.py`.
- `headline` contains output speed and two latency metrics. `normalize()` rebuilds
  historical `timescaleData` paths. See [AA's definitions](https://artificialanalysis.ai/methodology/performance-benchmarking).
- Join provider datasets by endpoint ID. The board's `model.release.slug` identifies
  a release, while `providers.modelSlug` can identify a specific effort.
- `master.codingAgents[]` contains `indexScore`, `mean.costUsd`, `display.model` and
  `isUnavailable`. The [agent leaderboard](https://artificialanalysis.ai/agents/coding-agents)
  explains component weighting.
- `media.<category>[]` contains `elo`, `ciDelta` and `price`. Speech fields differ
  by category, see `SPEECH` in the query script. Image and video time series share
  a schema, so classification needs the source page.

## Refresh and verification

Both scripts use `AA_CACHE_DIR` or `~/.cache/aa-data`. A file lock serializes writers.
AA can republish bytes at the same manifest path. Always compare downloaded bytes
with the raw cache before reusing decoded JSON. Rebuild the named alias even on a
cache hit. Files are replaced atomically, but an interrupted scan can leave mixed ages.

`stats` checks the seven required datasets. `aa_fetch.py list` also shows optional
datasets and the last successful full scan. A default refresh preserves optional
files and their timestamps. Failed or targeted refreshes skip pruning and leave
scan dates unchanged. A failed refresh exits 1 and may still update other datasets.

## Check a site change

1. Inspect the public page for a raw or escaped `manifest` with a `/data/<hash>.txt`
   path and a key. A rendered chart alone does not imply a complete download.
2. Use a temporary `AA_CACHE_DIR` while probing with
   `.venv/bin/python scripts/aa_fetch.py models` (substitute the page). Omit the
   leading slash in Git Bash to prevent path rewriting. Check the schema against
   `classify()` and add a fixture for each new structure.
3. Run `python3 tests/test_classify.py`, `python3 tests/test_query.py` and
   `.venv/bin/python tests/e2e.py` from the skill folder. The live test fetches into
   an empty temporary directory and runs the examples in both query guides.
