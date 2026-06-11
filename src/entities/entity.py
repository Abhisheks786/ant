"""
entities/entity.py — Abstract base class for all game entities.

Every entity has:
  • A world-space rect (position + size)
  • A unique integer ID
  • An active flag (False = remove next frame)
  • Hooks: update(), draw(), on_event()
"""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from src.game_context import GameContext


_id_counter = itertools.count(1)


class Entity(ABC):
    """Base class for all world objects."""

    def __init__(self, x: float, y: float, w: int, h: int) -> None:
        self.id:     int  = next(_id_counter)
        self.rect:   pygame.Rect = pygame.Rect(int(x), int(y), w, h)
        self._x:     float = float(x)   # sub-pixel X
        self._y:     float = float(y)   # sub-pixel Y
        self.active: bool  = True       # False → removed next frame
        self.vx:     float = 0.0
        self.vy:     float = 0.0

    # ── Coordinate helpers ────────────────────────────────────────────────

    @property
    def x(self) -> float:
        return self._x

    @x.setter
    def x(self, value: float) -> None:
        self._x   = value
        self.rect.x = int(value)

    @property
    def y(self) -> float:
        return self._y

    @y.setter
    def y(self, value: float) -> None:
        self._y   = value
        self.rect.y = int(value)

    def sync_rect(self) -> None:
        """Push float position into rect.  Call after physics resolution."""
        self.rect.x = int(self._x)
        self.rect.y = int(self._y)

    # ── Abstract interface ────────────────────────────────────────────────

    @abstractmethod
    def update(self, dt: float, ctx: "GameContext") -> None:
        """Update logic, movement, AI.  Called once per fixed timestep."""
        ...

    @abstractmethod
    def draw(
        self,
        surface: pygame.Surface,
        camera_offset: tuple[int, int],
    ) -> None:
        """Render to *surface* using *camera_offset*."""
        ...

    def on_event(self, event: str, **kwargs) -> None:
        """Optional: handle a named game event."""
        pass

    def destroy(self) -> None:
        """Mark this entity for removal."""
        self.active = False
