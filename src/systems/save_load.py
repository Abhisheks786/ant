"""
systems/save_load.py — JSON-based save and load system.

SaveData is a plain dataclass serialised to / from a single JSON file.
The version field allows future migration of old saves.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any

from src.constants import SAVE_FILE, SAVE_VERSION


@dataclass
class SaveData:
    """All persistent game state that must survive a session."""
    version:          int   = SAVE_VERSION
    timestamp:        float = field(default_factory=time.time)

    # Scout world position
    player_x:         float = 256.0
    player_y:         float = 256.0

    # Vitals
    health:           float = 100.0
    hunger:           float = 100.0
    hydration:        float = 100.0
    stamina:          float = 100.0

    # Progression
    unlocked_abilities: list[str] = field(default_factory=list)
    discovered_landmarks: list[str] = field(default_factory=list)
    journal_entries:  list[dict]  = field(default_factory=list)

    # World state
    current_biome:    int   = 0
    day_time:         float = 0.30   # fraction of day (0.30 = morning)
    total_days:       int   = 0
    world_seed:       int   = 42

    # NPC relationship scores  {npc_id: float 0..1}
    npc_relations:    dict[str, float] = field(default_factory=dict)

    # Completed quest IDs
    completed_quests: list[str] = field(default_factory=list)

    # Pheromone messages Scout has placed  [{x, y, message_id, age}]
    pheromone_marks:  list[dict] = field(default_factory=list)


class SaveLoadSystem:
    """Handles serialisation of SaveData to and from disk."""

    def __init__(self, save_dir: Path) -> None:
        self.save_dir = save_dir
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self._save_path = self.save_dir / SAVE_FILE

    # ── Public API ────────────────────────────────────────────────────────

    def save(self, data: SaveData) -> bool:
        """Write *data* to disk.  Returns True on success."""
        data.timestamp = time.time()
        try:
            with open(self._save_path, "w", encoding="utf-8") as f:
                json.dump(asdict(data), f, indent=2)
            return True
        except OSError:
            return False

    def load(self) -> SaveData | None:
        """Load and return SaveData from disk, or None if unavailable."""
        if not self._save_path.exists():
            return None
        try:
            with open(self._save_path, "r", encoding="utf-8") as f:
                raw: dict[str, Any] = json.load(f)
            raw = self._migrate(raw)
            return SaveData(**{
                k: v for k, v in raw.items()
                if k in SaveData.__dataclass_fields__
            })
        except (OSError, json.JSONDecodeError, TypeError):
            return None

    def delete(self) -> None:
        """Remove the save file (new-game reset)."""
        if self._save_path.exists():
            os.remove(self._save_path)

    def exists(self) -> bool:
        return self._save_path.exists()

    # ── Migration ─────────────────────────────────────────────────────────

    def _migrate(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Upgrade a save from an older version to the current schema."""
        version = raw.get("version", 0)
        if version < SAVE_VERSION:
            # Future: add per-version migration steps here
            raw["version"] = SAVE_VERSION
        return raw
