from __future__ import annotations

import streamlit as st

from src.services.app_state import get_active_app_data
from src.ui.theme import apply_theme, render_hero
from src.utils.odds import has_live_market_source
from src.utils.bracket import build_full_model_bracket


st.set_page_config(page_title="Bracket Picker", page_icon=":basketball:", layout="wide")
apply_theme()

app_data = get_active_app_data()
teams = app_data.bundle.teams
predictions = app_data.predictions
recommendations = build_full_model_bracket(app_data.recommendations, app_data.bundle.teams)
live_odds_rows = int(predictions["odds_source"].map(has_live_market_source).sum())

render_hero(
    "Bracket Picker",
    "Analytics-driven tournament model, simulator, and bracket builder for March Madness decisions.",
    pills=["KenPom", "Vegas", "Monte Carlo"],
)
st.info(
    "Default data is the 2026 men's NCAA tournament bracket field. "
    "KenPom top-50 metrics are merged in where available, and first-round odds use ESPN/DraftKings lines for March 19-20, 2026 when matched."
)

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Teams", len(teams))
col2.metric("Games Modeled", len(recommendations))
col3.metric("Live Odds", live_odds_rows)
col4.metric("Avg Pick Win Rate", f"{recommendations['recommended_prob'].mean():.1%}")
col5.metric("Upset Flags", int(recommendations["upset_flag"].sum()))

overview_tab, workflow_tab = st.tabs(["Board Snapshot", "How To Use It"])

with overview_tab:
    left_col, right_col = st.columns([3, 2])
    left_col.subheader("Top Title Contenders")
    left_col.dataframe(
        teams.sort_values(["adj_em", "recent_form"], ascending=False)[
            ["team_name", "seed", "region", "adj_em", "recent_form", "data_source"]
        ].head(12),
        use_container_width=True,
        hide_index=True,
    )
    right_col.subheader("Best Edges Right Now")
    right_col.dataframe(
        recommendations.sort_values(["pick_grade", "edge_score"], ascending=[True, False])[
            ["team_a_name", "team_b_name", "recommended_team", "recommended_prob", "pick_grade", "spread_edge"]
        ].head(10),
        use_container_width=True,
        hide_index=True,
    )

    low_col, high_col, upset_col = st.columns(3)
    low_col.subheader("Safest Chalk")
    low_col.dataframe(
        recommendations.sort_values("recommended_prob", ascending=False)[
            ["recommended_team", "team_a_name", "team_b_name", "recommended_prob", "confidence_tier"]
        ].head(6),
        use_container_width=True,
        hide_index=True,
    )
    high_col.subheader("Best Spread Disagreements")
    high_col.dataframe(
        recommendations.assign(abs_spread_edge=recommendations["spread_edge"].abs())
        .sort_values("abs_spread_edge", ascending=False)[
            ["recommended_team", "team_a_name", "team_b_name", "model_spread", "vegas_spread", "spread_edge"]
        ].head(6),
        use_container_width=True,
        hide_index=True,
    )
    upset_col.subheader("Upset Radar")
    upset_col.dataframe(
        recommendations[recommendations["upset_flag"]][
            ["upset_team", "team_a_name", "team_b_name", "recommended_prob", "leverage_score"]
        ].head(6),
        use_container_width=True,
        hide_index=True,
    )

with workflow_tab:
    st.markdown(
        """
1. Start on `Data` if you want to inspect the bracket field or load your own files.
2. Use `Matchups`, `Edges`, and `Upset Board` to find your best game-level picks and contrarian spots.
3. Use `Team Comparison` and `Simulator` when you want deeper context on close calls and title paths.
4. Finish in `Bracket Builder`, save the bracket, or use `Parlay Builder` for moneyline combos.
"""
    )
