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

## Inspecting a new page or section

1. Fetch the page with `curl -H 'User-Agent: Mozilla/5.0'`.
2. Look for `"manifest":{"path":"/data/<hash>.txt","key":"<64-hex>"}` in its HTML;
   it may also use the escaped `\"manifest\"` form.
3. Run `scripts/aa_fetch.py /<page-path>` to download and decrypt the manifest:
   key bytes → SHA-256(key)[:12] = IV → AES-GCM decrypt → gunzip → JSON.
4. Raw arena votes and microeval data were absent from these manifests in the previous
   inspection, while arena Elo was in `master.json`. This method only uses manifests
   published on the page and does not provide premium data access.
