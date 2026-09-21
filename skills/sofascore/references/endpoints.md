# SofaScore API endpoint catalog

Base: `https://www.sofascore.com/api/v1`. All endpoints GET, JSON.
Endpoint coverage was verified against football data in July 2026. Event,
lineups, statistics, search, upcoming fixtures, odds, and incidents were
rechecked on 21 September 2026. This is an
unofficial, undocumented API, so behavior can change without notice. Most
event-level endpoints also work for basketball, tennis, and other sports.

## Contents

- [Event endpoints](#event-endpoints)
- [Team endpoints](#team-endpoints)
- [Player endpoints](#player-endpoints)
- [Tournament & season endpoints](#tournament--season-endpoints)
- [Search & rankings](#search--rankings)
- [Known quirks](#known-quirks)

## Event endpoints

`{e}` = numeric event id.

| Endpoint | Returns |
|---|---|
| `/event/{e}` | Full event: `status` (`code` 0 = not started, 6/7 = live halves, 31 = halftime, 100 = ended), `homeScore`/`awayScore` (with `period1`, `period2`, `normaltime`, `extra1/2`, `penalties`), teams (ids, names, country), `startTimestamp` (unix, UTC), venue, referee, round info, `winnerCode` |
| `/event/{e}/incidents` | Incidents, often newest first; do not assume chronological array order. Includes `goal` (scorer, assist, running score), `card` (yellow/red/yellowRed + reason), `substitution` (playerIn/Out, `injury` flag), `penaltyShootout`, `varDecision`, `injuryTime` per period, and missed penalties (`inGamePenalty` with `incidentClass: "missed"`). Use period, time, added time, and any explicit sequence fields to reconstruct order; minute alone may not distinguish events. |
| `/event/{e}/statistics` | Grouped team stats, per `period` (`ALL`, `1ST`, `2ND`): possession, `expectedGoals`, shots on/off/blocked/inside/outside box, big chances created/missed, passes + accuracy, final third entries, crosses, long balls, ground/aerial duels, dribbles, tackles + won %, interceptions, recoveries, clearances, GK saves, `goalsPrevented`, penalty saves |
| `/event/{e}/lineups` | `confirmed` bool (false = predicted!), per team: `formation` string, players with position/jersey/`substitute` flag, live `statistics` incl. `rating` once playing, `missingPlayers` sometimes embedded |
| `/event/{e}/odds/1/all` | All betting markets from default provider: `fullTime` 1X2, over/under lines, BTTS, next goal, correct score...; each choice has `initialFractionalValue` and `fractionalValue` (current), `change` direction |
| `/event/{e}/h2h` | `teamDuel` {homeWins, awayWins, draws} and `managerDuel` — note: covers SofaScore's recorded meetings, not full historical record |
| `/event/{e}/graph` | Attack momentum: `{minute, value}` points, positive = home pressure, negative = away |
| `/event/{e}/shotmap` | Every shot: player, `time` + added time, `shotType` (goal/save/miss/block/post), `situation` (assisted/corner/set-piece/fast-break/penalty), `bodyPart`, `xg`, `xgot`, `playerCoordinates` (x/y, attacking left→right, 0-100), `goalMouthCoordinates`, GK |
| `/event/{e}/best-players` | `bestHomeTeamPlayer`, `bestAwayTeamPlayer`, rated leaderboard |
| `/event/{e}/average-positions` | Per player: `averageX`, `averageY`, `pointsCount` (touches); plus substitution list |
| `/event/{e}/comments` | Minute-by-minute text commentary (`text`, `type`, `time`, player refs) — richest source for narrative detail and late-breaking absences |
| `/event/{e}/managers` | Both managers (name, id) |
| `/event/{e}/votes` | Fan pre-match poll: 1X2 vote counts, BTTS, first-to-score |
| `/event/{e}/pregame-form` | Last-5 form + avg rating — **often 404 for national teams** |
| `/event/{e}/missing-players` | Injuries/suspensions — **often 404**, especially international matches |

## Team endpoints

`{t}` = team id.

| Endpoint | Returns |
|---|---|
| `/team/{t}` | Team profile, manager, venue, colors |
| `/team/{t}/events/next/0` | Upcoming fixtures page 0 (nearest first). Best way to get an upcoming event id |
| `/team/{t}/events/last/0` | Past fixtures — **caveat:** page 0 can lag weeks behind during a live tournament and response order is not guaranteed; sort by `startTimestamp` descending and cross-check cuptrees/standings for current-tournament results |
| `/team/{t}/unique-tournament/{ut}/season/{s}/statistics/overall` | Tournament aggregates: goals, assists, xG-adjacent shot counts, possession avg, pass accuracy (overall + opposition half), duels, tackles, clean sheets, cards, avg rating, km covered. May 404 for qualifiers, playoffs, or partially covered seasons; fall back to recent event statistics |
| `/team/{t}/players` | Squad list with player ids |

## Player endpoints

`{p}` = player id.

| Endpoint | Returns |
|---|---|
| `/player/{p}` | Profile: position, age, team, market value |
| `/player/{p}/unique-tournament/{ut}/season/{s}/statistics/overall` | Full stat line: apps/starts/minutes, rating, goals + `expectedGoals`, assists + `expectedAssists`, key passes, big chances created, shots on/off, conversion %, dribbles + success %, duels, passes + accuracy, fouls suffered, offsides, free kick goals, inside/outside box goals, touches, km covered |
| `/player/{p}/unique-tournament/{ut}/season/{s}/heatmap/overall` | `points` array {x, y, count}, pitch normalized 0-100 |
| `/player/{p}/events/last/0` | Recent matches with the player's per-match rating |

## Tournament & season endpoints

`{ut}` = unique-tournament id, `{s}` = season id.

| Endpoint | Returns |
|---|---|
| `/unique-tournament/{ut}/seasons` | All seasons with ids (newest first) |
| `/unique-tournament/{ut}/season/{s}/cuptrees` | Full knockout bracket: rounds, matchups, `homeTeamScore`/`awayTeamScore` incl. penalty notation `"0 (4)"`, event ids, timestamps — the single best source for "who plays whom next" |
| `/unique-tournament/{ut}/season/{s}/standings/total` | Group/league tables: position, W/D/L, GF/GA, points |
| `/unique-tournament/{ut}/season/{s}/top-players/overall` | Leaders by rating, goals, assists etc. across the tournament |
| `/unique-tournament/{ut}/season/{s}/top-teams/overall` | Team leaderboards |
| `/unique-tournament/{ut}/season/{s}/events/round/{n}` | All events of a round |

## Search & rankings

| Endpoint | Returns |
|---|---|
| `/search/all?q={query}` | Mixed entities (player/team/manager/referee/tournament) with ids, relevance-ranked |
| `/rankings/type/2` | SofaScore's own national-team football ranking (points) — not the official FIFA list, but tracks it closely |

## Handy IDs (football)

- World Cup: unique-tournament **16** (2026 season **58210**, 2022 **41087**)
- Euro: 1, Champions League: 7, Premier League: 17, La Liga: 8,
  Süper Lig: 52 (verify via `/search` when in doubt)
- National teams seen in the wild: Argentina 4819, Spain 4698, England 4713,
  Belgium 4717, Switzerland 4699, Norway 4475
- Messi player id: 12994

## Known quirks

- **Transport**: use the bundled Bun 1.4 client in `scripts/fetch.ts`. Its
  standard `fetch` + `ChatGPT-User/1.0` request profile was live-verified on
  26 August 2026 in this environment; this is an observed compatibility
  detail, not guaranteed API support. Chrome-spoofed and legacy `OpenAI File
  Downloader` profiles returned 403 in the same environment. Keep concurrent
  batches focused. If the bundled client gets 403, stop retrying, report it,
  and don't pivot to browser scraping.
- **Live cache**: the bundled client adds a timestamp query parameter to every
  request. Do not reuse saved output for a live score.
- **`events/last/0` ordering and staleness**: do not assume response order;
  sort by `startTimestamp` descending. During live tournaments recent matches
  may also be missing, so prefer cuptrees/standings for current-competition
  results.
- **Placeholder values**: added time can be `999` in period marker incidents.
  Do not read it literally. Convert raw Unix timestamps yourself and sanity-
  check team ids when names are ambiguous.
- **`statistics` period bug while live**: during the first half, `ALL` and
  `1ST` are identical — not an error.
- **Timestamps** are unix UTC seconds; convert and state the timezone.
