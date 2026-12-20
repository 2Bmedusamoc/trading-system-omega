import tempfile
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from trading_system.core.errors import OmegaError
from trading_system.data.csv_loader import load_csv
from trading_system.reporting.charts import _layout
from trading_system.ui.common import banner, store
from trading_system.validation.checks import validate_ohlcv

banner()
st.title("Data")
s = store()

with st.expander("➕ Add a dataset", expanded=not s.list()):
    tab_csv, tab_syn = st.tabs(["Import CSV", "Synthetic sample"])
    with tab_csv:
        up = st.file_uploader("CSV with date/open/high/low/close/volume columns", type=["csv"])
        c1, c2, c3 = st.columns(3)
        ds_id = c1.text_input("Dataset id", "MY_DATA")
        instrument = c2.text_input("Instrument", "ASSET")
        adjustment = c3.selectbox(
            "Price adjustment", ["unknown", "none", "split", "split_dividend"]
        )
        c4, c5 = st.columns(2)
        currency = c4.text_input("Currency", "USD")
        lic = c5.text_input("Data licence / terms", "unknown")
        if up is not None:
            try:
                preview, log = load_csv(up)
                up.seek(0)
                rep = validate_ohlcv(preview, adjustment=adjustment)
                st.write(f"Preview: {len(preview)} rows, validation **{rep.status}**")
                if rep.issues:
                    st.dataframe(rep.to_frame(), hide_index=True, width="stretch")
                st.dataframe(preview.head(), width="stretch")
            except OmegaError as exc:
                st.error(str(exc))
            if st.button("Import", type="primary"):
                with tempfile.TemporaryDirectory() as tmp:
                    p = Path(tmp) / up.name
                    p.write_bytes(up.getvalue())
                    try:
                        meta, rep = s.import_csv(
                            p,
                            dataset_id=ds_id,
                            instrument=instrument,
                            adjustment=adjustment,
                            currency=currency,
                            data_license=lic,
                        )
                        st.success(f"Imported {meta.dataset_id}: {meta.validation_status}")
                    except OmegaError as exc:
                        st.error(str(exc))
    with tab_syn:
        st.write("Seeded regime-switching random walk (1,500 business days). Not a real market.")
        if st.button("Generate SYNTH_DAILY"):
            try:
                meta = s.create_synthetic("SYNTH_DAILY")
                st.success(f"Created {meta.dataset_id} ({meta.n_rows} bars)")
            except OmegaError as exc:
                st.warning(str(exc))

metas = s.list()
if not metas:
    st.stop()

sel = st.selectbox("Dataset", [m.dataset_id for m in metas])
meta = s.metadata(sel)
df = s.load(sel)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Rows", f"{meta.n_rows:,}")
c2.metric("Start", f"{meta.start:%Y-%m-%d}")
c3.metric("End", f"{meta.end:%Y-%m-%d}")
c4.metric("Validation", meta.validation_status)

t1, t2, t3, t4 = st.tabs(["Chart", "Columns", "Validation", "Metadata & provenance"])
with t1:
    fig = go.Figure(
        go.Scatter(
            x=df.index,
            y=df["close"],
            mode="lines",
            name="close",
            line={"width": 1.5, "color": "#257de0"},
        )
    )
    st.plotly_chart(_layout(fig, f"{meta.instrument} close", "Price"), width="stretch")
    vfig = go.Figure(go.Bar(x=df.index, y=df["volume"], name="volume", marker={"color": "#8a8a8a"}))
    st.plotly_chart(_layout(vfig, "Volume", "Volume"), width="stretch")
with t2:
    st.dataframe(df.describe().T, width="stretch")
    st.dataframe(df.tail(20), width="stretch")
with t3:
    rep = validate_ohlcv(df, adjustment=meta.adjustment)
    st.write(f"Status: **{rep.status}** — summary {rep.summary()}")
    if rep.issues:
        st.dataframe(rep.to_frame(), hide_index=True, width="stretch")
    else:
        st.success("No issue detected.")
with t4:
    st.json(meta.model_dump(mode="json"))
