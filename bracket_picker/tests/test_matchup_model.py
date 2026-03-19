from src.models.matchup_model import MatchupModel
from src.services.data_service import DataService


def test_predictions_include_probabilities_and_recommendations():
    bundle = DataService().load_sample_bundle()
    predictions = MatchupModel().predict_games(bundle.teams, bundle.games, bundle.odds)
    assert len(predictions) == len(bundle.games)
    assert predictions["final_prob"].between(0.01, 0.99).all()
    assert {"leverage_score", "upset_flag", "team_a_id", "team_b_id"}.issubset(predictions.columns)
