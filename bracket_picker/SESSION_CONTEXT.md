# Session Context

Last updated: 2026-03-19

## Project

`Bracket Picker` is a Streamlit app for March Madness bracket decisions, matchup modeling, simulation, upset hunting, edge ranking, and parlay building.

Root: `C:\Users\jjpar\OneDrive\Documents\Playground\bracket_picker`

Run command:

```powershell
python -m streamlit run app.py --server.headless true --server.port 8501
```

Default local URL:

```text
http://localhost:8501
```

## Current App State

- The app is currently configured around the 2026 men's NCAA tournament field.
- Default data uses the real bracket field with ESPN-based first-round odds and KenPom merge support.
- KenPom top-50 data from the user's downloaded CSV is already integrated where team-name matching succeeds.
- The current cached app state version is `2026-bracket-v17-audit-players-round-order` in [src/services/app_state.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/services/app_state.py).
- Streamlit has been restarted repeatedly during development and is expected to run on port `8501`.

## Core Data + Modeling

Main model file: [src/models/matchup_model.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/models/matchup_model.py)

The matchup model currently produces:

- `model_spread`
- `blended_spread`
- `vegas_spread`
- `spread_edge`
- `model_prob`
- `vegas_prob`
- `final_prob`
- `recommended_prob`
- `certainty_score`
- `leverage_score`
- `market_edge`
- `disagreement_score`
- `volatility_score`
- `edge_score`
- `pick_grade`
- `data_quality`
- `projected_total`
- `projected_team_a_score`
- `projected_team_b_score`

Important behavior:

- `model_spread` is intended to stay independent of Vegas input.
- `blended_spread` is the practical fair line after blending model, market, and context.
- Projected scores and `projected_total` now come from a model-driven tempo/efficiency estimate instead of mirroring the market total.
- Later rounds inherit projected scores through [src/utils/bracket.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/utils/bracket.py).
- Matchups and Bracket Builder now surface `Players to Watch` using ESPN core player stats when a team can be matched to an ESPN team ID.

## Current Pages

- [app.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/app.py): home dashboard with board snapshot and workflow guidance.
- [pages/1_Data.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/1_Data.py): upload/reset data, source mix, odds QA.
- [pages/2_Matchups.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/2_Matchups.py): matchup cards, projected scores, spread comparison.
- [pages/3_Team_Comparison.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/3_Team_Comparison.py): head-to-head comparison with projected score and `Players to Watch`.
- [pages/4_Simulator.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/4_Simulator.py): Monte Carlo advancement and upset rates.
- [pages/5_Bracket_Builder.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/5_Bracket_Builder.py): guided bracket building with projected scores and title equity.
- [pages/6_Saved_Brackets.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/6_Saved_Brackets.py): saved bracket review/export.
- [pages/7_Upset_Board.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/7_Upset_Board.py): ranked upset looks with `Players to Watch`.
- [pages/8_Edges.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/8_Edges.py): sortable edge board.
- [pages/9_Parlay_Builder.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/9_Parlay_Builder.py): moneyline/spread/total parlay builder with stake calculator and team finder.
- [pages/10_Model_Pick_Tracker.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/10_Model_Pick_Tracker.py): build the model's full 63-game bracket, compare it against completed real results, and update status daily through the current date.
- [src/services/results_service.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/services/results_service.py): ESPN-based completed-results fetch and model-vs-results comparison logic.
- [src/services/players_service.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/services/players_service.py): ESPN athlete/team lookup for `Players to Watch`.

## Parlay Builder Status

Main files:

- [pages/9_Parlay_Builder.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/9_Parlay_Builder.py)
- [src/strategy/parlay.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/strategy/parlay.py)
- [pages/10_Model_Pick_Tracker.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/pages/10_Model_Pick_Tracker.py)
- [src/services/storage.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/services/storage.py)

Current behavior:

- Supports `Moneyline`, `Spread`, and `Total` legs.
- Spread legs are generated from the Vegas spread plus the model's `blended_spread`.
- Total legs are generated from the model `projected_total` versus the market `over_under`.
- Spread and total pricing currently assume standard `-110` because the odds feed does not include ATS or O/U juice.
- Stake calculator is live and shows payout/return for a chosen stake.
- Team finder is live: the user can pick a team and generate compatible parlays/bets that include at least one leg tied to that team.
- Combo search prevents multiple legs from the same game from appearing in one parlay.
- Spread probabilities were reworked to be more conservative and are shrunk toward neutral instead of being overly confident.
- Totals probabilities now have real variation because the model total is no longer just the market total.

Current spread-parlay guardrails:

- spread cover probabilities are clipped to a conservative band
- spread-heavy combos are penalized
- safe parlays do not allow spread-heavy domination
- duplicate-game combos are rejected

Current total/team-finder guardrails:

- totals are clipped to a conservative probability band
- total-heavy combos are penalized
- required-team parlays now force anchor-leg inclusion into the candidate pool
- elite chalk teams such as Duke now produce team-finder results instead of falling out of search

