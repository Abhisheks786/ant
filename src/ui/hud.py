"""
ui/hud.py — Heads-Up Display.

Drawn on top of everything else.  Shows:
  • Health / Stamina / Hunger / Hydration bars
  • Current biome name (fades in/out)
  • Antenna radar indicator
  • Injury state flash
  • Notification queue (landmark discovered, ability unlocked, etc.)
  • Day/night clock (subtle, arc-based)
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygame

from src.constants import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    HUD_MARGIN, HUD_BAR_WIDTH, HUD_BAR_HEIGHT,
    COLOR_MOSS, COLOR_DANGER, COLOR_AMBER, COLOR_WATER,
    COLOR_WHITE, COLOR_BLACK, COLOR_UI_BORDER,
    FONT_MAIN, BIOME_NAMES,
    SCOUT_HUNGER_MAX, SCOUT_HYDRATION_MAX, SCOUT_STAMINA_MAX,
)

if TYPE_CHECKING:
    from src.game_context import GameContext


@dataclass
class Notification:
    """A transient on-screen message."""
    text:       str
    color:      tuple     = field(default_factory=lambda: (220, 200, 100))
    duration:   float     = 3.5
    age:        float     = 0.0
    sub_text:   str       = ""


class HUD:
    """Renders the player HUD each frame."""

    _BAR_CONFIGS: list[tuple[str, tuple, str]] = [
        ("health",    COLOR_DANGER, "HP"),
        ("stamina",   (180, 160, 40), "ST"),
        ("hunger",    COLOR_AMBER,  "FD"),
        ("hydration", COLOR_WATER,  "HY"),
    ]

    def __init__(self) -> None:
        self._notifications: deque[Notification] = deque(maxlen=5)
        self._biome_label:   str   = ""
        self._biome_alpha:   float = 0.0
        self._biome_timer:   float = 0.0
        self._fonts: dict[str, pygame.Font] = {}

    def inject_fonts(self, fonts: dict[str, pygame.Font]) -> None:
        self._fonts = fonts

    # ── Public API ────────────────────────────────────────────────────────

    def push_notification(self, text: str, sub_text: str = "",
                          color: tuple = (220, 200, 100),
                          duration: float = 3.5) -> None:
        self._notifications.append(
            Notification(text=text, sub_text=sub_text,
                         color=color, duration=duration)
        )

    def show_biome(self, biome_id: int) -> None:
        name = BIOME_NAMES.get(biome_id, "")
        if name != self._biome_label:
            self._biome_label = name
            self._biome_alpha = 0.0
            self._biome_timer = 4.0

    # ── Update ────────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        # Age notifications
        for n in list(self._notifications):
            n.age += dt
        while self._notifications and \
              self._notifications[0].age >= self._notifications[0].duration:
            self._notifications.popleft()

        # Biome label fade
        if self._biome_timer > 0:
            self._biome_timer -= dt
            if self._biome_timer > 3.0:
                self._biome_alpha = min(1.0,
                    self._biome_alpha + dt * 3)
            elif self._biome_timer < 1.0:
                self._biome_alpha = max(0.0,
                    self._biome_alpha - dt * 2)

    # ── Draw ──────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface, ctx: "GameContext") -> None:
        scout = ctx.scout
        env   = ctx.environment.state

        self._draw_bars(surface, scout)
        self._draw_day_clock(surface, env.day_fraction)
        self._draw_biome_label(surface)
        self._draw_notifications(surface)
        self._draw_injury_overlay(surface, scout)
        self._draw_weather_icon(surface, env)

    def _draw_bars(self, surface: pygame.Surface, scout) -> None:
        """Four stacked stat bars in the top-left corner."""
        x = HUD_MARGIN
        y = HUD_MARGIN

        bar_data = [
            (scout.health / scout.health_max, COLOR_DANGER, "HP"),
            (scout.stamina / SCOUT_STAMINA_MAX, (180, 160, 40), "ST"),
            (scout.hunger  / SCOUT_HUNGER_MAX,  COLOR_AMBER,  "FD"),
            (scout.hydration / SCOUT_HYDRATION_MAX, COLOR_WATER, "HY"),
        ]

        font = self._fonts.get(f"{FONT_MAIN}_small")

        for fraction, color, label in bar_data:
            # Background
            bg_rect = pygame.Rect(x + 20, y, HUD_BAR_WIDTH, HUD_BAR_HEIGHT)
            pygame.draw.rect(surface, (30, 25, 15), bg_rect)
            # Fill
            fill_w = max(0, int(HUD_BAR_WIDTH * fraction))
            fill_rect = pygame.Rect(x + 20, y, fill_w, HUD_BAR_HEIGHT)
            pygame.draw.rect(surface, color, fill_rect)
            # Border
            pygame.draw.rect(surface, COLOR_UI_BORDER, bg_rect, 1)
            # Label
            if font:
                label_surf = font.render(label, True, COLOR_WHITE)
                surface.blit(label_surf, (x, y - 1))
            y += HUD_BAR_HEIGHT + 4

    def _draw_day_clock(self, surface: pygame.Surface, day_fraction: float) -> None:
        """Small arc clock in top-right corner."""
        cx = SCREEN_WIDTH - HUD_MARGIN - 18
        cy = HUD_MARGIN + 18
        r  = 14

        # Background circle
        pygame.draw.circle(surface, (30, 25, 15), (cx, cy), r)
        pygame.draw.circle(surface, COLOR_UI_BORDER, (cx, cy), r, 1)

        # Arc representing time of day
        start_angle = -math.pi / 2   # top = midnight
        end_angle   = start_angle + day_fraction * math.tau

        # Draw as filled wedge using lines
        for a in range(int(math.degrees(start_angle)),
                       int(math.degrees(end_angle))):
            rad = math.radians(a)
            ex  = cx + int(math.cos(rad) * (r - 2))
            ey  = cy + int(math.sin(rad) * (r - 2))
            col = (220, 200, 100) if 0.27 <= day_fraction <= 0.72 else (80, 80, 120)
            pygame.draw.line(surface, col, (cx, cy), (ex, ey), 1)

        # Sun/moon dot
        angle = start_angle + day_fraction * math.tau
        dx = int(math.cos(angle) * (r - 3))
        dy = int(math.sin(angle) * (r - 3))
        dot_col = (255, 230, 100) if 0.27 <= day_fraction <= 0.72 else (200, 200, 220)
        pygame.draw.circle(surface, dot_col, (cx + dx, cy + dy), 3)

    def _draw_biome_label(self, surface: pygame.Surface) -> None:
        if self._biome_alpha <= 0 or not self._biome_label:
            return
        font = self._fonts.get(FONT_MAIN)
        if not font:
            return
        alpha = int(self._biome_alpha * 220)
        text_surf = font.render(self._biome_label, True, COLOR_AMBER)
        text_surf.set_alpha(alpha)
        x = SCREEN_WIDTH // 2 - text_surf.get_width() // 2
        y = SCREEN_HEIGHT - 60
        surface.blit(text_surf, (x, y))

    def _draw_notifications(self, surface: pygame.Surface) -> None:
        font  = self._fonts.get(FONT_MAIN)
        small = self._fonts.get(f"{FONT_MAIN}_small")
        if not font:
            return
        y_base = SCREEN_HEIGHT // 2 - 40

        for i, n in enumerate(self._notifications):
            # Fade in first 0.4s; fade out last 0.8s
            alpha = 1.0
            if n.age < 0.4:
                alpha = n.age / 0.4
            elif n.age > n.duration - 0.8:
                alpha = (n.duration - n.age) / 0.8
            alpha = max(0.0, min(1.0, alpha))

            text_surf = font.render(n.text, True, n.color)
            text_surf.set_alpha(int(alpha * 255))
            x = SCREEN_WIDTH - text_surf.get_width() - HUD_MARGIN
            y = y_base + i * 26
            surface.blit(text_surf, (x, y))

            if n.sub_text and small:
                sub_surf = small.render(n.sub_text, True, (180, 170, 140))
                sub_surf.set_alpha(int(alpha * 200))
                surface.blit(sub_surf,
                             (SCREEN_WIDTH - sub_surf.get_width() - HUD_MARGIN,
                              y + 16))

    def _draw_injury_overlay(self, surface: pygame.Surface, scout) -> None:
        from src.entities.scout import InjuryState
        if scout.injury == InjuryState.CRITICAL:
            t = pygame.time.get_ticks() / 1000.0
            pulse = 0.5 + 0.5 * math.sin(t * 4.0)
            alpha = int(pulse * 60)
            overlay = pygame.Surface(
                (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((200, 0, 0, alpha))
            surface.blit(overlay, (0, 0))

    def _draw_weather_icon(self, surface: pygame.Surface, env) -> None:
        from src.systems.environment import WeatherState
        icons = {
            WeatherState.LIGHT_RAIN: "~",
            WeatherState.HEAVY_RAIN: "~~",
            WeatherState.STORM:      "~~~",
            WeatherState.WINDY:      "→",
            WeatherState.FOG:        "░",
            WeatherState.HEAT_WAVE:  "☀",
        }
        icon = icons.get(env.weather)
        if icon:
            font = self._fonts.get(f"{FONT_MAIN}_small")
            if font:
                surf = font.render(icon, True, (180, 200, 220))
                surface.blit(surf, (SCREEN_WIDTH - 35, HUD_MARGIN + 42))
