from __future__ import annotations

import json
from datetime import date, datetime

import pandas as pd
import streamlit as st

from src.services.app_state import get_active_app_data
from src.services.results_service import compare_model_to_results, fetch_completed_results
from src.services.storage import BracketStorage, ModelPickStorage
from src.ui.theme import apply_theme, render_hero
from src.utils.bracket import advance_round, build_round_from_predictions


ROUND_ORDER = ["Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Championship"]


def apply_round_order(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or "round_name" not in frame.columns:
        return frame
    ordered = frame.copy()
    ordered["round_sort"] = ordered["round_name"].map({name: index for index, name in enumerate(ROUND_ORDER)}).fillna(len(ROUND_ORDER))
    sort_cols = ["round_sort"]
    if "game_id" in ordered.columns:
        sort_cols.append("game_id")
    ordered = ordered.sort_values(sort_cols).drop(columns=["round_sort"])
    return ordered


def scored_snapshot_frame(item: dict) -> pd.DataFrame:
    frame = pd.DataFrame(item.get("picks", []))
    if frame.empty:
        return frame
    if "pick_correct" not in frame.columns:
        frame["pick_correct"] = None
    return apply_round_order(frame)


def format_record(count: int, total: int) -> str:
    return f"{count}/{total}" if total else f"{count}/0"


def compare_saved_bracket_to_model(saved_item: dict, model_bracket: pd.DataFrame) -> pd.DataFrame:
    saved_frame = pd.DataFrame(saved_item.get("picks", []))
    if saved_frame.empty:
        return saved_frame
    model_lookup = model_bracket.set_index("game_id")
    comparison_rows: list[dict] = []
    for row in saved_frame.to_dict(orient="records"):
        compared = dict(row)
        compared["selected_pick"] = row["team_a_name"] if row.get("selected_team_id") == row.get("team_a_id") else row.get("team_b_name", "")
        if row["game_id"] in model_lookup.index:
            model_row = model_lookup.loc[row["game_id"]]
            model_team_id = model_row["recommended_team_id"]
            model_team_name = model_row["recommended_team"]
            compared["model_pick"] = model_team_name
            compared["matches_model"] = row.get("selected_team_id") == model_team_id
        else:
            compared["model_pick"] = ""
            compared["matches_model"] = None
        comparison_rows.append(compared)
    return pd.DataFrame(comparison_rows)


def build_full_model_bracket(app_data) -> pd.DataFrame:
    teams = app_data.bundle.teams
    rounds: list[pd.DataFrame] = []

    round64 = build_round_from_predictions(app_data.recommendations, teams, {})
    round64["selected_team_id"] = round64["recommended_team_id"]
    round64["recommended_team"] = round64.apply(
        lambda row: row["team_a_name"] if row["recommended_team_id"] == row["team_a_id"] else row["team_b_name"],
        axis=1,
    )
    rounds.append(round64)

    current = round64
    current_round = "Round of 64"
    while True:
        next_round = advance_round(current, teams, current_round)
        if next_round.empty:
            break
        next_round["selected_team_id"] = next_round["recommended_team_id"]
        next_round["recommended_team"] = next_round.apply(
            lambda row: row["team_a_name"] if row["recommended_team_id"] == row["team_a_id"] else row["team_b_name"],
            axis=1,
        )
        rounds.append(next_round)
        current = next_round
        current_round = next_round["round_name"].iloc[0]
        if current_round == "Championship":
            break

    full = pd.concat(rounds, ignore_index=True)
    if "recommended_team" not in full.columns:
        full["recommended_team"] = full.apply(
            lambda row: row["team_a_name"] if row["recommended_team_id"] == row["team_a_id"] else row["team_b_name"],
            axis=1,
        )
    return full


apply_theme()
render_hero(
    "Model Pick Tracker",
    "Track the model's full bracket, compare it to real completed games, and watch the bracket accuracy update each day.",
    pills=["Full Bracket", "Results", "Daily Updates"],
)

app_data = get_active_app_data()
storage = ModelPickStorage()
bracket_storage = BracketStorage()
today = date.today()
start_default = date(today.year, 3, 18)
full_bracket = apply_round_order(build_full_model_bracket(app_data))

controls = st.columns([1.6, 1.6, 1.2, 2.6])
round_filter = controls[0].multiselect(
    "Round",
    ["All"] + list(full_bracket["round_name"].unique()),
    default=["All"],
)
status_filter = controls[1].multiselect(
    "Status",
    ["final", "pending", "dead"],
    default=["final", "pending", "dead"],
)
start_date = controls[2].date_input("Results from", value=start_default, max_value=today)
snapshot_name = controls[3].text_input("Snapshot name", value=f"model-track-{datetime.now().strftime('%m%d-%H%M')}")

comparison = compare_model_to_results(
    full_bracket,
    start_date.strftime("%Y%m%d"),
    today.strftime("%Y%m%d"),
)
comparison = apply_round_order(comparison)
completed_results = fetch_completed_results(start_date.strftime("%Y%m%d"), today.strftime("%Y%m%d"))

for column, default in {
    "pick_grade": "",
    "result_note": "",
    "strategy_note": "",
    "actual_winner": "",
    "actual_score": "",
}.items():
    if column not in comparison.columns:
        comparison[column] = default

all_comparison = comparison.copy()
if "All" not in round_filter:
    comparison = comparison[comparison["round_name"].isin(round_filter)]
comparison = comparison[comparison["result_status"].isin(status_filter)].copy()

final_rows = all_comparison[all_comparison["result_status"] == "final"]
correct_rows = final_rows[final_rows["pick_correct"] == True]
dead_rows = all_comparison[all_comparison["result_status"] == "dead"]
pending_rows = all_comparison[all_comparison["result_status"] == "pending"]
total_model_games = len(all_comparison)
filtered_model_games = len(comparison)

summary_cols = st.columns(6)
summary_cols[0].metric("Model Games", total_model_games)
summary_cols[1].metric("Final Results", len(final_rows))
summary_cols[2].metric("Correct Picks", format_record(len(correct_rows), total_model_games))
summary_cols[3].metric("Accuracy", f"{(len(correct_rows) / len(final_rows)):.1%}" if len(final_rows) else "n/a")
summary_cols[4].metric("Dead Future Picks", len(dead_rows))
summary_cols[5].metric("Pending Games", len(pending_rows), delta=f"Viewing {filtered_model_games}")

st.progress((len(correct_rows) / total_model_games) if total_model_games else 0.0, text=f"Model record so far: {format_record(len(correct_rows), total_model_games)} correct")

if final_rows.empty and not completed_results.empty:
    st.info(
        "Completed real-world results were found, but they do not line up with the main bracket games yet. "
        "That usually means only First Four play-ins are final so far."
    )

round_summary = (
    all_comparison.groupby("round_name")
    .agg(
        total_games=("game_id", "count"),
        final_games=("result_status", lambda values: int((pd.Series(values) == "final").sum())),
        correct_picks=("pick_correct", lambda values: int((pd.Series(values) == True).sum())),
        dead_games=("result_status", lambda values: int((pd.Series(values) == "dead").sum())),
    )
    .reset_index()
)
round_summary["round_sort"] = round_summary["round_name"].map({name: index for index, name in enumerate(ROUND_ORDER)})
round_summary = round_summary.sort_values("round_sort").drop(columns=["round_sort"])
round_summary["accuracy"] = round_summary.apply(
    lambda row: (row["correct_picks"] / row["final_games"]) if row["final_games"] else None,
    axis=1,
)
round_summary["correct_record"] = round_summary.apply(
    lambda row: format_record(int(row["correct_picks"]), int(row["total_games"])),
    axis=1,
)
round_summary["resolved_record"] = round_summary.apply(
    lambda row: format_record(int(row["final_games"]), int(row["total_games"])),
    axis=1,
)

st.subheader("Round Tracker")
if not round_summary.empty:
    for offset in range(0, len(round_summary), 3):
        card_cols = st.columns(min(3, len(round_summary) - offset))
        for inner_index, (_, row) in enumerate(round_summary.iloc[offset:offset + 3].iterrows()):
            card_cols[inner_index].metric(
                row["round_name"],
                row["correct_record"],
                f"{row['accuracy']:.1%}" if row["accuracy"] is not None else "pending",
            )
st.dataframe(
    round_summary[
        [
            "round_name",
            "correct_record",
            "resolved_record",
            "accuracy",
            "dead_games",
        ]
    ].rename(
        columns={
            "round_name": "Round",
            "correct_record": "Correct Picks",
            "resolved_record": "Resolved Games",
            "accuracy": "Accuracy",
            "dead_games": "Dead Picks",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

st.subheader("Full Bracket vs Real Results")
display = comparison.copy()
display["pick_correct"] = display["pick_correct"].map({True: "Yes", False: "No"}).fillna("Pending")
display["recommended_team"] = display.apply(
    lambda row: row["recommended_team"]
    if pd.notna(row.get("recommended_team")) and str(row.get("recommended_team")).strip() not in {"", "None"}
    else (row["team_a_name"] if row["recommended_team_id"] == row["team_a_id"] else row["team_b_name"]),
    axis=1,
)
display["pick_grade"] = display["pick_grade"].fillna("").replace("", "Model")
display["matchup"] = display["team_a_name"] + " vs " + display["team_b_name"]
display["model_pick_display"] = display["recommended_team"] + " (" + (display["recommended_prob"] * 100).round(1).astype(str) + "%)"
display = apply_round_order(display)
st.dataframe(
    display[
        [
            "round_name",
            "matchup",
            "model_pick_display",
            "pick_grade",
            "result_status",
            "actual_winner",
            "actual_score",
            "pick_correct",
            "result_note",
            "strategy_note",
        ]
    ].rename(
        columns={
            "round_name": "Round",
            "matchup": "Matchup",
            "model_pick_display": "Model Pick",
            "pick_grade": "Grade",
            "result_status": "Status",
            "actual_winner": "Actual Winner",
            "actual_score": "Final Score",
            "pick_correct": "Correct",
            "result_note": "Result Note",
            "strategy_note": "Model Note",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

if st.button("Save full bracket snapshot", type="primary"):
    storage.save(
        snapshot_name,
        comparison.to_dict(orient="records"),
        metadata={
            "results_from": start_date.isoformat(),
            "tracked_games": len(comparison),
            "final_games": len(final_rows),
            "correct_picks": len(correct_rows),
            "dead_games": len(dead_rows),
            "pending_games": len(pending_rows),
            "accuracy": round(len(correct_rows) / len(final_rows), 4) if len(final_rows) else None,
            "auto_updates_through": today.isoformat(),
        },
    )
    st.success("Full bracket snapshot saved.")

saved = storage.list_saved()
st.subheader("Saved Snapshots")
if not saved:
    st.info("No model snapshots saved yet.")
else:
    latest = saved[-1]
    latest_meta = latest.get("metadata", {})
    metric_cols = st.columns(5)
    metric_cols[0].metric("Saved Snapshots", len(saved))
    metric_cols[1].metric("Latest Snapshot", latest["name"])
    metric_cols[2].metric("Latest Saved At", latest["saved_at"])
    metric_cols[3].metric("Latest Accuracy", f"{latest_meta['accuracy']:.1%}" if latest_meta.get("accuracy") is not None else "n/a")
    metric_cols[4].metric("Latest Final Games", latest_meta.get("final_games", 0))

    for item in saved:
        frame = scored_snapshot_frame(item)
        with st.container(border=True):
            st.subheader(item["name"])
            st.caption(f"Saved at {item['saved_at']}")
            metadata = item.get("metadata", {})
            if metadata:
                accuracy_text = f"{metadata['accuracy']:.1%}" if metadata.get("accuracy") is not None else "n/a"
                st.caption(
                    f"Tracked {metadata.get('tracked_games', 0)} | Final {metadata.get('final_games', 0)} | "
                    f"Correct {metadata.get('correct_picks', 0)} | Dead {metadata.get('dead_games', 0)} | "
                    f"Pending {metadata.get('pending_games', 0)} | Accuracy {accuracy_text}"
                )
            st.dataframe(frame, use_container_width=True, hide_index=True)
            st.download_button(
                f"Export {item['name']}",
                data=json.dumps(item, indent=2),
                file_name=f"{item['name'].replace(' ', '_').lower()}.json",
                mime="application/json",
            )

saved_brackets = bracket_storage.list_saved()
st.subheader("Saved Brackets vs Model")
if not saved_brackets:
    st.info("No saved brackets yet.")
else:
    for item in saved_brackets:
        compared = apply_round_order(compare_saved_bracket_to_model(item, full_bracket))
        model_match_rows = compared[compared["matches_model"].notna()] if not compared.empty else compared
        match_count = int((model_match_rows["matches_model"] == True).sum()) if not model_match_rows.empty else 0
        total_count = len(model_match_rows)
        with st.container(border=True):
            st.subheader(item["name"])
            st.caption(f"Saved at {item['saved_at']}")
            metadata = item.get("metadata", {})
            if metadata.get("model_match_rate") is not None:
                st.caption(
                    f"Model agreement at save time: {metadata.get('model_match_count', 0)}/{metadata.get('model_match_total', 0)} "
                    f"({metadata['model_match_rate']:.1%})"
                )
            st.caption(
                f"Current agreement vs model tracker: {match_count}/{total_count} "
                f"({(match_count / total_count):.1%})" if total_count else "No overlapping games to compare."
            )
            if not compared.empty:
                display_bracket = compared.copy()
                display_bracket["matches_model"] = display_bracket["matches_model"].map({True: "Yes", False: "No"}).fillna("n/a")
                st.dataframe(
                    display_bracket[
                        [
                            "round_name",
                            "team_a_name",
                            "team_b_name",
                            "model_pick",
                            "selected_pick",
                            "matches_model",
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
