"""
entities/creatures.py — Creature base class and concrete implementations.

AI is behaviour-tree-like but implemented as simple state machines.
Each creature has a State enum, entry/exit hooks, and per-state update logic.

Creatures implemented
---------------------
* GardenSpider  — weaves web, ambushes prey, patrol cycle
* JumpingSpider — curious approach, head-tilt, becomes friendly
* GenericAnt    — wanders trail, territorial zone defence
* RhinoBeetle   — passive giant, follows daily route
* Firefly       — nocturnal, bioluminescent, passive
"""

from __future__ import annotations

import math
import random
from enum import IntEnum, auto
from typing import TYPE_CHECKING

import pygame

from src.entities.entity import Entity
from src.constants import (
    TILE_SIZE, SCOUT_ANTENNA_RANGE,
    COLOR_DANGER, COLOR_AMBER, COLOR_MOSS, COLOR_BIOLUM,
)

if TYPE_CHECKING:
    from src.game_context import GameContext


# ── Base creature ─────────────────────────────────────────────────────────

class CreatureState(IntEnum):
    IDLE     = auto()
    WANDER   = auto()
    PATROL   = auto()
    ALERT    = auto()
    CHASE    = auto()
    ATTACK   = auto()
    FLEE     = auto()
    SPECIAL  = auto()


