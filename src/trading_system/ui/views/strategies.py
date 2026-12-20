import streamlit as st

from trading_system.strategies import list_strategies
from trading_system.ui.common import banner

banner()
st.title("Strategies")
st.caption(
    "All strategies are EXPERIMENTAL research models. None is validated. "
    "Default parameters are illustrative, not optimised."
)

for cls in list_strategies():
    s = cls.spec
    with st.expander(
        f"{s.name}  ·  `{s.strategy_id}`  ·  {s.status.upper()}", expanded=not s.is_benchmark
    ):
        st.markdown(f"**Description.** {s.description}")
        st.markdown(f"**Hypothesis.** {s.hypothesis}")
        st.markdown(f"**Signal rule.** {s.signal_rule}  \n**Exit rule.** {s.exit_rule}")
        st.markdown(
            f"**Required data:** {', '.join(s.required_columns)} · **Frequency:** {s.frequency}"
        )
        if s.limitations:
            st.markdown("**Known limitations**\n" + "\n".join(f"- {x}" for x in s.limitations))
        schema = cls.Params.model_json_schema().get("properties", {})
        if schema:
            st.markdown("**Parameters**")
            st.dataframe(
                [
                    {
                        "name": k,
                        "default": str(v.get("default")),
                        "description": v.get("description", ""),
                    }
                    for k, v in schema.items()
                ],
                hide_index=True,
                width="stretch",
            )
