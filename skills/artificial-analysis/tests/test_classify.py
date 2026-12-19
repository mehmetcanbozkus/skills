"""Run: python3 tests/test_classify.py (offline)."""
import os, sys
import io, tempfile
from contextlib import redirect_stdout
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import aa_fetch as fetch
from aa_fetch import classify, normalize

# Nov 2026: speed moved to `headline`; normalize() rebuilds timescaleData for aa_query.py.
rec = {"headline": {"outputSpeed": 100, "timeToFirstToken": 2.5, "timeToFirstAnswerToken": 25}}
ts = normalize({"models": [dict(rec)]}, "models")["models"][0]["timescaleData"]
assert ts["medianOutputSpeed"] == 100 and ts["medianTimeToFirstChunk"] == 2.5
assert ts["medianTimeToFirstAnswerToken"] == 25
assert normalize([dict(rec)], "providers")[0]["timescaleData"]["medianOutputSpeed"] == 100
print("ok: normalize")

ep = {"host": {}, "modelSlug": "m", "id": 1, "name": "n", "shortName": "s", "slug": "x"}
cases = [
    ({"models": [{"intelligenceIndex": None, "capabilities": {}, "briefcaseElo": 1000}]}, "/models", "models"),
    ({"models": [{"intelligenceIndex": None}]}, "/trends", "trends"),
    ({"models": [{"intelligenceIndex": 50, "codingScore": 12}]}, "/models/recommend", None),
    ({"codingAgents": [], "models": []}, "/", "master"),
    ({"media": {}, "imageLeaderboards": {}}, "/", "media_image"),
    ({"media": {}, "videoLeaderboards": {}}, "/", "media_video"),
    ({"speech": {}, "speechExploreAudios": []}, "/", "speech"),
    ([dict(ep, intelligenceIndexTimePerTask=1, intelligenceIndexCostPerTask=1)], "/", "providers_tasks"),
    ([ep], "/trends", "providers_index"),
    ([dict(ep, price1mInputTokens=1, headline={}, workloads={})], "/models", "providers"),  # Nov 2026
    ([{"id": 1, "label": "m", "host": {}, "model": {}, "features": {}, "pricing": {}, "performance": None}],
     "/leaderboards/providers", "providers_board"),
    ({"u": [{"medianGenerationTimeSeconds": 1}]}, "/video/models", "video_timeseries"),
    ({"unknown": 1}, "/", None),
]
for obj, page, want in cases:
    got = classify(obj, page)
    assert got == want, f"{page} {list(obj)[:3] if isinstance(obj, dict) else 'list'}: {got} != {want}"
print(f"ok: {len(cases)} classify cases")

# A successful targeted refresh must not hide failures on unrelated pages.
with tempfile.TemporaryDirectory() as cache, patch.object(fetch, "CACHE", cache), \
        patch.object(fetch, "META", os.path.join(cache, "_meta.json")), redirect_stdout(io.StringIO()):
    fetch.save_meta({"datasets": {"models_detail": {}}, "last_successful_full_run": "2026-01-01 00:00"})
    with patch.object(fetch, "process_page", side_effect=lambda pg, meta, query_only: (0, set(), pg == "/models")), \
            patch.object(fetch, "prune") as prune:
        with patch.object(sys, "argv", ["aa_fetch.py", "all"]):
            assert fetch.run() == 1
        with patch.object(sys, "argv", ["aa_fetch.py", "trends"]):
            assert fetch.run() == 0
        prune.assert_not_called()
        meta = fetch.load_meta()
        assert meta["failed_pages"] == ["/models"] and meta["last_errors"] == 1
        assert meta["last_successful_full_run"] == "2026-01-01 00:00"
    with patch.object(fetch, "process_page", return_value=(0, set(), False)), \
            patch.object(sys, "argv", ["aa_fetch.py", "all"]):
        assert fetch.run() == 0
    meta = fetch.load_meta()
    assert not meta["failed_pages"] and not meta["last_errors"]
    assert meta["last_successful_full_run"] == meta["last_run"]
    assert "models_detail" not in meta["datasets"]
    meta["last_successful_full_run"] = "2026-01-01 00:00"
    meta["datasets"]["trends"] = {"hash": "0123456789abcdef"}
    fetch.save_meta(meta)
    with patch.object(fetch, "process_page", return_value=(0, set(), False)) as process, \
            patch.object(fetch, "prune", return_value=(0, 0)) as prune, patch.object(sys, "argv", ["aa_fetch.py"]):
        assert fetch.run() == 0
        assert {call.args[0] for call in process.call_args_list} == set(fetch.QUERY_DATASETS)
        prune.assert_called_once_with({"0123456789abcdef"})
    meta = fetch.load_meta()
    assert meta["last_successful_query_run"] == meta["last_run"]
    assert meta["last_successful_full_run"] == "2026-01-01 00:00"
print("ok: partial refresh preserves failures, complete scan resets retired metadata")
print("ok: default refresh preserves optional data and full scan date")
