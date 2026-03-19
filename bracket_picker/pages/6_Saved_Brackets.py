from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src.services.app_state import get_active_app_data
from src.services.storage import BracketStorage
from src.ui.theme import apply_theme, render_hero
from src.utils.bracket import build_full_model_bracket

ROUND_ORDER = ["Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Championship"]


def apply_round_order(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or "round_name" not in frame.columns:
        return frame
    ordered = frame.copy()
    ordered["round_sort"] = ordered["round_name"].map({name: index for index, name in enumerate(ROUND_ORDER)}).fillna(len(ROUND_ORDER))
    sort_cols = ["round_sort"]
    if "game_id" in ordered.columns:
        sort_cols.append("game_id")
    return ordered.sort_values(sort_cols).drop(columns=["round_sort"])


def compare_saved_bracket_to_model(saved_frame: pd.DataFrame, model_bracket: pd.DataFrame) -> pd.DataFrame:
    if saved_frame.empty:
        return saved_frame
    model_lookup = model_bracket.set_index("game_id")
    comparison_rows: list[dict] = []
    for row in saved_frame.to_dict(orient="records"):
        compared = dict(row)
        compared["selected_pick"] = row["team_a_name"] if row.get("selected_team_id") == row.get("team_a_id") else row.get("team_b_name", "")
        if row["game_id"] in model_lookup.index:
            model_row = model_lookup.loc[row["game_id"]]
            compared["model_pick"] = model_row["recommended_team"]
            compared["matches_model"] = row.get("selected_team_id") == model_row["recommended_team_id"]
        else:
            compared["model_pick"] = ""
            compared["matches_model"] = None
        comparison_rows.append(compared)
    return apply_round_order(pd.DataFrame(comparison_rows))


def round_agreement_summary(compared: pd.DataFrame) -> pd.DataFrame:
    if compared.empty or "round_name" not in compared.columns:
        return pd.DataFrame()
    summary = (
        compared.groupby("round_name")
        .agg(
            total_games=("game_id", "count"),
            matched_games=("matches_model", lambda values: int((pd.Series(values) == True).sum())),
        )
        .reset_index()
    )
    summary["agreement_record"] = summary.apply(
        lambda row: f"{int(row['matched_games'])}/{int(row['total_games'])}",
        axis=1,
    )
    summary["agreement_rate"] = summary.apply(
        lambda row: (row["matched_games"] / row["total_games"]) if row["total_games"] else None,
        axis=1,
    )
    summary["round_sort"] = summary["round_name"].map({name: index for index, name in enumerate(ROUND_ORDER)}).fillna(len(ROUND_ORDER))
    return summary.sort_values("round_sort").drop(columns=["round_sort"])


apply_theme()
render_hero(
    "Saved Brackets",
    "Review saved cards, revisit champions, and export your bracket builds.",
    pills=["Archive", "Exports"],
)

storage = BracketStorage()
saved = storage.list_saved()
app_data = get_active_app_data()
model_bracket = build_full_model_bracket(app_data.recommendations, app_data.bundle.teams)

if not saved:
    st.info("No saved brackets yet.")
else:
    latest = saved[-1]
    header_cols = st.columns(3)
    header_cols[0].metric("Saved Brackets", len(saved))
    header_cols[1].metric("Latest Save", latest["name"])
    header_cols[2].metric("Latest Timestamp", latest["saved_at"])
    st.markdown(
        "<div class='codex-section-note'>Saved entries now keep builder metadata when available, so you can quickly see champion choice and model-agreement without reopening the bracket builder.</div>",
        unsafe_allow_html=True,
    )
    for item in saved:
        with st.container(border=True):
            frame = apply_round_order(pd.DataFrame(item["picks"]))
            metadata = item.get("metadata", {})
            champion_name = metadata.get("champion_name", "")
            if not frame.empty and {"round_name", "selected_team_id", "team_a_name", "team_b_name", "team_a_id", "team_b_id"}.issubset(frame.columns):
                title_rows = frame[frame["round_name"] == "Championship"]
                if not title_rows.empty:
                    title_row = title_rows.iloc[-1]
                    champion_name = title_row["team_a_name"] if title_row["selected_team_id"] == title_row["team_a_id"] else title_row["team_b_name"]
            compared = compare_saved_bracket_to_model(frame, model_bracket)
            compared_rows = compared[compared["matches_model"].notna()] if not compared.empty else compared
            match_count = int((compared_rows["matches_model"] == True).sum()) if not compared_rows.empty else 0
            total_count = len(compared_rows)
            agreement_by_round = round_agreement_summary(compared_rows)

            st.subheader(item["name"])
            st.caption(f"Saved at {item['saved_at']}")
            action_cols = st.columns([4, 1])
            if action_cols[1].button("Delete", key=f"delete_{item['name']}", use_container_width=True):
                deleted = storage.delete(item["name"])
                if deleted:
                    st.success(f"Deleted {item['name']}.")
                    st.rerun()
                st.error("Could not delete that saved bracket.")
            summary_cols = st.columns(4)
            summary_cols[0].metric("Champion", champion_name or "n/a")
            summary_cols[1].metric("Picks", len(frame))
            summary_cols[2].metric("Model Match", f"{match_count}/{total_count}" if total_count else "n/a")
            summary_cols[3].metric("Agreement", f"{(match_count / total_count):.1%}" if total_count else "n/a")

            tabs = st.tabs(["Overview", "Picks", "Compare vs Model"])
            with tabs[0]:
                if agreement_by_round.empty:
                    st.info("No round-by-round comparison is available for this bracket yet.")
                else:
                    overview_cols = st.columns(min(3, len(agreement_by_round)))
                    for index, (_, row) in enumerate(agreement_by_round.head(3).iterrows()):
                        overview_cols[index].metric(
                            row["round_name"],
                            row["agreement_record"],
                            f"{row['agreement_rate']:.1%}",
                        )
                    st.dataframe(
                        agreement_by_round[["round_name", "agreement_record", "agreement_rate"]].rename(
                            columns={
                                "round_name": "Round",
                                "agreement_record": "Correct / Total",
                                "agreement_rate": "Agreement",
                            }
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )
                st.download_button(
                    f"Export {item['name']}",
                    data=json.dumps(item, indent=2),
                    file_name=f"{item['name'].replace(' ', '_').lower()}.json",
                    mime="application/json",
                )
            with tabs[1]:
                picks_display = frame.copy()
                picks_display["selected_pick"] = picks_display.apply(
                    lambda row: row["team_a_name"] if row.get("selected_team_id") == row.get("team_a_id") else row.get("team_b_name", ""),
                    axis=1,
                )
                st.dataframe(
                    picks_display[
                        [
                            "round_name",
                            "team_a_name",
                            "team_b_name",
                            "selected_pick",
                        ]
                    ].rename(
                        columns={
                            "round_name": "Round",
                            "team_a_name": "Team A",
                            "team_b_name": "Team B",
                            "selected_pick": "Saved Pick",
                        }
                    ),
                    use_container_width=True,
                    hide_index=True,
                )
            with tabs[2]:
                if compared.empty:
                    st.info("No overlapping picks to compare.")
                else:
                    compared_display = compared.copy()
                    compared_display["matches_model"] = compared_display["matches_model"].map({True: "Yes", False: "No"}).fillna("n/a")
                    st.dataframe(
                        compared_display[
                            [
                                "round_name",
                                "team_a_name",
                                "team_b_name",
                                "selected_pick",
                                "model_pick",
                                "matches_model",
                            ]
                        ].rename(
                            columns={
                                "round_name": "Round",
                                "team_a_name": "Team A",
                                "team_b_name": "Team B",
                                "selected_pick": "Saved Pick",
                                "model_pick": "Model Pick",
                                "matches_model": "Matches",
                            }
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )
