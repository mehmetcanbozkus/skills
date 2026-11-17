"""Run: python3 tests/test_query.py (stdlib only)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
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
