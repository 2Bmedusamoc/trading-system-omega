"""Headless smoke tests of every Streamlit page (streamlit.testing.AppTest)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

VIEWS = Path(__file__).parents[2] / "src" / "trading_system" / "ui" / "views"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("OMEGA_HOME", str(tmp_path))
    from trading_system.data import DatasetStore

    DatasetStore(tmp_path / "data").create_synthetic("SYNTH_DAILY")
    return tmp_path


@pytest.mark.parametrize("page", sorted(p.name for p in VIEWS.glob("*.py")))
def test_page_renders(home, page):
    at = AppTest.from_file(str(VIEWS / page), default_timeout=60).run()
    assert not at.exception, [e.message for e in at.exception]


def test_backtest_page_runs_and_records(home):
    at = AppTest.from_file(str(VIEWS / "backtest.py"), default_timeout=120).run()
    at.button[0].click().run()
    assert not at.exception
    assert at.success and "Recorded" in at.success[0].value
    assert list((home / "reports").glob("EXP-*.html"))
