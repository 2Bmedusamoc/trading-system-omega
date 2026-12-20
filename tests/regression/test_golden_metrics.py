"""Regression guard: the seeded synthetic simulation must keep producing the same numbers.

A failure means engine/strategy/cost behaviour changed. Investigate first; only
regenerate (scripts/update_regression_golden.py) for an intentional change.
"""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
GOLDEN = json.loads((Path(__file__).parent / "golden_metrics.json").read_text("utf-8"))
_spec = importlib.util.spec_from_file_location(
    "update_golden", ROOT / "scripts" / "update_regression_golden.py"
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


@pytest.fixture(scope="module")
def current():
    return _mod.compute()


def test_synthetic_dataset_unchanged(current):
    assert current["dataset_fingerprint"] == GOLDEN["dataset_fingerprint"]


@pytest.mark.parametrize("sid", sorted(GOLDEN["strategies"]))
def test_metrics_unchanged(current, sid):
    for k, v in GOLDEN["strategies"][sid].items():
        got = current["strategies"][sid][k]
        if v is None:
            assert got is None, k
        else:
            assert got == pytest.approx(v, rel=1e-9, abs=1e-9), (sid, k)
