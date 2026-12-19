"""Run: python3 tests/test_query.py (stdlib only)."""
import os, sys
import io
from contextlib import redirect_stdout
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import aa_query as query
from aa_query import best_variants, pareto_front, within_price

rows = [{"slug": "a-max", "release": {"slug": "a"}}, {"slug": "b"}, {"slug": "a-high", "release": {"slug": "a"}},
        {"slug": "c", "release": None}]
assert [m["slug"] for m in best_variants(rows)] == ["a-max", "b", "c"]
print("ok: best_variants")

price = lambda b: {"price1mBlended0To3To1": b}
assert within_price(price(2.0), 2.0) and not within_price(price(2.1), 2.0)
assert not within_price(price(0), 5) and not within_price(price(None), 5)  # 0 = no API price
print("ok: within_price")

# (II, speed, price): b is dominated by a; c, d and e each win on something; e ties a
# exactly, so neither dominates the other.
pts = {"a": (50, 100, 2.0), "b": (40, 90, 3.0), "c": (60, 50, 8.0), "d": (20, 400, 0.5), "e": (50, 100, 2.0)}
keys = [(lambda r: pts[r][0], True), (lambda r: pts[r][1], True), (lambda r: pts[r][2], False)]
assert sorted(pareto_front(list(pts), keys)) == ["a", "c", "d", "e"]
print("ok: pareto_front")

def output(fn, *args):
    with redirect_stdout(io.StringIO()) as stream:
        fn(*args)
    return stream.getvalue()

def fixture(name, required=True):
    if name == "models":
        return {"models": [
            dict(price(0), name="Zero", slug="zero", id=1, frontiercode20=0, intelligenceIndex=50),
            dict(price(2), name="Paid", slug="paid", id=2, frontiercode20=0.45, intelligenceIndex=48,
                 automationbenchPartialScore=0.5, briefcaseBreakdown={"overall": {"elo": 1500}},
                 openness={"opennessIndex": 75}),
            dict(price(None), name="Unknown", slug="unknown", id=3),
        ]}
    if name == "master":
        return {"safetyIndexModels": [{"id": 2, "score": 55}], "cyberIndexModels": [{"id": 1, "score": 12}]}
    if name == "providers":
        return [dict(price(1), id=1, modelSlug="test", shortName="Standard",
                     timescaleData={"medianTimeToFirstChunk": 1, "medianTimeToFirstAnswerToken": 30}),
                dict(price(0), id=2, modelSlug="test-low", shortName="Low",
                     timescaleData={"medianTimeToFirstChunk": 2, "medianTimeToFirstAnswerToken": 4}),
                dict(price(0.5), id=3, modelSlug="test-flash", shortName="Flash")]
    if name == "providers_board":
        return [dict(id=i, model={"release": {"slug": "test-flash" if i == 3 else "test"}},
                     features={"functionCalling": i != 2}, label="Unmeasured", host={"name": "Host"},
                     pricing={"price1mInputTokens": 1, "price1mOutputTokens": 5}) for i in range(1, 5)]
    raise AssertionError(f"Unexpected dataset: {name}")

with patch.object(query, "load", fixture):
    zero, paid, unknown = query.merged_models()
    assert zero["frontierCode20"] == 0 and paid["frontierCode20"] == 0.45
    assert paid["automationBenchPartialScore"] == 0.5 and paid["briefcaseElo"] == 1500
    assert paid["opennessIndex"] == 75 and paid["safetyIndex"] == 55 and zero["cyberIndex"] == 12
    assert "frontierCode20" not in unknown
    print("ok: current aliases, stable IDs, no retired cache reads")

    ranked = output(query.cmd_models, ["--sort", "price1mBlended0To3To1", "--asc"])
    assert "Paid" in ranked and "Zero" not in ranked and "Unknown" not in ranked
    ranked = output(query.cmd_models, ["--sort", "frontierCode20"])
    assert ranked.index("Paid") < ranked.index("Zero") and "Unknown" not in ranked
    assert "45.0" in ranked
    print("ok: missing values, unpriced models and real zero scores")

    tied = [dict(paid, name="Lower", intelligenceIndex=41), paid]
    with patch.object(query, "merged_models", return_value=tied):
        ranked = output(query.cmd_models, ["--sort", "price1mBlended0To3To1", "--asc", "--group"])
        assert "Paid" in ranked and "Lower" not in ranked
    print("ok: higher II breaks price ties within a release")

    for command, args in [
        (query.cmd_compare, ["paid", "nonexistent"]),
        (query.cmd_models, ["--min-ii", "99"]),
        (query.cmd_providers, ["--model", "nonexistent"]),
        (query.cmd_fp, ["--max-price", "0.01"]),
        (query.cmd_pareto, ["--min-ii", "99"]),
    ]:
        try:
            output(command, args)
        except SystemExit as error:
            assert error.code
        else:
            raise AssertionError(f"{command.__name__} silently accepted empty or incomplete results")
    print("ok: incomplete comparisons and empty rankings fail")

    args = ["--model", "test", "--sort"]
    first = output(query.cmd_providers, args + ["ttft"])
    answer = output(query.cmd_providers, args + ["ttfa"])
    assert first.index("Standard") < first.index("Low") < first.index("Unmeasured")
    assert answer.index("Low") < answer.index("Standard") < answer.index("Unmeasured")
    assert "Flash" not in first and "Flash" not in answer
    cheap = output(query.cmd_providers, args + ["price"])
    assert "Low" not in cheap and cheap.index("Standard") < cheap.index("Unmeasured")
    filtered = output(query.cmd_providers, args + ["speed", "--function-calling"])
    assert "Low" not in filtered and "Unmeasured" in filtered and "Flash" not in filtered
    print("ok: provider release, price-only hosts, features and latency order")
