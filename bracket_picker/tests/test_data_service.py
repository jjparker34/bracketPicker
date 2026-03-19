from src.services.data_service import DataService


def test_sample_bundle_shapes():
    bundle = DataService().load_sample_bundle()
    assert len(bundle.teams) == 64
    assert len(bundle.games) == 32
    assert len(bundle.odds) == 32
    assert {"adj_em", "team_name", "seed"}.issubset(bundle.teams.columns)
