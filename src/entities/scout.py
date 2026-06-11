"""
entities/scout.py — Scout, the player-controlled worker ant.

Movement systems implemented
-----------------------------
* Grounded running with sprint
* Variable-height jumping
* Wall-climbing on climbable tiles
* Surface-tension water walking
* Wind physics (applied as external force)
* Antenna radar visual pulse
* Stamina drain / recovery
* Hunger and hydration tracking
* Injury state machine
* Ability unlock flags
"""

from __future__ import annotations

import math
from enum import IntEnum, auto
from typing import TYPE_CHECKING

import pygame

from src.entities.entity import Entity
from src.constants import (
    TILE_SIZE,
    SCOUT_SPEED, SCOUT_CLIMB_SPEED, SCOUT_JUMP_FORCE, SCOUT_GRAVITY,
    SCOUT_MAX_FALL, SCOUT_SPRINT_MULT, SCOUT_ANTENNA_RANGE,
    SCOUT_STAMINA_MAX, SCOUT_STAMINA_SPRINT, SCOUT_STAMINA_RECOVER,
    SCOUT_STAMINA_SWIM, SCOUT_HUNGER_MAX, SCOUT_HUNGER_DRAIN,
    SCOUT_HUNGER_IDLE, SCOUT_HYDRATION_MAX, SCOUT_HYDRATION_DRAIN,
    HEALTH_IMPAIRED_THRESHOLD, HEALTH_CRITICAL_THRESHOLD,
    SPR_SCOUT, COLOR_AMBER, COLOR_DANGER, COLOR_MOSS,
    COLOR_PHEROMONE_A,
)

if TYPE_CHECKING:
    from src.game_context import GameContext


# Scout animation frame indices within the sprite sheet
class Frame(IntEnum):
    IDLE    = 0
    WALK_1  = 1
    WALK_2  = 2
    WALK_3  = 3
    JUMP    = 4
    FALL    = 5
    CLIMB   = 6
    HURT    = 7


class InjuryState(IntEnum):
    HEALTHY  = auto()
    IMPAIRED = auto()
    CRITICAL = auto()


