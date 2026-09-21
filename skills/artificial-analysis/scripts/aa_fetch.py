#!/usr/bin/env python3
"""Artificial Analysis manifest fetcher/downloader.

Usage:
  aa_fetch.py all              # download, decrypt, and cache all known sections
  aa_fetch.py /models /trends  # selected pages
  aa_fetch.py list             # cache status
"""
import re, sys, os, json, hashlib, gzip, time, urllib.request, urllib.error
import fcntl, tempfile

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    print("cryptography is not installed. From the skill directory:\n  python3 -m venv .venv\n"
          "  .venv/bin/python -m pip install cryptography\n"
          "Then run this script with .venv/bin/python.", file=sys.stderr)
    sys.exit(1)

BASE = "https://artificialanalysis.ai"
CACHE = os.path.expanduser("~/.cache/aa-data")
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36"}

# Known pages containing datasets
# Page-to-dataset mapping (verified in September 2026):
#   /                    -> master, providers_lite
#   /models              -> models, providers
#   /trends              -> trends (NOT a time series: a compact model list with 23 fields)
#   /evaluations/*       -> models_detail  (either page is sufficient; both are kept for redundancy)
#   /image/models        -> image_timeseries
#   /video/models        -> video_timeseries
#   /text-to-speech/models -> tts_timeseries
# NOTE: /models/<slug> returns the SAME manifests as /models; no extra fetch is needed.
KNOWN_PAGES = [
    "/", "/models", "/trends",
    "/evaluations/artificial-analysis-intelligence-index",
    "/evaluations/omniscience",
    "/image/models", "/video/models", "/text-to-speech/models",
]
EXPECTED_DATASETS = {
    "/": {"master", "providers_lite"},
    "/models": {"models", "providers"},
    "/trends": {"trends", "providers_index"},
    "/evaluations/artificial-analysis-intelligence-index": {"models_detail"},
    "/evaluations/omniscience": {"models_detail"},
    "/image/models": {"image_timeseries"},
    "/video/models": {"video_timeseries"},
    "/text-to-speech/models": {"tts_timeseries"},
}
# Excluded: /image/leaderboard/*, /*/arena, /agents, /providers/*, /microevals ...
# These pages load data client-side and had no manifests in September 2026.

PAT_ESC = re.compile(r'\\"manifest\\":\{\\"path\\":\\"([^\\"]+)\\",\\"key\\":\\"([a-f0-9]+)\\"')
PAT_RAW = re.compile(r'"manifest":\{"path":"([^"]+)","key":"([a-f0-9]+)"')


def fetch(url, binary=False, tries=3):
    """Retry transient network failures so datasets are not silently skipped."""
    last = None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            data = urllib.request.urlopen(req, timeout=40).read()
            return data if binary else data.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404: raise           # Do not retry a 404.
            last = e
        except Exception as e:
            last = e
        if n + 1 < tries: time.sleep(1.5 * (n + 1))
    raise last


def decrypt(raw, key):
    kb = bytes.fromhex(key)
    iv = hashlib.sha256(kb).digest()[:12]
    plain = AESGCM(kb).decrypt(iv, raw, None)
    return json.loads(gzip.decompress(plain))


def classify(obj, page=""):
    """Identify the dataset alias from its structure. The page path distinguishes
    datasets with identical structures, such as image and video time series."""
    if isinstance(obj, dict) and "codingAgents" in obj:
        return "master"
    if isinstance(obj, dict) and "models" in obj and isinstance(obj["models"], list) and obj["models"]:
        m0 = obj["models"][0]
        if "briefcaseElo" in m0 or "math500" in m0:
            return "models_detail"
        if "intelligenceIndex" in m0:
            return "models" if "capabilities" in m0 or "hle" in m0 else "trends"
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        k = obj[0]
        # AA publishes THREE endpoint datasets with 966 records on the same page.
        # Use distinguishing fields so hash order cannot cause one set to overwrite another.
        if "host" in k and "price1mInputTokens" in k and "timescaleData" in k:
            # Full version: includes variance, performanceByPromptType, and contextWindowTokens.
            if "performanceByPromptType" in k and "outputSpeedVariance" in k:
                return "providers"
            return "providers_lite"      # Same 966 records, with six fewer fields.
        if "host" in k and "modelSlug" in k and "price1mInputTokens" not in k:
            return "providers_index"     # Name/slug index only.
    if isinstance(obj, dict) and obj:
        v = next(iter(obj.values()))
        if isinstance(v, list) and v and isinstance(v[0], dict):
            if "medianGenerationTimeSeconds" in v[0]:
                # /image/models and /video/models return the SAME structure; only the
                # page path distinguishes them. Default to images when the page is unknown.
                return "video_timeseries" if page.startswith("/video") else "image_timeseries"
            if "medianCharactersPerSecond" in v[0]:
                return "tts_timeseries"
    return None


META = f"{CACHE}/_meta.json"


def load_meta():
    try:
        with open(META) as handle:
            return json.load(handle)
    except Exception:
        return {"datasets": {}, "last_run": None}


def save_meta(m):
    write_json(META, m)


def atomic_write(path, data):
    """Readers see either the previous file or the complete replacement."""
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(path), prefix=".aa-",
                                         suffix=".tmp", delete=False) as handle:
            tmp = handle.name
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None and os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path, obj):
    atomic_write(path, json.dumps(obj, ensure_ascii=False).encode("utf-8"))


def now():
    return time.strftime("%Y-%m-%d %H:%M", time.localtime())


def save(obj, alias, hname):
    os.makedirs(CACHE, exist_ok=True)
    write_json(f"{CACHE}/{hname}.json", obj)
    if alias:
        write_json(f"{CACHE}/{alias}.json", obj)


