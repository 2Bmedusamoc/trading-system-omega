import pandas as pd
import streamlit as st

from trading_system.reporting.charts import equity_figure
from trading_system.ui.common import banner, format_metrics_frame, registry

banner()
st.title("Experiments")
st.caption("Append-only registry. Negative and halted results are kept by design.")

reg = registry()
df = reg.to_frame()
if df.empty:
    st.write("No experiment recorded yet.")
    st.stop()

strat = st.multiselect("Filter strategy", sorted(df["strategy"].unique()))
view = df[df["strategy"].isin(strat)] if strat else df
st.dataframe(view.sort_values("created_at", ascending=False), hide_index=True, width="stretch")

st.subheader("Compare experiments")
sel = st.multiselect("Experiments", list(view["experiment_id"]), max_selections=3)
if sel:
    recs = [reg.get(x) for x in sel]
    fps = {r.dataset_fingerprint for r in recs}
    if len(fps) > 1:
        st.warning("Selected experiments use different datasets — comparison is not like-for-like.")
    mt = pd.DataFrame({r.experiment_id: r.metrics for r in recs})
    st.dataframe(format_metrics_frame(mt), width="stretch")
    curves = {}
    for r in recs:
        eq = reg.equity(r.experiment_id)
        curves[f"{r.strategy_id} ({r.experiment_id[-6:]})"] = eq[r.strategy_id].dropna()
    st.plotly_chart(equity_figure(curves), width="stretch")

st.subheader("Review an experiment")
exp_id = st.selectbox("Experiment", list(df["experiment_id"])[::-1])
rec = reg.get(exp_id)
c1, c2 = st.columns(2)
c1.json({"config": rec.config, "provenance": rec.provenance}, expanded=False)
c2.markdown(f"**Hypothesis.** {rec.hypothesis}")
c2.markdown("**Limitations**\n" + "\n".join(f"- {x}" for x in rec.limitations))
new = c2.text_area("Conclusion (metrics and config are immutable)", rec.conclusion)
if c2.button("Save conclusion") and new != rec.conclusion:
    reg.update_conclusion(exp_id, new)
    st.success("Conclusion saved.")
