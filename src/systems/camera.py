"""
systems/camera.py — Smooth-follow camera with look-ahead and bounds clamping.

The camera converts world-space coordinates to screen-space.  All rendering
code uses ``camera.world_to_screen(rect)`` before drawing.

Design
------
* The target is Scout's world position.
* Each frame the camera lerps toward (target + look-ahead offset) using
  exponential smoothing: ``pos += (target - pos) * speed * dt``.
* The camera never shows outside the world boundary when bounds are set.
"""

from __future__ import annotations

import pygame
from src.constants import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    CAMERA_LERP, CAMERA_LOOK_AHEAD,
)


class Camera:
    """Smooth-follow camera.

    Parameters
    ----------
    world_width, world_height : int
        Full world size in pixels.  Camera will be clamped to these.
    """

    def __init__(self, world_width: int, world_height: int) -> None:
        self.world_width  = world_width
        self.world_height = world_height

        # Camera's top-left corner in world space (float for smooth lerp)
        self._x: float = 0.0
        self._y: float = 0.0

        # Shake system
        self._shake_timer:     float = 0.0
        self._shake_intensity: float = 0.0
        self._shake_ox: float = 0.0
        self._shake_oy: float = 0.0

        # Optional: store last known facing direction for look-ahead
        self._facing: int = 1   # +1 right, -1 left

    # ── Properties ────────────────────────────────────────────────────────

    @property
    def offset(self) -> tuple[int, int]:
        """Screen-space origin of the world, including shake offset."""
        ox = int(-self._x + self._shake_ox)
        oy = int(-self._y + self._shake_oy)
        return (ox, oy)

    @property
    def rect(self) -> pygame.Rect:
        """Visible world rectangle (for culling)."""
        return pygame.Rect(
            int(self._x), int(self._y),
            SCREEN_WIDTH, SCREEN_HEIGHT
        )

    # ── Update ────────────────────────────────────────────────────────────

    def update(self, target_rect: pygame.Rect, facing: int, dt: float) -> None:
        """Lerp the camera toward the target each frame.

        Parameters
        ----------
        target_rect : pygame.Rect
            The entity being followed (Scout's world rect).
        facing : int
            +1 if moving right, -1 if moving left.
        dt : float
            Delta time in seconds.
        """
        self._facing = facing

        # Desired position: centre target on screen with look-ahead
        look = self._facing * CAMERA_LOOK_AHEAD
        desired_x = target_rect.centerx - SCREEN_WIDTH  // 2 + look
        desired_y = target_rect.centery - SCREEN_HEIGHT // 2

        # Exponential lerp
        t = min(1.0, CAMERA_LERP * dt)
        self._x += (desired_x - self._x) * t
        self._y += (desired_y - self._y) * t

        # Clamp to world bounds
        self._x = max(0.0, min(self._x, self.world_width  - SCREEN_WIDTH))
        self._y = max(0.0, min(self._y, self.world_height - SCREEN_HEIGHT))

        # Update shake
        self._update_shake(dt)

    def _update_shake(self, dt: float) -> None:
        if self._shake_timer > 0:
            self._shake_timer -= dt
            import random, math
            angle = random.uniform(0, math.tau)
            self._shake_ox = math.cos(angle) * self._shake_intensity
            self._shake_oy = math.sin(angle) * self._shake_intensity
            # Decay intensity over remaining shake time
            self._shake_intensity *= max(0.0, 1.0 - dt * 8)
        else:
            self._shake_ox = 0.0
            self._shake_oy = 0.0

    # ── Coordinate conversion ─────────────────────────────────────────────

    def world_to_screen(self, world_rect: pygame.Rect) -> pygame.Rect:
        """Translate a world-space rect to screen-space for drawing."""
        ox, oy = self.offset
        return pygame.Rect(
            world_rect.x + ox,
            world_rect.y + oy,
            world_rect.width,
            world_rect.height,
        )

    def world_pos_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
        ox, oy = self.offset
        return (int(wx + ox), int(wy + oy))

    def screen_to_world(self, sx: int, sy: int) -> tuple[float, float]:
        ox, oy = self.offset
        return (sx - ox, sy - oy)

    def is_visible(self, world_rect: pygame.Rect) -> bool:
        """Return True if *world_rect* intersects the visible area."""
        return self.rect.colliderect(world_rect)

    # ── Effects ───────────────────────────────────────────────────────────

    def shake(self, duration: float, intensity: float) -> None:
        """Trigger a camera shake event.

        Parameters
        ----------
        duration : float
            How long (seconds) the shake lasts.
        intensity : float
            Maximum pixel displacement per frame.
        """
        self._shake_timer     = max(self._shake_timer, duration)
        self._shake_intensity = max(self._shake_intensity, intensity)

    def snap_to(self, wx: float, wy: float) -> None:
        """Instantly reposition camera, bypassing lerp."""
        self._x = wx - SCREEN_WIDTH  // 2
        self._y = wy - SCREEN_HEIGHT // 2
