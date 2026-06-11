"""
constants.py — Single source of truth for all game-wide constants.

Every number in the game has a name. Nothing is magic.
"""

# ── Window & display ──────────────────────────────────────────────────────
WINDOW_TITLE: str = "Small World"
SCREEN_WIDTH: int = 1280
SCREEN_HEIGHT: int = 720
TARGET_FPS: int = 60

# Fixed-timestep physics tick (seconds). Physics always runs at this rate
# regardless of render FPS.
FIXED_TIMESTEP: float = 1.0 / 60.0

# ── Colours (R, G, B) ─────────────────────────────────────────────────────
COLOR_BLACK        = (0,   0,   0)
COLOR_WHITE        = (255, 255, 255)
COLOR_SOIL         = (26,  18,  8)
COLOR_SOIL_MID     = (58,  38,  18)
COLOR_MOSS         = (45,  90,  30)
COLOR_LEAF         = (60,  120, 40)
COLOR_LEAF_DARK    = (30,  70,  20)
COLOR_SKY_DAY      = (120, 180, 220)
COLOR_SKY_DUSK     = (220, 130, 60)
COLOR_SKY_NIGHT    = (10,  15,  35)
COLOR_AMBER        = (200, 130, 26)
COLOR_WATER        = (40,  80,  160)
COLOR_WATER_SURF   = (80,  140, 200)
COLOR_FUNGAL       = (92,  52,  114)
COLOR_BIOLUM       = (60,  220, 180)
COLOR_DANGER       = (200, 40,  40)
COLOR_UI_BG        = (15,  12,  8, 200)   # RGBA – used for HUD panels
COLOR_UI_BORDER    = (140, 100, 40)
COLOR_PHEROMONE_A  = (255, 200, 50)       # Own pheromones (yellow)
COLOR_PHEROMONE_B  = (200, 80,  255)      # Foreign pheromones (purple)

# ── Tile & world geometry ─────────────────────────────────────────────────
TILE_SIZE: int = 32            # pixels per world tile
CHUNK_SIZE: int = 16           # tiles per chunk edge
CHUNK_PIXEL_SIZE: int = TILE_SIZE * CHUNK_SIZE   # 512 px

# Tile IDs
TILE_EMPTY:    int = 0
TILE_SOIL:     int = 1
TILE_GRASS:    int = 2
TILE_STONE:    int = 3
TILE_WOOD:     int = 4
TILE_WATER:    int = 5
TILE_LEAF:     int = 6
TILE_FUNGUS:   int = 7
TILE_TUNNEL:   int = 8
TILE_GRAVEL:   int = 9
TILE_WALL:     int = 10

# Which tiles block movement
SOLID_TILES: frozenset[int] = frozenset({
    TILE_SOIL, TILE_STONE, TILE_WOOD, TILE_WALL, TILE_GRAVEL
})

# Which tiles Scout can climb (vertical surfaces)
CLIMBABLE_TILES: frozenset[int] = frozenset({
    TILE_WOOD, TILE_STONE, TILE_WALL
})

# Which tiles are water-surface traversable (with surface tension)
WATER_SURFACE_TILES: frozenset[int] = frozenset({TILE_WATER})

# ── Regions / biome IDs ───────────────────────────────────────────────────
BIOME_GARDEN:      int = 0
BIOME_FOREST:      int = 1
BIOME_WETLANDS:    int = 2
BIOME_UNDERGROUND: int = 3
BIOME_INDOOR:      int = 4
BIOME_ROOFTOP:     int = 5
BIOME_DRIVEWAY:    int = 6
BIOME_SEWER:       int = 7

BIOME_NAMES: dict[int, str] = {
    BIOME_GARDEN:      "The Great Garden",
    BIOME_FOREST:      "The Forest Floor",
    BIOME_WETLANDS:    "The Wetlands",
    BIOME_UNDERGROUND: "The Underground",
    BIOME_INDOOR:      "The House",
    BIOME_ROOFTOP:     "The Rooftop",
    BIOME_DRIVEWAY:    "The Driveway",
    BIOME_SEWER:       "The Sewer",
}

