# Small World
### An open-world ant exploration game in Python + Pygame

> *"The world has always been this large."*

Small World is a 2D side-scrolling open-world exploration game where you play
as Scout — a single worker ant navigating a hyper-realistic suburban ecosystem.
A backyard becomes a continent. A drainage pipe becomes a cave system.
The game is driven entirely by curiosity, discovery, and the quiet awe of
experiencing a world that has always existed beneath our feet.

---

## Installation

### Requirements
- Python 3.12 or newer
- pygame-ce 2.5.0 or newer  
  *(pygame-ce is the community edition — maintained fork with better performance)*

### Setup

```bash
# 1. Clone or download the project
cd game/

# 2. Create a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate        # Linux / macOS
.venv\Scripts\activate.bat       # Windows

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Running the Game

```bash
# From inside the game/ directory
python3 src/main.py
```

That's it. No build step. No asset pipeline. The game generates all placeholder
graphics procedurally at launch if real asset files are absent.

---

## Controls

| Action           | Key(s)                    |
|------------------|---------------------------|
| Move             | WASD or Arrow Keys        |
| Sprint           | Hold Left/Right Shift     |
| Jump             | Space or Z                |
| Climb            | W/Up while touching wall  |
| Interact / Talk  | E or Enter                |
| Pause            | Escape                    |
| Quick Save       | F5                        |
| Debug Overlay    | Hold F3                   |

---

## Project Structure

```
game/
├── assets/
│   ├── sprites/        # Sprite sheets (.png) — auto-generated if absent
│   ├── sounds/         # Sound effects (.ogg) — silent fallback if absent
│   ├── fonts/          # TrueType fonts (.ttf) — system font fallback
│   └── data/           # JSON data files (creature stats, region defs)
│
├── saves/              # Save files (created at runtime)
│
├── src/
│   ├── constants.py        # ALL magic numbers live here
│   ├── game_context.py     # Dependency container (no globals)
│   ├── main.py             # Entry point + game loop
│   │
│   ├── systems/
│   │   ├── event_bus.py        # Pub/sub event system
│   │   ├── asset_manager.py    # Asset loading & procedural generation
│   │   ├── camera.py           # Smooth-follow camera with shake
│   │   ├── collision.py        # AABB tilemap collision resolution
│   │   ├── save_load.py        # JSON save / load with migration
│   │   ├── environment.py      # Day/night cycle + weather state machine
│   │   ├── particles.py        # Object-pooled particle emitter
│   │   └── pheromones.py       # Spatial-hash pheromone trail network
│   │
│   ├── world/
│   │   ├── tilemap.py          # Chunk-based world with procedural generation
│   │   └── landmarks.py        # Named landmarks with discovery events
│   │
│   ├── entities/
│   │   ├── entity.py           # Abstract base class
│   │   ├── scout.py            # Player character — full movement + vitals
│   │   └── creatures.py        # AI creatures + EntityManager
│   │
│   ├── ui/
│   │   ├── hud.py              # HUD bars, notifications, day clock
│   │   └── states.py           # StateManager + Menu/Gameplay/Pause/Death
│   │
│   └── utils/
│       └── math_utils.py       # lerp, clamp, normalise, etc.
│
├── requirements.txt
└── README.md
```

---

## Architecture

### Core Design Principles

**No globals.** Every shared system lives on `GameContext`, which is passed
explicitly to every object that needs cross-system access. This makes
dependencies visible, testable, and easy to refactor.

**No magic numbers.** Every constant has a name in `constants.py`. If you want
to tune Scout's jump height, you change `SCOUT_JUMP_FORCE` in one place.

**Fixed-timestep physics.** The game loop uses an accumulator pattern.
Physics runs at exactly `FIXED_TIMESTEP` (1/60s) regardless of render FPS.
This makes movement deterministic and reproducible.

**Decoupled systems via EventBus.** Systems communicate by publishing named
events (`"landmark_discovered"`, `"scout_jumped"`, etc.) rather than holding
direct references to each other. Any system can listen for any event without
coupling.

### Key Systems

#### GameContext (`game_context.py`)
The dependency injection container. Constructed once at startup. Holds
references to every shared system. Passed as `ctx` into every `update()` call.

#### StateManager (`ui/states.py`)
Push-down automaton. The state stack allows overlay states (Pause, Death)
to sit on top of Gameplay without the Gameplay state being destroyed.

#### TileMap (`world/tilemap.py`)
Chunk-based world (16×16 tile chunks). Chunks are generated procedurally using
a seeded hash-noise function and streamed in/out based on camera position.
The world is one continuous space — no loading screens between regions.

#### CollisionSystem (`systems/collision.py`)
Separates X and Y axes for clean AABB resolution. Returns a `CollisionResult`
struct describing what surfaces the entity is touching (grounded, wall,
ceiling, water, climbable). No entity stores collision state directly.

#### Scout (`entities/scout.py`)
Input is separated from physics: `handle_input()` sets intent flags each
render frame; `update()` consumes those flags on the fixed timestep.
Movement, climbing, swimming, wind effects, and vitals are all here.

#### Creature AI (`entities/creatures.py`)
State-machine-based AI. Each creature has states (Idle, Wander, Alert, Chase,
Attack) with timer-driven transitions and distance-based detection.
`EntityManager` handles pooling and spatial culling.

#### PheromoneSystem (`systems/pheromones.py`)
Spatial hash grid stores thousands of decay nodes efficiently. Only nodes
within Scout's antenna range are fully evaluated. Persists to save files.

#### EnvironmentManager (`systems/environment.py`)
`DayNightCycle` advances time and derives ambient light colour.
`WeatherSystem` is a Markov chain: each state has a weighted list of
next states and duration range.

---

## Adding Content

### New creature species
1. Subclass `Creature` in `entities/creatures.py`
2. Override class constants (`SPEED`, `THREAT_LEVEL`, etc.)
3. Override `_run_state()` for custom AI
4. Override `_draw_body()` for custom appearance
5. Add spawn call in `EntityManager.spawn_default_creatures()`

### New abilities
1. Add a string constant to `constants.py` (e.g. `ABILITY_NIGHT_VISION = "night_vision"`)
2. Check `scout.has_ability("night_vision")` wherever the ability takes effect
3. Call `scout.unlock_ability("night_vision", ctx)` at the discovery trigger
4. Add a display name mapping in `GameplayState._on_ability_unlocked()`

### New landmarks
1. Add an entry to `LANDMARK_DEFINITIONS` in `world/landmarks.py`
2. Set tile coordinates, discovery radius, biome, and lore text

### New weather states
1. Add to the `WeatherState` enum
2. Add duration range in `WEATHER_DURATIONS`
3. Add transition weights in `WEATHER_TRANSITIONS`
4. Add effect application in `WeatherSystem._apply_to_state()`

### New biomes
1. Add a constant in `constants.py` (`BIOME_X = 8`)
2. Add a name entry in `BIOME_NAMES`
3. Add tile generation logic in `TileMap._biome_at()` and `_generate_tile()`

### Real art assets
Drop files into `assets/sprites/`, `assets/sounds/`, `assets/fonts/`:
- `sprites/scout.png`     — 192×20 sheet (8 frames × 24px wide)
- `sprites/tiles.png`     — 352×32 sheet (11 tiles × 32px wide)  
- `sprites/creatures.png` — 128×64 creature icons
- `sounds/step.ogg`, `jump.ogg`, `land.ogg`, `pickup.ogg`, `pheromone.ogg`
- `fonts/main.ttf`, `fonts/title.ttf`

The asset manager automatically loads files if present; falls back to
procedural placeholders if absent.

---

## Future Expansion

| Feature | Approach |
|---------|----------|
| NPC dialogue system | State machine + pheromone-glyph UI, no text boxes |
| Quest system | Event-driven objective tracker, no waypoints |
| Inventory / item carrying | Weight-based system, already scaffolded |
| Procedural sound | Pygame synthesiser for scale-accurate rain/footsteps |
| Multiplayer co-op | Separate Scout instances over local socket |
| Mod support | JSON creature/landmark definitions loaded from `data/` folder |
| Gamepad support | pygame joystick API, map to same intent flags as keyboard |
| Larger world | Increase `LOAD_RADIUS`, adjust chunk generation for more biome variety |
| Underground physics | Separate gravity zones per biome layer |
| Save slots | Extend `SaveLoadSystem` with slot-indexed file paths |

---

## Performance Notes

- The particle pool is fixed at 512 slots — zero allocation at runtime
- Tilemap chunks are pre-rendered to surfaces and cached (dirty-flag system)
- Creatures outside the camera's visible rect skip `draw()` entirely
- Pheromone nodes use a spatial hash grid — O(1) proximity queries
- The fixed timestep accumulator prevents physics from running more than
  ~3 ticks per frame even on very slow machines

---

## License

Unlicensed — for personal / educational use.
