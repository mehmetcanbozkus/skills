#!/usr/bin/env python3
"""Artificial Analysis cache query tool.

Usage:
  aa_query.py stats | benchmarks | changelog | search <term>
  aa_query.py models [--top N] [--sort <field>] [--asc] [--min-ii X] [--open-weights] [--all]
  aa_query.py model <slug-fragment>
  aa_query.py fp [--tier top|mid|budget|all] [--top N]
  aa_query.py providers [--model <slug-fragment>] [--top N]

  --sort accepts dotted paths: --sort timescaleData.medianOutputSpeed
  --asc sorts ascending (required for lowest price or latency)
  aa_query.py agents | media <category> | speech <category>
"""
import os, sys, json

CACHE = os.path.expanduser("~/.cache/aa-data")

def load(name, required=True):
    p = f"{CACHE}/{name}.json"
    if not os.path.exists(p):
        if required:
            print(f"{name}.json is missing. First run: aa_fetch.py all"); sys.exit(1)
        return None
    with open(p) as handle:
        return json.load(handle)

def fnum(v, d=1, scale=1.0):
    if v is None: return "-"
    return f"{v*scale:.{d}f}"

def pct_scales(models, cols):
    """Infer a scale per column: values <=1.5 are treated as fractions (x100);
    otherwise, values are treated as percentages (x1). Inferring the scale
    for individual values would produce inconsistent results within a column."""
    out = {}
    for c in cols:
        vals = [v for v in (m.get(c) for m in models) if isinstance(v, (int, float))]
        out[c] = 100.0 if vals and max(vals) <= 1.5 else 1.0
    return out

def merged_models():
    base = load("models")["models"]
    detail = load("models_detail", required=False)
    if detail is None:
        print("WARNING: models_detail.json is missing; breakdown fields (math500, mmluPro, "
              "briefcaseElo, opennessIndex...) are unavailable. Run: aa_fetch.py all",
              file=sys.stderr)
    dmap = {m["slug"]: m for m in detail["models"]} if detail else {}
    out = []
    for m in base:
        d = dmap.get(m["slug"], {})
        merged = dict(m)
        for k, v in d.items():
            merged.setdefault(k, v)
        out.append(merged)
    return out

SORTABLE_HINT = ("intelligenceIndex, hle, gpqa, scicode, aime25, livecodebench, terminalBench40, "
    "tauBanking, gdpvalNormalized, price1mBlended0To3To1, timescaleData.medianOutputSpeed, "
    "timescaleData.medianTimeToFirstChunk, intelligenceIndexCostPerTask.cost.total (dotted paths supported)")

def cmd_stats():
    meta = load("_meta", required=False) or {}
    last = meta.get("last_successful_full_run")
    if meta.get("last_errors"):
        print(f"WARNING: {meta['last_errors']} pages failed during the last fetch; cache may be incomplete or stale.")
    if last:
        import datetime
        try:
            age = (datetime.datetime.now() - datetime.datetime.strptime(last, "%Y-%m-%d %H:%M")).days
            warn = "  <- STALE; run 'aa_fetch.py all'" if age >= 7 else ""
            print(f"Last successful full scan: {last} ({age} days ago){warn}")
        except ValueError:
            print(f"Last successful full scan: {last}")
    else:
        print("Last successful full scan is unknown (run aa_fetch.py all to verify)")
    models = load("models")["models"]
    active = [m for m in models if not m.get("deprecated")]
    print(f"LLM models: {len(models)} (active: {len(active)})")
    for name in ["models_detail", "master", "providers", "providers_lite", "providers_index",
                 "trends", "image_timeseries", "video_timeseries", "tts_timeseries"]:
        p = f"{CACHE}/{name}.json"
        if os.path.exists(p):
            with open(p) as handle:
                obj = json.load(handle)
            if isinstance(obj, dict):
                # Time series are keyed by model UUID; summarize instead of dumping the data.
                if name.endswith("_timeseries"):
                    pts = sum(len(v) for v in obj.values() if isinstance(v, list))
                    print(f"{name}: {len(obj)} models, {pts} data points")
                    continue
                inner = {k: (f"{len(v)} records" if isinstance(v, list) else f"{len(v)} categories")
                         for k, v in list(obj.items())[:8] if isinstance(v, (list, dict))}
                print(f"{name}: dict {inner}")
            else:
                print(f"{name}: list[{len(obj)}]")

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
        return cast(raw)
    except ValueError:
        print(f"ERROR: {flag} requires a numeric value; received '{raw}'."); sys.exit(2)

