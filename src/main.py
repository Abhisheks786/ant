"""
src/main.py — Application entry point and main game loop.

Loop design
-----------
We use a fixed-timestep accumulator pattern:

    accumulator += frame_time
    while accumulator >= FIXED_DT:
        physics_update(FIXED_DT)
        accumulator -= FIXED_DT
    render(interpolation = accumulator / FIXED_DT)

Physics always runs at exactly FIXED_TIMESTEP seconds per tick regardless
of frame rate.  Rendering runs as fast as the display allows (capped at
TARGET_FPS via Clock.tick).

The StateManager drives all game logic.  main() just feeds it events,
delta time, and the screen surface.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make sure 'game/' is on the path so `src.*` imports resolve
_HERE = Path(__file__).resolve().parent.parent   # game/
sys.path.insert(0, str(_HERE))

import pygame

from src.constants import (
    WINDOW_TITLE, SCREEN_WIDTH, SCREEN_HEIGHT, TARGET_FPS,
    FIXED_TIMESTEP, COLOR_BLACK,
)
from src.game_context import GameContext
from src.ui.states    import MainMenuState


# ── Initialisation ────────────────────────────────────────────────────────

def init_pygame() -> tuple[pygame.Surface, pygame.time.Clock]:
    """Initialise pygame subsystems and create the window."""
    pygame.init()

    # Attempt to initialise the mixer; not fatal if unavailable
    try:
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    except pygame.error:
        pass   # continue without audio

    flags  = pygame.DOUBLEBUF | pygame.HWSURFACE
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)
    pygame.display.set_caption(WINDOW_TITLE)

    # Optionally set a window icon using a generated surface
    icon = _make_icon()
    pygame.display.set_icon(icon)

    clock = pygame.time.Clock()
    return screen, clock


def _make_icon() -> pygame.Surface:
    """Generate a small ant-silhouette icon for the window."""
    icon = pygame.Surface((32, 32), pygame.SRCALPHA)
    # Body segments
    pygame.draw.circle(icon, (50, 30, 10), (22, 16), 5)   # abdomen
    pygame.draw.circle(icon, (60, 38, 14), (15, 14), 4)   # thorax
    pygame.draw.circle(icon, (70, 44, 18), (10, 12), 3)   # head
    # Antennae
    pygame.draw.line(icon, (40, 25, 8), (11, 10), (6, 4), 1)
    pygame.draw.line(icon, (40, 25, 8), (10, 10), (8, 3), 1)
    # Legs
    for lx, ly in [(15, 14), (17, 15), (20, 16)]:
        pygame.draw.line(icon, (35, 22, 6), (lx, ly), (lx - 5, ly + 6), 1)
        pygame.draw.line(icon, (35, 22, 6), (lx, ly), (lx - 4, ly - 5), 1)
    return icon


# ── Main loop ─────────────────────────────────────────────────────────────

def main() -> None:
    """Entry point.  Runs until the player quits."""
    screen, clock = init_pygame()

    # Build the dependency container (loads all assets, generates world)
    ctx = GameContext(base_path=_HERE)

    # Push the initial state
    ctx.state_manager.push(MainMenuState(ctx))

    # ── Game loop ─────────────────────────────────────────────────────
    running = True
    while running:

        # Cap frame rate; get raw delta (seconds)
        raw_dt = clock.tick(TARGET_FPS) / 1000.0
        # Clamp to avoid spiral of death on long frames (e.g. window drag)
        dt = min(raw_dt, 0.05)

        # ── Event processing ──────────────────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F4:
                # Alt-F4 handled by the OS, but catch standalone F4 too
                mods = pygame.key.get_mods()
                if mods & pygame.KMOD_ALT:
                    running = False
                    break
            ctx.state_manager.handle_event(event)

        if not running:
            break

        # ── Update ────────────────────────────────────────────────────
        ctx.state_manager.update(dt)

        # ── Draw ──────────────────────────────────────────────────────
        screen.fill(COLOR_BLACK)
        ctx.state_manager.draw(screen)

        # Performance overlay (toggle with F3)
        _draw_perf(screen, clock, ctx)

        pygame.display.flip()

    # ── Shutdown ──────────────────────────────────────────────────────
    # Auto-save if in gameplay
    from src.ui.states import GameplayState
    if isinstance(ctx.state_manager.current, GameplayState):
        ctx.save_game()

    pygame.quit()
    sys.exit(0)


# ── Debug overlay ─────────────────────────────────────────────────────────

_SHOW_PERF: bool = False


def _draw_perf(
    surface: pygame.Surface,
    clock: pygame.time.Clock,
    ctx: GameContext,
) -> None:
    """Draw FPS and Scout position when F3 is held."""
    keys = pygame.key.get_pressed()
    if not keys[pygame.K_F3]:
        return

    font = ctx.assets.get_font("main_small")
    if not font:
        return

    fps   = clock.get_fps()
    scout = ctx.scout
    lines = [
        f"FPS: {fps:.0f}",
        f"Scout: ({scout.rect.x}, {scout.rect.y})",
        f"vx={scout.vx:.1f}  vy={scout.vy:.1f}",
        f"grounded={scout.grounded}  climbing={scout.climbing}",
        f"in_water={scout.in_water}",
        f"health={scout.health:.0f}  hunger={scout.hunger:.0f}  hydration={scout.hydration:.0f}",
        f"stamina={scout.stamina:.0f}",
        f"abilities={', '.join(scout.abilities) or 'none'}",
        f"weather={ctx.environment.state.weather.name}",
        f"day={ctx.environment.state.day_fraction:.2f}",
    ]

    y = 4
    for line in lines:
        surf = font.render(line, True, (200, 255, 200))
        # Dark background for readability
        bg = pygame.Surface((surf.get_width() + 4, surf.get_height() + 2),
                            pygame.SRCALPHA)
        bg.fill((0, 0, 0, 140))
        surface.blit(bg, (SCREEN_WIDTH - surf.get_width() - 6, y - 1))
        surface.blit(surf, (SCREEN_WIDTH - surf.get_width() - 4, y))
        y += surf.get_height() + 2


# ── Module guard ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    main()
