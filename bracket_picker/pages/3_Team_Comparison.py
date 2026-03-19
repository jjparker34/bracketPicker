from __future__ import annotations

import streamlit as st

from src.models.matchup_model import MatchupModel
from src.services.app_state import get_active_app_data
from src.services.players_service import players_for_team_name
from src.ui.theme import apply_theme, render_hero


apply_theme()
render_hero(
    "Team Comparison",
    "Put two teams head to head with efficiency, momentum, and a model-driven neutral-court read.",
    pills=["Head to Head", "Scouting"],
)

teams = get_active_app_data().bundle.teams
options = teams["team_name"].tolist()
team_a_name = st.selectbox("Team A", options, index=0)
team_b_options = [name for name in options if name != team_a_name]
team_b_name = st.selectbox("Team B", team_b_options, index=0)

team_a = teams[teams["team_name"] == team_a_name].iloc[0]
team_b = teams[teams["team_name"] == team_b_name].iloc[0]
model = MatchupModel()
score = model.score_teams(team_a, team_b)
logo_lookup = teams.set_index("team_id")["logo_url"].to_dict()

hero_cols = st.columns([1, 3, 1, 3])
if logo_lookup.get(team_a["team_id"], ""):
    hero_cols[0].image(logo_lookup[team_a["team_id"]], width=88)
hero_cols[1].subheader(team_a_name)
if logo_lookup.get(team_b["team_id"], ""):
    hero_cols[2].image(logo_lookup[team_b["team_id"]], width=88)
hero_cols[3].subheader(team_b_name)

summary_row_one = st.columns(3)
summary_row_one[0].metric("Model Lean", team_a_name if score["final_prob"] >= 0.5 else team_b_name)
summary_row_one[1].metric("Win Rate A", f"{score['final_prob']:.1%}")
summary_row_one[2].metric("Win Rate B", f"{1 - score['final_prob']:.1%}")
summary_row_two = st.columns(2)
summary_row_two[0].metric("Pure Model Spread", f"{score['model_spread']:+.1f}")
summary_row_two[1].metric("Fair Spread", f"{score['blended_spread']:+.1f}")

st.markdown(
    f"### Projected Score: {team_a_name} {score['projected_team_a_score']:.0f} - {score['projected_team_b_score']:.0f} {team_b_name}"
)
projected_cols = st.columns(3)
projected_cols[0].metric(f"{team_a_name} Score", f"{score['projected_team_a_score']:.1f}")
projected_cols[1].metric(f"{team_b_name} Score", f"{score['projected_team_b_score']:.1f}")
projected_cols[2].metric("Projected Total", f"{score['projected_total']:.1f}")

with st.expander("How to read this comparison", expanded=False):
    st.write(
        "Use the win rate and fair spread for the model lean, then use the projected score and metric deltas "
        "to see whether the edge is coming from efficiency, tempo, or recent form."
    )

comparison = (
    teams[teams["team_name"].isin([team_a_name, team_b_name])]
    .melt(id_vars=["team_name"], value_vars=["adj_em", "tempo", "sos", "efg", "tov", "orb", "ftr", "recent_form"])
)

chart_data = comparison.pivot(index="variable", columns="team_name", values="value")
st.bar_chart(chart_data)

delta_frame = chart_data.copy()
delta_frame["delta"] = delta_frame.iloc[:, 0] - delta_frame.iloc[:, 1]
st.subheader("Metric Deltas")
st.dataframe(delta_frame.reset_index(), use_container_width=True, hide_index=True)

advantage_frame = delta_frame.reset_index().copy()
advantage_frame["edge_owner"] = advantage_frame["delta"].apply(
    lambda delta: team_a_name if delta > 0 else (team_b_name if delta < 0 else "Even")
)
advantage_frame["abs_delta"] = advantage_frame["delta"].abs()
st.subheader("Biggest Model Edges")
st.dataframe(
    advantage_frame.sort_values("abs_delta", ascending=False)[["variable", "edge_owner", "delta"]].head(5),
    use_container_width=True,
    hide_index=True,
)

st.dataframe(
    teams[teams["team_name"].isin([team_a_name, team_b_name])][
        ["team_name", "seed", "region", "adj_o", "adj_d", "adj_em", "tempo", "sos", "recent_form"]
    ],
    use_container_width=True,
    hide_index=True,
)

watch_a = players_for_team_name(team_a_name)
watch_b = players_for_team_name(team_b_name)
if watch_a or watch_b:
    st.subheader("Players to Watch")
    player_cols = st.columns(2)
    for col, team_name, players in [
        (player_cols[0], team_a_name, watch_a),
        (player_cols[1], team_b_name, watch_b),
    ]:
        col.markdown(f"**{team_name}**")
        if not players:
            col.caption("No player feed available yet.")
        for player in players:
            col.caption(
                f"{player['player_name']} ({player['position']} #{player['jersey']}) | "
                f"{player['ppg']:.1f} PPG | {player['rpg']:.1f} RPG | {player['apg']:.1f} APG"
            )
