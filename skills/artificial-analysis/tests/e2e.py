"""Live end-to-end test: fetch into a fresh cache, then run the documented queries.

Run from the skill directory with the venv interpreter (fetching needs cryptography):
  .venv/bin/python tests/e2e.py            (Windows: .venv/Scripts/python.exe tests/e2e.py)

A fresh cache matters: the shared ~/.cache/aa-data can hide schema breakage, because files
written by an older or newer fetcher look valid to the query tool. Exits 1 on any failure.
"""
import json, os, shlex, subprocess, sys, tempfile

SKILL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
failures = []


def run(args, env):
    p = subprocess.run([sys.executable] + args, cwd=SKILL, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def check(ok, msg):
    print(("ok:   " if ok else "FAIL: ") + msg)
    if not ok:
        failures.append(msg)


def documented_queries():
    for path in ("SKILL.md", "references/queries.md"):
        with open(os.path.join(SKILL, path), encoding="utf-8") as guide:
            for line in guide:
                if line.strip().startswith("python3 scripts/aa_query.py "):
                    yield shlex.split(line, comments=True)[1:]


with tempfile.TemporaryDirectory() as cache:
    env = dict(os.environ, AA_CACHE_DIR=cache, PYTHONIOENCODING="utf-8")
    rc, out = run(["scripts/aa_fetch.py", "all"], env)
    check(rc == 0, "fetch into a fresh cache exits 0" + ("" if rc == 0 else f"\n{out[-1500:]}"))

    rc, out = run(["scripts/aa_query.py", "stats"], env)
    check(rc == 0 and "WARNING" not in out and "unknown" not in out, "stats reports a complete scan")

    # Schema canaries: these broke silently when AA renamed fields in November 2026.
    def load(name):
        with open(os.path.join(cache, f"{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    try:
        sys.path.insert(0, os.path.join(SKILL, "scripts"))
        import aa_query
        aa_query.CACHE = cache
        models = [m for m in aa_query.merged_models() if not m.get("deprecated") and m.get("intelligenceIndex")]
        for field in aa_query.SCORE_COLUMNS:
            scores = [m[field] for m in models if aa_query.numeric(m, field) is not None]
            check(bool(models) and len(scores) >= 0.9 * len(models) and all(0 <= v <= 1 for v in scores),
                  f"{field} fractions present for {len(scores)}/{len(models)} indexed variants")
        fast = sum(1 for m in models if (m.get("timescaleData") or {}).get("medianOutputSpeed"))
        check(models and fast / len(models) > 0.5, f"output speed present for {fast}/{len(models)} current models")
        prov = load("providers")
        check(len(prov) > 100, f"providers.json has {len(prov)} endpoints")
    except (OSError, ValueError, KeyError) as e:
        check(False, f"cache files readable ({e})")

    queries = list(documented_queries())
    check({"models", "compare", "providers", "speech", "media", "agents"} <= {q[1] for q in queries},
          "both guides contain runnable examples")
    for args in queries:
        rc, out = run(args, env)
        no_data = ("Traceback", "WARNING:", "Not found:", "No endpoints match:", "No active models match:",
                   "Categories:", "(0 scored models", "0 endpoints (shown: 0)")
        headers = {"models": 3, "providers": 4, "compare": 3, "agents": 2, "speech": 1,
                   "media": 1, "decision": 1, "cyber": 1, "fp": 3, "pareto": 4}
        bad = (rc != 0 or any(msg in out for msg in no_data)
               or len(out.strip().splitlines()) <= headers.get(args[1], 0))
        check(not bad, "aa_query.py " + " ".join(args[1:]) + (f"\n{out[-800:]}" if bad else ""))

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