BENCH_COLS = ["intelligenceIndex","hle","gpqa","scicode","aime25","livecodebench","terminalBench40",
    "terminalBench21","tau2","tauBanking","gdpval","gdpvalNormalized","gdpPdfAllPass","critpt","lcr",
    "omniscience","mmmuPro","ifbench","analystAgent","automationBenchPartialScore","harveyLab","mlcrOverall",
    "apexAgents","itBenchSre"]

SHOWN_COLS = {"intelligenceIndex", "hle", "gpqa", "scicode", "terminalBench40", "tauBanking",
              "price1mInputTokens", "price1mOutputTokens", "timescaleData.medianOutputSpeed"}

def cmd_models(argv):
    models = merged_models()
    top, sort, minii, ow, asc = 20, "intelligenceIndex", 0, False, False
    args = argv[:]
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--top": top = argnum(args, i, a, int); i += 1
        elif a == "--sort": sort = argval(args, i, a); i += 1
        elif a == "--min-ii": minii = argnum(args, i, a, float); i += 1
        elif a == "--open-weights": ow = True
        elif a == "--asc": asc = True
        elif a == "--all": top = 10**9
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --top --sort --min-ii --open-weights --asc --all")
            sys.exit(2)
        i += 1
    rows = [m for m in models if not m.get("deprecated") and (m.get("intelligenceIndex") or 0) >= minii]
    if ow: rows = [m for m in rows if m.get("isOpenWeights")]
    # Sort numeric values; missing values go last in either direction.
    if not rows:
        print(f"No models match the filters (--min-ii {minii}" + (", --open-weights" if ow else "") + ").")
        return
    present = [m for m in rows if numeric(m, sort) is not None]
    missing = [m for m in rows if numeric(m, sort) is None]
    if not present:
        print(f"ERROR: '{sort}' is not numeric for any model in this selection.\n"
              f"      Sortable fields: {SORTABLE_HINT}")
        sys.exit(2)
    present.sort(key=lambda m: numeric(m, sort), reverse=not asc)
    rows = (present + missing)[:top]
    extra = None if sort in SHOWN_COLS else sort.split(".")[-1][:9]
    sc = pct_scales(models, ["hle", "gpqa", "scicode", "terminalBench40", "tauBanking"])
    ts = lambda m: (m.get("timescaleData") or {})
    head = (f"{'#':>2} {'Model':44} {'II':>4} {'HLE':>5} {'GPQA':>5} {'SciC':>5} {'TB4':>5} "
            f"{'τ2b':>5} {'$in':>5} {'$out':>5} {'t/s':>5} {'OW':>2}")
    if extra: head += f" {extra:>10}"
    print(f"sort: {sort} ({'ascending' if asc else 'descending'}), available for {len(present)} models")
    print(head)
    print("-" * (108 + (11 if extra else 0)))
    for i, m in enumerate(rows, 1):
        line = (f"{i:>2} {m['name'][:44]:44} {fnum(m.get('intelligenceIndex')):>4} "
              f"{fnum(m.get('hle'),1,sc['hle']):>5} {fnum(m.get('gpqa'),1,sc['gpqa']):>5} "
              f"{fnum(m.get('scicode'),1,sc['scicode']):>5} "
              f"{fnum(m.get('terminalBench40'),1,sc['terminalBench40']):>5} "
              f"{fnum(m.get('tauBanking'),1,sc['tauBanking']):>5} "
              f"{fnum(m.get('price1mInputTokens'),2):>5} {fnum(m.get('price1mOutputTokens'),2):>5} "
              f"{fnum(ts(m).get('medianOutputSpeed'),0):>5} {'Y' if m.get('isOpenWeights') else '':>2}")
        if extra:
            v = numeric(m, sort)
            line += f" {(f'{v:.3f}' if v is not None else '-'):>10}"
        print(line)

