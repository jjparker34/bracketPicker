from __future__ import annotations

import streamlit as st

from src.services.app_state import get_active_app_data
from src.services.players_service import players_for_team_name
from src.ui.theme import apply_theme, render_hero
from src.utils.bracket import build_full_model_bracket
from src.utils.odds import has_live_market_source

ROUND_ORDER = ["Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Championship"]


apply_theme()
render_hero(
    "Matchups",
    "Compare model edge, live market pricing, and upset risk in one scan-friendly page.",
    pills=["Edge Board", "Live Odds"],
)

app_data = get_active_app_data()
predictions = build_full_model_bracket(app_data.recommendations, app_data.bundle.teams)
predictions["round_sort"] = predictions["round_name"].map({name: index for index, name in enumerate(ROUND_ORDER)}).fillna(len(ROUND_ORDER))
predictions = predictions.sort_values(["round_sort", "region", "recommended_prob", "edge_score"], ascending=[True, True, False, False]).drop(columns=["round_sort"])
logo_lookup = app_data.bundle.teams.set_index("team_id")["logo_url"].to_dict()

region_filter = st.multiselect("Region", sorted(predictions["region"].unique()), default=sorted(predictions["region"].unique()))
round_filter = st.multiselect("Round", sorted(predictions["round_name"].unique()), default=sorted(predictions["round_name"].unique()))
confidence_filter = st.multiselect(
    "Confidence",
    sorted(predictions["confidence_tier"].dropna().unique()),
    default=sorted(predictions["confidence_tier"].dropna().unique()),
)
search_term = st.text_input("Search team or matchup", value="", placeholder="Duke, Siena, Kentucky vs Texas...")
filtered = predictions[
    predictions["region"].isin(region_filter)
    & predictions["round_name"].isin(round_filter)
    & predictions["confidence_tier"].isin(confidence_filter)
]
if search_term.strip():
    search_value = search_term.strip().lower()
    filtered = filtered[
        filtered["team_a_name"].str.lower().str.contains(search_value)
        | filtered["team_b_name"].str.lower().str.contains(search_value)
        | filtered["recommended_team"].str.lower().str.contains(search_value)
        | (filtered["team_a_name"] + " vs " + filtered["team_b_name"]).str.lower().str.contains(search_value)
    ]

if filtered.empty:
    st.info("No games match the current filters.")
    st.stop()

