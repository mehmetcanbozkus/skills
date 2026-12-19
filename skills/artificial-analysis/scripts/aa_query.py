#!/usr/bin/env python3
"""Artificial Analysis cache query tool.

Usage:
  aa_query.py stats | benchmarks | changelog | search <term>
  aa_query.py models [--top N] [--sort <field>] [--asc] [--min-ii X] [--max-price X] [--open-weights]
                     [--all] [--creator <name>] [--reasoning|--no-reasoning] [--vision] [--min-context N]
                     [--group]
  aa_query.py model <slug-or-fragment>
  aa_query.py compare <slug-or-fragment> <slug-or-fragment> ...
  aa_query.py fp [--tier top|mid|budget|all] [--max-price X] [--top N] [--group]
  aa_query.py pareto [--min-ii X] [--max-price X] [--open-weights] [--group]
  aa_query.py cyber | decision

  --max-price is the blended (3:1) USD price per 1M tokens. --tier is an Intelligence
  Index band (top >= 40, mid 25-40, budget < 25), not a price band.
  --group keeps the first variant per model in the current sort order.
  aa_query.py providers [--model <slug-fragment>] [--sort speed|price|ttft|ttfa] [--top N]
                        [--function-calling] [--json-mode]

  --sort accepts dotted paths: --sort timescaleData.medianOutputSpeed
  --asc sorts ascending (required for lowest price or latency)
  aa_query.py agents | media <category> | speech <category>
"""
import os, re, sys, json

# Windows consoles and pipes may use a legacy code page (e.g. cp1254) that cannot
# print the τ/–/— characters used in table headers.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

# AA_CACHE_DIR isolates tests (a clean cache) from the shared user cache.
CACHE = os.environ.get("AA_CACHE_DIR") or os.path.expanduser("~/.cache/aa-data")

def load(name, required=True):
    p = f"{CACHE}/{name}.json"
    if not os.path.exists(p):
        if required:
            print(f"{name}.json is missing. First run: aa_fetch.py all"); sys.exit(1)
        return None
    try:
        with open(p, encoding="utf-8") as handle:
            return json.load(handle)
    except ValueError as e:
        # aa_fetch.py rebuilds aliases from the raw cache, so a refetch repairs this.
        print(f"{name}.json is unreadable ({str(e)[:60]}). Repair with: aa_fetch.py all")
        sys.exit(1)

def yn(v):
    return "-" if v is None else ("Y" if v else "N")

def fnum(v, d=1, scale=1.0):
    if v is None: return "-"
    return f"{v*scale:.{d}f}"

def merged_models():
    """Keep stable CLI names without merging retired models_detail snapshots."""
    base = load("models")["models"]
    master = load("master", required=False) or {}
    cyber = {r["id"]: r for r in master.get("cyberIndexModels", [])}
    safety = {r["id"]: r for r in master.get("safetyIndexModels", [])}
    aliases = {
        "frontierCode20": "frontiercode20", "frontierCode": "frontiercode",
        "automationBenchPartialScore": "automationbenchPartialScore",
        "briefcaseElo": "briefcaseBreakdown.overall.elo", "opennessIndex": "openness.opennessIndex",
    }
    for m in base:
        for name, path in aliases.items():
            value = numeric(m, path)
            if value is not None:
                m[name] = value
        c, s = cyber.get(m.get("id"), {}), safety.get(m.get("id"), {})
        if c:
            m["cyberIndex"] = c.get("score")
        if s:
            m["safetyIndex"] = s.get("score")
            for key in ("irisSafety", "fortress", "orBenchHard1k", "cybersecevalFrr", "safetyAdversarial"):
                m[key] = s.get(key)
    return base

SORTABLE_HINT = ("intelligenceIndex, hleDiamond, terminalBench41, frontierCode20, automationBenchPartialScore, "
    "price1mBlended0To3To1, headline.outputSpeed, headline.timeToFirstToken, headline.timeToFirstAnswerToken, "
    "intelligenceIndexCostPerTask.cost.total (dotted paths supported). See 'benchmarks' for coverage.")