def cmd_model(term):
    if not term:
        print("Usage: aa_query.py model <slug-fragment>   (example: model fable-5-1)")
        sys.exit(2)
    models = merged_models()
    hits = [m for m in models if term.lower() in m["slug"].lower() or term.lower() in m["name"].lower()]
    if not hits:
        print("Not found:", term); return
    for m in hits[:3]:
        print(f"== {m['name']}  (slug: {m['slug']}) ==")
        for k in sorted(m.keys()):
            v = m[k]
            s = json.dumps(v) if not isinstance(v, (int, float, str, bool)) or isinstance(v, dict) else str(v)
            if isinstance(v, dict): s = json.dumps(v)
            print(f"  {k:42} = {s}")
        print()

def cmd_fp(argv):
    tier, top = "all", 20
    ranges = {"top": (40, 999), "mid": (25, 40), "budget": (0, 25), "all": (0, 999)}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--tier":
            tier = argval(argv, i, a); i += 1
            if tier not in ranges:
                print(f"ERROR: invalid --tier '{tier}'. Valid values: {', '.join(ranges)}"); sys.exit(2)
        elif a == "--top": top = argnum(argv, i, a, int); i += 1
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --tier --top"); sys.exit(2)
        i += 1
    models = [m for m in merged_models() if not m.get("deprecated")]
    lo, hi = ranges[tier]
    rows = []
    for m in models:
        ii = m.get("intelligenceIndex"); b = m.get("price1mBlended0To3To1")
        if ii and b and b > 0 and lo <= ii < hi:
            cost = numeric(m, "intelligenceIndexCostPerTask.cost.total")
            sp = (m.get("timescaleData") or {}).get("medianOutputSpeed")
            rows.append((m["name"], ii, b, ii/b, cost, sp, m.get("isOpenWeights")))
    rows.sort(key=lambda r: -r[3])
    print(f"== Price/performance ({tier}: II {lo}-{hi}) — ranked by II/$ ==")
    print(f"{'Model':46} {'II':>4} {'$':>6} {'II/$':>6} {'$/task':>9} {'t/s':>5} {'OW':>2}")
    print("-" * 88)
    for name, ii, b, val, cost, sp, ow in rows[:top]:
        print(f"{name[:46]:46} {fnum(ii):>4} {fnum(b,2):>6} {fnum(val):>6} "
              f"{fnum(cost,4):>9} {fnum(sp,0) if sp else '-':>5} {'Y' if ow else '':>2}")

def accuracy_map():
    """Endpoint accuracy is stored in master.json -> hostModels rather than providers.json.
    The observed dataset covers the gpt-oss-120b reference model on 16 hosts.
    Both files use the same endpoint slug, e.g. 'cerebras_gpt-oss-120b'."""
    master = load("master", required=False)
    if not master: return {}
    return {h["slug"]: h["endpointAccuracy"] for h in master.get("hostModels", [])
            if h.get("endpointAccuracy")}

def cmd_providers(argv):
    prov = load("providers")
    model, top = None, 30
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--model": model = argval(argv, i, a).lower(); i += 1
        elif a == "--top": top = argnum(argv, i, a, int); i += 1
        else:
            print(f"ERROR: unknown option '{a}'. Valid options: --model --top"); sys.exit(2)
        i += 1
    acc = accuracy_map()
    rows = prov if model is None else [p for p in prov if model in (p.get("modelSlug") or "").lower()]
    if not rows:
        print(f"'{model}' matches no endpoints. Find a model slug with: aa_query.py search {model}")
        return
    rows = sorted(rows, key=lambda p: -((p.get("timescaleData") or {}).get("medianOutputSpeed") or 0))
    print(f"{'Provider+Model':56} {'$in':>6} {'$out':>6} {'t/s':>5} {'acc':>6} {'meaning':>10}")
    print("-" * 100)
    shown_acc = 0
    for p in rows[:top]:
        ts = p.get("timescaleData") or {}
        ea = acc.get(p.get("slug")) or p.get("endpointAccuracy") or {}
        if ea: shown_acc += 1
        print(f"{p['shortName'][:56]:56} {fnum(p.get('price1mInputTokens'),2):>6} "
              f"{fnum(p.get('price1mOutputTokens'),2):>6} {fnum(ts.get('medianOutputSpeed'),0):>5} "
              f"{(fnum(ea.get('compositeRelativeToReference'),1) if ea else '-'):>6} "
              f"{(ea.get('significance') or '-')[:10]:>10}")
    print(f"\n{len(rows)} endpoints (shown: {min(top, len(rows))}).")
    if not shown_acc:
        print("acc: AA measures endpoint accuracy only for the gpt-oss-120b reference model "
              "(16 hosts). View these endpoints with: aa_query.py providers --model gpt-oss-120b")
    else:
        print("acc = compositeRelativeToReference (reference: self-hosted SGLang = 100). "
              "'matches' = no statistically significant difference from the reference.")

