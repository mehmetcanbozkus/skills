# Match analysis playbook

Use these factors to interpret SofaScore data. They are qualitative prompts,
not a validated prediction model or calibrated probability estimates.

## Pre-match prediction method

Gather (in parallel), then weigh:

1. **Market baseline.** Convert 1X2 fractional odds to normalized
   probabilities (see SKILL.md). Label them as market-implied estimates,
   note their timestamp, and explain any departure from that baseline.
2. **Chance quality and results.** Compare xG for/against and big chances
   with scorelines. Account for sample size, opponent quality, penalties,
   red cards, and game state before drawing conclusions.
3. **Team structure and individuals.** Compare defensive and attacking
   evidence alongside player quality. A short run of low goals conceded
   does not establish a repeatable defensive advantage.
4. **Schedule asymmetries.** Extra-time in the previous round, one fewer
   rest day, travel — consider possible fatigue without assuming an effect
   at a fixed minute. Check previous match dates AND durations (120' vs 90').
5. **Availability.** Check `home.missingPlayers` and `away.missingPlayers`
   embedded in `/lineups` first. The standalone `missing-players` endpoint
   often 404s; if neither source has data, compare the predicted lineup with
   the previous XI, then check commentary and injury substitutions in the
   prior round's incidents.
6. **Matchup shape.** Use possession, shot creation, formations, and
   availability to form matchup hypotheses. Possession alone does not
   establish scoring intensity or who will control the match.
7. **Knockout arithmetic.** Verify the competition rules, leg number,
   and aggregate score first. Only in a single-leg tie that sends a
   90-minute draw to extra time does the draw probability describe the
   chance of extra time. For that format, advancement can be written as
   P(win in 90) + P(draw in 90) × P(advance | draw in 90). The conditional
   term covers the actual tiebreak procedure, including extra time when
   applicable; do not estimate it from penalty records alone. Two-leg ties
   require aggregate-score scenarios; 1X2 probabilities alone are insufficient.
   See [IFAB Law 10](https://www.theifab.com/laws/latest/determining-the-outcome-of-a-match/)
   and the specific competition's rules.

When a prediction is requested, give the likely scenario, supporting evidence,
and a plausible alternative. Label scorelines as illustrative. Quantify
probabilities only with a stated source or method; otherwise describe uncertainty
qualitatively instead of inventing precise advancement or upset percentages.

## Calibration honesty

- State predictions as probabilities and remind the user what 55% means
  (roughly a coin flip with a lean) — especially after a streak of exact
  hits inflates confidence.
- After results, grade yourself openly: which signals you weighed right,
  which you ignored. If you overrode signals (H2H trend, manager duel,
  defensive record) for a narrative, say so in the post-mortem.
- Never present saved output as live truth; re-run the bundled Bun fetcher
  before reporting any in-play number. It adds a fresh cache-buster itself.

## Live-match reads

- **Halftime xG** describes chances already created, not a guaranteed
  second-half outcome. Inspect shot quality, penalties, red cards, score,
  and substitutions. No xG-gap threshold in this skill has been validated
  as a win-probability rule.
- **Momentum graph** (`/graph`) shows whether pressure is sustained or
  in bursts; pair with substitution timing from incidents.
- A team defending a lead against fresh attacking substitutes may face
  increased pressure; describe the evidence without predicting an inevitable comeback.

## Post-match storytelling

- Shotmap xG per goal separates "deserved" from "smash-and-grab" (a 0.03 xG
  screamer vs a 0.5 tap-in tell different stories).
- Average positions + touch counts show who actually dictated (e.g. a
  forward with 101 touches vs the opponent's 33-touch winger).
- Best-players ratings + fan votes give you the "narrative vs numbers"
  angle.

## Player deep-dives

Pull the player season statistics endpoint and structure around:

- **Volume**: apps, minutes (per-match minutes reveal load management).
- **Output vs expectation**: goals vs xG (finishing over/underperformance),
  assists vs xA (creation quality vs luck).
- **Creation**: key passes, big chances created — catches playmaking that
  goal counts miss.
- **Retention/carrying**: dribble success %, duel win %, fouls suffered.
- **Context**: share of team's total goals involved in (G+A ÷ team goals)
  is the headline stat for talisman narratives.
- Anchor in history when the numbers merit it (prior tournaments, age
  comparisons) — but compute the comparisons, don't vibe them.