class Creature(Entity):
    """Base class for all NPCs and enemies."""

    # Subclasses override these
    SPECIES:      str   = "unknown"
    THREAT_LEVEL: int   = 0
    WIDTH:        int   = 16
    HEIGHT:       int   = 12
    SPEED:        float = 40.0
    VISION_RANGE: float = 80.0
    ATTACK_RANGE: float = 20.0
    ATTACK_DMG:   float = 5.0
    ATTACK_COOL:  float = 1.2
    BODY_COLOR:   tuple = (80, 60, 40)

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, self.WIDTH, self.HEIGHT)
        self.state:         CreatureState = CreatureState.IDLE
        self._state_timer:  float = 0.0
        self._attack_timer: float = 0.0
        self.friendly:      bool  = False
        self.vy:            float = 0.0
        self._patrol_pts:   list[tuple[float, float]] = []
        self._patrol_idx:   int   = 0
        self._wander_dir:   int   = 1
        self._wander_timer: float = 0.0
        self._gravity_on:   bool  = True

    # ── Update ────────────────────────────────────────────────────────────

    def update(self, dt: float, ctx: "GameContext") -> None:
        if not self.active:
            return

        # Simple gravity
        if self._gravity_on and not self._is_on_ground(ctx):
            self.vy += 600.0 * dt
            self.vy  = min(self.vy, 400.0)
        else:
            self.vy = 0.0

        self._state_timer  -= dt
        self._attack_timer -= dt

        self._run_state(dt, ctx)

        # Apply gravity movement
        self._y += self.vy * dt
        self._clamp_to_ground(ctx)
        self.sync_rect()

    def _run_state(self, dt: float, ctx: "GameContext") -> None:
        """Dispatch to per-state update.  Override in subclasses for extra states."""
        scout = ctx.scout
        dist  = math.hypot(
            scout.rect.centerx - self.rect.centerx,
            scout.rect.centery - self.rect.centery,
        )

        if self.state == CreatureState.IDLE:
            if self._state_timer <= 0:
                self._set_state(CreatureState.WANDER, random.uniform(2, 5))
            self._maybe_detect(dist, ctx)

        elif self.state == CreatureState.WANDER:
            self._do_wander(dt)
            if self._state_timer <= 0:
                self._set_state(CreatureState.IDLE, random.uniform(1, 3))
            self._maybe_detect(dist, ctx)

        elif self.state == CreatureState.ALERT:
            # Face scout, decide whether to chase or flee
            if self._state_timer <= 0:
                if self.THREAT_LEVEL >= 3 and not self.friendly:
                    self._set_state(CreatureState.CHASE, 6.0)
                else:
                    self._set_state(CreatureState.WANDER, 3.0)

        elif self.state == CreatureState.CHASE:
            self._do_chase(dt, scout)
            if self._attack_timer <= 0 and dist <= self.ATTACK_RANGE:
                self._do_attack(ctx)
            if dist > self.VISION_RANGE * 1.5:
                self._set_state(CreatureState.WANDER, 3.0)

        elif self.state == CreatureState.ATTACK:
            if self._state_timer <= 0:
                self._set_state(CreatureState.CHASE, 4.0)

    def _maybe_detect(self, dist: float, ctx: "GameContext") -> None:
        if self.friendly:
            return
        if dist <= self.VISION_RANGE and self.THREAT_LEVEL >= 2:
            self._set_state(CreatureState.ALERT, 0.8)

    def _do_wander(self, dt: float) -> None:
        self._wander_timer -= dt
        if self._wander_timer <= 0:
            self._wander_dir   = random.choice([-1, 1])
            self._wander_timer = random.uniform(1.0, 3.0)
        self._x += self._wander_dir * self.SPEED * 0.4 * dt
        self.sync_rect()

    def _do_chase(self, dt: float, scout: Entity) -> None:
        dx = scout.rect.centerx - self.rect.centerx
        dist = abs(dx) + 1
        self._x += math.copysign(1, dx) * self.SPEED * dt
        self.sync_rect()

    def _do_attack(self, ctx: "GameContext") -> None:
        if not self.friendly:
            ctx.scout.take_damage(self.ATTACK_DMG, ctx)
        self._attack_timer = self.ATTACK_COOL
        self._set_state(CreatureState.ATTACK, 0.3)
        ctx.camera.shake(0.1, 4.0)

    def _set_state(self, state: CreatureState, duration: float) -> None:
        self.state        = state
        self._state_timer = duration

    def _is_on_ground(self, ctx: "GameContext") -> bool:
        probe = pygame.Rect(self.rect.x, self.rect.bottom, self.rect.width, 2)
        from src.constants import SOLID_TILES
        return ctx.collision.check_overlap(probe, ctx.tilemap, SOLID_TILES)

    def _clamp_to_ground(self, ctx: "GameContext") -> None:
        """Snap down to ground surface (simple version)."""
        from src.constants import SOLID_TILES
        for _ in range(4):
            probe = pygame.Rect(int(self._x), int(self._y) + self.HEIGHT,
                                self.WIDTH, 2)
            if ctx.collision.check_overlap(probe, ctx.tilemap, SOLID_TILES):
                self._y -= 1
            else:
                break

    # ── Draw ──────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface, camera_offset: tuple[int, int]) -> None:
        ox, oy = camera_offset
        sx = self.rect.x + ox
        sy = self.rect.y + oy

        # Threat indicator above creature when alert/chasing
        if self.state in (CreatureState.ALERT, CreatureState.CHASE, CreatureState.ATTACK):
            pygame.draw.circle(surface, COLOR_DANGER, (sx + self.WIDTH // 2, sy - 5), 3)

        self._draw_body(surface, sx, sy)

    def _draw_body(self, surface: pygame.Surface, sx: int, sy: int) -> None:
        """Subclasses override for custom appearance."""
        pygame.draw.ellipse(surface, self.BODY_COLOR,
                            (sx, sy, self.WIDTH, self.HEIGHT))


# ── Concrete creatures ────────────────────────────────────────────────────

class GardenSpider(Creature):
    SPECIES      = "garden_spider"
    THREAT_LEVEL = 4
    WIDTH        = 18
    HEIGHT       = 14
    SPEED        = 80.0
    VISION_RANGE = 60.0
    ATTACK_RANGE = 18.0
    ATTACK_DMG   = 18.0
    ATTACK_COOL  = 0.8
    BODY_COLOR   = (40, 20, 10)

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y)
        self._web_anchor = (x, y)   # centre of web territory

    def _maybe_detect(self, dist: float, ctx: "GameContext") -> None:
        # Spider detects vibration — also triggered by nearby pheromones
        nearby_phero = ctx.pheromones.query_near(
            self.rect.centerx, self.rect.centery, radius=32.0
        )
        if dist <= self.VISION_RANGE or nearby_phero:
            if self.THREAT_LEVEL >= 2 and not self.friendly:
                self._set_state(CreatureState.ALERT, 0.5)

    def _draw_body(self, surface: pygame.Surface, sx: int, sy: int) -> None:
        # Body
        pygame.draw.ellipse(surface, self.BODY_COLOR,
                            (sx + 2, sy + 2, 14, 10))
        # Head
        pygame.draw.circle(surface, (60, 30, 15), (sx + 16, sy + 6), 5)
        # 8 legs
        for i in range(4):
            offset_y = 2 + i * 3
            pygame.draw.line(surface, (30, 15, 5),
                             (sx + 4, sy + offset_y),
                             (sx - 6, sy + offset_y - 4), 1)
            pygame.draw.line(surface, (30, 15, 5),
                             (sx + 14, sy + offset_y),
                             (sx + 22, sy + offset_y - 4), 1)
        # Eyes (multiple)
        for ex, ey in [(sx + 14, sy + 3), (sx + 16, sy + 4), (sx + 18, sy + 3)]:
            pygame.draw.circle(surface, (200, 50, 50), (ex, ey), 1)


class JumpingSpider(Creature):
    SPECIES      = "jumping_spider"
    THREAT_LEVEL = 3
    WIDTH        = 14
    HEIGHT       = 12
    SPEED        = 100.0
    VISION_RANGE = 80.0
    ATTACK_RANGE = 16.0
    ATTACK_DMG   = 12.0
    ATTACK_COOL  = 1.5
    BODY_COLOR   = (70, 45, 20)

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y)
        self._curiosity_timer: float = 0.0
        self._head_tilt: float = 0.0

    def update(self, dt: float, ctx: "GameContext") -> None:
        super().update(dt, ctx)
        # Curiosity head tilt animation
        dist = math.hypot(
            ctx.scout.rect.centerx - self.rect.centerx,
            ctx.scout.rect.centery - self.rect.centery,
        )
        if dist < 80:
            self._curiosity_timer += dt
            self._head_tilt = math.sin(self._curiosity_timer * 3) * 10
        else:
            self._head_tilt = 0
            self._curiosity_timer = 0

    def _draw_body(self, surface: pygame.Surface, sx: int, sy: int) -> None:
        pygame.draw.ellipse(surface, self.BODY_COLOR, (sx, sy + 3, 10, 8))
        # Large front eyes (distinctive jumping spider feature)
        head_x = sx + 10
        head_y = sy + 2 + int(self._head_tilt * 0.1)
        pygame.draw.circle(surface, (60, 45, 25), (head_x, head_y + 3), 5)
        pygame.draw.circle(surface, (220, 240, 255), (head_x - 1, head_y + 2), 3)
        pygame.draw.circle(surface, (220, 240, 255), (head_x + 2, head_y + 3), 2)
        pygame.draw.circle(surface, COLOR_BIOLUM, (head_x - 1, head_y + 2), 1)