def cmd_stats():
    from aa_fetch import EXPECTED_DATASETS
    meta = load("_meta", required=False) or {}
    last = meta.get("last_successful_full_run")
    if meta.get("last_errors"):
        pages = ", ".join(meta.get("failed_pages", [])) or "unknown"
        print(f"WARNING: {meta['last_errors']} failed pages ({pages}). Cache may be incomplete or stale.")
    if last:
        import datetime
        try:
            age = (datetime.datetime.now() - datetime.datetime.strptime(last, "%Y-%m-%d %H:%M")).days
            warn = "  <- STALE; run 'aa_fetch.py all'" if age >= 7 else ""
            print(f"Last successful full scan: {last} ({age} days ago){warn}")
        except (TypeError, ValueError):
            print("WARNING: Invalid full scan date. Run aa_fetch.py all")
    else:
        print("Last successful full scan is unknown (run aa_fetch.py all to verify)")
    models = load("models")["models"]
    active = [m for m in models if not m.get("deprecated")]
    scored = sum(m.get("intelligenceIndex") is not None for m in active)
    print(f"LLM variants: {len(models)} (active: {len(active)}, active with II: {scored})")
    counts = []
    for name in sorted(set().union(*EXPECTED_DATASETS.values()) - {"models"}):
        p = f"{CACHE}/{name}.json"
        if not os.path.exists(p):
            print(f"WARNING: {name}.json missing. Run aa_fetch.py all")
        else:
            try:
                with open(p, encoding="utf-8") as handle:
                    obj = json.load(handle)
            except (OSError, ValueError):
                print(f"WARNING: {name} unreadable. Run aa_fetch.py all")
                continue
            if not isinstance(obj, (list, dict)) or not obj:
                print(f"WARNING: {name} empty or invalid. Run aa_fetch.py all")
            else:
                counts.append(f"{name}={len(obj)}")
    print("Other datasets (top-level entries): " + ", ".join(counts))

def get(m, path):
    """Read a nested field using a dotted path, e.g. timescaleData.medianOutputSpeed."""
    cur = m
    for part in path.split("."):
        if not isinstance(cur, dict): return None
        cur = cur.get(part)
        if cur is None: return None
    return cur

def numeric(m, path):
    """Return a numeric sort value or None; booleans are not numbers here."""
    v = get(m, path)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

def argval(args, i, flag):
    if i + 1 >= len(args):
        print(f"ERROR: {flag} requires a value."); sys.exit(2)
    return args[i + 1]

def argnum(args, i, flag, cast):
    raw = argval(args, i, flag)
    try:
        value = cast(raw)
    except ValueError:
        print(f"ERROR: {flag} requires a numeric value; received '{raw}'."); sys.exit(2)
    if flag == "--top" and value <= 0:
        print("ERROR: --top must be positive."); sys.exit(2)
    return value

def within_price(m, max_price):
    """True when the blended price is known, positive, and at most max_price.
    A 0 price usually means no API price, so it never passes a budget filter."""
    b = m.get("price1mBlended0To3To1")
    return isinstance(b, (int, float)) and 0 < b <= max_price

def pareto_front(rows, keys):
    """Return rows not dominated on keys: [(getter, higher_is_better), ...]. A row is
    dominated when another is at least as good on every key and better on one."""
    vals = [[g(r) if hi else -g(r) for g, hi in keys] for r in rows]
    front = []
    for i, v in enumerate(vals):
        if not any(all(a >= b for a, b in zip(w, v)) and any(a > b for a, b in zip(w, v))
                   for j, w in enumerate(vals) if j != i):
            front.append(rows[i])
    return front

def best_variants(rows):
    """Keep the first row per release (e.g. Max/Xhigh/High of one model); rows must be pre-sorted."""
    seen, out = set(), []
    for m in rows:
        key = (m.get("release") or {}).get("slug") or m["slug"]
        if key not in seen:
            seen.add(key); out.append(m)
    return out

BENCH_COLS = [
    "intelligenceIndex", "briefcaseElo", "automationBenchPartialScore", "terminalBench41",
    "frontierCode20", "omniscience", "gdpPdfAllPass", "hleDiamond", "frontierphysics",
    "terminalBenchScience", "omniscienceAccuracy", "omniscienceHallucinationRate",
    "tinkerbench", "healthbench", "healthbenchProfessional", "atlasFinance", "calendarbench",
    "enterpriseOpsGym", "harveyLab", "mlcrOverall", "cyberIndex", "safetyIndex", "opennessIndex",
    "aa3dElo", "code2videoElo", "hle", "gpqa", "scicode", "aime25", "livecodebench",
    "terminalBench40", "terminalBench21", "frontierCode", "tau2", "tauBanking", "gdpval",
    "critpt", "critptAgenticHard", "lcr", "mmmuPro", "ifbench", "analystAgent", "apexAgents", "itBenchSre",
]
RAW_SCORES = {"intelligenceIndex", "briefcaseElo", "omniscience", "cyberIndex", "safetyIndex",
              "opennessIndex", "aa3dElo", "code2videoElo", "gdpval"}
