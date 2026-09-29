# Dataset reference and maintenance

## Page-to-dataset mapping

Observed in September 2026:

| Page | Output files |
|---|---|
| `/` | `master.json` (Elo, coding agents, changelog, hostModels), `providers_lite.json` |
| `/models` | `models.json`, `providers.json` |
| `/trends` | `trends.json`, `providers_index.json` |
| `/evaluations/<evaluation>` | `models_detail.json` (several pages expose the same dataset) |
| `/image/models` | `image_timeseries.json` |
| `/video/models` | `video_timeseries.json` |
| `/text-to-speech/models` | `tts_timeseries.json` |

The September 2026 inspection found no additional manifests on arena, leaderboard,
`/agents`, `/providers/*`, `/hardware-inference-stack`, or `/microevals` pages. Arena
Elo data was in `master.json`; `/models/<slug>` returned the same manifests as `/models`.
These are observations of the site at that time. Recheck when a new section is needed.

Data structure notes from that inspection:

- **`trends.json` is not a time series.** It is a compact model list with 23 fields for
  the `/trends` scatter plot. It contains no dates. Daily history is in `*_timeseries.json`.
- **Image and video time series have identical structures:** model UUID →
  `[{intervalStartDate, medianGenerationTimeSeconds}]`. Only the source page distinguishes
  them, so `classify()` takes the page path. Preserve this distinction when adding sections.
- Three endpoint variants are published: `providers` (29 fields, full version — use this),
  `providers_lite` (23 fields), and `providers_index` (6 fields).
- Endpoint accuracy lived only in `master.json → hostModels`; `providers.json`'s
  `endpointAccuracy` was empty for every endpoint (966 then, 987 on 2026-09-29). Only
  `gpt-oss-120b` was measured: 16 hosts initially, 13 of 15 `hostModels` entries on
  2026-09-29.
- `master.json → speech`: `tts`/`ttsControlledVoice` rows have `elo`; `sttNonStreaming`/
  `sttStreaming` have `werIndex` (fraction, lower is better) and
  `timeToFinalTranscriptSeconds` instead; `sts` has `stsIndex` (0–100).
- `master.json → codingAgents[]` carries `indexScore` (equal to the weight-summed
  `evals[].mean.reward`, weights summing to 1) and `mean.costUsd` per task.

## Fetcher and query behavior

- Each manifest is cached under its hash (`<hash>.txt` raw, `<hash>.json` decrypted) and
  copied to an alias such as `models.json`. Writes go to a temp file and are replaced
  atomically. A lock rejects a second concurrent fetch on the same cache.
- An unrecognized schema, a page without manifests, or a missing expected dataset is an
  error (exit code `1`). Network failures are retried up to three times.
- When a hash is already cached, its alias is regenerated from the raw cache, which
  repairs corrupt aliases without downloading again.
- Obsolete hash files are pruned only after a complete, successful `all` run.
- `_meta.json` records the last attempt (`last_run`) separately from the last successful
  full scan (`last_successful_full_run`). Partial runs do not advance the full-scan date.
  `aa_query.py stats` warns when the full scan is 7+ days old, unknown, or the last
  fetch had errors.
- `aa_query.py` shows a column as % only if its values fall in [0, 1.5]. This is a
  heuristic, not a schema guarantee; recheck raw values if scales change or mix.
- Without `models_detail.json`, `models`/`model`/`fp` still work without the breakdown
  fields and print a warning.

## Inspecting a new page or section

1. Fetch the page with `curl -H 'User-Agent: Mozilla/5.0'`.
2. Look for `"manifest":{"path":"/data/<hash>.txt","key":"<64-hex>"}` in its HTML;
   it may also use the escaped `\"manifest\"` form.
3. Run `scripts/aa_fetch.py <page-path>` (no leading slash) to download and decrypt the manifest:
   key bytes → SHA-256(key)[:12] = IV → AES-GCM decrypt → gunzip → JSON.
4. Raw arena votes and microeval data were absent from these manifests in the previous
   inspection, while arena Elo was in `master.json`. This method only uses manifests
   published on the page and does not provide premium data access.