class GenericAnt(Creature):
    SPECIES      = "ant"
    THREAT_LEVEL = 1
    WIDTH        = 14
    HEIGHT       = 10
    SPEED        = 55.0
    VISION_RANGE = 48.0
    ATTACK_RANGE = 14.0
    ATTACK_DMG   = 4.0
    ATTACK_COOL  = 1.0
    BODY_COLOR   = (35, 20, 8)

    def __init__(self, x: float, y: float, colony_x: float = 0, colony_y: float = 0) -> None:
        super().__init__(x, y)
        self._colony_x = colony_x
        self._colony_y = colony_y
        self._carrying = False
        self._set_state(CreatureState.WANDER, random.uniform(2, 8))

    def _draw_body(self, surface: pygame.Surface, sx: int, sy: int) -> None:
        # Three body segments: head, thorax, abdomen
        pygame.draw.circle(surface, self.BODY_COLOR, (sx + 12, sy + 5), 3)   # head
        pygame.draw.ellipse(surface, self.BODY_COLOR, (sx + 5, sy + 3, 7, 5)) # thorax
        pygame.draw.ellipse(surface, self.BODY_COLOR, (sx, sy + 2, 6, 7))     # abdomen
        # Antennae
        pygame.draw.line(surface, (25, 14, 5),
                         (sx + 13, sy + 3), (sx + 17, sy - 3), 1)
        pygame.draw.line(surface, (25, 14, 5),
                         (sx + 12, sy + 3), (sx + 15, sy - 4), 1)
        # Carrying dot
        if self._carrying:
            pygame.draw.circle(surface, COLOR_AMBER, (sx + 13, sy - 4), 3)


class RhinoBeetle(Creature):
    SPECIES      = "rhino_beetle"
    THREAT_LEVEL = 0
    WIDTH        = 28
    HEIGHT       = 20
    SPEED        = 22.0
    VISION_RANGE = 0.0     # completely blind to Scout
    ATTACK_RANGE = 0.0
    ATTACK_DMG   = 0.0
    BODY_COLOR   = (25, 18, 8)

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y)
        # Follows a slow daily patrol route
        self._patrol_pts = [
            (x, y),
            (x + 200, y),
            (x + 400, y + 20),
            (x + 200, y + 10),
        ]
        self._patrol_idx = 0
        self._set_state(CreatureState.PATROL, 10.0)

    def _run_state(self, dt: float, ctx: "GameContext") -> None:
        # Always patrol; ignores Scout entirely
        if self._patrol_pts:
            target_x, target_y = self._patrol_pts[self._patrol_idx]
            dx = target_x - self._x
            if abs(dx) < 5:
                self._patrol_idx = (self._patrol_idx + 1) % len(self._patrol_pts)
            else:
                self._x += math.copysign(1, dx) * self.SPEED * dt
            self.sync_rect()

    def _draw_body(self, surface: pygame.Surface, sx: int, sy: int) -> None:
        # Large armoured shell
        pygame.draw.ellipse(surface, (35, 25, 12), (sx, sy + 4, 28, 16))
        # Shell shine
        pygame.draw.ellipse(surface, (55, 42, 20), (sx + 4, sy + 5, 20, 10))
        # Horn
        pygame.draw.polygon(surface, (45, 32, 14),
                            [(sx + 24, sy + 8), (sx + 32, sy + 2), (sx + 26, sy + 10)])
        # Head
        pygame.draw.circle(surface, (30, 20, 10), (sx + 26, sy + 10), 5)
        # Legs (stubby)
        for ly in [sy + 8, sy + 12, sy + 16]:
            pygame.draw.line(surface, (20, 14, 6), (sx + 4, ly),
                             (sx - 4, ly + 4), 2)
            pygame.draw.line(surface, (20, 14, 6), (sx + 22, ly),
                             (sx + 30, ly + 4), 2)