## UI / Theme Status

Shared theme: [src/ui/theme.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/src/ui/theme.py)

Recent global UI fixes:

- metric labels now wrap
- metric values scale down and wrap instead of clipping
- expander titles wrap
- dataframe cell/header wrapping is improved
- custom stat cards in Parlay Builder are more readable than the original compressed metric layout
- round-tracker tables are now explicitly sorted in bracket order instead of relying on raw dataframe order
- widget chips, tab labels, and long control text now wrap more reliably in the shared theme to reduce clipping across pages
- page containers now have slightly cleaner spacing, and the shared theme is doing more of the heavy lifting for long labels/tabs so card text is less likely to clip

## Tests / Verification

Current test files:

- [tests/test_data_service.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/tests/test_data_service.py)
- [tests/test_matchup_model.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/tests/test_matchup_model.py)
- [tests/test_model_spreads.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/tests/test_model_spreads.py)
- [tests/test_page_contracts.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/tests/test_page_contracts.py)
- [tests/test_parlay.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/tests/test_parlay.py)
- [tests/test_simulator.py](C:/Users/jjpar/OneDrive/Documents/Playground/bracket_picker/tests/test_simulator.py)

Known verification pattern used in this workspace:

- `python -m compileall app.py src pages tests`
- direct smoke scripts with `python -c` / inline Python
- HTTP check against `http://localhost:8501`
- live ESPN player-feed smoke checks for teams such as Duke, VCU, and Michigan State

Environment note:

- `pytest` is not installed in the current environment, so tests have been run by directly importing and executing the `test_...` functions.

## Known Assumptions / Gaps

- Spread legs still use assumed `-110` ATS pricing, not live spread juice.
- Total legs still use assumed `-110` O/U pricing, not live total juice.
- Some teams outside the KenPom top-50 rely on fallback metrics.
- First Four / unresolved bracket slots may still need manual refresh if the upstream field changes.
- Streamlit sometimes fails to relaunch on the first attempt in this environment; a second `Start-Process` launch has consistently worked.

## Recent Important Fixes

- Replaced placeholder field/team names with the real 2026 field.
- Fixed bracket builder recommendation-column errors.
- Fixed projected scores and threaded them into Team Comparison and Bracket Builder.
- Added real-money stake math to Parlay Builder.
- Added spread legs to Parlay Builder.
- Reworked spread parlay confidence after finding it was unrealistically strong.
- Added totals to the Parlay Builder and fixed the model so totals use a real model-driven total instead of echoing the market total.
- Added team-first parlay finding and fixed the search so anchor-team legs are guaranteed into candidate evaluation.
- Added a persistent model pick tracker page and storage path for saving filtered model-board snapshots.
- Upgraded the model pick tracker so it builds the model's full 63-game bracket, compares it against completed real-world games from ESPN, marks later picks as `pending` or `dead` as the real bracket diverges, and updates through the current day on each load.
- Added `Players to Watch` to matchup and bracket-builder game cards using ESPN player data and a weighted watch score based on scoring, rebounding, and assists.
- Extended `Players to Watch` into Team Comparison and Upset Board so more game-level pages carry scouting context.
- Fixed the home-page tab icon mojibake by switching to a clean Streamlit page icon token.
- Hardened the Data page so uploaded custom datasets without `data_source` or `odds_source` metadata do not crash the QA tables.
- Added explicit round ordering to tracker and saved-bracket comparison tables so later rounds do not jump ahead visually.
- Fixed a stats-display bug on the tracker page where summary accuracy and record totals were changing with filters instead of always reflecting the full bracket.
- Fixed the Edges page so model-vs-market disagreements are ranked by magnitude rather than accidentally pushing one sign of `market_edge` to the top.
- Improved Matchups page wording so Team A probability and recommended-pick probability are shown separately instead of implying they are the same number.
- Improved Simulator, Saved Brackets, Edges, and Parlay Builder with clearer explanatory notes and stronger page-level summaries for interpretation.
- Added data-coverage summary metrics to the Data page so fallback team metrics and live-odds coverage are visible immediately.
- Upgraded Team Comparison with logos, two-sided win-rate summary, and a quick “biggest model edges” table.
- Added round-volatility display to the Simulator and better ordered upset-rate output.
- Upgraded Saved Brackets to surface saved metadata in a more readable summary-card style.
- Added quick-read hero metrics to Edges and Parlay Builder so the top safe/value/upside plays are easier to interpret without diving straight into large tables.
- Fixed stale simulator test coverage after the simulator constructor changed.
- Added guardrail tests for conservative spread probabilities, totals probability variation, team-finder search, and no duplicate-game combos.

## Recommended Next Work

- Add real ATS juice if a feed/source becomes available.
- Add real O/U juice if a feed/source becomes available.
- Add dedicated "Best Spread Plays" and "Best Totals" boards above the parlay combos.
- Install `pytest` in the environment for fuller regression checks.
- Consider bumping `APP_DATA_VERSION` on the next schema/state change.
