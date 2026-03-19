from src.services.data_service import DataService
from src.models.matchup_model import MatchupModel
from src.strategy.parlay import ASSUMED_SPREAD_PROB, ASSUMED_TOTAL_PROB, build_leg_board, search_best_parlays
from src.strategy.recommendations import build_pick_recommendations


def test_assumed_negative_110_probabilities_use_true_break_even_rate():
    assert round(ASSUMED_SPREAD_PROB, 4) == 0.5238
    assert round(ASSUMED_TOTAL_PROB, 4) == 0.5238


def test_spread_legs_use_conservative_probability_band():
    bundle = DataService().load_sample_bundle()
    predictions = MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds)
    recommendations = build_pick_recommendations(predictions)
    board = build_leg_board(recommendations, bundle.odds)

    spread_board = board[board["bet_type"] == "Spread"]
    assert not spread_board.empty
    assert spread_board["recommended_prob"].between(0.28, 0.72).all()


def test_total_legs_have_real_probability_range():
    bundle = DataService().load_sample_bundle()
    predictions = MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds)
    recommendations = build_pick_recommendations(predictions)
    board = build_leg_board(recommendations, bundle.odds)

    total_board = board[board["bet_type"] == "Total"]
    assert not total_board.empty
    assert total_board["recommended_prob"].between(0.30, 0.70).all()
    assert total_board["recommended_prob"].nunique() > 1
    assert (total_board["market_prob_for_pick"] > 0.5).all()


def test_parlay_search_never_stacks_same_game_twice():
    bundle = DataService().load_sample_bundle()
    predictions = MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds)
    recommendations = build_pick_recommendations(predictions)
    board = build_leg_board(recommendations, bundle.odds)

    _, results = search_best_parlays(board, style="value", min_legs=2, max_legs=4, pool_size=14, top_k=5)
    assert not results.empty

    lookup = board.set_index("leg_id")["game_id"].to_dict()
    for leg_ids in results["leg_ids"]:
        game_ids = [lookup[leg_id] for leg_id in leg_ids]
        assert len(game_ids) == len(set(game_ids))


def test_team_finder_can_return_team_specific_parlays():
    bundle = DataService().load_sample_bundle()
    predictions = MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds)
    recommendations = build_pick_recommendations(predictions)
    board = build_leg_board(recommendations, bundle.odds)
    team_id = bundle.teams.set_index("team_name").loc["Duke", "team_id"]

    _, results = search_best_parlays(board, style="value", min_legs=2, max_legs=4, pool_size=14, top_k=5, required_team_id=team_id)
    assert not results.empty
