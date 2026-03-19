from __future__ import annotations

import json
from datetime import datetime

from src.config import MODEL_PICKS_DIR, SAVED_BRACKETS_DIR


class BracketStorage:
    def __init__(self) -> None:
        SAVED_BRACKETS_DIR.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, picks: list[dict], metadata: dict | None = None) -> None:
        payload = {
            "name": name,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "metadata": metadata or {},
            "picks": picks,
        }
        path = SAVED_BRACKETS_DIR / f"{name.replace(' ', '_').lower()}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def list_saved(self) -> list[dict]:
        items: list[dict] = []
        for path in sorted(SAVED_BRACKETS_DIR.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["path"] = str(path)
            items.append(payload)
        return items

    def delete(self, name: str) -> bool:
        path = SAVED_BRACKETS_DIR / f"{name.replace(' ', '_').lower()}.json"
        if not path.exists():
            return False
        path.unlink()
        return True


class ModelPickStorage:
    def __init__(self) -> None:
        MODEL_PICKS_DIR.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, picks: list[dict], metadata: dict | None = None) -> None:
        payload = {
            "name": name,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "metadata": metadata or {},
            "picks": picks,
        }
        path = MODEL_PICKS_DIR / f"{name.replace(' ', '_').lower()}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def list_saved(self) -> list[dict]:
        items: list[dict] = []
        for path in sorted(MODEL_PICKS_DIR.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["path"] = str(path)
            items.append(payload)
        return items
