"""
game_context.py — Central dependency container.

GameContext holds every shared system and is passed to every object that
needs cross-system access.  This replaces globals entirely.

One GameContext instance lives for the lifetime of the process.
"""

from __future__ import annotations

from pathlib import Path

import pygame

from src.constants import (
    FIXED_TIMESTEP, SCREEN_WIDTH, SCREEN_HEIGHT,
    SPR_SCOUT, FONT_MAIN, FONT_TITLE,
)
from src.systems.event_bus    import EventBus
from src.systems.asset_manager import AssetManager
from src.systems.camera       import Camera
from src.systems.collision    import CollisionSystem
from src.systems.save_load    import SaveLoadSystem, SaveData
from src.systems.environment  import EnvironmentManager
from src.systems.particles    import ParticleSystem
from src.systems.pheromones   import PheromoneSystem
from src.world.tilemap        import TileMap
from src.world.landmarks      import LandmarkManager
from src.entities.scout       import Scout
from src.entities.creatures   import EntityManager
from src.ui.hud               import HUD
from src.ui.states            import StateManager


class GameContext:
    """
    Dependency container.  No global state.

    Initialisation order matters:
        1. Core systems (event_bus, assets)
        2. World (tilemap, landmarks)
        3. Entities (scout, entity_manager)
        4. Rendering systems (camera, particles, pheromones)
        5. UI (hud, state_manager)
    """

    def __init__(self, base_path: Path) -> None:
        self.base_path = base_path

        # ── Physics accumulator ───────────────────────────────────────
        self.fixed_dt:    float = FIXED_TIMESTEP
        self.accumulator: float = 0.0

        # ── Core systems ──────────────────────────────────────────────
        self.event_bus = EventBus()
        self.assets    = AssetManager(base_path / "assets")
        self.assets.load_all()

        self.collision  = CollisionSystem()
        self.save_load  = SaveLoadSystem(base_path / "saves")
        self.environment = EnvironmentManager(seed=42)

        # ── World ─────────────────────────────────────────────────────
        self.tilemap   = TileMap(seed=42)
        self.tilemap.inject_assets(self.assets)
        self.landmarks = LandmarkManager()

        # ── Camera (world size determined at world gen) ───────────────
        WORLD_PX_W = 256 * 32   # ~256 tiles wide
        WORLD_PX_H = 128 * 32   # ~128 tiles tall
        self.camera = Camera(WORLD_PX_W, WORLD_PX_H)

        # ── Entities ──────────────────────────────────────────────────
        self.scout   = Scout(x=800.0, y=540.0)
        try:
            sheet = self.assets.get_surface(SPR_SCOUT)
            self.scout.inject_sheet(sheet)
        except KeyError:
            pass

        self.entities = EntityManager()
        self.entities.spawn_default_creatures(world_seed=42)

        # ── Rendering systems ─────────────────────────────────────────
        self.particles  = ParticleSystem()
        self.pheromones = PheromoneSystem()

        # ── UI ────────────────────────────────────────────────────────
        self.hud = HUD()
        self.hud.inject_fonts({
            FONT_MAIN:              self.assets.get_font(FONT_MAIN),
            f"{FONT_MAIN}_small":   self.assets.get_font(f"{FONT_MAIN}_small"),
            f"{FONT_MAIN}_large":   self.assets.get_font(f"{FONT_MAIN}_large"),
            FONT_TITLE:             self.assets.get_font(FONT_TITLE),
        })

        self.state_manager = StateManager()

        # Initial camera snap to Scout
        self.camera.snap_to(self.scout.rect.centerx, self.scout.rect.centery)

        # Warm up tilemap around starting position
        self.tilemap.update(
            self.scout.rect.centerx // (32 * 16),
            self.scout.rect.centery // (32 * 16),
        )

    # ── Game lifecycle ────────────────────────────────────────────────────

    def new_game(self) -> None:
        """Reset world state for a fresh playthrough."""
        self.save_load.delete()
        self.scout       = Scout(x=800.0, y=540.0)
        try:
            self.scout.inject_sheet(self.assets.get_surface(SPR_SCOUT))
        except KeyError:
            pass
        self.tilemap     = TileMap(seed=42)
        self.tilemap.inject_assets(self.assets)
        self.landmarks   = LandmarkManager()
        self.entities    = EntityManager()
        self.entities.spawn_default_creatures(42)
        self.pheromones  = PheromoneSystem()
        self.environment = EnvironmentManager(seed=42)
        self.camera.snap_to(self.scout.rect.centerx, self.scout.rect.centery)

    def save_game(self) -> None:
        data = SaveData(
            player_x   = self.scout.x,
            player_y   = self.scout.y,
            health     = self.scout.health,
            hunger     = self.scout.hunger,
            hydration  = self.scout.hydration,
            stamina    = self.scout.stamina,
            unlocked_abilities   = list(self.scout.abilities),
            discovered_landmarks = self.landmarks.get_discovered_ids(),
            current_biome  = self.tilemap._biome_at(
                int(self.scout.x) // 32),
            day_time    = self.environment.state.day_fraction,
            total_days  = self.environment.state.total_days,
            world_seed  = 42,
            pheromone_marks = self.pheromones.to_list(),
        )
        self.save_load.save(data)

    def load_game(self) -> None:
        data = self.save_load.load()
        if data is None:
            return

        self.scout = Scout(x=data.player_x, y=data.player_y)
        try:
            self.scout.inject_sheet(self.assets.get_surface(SPR_SCOUT))
        except KeyError:
            pass
        self.scout.health    = data.health
        self.scout.hunger    = data.hunger
        self.scout.hydration = data.hydration
        self.scout.stamina   = data.stamina
        self.scout.abilities = set(data.unlocked_abilities)

        self.tilemap  = TileMap(seed=data.world_seed)
        self.tilemap.inject_assets(self.assets)
        self.landmarks = LandmarkManager()
        self.landmarks.restore_discovered(data.discovered_landmarks)

        self.entities    = EntityManager()
        self.entities.spawn_default_creatures(data.world_seed)

        self.pheromones = PheromoneSystem()
        self.pheromones.from_list(data.pheromone_marks)

        self.environment = EnvironmentManager(seed=data.world_seed)
        self.environment.set_from_save(data.day_time, data.total_days)

        self.camera.snap_to(self.scout.rect.centerx, self.scout.rect.centery)
