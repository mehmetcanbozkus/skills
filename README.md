# Skills

Reusable agent skills, installable with the [Skills CLI](https://github.com/vercel-labs/skills).

- [artificial-analysis](skills/artificial-analysis/SKILL.md): model benchmarks, pricing,
  speed, provider endpoints, and media/speech rankings from Artificial Analysis.
- [sofascore](skills/sofascore/SKILL.md): live scores, fixtures, lineups, statistics, and
  odds through the unofficial SofaScore API.

## Install

```bash
npx skills add mehmetcanbozkus/skills --skill artificial-analysis
npx skills add mehmetcanbozkus/skills --skill sofascore
```

Add `--agent codex` to target Codex or `--global` for a user-level installation.
Private repository access requires Git, GitHub CLI, or SSH authentication.

Artificial Analysis requires Python 3.8+ (macOS, Linux, or Windows) and `cryptography`
for fetching data; cached-data queries use only the standard library. SofaScore requires Bun.
Follow each skill's `SKILL.md` for usage.

## Development

This repository is the source of truth. Do not edit an installed copy (for example
`~/.agents/skills/<skill>`): change the files here, merge, then run `npx skills update`.

Artificial Analysis checks, from `skills/artificial-analysis`:

```bash
python3 tests/test_classify.py && python3 tests/test_query.py   # offline unit tests
.venv/bin/python tests/e2e.py   # live: fresh cache, every query documented in SKILL.md
```

CI runs both on changes to the skill and weekly, because Artificial Analysis changes its data
schema without notice. Behavioral evals (prompts plus assertions, run on Haiku, Sonnet and
Opus) are in `skills/artificial-analysis/evals/evals.json`.

SofaScore check, from `skills/sofascore`:

```bash
bun tests/e2e.ts   # live: every endpoint listed in references/endpoints.md
```

Behavioral evals are in `skills/sofascore/evals/evals.json`.

## License

[MIT](LICENSE) covers this repository's code and documentation. Third-party data
and services remain subject to their owners' terms.
