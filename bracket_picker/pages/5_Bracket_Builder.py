from __future__ import annotations

import streamlit as st
from datetime import date

from src.config import DEFAULT_RANDOM_SEED
from src.services.app_state import get_active_app_data, get_default_simulation_results
from src.services.players_service import players_for_team_name
from src.services.results_service import apply_completed_team_name_updates, completed_matchup_winner, fetch_completed_results
from src.services.storage import BracketStorage
from src.ui.theme import apply_theme, render_hero
from src.utils.bracket import advance_round, build_round_from_predictions, flatten_picks


BASELINE_SIMULATION_RUNS = 500
DEEP_SIMULATION_RUNS = 2500


def row_matches_search(row: dict, search_value: str) -> bool:
    if not search_value:
        return True
    haystacks = [
        row["team_a_name"],
        row["team_b_name"],
        f"{row['team_a_name']} vs {row['team_b_name']}",
        row.get("round_name", ""),
        row.get("region", ""),
    ]
    return any(search_value in str(value).lower() for value in haystacks)


def render_builder_overview(recommendations, sim_lookup):
    top_champs = sim_lookup.sort_values("Champion", ascending=False).head(6)[["team_name", "Champion", "Final Four"]]
    upset_targets = recommendations[recommendations["upset_flag"]].sort_values("recommended_prob", ascending=False).head(6)
    fragile_favorites = recommendations[
        (recommendations["recommended_team_id"] == recommendations["team_a_id"]) & (recommendations["recommended_prob"] < 0.64)
    ].sort_values("recommended_prob").head(6)

    col1, col2, col3 = st.columns(3)
    col1.subheader("Best Title Picks")
    col1.dataframe(top_champs, use_container_width=True, hide_index=True)
    col2.subheader("Best Upset Shots")
    col2.dataframe(
        upset_targets[["upset_team", "recommended_prob", "confidence_tier"]] if not upset_targets.empty else upset_targets,
        use_container_width=True,
        hide_index=True,
    )
    col3.subheader("Fragile Favorites")
    col3.dataframe(
        fragile_favorites[["team_a_name", "team_b_name", "recommended_prob", "risk_level"]],
        use_container_width=True,
        hide_index=True,
    )


def team_outlook(team_id: str, sim_lookup):
    if team_id not in sim_lookup.index:
        return {"Champion": 0.0, "Final Four": 0.0, "Elite 8": 0.0}
    row = sim_lookup.loc[team_id]
    return {
        "Champion": float(row.get("Champion", 0.0)),
        "Final Four": float(row.get("Final Four", 0.0)),
        "Elite 8": float(row.get("Elite 8", 0.0)),
    }


