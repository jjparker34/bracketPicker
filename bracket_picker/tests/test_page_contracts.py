from src.models.matchup_model import MatchupModel
from src.services.data_service import DataService
from src.strategy.recommendations import build_pick_recommendations


def test_predictions_include_columns_used_by_ui_pages():
    bundle = DataService().load_sample_bundle()
    predictions = MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds)

    required = {
        "model_spread",
        "blended_spread",
        "vegas_spread",
        "spread_edge",
        "odds_source",
        "over_under",
        "projected_total",
        "projected_team_a_score",
        "projected_team_b_score",
        "edge_score",
        "pick_grade",
        "data_quality",
    }
    assert required.issubset(predictions.columns)


def test_recommendations_include_columns_used_by_guidance_pages():
    bundle = DataService().load_sample_bundle()
    recommendations = build_pick_recommendations(MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds))

    required = {
        "recommended_team",
        "recommended_prob",
        "certainty_score",
        "volatility_score",
        "strategy_note",
        "upset_flag",
        "upset_team",
        "pick_grade",
    }
    assert required.issubset(recommendations.columns)
