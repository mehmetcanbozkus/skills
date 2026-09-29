# Skills

Reusable agent skills, installable with the [Skills CLI](https://github.com/vercel-labs/skills).

- [artificial-analysis](skills/artificial-analysis/SKILL.md): model benchmarks, pricing,
  speed, provider endpoints, and media/speech rankings from Artificial Analysis.
- [sofascore](skills/sofascore/SKILL.md): match scores, statistics, lineups, and odds
  through the unofficial SofaScore API.

## Install

```bash
npx skills add mehmetcanbozkus/skills --skill artificial-analysis
npx skills add mehmetcanbozkus/skills --skill sofascore
```

Add `--agent codex` to target Codex or `--global` for a user-level installation.
Private repository access requires Git, GitHub CLI, or SSH authentication.

Artificial Analysis requires Python 3.8+ (macOS, Linux, or Windows) and `cryptography`
for fetching data; cached-data queries use only the standard library. SofaScore requires Bun 1.4+.
Follow each skill's `SKILL.md` for usage.

## License

[MIT](LICENSE) covers this repository's code and documentation. Third-party data
and services remain subject to their owners' terms.