# ── Player / Scout stats ───────────────────────────────────────────────────
SCOUT_SPEED:          float = 160.0   # px / sec on flat ground
SCOUT_CLIMB_SPEED:    float = 80.0    # px / sec on vertical surfaces
SCOUT_JUMP_FORCE:     float = -380.0  # initial vertical velocity on jump (negative = up)
SCOUT_GRAVITY:        float = 900.0   # px / sec² downward acceleration
SCOUT_MAX_FALL:       float = 600.0   # terminal velocity
SCOUT_CARRY_BASE:     int   = 10      # max carry weight without mastery
SCOUT_CARRY_MASTERY:  int   = 50      # max carry weight with mastery
SCOUT_ANTENNA_RANGE:  float = 96.0    # px radius for antenna radar
SCOUT_SPRINT_MULT:    float = 1.65    # speed multiplier when sprinting
SCOUT_CLIMB_HEIGHT:   float = 48.0    # max height of automatic step-up

# Stamina
SCOUT_STAMINA_MAX:      float = 100.0
SCOUT_STAMINA_SPRINT:   float = 18.0   # drain per second while sprinting
SCOUT_STAMINA_RECOVER:  float = 22.0   # gain per second while resting
SCOUT_STAMINA_SWIM:     float = 12.0   # drain per second underwater

# Hunger / Hydration
SCOUT_HUNGER_MAX:       float = 100.0
SCOUT_HUNGER_DRAIN:     float = 0.8    # per second of activity
SCOUT_HUNGER_IDLE:      float = 0.3    # per second idle
SCOUT_HYDRATION_MAX:    float = 100.0
SCOUT_HYDRATION_DRAIN:  float = 0.5    # per second

# Injury thresholds (proportion of max health)
HEALTH_IMPAIRED_THRESHOLD:  float = 0.5
HEALTH_CRITICAL_THRESHOLD:  float = 0.25

# ── Camera ────────────────────────────────────────────────────────────────
CAMERA_LERP:       float = 8.0    # interpolation speed (higher = snappier)
CAMERA_LOOK_AHEAD: float = 48.0   # pixels the camera leads Scout's direction

# ── Day / Night cycle ─────────────────────────────────────────────────────
DAY_LENGTH_SECONDS: float = 240.0   # real seconds for a full in-game day
DAWN_START:  float = 0.20           # fraction of day
DAY_START:   float = 0.27
DUSK_START:  float = 0.72
NIGHT_START: float = 0.80

# ── Pheromone system ──────────────────────────────────────────────────────
PHEROMONE_DECAY:       float = 45.0   # seconds until trail fully fades
PHEROMONE_STRENGTH:    float = 1.0    # initial intensity
PHEROMONE_INTERVAL:    float = 0.25   # seconds between Scout dropping a node
PHEROMONE_RADIUS:      float = 8.0    # draw radius in pixels

# ── Particle system ───────────────────────────────────────────────────────
PARTICLE_POOL_SIZE: int = 512

# ── UI ────────────────────────────────────────────────────────────────────
HUD_MARGIN:        int = 12
HUD_BAR_WIDTH:     int = 120
HUD_BAR_HEIGHT:    int = 10
HUD_PANEL_ALPHA:   int = 180
FONT_SIZE_LARGE:   int = 28
FONT_SIZE_MEDIUM:  int = 18
FONT_SIZE_SMALL:   int = 13

# ── Save / Load ───────────────────────────────────────────────────────────
SAVE_FILE: str = "save.json"
SAVE_VERSION: int = 1

# ── Asset keys ────────────────────────────────────────────────────────────
# Sprite sheet keys registered with AssetManager
SPR_SCOUT:         str = "scout"
SPR_TILES:         str = "tiles"
SPR_CREATURES:     str = "creatures"
SPR_ITEMS:         str = "items"
SPR_PARTICLES:     str = "particles"
SPR_UI:            str = "ui"

FONT_MAIN:         str = "main"
FONT_TITLE:        str = "title"

SFX_STEP:          str = "step"
SFX_JUMP:          str = "jump"
SFX_LAND:          str = "land"
SFX_PICKUP:        str = "pickup"
SFX_PHEROMONE:     str = "pheromone"

MUS_GARDEN:        str = "mus_garden"
MUS_UNDERGROUND:   str = "mus_underground"
MUS_INDOOR:        str = "mus_indoor"
MUS_MENU:          str = "mus_menu"

# ── Z-order layers (lower = drawn first / behind) ─────────────────────────
Z_BACKGROUND:  int = 0
Z_TILES:       int = 10
Z_PHEROMONES:  int = 15
Z_ITEMS:       int = 20
Z_CREATURES:   int = 30
Z_PLAYER:      int = 40
Z_FX:          int = 50
Z_OVERLAY:     int = 60
Z_UI:          int = 70