FRACTIONS = (set(BENCH_COLS) - RAW_SCORES) | {"frontiercode", "frontiercode20", "automationbenchPartialScore"}
SCORE_COLUMNS = {"hleDiamond": "HLE-D", "terminalBench41": "TB4.1", "frontierCode20": "FC2",
                 "automationBenchPartialScore": "Auto"}
SHOWN_COLS = set(SCORE_COLUMNS) | {"intelligenceIndex", "price1mInputTokens", "price1mOutputTokens",
                                 "price1mBlended0To3To1", "timescaleData.medianOutputSpeed", "headline.outputSpeed"}

def rank_value(m, path):
    """Unlisted/zero prices cannot establish the cheapest paid API."""
    value = numeric(m, path)
    if path.startswith("price1m") or path == "intelligenceIndexCostPerTask.cost.total":
        if value is not None and value <= 0:
            return None
    return value

def cmd_models(argv):
    models = merged_models()
    top, sort, minii, asc, group = 20, "intelligenceIndex", 0, False, False
    filters = []
    args = argv[:]
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--top": top = argnum(args, i, a, int); i += 1
        elif a == "--sort": sort = argval(args, i, a); i += 1
        elif a == "--min-ii": minii = argnum(args, i, a, float); i += 1
        elif a == "--max-price":
            mp = argnum(args, i, a, float); i += 1
            filters.append(lambda m, mp=mp: within_price(m, mp))
        elif a == "--open-weights": filters.append(lambda m: m.get("isOpenWeights"))
        elif a == "--asc": asc = True
        elif a == "--all": top = 10**9
        elif a == "--group": group = True
        elif a == "--creator":
            c = argval(args, i, a).lower(); i += 1
            filters.append(lambda m, c=c: c in " ".join(((m.get("creator") or {}).get(k) or "")
                                                        for k in ("slug", "name")).lower())
        elif a == "--reasoning": filters.append(lambda m: m.get("isReasoning") is True)
        elif a == "--no-reasoning": filters.append(lambda m: m.get("isReasoning") is False)
        elif a == "--vision": filters.append(lambda m: m.get("inputModalityImage") is True)
        elif a == "--min-context":
            n = argnum(args, i, a, int); i += 1
            filters.append(lambda m, n=n: (m.get("contextWindowTokens") or 0) >= n)
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --top --sort --min-ii --max-price --open-weights "
                  "--asc --all --creator --reasoning --no-reasoning --vision --min-context --group")
            sys.exit(2)
        i += 1
    rows = [m for m in models if not m.get("deprecated") and (m.get("intelligenceIndex") or 0) >= minii
            and all(f(m) for f in filters)]
    if not rows:
        print(f"No active models match: {' '.join(argv)}")
        return
    present = [m for m in rows if rank_value(m, sort) is not None]
    if not present:
        print(f"ERROR: No usable '{sort}' values in this selection.\n      Sortable fields: {SORTABLE_HINT}")
        sys.exit(2)
    # For equal prices, avoid selecting an arbitrary effort based on file order.
    if group:
        present.sort(key=lambda m: m.get("intelligenceIndex") or 0, reverse=True)
    present.sort(key=lambda m: numeric(m, sort), reverse=not asc)
    ranked = best_variants(present) if group else present
    print(f"sort: {sort} ({'ascending' if asc else 'descending'}), ranked {len(present)}/{len(rows)} variants"
          + ("; one per release" if group else "")
          + ("; positive prices only" if sort.startswith("price1m") or sort.endswith("cost.total") else ""))
    extra = sort not in SHOWN_COLS
    head = f"{'#':>2} {'Model':44} {'II':>5}" + "".join(f" {label:>6}" for label in SCORE_COLUMNS.values())
    head += f" {'$in':>6} {'$out':>6} {'blend':>7} {'t/s':>5} {'OW':>2}"
    if extra:
        head += f" {sort.split('.')[-1]:>10}"
    print(head)
    print("-" * len(head))
    for i, m in enumerate(ranked[:top], 1):
        line = f"{i:>2} {m['name']:44} {fnum(m.get('intelligenceIndex')):>5}"
        line += "".join(f" {fnum(m.get(k), 1, 100):>6}" for k in SCORE_COLUMNS)
        line += (f" {fnum(m.get('price1mInputTokens'),2):>6} {fnum(m.get('price1mOutputTokens'),2):>6} "
                 f"{fnum(rank_value(m, 'price1mBlended0To3To1'),3):>7} "
                 f"{fnum(numeric(m, 'timescaleData.medianOutputSpeed'),0):>5} {yn(m.get('isOpenWeights')):>2}")
        if extra:
            v = numeric(m, sort)
            line += f" {(fnum(v, 1, 100) if sort in FRACTIONS else fnum(v, 3)):>10}"
        print(line)

def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

def matches(m, term, strict):
    """Match a search term against a model's slug and name.
    strict: the words appear as consecutive tokens ('gpt 5' -> gpt-5-*, not GPT-3.5).
    loose:  every word starts some token, or the term is a substring ('opus5')."""
    words = tokens(term)
    if not words:
        return False
    for text in (m["slug"], m["name"]):
        hay = tokens(text)
        for i in range(len(hay) - len(words) + 1):
            if hay[i:i + len(words) - 1] == words[:-1] and hay[i + len(words) - 1].startswith(words[-1]):
                return True
    if strict:
        return False
    hay = tokens(f"{m['slug']} {m['name']}")
    if all(any(t.startswith(w) for t in hay) for w in words):
        return True
    return "".join(words) in "".join(tokens(f"{m['slug']}{m['name']}"))

def find(models, term):
    """Prefer strict matches; fall back to loose ones only when nothing matches strictly."""
    return [m for m in models if matches(m, term, True)] or [m for m in models if matches(m, term, False)]

def cmd_model(term):
    if not term:
        print("Usage: aa_query.py model <slug-fragment>   (example: model gpt-oss-120b)")
        sys.exit(2)
    models = merged_models()
    hits = [m for m in models if m["slug"].lower() == term.lower()] or find(models, term)
    if not hits:
        print("Not found:", term); return
    for m in hits[:3]:
        print(f"== {m['name']}  (slug: {m['slug']}) ==")
        for k in sorted(m.keys()):
            v = m[k]
            if v is None: continue
            s = str(v) if isinstance(v, (int, float, str, bool)) else json.dumps(v, ensure_ascii=False)
            print(f"  {k:42} = {s}")
        print()

def cmd_compare(terms):
    if len(terms) < 2:
        print("Usage: aa_query.py compare <slug-or-fragment> <slug-or-fragment> ...  "
              "(example: compare claude-opus-5-5 gpt-6-3-astra)")
        sys.exit(2)
    models = merged_models()
    rows = []
    for t in terms:
        tl = t.lower()
        exact = [m for m in models if m["slug"].lower() == tl]
        hits = exact or find([m for m in models if not m.get("deprecated")], t)
        if not hits:
            print(f"'{t}' matches no active model. Try: aa_query.py search {t}")
            sys.exit(1)
        if exact and exact[0].get("deprecated"):
            print(f"WARNING: {t} is deprecated.")
        hits.sort(key=lambda m: -(m.get("intelligenceIndex") or 0))
        if len(hits) > 6: print(f"'{t}' matches {len(hits)} models; showing the top 6 by II.")
        rows += [m for m in hits[:6] if m not in rows]
    if len(rows) < 2:
        print("Need two distinct variants. Check exact slugs with search.")
        sys.exit(1)
    print("USD per 1M tokens (blend 3:1). TTFT = first token, TTFA = first answer token (s). Tasks use II.")
    print(f"{'Model':40} {'II':>4} {'$in':>5} {'$out':>5} {'blend':>6} {'t/s':>4} {'TTFT':>6} {'TTFA':>6} "
          f"{'$/task':>7} {'s/task':>6} {'tok/task':>8} {'ctx K':>5} {'R':>1} {'OW':>2} {'img':>3}")
    print("-" * 115)
    for m in rows:
        ts = m.get("timescaleData") or {}
        print(f"{m['name']:40} {fnum(m.get('intelligenceIndex')):>4} {fnum(m.get('price1mInputTokens'),2):>5} "
              f"{fnum(m.get('price1mOutputTokens'),2):>5} {fnum(rank_value(m, 'price1mBlended0To3To1'),3):>6} "
              f"{fnum(ts.get('medianOutputSpeed'),0):>4} {fnum(ts.get('medianTimeToFirstChunk'),1):>6} "
              f"{fnum(ts.get('medianTimeToFirstAnswerToken'),1):>6} "
              f"{fnum(rank_value(m, 'intelligenceIndexCostPerTask.cost.total'),4):>7} "
              f"{fnum(m.get('intelligenceIndexTimePerTask'),0):>6} "
              f"{fnum(numeric(m, 'intelligenceIndexOutputTokensPerTask.output'),0):>8} "
              f"{fnum((m.get('contextWindowTokens') or 0)/1000 or None,0):>5} "
              f"{'Y' if m.get('isReasoning') else '':>1} {'Y' if m.get('isOpenWeights') else '':>2} "
              f"{'Y' if m.get('inputModalityImage') else '':>3}")

