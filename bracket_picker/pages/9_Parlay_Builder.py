from __future__ import annotations

import streamlit as st

from src.services.app_state import get_active_app_data
from src.strategy.parlay import (
    ASSUMED_SPREAD_ODDS,
    ASSUMED_TOTAL_ODDS,
    build_leg_board,
    expand_combo_details,
    payout_from_decimal,
    return_from_decimal,
    search_best_parlays,
)
from src.ui.theme import apply_theme, render_hero


def render_panel(title: str, body: str, kicker: str = ""):
    kicker_html = f"<div class='codex-kicker'>{kicker}</div>" if kicker else ""
    st.markdown(
        f"""
        <div class="codex-panel">
            {kicker_html}
            <h3>{title}</h3>
            <p>{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_highlight_card(column, title: str, row):
    column.markdown(
        f"""
        <div class="codex-panel">
            <div class="codex-kicker">{title}</div>
            <h3>{row['bet_label']}</h3>
            <p>{row['bet_type']} | {row['team_a_name']} vs {row['team_b_name']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_stat_grid(items: list[tuple[str, str]], columns_per_row: int = 4):
    if not items:
        return
    for offset in range(0, len(items), columns_per_row):
        row_items = items[offset:offset + columns_per_row]
        cols = st.columns(len(row_items))
        for index, (label, value) in enumerate(row_items):
            cols[index].metric(label, value)


def render_mix_breakdown(board):
    mix = board.groupby("bet_type").agg(
        legs=("leg_id", "count"),
        avg_prob=("recommended_prob", "mean"),
        avg_ev=("single_ev", "mean"),
    ).reset_index()
    st.dataframe(mix, use_container_width=True, hide_index=True)


def render_summary_metrics(combo: dict, stake: float):
    to_win = payout_from_decimal(float(combo["combined_decimal_odds"]), stake)
    total_return = return_from_decimal(float(combo["combined_decimal_odds"]), stake)
    render_stat_grid(
        [
            ("Legs", str(combo["legs"])),
            ("Parlay Odds", f"{int(combo['combined_american_odds']):+d}"),
            ("Hit Rate", f"{combo['hit_probability']:.1%}"),
            ("Expected Value", f"{combo['expected_value']:+.2f}"),
            ("Avg Edge", f"{combo['average_edge']:+.1%}"),
            ("Score", f"{combo['score']:.1f}"),
            (f"${stake:.0f} To Win", f"${to_win:,.2f}"),
            ("Total Return", f"${total_return:,.2f}"),
        ]
    )


def render_leg_cards(legs_df, logo_lookup):
    for row in legs_df.to_dict(orient="records"):
        with st.container(border=True):
            top_col, odds_col = st.columns([4, 2])
            logo = logo_lookup.get(row["bet_team_id"], "")
            if logo:
                top_col.image(logo, width=80)
            top_col.subheader(row["bet_label"])
            top_col.caption(f"{row['team_a_name']} vs {row['team_b_name']} | {row['odds_source']}")
            odds_col.metric("Bet Type", row["bet_type"])
            odds_col.metric("Odds", f"{int(row['leg_price']):+d}")

            metrics_row = st.columns(2)
            metrics_row[0].metric("Model Win Rate", f"{row['recommended_prob']:.1%}")
            metrics_row[1].metric("Market Implied", f"{row['market_prob_for_pick']:.1%}")
            metrics_row_b = st.columns(2)
            metrics_row_b[0].metric("Value Edge", f"{row['value_edge']:+.1%}")
            metrics_row_b[1].metric("Single EV", f"{row['single_ev']:+.2f}")

            if row["bet_type"] == "Spread":
                st.caption(
                    f"Model spread {row['model_spread']:+.1f} | Fair spread {row['blended_spread']:+.1f} | "
                    f"Vegas spread {row['vegas_spread']:+.1f} | Spread edge {row['spread_edge']:+.1f}"
                )
            elif row["bet_type"] == "Total":
                st.caption(
                    f"Projected total {row['projected_total']:.1f} | Market total {row['over_under']:.1f} | "
                    f"Total gap {row['projected_total'] - row['over_under']:+.1f}"
                )
            else:
                st.caption(
                    f"Volatility {row['volatility_score']:.2f} | Spread edge {row['spread_edge']:+.1f} | "
                    f"Confidence {row['confidence_tier']}"
                )
            st.write(row["strategy_note"])


def render_combo_results(tab, style: str, style_note: str, board, stake: float, pool_size: int, min_legs: int, max_legs: int, logo_lookup, required_team_id: str | None = None):
    with tab:
        with st.spinner(f"Searching {style} combinations..."):
            candidate_pool, results_df = search_best_parlays(
                board,
                style=style,
                min_legs=min_legs,
                max_legs=max_legs,
                pool_size=min(pool_size, len(board)),
                top_k=8,
                required_team_id=required_team_id,
            )
        if results_df.empty:
            st.info("No combos cleared the filter thresholds.")
            return

        best_combo = results_df.iloc[0]
        best_to_win = payout_from_decimal(float(best_combo["combined_decimal_odds"]), stake)
        best_return = return_from_decimal(float(best_combo["combined_decimal_odds"]), stake)
        combo_type_counts = expand_combo_details(results_df.head(1), board)[0][1]["bet_type"].value_counts().to_dict()
        mix_summary = ", ".join(f"{count} {bet_type.lower()}" for bet_type, count in combo_type_counts.items())
        render_panel(
            f"Top {style.title()} Combo",
            f"{style_note} A ${stake:,.0f} stake wins ${best_to_win:,.2f} and returns ${best_return:,.2f} if it hits. "
            f"Current top mix: {mix_summary}.",
            kicker=f"{len(candidate_pool)}-Leg Search Pool",
        )
        for combo, legs_df in expand_combo_details(results_df, board):
            title = (
                f"{style.title()} combo | {combo['legs']} legs | {int(combo['combined_american_odds']):+d} | "
                f"${stake:.0f} wins ${payout_from_decimal(float(combo['combined_decimal_odds']), stake):,.2f}"
            )
            with st.expander(title, expanded=False):
                render_summary_metrics(combo, stake)
                render_leg_cards(legs_df, logo_lookup)


apply_theme()
render_hero(
    "Parlay Builder",
    "Search moneyline, spread, and total combos with model guidance, team-first parlay finding, and payout math.",
    pills=["Moneyline", "Spread", "Totals", "Best Plays"],
)
st.markdown(
    "<div class='codex-section-note'>Safe cards prioritize hit rate, value cards prioritize expected value, and ceiling cards prioritize payout. Because the current odds feed does not include ATS or total juice, spread and O/U legs still use a clearly labeled -110 assumption.</div>",
    unsafe_allow_html=True,
)

app_data = get_active_app_data()
teams = app_data.bundle.teams
team_options = ["No team focus"] + teams["team_name"].tolist()
team_name_to_id = teams.set_index("team_name")["team_id"].to_dict()
logo_lookup = teams.set_index("team_id")["logo_url"].to_dict()
leg_board = build_leg_board(app_data.recommendations, app_data.bundle.odds)

controls_top = st.columns(4)
min_legs = controls_top[0].slider("Min legs", min_value=2, max_value=5, value=2)
max_legs = controls_top[1].slider("Max legs", min_value=min_legs, max_value=6, value=max(3, min_legs))
pool_size = controls_top[2].slider("Candidate pool", min_value=8, max_value=20, value=14)
stake = controls_top[3].number_input("Stake ($)", min_value=1.0, max_value=10000.0, value=25.0, step=5.0)
controls_bottom = st.columns(3)
min_odds = controls_bottom[0].slider("Min odds", min_value=-600, max_value=-100, value=-250, step=10)
bet_type_filter = controls_bottom[1].multiselect("Bet type", sorted(leg_board["bet_type"].unique()), default=sorted(leg_board["bet_type"].unique()))
region_filter = controls_bottom[2].multiselect("Region", sorted(leg_board["region"].unique()), default=sorted(leg_board["region"].unique()))

focus_team_name = st.selectbox("Parlay Finder Team", team_options, index=0)
focus_team_id = None if focus_team_name == "No team focus" else team_name_to_id[focus_team_name]

filtered_board = leg_board[
    leg_board["region"].isin(region_filter)
    & leg_board["bet_type"].isin(bet_type_filter)
    & ((leg_board["leg_price"] >= min_odds) | (leg_board["leg_price"] > 0))
].copy()
if filtered_board.empty:
    st.info("No legs match the current filters.")
    st.stop()

summary_cols = st.columns(3)
summary_cols[0].metric("Legs In Pool", len(filtered_board))
summary_cols[1].metric("Positive EV Singles", int((filtered_board["single_ev"] > 0).sum()))
summary_cols[2].metric("Best Value Edge", f"{filtered_board['value_edge'].max():+.1%}")
summary_cols_b = st.columns(3)
summary_cols_b[0].metric("Best Single EV", f"{filtered_board['single_ev'].max():+.2f}")
summary_cols_b[1].metric("Spread Legs", int((filtered_board["bet_type"] == "Spread").sum()))
summary_cols_b[2].metric("Total Legs", int((filtered_board["bet_type"] == "Total").sum()))

st.caption(
    f"Odds filter: favorites shorter than {min_odds} are removed. Plus-money legs always stay available."
)

overview_col, mix_col = st.columns([2.2, 1.3])
overview_col.subheader("Board Notes")
overview_col.caption(
    "Moneylines are priced from the feed. Spread and total legs use conservative model-estimated probabilities against the market number, "
    "so ATS and O/U value are intentionally toned down instead of overrunning the whole board."
)
mix_col.subheader("Bet Mix")
render_mix_breakdown(filtered_board)

best_safe = filtered_board.sort_values(["safety_score", "recommended_prob"], ascending=False).iloc[0]
best_value = filtered_board.sort_values(["single_ev", "value_edge"], ascending=False).iloc[0]
best_upside = filtered_board.sort_values(["upside_score", "leg_price"], ascending=False).iloc[0]
style_cols = st.columns(3)
render_highlight_card(style_cols[0], "Safest Single", best_safe)
render_highlight_card(style_cols[1], "Best Value Single", best_value)
render_highlight_card(style_cols[2], "Best Ceiling Single", best_upside)
st.caption(
    "Quick read: the safest single is the highest-probability anchor, the best value single leads the board in modeled EV, and the ceiling single is the strongest long-payout option."
)

render_panel(
    "Stake Planner",
    f"Every combo below shows what a ${stake:,.0f} stake wins and returns. Spread and total legs use the model fair number versus the market line/total.",
    kicker="Money Calculator",
)
if "Spread" in bet_type_filter or "Total" in bet_type_filter:
    st.caption(
        f"Spread legs assume {ASSUMED_SPREAD_ODDS} and total legs assume {ASSUMED_TOTAL_ODDS} because the feed includes numbers but not ATS/O-U juice. "
        f"Those probabilities are model-estimated, not sportsbook-implied."
    )

top_singles = filtered_board.sort_values(["single_ev", "value_edge", "recommended_prob"], ascending=False).head(8).copy()
top_singles["stake_to_win"] = top_singles["decimal_odds"].map(lambda odds: payout_from_decimal(float(odds), stake))
top_singles["stake_return"] = top_singles["decimal_odds"].map(lambda odds: return_from_decimal(float(odds), stake))
st.subheader("Best Straight Plays")
st.dataframe(
    top_singles[
        [
            "bet_type",
            "bet_label",
            "team_a_name",
            "team_b_name",
            "leg_price",
            "recommended_prob",
            "value_edge",
            "single_ev",
            "stake_to_win",
            "stake_return",
            "pick_grade",
        ]
    ].rename(columns={"leg_price": "odds", "stake_to_win": f"${stake:.0f} to win", "stake_return": "return"}),
    use_container_width=True,
    hide_index=True,
)

if focus_team_id:
    team_board = filtered_board[filtered_board["related_team_ids"].map(lambda ids: focus_team_id in ids)].copy()
    st.subheader(f"Parlay Finder: {focus_team_name}")
    if team_board.empty:
        st.info("No compatible bets for that team under the current filters.")
    else:
        team_board["stake_to_win"] = team_board["decimal_odds"].map(lambda odds: payout_from_decimal(float(odds), stake))
        finder_col, bet_col = st.columns([1.6, 2.4])
        finder_col.metric("Compatible Bets", len(team_board))
        finder_col.metric("Best Team EV", f"{team_board['single_ev'].max():+.2f}")
        bet_col.dataframe(
            team_board[
                [
                    "bet_type",
                    "bet_label",
                    "leg_price",
                    "recommended_prob",
                    "value_edge",
                    "single_ev",
                    "stake_to_win",
                    "pick_grade",
                ]
            ].rename(columns={"leg_price": "odds", "stake_to_win": f"${stake:.0f} to win"}),
            use_container_width=True,
            hide_index=True,
        )

        finder_tabs = st.tabs(["Safe Team Parlays", "Value Team Parlays", "Ceiling Team Parlays"])
        render_combo_results(
            finder_tabs[0],
            "safe",
            "Higher hit rate, shorter card, lower ceiling.",
            filtered_board,
            stake,
            pool_size,
            min_legs,
            max_legs,
            logo_lookup,
            required_team_id=focus_team_id,
        )
        render_combo_results(
            finder_tabs[1],
            "value",
            "Best mix of model edge and positive EV.",
            filtered_board,
            stake,
            pool_size,
            min_legs,
            max_legs,
            logo_lookup,
            required_team_id=focus_team_id,
        )
        render_combo_results(
            finder_tabs[2],
            "upside",
            "Longer-shot payouts with more variance.",
            filtered_board,
            stake,
            pool_size,
            min_legs,
            max_legs,
            logo_lookup,
            required_team_id=focus_team_id,
        )

tabs = st.tabs(["Safe Parlays", "Value Parlays", "Ceiling Parlays", "Best Singles", "Leg Board"])

render_combo_results(
    tabs[0],
    "safe",
    "Higher hit rate, shorter card, lower ceiling.",
    filtered_board,
    stake,
    pool_size,
    min_legs,
    max_legs,
    logo_lookup,
)
render_combo_results(
    tabs[1],
    "value",
    "Best mix of model edge and positive EV.",
    filtered_board,
    stake,
    pool_size,
    min_legs,
    max_legs,
    logo_lookup,
)
render_combo_results(
    tabs[2],
    "upside",
    "Longer-shot payouts with more variance.",
    filtered_board,
    stake,
    pool_size,
    min_legs,
    max_legs,
    logo_lookup,
)

with tabs[3]:
    st.subheader("Best Single Plays")
    single_sort = st.selectbox(
        "Sort singles by",
        ["single_ev", "value_edge", "recommended_prob", "safety_score", "value_score", "upside_score"],
        index=0,
    )
    singles = filtered_board.sort_values(single_sort, ascending=False).copy()
    singles["stake_to_win"] = singles["decimal_odds"].map(lambda odds: payout_from_decimal(float(odds), stake))
    singles["stake_return"] = singles["decimal_odds"].map(lambda odds: return_from_decimal(float(odds), stake))
    st.dataframe(
        singles[
            [
                "bet_type",
                "bet_label",
                "team_a_name",
                "team_b_name",
                "leg_price",
                "recommended_prob",
                "market_prob_for_pick",
                "value_edge",
                "single_ev",
                "stake_to_win",
                "stake_return",
                "pick_grade",
                "strategy_note",
            ]
        ].rename(columns={"leg_price": "odds", "stake_to_win": f"${stake:.0f} to win", "stake_return": "return"}),
        use_container_width=True,
        hide_index=True,
    )

with tabs[4]:
    st.subheader("Leg Board")
    board_sort = st.selectbox(
        "Sort legs by",
        ["value_score", "safety_score", "upside_score", "single_ev", "value_edge", "recommended_prob"],
        index=0,
        key="parlay_leg_board_sort",
    )
    board = filtered_board.sort_values(board_sort, ascending=False).copy()
    board["stake_to_win"] = board["decimal_odds"].map(lambda odds: payout_from_decimal(float(odds), stake))
    st.dataframe(
        board[
            [
                "bet_type",
                "bet_label",
                "team_a_name",
                "team_b_name",
                "leg_price",
                "recommended_prob",
                "market_prob_for_pick",
                "value_edge",
                "single_ev",
                "stake_to_win",
                "model_spread",
                "blended_spread",
                "vegas_spread",
                "spread_edge",
                "projected_total",
                "over_under",
                "pick_grade",
            ]
        ].rename(columns={"leg_price": "odds", "stake_to_win": f"${stake:.0f} to win"}),
        use_container_width=True,
        hide_index=True,
    )
