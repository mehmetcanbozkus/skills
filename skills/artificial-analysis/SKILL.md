---
name: artificial-analysis
description: Compare AI models, coding agents and API providers using Artificial Analysis benchmarks, token prices, cost per task, speed and latency. Use for model selection, price/performance questions and image, video or speech leaderboards, even when the user omits the site name. Skip subscription plans, SDK setup and local inference troubleshooting.
---

# Artificial Analysis

Run commands from the folder containing this file. Use Python 3.8+ and network access
to [Artificial Analysis](https://artificialanalysis.ai) for refreshes. On Windows replace
`python3` with `python` and `.venv/bin/python` with `.venv/Scripts/python.exe`.

## Check freshness once per request

```bash
python3 scripts/aa_query.py stats
```

Refresh for missing, unreadable, stale (7+ days), unknown or failed data. For a request
about today's rankings or a recent release, refresh if the scan predates it. Reuse the
existing environment. Only create it if absent and install `cryptography` if missing.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install cryptography
```

```bash
.venv/bin/python scripts/aa_fetch.py
```

The fetcher retries network errors. If the scan still fails, run
`python3 scripts/aa_fetch.py list` to check the relevant datasets' verification times.
Identify affected pages and qualify older results. If data is missing, check the live
page or say what could not be verified. Cite the relevant AA page and give the last
successful refresh date shown by `stats` for cached results, or say it is unknown.

## Choose the query

```bash
python3 scripts/aa_query.py models --top 10 --group
python3 scripts/aa_query.py search claude opus
python3 scripts/aa_query.py compare claude-opus-5-5 gpt-6-3-astra
python3 scripts/aa_query.py model gpt-oss-120b
python3 scripts/aa_query.py benchmarks
python3 scripts/aa_query.py models --sort terminalBench41 --max-price 5 --group
python3 scripts/aa_query.py models --sort frontierCode20 --group
python3 scripts/aa_query.py agents
python3 scripts/aa_query.py models --min-ii 40 --sort price1mBlended0To3To1 --asc --top 5 --group
python3 scripts/aa_query.py fp --tier top --max-price 5 --group
python3 scripts/aa_query.py pareto --min-ii 40 --group
python3 scripts/aa_query.py providers --model gpt-oss-120b --function-calling --sort price
```

- **[Models](https://artificialanalysis.ai/models)**. Use `search` for slugs and deprecation,
  `compare` for exact variants or quoted names (up to six active matches per fragment).
  Keep effort labels. `--group` keeps the first variant per release (II breaks ties), which
  can differ from API default effort. A dash means unavailable. Use `--help` for filters.
- **[Intelligence Index](https://artificialanalysis.ai/evaluations/artificial-analysis-intelligence-index) (II)**.
  Check `benchmarks` for coverage. Compare scores within the same methodology version.
  HLE-D, TB4.1, FC2 and Auto show percentages for HLE-Diamond, Terminal-Bench 4.1,
  FrontierCode-AA 2.0 and AutomationBench-AA.
- **[Coding agents](https://artificialanalysis.ai/agents/coding-agents)**. For coding
  recommendations compare TB4.1 and FC2 alongside `agents` (model plus harness). Separate
  cost per coding-agent task from cost per II task. Match effort when applying price
  limits. Flag routers and avoid recommending unavailable agents.
- **Cost**. Prices are USD per million tokens, blended at 3 input to 1 output. Use
  `--max-price` for a price cap and state any assumed cap. `fp` ranks II per blended
  dollar within a score tier. For reasoning-heavy work prioritize II cost per task,
  which includes token usage. Show both if they disagree. Zero prices need verification.
  Use `pareto` for the II, speed and price tradeoff and mention excluded rows.
- **[Providers](https://artificialanalysis.ai/leaderboards/providers)**. Model speed
  uses a representative endpoint or the median across measured hosts. Compare hosts at
  the same effort. TTFT measures the first token, TTFA the first answer token including
  reasoning, both in seconds. Output speed is tokens/s. Endpoint speed says nothing about accuracy.

For **media, speech, cyber, decision, changelog, advanced filters or uncached sections**
read [references/queries.md](references/queries.md). For **schema changes, cache diagnostics
or tests** read [references/datasets.md](references/datasets.md).