def cmd_cyber():
    rows = sorted(load("master")["cyberIndexModels"], key=lambda x: -(x.get("score") or 0))
    print("== Cyber Index (score, refusal rate, $/task, mitigation status) ==")
    for x in rows:
        print(f"  {fnum(x.get('score')):>5}  {x['name'][:40]:40} {(x.get('creator') or {}).get('name',''):14} "
              f"refusal {fnum(x.get('refusalRate'),2):>5}  ${fnum(x.get('costPerTask'),3):>6}  {x.get('mitigationStatus') or '-'}")

def cmd_decision():
    rows = sorted(load("master")["decisionIndexContestants"], key=lambda x: -(x.get("indexScore") or 0))
    # Decision Index v2 (Nov 2026) publishes only indexScore and costPerTaskUsd; seconds/task
    # and component scores are shown only when the data still carries them.
    detailed = any(x.get("timePerTaskMs") or x.get("scores") for x in rows)
    print("== Decision Index (index score; $/task" + ("; seconds/task; component scores" if detailed else "") + ") ==")
    for x in rows:
        line = (f"  {fnum(x.get('indexScore')):>5}  {x['name'][:40]:40} {x.get('hostName',''):12} "
                f"${fnum(x.get('costPerTaskUsd'),4):>7}")
        if detailed:
            sc = ", ".join(f"{k}={fnum(v)}" for k, v in (x.get("scores") or {}).items())
            t = x.get("timePerTaskMs")
            line += f" {fnum(t/1000 if t else None,1):>6}s  {sc}"
        print(line)

def cmd_fp(argv):
    tier, top, group, max_price = "all", 20, False, None
    ranges = {"top": (40, 999), "mid": (25, 40), "budget": (0, 25), "all": (0, 999)}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--tier":
            tier = argval(argv, i, a); i += 1
            if tier not in ranges:
                print(f"ERROR: invalid --tier '{tier}'. Valid values: {', '.join(ranges)}"); sys.exit(2)
        elif a == "--max-price": max_price = argnum(argv, i, a, float); i += 1
        elif a == "--top": top = argnum(argv, i, a, int); i += 1
        elif a == "--group": group = True
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --tier --max-price --top --group"); sys.exit(2)
        i += 1
    models = [m for m in merged_models() if not m.get("deprecated")]
    lo, hi = ranges[tier]
    rows, unpriced = [], []
    for m in models:
        ii = m.get("intelligenceIndex"); b = m.get("price1mBlended0To3To1")
        if not ii or not lo <= ii < hi:
            continue
        if not b or b <= 0:
            # II/$ is undefined without a positive price (0 usually means no API price).
            unpriced.append((ii, m["name"]))
            continue
        if max_price is not None and b > max_price:
            continue
        cost = numeric(m, "intelligenceIndexCostPerTask.cost.total")
        sp = (m.get("timescaleData") or {}).get("medianOutputSpeed")
        rows.append(dict(m, _row=(m["name"], ii, b, ii/b, cost, sp, m.get("isOpenWeights"))))
    rows.sort(key=lambda r: -r["_row"][3])
    if group: rows = best_variants(rows)
    rows = [r["_row"] for r in rows]
    cap = f", blended <= ${max_price:g}" if max_price is not None else ""
    print(f"== Price/performance ({tier}: II {lo}-{hi}{cap}) — ranked by II/$ ==")
    print(f"{'Model':46} {'II':>4} {'$':>6} {'II/$':>6} {'$/task':>9} {'t/s':>5} {'OW':>2}")
    print("-" * 88)
    for name, ii, b, val, cost, sp, ow in rows[:top]:
        print(f"{name[:46]:46} {fnum(ii):>4} {fnum(b,2):>6} {fnum(val):>6} "
              f"{fnum(cost,4):>9} {fnum(sp,0) if sp else '-':>5} {'Y' if ow else '':>2}")
    if unpriced:
        unpriced.sort(reverse=True)
        best = ", ".join(f"{n} (II {fnum(ii)})" for ii, n in unpriced[:3])
        print(f"\n{len(unpriced)} models without a positive blended price were excluded "
              f"(highest II: {best}).")

