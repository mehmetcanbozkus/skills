# Dataset reference and maintenance

## Page-to-dataset mapping

Observed in October 2026:

| Page | Output files |
|---|---|
| `/` | `master.json` (models, capability flags, Cyber Index, Decision Index, coding agents, changelog), `media_image.json`, `media_video.json`, `speech.json`, `providers_tasks.json` |
| `/models` | `models.json`, `providers.json` |
| `/leaderboards/providers` | `providers_board.json` (all endpoints incl. price-only; `features`, `pricing`, `performance` percentiles) |
| `/trends` | `trends.json`, `providers_index.json` |
| `/evaluations/<evaluation>` | `models_detail.json` (several pages expose the same dataset) |
| `/image/models` | `image_timeseries.json` |
| `/video/models` | `video_timeseries.json` |
| `/text-to-speech/models` | `tts_timeseries.json` |

The September 2026 inspection found no additional manifests on arena, leaderboard,
`/agents`, `/providers/*`, `/hardware-inference-stack`, or `/microevals` pages.
`/models/<slug>` returned the same manifests as `/models`.
These are observations of the site at that time. Recheck when a new section is needed.
In October 2026, music, hardware inference stack, chatbots, and search API pages carried their
data only inline in the page HTML (Next.js payload), not as manifests; this fetcher skips them.

Data structure notes from that inspection:

- **`trends.json` is not a time series.** It is a compact model list with 23 fields for
  the `/trends` scatter plot. It contains no dates. Daily history is in `*_timeseries.json`.
- **Image and video time series have identical structures:** model UUID →
  `[{intervalStartDate, medianGenerationTimeSeconds}]`. Only the source page distinguishes
  them, so `classify()` takes the page path. Preserve this distinction when adding sections.
- `providers_board` has ~200 more endpoints than `providers` (price-only, `performance: null`);
  ids match `providers.json`, so `aa_query.py providers` merges both by id.
- `master.json → codingAgents[]` carries `indexScore` (equal to the weight-summed
  `evals[].mean.reward`, weights summing to 1) and `mean.costUsd` per task.
- Endpoint variants: `providers` (27 fields, full version — use this), `providers_tasks`
  (8 fields, adds `intelligenceIndexTimePerTask`), and `providers_index` (6 fields).
- **Nov 2026 speed schema:** `models` and `providers` records carry `headline`
  (`outputSpeed`, `timeToFirstToken`, `timeToFirstAnswerToken`), `workloads.{1k,10k,100k}.timeToFirstToken`
  and `multiTurn.timeToFirstToken`. `timescaleData`, `performanceByPromptType`, and the
  `*Variance` p05–p95 fields are gone. `aa_fetch.normalize()` rebuilds `timescaleData` from
  `headline` so existing `--sort timescaleData.*` paths keep working; variance is not available.
  `providers` now also has `intelligenceIndexTimePerTask`, and it can list a model (with $/task)
  before `models.json` gives it an Intelligence Index.
- Media Elo: `media_image.json`/`media_video.json` → `media.<category>[]` with `elo`,
  `ciDelta`, `price` ($/1k images or $/min of video), `creator`; `imageLeaderboards`/`videoLeaderboards` hold the top-10
  history per category.
- `speech.json → speech`: `ttsHostModels`/`ttsControlledVoiceHostModels` (Elo in
  `model.qualityElo`, one `isRepresentative` row per model), `sttModels`
  (`representativeHostModel.aaWerIndex`), `sttStreamingHostModels` (`aaWerStreamingIndex`),
  `stsArenaResults` (`elo`), `stsHostModels` (latency/cost by `modelId`).

<details>
<summary>Old layout (September 2026)</summary>

`/` published `master.json` with `media`, `speech`, and `hostModels` (endpoint accuracy,
only `gpt-oss-120b` on 16 hosts) plus `providers_lite.json` (23 fields). Media categories
were `textToVideoAudio`/`imageToVideoAudio` with `lower95ci`/`upper95ci`. `master.json →
speech` had `elo` (TTS), `werIndex` and `timeToFinalTranscriptSeconds` (STT), and
`stsIndex` (STS). `classify()` still maps `providers_lite` if it reappears.
</details>

## Fetch behavior (`aa_fetch.py all`)

- Downloads every manifest on each run and compares its bytes with the raw cache
  (`<name>.txt`); new or changed files are decrypted and their aliases updated. The
  `/data/<name>.txt` path is **not** a content hash: AA republishes new data under the
  same name, so an existing file must never be trusted without this comparison. Files are
  written to temporary files and replaced atomically. A second fetch targeting the same cache waits for the first (`fcntl` lock).
- Treats an unrecognized structure or a missing expected dataset as an error. An old
  alias already on disk does not count as a successful refresh.
- **Prunes** obsolete raw files only after a **complete, successful** scan. If any page
  fails, pruning is skipped to avoid deleting hashes that are still in use.
- Records the last attempt (`last_run`) separately from the last successful full scan
  (`last_successful_full_run`) in `_meta.json`. `aa_query.py stats` warns when that full
  scan is at least seven days old, its date is unknown, or the last fetch had errors.
- `aa_query.py` shows a column as % only if its values fall in [0, 1.5]. This is a
  heuristic, not a schema guarantee; recheck raw values if scales change or mix.
- Retries transient network failures up to three attempts. A `KNOWN_PAGES` entry
  returning no manifests is an error because these pages were verified to contain them.
- When a downloaded manifest is byte-identical to the raw cache, its alias is regenerated
  from the cached JSON, repairing stale or corrupt aliases without decrypting again.
- `AA_CACHE_DIR` overrides `~/.cache/aa-data` for both scripts. `tests/e2e.py` uses it to
  test against a fresh cache: a cache written by another fetcher version can hide schema
  breakage (this hid the November 2026 `headline` rename).

## Inspecting a new page or section

1. Fetch the page with `curl -H 'User-Agent: Mozilla/5.0'`.
2. Look for `"manifest":{"path":"/data/<hash>.txt","key":"<64-hex>"}` in its HTML;
   it may also use the escaped `\"manifest\"` form.
3. Run `scripts/aa_fetch.py <page-path>` (no leading slash; Git Bash on Windows rewrites
   `/models` into a filesystem path) to download and decrypt the manifest:
   key bytes → SHA-256(key)[:12] = IV → AES-GCM decrypt → gunzip → JSON.
4. When adding a structure to `classify()`, add a case to `tests/test_classify.py` and run
   it with `.venv/bin/python tests/test_classify.py`. `python3 tests/test_query.py` covers
   variant grouping.
5. Raw arena votes and microeval data were absent from these manifests in the previous
   inspection. This method only uses manifests published on the page and does not
   provide premium data access.
