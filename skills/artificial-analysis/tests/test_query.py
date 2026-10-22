"""Run: python3 tests/test_query.py (stdlib only)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from aa_query import best_variants

rows = [{"slug": "a-max", "release": {"slug": "a"}}, {"slug": "b"}, {"slug": "a-high", "release": {"slug": "a"}},
        {"slug": "c", "release": None}]
assert [m["slug"] for m in best_variants(rows)] == ["a-max", "b", "c"]
print("ok: best_variants")