def cmd_pareto(argv):
    """Models no other model beats on Intelligence Index, output speed and blended price at once."""
    minii, max_price, group, filters = 0, None, False, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--min-ii": minii = argnum(argv, i, a, float); i += 1
        elif a == "--max-price": max_price = argnum(argv, i, a, float); i += 1
        elif a == "--open-weights": filters.append(lambda m: m.get("isOpenWeights"))
        elif a == "--group": group = True
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --min-ii --max-price --open-weights --group")
            sys.exit(2)
        i += 1
    ii = lambda m: m.get("intelligenceIndex")
    sp = lambda m: numeric(m, "timescaleData.medianOutputSpeed")
    pr = lambda m: m.get("price1mBlended0To3To1")
    pool = [m for m in merged_models() if not m.get("deprecated") and (ii(m) or 0) >= minii
            and all(f(m) for f in filters)]
    if max_price is not None:
        pool = [m for m in pool if within_price(m, max_price)]
    rows = [m for m in pool if ii(m) and sp(m) and isinstance(pr(m), (int, float)) and pr(m) > 0]
    skipped = sorted((m for m in pool if m not in rows), key=lambda m: -(ii(m) or 0))
    if group:
        # Best variant per model by II, so the frontier compares models, not effort levels.
        rows = best_variants(sorted(rows, key=lambda m: -ii(m)))
    front = sorted(pareto_front(rows, [(ii, True), (sp, True), (pr, False)]), key=lambda m: -ii(m))
    print(f"== Pareto frontier: II (higher), output t/s (higher), blended $/1M (lower); "
          f"{len(front)} of {len(rows)} models with all three ==")
    print(f"{'Model':46} {'II':>4} {'t/s':>5} {'blend':>6} {'$/task':>8} {'TTFT':>6} {'OW':>2}")
    print("-" * 84)
    for m in front:
        print(f"{m['name'][:46]:46} {fnum(ii(m)):>4} {fnum(sp(m),0):>5} {fnum(pr(m),3):>6} "
              f"{fnum(numeric(m, 'intelligenceIndexCostPerTask.cost.total'),3):>8} "
              f"{fnum(numeric(m, 'timescaleData.medianTimeToFirstChunk'),1):>6} "
              f"{'Y' if m.get('isOpenWeights') else '':>2}")
    if skipped:
        names = ", ".join(f"{m['name']} (II {fnum(ii(m))})" for m in skipped[:3])
        print(f"\n{len(skipped)} matching models lack II, speed or a positive price and were left out"
              f" (highest II: {names}).")
    print("Speed is model-level (representative endpoint or median across measured hosts); a faster host may exist: "
          "check providers --model <slug>.")