def render_pick_round(round_df, title: str, sim_lookup, results_df, search_value: str = "", show_players: bool = False, compact_mode: bool = False):
    if round_df.empty:
        return round_df, 0

    st.subheader(title)
    updated = round_df.copy()
    for row in updated.to_dict(orient="records"):
        default_id = row["selected_team_id"] or row["recommended_team_id"]
        updated.loc[updated["game_id"] == row["game_id"], "selected_team_id"] = default_id
    visible_count = 0
    st.caption(f"Showing {sum(1 for row in updated.to_dict(orient='records') if row_matches_search(row, search_value))} of {len(updated)} games in this round.")
    for row in updated.to_dict(orient="records"):
        if not row_matches_search(row, search_value):
            continue
        visible_count += 1
        team_a_outlook = team_outlook(row["team_a_id"], sim_lookup)
        team_b_outlook = team_outlook(row["team_b_id"], sim_lookup)
        recommended_id = row["recommended_team_id"]
        recommended_name = row["team_a_name"] if recommended_id == row["team_a_id"] else row["team_b_name"]
        recommended_outlook = team_a_outlook if recommended_id == row["team_a_id"] else team_b_outlook
        default_id = row["selected_team_id"] or recommended_id
        options = {
            row["team_a_name"]: row["team_a_id"],
            row["team_b_name"]: row["team_b_id"],
        }
        actual_winner_name = completed_matchup_winner(row["team_a_name"], row["team_b_name"], results_df)
        locked_pick_id = None
        if actual_winner_name == row["team_a_name"]:
            locked_pick_id = row["team_a_id"]
        elif actual_winner_name == row["team_b_name"]:
            locked_pick_id = row["team_b_id"]
        if locked_pick_id:
            default_id = locked_pick_id
            updated.loc[updated["game_id"] == row["game_id"], "selected_team_id"] = locked_pick_id

        with st.container(border=True):
            logo_col, headline_col, info_col = st.columns([0.8, 3, 2])
            logo_url = team_lookup.loc[recommended_id, "logo_url"] if recommended_id in team_lookup.index else ""
            if logo_url:
                logo_col.image(logo_url, width=80)
            headline_col.markdown(f"**{row['team_a_name']} ({row['team_a_seed']}) vs {row['team_b_name']} ({row['team_b_seed']})**")
            status_label = "Locked final" if locked_pick_id else f"{row['confidence_tier']} | {row['risk_level']}"
            info_col.caption(status_label)

            metric_row_one = st.columns(2)
            metric_row_one[0].metric("Model Pick", recommended_name)
            metric_row_one[1].metric("Pick Win Rate", f"{row['recommended_prob']:.1%}")
            metric_row_two = st.columns(2)
            metric_row_two[0].metric("Model Spread", f"{row['model_spread']:+.1f}")
            metric_row_two[1].metric("Title Equity", f"{recommended_outlook['Champion']:.1%}")
            st.markdown(
                f"**Projected Score:** {row['team_a_name']} {row['projected_team_a_score']:.0f} - "
                f"{row['projected_team_b_score']:.0f} {row['team_b_name']}"
            )
            if not compact_mode:
                spread_cols = st.columns(3)
                spread_cols[0].metric("Fair Spread", f"{row['blended_spread']:+.1f}")
                spread_cols[1].metric("Vegas Spread", f"{row['vegas_spread']:+.1f}")
                spread_cols[2].metric("Spread Edge", f"{row['spread_edge']:+.1f}")
                leverage_cols = st.columns(3)
                leverage_cols[0].metric("Leverage", f"{row['leverage_score']:+.1%}")
                leverage_cols[1].metric("Confidence", row["confidence_tier"])
                leverage_cols[2].metric("Proj Total", f"{row['projected_total']:.1f}")

                st.caption(row["strategy_note"] or "Use title equity and confidence together: lock the strong favorites, save upset shots for games with real win equity.")
                if row.get("upset_flag"):
                    st.warning(f"Upset target: {row['upset_team']} is the best contrarian look in this matchup.")

                st.caption(
                    f"{row['team_a_name']}: Final Four {team_a_outlook['Final Four']:.1%}, title {team_a_outlook['Champion']:.1%} | "
                    f"{row['team_b_name']}: Final Four {team_b_outlook['Final Four']:.1%}, title {team_b_outlook['Champion']:.1%}"
                )
            if show_players:
                watch_a = players_for_team_name(row["team_a_name"])
                watch_b = players_for_team_name(row["team_b_name"])
            else:
                watch_a = []
                watch_b = []
            if show_players and (watch_a or watch_b):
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

            if locked_pick_id:
                locked_team = row["team_a_name"] if locked_pick_id == row["team_a_id"] else row["team_b_name"]
                st.success(f"Locked pick: {locked_team} already won this game in real life.")
            else:
                selected_label = st.radio(
                    f"{title} pick - {row['game_id']}",
                    list(options.keys()),
                    index=0 if default_id == row["team_a_id"] else 1,
                    key=row["game_id"],
                    horizontal=True,
                    label_visibility="collapsed",
                )
                updated.loc[updated["game_id"] == row["game_id"], "selected_team_id"] = options[selected_label]

    if visible_count == 0:
        st.caption("No games in this round match the current search.")
    return updated, visible_count


