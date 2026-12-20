"""Simulation-only guarantees: no broker connectivity, no network clients in the engine."""

import re
from pathlib import Path

SRC = Path(__file__).parents[2] / "src" / "trading_system"

FORBIDDEN_IMPORTS = re.compile(
    r"^\s*(import|from)\s+(requests|httpx|aiohttp|urllib3|websocket|websockets|socket|ccxt|"
    r"alpaca|alpaca_trade_api|ib_insync|ibapi|binance|oandapyV20|MetaTrader5|robin_stocks)\b",
    re.MULTILINE,
)
FORBIDDEN_WORDS = re.compile(r"(submit_order|place_order|api_key|api_secret|broker_url)", re.I)


def test_no_broker_or_network_imports():
    offenders = [
        str(p) for p in SRC.rglob("*.py") if FORBIDDEN_IMPORTS.search(p.read_text("utf-8"))
    ]
    assert not offenders, offenders


def test_no_order_routing_vocabulary():
    offenders = [str(p) for p in SRC.rglob("*.py") if FORBIDDEN_WORDS.search(p.read_text("utf-8"))]
    assert not offenders, offenders


def test_disclaimer_flag():
    import trading_system

    assert trading_system.SIMULATION_ONLY is True
    assert "SIMULATION ONLY" in trading_system.SIMULATION_DISCLAIMER
