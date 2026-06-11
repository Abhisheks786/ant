"""
systems/asset_manager.py — Centralised asset loading & caching.

All sprites, sounds, fonts, and data files are loaded exactly once and
retrieved by string key.  The manager generates procedural placeholder
assets when actual files are absent, so the game always runs.
"""

from __future__ import annotations

import os
import json
import math
import random
from pathlib import Path
from typing import Optional

import pygame

from src.constants import (
    TILE_SIZE, COLOR_MOSS, COLOR_SOIL, COLOR_WATER, COLOR_AMBER,
    COLOR_LEAF, COLOR_FUNGAL, COLOR_BIOLUM,
    COLOR_WHITE, COLOR_BLACK, COLOR_DANGER,
    FONT_SIZE_LARGE, FONT_SIZE_MEDIUM, FONT_SIZE_SMALL,
    FONT_MAIN, FONT_TITLE, SPR_SCOUT, SPR_TILES, SPR_CREATURES,
    SPR_ITEMS, SPR_PARTICLES, SPR_UI,
    TILE_SOIL, TILE_GRASS, TILE_STONE, TILE_WOOD, TILE_WATER,
    TILE_LEAF, TILE_FUNGUS, TILE_TUNNEL, TILE_GRAVEL, TILE_WALL,
)

# Alias missing constant
COLOR_STONE = (100, 100, 110)


