"""
world/tilemap.py — Chunk-based tilemap with procedural generation.

The world is divided into CHUNK_SIZE×CHUNK_SIZE tile chunks.  Only chunks
near the camera are kept in memory; distant chunks are unloaded.

World generation uses layered noise to produce:
  • Surface biome (garden, driveway, wetlands, forest)
  • Underground layer (tunnels, soil, gravel, fungal pockets)

A simple seeded hash replaces a full noise library to avoid dependencies.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

import pygame

from src.constants import (
    TILE_SIZE, CHUNK_SIZE, CHUNK_PIXEL_SIZE,
    TILE_EMPTY, TILE_SOIL, TILE_GRASS, TILE_STONE,
    TILE_WOOD, TILE_WATER, TILE_LEAF, TILE_FUNGUS,
    TILE_TUNNEL, TILE_GRAVEL, TILE_WALL,
    SOLID_TILES, COLOR_SOIL, COLOR_MOSS, COLOR_WATER,
    BIOME_GARDEN, BIOME_FOREST, BIOME_WETLANDS,
    BIOME_UNDERGROUND, BIOME_DRIVEWAY,
)


# How many chunks to keep loaded around the camera
LOAD_RADIUS: int = 3


@dataclass
class Chunk:
    """A CHUNK_SIZE × CHUNK_SIZE block of tiles."""
    cx: int    # chunk grid X
    cy: int    # chunk grid Y
    # Flat array, row-major.  tiles[ty * CHUNK_SIZE + tx]
    tiles: list[int] = field(default_factory=lambda: [TILE_EMPTY] * (CHUNK_SIZE * CHUNK_SIZE))
    # Pre-rendered surface for fast blit (rebuilt when tiles change)
    surface: Optional[pygame.Surface] = field(default=None, compare=False, repr=False)
    dirty:   bool = True

    def get_tile(self, lx: int, ly: int) -> int:
        if 0 <= lx < CHUNK_SIZE and 0 <= ly < CHUNK_SIZE:
            return self.tiles[ly * CHUNK_SIZE + lx]
        return TILE_EMPTY

    def set_tile(self, lx: int, ly: int, tile_id: int) -> None:
        if 0 <= lx < CHUNK_SIZE and 0 <= ly < CHUNK_SIZE:
            self.tiles[ly * CHUNK_SIZE + lx] = tile_id
            self.dirty = True


class TileMap:
    """
    World tilemap with on-demand chunk loading / generation.

    Coordinate systems
    ------------------
    Tile coords (tx, ty): integer grid position across the whole world.
    Pixel coords (px, py): tx * TILE_SIZE, ty * TILE_SIZE.
    Chunk coords (cx, cy): tx // CHUNK_SIZE, ty // CHUNK_SIZE.
    Local coords (lx, ly): tx % CHUNK_SIZE, ty % CHUNK_SIZE.
    """

    def __init__(self, seed: int = 42) -> None:
        self._seed   = seed
        self._chunks: dict[tuple[int, int], Chunk] = {}
        # Tile surface cache (shared across chunks)
        self._tile_surfs: dict[int, pygame.Surface] = {}
        self._asset_manager = None   # injected after init

    def inject_assets(self, asset_manager) -> None:
        self._asset_manager = asset_manager

    # ── Tile access ───────────────────────────────────────────────────────

    def get_tile(self, tx: int, ty: int) -> int:
        cx, cy, lx, ly = self._decompose(tx, ty)
        chunk = self._get_or_gen_chunk(cx, cy)
        return chunk.get_tile(lx, ly)

    def set_tile(self, tx: int, ty: int, tile_id: int) -> None:
        cx, cy, lx, ly = self._decompose(tx, ty)
        chunk = self._get_or_gen_chunk(cx, cy)
        chunk.set_tile(lx, ly, tile_id)

    def get_tile_at_pixel(self, px: float, py: float) -> int:
        return self.get_tile(int(px) // TILE_SIZE, int(py) // TILE_SIZE)

    def set_tile_at_pixel(self, px: float, py: float, tile_id: int) -> None:
        self.set_tile(int(px) // TILE_SIZE, int(py) // TILE_SIZE, tile_id)

    # ── Chunk lifecycle ───────────────────────────────────────────────────

    def update(self, camera_cx: int, camera_cy: int) -> None:
        """Load chunks near camera; unload distant ones."""
        needed: set[tuple[int, int]] = set()
        for dy in range(-LOAD_RADIUS, LOAD_RADIUS + 1):
            for dx in range(-LOAD_RADIUS, LOAD_RADIUS + 1):
                needed.add((camera_cx + dx, camera_cy + dy))

        # Generate missing
        for key in needed:
            if key not in self._chunks:
                self._chunks[key] = self._generate_chunk(*key)

        # Unload far chunks (keep a larger margin to avoid thrashing)
        far_keys = [
            k for k in self._chunks
            if abs(k[0] - camera_cx) > LOAD_RADIUS + 2
            or abs(k[1] - camera_cy) > LOAD_RADIUS + 2
        ]
        for k in far_keys:
            del self._chunks[k]

    # ── Rendering ─────────────────────────────────────────────────────────

    def draw(
        self,
        surface: pygame.Surface,
        camera_offset: tuple[int, int],
        visible_rect: pygame.Rect,
    ) -> None:
        ox, oy = camera_offset
        for chunk in self._chunks.values():
            chunk_px = chunk.cx * CHUNK_PIXEL_SIZE
            chunk_py = chunk.cy * CHUNK_PIXEL_SIZE
            chunk_rect = pygame.Rect(chunk_px, chunk_py,
                                     CHUNK_PIXEL_SIZE, CHUNK_PIXEL_SIZE)
            if not visible_rect.colliderect(chunk_rect):
                continue

            if chunk.dirty or chunk.surface is None:
                chunk.surface = self._render_chunk(chunk)
                chunk.dirty   = False

            surface.blit(chunk.surface, (chunk_px + ox, chunk_py + oy))

    def _render_chunk(self, chunk: Chunk) -> pygame.Surface:
        surf = pygame.Surface((CHUNK_PIXEL_SIZE, CHUNK_PIXEL_SIZE), pygame.SRCALPHA)
        for ly in range(CHUNK_SIZE):
            for lx in range(CHUNK_SIZE):
                tile_id = chunk.get_tile(lx, ly)
                if tile_id == TILE_EMPTY:
                    continue
                tile_surf = self._get_tile_surf(tile_id)
                surf.blit(tile_surf, (lx * TILE_SIZE, ly * TILE_SIZE))
        return surf

    def _get_tile_surf(self, tile_id: int) -> pygame.Surface:
        if tile_id not in self._tile_surfs:
            if self._asset_manager:
                try:
                    self._tile_surfs[tile_id] = \
                        self._asset_manager.get_tile_surface(tile_id)
                    return self._tile_surfs[tile_id]
                except Exception:
                    pass
            # Fallback: solid color
            surf = pygame.Surface((TILE_SIZE, TILE_SIZE))
            colors = {
                TILE_SOIL:   COLOR_SOIL,
                TILE_GRASS:  COLOR_MOSS,
                TILE_STONE:  (100, 100, 110),
                TILE_WOOD:   (110, 70, 30),
                TILE_WATER:  COLOR_WATER,
                TILE_LEAF:   (60, 120, 40),
                TILE_FUNGUS: (92, 52, 114),
                TILE_TUNNEL: (35, 22, 10),
                TILE_GRAVEL: (130, 120, 100),
                TILE_WALL:   (80, 75, 70),
            }
            surf.fill(colors.get(tile_id, (80, 80, 80)))
            self._tile_surfs[tile_id] = surf
        return self._tile_surfs[tile_id]

    # ── World generation ─────────────────────────────────────────────────

    def _generate_chunk(self, cx: int, cy: int) -> Chunk:
        chunk = Chunk(cx=cx, cy=cy)
        rng   = random.Random(self._hash(cx, cy))

        for ly in range(CHUNK_SIZE):
            for lx in range(CHUNK_SIZE):
                # World tile coords
                tx = cx * CHUNK_SIZE + lx
                ty = cy * CHUNK_SIZE + ly
                chunk.set_tile(lx, ly, self._generate_tile(tx, ty, rng))

        chunk.dirty = True
        return chunk

    def _generate_tile(self, tx: int, ty: int, rng: random.Random) -> int:
        """Produce a tile ID for world tile (tx, ty)."""
        # Surface height curve: gentle hills using hash-noise
        surface_y = self._surface_height(tx)

        # ── Underground layer ──────────────────────────────────────────
        if ty > surface_y + 3:
            depth = ty - surface_y
            r = self._noise(tx * 0.08, ty * 0.08)

            if depth < 6:
                return TILE_SOIL
            if depth < 12:
                return TILE_SOIL if r > 0.25 else TILE_GRAVEL
            if depth < 20:
                # Tunnel pockets
                if r > 0.68:
                    return TILE_TUNNEL
                return TILE_SOIL
            # Deep: fungal pockets
            if r > 0.72:
                return TILE_FUNGUS
            return TILE_STONE

        # ── Surface layer ───────────────────────────────────────────────
        if ty == surface_y:
            biome = self._biome_at(tx)
            if biome == BIOME_DRIVEWAY:
                return TILE_STONE
            if biome == BIOME_WETLANDS:
                r = self._noise(tx * 0.15, ty * 0.15)
                return TILE_WATER if r > 0.55 else TILE_GRASS
            if biome == BIOME_FOREST:
                r = self._noise(tx * 0.2, ty * 0.2)
                return TILE_WOOD if r > 0.7 else TILE_GRASS
            return TILE_GRASS

        if ty == surface_y + 1:
            return TILE_SOIL
        if ty <= surface_y - 1:
            return TILE_EMPTY    # sky

        # Just below surface
        return TILE_SOIL

    def _surface_height(self, tx: int) -> int:
        """Return surface tile-Y for a given tile-X (gentle landscape)."""
        # Layer multiple frequencies of hash-noise
        n  = self._noise(tx * 0.05,  0) * 4
        n += self._noise(tx * 0.12,  100) * 2
        n += self._noise(tx * 0.25,  200) * 1
        base = 20   # tiles from top
        return base + int(n)

    def _biome_at(self, tx: int) -> int:
        """Assign a biome based on horizontal position."""
        x = tx % 256   # wrap
        if x < 40:   return BIOME_DRIVEWAY
        if x < 80:   return BIOME_GARDEN
        if x < 120:  return BIOME_FOREST
        if x < 160:  return BIOME_WETLANDS
        if x < 200:  return BIOME_GARDEN
        return BIOME_GARDEN

    # ── Noise / hash helpers ─────────────────────────────────────────────

    def _noise(self, x: float, y: float) -> float:
        """Seeded smooth noise in [0, 1] using integer hash."""
        ix, iy = int(math.floor(x)), int(math.floor(y))
        fx, fy = x - ix, y - iy
        # Smoothstep
        ux = fx * fx * (3 - 2 * fx)
        uy = fy * fy * (3 - 2 * fy)

        def h(a, b):
            v = self._hash(a + self._seed, b)
            return (v % 1000) / 1000.0

        return (
            h(ix,   iy)   * (1 - ux) * (1 - uy) +
            h(ix+1, iy)   * ux       * (1 - uy) +
            h(ix,   iy+1) * (1 - ux) * uy       +
            h(ix+1, iy+1) * ux       * uy
        )

    @staticmethod
    def _hash(a: int, b: int) -> int:
        h = (a * 374761393 + b * 668265263) ^ (a >> 13)
        h = (h ^ (h >> 15)) * 2246822519
        return abs(h ^ (h >> 13))

    # ── Coordinate helpers ────────────────────────────────────────────────

    @staticmethod
    def _decompose(tx: int, ty: int) -> tuple[int, int, int, int]:
        cx = tx // CHUNK_SIZE if tx >= 0 else (tx - CHUNK_SIZE + 1) // CHUNK_SIZE
        cy = ty // CHUNK_SIZE if ty >= 0 else (ty - CHUNK_SIZE + 1) // CHUNK_SIZE
        lx = tx - cx * CHUNK_SIZE
        ly = ty - cy * CHUNK_SIZE
        return cx, cy, lx, ly

    def _get_or_gen_chunk(self, cx: int, cy: int) -> Chunk:
        key = (cx, cy)
        if key not in self._chunks:
            self._chunks[key] = self._generate_chunk(cx, cy)
        return self._chunks[key]