class Firefly(Creature):
    SPECIES      = "firefly"
    THREAT_LEVEL = 0
    WIDTH        = 10
    HEIGHT       = 8
    SPEED        = 35.0
    BODY_COLOR   = (30, 25, 10)

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y)
        self._gravity_on = False    # floats
        self._glow_timer: float = random.uniform(0, math.tau)
        self._glow:       float = 0.0
        self._float_offset: float = random.uniform(0, math.tau)

    def update(self, dt: float, ctx: "GameContext") -> None:
        # Only active at night
        if not ctx.environment.state.is_night:
            return
        self._glow_timer += dt
        self._glow = max(0.0, math.sin(self._glow_timer * 1.5)) ** 2
        # Gentle float
        self._y += math.sin(self._float_offset + self._glow_timer) * 8 * dt
        self._x += math.sin(self._glow_timer * 0.4) * self.SPEED * dt
        self.sync_rect()

    def draw(self, surface: pygame.Surface, camera_offset: tuple[int, int]) -> None:
        if not self.active:
            return
        ox, oy = camera_offset
        sx = self.rect.x + ox
        sy = self.rect.y + oy

        self._draw_body(surface, sx, sy)

        # Bioluminescent glow
        if self._glow > 0.05:
            r = int(6 + self._glow * 14)
            alpha = int(self._glow * 160)
            glow_surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (*COLOR_BIOLUM[:3], alpha),
                               (r, r), r)
            surface.blit(glow_surf, (sx + 5 - r, sy + 4 - r))

    def _draw_body(self, surface: pygame.Surface, sx: int, sy: int) -> None:
        pygame.draw.ellipse(surface, self.BODY_COLOR, (sx, sy, 10, 8))
        # Glow abdomen tip
        glow_color = tuple(int(c * self._glow) for c in COLOR_BIOLUM)
        if any(c > 10 for c in glow_color):
            pygame.draw.circle(surface, glow_color, (sx + 2, sy + 4), 3)


# ── Entity manager ────────────────────────────────────────────────────────

class EntityManager:
    """Stores and updates all active entities (creatures + items).

    Entities are bucketed by chunk key for spatial culling.
    """

    def __init__(self) -> None:
        self._entities:  list[Entity] = []

    def add(self, entity: Entity) -> None:
        self._entities.append(entity)

    def remove(self, entity: Entity) -> None:
        entity.active = False

    def update(self, dt: float, ctx: "GameContext") -> None:
        # Update all; prune dead
        for e in self._entities:
            if e.active:
                e.update(dt, ctx)
        self._entities = [e for e in self._entities if e.active]

    def draw(
        self,
        surface: pygame.Surface,
        camera_offset: tuple[int, int],
        visible_rect: pygame.Rect,
    ) -> None:
        for e in self._entities:
            if e.active and visible_rect.colliderect(e.rect):
                e.draw(surface, camera_offset)

    def get_near(self, x: float, y: float, radius: float) -> list[Entity]:
        r2 = radius * radius
        return [
            e for e in self._entities
            if e.active and
            (e.rect.centerx - x) ** 2 + (e.rect.centery - y) ** 2 <= r2
        ]

    def spawn_default_creatures(self, world_seed: int) -> None:
        """Populate the world with a starter set of creatures."""
        rng = random.Random(world_seed)
        # Garden spiders
        for _ in range(4):
            x = rng.randint(600, 2200)
            y = rng.randint(500, 700)
            self.add(GardenSpider(float(x), float(y)))
        # Jumping spiders
        for _ in range(3):
            x = rng.randint(800, 2000)
            y = rng.randint(500, 680)
            self.add(JumpingSpider(float(x), float(y)))
        # Generic ants
        for _ in range(12):
            x = rng.randint(400, 2600)
            y = rng.randint(550, 720)
            self.add(GenericAnt(float(x), float(y),
                                colony_x=1000.0, colony_y=640.0))
        # Rhino beetle
        for _ in range(2):
            x = rng.randint(900, 1800)
            y = rng.randint(560, 700)
            self.add(RhinoBeetle(float(x), float(y)))
        # Fireflies
        for _ in range(8):
            x = rng.randint(300, 2800)
            y = rng.randint(400, 650)
            self.add(Firefly(float(x), float(y)))
