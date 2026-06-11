"""
systems/particles.py — Object-pooled particle emitter system.

A fixed-size pool avoids allocation per-particle.  Inactive slots are
recycled.  The system supports dust, spore clouds, pheromone wisps, and
rain splashes.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable

import pygame

from src.constants import (
    PARTICLE_POOL_SIZE,
    COLOR_SOIL, COLOR_MOSS, COLOR_AMBER, COLOR_BIOLUM,
)


@dataclass
class Particle:
    active:   bool  = False
    x:        float = 0.0
    y:        float = 0.0
    vx:       float = 0.0
    vy:       float = 0.0
    life:     float = 0.0     # remaining seconds
    max_life: float = 1.0
    radius:   float = 2.0
    color:    tuple = field(default_factory=lambda: (200, 200, 200))
    gravity:  float = 0.0     # optional downward pull
    drag:     float = 0.92    # velocity multiplier per frame


class ParticleSystem:
    """Pool-based particle manager.  Created once on GameContext."""

    def __init__(self) -> None:
        self._pool: list[Particle] = [Particle() for _ in range(PARTICLE_POOL_SIZE)]

    # ── Emission helpers ─────────────────────────────────────────────────

    def emit_dust(self, x: float, y: float, n: int = 4) -> None:
        """Kick up soil dust when Scout lands or digs."""
        for _ in range(n):
            angle = random.uniform(math.pi, math.tau)
            speed = random.uniform(20, 60)
            self._spawn(
                x=x + random.uniform(-4, 4),
                y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                life=random.uniform(0.2, 0.5),
                radius=random.uniform(1.5, 3.0),
                color=COLOR_SOIL,
                gravity=80.0,
                drag=0.88,
            )

    def emit_spore(self, x: float, y: float, n: int = 6) -> None:
        """Fungal spore cloud."""
        for _ in range(n):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(10, 40)
            self._spawn(
                x=x + random.uniform(-6, 6),
                y=y + random.uniform(-6, 6),
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                life=random.uniform(0.8, 1.6),
                radius=random.uniform(2.0, 4.5),
                color=COLOR_BIOLUM,
                gravity=-10.0,
                drag=0.95,
            )

    def emit_pheromone(self, x: float, y: float, color: tuple) -> None:
        """Wisp emitted when Scout deposits a pheromone mark."""
        for _ in range(3):
            self._spawn(
                x=x + random.uniform(-3, 3),
                y=y,
                vx=random.uniform(-8, 8),
                vy=random.uniform(-20, -5),
                life=random.uniform(0.4, 0.9),
                radius=random.uniform(2.0, 3.5),
                color=color,
                gravity=-5.0,
                drag=0.93,
            )

    def emit_water_splash(self, x: float, y: float) -> None:
        """Splash on entering water."""
        for _ in range(8):
            angle = random.uniform(math.pi, math.tau)
            speed = random.uniform(30, 90)
            self._spawn(
                x=x, y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                life=random.uniform(0.15, 0.4),
                radius=random.uniform(1.5, 3.0),
                color=(100, 160, 220),
                gravity=200.0,
                drag=0.85,
            )

    def emit_pickup(self, x: float, y: float) -> None:
        """Item pickup sparkle."""
        for _ in range(5):
            angle = random.uniform(0, math.tau)
            self._spawn(
                x=x, y=y,
                vx=math.cos(angle) * random.uniform(20, 50),
                vy=math.sin(angle) * random.uniform(20, 50),
                life=random.uniform(0.3, 0.6),
                radius=random.uniform(1.5, 2.5),
                color=COLOR_AMBER,
                gravity=0.0,
                drag=0.90,
            )

    # ── Update / Draw ─────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        for p in self._pool:
            if not p.active:
                continue
            p.life -= dt
            if p.life <= 0:
                p.active = False
                continue
            p.vx *= p.drag
            p.vy  = p.vy * p.drag + p.gravity * dt
            p.x  += p.vx * dt
            p.y  += p.vy * dt

    def draw(self, surface: pygame.Surface, camera_offset: tuple[int, int]) -> None:
        ox, oy = camera_offset
        for p in self._pool:
            if not p.active:
                continue
            alpha = int(255 * (p.life / p.max_life))
            color = (*p.color[:3], alpha) if len(p.color) == 3 else p.color
            sx = int(p.x + ox)
            sy = int(p.y + oy)
            r  = max(1, int(p.radius * (p.life / p.max_life)))
            # Draw with alpha using a tiny surface
            surf = pygame.Surface((r * 2 + 1, r * 2 + 1), pygame.SRCALPHA)
            pygame.draw.circle(surf, color, (r, r), r)
            surface.blit(surf, (sx - r, sy - r))

    # ── Pool management ───────────────────────────────────────────────────

    def _spawn(
        self, x: float, y: float, vx: float, vy: float,
        life: float, radius: float, color: tuple,
        gravity: float = 0.0, drag: float = 0.92,
    ) -> None:
        for p in self._pool:
            if not p.active:
                p.active   = True
                p.x, p.y   = x, y
                p.vx, p.vy = vx, vy
                p.life     = life
                p.max_life = life
                p.radius   = radius
                p.color    = color
                p.gravity  = gravity
                p.drag     = drag
                return
        # Pool exhausted — silently discard (no allocation)
