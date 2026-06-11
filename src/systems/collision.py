"""
systems/collision.py — Tile-based AABB collision resolution.

Approach
--------
We separate X and Y axes.  The entity moves on X first, resolves collisions,
then moves on Y and resolves again.  This prevents "corner sticking" and
gives clean platformer feel.

Surface detection (grounded, on_wall, on_ceiling) is done by testing tiny
offset probes after resolution so entities know what surface they occupy.
"""

from __future__ import annotations

import pygame
from src.constants import (
    TILE_SIZE, SOLID_TILES, CLIMBABLE_TILES, WATER_SURFACE_TILES
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.world.tilemap import TileMap


class CollisionResult:
    """Result returned by resolve(); describes what the entity touched."""

    __slots__ = (
        "grounded", "on_left_wall", "on_right_wall",
        "on_ceiling", "in_water", "on_climbable",
    )

    def __init__(self) -> None:
        self.grounded:       bool = False
        self.on_left_wall:   bool = False
        self.on_right_wall:  bool = False
        self.on_ceiling:     bool = False
        self.in_water:       bool = False
        self.on_climbable:   bool = False


class CollisionSystem:
    """Resolves AABB vs tilemap collisions.

    One instance is shared across all entities via GameContext.
    """

    def resolve(
        self,
        rect: pygame.Rect,
        vx: float,
        vy: float,
        tilemap: "TileMap",
    ) -> tuple[pygame.Rect, float, float, CollisionResult]:
        """
        Move *rect* by (vx, vy) pixels and resolve solid-tile overlaps.

        Parameters
        ----------
        rect    : The entity's current world rect (modified in place copy).
        vx, vy  : Desired pixel displacement this frame.
        tilemap : The current tilemap.

        Returns
        -------
        new_rect  : Resolved rect.
        new_vx    : Post-resolution vx (zeroed if wall hit).
        new_vy    : Post-resolution vy (zeroed if floor/ceiling hit).
        result    : Surface contact flags.
        """
        result = CollisionResult()
        new_rect = rect.copy()

        # ── X axis ────────────────────────────────────────────────────────
        new_rect.x += int(vx)
        tiles = self._get_solid_tiles(new_rect, tilemap)
        for tile_rect in tiles:
            if vx > 0:
                new_rect.right  = tile_rect.left
                result.on_right_wall = True
            elif vx < 0:
                new_rect.left   = tile_rect.right
                result.on_left_wall = True
            vx = 0.0

        # ── Y axis ────────────────────────────────────────────────────────
        new_rect.y += int(vy)
        tiles = self._get_solid_tiles(new_rect, tilemap)
        for tile_rect in tiles:
            if vy > 0:
                new_rect.bottom = tile_rect.top
                result.grounded = True
            elif vy < 0:
                new_rect.top    = tile_rect.bottom
                result.on_ceiling = True
            vy = 0.0

        # ── Water probe ───────────────────────────────────────────────────
        probe = pygame.Rect(new_rect.centerx, new_rect.centery, 2, 2)
        tile_id = tilemap.get_tile_at_pixel(probe.x, probe.y)
        if tile_id in WATER_SURFACE_TILES:
            result.in_water = True

        # ── Climbable probe (touches left/right) ──────────────────────────
        for dx in (-1, 1):
            cx = new_rect.centerx + dx * (new_rect.width // 2 + 1)
            tid = tilemap.get_tile_at_pixel(cx, new_rect.centery)
            if tid in CLIMBABLE_TILES:
                result.on_climbable = True
                break

        return new_rect, vx, vy, result

    # ── Helpers ───────────────────────────────────────────────────────────

    def _get_solid_tiles(
        self,
        rect: pygame.Rect,
        tilemap: "TileMap",
    ) -> list[pygame.Rect]:
        """Return pygame.Rects for every solid tile overlapping *rect*."""
        results: list[pygame.Rect] = []

        left   = rect.left   // TILE_SIZE
        right  = rect.right  // TILE_SIZE
        top    = rect.top    // TILE_SIZE
        bottom = rect.bottom // TILE_SIZE

        for ty in range(top, bottom + 1):
            for tx in range(left, right + 1):
                tile_id = tilemap.get_tile(tx, ty)
                if tile_id in SOLID_TILES:
                    results.append(pygame.Rect(
                        tx * TILE_SIZE, ty * TILE_SIZE,
                        TILE_SIZE, TILE_SIZE
                    ))

        return results

    def check_overlap(
        self,
        rect: pygame.Rect,
        tilemap: "TileMap",
        tile_ids: frozenset[int],
    ) -> bool:
        """Return True if *rect* overlaps any tile with ID in *tile_ids*."""
        left   = rect.left   // TILE_SIZE
        right  = (rect.right  - 1) // TILE_SIZE
        top    = rect.top    // TILE_SIZE
        bottom = (rect.bottom - 1) // TILE_SIZE

        for ty in range(top, bottom + 1):
            for tx in range(left, right + 1):
                if tilemap.get_tile(tx, ty) in tile_ids:
                    return True
        return False