def cmd_providers(argv):
    prov = load("providers")
    board = load("providers_board", required=False) or []
    if not board:
        print("WARNING: providers_board missing. Host coverage and feature filters are incomplete.", file=sys.stderr)
    feats = {b["id"]: b.get("features") or {} for b in board}
    releases = {b["id"]: get(b, "model.release.slug") for b in board}
    known = {p["id"] for p in prov}
    # Price-only endpoints (speed not benchmarked) exist only in the leaderboard dataset.
    for b in board:
        if b["id"] in known: continue
        pr = b.get("pricing") or {}
        pin, pout = pr.get("price1mInputTokens"), pr.get("price1mOutputTokens")
        # Nov 2026 schema: model.slug moved to model.release.slug (the base slug, without
        # the effort suffix), so filter price-only hosts by the base slug.
        bm = b.get("model") or {}
        slug = bm.get("slug") or (bm.get("release") or {}).get("slug") or ""
        prov.append({"id": b["id"], "modelSlug": slug, "shortName": f"{b['label']}, {b['host']['name']}",
                     "price1mInputTokens": pin, "price1mOutputTokens": pout,
                     "price1mBlended0To3To1": (3 * pin + pout) / 4 if pin is not None and pout is not None else None})
    need = []
    model, top, sort = None, 30, "speed"
    # sort -> (key, descending); missing values sort last.
    keys = {"speed": ("timescaleData.medianOutputSpeed", True), "price": ("price1mBlended0To3To1", False),
            "ttft": ("timescaleData.medianTimeToFirstChunk", False),
            "ttfa": ("timescaleData.medianTimeToFirstAnswerToken", False)}
    keys["ttfc"] = keys["ttft"]  # Old CLI spelling
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--model": model = argval(argv, i, a).lower(); i += 1
        elif a == "--top": top = argnum(argv, i, a, int); i += 1
        elif a == "--function-calling": need.append("functionCalling")
        elif a == "--json-mode": need.append("jsonMode")
        elif a == "--asc": pass  # each --sort key already runs best-first (models' habit)
        elif a == "--sort":
            sort = argval(argv, i, a); i += 1
            if sort not in keys:
                print(f"ERROR: invalid --sort '{sort}'. Valid values: {', '.join(keys)}"); sys.exit(2)
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --model --sort --top --function-calling --json-mode "
                  "(sorting is always best-first)"); sys.exit(2)
        i += 1
    if model:
        # Prefer an exact release, then an exact variant, before substring search.
        # Otherwise "glm-5-3" can recommend a faster GLM-5.3-Flash endpoint.
        prov = ([p for p in prov if releases.get(p["id"]) == model]
                or [p for p in prov if p.get("modelSlug") == model]
                or [p for p in prov if model in (p.get("modelSlug") or "").lower()])
    rows = [p for p in prov if all(feats.get(p["id"], {}).get(f) for f in need)]
    if not rows:
        print(f"No endpoints match: {' '.join(argv)}. Find a model slug with: aa_query.py search <name>")
        return
    path, desc = keys[sort]
    if sort == "price":
        rows = [p for p in rows if rank_value(p, path) is not None]
    rows.sort(key=lambda p: (numeric(p, path) is None, (-1 if desc else 1) * (numeric(p, path) or 0)))
    print(f"sort: {sort}; $ = per 1M tokens, blended = 3:1 input:output" +
          (" (positive prices only)" if sort == "price" else ""))
    print(f"{'Provider+Model':56} {'$in':>6} {'$out':>6} {'blend':>7} {'t/s':>5} {'TTFT s':>7} {'TTFA s':>7} "
          f"{'FC':>2} {'JSON':>4} {'ctx K':>5}")
    print("-" * 107)
    for p in rows[:top]:
        ts, f = p.get("timescaleData") or {}, feats.get(p["id"], {})
        print(f"{p['shortName']:56} {fnum(p.get('price1mInputTokens'),2):>6} "
              f"{fnum(p.get('price1mOutputTokens'),2):>6} {fnum(rank_value(p, 'price1mBlended0To3To1'),3):>7} "
              f"{fnum(ts.get('medianOutputSpeed'),0):>5} "
              f"{fnum(ts.get('medianTimeToFirstChunk'),2):>7} {fnum(ts.get('medianTimeToFirstAnswerToken'),2):>7} "
              f"{yn(f.get('functionCalling')):>2} "
              f"{yn(f.get('jsonMode')):>4} {fnum((f.get('contextWindowTokens') or 0) / 1000 or None, 0):>5}")
    print(f"\n{len(rows)} endpoints (shown: {min(top, len(rows))}). t/s '-' = price listed, speed not "
          "benchmarked. FC = function calling.")

def cmd_agents():
    master = load("master")
    rows = [a for a in master["codingAgents"] if a.get("indexScore") is not None]
    rows.sort(key=lambda a: -a["indexScore"])
    print("== CODING AGENTS (AA index, 0-1; cost per coding-agent task) ==")
    print(f"  {'index':>5}  {'Agent':28} {'Model':40} {'$/task':>7}")
    for a in rows:
        flags = (" [router]" if a.get("isRouter") else "") + (" [unavailable]" if a.get("isUnavailable") else "")
        cost = numeric(a, "mean.costUsd")
        print(f"  {a['indexScore']:.3f}  {a['agentName']:28} {a['display']['model']:40} {fnum(cost,2):>7}{flags}")

def cmd_media(cat):
    image = cat in ("textToImage", "imageEditing")
    media = load("media_image" if image else "media_video")["media"]
    items = media.get(cat)
    if not items:
        print("Categories: textToImage, imageEditing, textToVideo, imageToVideo, videoEditing")
        sys.exit(2)
    unit = "$/1k images" if image else "$/min of video"
    print(f"== media.{cat} ({len(items)} models, top 20 by Elo; ± = 95% CI; price in {unit}) ==")
    for m in sorted(items, key=lambda x: -(x.get("elo") or 0))[:20]:
        print(f"  {fnum(m.get('elo')):>7} ±{fnum(m.get('ciDelta'),0):>3}  {m['name'][:48]:48} "
              f"{(m.get('creator') or {}).get('name',''):16} {fnum(m.get('price'),2):>8}")

