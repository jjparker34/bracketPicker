from __future__ import annotations

import streamlit as st

from src.config import DEFAULT_RANDOM_SEED, DEFAULT_SIMULATION_RUNS
from src.services.app_state import get_active_app_data
from src.simulation.engine import TournamentSimulator
from src.ui.theme import apply_theme, render_hero

ROUND_ORDER = ["Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Championship"]


apply_theme()
render_hero(
    "Simulator",
    "Stress test bracket paths with a Monte Carlo engine that now shares the same scoring model as the matchup board.",
    pills=["Monte Carlo", "Scenario Lab"],
)
st.markdown(
    "<div class='codex-section-note'>Use this page for bracket-path risk, not single-game betting edges. Title odds stabilize faster than exact upset-rate estimates, so low-run sweeps should be treated as directional only.</div>",
    unsafe_allow_html=True,
)

app_data = get_active_app_data()
runs = st.slider("Simulation runs", min_value=1000, max_value=50000, step=1000, value=DEFAULT_SIMULATION_RUNS)
seed = st.number_input("Random seed", min_value=1, max_value=999999, value=DEFAULT_RANDOM_SEED)

if st.button("Run simulation", type="primary"):
    with st.spinner("Simulating bracket paths..."):
        simulator = TournamentSimulator(app_data.bundle.teams, app_data.bundle.games, app_data.bundle.odds)
        advancement_df, upset_df = simulator.simulate(runs=int(runs), seed=int(seed))
    st.session_state.sim_results = (advancement_df, upset_df)

if "sim_results" in st.session_state:
    advancement_df, upset_df = st.session_state.sim_results
    advancement_df = advancement_df.sort_values(["Champion", "Final Four", "Elite 8"], ascending=False).reset_index(drop=True)
    if not upset_df.empty:
        upset_df["round_sort"] = upset_df["round_name"].map({name: index for index, name in enumerate(ROUND_ORDER)}).fillna(len(ROUND_ORDER))
        upset_df = upset_df.sort_values("round_sort").drop(columns=["round_sort"]).reset_index(drop=True)
    top_team = advancement_df.iloc[0]
    summary_cols = st.columns(4)
    summary_cols[0].metric("Top Champion", top_team["team_name"])
    summary_cols[1].metric("Best Title Odds", f"{top_team['Champion']:.1%}")
    summary_cols[2].metric("Best Final Four Rate", f"{advancement_df['Final Four'].max():.1%}")
    summary_cols[3].metric("Round of 64 Upset Rate", f"{upset_df.iloc[0]['upset_rate']:.1%}" if not upset_df.empty else "n/a")

    top_col, path_col = st.columns([2, 3])
    top_col.subheader("Champion Odds")
    top_col.bar_chart(advancement_df.head(12).set_index("team_name")["Champion"])
    path_col.subheader("Most Live Title Paths")
    path_col.dataframe(
        advancement_df.head(12)[["team_name", "Champion", "Final Four", "Elite 8", "Sweet 16"]],
        use_container_width=True,
        hide_index=True,
    )

    chart_col, table_col = st.columns([2, 3])
    chart_col.subheader("Upset Rate By Round")
    chart_col.bar_chart(upset_df.set_index("round_name")["upset_rate"])
    table_col.subheader("Round Advancement")
    table_col.dataframe(advancement_df, use_container_width=True, hide_index=True)

    if not upset_df.empty:
        st.subheader("Round Volatility Snapshot")
        upset_display = upset_df.copy()
        upset_display["upset_rate"] = upset_display["upset_rate"].map(lambda value: f"{value:.1%}")
        st.dataframe(upset_display, use_container_width=True, hide_index=True)
