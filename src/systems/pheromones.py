"""
systems/pheromones.py — Spatial pheromone trail network.

Scout and creatures deposit pheromone nodes that decay over time.
Nodes are stored in a spatial hash grid for fast proximity queries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterator

import pygame

from src.constants import (
    PHEROMONE_DECAY, PHEROMONE_STRENGTH, PHEROMONE_INTERVAL,
    PHEROMONE_RADIUS, SCOUT_ANTENNA_RANGE,
    COLOR_PHEROMONE_A, COLOR_PHEROMONE_B,
)

# Grid cell size for spatial hash (pixels)
_CELL_SIZE: int = 64


@dataclass
class PheromoneNode:
    x:          float
    y:          float
    strength:   float = PHEROMONE_STRENGTH
    owner:      str   = "scout"      # "scout" | "enemy_ant" | etc.
    message_id: str   = "trail"      # semantic meaning
    color:      tuple = field(default_factory=lambda: COLOR_PHEROMONE_A)


class PheromoneSystem:
    """Manages all pheromone nodes across the world."""

    def __init__(self) -> None:
        # Spatial hash: cell_key -> list of nodes
        self._grid:  dict[tuple[int, int], list[PheromoneNode]] = {}
        self._timer: float = 0.0    # countdown to next Scout deposit

    # ── Public API ────────────────────────────────────────────────────────

    def update(self, dt: float, scout_x: float, scout_y: float,
               scout_moving: bool) -> None:
        """Advance decay and optionally deposit a new Scout node."""
        self._timer -= dt
        if self._timer <= 0 and scout_moving:
            self._timer = PHEROMONE_INTERVAL
            self.deposit(scout_x, scout_y, "scout", "trail", COLOR_PHEROMONE_A)

        # Decay all nodes; remove dead ones
        dead: list[tuple[tuple[int, int], PheromoneNode]] = []
        for cell, nodes in self._grid.items():
            for node in nodes:
                node.strength -= dt / PHEROMONE_DECAY
                if node.strength <= 0:
                    dead.append((cell, node))
        for cell, node in dead:
            if cell in self._grid:
                try:
                    self._grid[cell].remove(node)
                except ValueError:
                    pass
            if cell in self._grid and not self._grid[cell]:
                del self._grid[cell]

    def deposit(
        self, x: float, y: float, owner: str,
        message_id: str, color: tuple,
    ) -> None:
        """Deposit a new pheromone node at (x, y)."""
        cell = self._cell_key(x, y)
        if cell not in self._grid:
            self._grid[cell] = []
        self._grid[cell].append(PheromoneNode(
            x=x, y=y, owner=owner,
            message_id=message_id, color=color,
        ))

    def query_near(
        self, x: float, y: float, radius: float = SCOUT_ANTENNA_RANGE,
    ) -> list[PheromoneNode]:
        """Return all nodes within *radius* pixels of (x, y)."""
        results: list[PheromoneNode] = []
        cx = int(x) // _CELL_SIZE
        cy = int(y) // _CELL_SIZE
        cell_range = math.ceil(radius / _CELL_SIZE)

        for dy in range(-cell_range, cell_range + 1):
            for dx in range(-cell_range, cell_range + 1):
                cell = (cx + dx, cy + dy)
                for node in self._grid.get(cell, []):
                    dist = math.hypot(node.x - x, node.y - y)
                    if dist <= radius:
                        results.append(node)
        return results

    def clear(self) -> None:
        self._grid.clear()
        self._timer = 0.0

    # ── Rendering ─────────────────────────────────────────────────────────

    def draw(
        self, surface: pygame.Surface,
        camera_offset: tuple[int, int],
        visible_rect: pygame.Rect,
    ) -> None:
        ox, oy = camera_offset
        for cell, nodes in self._grid.items():
            # Broad cull: skip cells outside camera view
            cell_px = cell[0] * _CELL_SIZE
            cell_py = cell[1] * _CELL_SIZE
            cell_rect = pygame.Rect(cell_px, cell_py, _CELL_SIZE, _CELL_SIZE)
            if not visible_rect.colliderect(cell_rect):
                continue

            for node in nodes:
                alpha  = int(node.strength * 160)
                r      = max(1, int(PHEROMONE_RADIUS * node.strength))
                color  = (*node.color[:3], alpha)
                sx     = int(node.x + ox)
                sy     = int(node.y + oy)
                surf   = pygame.Surface((r * 2 + 1, r * 2 + 1), pygame.SRCALPHA)
                pygame.draw.circle(surf, color, (r, r), r)
                surface.blit(surf, (sx - r, sy - r))

    # ── Serialisation (for save/load) ─────────────────────────────────────

    def to_list(self) -> list[dict]:
        result = []
        for nodes in self._grid.values():
            for n in nodes:
                result.append({
                    "x": n.x, "y": n.y,
                    "strength":   n.strength,
                    "owner":      n.owner,
                    "message_id": n.message_id,
                    "color":      list(n.color),
                })
        return result

    def from_list(self, data: list[dict]) -> None:
        self.clear()
        for d in data:
            node = PheromoneNode(
                x=d["x"], y=d["y"],
                strength=d["strength"],
                owner=d["owner"],
                message_id=d["message_id"],
                color=tuple(d["color"]),
            )
            cell = self._cell_key(node.x, node.y)
            if cell not in self._grid:
                self._grid[cell] = []
            self._grid[cell].append(node)

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _cell_key(x: float, y: float) -> tuple[int, int]:
        return (int(x) // _CELL_SIZE, int(y) // _CELL_SIZE)