apply_theme()
render_hero(
    "Bracket Builder",
    "Build a sharper bracket with live-odds context, KenPom-driven strength, and simulation-backed guidance.",
    pills=["Guided Picks", "Title Equity"],
)

app_data = get_active_app_data()
today = date.today()
results_df = fetch_completed_results(f"{today.year}0318", today.strftime("%Y%m%d"))
teams = apply_completed_team_name_updates(app_data.bundle.teams, results_df)
team_lookup = teams.set_index("team_id")
recommendations = app_data.recommendations.copy()
team_name_lookup = teams.set_index("team_id")["team_name"].to_dict()
recommendations["team_a_name"] = recommendations["team_a_id"].map(team_name_lookup).fillna(recommendations["team_a_name"])
recommendations["team_b_name"] = recommendations["team_b_id"].map(team_name_lookup).fillna(recommendations["team_b_name"])
recommendations["recommended_team"] = recommendations["recommended_team_id"].map(team_name_lookup).fillna(recommendations["recommended_team"])
search_controls = st.columns([4, 1.2])
search_term = search_controls[0].text_input(
    "Search team or matchup",
    value="",
    placeholder="Duke, Siena, Kentucky vs Texas...",
    key="builder_search",
)
if search_controls[1].button("Clear search", use_container_width=True):
    st.session_state["builder_search"] = ""
    st.rerun()
search_value = search_term.strip().lower()
show_only_matches = st.checkbox("Only show matching games", value=False)
if search_value:
    if show_only_matches:
        st.info("Search is hiding non-matching games. Turn off `Only show matching games` to keep the full bracket visible while you search.")
    else:
        st.caption("Search is active, but the full bracket remains visible.")

if "bracket_picks" not in st.session_state:
    st.session_state.bracket_picks = {}
if "builder_guidance_runs" not in st.session_state:
    st.session_state.builder_guidance_runs = BASELINE_SIMULATION_RUNS

top_actions = st.columns([1, 1, 3])
if top_actions[0].button("Autofill model picks"):
    st.session_state.bracket_picks = {
        row["game_id"]: row["recommended_team_id"] for row in recommendations.to_dict(orient="records")
    }
if top_actions[1].button("Clear picks"):
    st.session_state.bracket_picks = {}
if top_actions[2].button("Load deeper guidance"):
    st.session_state.builder_guidance_runs = DEEP_SIMULATION_RUNS
top_actions[2].caption(
    f"Guidance uses a cached {st.session_state.builder_guidance_runs:,}-run Monte Carlo baseline with seed {DEFAULT_RANDOM_SEED}. "
    "Use the button for a heavier pass."
)

view_controls = st.columns(2)
show_players = view_controls[0].checkbox("Load players to watch", value=False)
compact_mode = view_controls[1].checkbox("Compact view", value=False)
if not show_players:
    st.caption("Players to Watch is off by default to keep the builder responsive. Turn it on only when you want scouting details.")

with st.expander("How to use the builder", expanded=False):
    st.write(
        "Treat high-confidence favorites as bracket anchors, then use leverage, projected scores, and title equity "
        "to decide where your upset shots are worth the risk."
    )

with st.spinner("Loading guidance..."):
    advancement_df, _ = get_default_simulation_results(
        app_data.bundle.teams.to_csv(index=False),
        app_data.bundle.games.to_csv(index=False),
        app_data.bundle.odds.to_csv(index=False),
        runs=st.session_state.builder_guidance_runs,
        seed=DEFAULT_RANDOM_SEED,
    )
sim_lookup = advancement_df.set_index("team_id")

render_builder_overview(recommendations, advancement_df)

round64 = build_round_from_predictions(recommendations, teams, st.session_state.bracket_picks)
round64, round64_visible = render_pick_round(
    round64,
    "Round of 64",
    sim_lookup,
    results_df,
    search_value=search_value if show_only_matches else "",
    show_players=show_players,
    compact_mode=compact_mode,
)
for row in round64.to_dict(orient="records"):
    st.session_state.bracket_picks[row["game_id"]] = row["selected_team_id"]

