"""
systems/environment.py — Day/night cycle and weather simulation.

DayNightCycle tracks the current time-of-day fraction (0..1) and derives
ambient light colour and overlay alpha.

WeatherSystem picks a weather state, runs it for a randomised duration,
then transitions to the next state.  It exposes multipliers consumed by
physics (wind_x, wind_y) and gameplay (flood_level).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import IntEnum, auto

import pygame

from src.constants import (
    DAY_LENGTH_SECONDS, DAWN_START, DAY_START, DUSK_START, NIGHT_START,
    COLOR_SKY_DAY, COLOR_SKY_DUSK, COLOR_SKY_NIGHT,
    COLOR_WHITE,
)


class WeatherState(IntEnum):
    CLEAR      = auto()
    OVERCAST   = auto()
    LIGHT_RAIN = auto()
    HEAVY_RAIN = auto()
    STORM      = auto()
    WINDY      = auto()
    HEAT_WAVE  = auto()
    FOG        = auto()


# Minimum and maximum duration (seconds) for each weather state
WEATHER_DURATIONS: dict[WeatherState, tuple[float, float]] = {
    WeatherState.CLEAR:      (60.0, 180.0),
    WeatherState.OVERCAST:   (30.0,  90.0),
    WeatherState.LIGHT_RAIN: (20.0,  60.0),
    WeatherState.HEAVY_RAIN: (15.0,  40.0),
    WeatherState.STORM:      (10.0,  25.0),
    WeatherState.WINDY:      (20.0,  50.0),
    WeatherState.HEAT_WAVE:  (40.0, 120.0),
    WeatherState.FOG:        (30.0,  80.0),
}

# Transition probability table  {current: [(next, weight), ...]}
WEATHER_TRANSITIONS: dict[WeatherState, list[tuple[WeatherState, float]]] = {
    WeatherState.CLEAR:      [(WeatherState.CLEAR, 3), (WeatherState.OVERCAST, 2),
                              (WeatherState.WINDY, 1), (WeatherState.HEAT_WAVE, 1)],
    WeatherState.OVERCAST:   [(WeatherState.LIGHT_RAIN, 3), (WeatherState.CLEAR, 2),
                              (WeatherState.FOG, 1)],
    WeatherState.LIGHT_RAIN: [(WeatherState.HEAVY_RAIN, 2), (WeatherState.OVERCAST, 2),
                              (WeatherState.CLEAR, 1)],
    WeatherState.HEAVY_RAIN: [(WeatherState.STORM, 2), (WeatherState.LIGHT_RAIN, 2),
                              (WeatherState.OVERCAST, 1)],
    WeatherState.STORM:      [(WeatherState.HEAVY_RAIN, 3), (WeatherState.OVERCAST, 1)],
    WeatherState.WINDY:      [(WeatherState.CLEAR, 3), (WeatherState.OVERCAST, 1)],
    WeatherState.HEAT_WAVE:  [(WeatherState.CLEAR, 3), (WeatherState.OVERCAST, 1)],
    WeatherState.FOG:        [(WeatherState.OVERCAST, 2), (WeatherState.CLEAR, 2)],
}


@dataclass
class EnvironmentState:
    """Snapshot of current environment conditions consumed by other systems."""
    # Day-cycle
    day_fraction:     float = 0.30   # 0..1
    total_days:       int   = 0
    ambient_color:    tuple[int, int, int] = field(
        default_factory=lambda: COLOR_SKY_DAY)
    overlay_alpha:    int   = 0      # 0 = day, 255 = full night dark

    # Weather
    weather:          WeatherState = WeatherState.CLEAR
    wind_x:           float = 0.0   # px/s lateral push on Scout
    wind_y:           float = 0.0   # px/s vertical push
    flood_level:      float = 0.0   # 0..1 normalised flood height
    visibility:       float = 1.0   # 0..1 (fog reduces this)
    rain_intensity:   float = 0.0   # 0..1

    # Derived flags
    is_night:         bool  = False
    is_raining:       bool  = False
    heat_shimmer:     bool  = False


class DayNightCycle:
    """Advances day_fraction each frame and derives ambient light."""

    def __init__(self) -> None:
        self._fraction:   float = 0.30
        self._total_days: int   = 0

    def update(self, dt: float, state: EnvironmentState) -> None:
        self._fraction += dt / DAY_LENGTH_SECONDS
        if self._fraction >= 1.0:
            self._fraction -= 1.0
            self._total_days += 1

        state.day_fraction  = self._fraction
        state.total_days    = self._total_days
        state.is_night      = (self._fraction >= NIGHT_START or
                               self._fraction < DAWN_START)
        state.ambient_color = self._calc_ambient()
        state.overlay_alpha = self._calc_overlay_alpha()

    def set_time(self, fraction: float, days: int) -> None:
        self._fraction   = fraction % 1.0
        self._total_days = days

    # ── Internal ─────────────────────────────────────────────────────────

    def _calc_ambient(self) -> tuple[int, int, int]:
        f = self._fraction

        def lerp_color(a, b, t):
            return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

        if f < DAWN_START:
            return COLOR_SKY_NIGHT
        elif f < DAY_START:
            t = (f - DAWN_START) / (DAY_START - DAWN_START)
            return lerp_color(COLOR_SKY_NIGHT, COLOR_SKY_DUSK, min(t * 2, 1))
        elif f < DUSK_START:
            return COLOR_SKY_DAY
        elif f < NIGHT_START:
            t = (f - DUSK_START) / (NIGHT_START - DUSK_START)
            return lerp_color(COLOR_SKY_DAY, COLOR_SKY_NIGHT, t)
        else:
            return COLOR_SKY_NIGHT

    def _calc_overlay_alpha(self) -> int:
        """Alpha for the darkness overlay surface (0 = bright day)."""
        f = self._fraction
        if DAY_START <= f < DUSK_START:
            return 0
        elif f < DAWN_START or f >= NIGHT_START:
            return 160
        elif f < DAY_START:
            t = (f - DAWN_START) / (DAY_START - DAWN_START)
            return int(160 * (1.0 - t))
        else:
            t = (f - DUSK_START) / (NIGHT_START - DUSK_START)
            return int(160 * t)


class WeatherSystem:
    """Randomly transitions between weather states and updates physics params."""

    def __init__(self, seed: int = 0) -> None:
        self._rng              = random.Random(seed)
        self._state            = WeatherState.CLEAR
        self._timer:    float  = self._random_duration(WeatherState.CLEAR)
        self._wind_dir: float  = 0.0
        self._wind_spd: float  = 0.0

    def update(self, dt: float, state: EnvironmentState) -> None:
        self._timer -= dt
        if self._timer <= 0:
            self._transition()

        self._apply_to_state(state)

    def set_weather(self, weather: WeatherState) -> None:
        """Force a specific weather state (e.g. for scripted events)."""
        self._state = weather
        self._timer = self._random_duration(weather)

    # ── Internal ─────────────────────────────────────────────────────────

    def _transition(self) -> None:
        transitions = WEATHER_TRANSITIONS[self._state]
        states  = [t[0] for t in transitions]
        weights = [t[1] for t in transitions]
        self._state = self._rng.choices(states, weights=weights)[0]
        self._timer = self._random_duration(self._state)

        # Randomise wind direction on transition
        self._wind_dir = self._rng.uniform(0, math.tau)
        self._wind_spd = {
            WeatherState.CLEAR:      self._rng.uniform(0, 10),
            WeatherState.OVERCAST:   self._rng.uniform(5, 20),
            WeatherState.LIGHT_RAIN: self._rng.uniform(10, 30),
            WeatherState.HEAVY_RAIN: self._rng.uniform(30, 70),
            WeatherState.STORM:      self._rng.uniform(70, 140),
            WeatherState.WINDY:      self._rng.uniform(80, 160),
            WeatherState.HEAT_WAVE:  self._rng.uniform(0, 5),
            WeatherState.FOG:        self._rng.uniform(0, 8),
        }.get(self._state, 0)

    def _random_duration(self, weather: WeatherState) -> float:
        lo, hi = WEATHER_DURATIONS[weather]
        return self._rng.uniform(lo, hi)

    def _apply_to_state(self, state: EnvironmentState) -> None:
        state.weather = self._state
        state.wind_x  = math.cos(self._wind_dir) * self._wind_spd
        state.wind_y  = math.sin(self._wind_dir) * self._wind_spd * 0.3

        state.rain_intensity = {
            WeatherState.LIGHT_RAIN: 0.3,
            WeatherState.HEAVY_RAIN: 0.7,
            WeatherState.STORM:      1.0,
        }.get(self._state, 0.0)

        state.flood_level = max(0.0, state.rain_intensity - 0.2) * 0.5
        state.is_raining  = state.rain_intensity > 0

        state.visibility = {
            WeatherState.FOG:   0.3,
            WeatherState.STORM: 0.5,
        }.get(self._state, 1.0)

        state.heat_shimmer = (self._state == WeatherState.HEAT_WAVE)


class EnvironmentManager:
    """Top-level coordinator: wraps DayNightCycle + WeatherSystem."""

    def __init__(self, seed: int = 42) -> None:
        self.state   = EnvironmentState()
        self._dnc    = DayNightCycle()
        self._weather = WeatherSystem(seed)

    def update(self, dt: float) -> None:
        self._dnc.update(dt, self.state)
        self._weather.update(dt, self.state)

    def set_from_save(self, day_fraction: float, total_days: int) -> None:
        self._dnc.set_time(day_fraction, total_days)

    def render_overlay(self, surface: pygame.Surface) -> None:
        """Draw darkness and weather overlays on top of the scene."""
        w, h = surface.get_size()

        # Night darkness overlay
        if self.state.overlay_alpha > 0:
            dark = pygame.Surface((w, h), pygame.SRCALPHA)
            dark.fill((0, 0, 20, self.state.overlay_alpha))
            surface.blit(dark, (0, 0))

        # Rain streaks
        if self.state.is_raining:
            self._draw_rain(surface, w, h)

        # Fog vignette
        if self.state.weather == WeatherState.FOG:
            self._draw_fog(surface, w, h)

    def _draw_rain(self, surface: pygame.Surface, w: int, h: int) -> None:
        import random
        intensity = self.state.rain_intensity
        n_drops   = int(intensity * 80)
        rng       = random.Random(int(pygame.time.get_ticks() / 50))
        for _ in range(n_drops):
            x = rng.randint(0, w)
            y = rng.randint(0, h)
            length = rng.randint(6, 14)
            alpha  = int(intensity * 120)
            color  = (160, 180, 220, alpha)
            # Draw as a short diagonal line
            end_x = x + int(self.state.wind_x * 0.05)
            end_y = y + length
            pygame.draw.line(surface, color[:3], (x, y), (end_x, end_y), 1)

    def _draw_fog(self, surface: pygame.Surface, w: int, h: int) -> None:
        fog = pygame.Surface((w, h), pygame.SRCALPHA)
        fog.fill((200, 210, 220, 100))
        surface.blit(fog, (0, 0))