def process_page(page, meta):
    """Return (new_manifest_count, observed_hashes, had_error)."""
    url = BASE + page
    seen = set()
    try:
        html = fetch(url)
    except Exception as e:
        print(f"{page}: FETCH ERROR {str(e)[:80]}")
        return 0, seen, True
    manifests = set(PAT_ESC.findall(html)) | set(PAT_RAW.findall(html))
    if not manifests:
        # Every KNOWN_PAGES entry was verified to contain manifests; an empty response
        # may mean the site changed or the request failed, so treat it as an error.
        print(f"{page}: NO MANIFEST (unexpected; the page may have changed)")
        return 0, seen, True
    n, err = 0, False
    found = set()
    for path, key in sorted(manifests):
        hname = os.path.basename(path).replace(".txt", "")
        seen.add(hname)
        jf = f"{CACHE}/{hname}.json"
        try:
            cached = False
            if os.path.exists(jf):
                try:
                    with open(jf) as handle:
                        obj = json.load(handle)
                    cached = True
                except (OSError, ValueError) as e:
                    print(f"  ! {path} could not read cache ({str(e)[:50]}); downloading again")
            if not cached:
                raw = fetch(BASE + path, binary=True)
                obj = decrypt(raw, key)
            alias = classify(obj, page)
            if alias is None:
                raise ValueError("Unrecognized data schema; alias was not updated")
            if cached:
                write_json(f"{CACHE}/{alias}.json", obj)
            else:
                atomic_write(f"{CACHE}/{hname}.txt", raw)
                save(obj, alias, hname)
                n += 1
            sz = os.path.getsize(jf) // 1024
            meta["datasets"][alias] = {"hash": hname, "page": page,
                                       "fetched_at": time.strftime("%Y-%m-%d %H:%M",
                                           time.localtime(os.path.getmtime(jf))),
                                       "verified_at": now(), "kb": sz}
            found.add(alias)
            status = "cached" if cached else "decrypted OK"
            print(f"  = {path} ({status}, {sz} KB) -> {alias}.json")
        except Exception as e:
            print(f"  ! {path} ERROR: {str(e)[:80]}")
            err = True
    missing = EXPECTED_DATASETS.get(page, set()) - found
    if missing:
        print(f"{page}: MISSING DATASET: {', '.join(sorted(missing))}")
        err = True
    return n, seen, err


HASH_RE = re.compile(r"^[0-9a-f]{16}\.(json|txt)$")


def prune(keep):
    """Remove raw cache files no longer referenced by any manifest.
    This prevents obsolete hash files from accumulating indefinitely."""
    removed, freed = 0, 0
    for f in sorted(os.listdir(CACHE)):
        if not HASH_RE.match(f) or f.split(".")[0] in keep:
            continue
        fp = f"{CACHE}/{f}"
        freed += os.path.getsize(fp)
        os.remove(fp)
        removed += 1
    return removed, freed


def run():
    os.makedirs(CACHE, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "list":
        if not os.path.exists(CACHE):
            print("Cache is empty. Run 'all' to download data."); return
        meta = load_meta()
        ds = meta.get("datasets", {})
        print(f"Last attempt: {meta.get('last_run') or 'unknown'}\n")
        print(f"Last successful full scan: {meta.get('last_successful_full_run') or 'unknown'}")
        if meta.get("last_errors"):
            print(f"WARNING: {meta['last_errors']} pages failed during the last attempt.")
        for f in sorted(os.listdir(CACHE)):
            if f.endswith(".json") and not HASH_RE.match(f) and f != "_meta.json":
                sz = os.path.getsize(f"{CACHE}/{f}") // 1024
                info = ds.get(f[:-5], {})
                when = info.get("fetched_at", "?")
                print(f"  {f:24} {sz:>6} KB   fetched: {when}   {info.get('page','')}")
        raw = [f for f in os.listdir(CACHE) if HASH_RE.match(f)]
        print(f"\n  raw files: {len(raw)}  |  total: {sum(os.path.getsize(f'{CACHE}/{f}') for f in os.listdir(CACHE))//1024//1024} MB")
        return
    meta = load_meta()
    pages = KNOWN_PAGES if cmd == "all" else [p if p.startswith("/") else "/" + p for p in sys.argv[1:]]
    total, seen, errors = 0, set(), 0
    for pg in pages:
        n, s_, e = process_page(pg, meta)
        total += n; seen |= s_; errors += bool(e)
    meta["last_run"] = now()
    meta["last_errors"] = errors
    if cmd == "all" and errors == 0:
        meta["last_successful_full_run"] = meta["last_run"]
    save_meta(meta)
    msg = f"\nDone. {total} new manifests. Cache: {CACHE}"
    # Pruning is safe only after a COMPLETE, SUCCESSFUL scan; an incomplete scan
    # could otherwise remove a hash that is still in use.
    if cmd == "all" and errors == 0:
        rm, freed = prune(seen)
        if rm:
            msg += f"\nPruned {rm} obsolete raw files ({freed//1024//1024} MB)."
    elif errors:
        msg += f"\n{errors} pages failed; pruning skipped because the scan was incomplete."
    print(msg)
    return 1 if errors else 0


def main():
    os.makedirs(CACHE, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        return run()
    # Do not delete the lock file: all fetchers must coordinate on the same inode.
    with open(f"{CACHE}/.fetch.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("ERROR: Another aa_fetch process is updating this cache.", file=sys.stderr)
            return 1
        try:
            return run()
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


if __name__ == "__main__":
    sys.exit(main())
