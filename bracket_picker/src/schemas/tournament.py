from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Team:
    team_id: str
    team_name: str
    seed: int
    region: str
    adj_o: float
    adj_d: float
    tempo: float
    sos: float
    efg: float
    tov: float
    orb: float
    ftr: float
    recent_form: float = 0.0
    pick_popularity: float = 0.0

    @property
    def adj_em(self) -> float:
        return self.adj_o - self.adj_d

    def to_dict(self) -> dict:
        data = asdict(self)
        data["adj_em"] = self.adj_em
        return data


@dataclass(frozen=True)
class Game:
    game_id: str
    round_name: str
    slot: str
    region: str
    team_a: str
    team_b: str


@dataclass(frozen=True)
class Odds:
    game_id: str
    spread: float
    moneyline_team_a: int
    moneyline_team_b: int
    implied_prob_team_a: float
    implied_prob_team_b: float
    over_under: float = 0.0
    odds_source: str = ""
    event_date: str = ""