class AssetManager:
    """Load, cache, and serve all game assets.

    Attributes
    ----------
    base_path : Path
        Root directory for asset files (``game/assets/``).
    """

    def __init__(self, base_path: Path) -> None:
        self.base_path: Path = base_path
        self._surfaces: dict[str, pygame.Surface] = {}
        self._fonts:    dict[str, pygame.Font]    = {}
        self._sounds:   dict[str, pygame.mixer.Sound] = {}
        self._data:     dict[str, dict]            = {}

    # ── Public API ────────────────────────────────────────────────────────

    def load_all(self) -> None:
        """Load every asset the game needs.  Called once at startup."""
        self._load_fonts()
        self._load_sprites()
        self._load_sounds()
        self._load_data()

    def get_surface(self, key: str) -> pygame.Surface:
        if key not in self._surfaces:
            raise KeyError(f"Surface '{key}' not loaded.")
        return self._surfaces[key]

    def get_font(self, key: str) -> pygame.Font:
        if key not in self._fonts:
            raise KeyError(f"Font '{key}' not loaded.")
        return self._fonts[key]

    def get_sound(self, key: str) -> Optional[pygame.mixer.Sound]:
        return self._sounds.get(key)

    def get_data(self, key: str) -> dict:
        return self._data.get(key, {})

    def get_tile_surface(self, tile_id: int) -> pygame.Surface:
        """Slice one tile from the tile-sheet surface."""
        sheet = self._surfaces[SPR_TILES]
        # Each tile is TILE_SIZE × TILE_SIZE, arranged in a single row
        rect = pygame.Rect(tile_id * TILE_SIZE, 0, TILE_SIZE, TILE_SIZE)
        return sheet.subsurface(rect)

    # ── Internal loaders ─────────────────────────────────────────────────

    def _load_fonts(self) -> None:
        """Load fonts; fall back to pygame default if file missing."""
        font_dir = self.base_path / "fonts"

        def _load(name: str, size: int) -> pygame.Font:
            path = font_dir / f"{name}.ttf"
            if path.exists():
                return pygame.Font(str(path), size)
            return pygame.Font(None, size)

        self._fonts[FONT_MAIN]  = _load("main",  FONT_SIZE_MEDIUM)
        self._fonts[FONT_TITLE] = _load("title", FONT_SIZE_LARGE)
        # Extra sizes registered with compound keys
        self._fonts[f"{FONT_MAIN}_small"]  = _load("main", FONT_SIZE_SMALL)
        self._fonts[f"{FONT_MAIN}_large"]  = _load("main", FONT_SIZE_LARGE)

    def _load_sprites(self) -> None:
        """Load sprite sheets; generate procedural placeholders if absent."""
        sprites_dir = self.base_path / "sprites"

        self._surfaces[SPR_SCOUT]    = self._load_or_gen(
            sprites_dir / "scout.png",    self._gen_scout_sheet)
        self._surfaces[SPR_TILES]    = self._load_or_gen(
            sprites_dir / "tiles.png",    self._gen_tile_sheet)
        self._surfaces[SPR_CREATURES] = self._load_or_gen(
            sprites_dir / "creatures.png", self._gen_creature_sheet)
        self._surfaces[SPR_ITEMS]    = self._load_or_gen(
            sprites_dir / "items.png",    self._gen_item_sheet)
        self._surfaces[SPR_PARTICLES] = self._load_or_gen(
            sprites_dir / "particles.png", self._gen_particle_sheet)
        self._surfaces[SPR_UI]       = self._load_or_gen(
            sprites_dir / "ui.png",       self._gen_ui_sheet)

    def _load_sounds(self) -> None:
        """Load sounds if mixer is available; silently skip on failure."""
        if not pygame.mixer.get_init():
            return
        sounds_dir = self.base_path / "sounds"
        sound_files = {
            "step":      "step.ogg",
            "jump":      "jump.ogg",
            "land":      "land.ogg",
            "pickup":    "pickup.ogg",
            "pheromone": "pheromone.ogg",
        }
        for key, filename in sound_files.items():
            path = sounds_dir / filename
            if path.exists():
                try:
                    self._sounds[key] = pygame.mixer.Sound(str(path))
                except pygame.error:
                    pass   # missing or corrupt sound — silent fallback

    def _load_data(self) -> None:
        """Load JSON data files (creature stats, region definitions, etc.)."""
        data_dir = self.base_path / "data"
        for json_file in data_dir.glob("*.json"):
            key = json_file.stem
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    self._data[key] = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._data[key] = {}

    # ── Helpers ───────────────────────────────────────────────────────────

    def _load_or_gen(
        self,
        path: Path,
        generator,
    ) -> pygame.Surface:
        if path.exists():
            try:
                surf = pygame.image.load(str(path)).convert_alpha()
                return surf
            except pygame.error:
                pass
        return generator()

    # ── Procedural sprite generators ─────────────────────────────────────

    def _gen_scout_sheet(self) -> pygame.Surface:
        """
        Scout sprite sheet — 8 frames × 24 px wide × 20 px tall.
        Frames: [0] idle, [1-3] walk, [4] jump, [5] fall, [6] climb, [7] hurt
        """
        frame_w, frame_h = 24, 20
        n_frames = 8
        sheet = pygame.Surface((frame_w * n_frames, frame_h), pygame.SRCALPHA)

        body_color   = (60, 35, 15)
        head_color   = (75, 45, 20)
        leg_color    = (40, 25, 10)
        eye_color    = (220, 200, 50)
        antenna_col  = (50, 30, 12)

        for i in range(n_frames):
            ox = i * frame_w
            cx, cy = ox + frame_w // 2, frame_h // 2 + 2

            # Body segments
            pygame.draw.ellipse(sheet, body_color,
                                (cx - 7, cy - 4, 14, 9))
            # Head
            pygame.draw.circle(sheet, head_color, (cx + 6, cy - 2), 5)
            # Eyes
            pygame.draw.circle(sheet, eye_color, (cx + 8, cy - 3), 2)

            # Legs (3 per side, animated)
            leg_swing = math.sin(i * 0.8) * 3 if i in (1, 2, 3) else 0
            for j, lx in enumerate((-5, -1, 3)):
                pygame.draw.line(sheet, leg_color,
                                 (cx + lx, cy + 2),
                                 (cx + lx - 4, cy + 7 + (j % 2) * 2), 1)
                pygame.draw.line(sheet, leg_color,
                                 (cx + lx, cy + 2),
                                 (cx + lx - 4, cy - 5 + int(leg_swing)), 1)

            # Antennae
            pygame.draw.line(sheet, antenna_col,
                             (cx + 9, cy - 5),
                             (cx + 14, cy - 10 + (i % 2)), 1)
            pygame.draw.line(sheet, antenna_col,
                             (cx + 8, cy - 5),
                             (cx + 11, cy - 11), 1)

        return sheet

    def _gen_tile_sheet(self) -> pygame.Surface:
        """
        Tile sheet — one row of TILE_SIZE × TILE_SIZE tiles.
        Tiles match TILE_* IDs in constants.
        """
        n_tiles = 11  # IDs 0–10
        sheet = pygame.Surface((TILE_SIZE * n_tiles, TILE_SIZE), pygame.SRCALPHA)

        tile_colors = {
            0:  None,                    # EMPTY  — transparent
            1:  COLOR_SOIL,              # SOIL
            2:  COLOR_MOSS,              # GRASS
            3:  COLOR_STONE,             # STONE
            4:  (110, 70, 30),           # WOOD
            5:  COLOR_WATER,             # WATER
            6:  COLOR_LEAF,              # LEAF
            7:  COLOR_FUNGAL,            # FUNGUS
            8:  (35, 22, 10),            # TUNNEL
            9:  (130, 120, 100),         # GRAVEL
            10: (80, 75, 70),            # WALL
        }

        for tile_id, color in tile_colors.items():
            ox = tile_id * TILE_SIZE
            if color is None:
                continue   # transparent — leave blank

            rect = pygame.Rect(ox, 0, TILE_SIZE, TILE_SIZE)
            pygame.draw.rect(sheet, color, rect)

            # Add simple texture noise
            rng = random.Random(tile_id * 31337)
            for _ in range(18):
                nx = ox + rng.randint(2, TILE_SIZE - 3)
                ny = rng.randint(2, TILE_SIZE - 3)
                shade = rng.choice([-20, -10, 10, 20])
                c = tuple(max(0, min(255, ch + shade)) for ch in color)
                pygame.draw.circle(sheet, c, (nx, ny), rng.randint(1, 3))

            # Top highlight
            pygame.draw.line(sheet, tuple(min(255, ch + 30) for ch in color),
                             (ox, 0), (ox + TILE_SIZE - 1, 0), 1)

        return sheet

    def _gen_creature_sheet(self) -> pygame.Surface:
        """
        Creature sheet — 16 × 16 icons for various creature types.
        Row 0: spider, jumping_spider, mantis, wasp, bee
        Row 1: beetle, ladybug, butterfly, dragonfly, earwig
        """
        cell = 16
        cols, rows = 8, 4
        sheet = pygame.Surface((cell * cols, cell * rows), pygame.SRCALPHA)

        creature_colors = [
            (60, 30, 10),    # spider
            (80, 50, 20),    # jumping spider
            (50, 100, 30),   # mantis
            (200, 180, 0),   # wasp
            (220, 150, 0),   # bee
            (40, 40, 40),    # beetle
            (200, 30, 30),   # ladybug
            (100, 150, 220), # butterfly
            (0,  120, 180),  # dragonfly
            (80, 60, 20),    # earwig
            (140, 130, 80),  # ant (generic)
            (60, 200, 100),  # firefly
        ]

        for idx, color in enumerate(creature_colors):
            col = idx % cols
            row = idx // cols
            cx = col * cell + cell // 2
            cy = row * cell + cell // 2
            # Body
            pygame.draw.ellipse(sheet, color,
                                (cx - 5, cy - 3, 10, 7))
            # Head
            pygame.draw.circle(sheet, tuple(min(255, c + 20) for c in color),
                               (cx + 5, cy), 3)
            # Simple legs
            for lx in range(-3, 5, 2):
                pygame.draw.line(sheet, tuple(max(0, c - 15) for c in color),
                                 (cx + lx, cy + 2), (cx + lx - 2, cy + 6), 1)
                pygame.draw.line(sheet, tuple(max(0, c - 15) for c in color),
                                 (cx + lx, cy - 1), (cx + lx - 2, cy - 5), 1)

        return sheet

    def _gen_item_sheet(self) -> pygame.Surface:
        """Small item icons: food drops, quest items, ability tokens."""
        cell = 16
        sheet = pygame.Surface((cell * 8, cell * 2), pygame.SRCALPHA)

        items = [
            ((180, 230, 40),  "drop"),    # honeydew drop
            ((220, 180, 30),  "circle"),  # nectar
            ((180, 100, 40),  "circle"),  # seed
            ((160, 80, 20),   "rect"),    # wood chip
            ((60, 180, 220),  "drop"),    # water drop
            (COLOR_FUNGAL,    "circle"),  # fungus spore
            (COLOR_AMBER,     "diamond"), # pheromone token
            ((200, 200, 200), "circle"),  # mineral crystal
        ]

        for idx, (color, shape) in enumerate(items):
            cx = idx * cell + cell // 2
            cy = cell // 2
            if shape == "drop":
                points = [(cx, cy - 6), (cx - 4, cy + 2),
                          (cx, cy + 5), (cx + 4, cy + 2)]
                pygame.draw.polygon(sheet, color, points)
            elif shape == "circle":
                pygame.draw.circle(sheet, color, (cx, cy), 5)
                pygame.draw.circle(sheet, tuple(min(255, c + 40) for c in color),
                                   (cx - 1, cy - 2), 2)
            elif shape == "rect":
                pygame.draw.rect(sheet, color, (cx - 5, cy - 4, 10, 8))
            elif shape == "diamond":
                pts = [(cx, cy - 6), (cx + 5, cy),
                       (cx, cy + 6), (cx - 5, cy)]
                pygame.draw.polygon(sheet, color, pts)

        return sheet

    def _gen_particle_sheet(self) -> pygame.Surface:
        """Small particle sprites: dust, spores, pheromone wisps, sparks."""
        cell = 8
        sheet = pygame.Surface((cell * 6, cell), pygame.SRCALPHA)
        colors = [COLOR_SOIL, COLOR_MOSS, COLOR_AMBER,
                  COLOR_BIOLUM, (200, 200, 200), (255, 100, 50)]
        for i, color in enumerate(colors):
            pygame.draw.circle(sheet, color, (i * cell + 4, 4), 3)
        return sheet

    def _gen_ui_sheet(self) -> pygame.Surface:
        """Small UI icons: compass, journal, health, stamina, hunger indicators."""
        cell = 16
        sheet = pygame.Surface((cell * 6, cell), pygame.SRCALPHA)
        icons = [
            (COLOR_AMBER,   "compass"),
            (COLOR_MOSS,    "health"),
            (COLOR_WATER,   "hydration"),
            ((220, 150, 50), "hunger"),
            ((180, 180, 60), "stamina"),
            (COLOR_FUNGAL,  "ability"),
        ]
        for i, (color, _name) in enumerate(icons):
            cx = i * cell + cell // 2
            cy = cell // 2
            pygame.draw.circle(sheet, color, (cx, cy), 6)
            pygame.draw.circle(sheet, COLOR_WHITE, (cx, cy), 3)
        return sheet