class Scout(Entity):
    """
    Player-controlled ant.

    Input handling is separated from physics: ``handle_input()`` reads the
    keyboard state each frame and sets desired velocity / intent flags.
    ``update()`` then applies physics on the fixed timestep.
    """

    # Sprite dimensions on the sheet
    FRAME_W: int = 24
    FRAME_H: int = 20

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, w=20, h=16)

        # ── Vitals ───────────────────────────────────────────────────────
        self.health:     float = 100.0
        self.health_max: float = 100.0
        self.hunger:     float = SCOUT_HUNGER_MAX
        self.hydration:  float = SCOUT_HYDRATION_MAX
        self.stamina:    float = SCOUT_STAMINA_MAX

        # ── Physics state ─────────────────────────────────────────────
        self.grounded:      bool  = False
        self.on_wall:       bool  = False
        self.in_water:      bool  = False
        self.climbing:      bool  = False
        self.jump_held:     bool  = False
        self.jump_buffer:   float = 0.0     # coyote time timer
        self.facing:        int   = 1        # +1 right, -1 left

        # ── Input intent (set by handle_input, consumed by update) ────
        self._want_move_x:  float = 0.0     # -1, 0, +1
        self._want_move_y:  float = 0.0     # for climbing
        self._want_jump:    bool  = False
        self._want_sprint:  bool  = False
        self._want_interact: bool = False

        # ── Ability flags ─────────────────────────────────────────────
        self.abilities: set[str] = set()

        # ── Animation ────────────────────────────────────────────────
        self._frame:         Frame = Frame.IDLE
        self._anim_timer:    float = 0.0
        self._anim_interval: float = 0.12   # seconds per walk frame
        self._walk_frame:    int   = 0

        # ── Antenna radar pulse ───────────────────────────────────────
        self._radar_timer:   float = 0.0
        self._radar_pulse:   float = 0.0    # 0..1

        # ── Injury ────────────────────────────────────────────────────
        self.injury: InjuryState = InjuryState.HEALTHY
        self._hurt_timer:    float = 0.0

        # ── Pheromone drop timer ───────────────────────────────────────
        self._phero_timer:   float = 0.0

        # ── Sprite surface ────────────────────────────────────────────
        self._sheet: pygame.Surface | None = None
        self._last_safe_x: float = x
        self._last_safe_y: float = y

    # ── Input ─────────────────────────────────────────────────────────────

    def handle_input(self, keys: pygame.key.ScancodeWrapper) -> None:
        """Read keyboard state; convert to intent flags."""
        self._want_move_x = 0.0
        self._want_move_y = 0.0

        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self._want_move_x -= 1.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self._want_move_x += 1.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            self._want_move_y -= 1.0
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self._want_move_y += 1.0

        self._want_sprint   = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        self._want_interact = keys[pygame.K_e] or keys[pygame.K_RETURN]

        # Jump pressed this frame handled via event queue (see handle_event)

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle discrete input events (jump, interact)."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_z):
                self._want_jump = True

    # ── Update (called on fixed timestep) ────────────────────────────────

    def update(self, dt: float, ctx: "GameContext") -> None:
        if not self.active:
            return

        env = ctx.environment.state

        # Apply external wind force when airborne / exposed
        if not self.grounded and not self.climbing:
            wind_effect = 0.3 if "glass_climb" not in self.abilities else 0.1
            self.vx += env.wind_x * wind_effect * dt
            self.vy += env.wind_y * wind_effect * dt

        self._apply_movement(dt, ctx)
        self._update_vitals(dt, env)
        self._update_injury()
        self._update_animation(dt)
        self._update_radar(dt)

        # Coyote time countdown
        if self.grounded:
            self.jump_buffer = 0.12
        else:
            self.jump_buffer = max(0.0, self.jump_buffer - dt)

        # Consume jump intent
        self._want_jump = False

        # Record last safe position (grounded, healthy)
        if self.grounded and self.injury != InjuryState.CRITICAL:
            self._last_safe_x = self._x
            self._last_safe_y = self._y

        # Pheromone drop handled in GameContext (needs PheromoneSystem)

    def _apply_movement(self, dt: float, ctx: "GameContext") -> None:
        collision = ctx.collision
        tilemap   = ctx.tilemap

        # ── Climbing ──────────────────────────────────────────────────
        if self.climbing and self.on_wall:
            speed = SCOUT_CLIMB_SPEED
            if self.injury == InjuryState.IMPAIRED:
                speed *= 0.6
            elif self.injury == InjuryState.CRITICAL:
                speed *= 0.3

            self.vx = self._want_move_x * speed * 0.5
            self.vy = self._want_move_y * speed
            # No gravity while climbing
        else:
            # ── Horizontal ────────────────────────────────────────────
            speed = SCOUT_SPEED
            if self.injury == InjuryState.IMPAIRED:
                speed *= 0.65
            elif self.injury == InjuryState.CRITICAL:
                speed *= 0.35

            if self._want_sprint and self.stamina > 0:
                speed *= SCOUT_SPRINT_MULT
                self.stamina -= SCOUT_STAMINA_SPRINT * dt

            target_vx = self._want_move_x * speed
            # Smooth acceleration / deceleration
            accel = 800.0 * dt
            if abs(target_vx - self.vx) < accel:
                self.vx = target_vx
            else:
                self.vx += math.copysign(accel, target_vx - self.vx)

            # ── Jump ──────────────────────────────────────────────────
            if self._want_jump and self.jump_buffer > 0:
                self.vy = SCOUT_JUMP_FORCE
                self.jump_buffer = 0.0
                self.grounded   = False
                ctx.particles.emit_dust(self.rect.centerx, self.rect.bottom)
                ctx.event_bus.publish("scout_jumped")

            # ── Gravity ───────────────────────────────────────────────
            if self.in_water and "depth_diving" not in self.abilities:
                self.vy += SCOUT_GRAVITY * 0.15 * dt  # buoyancy
            else:
                self.vy += SCOUT_GRAVITY * dt

            # Terminal velocity
            self.vy = min(self.vy, SCOUT_MAX_FALL)

        # ── Resolve collisions ────────────────────────────────────────
        dx = self.vx * dt
        dy = self.vy * dt

        new_rect, self.vx, self.vy, result = collision.resolve(
            self.rect, dx, dy, tilemap
        )

        prev_grounded = self.grounded
        self.grounded  = result.grounded
        self.in_water  = result.in_water
        self.on_wall   = result.on_left_wall or result.on_right_wall

        # Enable climbing on climbable walls
        if self.on_wall and result.on_climbable:
            if self._want_move_y != 0 or self._want_move_x != 0:
                self.climbing = True
        else:
            self.climbing = False

        # Land impact
        if not prev_grounded and self.grounded:
            impact_speed = abs(self.vy)
            if impact_speed > 250:
                damage = (impact_speed - 250) * 0.05
                self.take_damage(damage, ctx)
                if impact_speed > 350:
                    ctx.camera.shake(0.15, impact_speed * 0.01)
                ctx.particles.emit_dust(self.rect.centerx, self.rect.bottom, n=6)
                ctx.event_bus.publish("scout_landed", speed=impact_speed)

        # Water entry
        if self.in_water and not prev_grounded:
            ctx.particles.emit_water_splash(self.rect.centerx, self.rect.bottom)

        # Update float position from resolved rect
        self._x = float(new_rect.x)
        self._y = float(new_rect.y)
        self.rect = new_rect

        # Facing direction
        if self._want_move_x > 0:
            self.facing = 1
        elif self._want_move_x < 0:
            self.facing = -1

    def _update_vitals(self, dt: float, env) -> None:
        moving = abs(self.vx) > 5 or abs(self.vy) > 5
        drain  = SCOUT_HUNGER_DRAIN if moving else SCOUT_HUNGER_IDLE
        self.hunger     = max(0.0, self.hunger     - drain * dt)
        self.hydration  = max(0.0, self.hydration  - SCOUT_HYDRATION_DRAIN * dt)

        if self.in_water:
            self.stamina = max(0.0, self.stamina - SCOUT_STAMINA_SWIM * dt)
        elif not self._want_sprint:
            self.stamina = min(SCOUT_STAMINA_MAX,
                               self.stamina + SCOUT_STAMINA_RECOVER * dt)

        # Starvation damage
        if self.hunger <= 0:
            self.health = max(0.0, self.health - 2.0 * dt)
        if self.hydration <= 0:
            self.health = max(0.0, self.health - 3.0 * dt)

    def _update_injury(self) -> None:
        ratio = self.health / self.health_max
        if ratio <= 0:
            self.destroy()
        elif ratio <= HEALTH_CRITICAL_THRESHOLD:
            self.injury = InjuryState.CRITICAL
        elif ratio <= HEALTH_IMPAIRED_THRESHOLD:
            self.injury = InjuryState.IMPAIRED
        else:
            self.injury = InjuryState.HEALTHY

        if self._hurt_timer > 0:
            self._hurt_timer -= 0.016  # approx 1 frame

    def _update_animation(self, dt: float) -> None:
        if self._hurt_timer > 0:
            self._frame = Frame.HURT
            return
        if self.climbing:
            self._frame = Frame.CLIMB
            return
        if not self.grounded:
            self._frame = Frame.FALL if self.vy > 0 else Frame.JUMP
            return
        if abs(self.vx) > 5:
            self._anim_timer += dt
            if self._anim_timer >= self._anim_interval:
                self._anim_timer -= self._anim_interval
                self._walk_frame  = (self._walk_frame + 1) % 3
            self._frame = Frame(Frame.WALK_1 + self._walk_frame)
        else:
            self._frame = Frame.IDLE
            self._anim_timer = 0.0

    def _update_radar(self, dt: float) -> None:
        self._radar_timer += dt
        period = 2.5
        self._radar_pulse = 0.5 + 0.5 * math.sin(
            (self._radar_timer % period) / period * math.tau
        )

    # ── Public API ────────────────────────────────────────────────────────

    def take_damage(self, amount: float, ctx: "GameContext") -> None:
        self.health       = max(0.0, self.health - amount)
        self._hurt_timer  = 0.3
        ctx.event_bus.publish("scout_hurt", amount=amount)

    def heal(self, amount: float) -> None:
        self.health = min(self.health_max, self.health + amount)

    def eat(self, nutrition: float) -> None:
        self.hunger = min(SCOUT_HUNGER_MAX, self.hunger + nutrition)

    def drink(self, amount: float) -> None:
        self.hydration = min(SCOUT_HYDRATION_MAX, self.hydration + amount)

    def unlock_ability(self, ability_id: str, ctx: "GameContext") -> None:
        if ability_id not in self.abilities:
            self.abilities.add(ability_id)
            ctx.event_bus.publish("ability_unlocked", ability_id=ability_id)

    def has_ability(self, ability_id: str) -> bool:
        return ability_id in self.abilities

    def respawn_at_safe(self) -> None:
        self._x = self._last_safe_x
        self._y = self._last_safe_y
        self.rect.x = int(self._x)
        self.rect.y = int(self._y)
        self.vx = 0.0
        self.vy = 0.0
        self.health = self.health_max * 0.4   # revive at low health

    # ── Draw ──────────────────────────────────────────────────────────────

    def draw(
        self,
        surface: pygame.Surface,
        camera_offset: tuple[int, int],
    ) -> None:
        ox, oy = camera_offset
        sx = self.rect.x + ox
        sy = self.rect.y + oy

        # Antenna radar pulse ring
        r = int(SCOUT_ANTENNA_RANGE * self._radar_pulse * 0.4)
        alpha = int((1.0 - self._radar_pulse) * 60)
        if r > 2 and alpha > 0:
            ring = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(ring, (*COLOR_AMBER[:3], alpha),
                               (r + 1, r + 1), r, 1)
            surface.blit(ring, (sx + self.rect.width // 2 - r - 1,
                                sy + self.rect.height // 2 - r - 1))

        # Sprite
        if self._sheet is not None:
            frame_rect = pygame.Rect(
                self._frame * self.FRAME_W, 0,
                self.FRAME_W, self.FRAME_H,
            )
            frame_surf = self._sheet.subsurface(frame_rect)
            if self.facing < 0:
                frame_surf = pygame.transform.flip(frame_surf, True, False)
            # Injury tint
            if self.injury == InjuryState.CRITICAL:
                tinted = frame_surf.copy()
                tinted.fill((200, 50, 50, 80), special_flags=pygame.BLEND_RGBA_ADD)
                frame_surf = tinted
            surface.blit(frame_surf, (sx - 2, sy - 4))
        else:
            # Fallback: simple oval placeholder
            color = (60, 35, 15)
            if self.injury == InjuryState.CRITICAL:
                color = COLOR_DANGER
            elif self.injury == InjuryState.IMPAIRED:
                color = COLOR_AMBER
            pygame.draw.ellipse(surface, color,
                                pygame.Rect(sx, sy, self.rect.width,
                                            self.rect.height))
            # Eye
            ex = sx + (self.rect.width // 2 + 5 * self.facing)
            ey = sy + 3
            pygame.draw.circle(surface, (220, 200, 50), (ex, ey), 2)

    def inject_sheet(self, sheet: pygame.Surface) -> None:
        """Called by GameContext after asset manager is ready."""
        self._sheet = sheet
