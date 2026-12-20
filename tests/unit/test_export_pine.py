"""Tests for the TradingView Pine Script export (research / alerts only)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from trading_system import SIMULATION_DISCLAIMER
from trading_system.config.settings import CostModel
from trading_system.core.errors import OmegaError
from trading_system.export import PINE_STRATEGIES, export_pine

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("sid", sorted(PINE_STRATEGIES))
def test_export_writes_pine_v6_strategy(tmp_path, sid):
    path = export_pine(sid, out_dir=tmp_path)
    code = path.read_text(encoding="utf-8")
    assert path.name == f"omega_{sid}.pine"
    assert "//@version=6" in code
    assert "strategy(" in code
    assert SIMULATION_DISCLAIMER in code
    # Next-open fills, like the Omega engine (no same-bar look-ahead).
    assert "process_orders_on_close=false" in code
    # No unfilled template placeholders left behind.
    assert not re.search(r"\{[a-z_]+\}", code)


@pytest.mark.parametrize("sid", sorted(PINE_STRATEGIES))
def test_export_has_no_execution_channel(tmp_path, sid):
    code = export_pine(sid, out_dir=tmp_path).read_text(encoding="utf-8").lower()
    for word in ("webhook", "http", "broker", "api_key", "strategy.short"):
        assert word not in code, word


def test_parameters_are_injected(tmp_path):
    code = export_pine(
        "momentum_trend", {"fast_window": 20, "slow_window": 150}, out_dir=tmp_path
    ).read_text(encoding="utf-8")
    assert "20" in code and "150" in code


def test_costs_are_translated_to_percent(tmp_path):
    costs = CostModel(commission_bps=10, spread_bps=10, slippage_bps=5)
    code = export_pine("simple_momentum", costs=costs, out_dir=tmp_path).read_text(encoding="utf-8")
    # 10 + 10/2 + 5 = 20 bps = 0.20 %
    assert "commission_value=0.2" in code


def test_invalid_parameters_rejected(tmp_path):
    with pytest.raises(Exception):  # noqa: B017 - pydantic or StrategyError
        export_pine("mean_reversion_zscore", {"window": -5}, out_dir=tmp_path)


def test_unknown_strategy_rejected(tmp_path):
    with pytest.raises(OmegaError):
        export_pine("buy_and_hold", out_dir=tmp_path)


def test_vol_target_not_exportable(tmp_path):
    with pytest.raises(OmegaError, match="vol_target"):
        export_pine("momentum_trend", {"vol_target": 0.1}, out_dir=tmp_path)


def test_launcher_is_stdlib_only_and_parses():
    src = (ROOT / "launcher" / "omega_launcher.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    import sys

    assert imported <= set(sys.stdlib_module_names) | {"__future__"}, imported
