from src.models.matchup_model import MatchupModel
from src.services.data_service import DataService


def test_model_spread_is_independent_of_vegas_spread():
    bundle = DataService().load_sample_bundle()
    model = MatchupModel()
    team_a = bundle.teams.set_index("team_id").loc["EA08"]
    team_b = bundle.teams.set_index("team_id").loc["EA09"]

    base = model.score_teams(team_a, team_b, vegas_spread=-2.5, vegas_prob=0.56, odds_source="ESPN/Draft Kings")
    shifted = model.score_teams(team_a, team_b, vegas_spread=-8.5, vegas_prob=0.72, odds_source="ESPN/Draft Kings")

    assert round(base["model_spread"], 4) == round(shifted["model_spread"], 4)


def test_blended_spread_moves_with_market_input():
    bundle = DataService().load_sample_bundle()
    model = MatchupModel()
    team_a = bundle.teams.set_index("team_id").loc["EA08"]
    team_b = bundle.teams.set_index("team_id").loc["EA09"]

    base = model.score_teams(team_a, team_b, vegas_spread=-2.5, vegas_prob=0.56, odds_source="ESPN/Draft Kings")
    shifted = model.score_teams(team_a, team_b, vegas_spread=-8.5, vegas_prob=0.72, odds_source="ESPN/Draft Kings")

    assert shifted["blended_spread"] < base["blended_spread"]
