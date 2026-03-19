from __future__ import annotations

import streamlit as st

from src.services.app_state import get_active_app_data
from src.ui.theme import apply_theme, render_hero
from src.utils.bracket import build_full_model_bracket


apply_theme()
render_hero(
    "Edges",
    "Sortable board for the strongest model edges, spread gaps, and highest-conviction bracket decisions.",
    pills=["Best Bets", "Sortable Board"],
)

app_data = get_active_app_data()
edges = build_full_model_bracket(app_data.recommendations, app_data.bundle.teams)

region_filter = st.multiselect("Region", sorted(edges["region"].unique()), default=sorted(edges["region"].unique()))
round_filter = st.multiselect("Round", sorted(edges["round_name"].unique()), default=sorted(edges["round_name"].unique()))
quality_filter = st.multiselect("Data quality", sorted(edges["data_quality"].unique()), default=sorted(edges["data_quality"].unique()))
grade_filter = st.multiselect("Pick grade", sorted(edges["pick_grade"].unique()), default=sorted(edges["pick_grade"].unique()))
search_term = st.text_input("Search team or matchup", value="", placeholder="Duke, Siena, Kentucky vs Texas...")

filtered = edges[
    edges["region"].isin(region_filter)
    & edges["round_name"].isin(round_filter)
    & edges["data_quality"].isin(quality_filter)
    & edges["pick_grade"].isin(grade_filter)
].copy()
if search_term.strip():
    search_value = search_term.strip().lower()
    filtered = filtered[
        filtered["team_a_name"].str.lower().str.contains(search_value)
        | filtered["team_b_name"].str.lower().str.contains(search_value)
        | filtered["recommended_team"].str.lower().str.contains(search_value)
        | (filtered["team_a_name"] + " vs " + filtered["team_b_name"]).str.lower().str.contains(search_value)
    ]
filtered["abs_spread_edge"] = filtered["spread_edge"].abs()
filtered["abs_market_edge"] = filtered["market_edge"].abs()

sort_choice = st.selectbox(
    "Sort by",
    ["edge_score", "certainty_score", "abs_spread_edge", "abs_market_edge", "leverage_score", "recommended_prob"],
    index=0,
)
ascending = False
filtered = filtered.sort_values(sort_choice, ascending=ascending)

top_cols = st.columns(2)
top_cols[0].metric("Rows", len(filtered))
top_cols[1].metric("A Grades", int((filtered["pick_grade"] == "A").sum()))
top_cols_b = st.columns(2)
top_cols_b[0].metric("Avg Edge Score", f"{(filtered['edge_score'].mean() if not filtered.empty else 0.0):.1f}")
top_cols_b[1].metric("Upset Targets", int(filtered["upset_flag"].sum()))

if filtered.empty:
    st.info("No rows match the current filters.")
else:
    st.markdown(
        "<div class='codex-section-note'>This board now ranks disagreements by magnitude, not sign, so the biggest model-vs-market gaps stay on top regardless of which side the edge points toward.</div>",
        unsafe_allow_html=True,
    )
    insight_cols = st.columns(3)
    safest_pick = filtered.sort_values(["recommended_prob", "certainty_score"], ascending=False).iloc[0]
    biggest_gap = filtered.sort_values("abs_market_edge", ascending=False).iloc[0]
    best_upset = filtered[filtered["upset_flag"]].sort_values(["recommended_prob", "leverage_score"], ascending=False).head(1)
    insight_cols[0].metric("Safest Board Pick", safest_pick["recommended_team"])
    insight_cols[1].metric("Biggest Market Gap", biggest_gap["recommended_team"])
    insight_cols[2].metric("Top Upset", best_upset.iloc[0]["upset_team"] if not best_upset.empty else "None")
    st.subheader("Best Edges")
    st.dataframe(
        filtered[
            [
                "round_name",
                "team_a_name",
                "team_b_name",
                "recommended_team",
                "recommended_prob",
                "projected_team_a_score",
                "projected_team_b_score",
                "model_spread",
                "vegas_spread",
                "spread_edge",
                "abs_spread_edge",
                "certainty_score",
                "volatility_score",
                "market_edge",
                "abs_market_edge",
                "leverage_score",
                "edge_score",
                "pick_grade",
                "data_quality",
                "strategy_note",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Top Cards")
    for row in filtered.head(8).to_dict(orient="records"):
        with st.container(border=True):
            header_col, grade_col = st.columns([4, 1])
            header_col.subheader(f"{row['team_a_name']} vs {row['team_b_name']}")
            header_col.caption(f"{row['round_name']} | {row['region']}")
            grade_col.metric("Grade", row["pick_grade"])
            cols = st.columns(3)
            cols[0].metric("Pick", row["recommended_team"])
            cols[1].metric("Win Rate", f"{row['recommended_prob']:.1%}")
            cols[2].metric("Spread Edge", f"{row['spread_edge']:+.1f}")
            cols_b = st.columns(2)
            cols_b[0].metric("Edge Score", f"{row['edge_score']:.1f}")
            cols_b[1].metric("Data", row["data_quality"])
            st.markdown(
                f"**Projected Score:** {row['team_a_name']} {row['projected_team_a_score']:.0f} - "
                f"{row['projected_team_b_score']:.0f} {row['team_b_name']}"
            )
            st.caption(
                f"Certainty {row['certainty_score']:.2f} | Volatility {row['volatility_score']:.2f} | "
                f"Market edge {row['market_edge']:+.1%}"
            )
            st.caption(row["strategy_note"])
