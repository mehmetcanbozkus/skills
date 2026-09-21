---
name: sofascore
description: >-
  Fetch and analyze SofaScore match and player data. Use for SofaScore links,
  current scores, fixtures, statistics, or match predictions requiring live
  sports data; not general sports rules or historical trivia.
---

# SofaScore API

Unofficial, undocumented JSON API behind sofascore.com. Endpoints can change
without notice. Base URL:

```
https://www.sofascore.com/api/v1
```

## Fetching: always use the bundled Bun client

Run `scripts/fetch.ts` with Bun 1.4+ for every SofaScore API request. Do not
replace it with curl, WebFetch, browser automation, or a handwritten fetch.
The client uses stable Bun and Web-standard APIs only, sends a previously
verified request identity, applies a 15-second timeout, and adds a fresh
cache-buster. It restricts requests to the SofaScore API origin and path;
redirects are reported as errors.

Run from this skill directory (or set the command's working directory to it):

```bash
bun scripts/fetch.ts /event/16707706
bun scripts/fetch.ts /event/16707706 /event/16707706/lineups /event/16707706/statistics
```

Pass the focused set of independent endpoints needed for the answer in one
invocation so the client fetches them concurrently. Avoid repeated broad
bursts. A single endpoint prints its raw JSON. Multiple endpoints print an
object keyed by endpoint. HTTP and network failures are returned as
`{ "error": { "status", "message" } }` and set a non-zero exit code. Do not
retry 404s. If a request returns 403, stop retrying and report the transport
block instead of switching to a browser.

## Finding IDs

Everything hangs off numeric IDs. Get them in this order:

- **From a sofascore.com URL**: the event id is after `#id:` in match URLs
  (`...morocco-france/GObsDVb#id:12813016` → event 12813016).
- **Search**: `bun scripts/fetch.ts '/search/all?q=messi'` returns players,
  teams, managers, and tournaments with ids, ranked by relevance. Quote paths
  containing a query string so the shell does not interpret `?` or `&`.
- **From other responses**: team/player/tournament objects embed their ids;
  `/team/{id}/events/next/0` is the fastest way to get an upcoming match's
  event id.
- **Tournament + season**: `/unique-tournament/{id}/seasons` lists season ids
  (e.g. football World Cup = unique-tournament 16; its 2026 season = 58210).

The full endpoint catalog with field notes lives in
[references/endpoints.md](references/endpoints.md) — read it before using an
endpoint not shown below.

## Core workflows

### Live match check

1. `/event/{id}` → `status.type` (`notstarted` / `inprogress` / `finished`),
   score, period, venue, referee. A finished event can have `status.code: 100`
   and `status.description: "Ended"`; do not confuse the description with the type.
2. `/event/{id}/incidents` → goals (scorer, assist, minute), cards,
   subs, VAR, missed/scored penalties, shootout kicks.
3. `/event/{id}/statistics` → xG, possession, shots, big chances, duels
   per period. The `period: "ALL"` group is the running total.

Read the raw fields yourself. Treat placeholders such as `addedTime: 999` as
API sentinel values, not literal minutes. Use raw Unix timestamps and numeric
ids when precision matters, then convert timestamps yourself.

### Pre-match analysis

Fetch in parallel (independent calls, one message):

- `/event/{id}/h2h` — head-to-head win/draw counts, incl. manager duel
- `/event/{id}/odds/1/all` — 1X2, over/under, BTTS (initial → current)
- `/event/{id}/lineups` — formations + XIs; **check `confirmed`**: `false`
  means predicted lineups, say so explicitly

For season form and competition context, select the relevant team statistics,
standings, cup tree, or player leaderboards from the
[endpoint catalog](references/endpoints.md).

Tournament team-stat endpoints can 404 for qualifiers, playoffs, or partially
covered seasons. Treat that as unavailable data and fall back to recent event
statistics rather than retrying.

`/event/{id}/pregame-form` and `/event/{id}/missing-players` frequently 404,
especially for national teams. Don't retry. First inspect `home.missingPlayers`
and `away.missingPlayers` embedded in `/lineups`; if absent, compare the
predicted lineup with previous XIs and check `/comments` plus prior-match
incidents.

### Turning odds into probabilities

Odds come as fractional strings (`"7/10"`). Implied probability =
`den / (num + den)` (7/10 → 10/17 ≈ 58.8%). The three 1X2 probabilities sum
to >100% (bookmaker margin): **normalize** by dividing each by the sum.
Report normalized numbers ("the market implies ~56% for the home team"), and note drift
between `initial` and `current` values — a lengthening price means the
market is losing faith. Remember 1X2 covers 90 minutes only; in knockout
football, check the tie format, aggregate score, and competition rules before
estimating advancement. A 90-minute draw does not always lead to extra time.
See [the analysis playbook](references/analysis-playbook.md) for the assumptions.

## Detailed analysis

Read [references/analysis-playbook.md](references/analysis-playbook.md) for
predictions, post-match analysis, or player comparisons. It covers evidence,
uncertainty, and knockout arithmetic. Select supporting shotmaps, momentum,
positions, or player statistics from [references/endpoints.md](references/endpoints.md)
as the question requires; a score check does not need these extra calls.

## Presentation defaults

- Lead with the answer (score/status/prediction), then evidence.
- Use a compact table for stat comparisons; keep commentary in prose.
- Match the user's language and register — casual question, casual answer.
- Always timestamp-convert to the user's timezone and say which one you used.
- When lineups are predicted, odds are drifting, or an endpoint 404'd, say
  so — don't present soft data as confirmed fact.