def cmd_agents():
    master = load("master")
    rows = []
    for a in master["codingAgents"]:
        idx = sum(e["mean"]["reward"] * e["weight"] for e in a["evals"] if e.get("mean"))
        rows.append((idx, a["agentName"], a["display"]["model"]))
    rows.sort(reverse=True)
    print("== CODING AGENTS (weighted mean reward) ==")
    for idx, agent, model in rows:
        print(f"  {idx:.3f}  {agent:28} {model}")

def cmd_media(cat):
    master = load("master")
    items = master["media"].get(cat)
    if not items:
        print("Categories:", ", ".join(master["media"].keys())); return
    print(f"== media.{cat} ({len(items)} models, top 20 by Elo) ==")
    for m in sorted(items, key=lambda x: -(x.get("elo") or 0))[:20]:
        ci = m.get("lower95ci"); cc = m.get("upper95ci")
        print(f"  {m.get('elo','-'):>8}  {m['name'][:48]:48} [{fnum(ci)}–{fnum(cc)}] {m.get('creator',{}).get('name','')}")

def cmd_speech(cat):
    master = load("master")
    items = master["speech"].get(cat)
    if not items:
        print("Categories:", ", ".join(master["speech"].keys())); return
    print(f"== speech.{cat} ({len(items)} models, top 20) ==")
    for m in sorted(items, key=lambda x: -(x.get("elo") or 0))[:20]:
        print(f"  {m.get('elo','-'):>8}  {m['name'][:48]:48} {m.get('creatorName','')}")

def cmd_benchmarks():
    models = load("models")["models"]
    n = len(models)
    print(f"{'Benchmark':34} {'Filled':>6} {'Coverage':>6}")
    print("-" * 50)
    for c in BENCH_COLS:
        filled = sum(1 for m in models if m.get(c) is not None)
        print(f"{c:34} {filled:>6} {filled/n*100:>5.0f}%")

def cmd_changelog():
    master = load("master")
    for c in master["changelog"]:
        print(f"  {c.get('dateLa','')}  [{c.get('type','')}]  {c.get('title','')}")

def cmd_search(term):
    if not term:
        print("Usage: aa_query.py search <term>   (example: search grok)")
        sys.exit(2)
    models = load("models")["models"]
    t = term.lower()
    for m in models:
        if t in m["slug"].lower() or t in m["name"].lower():
            print(f"  {m['slug']:36} {m['name']:60} II={fnum(m.get('intelligenceIndex'))} dep={m.get('deprecated')}")

def main():
    if len(sys.argv) < 2:
        print(__doc__); return
    cmd, args = sys.argv[1], sys.argv[2:]
    fn = {"stats": cmd_stats, "benchmarks": cmd_benchmarks, "changelog": cmd_changelog,
          "agents": cmd_agents, "models": cmd_models, "model": cmd_model, "fp": cmd_fp,
          "providers": cmd_providers, "media": cmd_media, "speech": cmd_speech,
          "search": cmd_search}.get(cmd)
    if not fn:
        print("Commands: stats models model fp providers agents media speech benchmarks changelog search")
        return
    if cmd in ("media", "speech", "model", "search"):
        fn(args[0] if args else "")
    elif cmd in ("stats", "benchmarks", "changelog", "agents"):
        fn()
    else:
        fn(args)

if __name__ == "__main__":
    main()
