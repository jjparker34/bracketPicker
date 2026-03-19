from __future__ import annotations

import streamlit as st

from src.services.app_state import get_active_app_data
from src.services.players_service import players_for_team_name
from src.ui.theme import apply_theme, render_hero
from src.utils.bracket import build_full_model_bracket


apply_theme()
render_hero(
    "Upset Board",
    "A dedicated board for the model's best upset calls, ranked by win equity and leverage.",
    pills=["Contrarian Spots", "Upset Radar"],
)

app_data = get_active_app_data()
teams = app_data.bundle.teams.set_index("team_id")
projected = build_full_model_bracket(app_data.recommendations, app_data.bundle.teams)
upsets = (
    projected[projected["upset_flag"]]
    .sort_values(["recommended_prob", "leverage_score"], ascending=False)
    .copy()
)
search_term = st.text_input("Search team or matchup", value="", placeholder="Duke, Siena, Kentucky vs Texas...")
round_filter = st.multiselect("Round", sorted(upsets["round_name"].unique()) if not upsets.empty else [], default=sorted(upsets["round_name"].unique()) if not upsets.empty else [])
if round_filter:
    upsets = upsets[upsets["round_name"].isin(round_filter)]
if search_term.strip():
    search_value = search_term.strip().lower()
    upsets = upsets[
        upsets["team_a_name"].str.lower().str.contains(search_value)
        | upsets["team_b_name"].str.lower().str.contains(search_value)
        | upsets["upset_team"].str.lower().str.contains(search_value)
        | (upsets["team_a_name"] + " vs " + upsets["team_b_name"]).str.lower().str.contains(search_value)
    ]

if upsets.empty:
    st.info("No upset spots meet the current threshold.")
else:
    summary_cols = st.columns(4)
    summary_cols[0].metric("Upset Picks", len(upsets))
    summary_cols[1].metric("Best Win Rate", f"{upsets['recommended_prob'].max():.1%}")
    summary_cols[2].metric("Best Leverage", f"{upsets['leverage_score'].max():+.1%}")
    summary_cols[3].metric("Avg Market Edge", f"{upsets['market_edge'].mean():+.1%}")
    for row in upsets.to_dict(orient="records"):
        upset_id = row["team_a_id"] if row["upset_team"] == row["team_a_name"] else row["team_b_id"]
        favorite_id = row["team_b_id"] if upset_id == row["team_a_id"] else row["team_a_id"]
        upset_logo = teams.loc[upset_id, "logo_url"] if upset_id in teams.index else ""
        favorite_logo = teams.loc[favorite_id, "logo_url"] if favorite_id in teams.index else ""

        with st.container(border=True):
            top_col, note_col, fav_col = st.columns([3, 2, 1])
            if upset_logo:
                top_col.image(upset_logo, width=88)
            top_col.subheader(f"{row['upset_team']} upset alert")
            top_col.caption(f"{row['round_name']} | {row['team_a_name']} ({row['team_a_seed']}) vs {row['team_b_name']} ({row['team_b_seed']})")
            note_col.metric("Win Rate", f"{row['recommended_prob']:.1%}")
            if favorite_logo:
                fav_col.image(favorite_logo, width=72)
            metric_row_one = st.columns(2)
            metric_row_one[0].metric("Leverage", f"{row['leverage_score']:+.1%}")
            metric_row_one[1].metric("Market Edge", f"{row['market_edge']:+.1%}")
            metric_row_two = st.columns(2)
            metric_row_two[0].metric("Model Spread", f"{row['model_spread']:+.1f}")
            metric_row_two[1].metric("Vegas Spread", f"{row['vegas_spread']:+.1f}")
            st.markdown(
                f"**Projected Score:** {row['team_a_name']} {row['projected_team_a_score']:.0f} - "
                f"{row['projected_team_b_score']:.0f} {row['team_b_name']}"
            )
            st.caption(
                f"Odds: {row['odds_source']} | Projected total {row['projected_total']:.1f}"
            )
            st.write(row["strategy_note"])
            watch_a = players_for_team_name(row["team_a_name"])
            watch_b = players_for_team_name(row["team_b_name"])
            if watch_a or watch_b:
                with st.expander("Players to Watch", expanded=False):
                    player_cols = st.columns(2)
                    for col, team_name, players in [
                        (player_cols[0], row["team_a_name"], watch_a),
                        (player_cols[1], row["team_b_name"], watch_b),
                    ]:
                        col.markdown(f"**{team_name}**")
                        if not players:
                            col.caption("No player feed available yet.")
                        for player in players:
                            col.caption(
                                f"{player['player_name']} ({player['position']} #{player['jersey']}) | "
                                f"{player['ppg']:.1f} PPG | {player['rpg']:.1f} RPG | {player['apg']:.1f} APG"
                            )

    st.subheader("Upset Table")
    st.dataframe(
        upsets[
            [
                "round_name",
                "team_a_name",
                "team_b_name",
                "upset_team",
                "recommended_prob",
                "leverage_score",
                "market_edge",
                "projected_total",
                "confidence_tier",
                "odds_source",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )
