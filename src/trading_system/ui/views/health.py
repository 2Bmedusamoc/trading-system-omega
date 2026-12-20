import importlib

import pandas as pd
import streamlit as st

from trading_system.ui.common import banner, registry, store
from trading_system.validation.checks import validate_ohlcv

banner()
st.title("System health")

st.subheader("Modules")
mods = [
    "core",
    "config",
    "data",
    "validation",
    "indicators",
    "features",
    "strategies",
    "portfolio",
    "risk",
    "backtesting",
    "analytics",
    "experiments",
    "reporting",
]
rows = []
for m in mods:
    try:
        importlib.import_module(f"trading_system.{m}")
        rows.append({"module": m, "status": "OK", "error": ""})
    except Exception as exc:  # noqa: BLE001 - surface any import failure
        rows.append({"module": m, "status": "ERROR", "error": repr(exc)})
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

st.subheader("Data validation")
s = store()
vrows = []
for meta in s.list():
    try:
        rep = validate_ohlcv(s.load(meta.dataset_id), adjustment=meta.adjustment)
        vrows.append({"dataset": meta.dataset_id, "status": rep.status, **rep.summary()})
    except Exception as exc:  # noqa: BLE001
        vrows.append({"dataset": meta.dataset_id, "status": f"ERROR: {exc}"})
if vrows:
    st.dataframe(pd.DataFrame(vrows), hide_index=True, width="stretch")
else:
    st.write("No dataset.")

st.subheader("Simulation alerts")
recs = registry().list()
halted = [r for r in recs if r.halted]
if halted:
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "experiment": r.experiment_id,
                    "strategy": r.strategy_id,
                    "diagnostic": str(r.halt_diagnostic),
                }
                for r in halted
            ]
        ),
        hide_index=True,
        width="stretch",
    )
else:
    st.success("No halted simulation in the registry.")

st.subheader("Safety invariants")
st.markdown(
    "- No broker / exchange connector exists in the codebase (checked by `tests/unit/test_safety.py`).\n"
    "- Long-only, zero leverage enforced by the portfolio and the risk engine.\n"
    "- No API key or financial credential is required or read."
)
