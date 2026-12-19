---
name: sofascore
description: Fetches live scores, fixtures, lineups, injuries, match and player statistics, standings and betting odds from SofaScore for football, basketball, tennis and other sports. Use when the user shares a sofascore.com link, asks about a current, recent or upcoming match, asks how a team or player is performing, or wants a match preview or prediction, even if they never mention SofaScore. Not for sports rules or historical trivia.
---

# SofaScore

Run `scripts/fetch.ts` with [Bun](https://bun.sh) from the folder containing this file.
Use it for every request, because SofaScore answers curl and Node.js with 403.

```bash
bun scripts/fetch.ts event/16483937
bun scripts/fetch.ts event/16483937/incidents event/16483937/statistics
bun scripts/fetch.ts --limit 20 sport/football/events/live
bun scripts/fetch.ts 'search/all?q=galatasaray'
```

- Write endpoints without a leading slash. Git Bash on Windows turns `/event/1` into a
  file path. Quote endpoints that contain `?`.
- Pass every endpoint you need in one call. They load in parallel and the output is keyed
  by endpoint.
- `--limit N` shortens every list in the call to N items. Use it for live and past matches.
  Do not cut the output with `head`, which silently drops the away team or whole endpoints.
- The output is compacted. Times carry the machine's UTC offset, odds are decimal, past
  matches come newest first and player statistics equal to 0 are left out. `--raw` prints
  the original response when a field you need is missing.
- A 404 means SofaScore has no such data for this match, so continue without it. On a 403
  stop and tell the user. Do not retry or switch to a browser.

## Find the ID

- **Link with `#id:16483937`**: that number is the event ID.
- **Link without it**: the last path segment is a match code, for example `llbsPPc`.
  `event/llbsPPc/h2h/events` lists every match between the two teams. Pick by date.
- **Name**: `search/all?q=...`. Check sport, country and gender, since women's, youth and
  same-name teams appear too.
- **A team's matches**: `team/{t}/events/next/0` and `team/{t}/events/last/0`.
- **A league on one day**: `unique-tournament/{ut}/scheduled-events/2026-12-19`.
- **Season**: every match row has `season`. Otherwise use `unique-tournament/{ut}/seasons`,
  newest first.

Common `{ut}` values: Süper Lig 52, Türkiye Kupası 96, Champions League 7, Europa League 679,
Conference League 17015, Premier League 17, LaLiga 8, Serie A 23, Bundesliga 35, Ligue 1 34,
World Cup 16, EURO 1, Nations League 10783, NBA 132, EuroLeague 138.

## Choose the endpoints

| Question | Endpoints |
|---|---|
| Score, scorers, cards | `event/{e}`, `event/{e}/incidents` |
| How is the match going? | the two above, `event/{e}/statistics` |
| Preview or prediction | `event/{e}`, then `lineups`, `odds/1/all`, `pregame-form`, `team-streaks` and `h2h` under `event/{e}/`. In a separate call with `--limit 5`, both teams' `events/last/0` |
| Match review | `event/{e}`, then `incidents`, `statistics` and `best-players/summary` under `event/{e}/` |
| Player form | `player/{p}/events/last/0`, `player/{p}/unique-tournament/{ut}/season/{s}/statistics/overall` |
| League table | `unique-tournament/{ut}/season/{s}/standings/total` |
| Top scorers | `unique-tournament/{ut}/season/{s}/statistics?limit=10&order=-goals&accumulation=total&fields=goals,assists,expectedGoals` |
| Squad, ages, market values | `team/{t}/players` |

Do not guess other endpoints. Read [references/endpoints.md](references/endpoints.md), which
covers other leaderboards, transfers, cup brackets, shot maps and other sports.

## Read the data correctly

- `confirmed: false` in `lineups` marks a predicted lineup. `startingLines` groups the
  starters from goalkeeper to attack, each line from right to left. `position` is only the
  player's usual role. Injuries and suspensions are in `missingPlayers`.
- `probability` is the bookmaker's estimate with the margin removed. Use it as the baseline
  for predictions. Ignore an `opening` price that contradicts the neighboring lines, since
  SofaScore sometimes mixes lines up.
- In a `varDecision`, `confirmed: false` means VAR changed the referee's decision. Then
  `goalAwarded` is a disallowed goal, `goalNotAwarded` a goal that counts,
  `penaltyNotAwarded` a penalty and `cardUpgrade` an upgraded card. `event/{e}/comments`
  gives the reason.
- A negative `goalsPrevented` means the goalkeeper conceded more than the shots on target
  were worth.
- `isHome` on an own goal marks the team that gets the goal, not the scorer's team.
