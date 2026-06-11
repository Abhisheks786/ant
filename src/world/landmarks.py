"""
world/landmarks.py — Named world landmarks with discovery and lore.

Landmarks are fixed points of interest.  When Scout enters a landmark's
discovery radius for the first time, the EventBus fires "landmark_discovered"
and the landmark is added to the Field Journal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math

import pygame

from src.constants import (
    TILE_SIZE, COLOR_AMBER, COLOR_MOSS, COLOR_BIOLUM,
    BIOME_GARDEN, BIOME_FOREST, BIOME_WETLANDS,
    BIOME_UNDERGROUND, BIOME_INDOOR,
)


@dataclass
class Landmark:
    id:           str
    name:         str
    description:  str
    lore:         str
    biome:        int
    tile_x:       int          # world tile X of centre
    tile_y:       int          # world tile Y of centre
    radius_tiles: int = 6      # discovery trigger radius
    discovered:   bool = False
    icon_color:   tuple = field(default_factory=lambda: COLOR_AMBER)

    @property
    def world_x(self) -> float:
        return self.tile_x * TILE_SIZE + TILE_SIZE / 2

    @property
    def world_y(self) -> float:
        return self.tile_y * TILE_SIZE + TILE_SIZE / 2

    @property
    def discovery_radius_px(self) -> float:
        return self.radius_tiles * TILE_SIZE


# ── Landmark definitions ─────────────────────────────────────────────────

LANDMARK_DEFINITIONS: list[dict] = [
    {
        "id": "sunflower_cathedral",
        "name": "The Sunflower Cathedral",
        "description": "A ring of towering sunflowers whose heads form a natural dome.",
        "lore": (
            "Ancient pheromone trails converge here from three directions. "
            "Whatever gathering once drew so many different species to this "
            "place, it left only silence — and the faint, sweet smell of old nectar."
        ),
        "biome": BIOME_GARDEN,
        "tile_x": 90, "tile_y": 18,
        "icon_color": (220, 200, 40),
    },
    {
        "id": "rose_thorn_citadel",
        "name": "The Rose Thorn Citadel",
        "description": "A tangled rose bush housing a rival ant colony.",
        "lore": (
            "The thorns here are the size of boulders. A colony of black ants "
            "has fortified the interior, their tunnels winding between root and rock. "
            "Their queen has never been seen outside."
        ),
        "biome": BIOME_GARDEN,
        "tile_x": 72, "tile_y": 20,
        "icon_color": (180, 40, 60),
    },
    {
        "id": "root_cathedral",
        "name": "The Root Cathedral",
        "description": "Exposed oak roots forming vast arched tunnels.",
        "lore": (
            "The root system stretches further than any single creature has mapped. "
            "Deep within, the roots of three separate trees intertwine in a chamber "
            "that no sunlight has reached in decades."
        ),
        "biome": BIOME_FOREST,
        "tile_x": 108, "tile_y": 22,
        "icon_color": COLOR_MOSS,
    },
    {
        "id": "crystal_grotto",
        "name": "The Crystal Grotto",
        "description": "An underground pocket of bioluminescent mineral formations.",
        "lore": (
            "The crystals pulse with a rhythm that has nothing to do with any "
            "creature's heartbeat. They have been here longer than the garden above. "
            "A beetle lives here alone, tending nothing, waiting for something."
        ),
        "biome": BIOME_UNDERGROUND,
        "tile_x": 100, "tile_y": 45,
        "icon_color": COLOR_BIOLUM,
    },
    {
        "id": "old_colony",
        "name": "The Old Colony",
        "description": "An abandoned ant colony of an unknown species.",
        "lore": (
            "The chambers are enormous — built for a queen far larger than any "
            "species known today. The markings on the walls do not match any "
            "pheromone dialect Scout has encountered. Whatever lived here, "
            "it left in an orderly way. Every door was sealed from the inside."
        ),
        "biome": BIOME_UNDERGROUND,
        "tile_x": 85, "tile_y": 38,
        "icon_color": (140, 130, 90),
    },
    {
        "id": "birdbath_spire",
        "name": "The Birdbath Spire",
        "description": "A towering pedestal column rising to a flat, circular world above.",
        "lore": (
            "From the rim, the entire garden is visible at once — a continent "
            "laid out in a single breath. The pheromone marks of a hundred "
            "different species ring the edge. Every creature that has made the "
            "climb left a mark to say: I was here."
        ),
        "biome": BIOME_WETLANDS,
        "tile_x": 140, "tile_y": 12,
        "icon_color": (120, 160, 200),
    },
    {
        "id": "fungal_deep",
        "name": "The Fungal Deep",
        "description": "A vast bioluminescent fungal mat in the deepest underground.",
        "lore": (
            "The fungus is not a single organism. It is many — but it behaves "
            "as one. When Scout approaches, the nearest growth brightens slowly, "
            "as if noticing. The oldest growth rings, measured in chemical strata, "
            "predate the garden by two human generations."
        ),
        "biome": BIOME_UNDERGROUND,
        "tile_x": 115, "tile_y": 55,
        "icon_color": (92, 52, 114),
    },
    {
        "id": "kitchen_pantry",
        "name": "The Kitchen Pantry",
        "description": "A food-dense megastructure of impossible shelves.",
        "lore": (
            "The smell alone is overwhelming — ten thousand separate food sources "
            "stacked in towers that reach the sky. A house ant colony has mapped "
            "less than a fraction of it. They call the back corner, where the old "
            "flour bag has been for years, 'The Eternal Granary.'"
        ),
        "biome": BIOME_INDOOR,
        "tile_x": 168, "tile_y": 15,
        "icon_color": (200, 160, 80),
    },
]


class LandmarkManager:
    """Manages all landmarks: discovery checks, rendering, and serialisation."""

    def __init__(self) -> None:
        self._landmarks: dict[str, Landmark] = {}
        self._load_definitions()

    def _load_definitions(self) -> None:
        for d in LANDMARK_DEFINITIONS:
            lm = Landmark(**d)
            self._landmarks[lm.id] = lm

    # ── Update ────────────────────────────────────────────────────────────

    def update(self, scout_x: float, scout_y: float, event_bus) -> None:
        """Check proximity; fire discovery events for new landmarks."""
        for lm in self._landmarks.values():
            if lm.discovered:
                continue
            dist = math.hypot(scout_x - lm.world_x, scout_y - lm.world_y)
            if dist <= lm.discovery_radius_px:
                lm.discovered = True
                event_bus.publish(
                    "landmark_discovered",
                    landmark=lm,
                )

    # ── Rendering ─────────────────────────────────────────────────────────

    def draw_icons(
        self,
        surface: pygame.Surface,
        camera_offset: tuple[int, int],
        visible_rect: pygame.Rect,
    ) -> None:
        """Draw discovery pulse rings for undiscovered landmarks in view."""
        ox, oy = camera_offset
        t = pygame.time.get_ticks() / 1000.0

        for lm in self._landmarks.values():
            wx, wy = lm.world_x, lm.world_y
            if not visible_rect.collidepoint(wx, wy):
                continue
            sx = int(wx + ox)
            sy = int(wy + oy)

            if lm.discovered:
                # Small solid dot
                pygame.draw.circle(surface, lm.icon_color, (sx, sy), 4)
                pygame.draw.circle(surface, (255, 255, 255), (sx, sy), 2)
            else:
                # Pulsing ring to hint at something interesting
                pulse = 0.5 + 0.5 * math.sin(t * 2.0 + hash(lm.id) % 10)
                r = int(6 + pulse * 4)
                alpha = int(80 + pulse * 80)
                ring_surf = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
                color = (*lm.icon_color[:3], alpha)
                pygame.draw.circle(ring_surf, color, (r + 1, r + 1), r, 2)
                surface.blit(ring_surf, (sx - r - 1, sy - r - 1))

    # ── Serialisation ─────────────────────────────────────────────────────

    def get_discovered_ids(self) -> list[str]:
        return [lm_id for lm_id, lm in self._landmarks.items() if lm.discovered]

    def restore_discovered(self, ids: list[str]) -> None:
        for lm_id in ids:
            if lm_id in self._landmarks:
                self._landmarks[lm_id].discovered = True

    def get_landmark(self, lm_id: str) -> Landmark | None:
        return self._landmarks.get(lm_id)

    @property
    def all_landmarks(self) -> list[Landmark]:
        return list(self._landmarks.values())
