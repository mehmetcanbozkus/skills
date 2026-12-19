# SofaScore endpoints

SofaScore does not document or guarantee this API. Run `bun tests/e2e.ts` from the skill
folder to find endpoints that stopped working.

`{e}` event, `{code}` match code (`customId`), `{t}` team, `{p}` player, `{ut}` unique
tournament, `{s}` season, `{date}` as YYYY-MM-DD.

## Contents

- [Events](#events)
- [Teams](#teams)
- [Players](#players)
- [Leagues and cups](#leagues-and-cups)
- [Days, search and rankings](#days-search-and-rankings)
- [Other sports](#other-sports)

## Events

Available before kickoff:

| Endpoint | Returns |
|---|---|
| `event/{e}` | Status, score by period, kickoff, venue, referee. `winnerCode` is 1 home, 2 away, 3 draw |
| `event/{e}/lineups` | `confirmed`, formation, `startingLines`, players, `missingPlayers` with reason and expected return. Player ratings and statistics once playing |
| `event/{e}/odds/1/all` | Full time, double chance, both teams to score, goal totals by `line`, handicap. Also has the final prices after the match, with `won` on the winning choice |
| `event/{e}/pregame-form` | Last five results, league position, points and average rating of both teams |
| `event/{e}/team-streaks` | Current streaks, overall and head to head |
| `event/{e}/h2h` | Win and draw counts of the teams and of the managers, limited to matches SofaScore covers |
| `event/{code}/h2h/events` | Every match between the two teams, including future ones |
| `event/{e}/votes` | User poll counts |

Available once the match starts. Smaller leagues lack some of these:

| Endpoint | Returns |
|---|---|
| `event/{e}/incidents` | Newest first: goals with assist and running score, cards, substitutions, VAR, missed penalties, shootout kicks |
| `event/{e}/statistics` | Team statistics for `ALL`, `1ST` and `2ND`: xG, possession, shots, big chances, passes, duels, sprints |
| `event/{e}/shotmap` | Every shot with xG, xGOT, body part and situation. For both teams `x` is the distance from the goal under attack (0 is the goal line), `y` runs across the pitch, both 0-100 |
| `event/{e}/graph` | Pressure per minute from -100 to 100, positive for the home team |
| `event/{e}/average-positions` | Average position and touches per player. `x` runs from the player's own goal (0) to the opponent's (100) |
| `event/{e}/comments` | Minute-by-minute text, newest first. Best source for injuries and VAR details |
| `event/{e}/best-players/summary` | Player of the match and the top rated players, after the match |
| `event/{e}/player/{p}/statistics` | One player's match statistics. 404 if they did not play |
| `event/{e}/player/{p}/heatmap` | One player's touch coordinates |

## Teams

| Endpoint | Returns |
|---|---|
| `team/{t}` | Manager, stadium, league, recent form |
| `team/{t}/events/next/0` | Upcoming matches, nearest first |
| `team/{t}/events/last/0` | Last 30 matches. Page 1 has older ones |
| `team/{t}/players` | Squad with age, height, contract and market value |
| `team/{t}/transfers` | Transfers in and out with fees |
| `team/{t}/unique-tournament/{ut}/season/{s}/statistics/overall` | Season totals. `Against` fields describe the opponents |
| `team/{t}/unique-tournament/{ut}/season/{s}/top-players/overall` | Squad leaders per statistic. Use `--limit 3` |
| `team/{t}/unique-tournament/{ut}/season/{s}/goal-distributions` | Goals for and against per 15 minutes, home and away |

## Players

| Endpoint | Returns |
|---|---|
| `player/{p}` | Team, position, age, contract, market value |
| `player/{p}/events/last/0` | Matches they played in. `player` holds rating, minutes, goals, assists and cards |
| `player/{p}/statistics/seasons` | Competitions and seasons that have data |
| `player/{p}/unique-tournament/{ut}/season/{s}/statistics/overall` | Season statistics including xG, xA, shots, duels and distance |
| `player/{p}/unique-tournament/{ut}/season/{s}/heatmap/overall` | Season touch map. Large, use `--limit` |
| `player/{p}/transfer-history` | Transfers with fees |
| `player/{p}/national-team-statistics` | Caps and goals |

## Leagues and cups

| Endpoint | Returns |
|---|---|
| `unique-tournament/{ut}/seasons` | Seasons, newest first |
| `unique-tournament/{ut}/scheduled-events/{date}` | Matches on a day |
| `unique-tournament/{ut}/season/{s}/events/round/{n}` | Matches of a round |
| `unique-tournament/{ut}/season/{s}/events/next/0` | Upcoming matches |
| `unique-tournament/{ut}/season/{s}/events/last/0` | Latest results |
| `unique-tournament/{ut}/season/{s}/standings/total` | Table or groups. Also `standings/home` and `standings/away` |
| `unique-tournament/{ut}/season/{s}/statistics?limit=10&order=-goals&accumulation=total&fields=goals,assists,expectedGoals,appearances` | Player leaderboard, see below |
| `unique-tournament/{ut}/season/{s}/top-teams/overall` | Team rankings per statistic. Use `--limit 3` |
| `unique-tournament/{ut}/season/{s}/team-of-the-week/rounds` | Rounds. Pass an `id` to `team-of-the-week/{id}` for the lineup |

Cups only: `unique-tournament/{ut}/season/{s}/cuptrees` returns the bracket. A score such as
`1 (4)` has the shootout result in parentheses.

Leaderboard parameters: `order=-field` sorts descending. `accumulation` is `total` or `per90`.
Optional `filters=position.in.G` (also `D`, `M`, `F`) or `filters=team.in.{t}`. Use the field
names of the player season statistics, such as `rating`, `expectedAssists`, `keyPasses`,
`tackles`, `saves`, `minutesPlayed`.

## Days, search and rankings

| Endpoint | Returns |
|---|---|
| `sport/football/events/live` | Live matches, biggest competitions first. Use `--limit` |
| `sport/football/scheduled-tournaments/{date}/page/1` | Competitions with matches that day, biggest first. Then ask each one for its `scheduled-events` |
| `category/46/scheduled-events/{date}` | Every match in a country, here Turkey. `sport/football/categories` lists the IDs |
| `search/all?q=messi` | Players, teams, managers and competitions |
| `rankings/type/2` | National teams |

Other `rankings/type` values: 1 UEFA countries, 9 UEFA clubs, 5 ATP, 6 WTA, 7 and 8 live ATP
and WTA.

## Other sports

`sport/{sport}/...`, search, team, player and league endpoints work the same way with
`basketball`, `tennis`, `volleyball`, `handball`, `american-football`, `ice-hockey` and
others. `event/{e}` with `incidents`, `statistics`, `odds/1/all` and `h2h` is usually
available too. The differences:

- **Basketball**: `lineups` holds the box score with points, rebounds, assists and shooting.
- **Tennis**: players are teams, so use `team/{t}`. The score counts sets and `period1`,
  `period2` in `event/{e}` count games. `event/{e}/point-by-point` has every point and
  `event/{e}/tennis-power` the momentum per game.
- **Volleyball**: the score counts sets and `period1`, `period2` count points.