summary_row_one = st.columns(2)
summary_row_two = st.columns(2)
with summary_row_one[0]:
    with st.expander(f"Games Shown: {len(filtered)}", expanded=False):
        st.caption("Total matchups visible after the current region, round, and confidence filters.")
        st.dataframe(
            filtered[["round_name", "region", "team_a_name", "team_b_name"]].rename(
                columns={
                    "round_name": "Round",
                    "region": "Region",
                    "team_a_name": "Team A",
                    "team_b_name": "Team B",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
with summary_row_one[1]:
    upset_rows = filtered[filtered["upset_flag"]].copy()
    with st.expander(f"Upset Targets: {int(filtered['upset_flag'].sum())}", expanded=False):
        st.caption("These are the underdogs the model thinks are live enough to matter, given win equity and leverage.")
        if upset_rows.empty:
            st.info("No upset flags in the current filtered board.")
        else:
            st.dataframe(
                upset_rows[["team_a_name", "team_b_name", "upset_team", "recommended_prob", "leverage_score"]].rename(
                    columns={
                        "team_a_name": "Team A",
                        "team_b_name": "Team B",
                        "upset_team": "Upset Pick",
                        "recommended_prob": "Win Rate",
                        "leverage_score": "Leverage",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
with summary_row_two[0]:
    avg_pick_rate = filtered["recommended_prob"].mean()
    with st.expander(f"Avg Pick Win Rate: {avg_pick_rate:.1%}", expanded=False):
        st.caption("Average win probability of the model's recommended side across the filtered board.")
        buckets = filtered.assign(
            bucket=filtered["recommended_prob"].map(
                lambda value: "80%+" if value >= 0.8 else ("70-79%" if value >= 0.7 else ("60-69%" if value >= 0.6 else "Below 60%"))
            )
        )["bucket"].value_counts().rename_axis("Win Rate Band").reset_index(name="Games")
        st.dataframe(buckets, use_container_width=True, hide_index=True)
with summary_row_two[1]:
    live_odds_rows = int(filtered["odds_source"].map(has_live_market_source).sum())
    with st.expander(f"Live Odds Rows: {live_odds_rows}", expanded=False):
        st.caption("Games using matched live ESPN/DraftKings pricing instead of the model fallback line.")
        st.dataframe(
            filtered[["team_a_name", "team_b_name", "odds_source", "vegas_spread", "over_under"]].rename(
                columns={
                    "team_a_name": "Team A",
                    "team_b_name": "Team B",
                    "odds_source": "Odds Source",
                    "vegas_spread": "Vegas Line",
                    "over_under": "Market Total",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
st.markdown(
    "<div class='codex-section-note'>This page now shows the full projected 63-game bracket. Round of 64 games use live market context when available; later rounds are model-generated projections without fresh market lines.</div>",
    unsafe_allow_html=True,
)

for game in filtered.to_dict(orient="records"):
    with st.container(border=True):
        logo_col, header_col, badge_col = st.columns([1.1, 4.2, 1.2])
        logo_pair = logo_col.columns(2)
        if logo_lookup.get(game["team_a_id"], ""):
            logo_pair[0].image(logo_lookup.get(game["team_a_id"], ""), width=72)
        if logo_lookup.get(game["team_b_id"], ""):
            logo_pair[1].image(logo_lookup.get(game["team_b_id"], ""), width=72)
        header_col.subheader(f"{game['team_a_name']} ({game['team_a_seed']}) vs {game['team_b_name']} ({game['team_b_seed']})")
        header_col.caption(f"{game['round_name']} | {game['region']} | {game['confidence_tier']}")
        badge_col.metric("Pick", game["recommended_team"])
        stat_row_one = st.columns(3)
        stat_row_one[0].metric("A Win %", f"{game['final_prob']:.1%}")
        stat_row_one[1].metric("Pick Win %", f"{game['recommended_prob']:.1%}")
        stat_row_one[2].metric("Model Line", f"{game['model_spread']:+.1f}")
        stat_row_two = st.columns(3)
        stat_row_two[0].metric("Fair Line", f"{game['blended_spread']:+.1f}")
        stat_row_two[1].metric("Vegas Line", f"{game['vegas_spread']:+.1f}")
        stat_row_two[2].metric("Edge", f"{game['spread_edge']:+.1f}")
        st.markdown(
            f"**Projected Score:** {game['team_a_name']} {game['projected_team_a_score']:.0f} - "
            f"{game['projected_team_b_score']:.0f} {game['team_b_name']}"
        )
        vegas_prob = game.get("vegas_prob")
        if vegas_prob is not None:
            st.caption(f"Confidence: {game['confidence_tier']} | Vegas Team A win rate: {float(vegas_prob):.1%}")
        else:
            st.caption(f"Confidence: {game['confidence_tier']} | Later round projection without fresh market probability")

        market_total = float(game.get("over_under", 0.0) or 0.0)
        if market_total > 0:
            st.caption(f"Odds source: {game['odds_source']} | Market total: {market_total:.1f} | Model total: {game['projected_total']:.1f}")
        else:
            st.caption(f"Odds source: {game['odds_source']} | Model total: {game['projected_total']:.1f}")
        if game["upset_flag"]:
            st.caption(f"Live upset candidate: {game['upset_team']}")
        else:
            st.caption("Favorite holds by the blended model")
        watch_a = players_for_team_name(game["team_a_name"])
        watch_b = players_for_team_name(game["team_b_name"])
        if watch_a or watch_b:
            with st.expander("Players to Watch", expanded=False):
                player_cols = st.columns(2)
                for col, team_name, players in [
                    (player_cols[0], game["team_a_name"], watch_a),
                    (player_cols[1], game["team_b_name"], watch_b),
                ]:
                    col.markdown(f"**{team_name}**")
                    if not players:
                        col.caption("No player feed available yet.")
                    for player in players:
                        col.caption(
                            f"{player['player_name']} ({player['position']} #{player['jersey']}) | "
                            f"{player['ppg']:.1f} PPG | {player['rpg']:.1f} RPG | {player['apg']:.1f} APG"
                        )

st.subheader("Full Matchup Table")
st.dataframe(
    filtered[
        [
            "round_name",
            "region",
            "team_a_name",
            "team_b_name",
            "recommended_team",
            "recommended_prob",
            "projected_team_a_score",
            "projected_team_b_score",
            "projected_total",
            "model_spread",
            "blended_spread",
            "vegas_spread",
            "spread_edge",
            "pick_grade",
            "confidence_tier",
            "odds_source",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)