round64["selected_team_id"] = round64["game_id"].map(st.session_state.bracket_picks)
round32, round32_visible = render_pick_round(
    advance_round(round64, teams, "Round of 64"),
    "Round of 32",
    sim_lookup,
    results_df,
    search_value=search_value if show_only_matches else "",
    show_players=show_players,
    compact_mode=compact_mode,
)
sweet16, sweet16_visible = render_pick_round(
    advance_round(round32, teams, "Round of 32"),
    "Sweet 16",
    sim_lookup,
    results_df,
    search_value=search_value if show_only_matches else "",
    show_players=show_players,
    compact_mode=compact_mode,
) if not round32.empty else (round32, 0)
elite8, elite8_visible = render_pick_round(
    advance_round(sweet16, teams, "Sweet 16"),
    "Elite 8",
    sim_lookup,
    results_df,
    search_value=search_value if show_only_matches else "",
    show_players=show_players,
    compact_mode=compact_mode,
) if not sweet16.empty else (sweet16, 0)
final4, final4_visible = render_pick_round(
    advance_round(elite8, teams, "Elite 8"),
    "Final Four",
    sim_lookup,
    results_df,
    search_value=search_value if show_only_matches else "",
    show_players=show_players,
    compact_mode=compact_mode,
) if not elite8.empty else (elite8, 0)
title_game, title_visible = render_pick_round(
    advance_round(final4, teams, "Final Four"),
    "Championship",
    sim_lookup,
    results_df,
    search_value=search_value if show_only_matches else "",
    show_players=show_players,
    compact_mode=compact_mode,
) if not final4.empty else (final4, 0)

round_summary_cols = st.columns(6)
round_summary_cols[0].metric("R64", f"{round64_visible}/{len(round64)}")
round_summary_cols[1].metric("R32", f"{round32_visible}/{len(round32)}" if not round32.empty else "0/0")
round_summary_cols[2].metric("S16", f"{sweet16_visible}/{len(sweet16)}" if not sweet16.empty else "0/0")
round_summary_cols[3].metric("E8", f"{elite8_visible}/{len(elite8)}" if not elite8.empty else "0/0")
round_summary_cols[4].metric("F4", f"{final4_visible}/{len(final4)}" if not final4.empty else "0/0")
round_summary_cols[5].metric("CH", f"{title_visible}/{len(title_game)}" if not title_game.empty else "0/0")

all_rounds = [round64, round32, sweet16, elite8, final4, title_game]
picks = flatten_picks(all_rounds)
champion_id = None
champion_name = None

if picks and not title_game.empty:
    champion_id = title_game["selected_team_id"].iloc[0]
    if champion_id:
        champion_name = team_lookup.loc[champion_id, "team_name"]
        champion_outlook = team_outlook(champion_id, sim_lookup)
        st.success(
            f"Champion: {champion_name} | simulated title odds {champion_outlook['Champion']:.1%} | "
            f"Final Four rate {champion_outlook['Final Four']:.1%}"
        )

storage = BracketStorage()
save_name = st.text_input("Bracket name", value="my-bracket")
if st.button("Save bracket"):
    model_lookup = {row["game_id"]: row["recommended_team_id"] for row in flatten_picks(all_rounds)}
    matched_games = [pick for pick in picks if pick["game_id"] in model_lookup]
    model_matches = sum(1 for pick in matched_games if pick["selected_team_id"] == model_lookup[pick["game_id"]])
    storage.save(
        save_name,
        picks,
        metadata={
            "saved_from": "bracket_builder",
            "model_match_count": model_matches,
            "model_match_total": len(matched_games),
            "model_match_rate": round(model_matches / len(matched_games), 4) if matched_games else None,
            "guidance_runs": st.session_state.builder_guidance_runs,
            "champion_id": champion_id if picks and not title_game.empty else None,
            "champion_name": champion_name if picks and not title_game.empty and champion_id else None,
        },
    )
    st.success("Bracket saved.")

with st.expander("Selected Picks Table", expanded=False):
    st.dataframe(picks, use_container_width=True, hide_index=True)
