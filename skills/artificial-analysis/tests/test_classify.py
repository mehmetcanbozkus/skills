"""Run: .venv/bin/python tests/test_classify.py (needs cryptography, imported by aa_fetch)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from aa_fetch import classify, normalize

# Nov 2026: speed moved to `headline`; normalize() rebuilds timescaleData for aa_query.py.
rec = {"headline": {"outputSpeed": 100, "timeToFirstToken": 2.5}}
ts = normalize({"models": [dict(rec)]}, "models")["models"][0]["timescaleData"]
assert ts["medianOutputSpeed"] == 100 and ts["medianTimeToFirstChunk"] == 2.5
assert normalize([dict(rec)], "providers")[0]["timescaleData"]["medianOutputSpeed"] == 100
print("ok: normalize")

ep = {"host": {}, "modelSlug": "m", "id": 1, "name": "n", "shortName": "s", "slug": "x"}
cases = [
    ({"codingAgents": [], "models": []}, "/", "master"),
    ({"media": {}, "imageLeaderboards": {}}, "/", "media_image"),
    ({"media": {}, "videoLeaderboards": {}}, "/", "media_video"),
    ({"speech": {}, "speechExploreAudios": []}, "/", "speech"),
    ([dict(ep, intelligenceIndexTimePerTask=1, intelligenceIndexCostPerTask=1)], "/", "providers_tasks"),
    ([ep], "/trends", "providers_index"),
    ([dict(ep, price1mInputTokens=1, headline={}, workloads={})], "/models", "providers"),  # Nov 2026
    ([dict(ep, price1mInputTokens=1, timescaleData={})], "/", "providers_lite"),
    ([dict(ep, price1mInputTokens=1, timescaleData={}, performanceByPromptType={}, outputSpeedVariance={})],
     "/", "providers"),
    ([{"id": 1, "label": "m", "host": {}, "model": {}, "features": {}, "pricing": {}, "performance": None}],
     "/leaderboards/providers", "providers_board"),
    ({"u": [{"medianGenerationTimeSeconds": 1}]}, "/video/models", "video_timeseries"),
    ({"unknown": 1}, "/", None),
]
for obj, page, want in cases:
    got = classify(obj, page)
    assert got == want, f"{page} {list(obj)[:3] if isinstance(obj, dict) else 'list'}: {got} != {want}"
print(f"ok: {len(cases)} classify cases")
