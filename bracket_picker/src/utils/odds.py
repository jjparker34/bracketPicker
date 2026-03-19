from __future__ import annotations


NON_LIVE_ODDS_SOURCES = {"", "model_fallback", "projected_model_round"}


def has_live_market_source(odds_source: str | None) -> bool:
    return str(odds_source or "").strip() not in NON_LIVE_ODDS_SOURCES
