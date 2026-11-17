#!/usr/bin/env python3
"""Artificial Analysis manifest fetcher/downloader.

Usage:
  aa_fetch.py all              # download, decrypt, and cache all known sections
  aa_fetch.py /models /trends  # selected pages
  aa_fetch.py list             # cache status
"""
import re, sys, os, json, hashlib, gzip, time, urllib.request, urllib.error
import tempfile

try:
    import fcntl
except ImportError:          # Windows
    fcntl = None
    import msvcrt

# Windows consoles and pipes may use a legacy code page (e.g. cp1254).
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:          # only fetching needs it; 'list' works without it
    AESGCM = None


def require_crypto():
    if AESGCM is not None:
        return True
    venv_py = ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
    print("cryptography is not installed. From the skill directory:\n"
          f"  python -m venv .venv\n  {venv_py} -m pip install cryptography\n"
          f"Then run this script with {venv_py}.", file=sys.stderr)
    return False

BASE = "https://artificialanalysis.ai"
# AA_CACHE_DIR isolates tests (a clean cache) from the shared user cache.
CACHE = os.environ.get("AA_CACHE_DIR") or os.path.expanduser("~/.cache/aa-data")
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36"}

# Known pages containing datasets
# Page-to-dataset mapping (verified in October 2026):
#   /                    -> master, media_image, media_video, speech, providers_tasks
#   /models              -> models, providers
#   /leaderboards/providers -> providers_board (all endpoints incl. price-only, feature flags)
#   /trends              -> trends (NOT a time series: a compact model list with 23 fields)
#   /evaluations/*       -> models_detail  (either page is sufficient; both are kept for redundancy)
#   /image/models        -> image_timeseries
#   /video/models        -> video_timeseries
#   /text-to-speech/models -> tts_timeseries
# NOTE: /models/<slug> returns the SAME manifests as /models; no extra fetch is needed.
KNOWN_PAGES = [
    "/", "/models", "/leaderboards/providers", "/trends",
    "/evaluations/artificial-analysis-intelligence-index",
    "/evaluations/omniscience",
    "/image/models", "/video/models", "/text-to-speech/models",
]
EXPECTED_DATASETS = {
    "/": {"master", "media_image", "media_video", "speech"},
    "/models": {"models", "providers"},
    "/leaderboards/providers": {"providers_board"},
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
    if isinstance(obj, dict) and "imageLeaderboards" in obj:
        return "media_image"
    if isinstance(obj, dict) and "videoLeaderboards" in obj:
        return "media_video"
    if isinstance(obj, dict) and isinstance(obj.get("speech"), dict):
        return "speech"
    if isinstance(obj, dict) and "models" in obj and isinstance(obj["models"], list) and obj["models"]:
        m0 = obj["models"][0]
        if "briefcaseElo" in m0 or "math500" in m0:
            return "models_detail"
        if "intelligenceIndex" in m0:
            return "models" if "capabilities" in m0 or "hle" in m0 else "trends"
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        k = obj[0]
        if "features" in k and "pricing" in k:
            return "providers_board"
        # AA publishes several endpoint datasets with the same records.
        # Use distinguishing fields so hash order cannot cause one set to overwrite another.
        # Nov 2026 schema: `headline` (outputSpeed, TTFT) and `workloads` (TTFT at
        # 1k/10k/100k input) replaced timescaleData/performanceByPromptType/variance.
        if "host" in k and "price1mInputTokens" in k and "headline" in k and "workloads" in k:
            return "providers"
        if "host" in k and "price1mInputTokens" in k and "timescaleData" in k:
            # Full version: includes variance, performanceByPromptType, and contextWindowTokens.
            if "performanceByPromptType" in k and "outputSpeedVariance" in k:
                return "providers"
            return "providers_lite"      # Same records, with six fewer fields.
        if "host" in k and "modelSlug" in k and "price1mInputTokens" not in k:
            if "intelligenceIndexTimePerTask" in k:
                return "providers_tasks"  # Index plus per-endpoint cost/time per task.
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


def normalize(obj, alias):
    """Since Nov 2026 the models and providers datasets carry speed/latency in
    `headline` instead of `timescaleData`. Rebuild timescaleData from headline so
    aa_query.py's speed/TTFC columns and --sort paths keep working."""
    recs = obj.get("models") if alias == "models" and isinstance(obj, dict) else (
        obj if alias == "providers" else None)
    for r in recs or []:
        h = r.get("headline") if isinstance(r, dict) else None
        if isinstance(h, dict) and not r.get("timescaleData"):
            r["timescaleData"] = {
                "medianOutputSpeed": h.get("outputSpeed"),
                "medianTimeToFirstChunk": h.get("timeToFirstToken"),
                "medianTimeToFirstAnswerToken": h.get("timeToFirstAnswerToken"),
            }
    return obj


META = f"{CACHE}/_meta.json"


def load_meta():
    try:
        with open(META, encoding="utf-8") as handle:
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
    """Return (new_or_changed_manifest_count, observed_hashes, had_error)."""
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
        tf = f"{CACHE}/{hname}.txt"
        try:
            # The manifest path is NOT a content hash: AA republishes new data under the
            # same /data/<name>.txt. Always download and compare bytes with the raw cache;
            # a file that merely exists may be weeks out of date.
            raw = fetch(BASE + path, binary=True)
            cached = False
            if os.path.exists(jf) and os.path.exists(tf):
                try:
                    with open(tf, "rb") as handle:
                        unchanged = handle.read() == raw
                    if unchanged:
                        with open(jf, encoding="utf-8") as handle:
                            obj = json.load(handle)
                        cached = True
                except (OSError, ValueError) as e:
                    print(f"  ! {path} could not read cache ({str(e)[:50]}); decrypting again")
            if not cached:
                obj = decrypt(raw, key)
            alias = classify(obj, page)
            if alias is None:
                raise ValueError("Unrecognized data schema; alias was not updated")
            obj = normalize(obj, alias)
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
            status = "unchanged" if cached else "updated, decrypted OK"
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


def page_arg(arg):
    """Normalize a page argument. Git Bash (MSYS) rewrites '/models' into a Windows
    path such as 'C:/Program Files/Git/models' before Python sees it; recover known
    pages from that form and explain the workaround for anything else."""
    a = arg.replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", a):
        for p in sorted(KNOWN_PAGES, key=len, reverse=True):
            if p != "/" and a.endswith(p):
                return p
        raise ValueError(f"'{arg}' looks like a path rewritten by Git Bash. Pass the page "
                         "without the leading slash (e.g. 'models' or 'evaluations/omniscience').")
    return a if a.startswith("/") else "/" + a


def run():
    os.makedirs(CACHE, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "list":
        # CACHE always exists here (created above), so check for data instead.
        if not any(f.endswith(".json") and f != "_meta.json" for f in os.listdir(CACHE)):
            print("Cache is empty. Run 'all' to download data."); return
        meta = load_meta()
        ds = meta.get("datasets", {})
        print(f"Last attempt: {meta.get('last_run') or 'unknown'}")
        print(f"Last successful full scan: {meta.get('last_successful_full_run') or 'unknown'}")
        if meta.get("last_errors"):
            print(f"WARNING: {meta['last_errors']} pages failed during the last attempt.")
        print()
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
    try:
        pages = KNOWN_PAGES if cmd == "all" else [page_arg(a) for a in sys.argv[1:]]
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    total, seen, errors = 0, set(), 0
    for pg in pages:
        n, s_, e = process_page(pg, meta)
        total += n; seen |= s_; errors += bool(e)
    meta["last_run"] = now()
    meta["last_errors"] = errors
    if cmd == "all" and errors == 0:
        meta["last_successful_full_run"] = meta["last_run"]
    save_meta(meta)
    msg = (f"\nDone. {total} new or changed manifests. Cache: {CACHE}\n"
           f"Last successful full scan: {meta.get('last_successful_full_run') or 'unknown'}")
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


def try_lock(handle):
    """Non-blocking exclusive lock; returns False if another process holds it."""
    try:
        if fcntl:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return True
    except OSError:
        return False


def unlock(handle):
    if fcntl:
        fcntl.flock(handle, fcntl.LOCK_UN)
    else:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__); return 0
    os.makedirs(CACHE, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        return run()
    if not require_crypto():
        return 1
    # Do not delete the lock file: all fetchers must coordinate on the same file.
    with open(f"{CACHE}/.fetch.lock", "a+") as lock:
        if not try_lock(lock):
            # Concurrent agents want the same refresh; wait, then rerun (unchanged files are only re-downloaded, not decrypted).
            print("Another aa_fetch process is updating this cache; waiting...", file=sys.stderr)
            while not try_lock(lock):
                time.sleep(1)
        try:
            return run()
        finally:
            unlock(lock)


if __name__ == "__main__":
    sys.exit(main())
