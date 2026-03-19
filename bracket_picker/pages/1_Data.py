from __future__ import annotations

from io import StringIO

import streamlit as st

from src.services.app_state import get_active_app_data, get_sample_app_data, set_active_app_data, build_uploaded_app_data
from src.ui.theme import apply_theme, render_hero
from src.utils.odds import has_live_market_source


apply_theme()
render_hero(
    "Data",
    "Manage the bracket field, metrics, and odds feeds that power the model.",
    pills=["Source Control", "Data QA"],
)

with st.sidebar:
    st.subheader("Data Source")
    if st.button("Reset to sample data", use_container_width=True):
        set_active_app_data(get_sample_app_data())
        st.success("Loaded sample tournament data.")

col1, col2, col3 = st.columns(3)
teams_file = col1.file_uploader("Teams CSV", type="csv")
games_file = col2.file_uploader("Games CSV", type="csv")
odds_file = col3.file_uploader("Odds CSV", type="csv")

if st.button("Load uploaded files", type="primary"):
    try:
        set_active_app_data(build_uploaded_app_data(teams_file=teams_file, games_file=games_file, odds_file=odds_file))
        st.success("Loaded uploaded data.")
    except ValueError as exc:
        st.error(str(exc))

app_data = get_active_app_data()
teams_lookup = app_data.bundle.teams.set_index("team_id")["team_name"].to_dict()
games_display = app_data.bundle.games.copy()
games_display["team_a"] = games_display["team_a"].map(teams_lookup).fillna(games_display["team_a"])
games_display["team_b"] = games_display["team_b"].map(teams_lookup).fillna(games_display["team_b"])
live_odds_count = int(app_data.bundle.odds["odds_source"].map(has_live_market_source).sum()) if "odds_source" in app_data.bundle.odds.columns else 0
real_team_data_count = int((app_data.bundle.teams["data_source"] != "seed_fallback").sum()) if "data_source" in app_data.bundle.teams.columns else 0
source_mix = (
    app_data.bundle.teams["data_source"].value_counts().rename_axis("data_source").reset_index(name="teams")
    if "data_source" in app_data.bundle.teams.columns
    else None
)
odds_mix = (
    app_data.bundle.odds["odds_source"].value_counts().rename_axis("odds_source").reset_index(name="rows")
    if "odds_source" in app_data.bundle.odds.columns
    else None
)

st.subheader("Status")
status_cols = st.columns(4)
status_cols[0].metric("Teams", len(app_data.bundle.teams))
status_cols[1].metric("Games", len(app_data.bundle.games))
status_cols[2].metric("Odds Rows", len(app_data.bundle.odds))
status_cols[3].metric("Live Odds", live_odds_count)
st.caption(f"Live odds matched from ESPN/DraftKings: {live_odds_count} of {len(app_data.bundle.odds)} first-round games.")

coverage_cols = st.columns(3)
coverage_cols[0].metric("Real Team Data", f"{real_team_data_count}/{len(app_data.bundle.teams)}")
coverage_cols[1].metric("Team Data Coverage", f"{(real_team_data_count / len(app_data.bundle.teams)):.1%}" if len(app_data.bundle.teams) else "n/a")
coverage_cols[2].metric("Odds Coverage", f"{(live_odds_count / len(app_data.bundle.odds)):.1%}" if len(app_data.bundle.odds) else "n/a")
st.markdown(
    "<div class='codex-section-note'>Use this page as a quick data-quality check before trusting the downstream boards. Thin team coverage or fallback odds will naturally make later model outputs less precise.</div>",
    unsafe_allow_html=True,
)

mix_col1, mix_col2 = st.columns(2)
mix_col1.subheader("Team Data Sources")
if source_mix is not None and not source_mix.empty:
    mix_col1.dataframe(source_mix, use_container_width=True, hide_index=True)
else:
    mix_col1.info("No team source metadata is available for the current upload.")
mix_col2.subheader("Odds Source Mix")
if odds_mix is not None and not odds_mix.empty:
    mix_col2.dataframe(odds_mix, use_container_width=True, hide_index=True)
else:
    mix_col2.info("No odds-source metadata is available for the current upload.")

st.subheader("Current Tables")
tab1, tab2, tab3 = st.tabs(["Teams", "Games", "Odds"])
tab1.dataframe(
    app_data.bundle.teams[
        [
            "team_name",
            "seed",
            "region",
            "adj_em",
            "tempo",
            "sos",
            "data_source",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)
tab2.dataframe(games_display, use_container_width=True, hide_index=True)
tab3.dataframe(
    app_data.bundle.odds[
        [
            "game_id",
            "spread",
            "moneyline_team_a",
            "moneyline_team_b",
            "over_under",
            "odds_source",
            "event_date",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)

st.subheader("Download Sample Templates")
for label, frame in {
    "teams_sample.csv": get_sample_app_data().bundle.teams,
    "games_sample.csv": get_sample_app_data().bundle.games,
    "odds_sample.csv": get_sample_app_data().bundle.odds,
}.items():
    st.download_button(
        f"Download {label}",
        data=StringIO(frame.to_csv(index=False)).getvalue(),
        file_name=label,
        mime="text/csv",
    )
