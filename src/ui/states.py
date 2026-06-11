"""
ui/states.py — State manager + all concrete game states.

States
------
* MainMenuState  — title screen with play/quit/continue
* GameplayState  — the running game world
* PauseState     — pause overlay over the frozen gameplay frame
* DeathState     — brief death screen before respawn

The StateManager is a simple push-down stack.  States can push/pop/replace.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import pygame

from src.constants import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    COLOR_BLACK, COLOR_WHITE, COLOR_AMBER, COLOR_MOSS,
    COLOR_SOIL, COLOR_SOIL_MID, COLOR_DANGER,
    FONT_MAIN, FONT_TITLE, TILE_SIZE, CHUNK_PIXEL_SIZE,
)

if TYPE_CHECKING:
    from src.game_context import GameContext


# ── Abstract base ─────────────────────────────────────────────────────────

class GameState(ABC):
    """Abstract base for all game states."""

    def __init__(self, ctx: "GameContext") -> None:
        self.ctx = ctx

    def on_enter(self) -> None:
        """Called once when this state becomes active."""

    def on_exit(self) -> None:
        """Called once when this state is removed from the stack."""

    @abstractmethod
    def handle_event(self, event: pygame.event.Event) -> None: ...

    @abstractmethod
    def update(self, dt: float) -> None: ...

    @abstractmethod
    def draw(self, surface: pygame.Surface) -> None: ...


# ── State manager ─────────────────────────────────────────────────────────

class StateManager:
    """Push-down automaton for game states."""

    def __init__(self) -> None:
        self._stack: list[GameState] = []

    @property
    def current(self) -> GameState | None:
        return self._stack[-1] if self._stack else None

    def push(self, state: GameState) -> None:
        if self._stack:
            self._stack[-1].on_exit()
        self._stack.append(state)
        state.on_enter()

    def pop(self) -> None:
        if self._stack:
            self._stack[-1].on_exit()
            self._stack.pop()
        if self._stack:
            self._stack[-1].on_enter()

    def replace(self, state: GameState) -> None:
        if self._stack:
            self._stack[-1].on_exit()
            self._stack.pop()
        self._stack.append(state)
        state.on_enter()

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.current:
            self.current.handle_event(event)

    def update(self, dt: float) -> None:
        if self.current:
            self.current.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        # Draw bottom-up so overlay states show over gameplay
        for state in self._stack:
            state.draw(surface)


# ── Main menu ─────────────────────────────────────────────────────────────

class MainMenuState(GameState):
    """Animated title screen."""

    _MENU_ITEMS = ["Continue", "New Game", "Quit"]

    def __init__(self, ctx: "GameContext") -> None:
        super().__init__(ctx)
        self._selected:     int   = 0
        self._time:         float = 0.0
        self._continue_ok:  bool  = False

    def on_enter(self) -> None:
        self._continue_ok = self.ctx.save_load.exists()
        self._selected    = 0 if self._continue_ok else 1

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return

        if event.key in (pygame.K_UP, pygame.K_w):
            self._selected = (self._selected - 1) % len(self._MENU_ITEMS)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selected = (self._selected + 1) % len(self._MENU_ITEMS)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z):
            self._activate()

    def _activate(self) -> None:
        choice = self._MENU_ITEMS[self._selected]
        if choice == "Continue":
            if self._continue_ok:
                self.ctx.load_game()
                self.ctx.state_manager.replace(GameplayState(self.ctx))
        elif choice == "New Game":
            self.ctx.new_game()
            self.ctx.state_manager.replace(GameplayState(self.ctx))
        elif choice == "Quit":
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def update(self, dt: float) -> None:
        self._time += dt

    def draw(self, surface: pygame.Surface) -> None:
        # Background — dark soil gradient
        surface.fill(COLOR_SOIL)

        # Scrolling tile texture suggestion
        t = self._time * 8
        for i in range(0, SCREEN_WIDTH + 32, 32):
            for j in range(0, SCREEN_HEIGHT + 32, 32):
                shade = int(20 + 6 * math.sin((i + j + t) * 0.05))
                pygame.draw.rect(surface, (shade, shade // 2, 0),
                                 (i - int(t) % 32, j, 30, 30), 1)

        # Title
        font_big  = self.ctx.assets.get_font(FONT_TITLE)
        title_y   = SCREEN_HEIGHT // 2 - 120
        pulse     = 0.85 + 0.15 * math.sin(self._time * 1.5)
        title_col = tuple(int(c * pulse) for c in COLOR_AMBER)

        title = font_big.render("SMALL WORLD", True, title_col)
        surface.blit(title,
                     (SCREEN_WIDTH // 2 - title.get_width() // 2, title_y))

        # Subtitle
        font_med = self.ctx.assets.get_font(FONT_MAIN)
        sub = font_med.render("An ant's journey through a boundless world",
                              True, (140, 130, 80))
        surface.blit(sub,
                     (SCREEN_WIDTH // 2 - sub.get_width() // 2, title_y + 48))

        # Menu items
        for i, item in enumerate(self._MENU_ITEMS):
            is_disabled = (item == "Continue" and not self._continue_ok)
            is_selected = (i == self._selected)

            if is_disabled:
                color = (60, 55, 40)
            elif is_selected:
                blink = 0.7 + 0.3 * math.sin(self._time * 6)
                color = tuple(int(c * blink) for c in (220, 190, 80))
            else:
                color = (150, 140, 100)

            text_surf = font_med.render(item, True, color)
            x = SCREEN_WIDTH // 2 - text_surf.get_width() // 2
            y = SCREEN_HEIGHT // 2 + i * 38
            surface.blit(text_surf, (x, y))

            if is_selected and not is_disabled:
                # Selection arrow
                arr = font_med.render("›", True, COLOR_AMBER)
                surface.blit(arr, (x - 20, y))

        # Version / hint
        hint = font_med.render("WASD / Arrow keys · Space to jump · E to interact",
                               True, (80, 75, 55))
        surface.blit(hint,
                     (SCREEN_WIDTH // 2 - hint.get_width() // 2,
                      SCREEN_HEIGHT - 30))


# ── Gameplay ──────────────────────────────────────────────────────────────

class GameplayState(GameState):
    """Main playing state — renders the world and passes input to Scout."""

    def __init__(self, ctx: "GameContext") -> None:
        super().__init__(ctx)
        self._autosave_timer: float = 60.0   # save every 60 seconds
        self._last_biome:     int   = -1

    def on_enter(self) -> None:
        # Subscribe to game events
        self.ctx.event_bus.subscribe("landmark_discovered",
                                     self._on_landmark_discovered)
        self.ctx.event_bus.subscribe("ability_unlocked",
                                     self._on_ability_unlocked)
        self.ctx.event_bus.subscribe("scout_died",
                                     self._on_scout_died)

    def on_exit(self) -> None:
        self.ctx.event_bus.unsubscribe("landmark_discovered",
                                       self._on_landmark_discovered)
        self.ctx.event_bus.unsubscribe("ability_unlocked",
                                       self._on_ability_unlocked)
        self.ctx.event_bus.unsubscribe("scout_died",
                                       self._on_scout_died)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.ctx.state_manager.push(PauseState(self.ctx))
            elif event.key == pygame.K_F5:
                self.ctx.save_game()
                self.ctx.hud.push_notification("Game saved.", color=(100, 200, 100))
        self.ctx.scout.handle_event(event)

    def update(self, dt: float) -> None:
        ctx = self.ctx
        keys = pygame.key.get_pressed()

        ctx.scout.handle_input(keys)
        ctx.environment.update(dt)

        # Fixed-timestep physics accumulator
        ctx.accumulator += dt
        while ctx.accumulator >= ctx.fixed_dt:
            ctx.scout.update(ctx.fixed_dt, ctx)
            ctx.entities.update(ctx.fixed_dt, ctx)
            ctx.accumulator -= ctx.fixed_dt

        # Systems
        ctx.particles.update(dt)
        ctx.pheromones.update(
            dt,
            ctx.scout.rect.centerx,
            ctx.scout.rect.centery,
            abs(ctx.scout.vx) > 5 or abs(ctx.scout.vy) > 5,
        )
        ctx.landmarks.update(
            ctx.scout.rect.centerx, ctx.scout.rect.centery,
            ctx.event_bus,
        )

        # Camera follows Scout
        ctx.camera.update(ctx.scout.rect, ctx.scout.facing, dt)

        # Chunk streaming
        cx = ctx.scout.rect.centerx // CHUNK_PIXEL_SIZE
        cy = ctx.scout.rect.centery // CHUNK_PIXEL_SIZE
        ctx.tilemap.update(cx, cy)

        # Biome label
        from src.world.tilemap import TileMap
        biome = ctx.tilemap._biome_at(
            ctx.scout.rect.centerx // TILE_SIZE
        )
        if biome != self._last_biome:
            self._last_biome = biome
            ctx.hud.show_biome(biome)

        ctx.hud.update(dt)
        ctx.event_bus.flush()

        # Autosave
        self._autosave_timer -= dt
        if self._autosave_timer <= 0:
            self._autosave_timer = 60.0
            ctx.save_game()

        # Scout death
        if not ctx.scout.active:
            ctx.event_bus.publish("scout_died")

    def draw(self, surface: pygame.Surface) -> None:
        ctx    = self.ctx
        camera = ctx.camera
        offset = camera.offset
        vis    = camera.rect

        # Sky background colour from environment
        surface.fill(ctx.environment.state.ambient_color)

        # World tiles
        ctx.tilemap.draw(surface, offset, vis)

        # Pheromone trails (below creatures)
        ctx.pheromones.draw(surface, offset, vis)

        # Landmark icons
        ctx.landmarks.draw_icons(surface, offset, vis)

        # Creatures + items
        ctx.entities.draw(surface, offset, vis)

        # Scout
        ctx.scout.draw(surface, offset)

        # Particles (top of world layer)
        ctx.particles.draw(surface, offset)

        # Environment overlays (rain, fog, darkness)
        ctx.environment.render_overlay(surface)

        # HUD (always on top)
        ctx.hud.draw(surface, ctx)

    # ── Event handlers ─────────────────────────────────────────────────

    def _on_landmark_discovered(self, landmark) -> None:
        self.ctx.hud.push_notification(
            f"Discovered: {landmark.name}",
            sub_text=landmark.description,
            color=COLOR_AMBER,
            duration=5.0,
        )

    def _on_ability_unlocked(self, ability_id: str) -> None:
        names = {
            "pheromone_reading": "Pheromone Reading",
            "glass_climb":       "Glass Climb",
            "leaf_glide":        "Leaf Glide",
            "depth_diving":      "Depth Diving",
            "tunnel_sense":      "Tunnel Sense",
        }
        name = names.get(ability_id, ability_id.replace("_", " ").title())
        self.ctx.hud.push_notification(
            f"New Ability: {name}",
            color=(100, 220, 150),
            duration=4.5,
        )

    def _on_scout_died(self) -> None:
        self.ctx.state_manager.push(DeathState(self.ctx))


# ── Pause ─────────────────────────────────────────────────────────────────

class PauseState(GameState):
    """Semi-transparent overlay over frozen gameplay."""

    _ITEMS = ["Resume", "Save & Quit to Menu"]

    def __init__(self, ctx: "GameContext") -> None:
        super().__init__(ctx)
        self._selected: int   = 0
        self._overlay:  pygame.Surface | None = None

    def on_enter(self) -> None:
        # Capture the current frame as a dimmed background
        self._overlay = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        self._overlay.fill((0, 0, 0, 120))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self.ctx.state_manager.pop()
        elif event.key in (pygame.K_UP, pygame.K_w):
            self._selected = (self._selected - 1) % len(self._ITEMS)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selected = (self._selected + 1) % len(self._ITEMS)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z):
            self._activate()

    def _activate(self) -> None:
        choice = self._ITEMS[self._selected]
        if choice == "Resume":
            self.ctx.state_manager.pop()
        elif choice == "Save & Quit to Menu":
            self.ctx.save_game()
            self.ctx.state_manager.replace(MainMenuState(self.ctx))

    def update(self, dt: float) -> None:
        pass   # gameplay frozen

    def draw(self, surface: pygame.Surface) -> None:
        if self._overlay:
            surface.blit(self._overlay, (0, 0))

        font = self.ctx.assets.get_font(FONT_TITLE)
        med  = self.ctx.assets.get_font(FONT_MAIN)

        title = font.render("PAUSED", True, COLOR_WHITE)
        surface.blit(title,
                     (SCREEN_WIDTH // 2 - title.get_width() // 2,
                      SCREEN_HEIGHT // 2 - 80))

        for i, item in enumerate(self._ITEMS):
            color = COLOR_AMBER if i == self._selected else (160, 150, 110)
            ts = med.render(item, True, color)
            surface.blit(ts,
                         (SCREEN_WIDTH // 2 - ts.get_width() // 2,
                          SCREEN_HEIGHT // 2 + i * 36))


# ── Death screen ──────────────────────────────────────────────────────────

class DeathState(GameState):
    """Brief death screen; then respawns Scout at last safe position."""

    def __init__(self, ctx: "GameContext") -> None:
        super().__init__(ctx)
        self._timer: float = 0.0
        self._total: float = 3.0

    def on_enter(self) -> None:
        self._timer = 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._respawn()

    def update(self, dt: float) -> None:
        self._timer += dt
        if self._timer >= self._total:
            self._respawn()

    def _respawn(self) -> None:
        self.ctx.scout.respawn_at_safe()
        self.ctx.scout.active = True
        self.ctx.state_manager.pop()

    def draw(self, surface: pygame.Surface) -> None:
        alpha = min(1.0, self._timer / 0.5)
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, int(alpha * 200)))
        surface.blit(overlay, (0, 0))

        if self._timer > 0.8:
            font = self.ctx.assets.get_font(FONT_TITLE)
            med  = self.ctx.assets.get_font(FONT_MAIN)
            msg  = font.render("Scout has fallen.", True, (180, 60, 40))
            surface.blit(msg,
                         (SCREEN_WIDTH // 2 - msg.get_width() // 2,
                          SCREEN_HEIGHT // 2 - 40))
            remaining = int(self._total - self._timer) + 1
            sub = med.render(
                f"Returning to last safe shelter… ({remaining})",
                True, (140, 130, 100))
            surface.blit(sub,
                         (SCREEN_WIDTH // 2 - sub.get_width() // 2,
                          SCREEN_HEIGHT // 2 + 20))
