"""Live end-to-end test: fetch into a fresh cache, then run every query documented in SKILL.md.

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
    """Every `python3 scripts/aa_query.py ...` line in SKILL.md, so the docs stay runnable."""
    with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as f:
        lines = [l.strip() for l in f if l.strip().startswith("python3 scripts/aa_query.py")]
    return [shlex.split(l, comments=True)[1:] for l in lines]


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
        models = [m for m in load("models")["models"] if not m.get("deprecated") and m.get("intelligenceIndex")]
        fast = sum(1 for m in models if (m.get("timescaleData") or {}).get("medianOutputSpeed"))
        check(models and fast / len(models) > 0.5, f"output speed present for {fast}/{len(models)} current models")
        prov = load("providers")
        check(len(prov) > 100, f"providers.json has {len(prov)} endpoints")
    except (OSError, ValueError, KeyError) as e:
        check(False, f"cache files readable ({e})")

    for args in documented_queries():
        rc, out = run(args, env)
        bad = rc != 0 or "Traceback" in out or not out.strip()
        check(not bad, "aa_query.py " + " ".join(args[1:]) + (f"\n{out[-800:]}" if bad else ""))

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