# category -> (source list, name, score, creator, higher_is_better, score label)
SPEECH = {
    "tts": ("ttsHostModels", lambda x: x["model"]["name"], lambda x: x["model"].get("qualityElo"),
            lambda x: x["model"]["creator"]["name"], True, "quality Elo"),
    "ttsControlledVoice": ("ttsControlledVoiceHostModels", lambda x: x["model"]["name"],
            lambda x: x["model"].get("qualityElo"), lambda x: x["model"]["creator"]["name"], True, "quality Elo"),
    "sttNonStreaming": ("sttModels", lambda x: x["name"],
            lambda x: (x.get("representativeHostModel") or {}).get("aaWerIndex"),
            lambda x: x["creator"]["name"], False, "WER index, lower is better"),
    "sttStreaming": ("sttStreamingHostModels", lambda x: x["displayName"], lambda x: x.get("aaWerStreamingIndex"),
            lambda x: x["host"]["name"], False, "streaming WER index, lower is better"),
    "sts": ("stsArenaResults", lambda x: x["name"], lambda x: x.get("elo"),
            lambda x: x.get("creatorName", ""), True, "arena Elo"),
}

def cmd_speech(cat):
    speech = load("speech")["speech"]
    if cat not in SPEECH:
        print("Categories:", ", ".join(SPEECH)); sys.exit(2)
    key, name, score, who, desc, label = SPEECH[cat]
    # TTS lists one row per host; the representative row is the model's canonical entry.
    items = [x for x in speech.get(key, []) if x.get("isRepresentative", True) and score(x) is not None]
    if not items:
        print(f"ERROR: No scored entries in speech.{key}. Check the dataset schema.")
        sys.exit(1)
    items.sort(key=score, reverse=desc)
    ci = cat.startswith("tts")
    print(f"== speech.{cat} ({len(items)} scored models, top 20 by {label}"
          + ("; [95% CI]" if ci else "") + ") ==")
    for x in items[:20]:
        line = f"  {score(x):>8.4g}  {name(x)[:48]:48} {who(x)}"
        mdl = x.get("model") or {}
        lo, hi = mdl.get("qualityEloCi95Lower"), mdl.get("qualityEloCi95Upper")
        if ci and lo is not None and hi is not None:
            line += f"  [{lo:.0f}-{hi:.0f}]"
        print(line)

def cmd_benchmarks():
    models = merged_models()
    # Coverage among current models (active, with an Intelligence Index) separates live
    # benchmarks from legacy ones that only older models carry.
    cur = [m for m in models if not m.get("deprecated") and m.get("intelligenceIndex") is not None]
    print(f"{'Benchmark':34} {'Filled':>6} {'All':>5} {'Current':>8}")
    print("-" * 56)
    for c in BENCH_COLS:
        filled = sum(1 for m in models if m.get(c) is not None)
        now = sum(1 for m in cur if m.get(c) is not None)
        print(f"{c:34} {filled:>6} {filled/len(models)*100:>4.0f}% {now/max(len(cur),1)*100:>7.0f}%")
    print(f"\nCurrent = {len(cur)} active variants with an Intelligence Index. "
          "Low coverage can indicate a new, specialized or retired benchmark.")

def cmd_changelog():
    master = load("master")
    for c in master["changelog"]:
        print(f"  {c.get('dateLa','')}  [{c.get('type','')}]  {c.get('title','')}")

def cmd_search(term):
    if not term:
        print("Usage: aa_query.py search <term>   (example: search grok)")
        sys.exit(2)
    models = load("models")["models"]
    hits = find(models, term)
    if not hits:
        print("Not found:", term)
    for m in hits:
        print(f"  {m['slug']:36} {m['name']:60} II={fnum(m.get('intelligenceIndex'))} dep={m.get('deprecated')}")

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__); return
    cmd, args = sys.argv[1], sys.argv[2:]
    if "--help" in args or "-h" in args:   # flags only, so 'search help' still searches
        print(__doc__); return
    fn = {"stats": cmd_stats, "benchmarks": cmd_benchmarks, "changelog": cmd_changelog,
          "agents": cmd_agents, "models": cmd_models, "model": cmd_model, "fp": cmd_fp, "pareto": cmd_pareto,
          "providers": cmd_providers, "media": cmd_media, "speech": cmd_speech,
          "search": cmd_search, "compare": cmd_compare, "cyber": cmd_cyber, "decision": cmd_decision}.get(cmd)
    if not fn:
        print("Commands: stats models model compare fp pareto providers agents media speech benchmarks changelog "
              "search cyber decision")
        sys.exit(2)
    if cmd in ("model", "search"):
        fn(" ".join(args))              # allow multi-word terms: search gpt 5
    elif cmd in ("media", "speech"):
        fn(args[0] if args else "")
    elif cmd in ("stats", "benchmarks", "changelog", "agents", "cyber", "decision"):
        fn()
    else:
        fn(args)

if __name__ == "__main__":
    main()
