# Carduitive - Claude Code Guidelines

This file governs how Claude assists with this codebase. Follow these principles in every session.

**Never add `Co-Authored-By` lines to commit messages.**

**Never add "Generated with Claude Code" lines to PR descriptions.**

---

## Code Quality Standards

### 1. TypeScript Strictness

- **No `any` types.** The standing exceptions are `game_state` in `Lobby` and in the `WebSocketMessage` payload (`frontend/src/types/lobby.ts`), plus two `as any` casts in `useLobby` for incoming `game_update`/`game_started` payloads — this is intentionally loose until a second game mode exists and we can define a discriminated union. Do not introduce new `any` usages.
- Define explicit interfaces for all WebSocket message payloads, API request/response bodies, and game state shapes.
- Use discriminated unions for types that vary by game mode. This is the target shape, not current reality — only `classic` is registered today (see `GameFactory._games` in `backend/app/games/factory.py`), so there is no second game type or `FutureGameState` yet:
  ```ts
  type GameState = ClassicGameState | FutureGameState
  type GameState = { game_type: 'classic' } & ClassicGameState
                 | { game_type: 'future'  } & FutureGameState
  ```
- Prefer `unknown` over `any` when a type is truly unknown — it forces explicit narrowing before use.
- All new hook return types must have an explicit named interface (not inlined).

---

### 2. Test Coverage

**Always use Docker to run tests — never a local venv or system Python.**

The compose file sets no `name:`, so without an explicit project flag the project is named after the checkout directory and multiple checkouts collide. Always pass `-p <unique-name>` (the examples below use `carduitive`; use a distinct name per checkout). `docker-compose.yml` also requires `backend/.env` (`env_file` for both `backend` and `db`) — copy it once before the first run:

```bash
cp backend/.env.example backend/.env
docker compose -p carduitive up -d --build
```

Backend tests fall into three groups. The `pytest` suite must run against the running stack (it needs the Postgres `db` service, and two files hit the live server):

- **pytest suite** (most of `backend/tests/`, including `test_api_integration.py`, which uses FastAPI's in-process `TestClient` rather than a separately started server): import game/lobby classes directly or exercise the real ASGI app:
  ```bash
  docker compose -p carduitive exec backend python -m pytest tests/ -v
  ```
- **Live-server scripts** (`test_backend.py`, `test_dealing.py`): plain scripts, not pytest. Run them as scripts from inside the backend container against the running stack:
  ```bash
  docker compose -p carduitive exec backend python tests/test_backend.py
  docker compose -p carduitive exec backend python tests/test_dealing.py
  ```
  These use `requests` against `http://localhost:80` — inside the container that is the backend's uvicorn port. The compose `backend` service publishes no host port (only the frontend, on `5173`, proxies `/api` and `/ws` to it); `http://localhost:8000` is only the local `backend/start.sh` / Vite dev-proxy address, not the compose stack.

New presets / config flags require tests covering: deal correctness, valid play, invalid play (wrong card), level completion, level failure, advance, restart — plus `validate_config` coverage in `backend/tests/test_config_validation.py` for any new or changed flag.
- Test the HTTP endpoints for game actions — not just the game class in isolation.
- Do not mock `lobby_manager` in action tests — test through the real manager.

**Frontend:**
- New utility functions in `src/lib/` require unit tests.
- When a bug is fixed, add a test that would have caught it.
- Complex state transitions in game hooks (e.g., reconnect while playing, level transition race) should have integration tests once a frontend test setup is in place. There is no `test` script in `frontend/package.json` yet — check before assuming one exists.

---

### 3. Error Handling

**Backend:**
- All `HTTPException` usages must include a `detail` string that is safe to surface to the user.
- Game action errors return `{"error": "..."}` from the game engine — the router must translate these to `HTTPException(400, detail=...)` before responding. Never let raw engine errors reach the client unchecked.
- WebSocket errors broadcast `{"type": "error", "message": "..."}` — always include a user-readable message.

**Frontend:**
- Errors from game actions (play, advance, restart) must surface visibly in the game UI — not just `console.error`.
- `useLobby` errors should distinguish between lobby errors (shown in join form) and game errors (shown in game board). Do not reuse the single `error` string for both once the game layer is split.
- Never silently swallow errors from `fetch` calls. If you catch and don't surface, add a comment explaining why.

---

### 4. Game Mode Extensibility

The backend is already structured correctly (abstract `Game` class + factory). The frontend must follow the same pattern. **Adding a new game mode should mean adding files, not editing existing ones.**

**The rule:** `LobbyPage.tsx`, `useLobby.ts`, and the lobby WebSocket layer are generic infrastructure. They must not contain Classic-specific logic.

#### Current state: one engine, 18 presets

There is only one registered game type, `classic` (`ClassicCarduitive` in `backend/app/games/classic.py`, via `GameFactory` in `backend/app/games/factory.py`). The 18 modes are not separate engines — they are presets in `PRESETS` (`frontend/src/components/lobby/GameSettingsModal.tsx`) that supply a `config` dict merged over `ClassicCarduitive.DEFAULT_CONFIG` in `start_game()`. Presets do not set `failure_mode`; it is preserved from the current config (default `forgiving`). The deck is always the integers `1..deck_size` (default 100).

There is no wild-card / joker mode: no wild-card value, no `0` card, and no `jokers_per_level` handling. Legacy keys such as `jokers_per_level` are unknown config keys — `validate_config` ignores them and `start_game` tolerates them. The preset named **Wild Direction** below is unrelated: it only re-randomizes `direction` (`random_direction: true`).

Presets (distinguishing flag; all other flags match Classic, and omitted flags fall back to `DEFAULT_CONFIG`):

| Preset | Distinguishing config |
|--------|-----------------------|
| Classic | `timer_seconds: null`, `direction: "ascending"`, `mistakes_allowed: 0`, `flip_every: null`, `parity_mode: false`, `traps_per_level: 0`, `filter_mode: "all"`, `chaos: false`, `random_direction: false` |
| Speed | `timer_seconds: 15` |
| Reverse | `direction: "descending"` |
| Second Chance | `mistakes_allowed: 1` |
| Flip-Flop | `flip_every: 4` |
| Parity Patrol | `parity_mode: true` |
| Traps | `traps_per_level: 2` |
| Odd Hunt | `filter_mode: "odd"` |
| Even Steven | `filter_mode: "even"` |
| Prime Time | `filter_mode: "prime"` |
| Golden | `filter_mode: "fibonacci"` |
| Chaos | `chaos: true` |
| Wild Direction | `random_direction: true` |
| Zigzag | `zigzag: true` |
| Median Mindfuck | `median_mode: true` |
| Chain Reaction | `chain_gap: 10` |
| Golden | `golden_card: true` |
| Snake | `snake: true` |

Note: two distinct presets share the label "Golden" — the first is the `filter_mode: "fibonacci"` filter, the second sets `golden_card: true` (playing the `deck_size` card grants +1 mistake allowance).

Key config flags (defaults from `DEFAULT_CONFIG`; mirrored in `GameConfig` in `frontend/src/types/lobby.ts`): `failure_mode` (`"forgiving"` | `"hardcore"`), `cards_sorted` (`true`), `timer_seconds` (`null` | `5` | `10` | `15`), `direction` (`"ascending"` | `"descending"`), `mistakes_allowed` (`0`), `flip_every` (`null` or int >= 1), `parity_mode` (`false`), `traps_per_level` (`0`), `filter_mode` (`"all"` | `"odd"` | `"even"` | `"prime"` | `"fibonacci"`), `chaos` (`false`), `random_direction` (`false`), `zigzag` (`false`), `median_mode` (`false`), `chain_gap` (`null` or int >= 1), `golden_card` (`false`), `snake` (`false`). `zigzag` and `median_mode` cannot both be enabled, and `snake` cannot be combined with a non-null `chain_gap`. Config is validated at the API boundary by `validate_config()` in `backend/app/config_validation.py` (called from `backend/app/routers/lobbies.py` on `PUT /{code}/config` and `POST /{code}/start`); unknown keys are ignored, missing keys fall back to `DEFAULT_CONFIG`, and `start_game` re-validates the flags it consumes.

**Target architecture:**

```
useLobby
└── exposes: sendGameAction(action: string, data: Record<string, unknown>) => Promise<boolean>
    (lobby/WS/connection layer — game-type agnostic)

Per-game hooks (optional, for typed convenience):
└── useClassicGame(sendGameAction, startLobbyGame) → { startGame, playCard, advanceLevel, restartLevel }

LobbyPage renders the board when lobby.status === 'playing' && lobby.game_state:
└── currently a single <GameBoard /> (frontend/src/components/lobby/GameBoard.tsx);
    dispatch by lobby.game_type is not wired up yet — LobbyPage has a comment
    marking where per-game hooks should be added
```

**When working on game logic:**
- Classic-specific action methods (`playCard`, `advanceLevel`, `restartLevel`) belong in a Classic-specific hook or component, not in `useLobby`.
- Game board components own their game state type — `GameBoard` defines what shape it expects from `game_state`, not a shared global type.
- The `sendGameAction(action, data)` primitive in `useLobby` is the only game-related export needed from the lobby layer.

**Do not** add new game-specific action methods to `useLobby` directly. Route them through `sendGameAction`.

---

### 5. Commit & PR Conventions

**Commit message format:**
```
<type>(<scope>): <short description>

[optional body]
```

**Types:**
| Type | When to use |
|------|-------------|
| `feat` | New user-facing feature |
| `fix` | Bug fix |
| `game` | Game logic changes (new mode, rule change, balance) |
| `refactor` | Code restructure with no behavior change |
| `test` | Adding or fixing tests |
| `docs` | SPEC.md, STYLES.md, CLAUDE.md, DEPLOYMENT_GUIDE.md |
| `infra` | k8s manifests, Dockerfiles, CI/CD |
| `chore` | Dependencies, config, tooling |

**Scopes:** `lobby`, `game`, `auth`, `leaderboard`, `ws`, `frontend`, `backend`, `k8s`

**Examples:**
```
feat(game): add classic game board with fanned card hands
fix(ws): preserve my_hand across lobby_update broadcasts
game(classic): validate lowest-card rule server-side only
refactor(lobby): extract sendGameAction from useLobby
docs: update SPEC with game engine architecture
infra: use hostNetwork for frontend to bind port 80
```

**Before creating a PR:** Always `git fetch origin` and check `git status` / `git log` to understand the current branch state, what's already been merged, and what commits will be included. Do not assume — verify.

**Before every PR, run all checks:**
```bash
cp -n backend/.env.example backend/.env
docker compose -p carduitive up -d --build
docker compose -p carduitive exec backend python -m pytest tests/ -v
cd frontend && npm ci && npx tsc --noEmit
docker compose -p carduitive exec backend pip install ruff -q && docker compose -p carduitive exec backend ruff check .
```
Do not create a PR if any of these fail. Fix the issue first. Notes: `pytest` needs the stack up (see §2); `npm ci` is required before `tsc` in a fresh checkout; `ruff` is not in `backend/requirements.txt`, so it is installed ad-hoc into the container — and `ruff check .` currently reports pre-existing errors on a clean tree, so treat *new* errors as blocking rather than assuming a clean baseline.

**PR checklist before merging:**
- [ ] No new `any` types introduced
- [ ] New game logic / presets / config flags have backend tests, including `validate_config` coverage for new flags
- [ ] Errors surface to the user (not just console)
- [ ] Game-specific code is not added to `useLobby` directly
- [ ] SPEC.md or STYLES.md updated if architecture/design changed
- [ ] Commit messages follow format above

---

## Database Migrations

When adding a new column to an existing model in `backend/app/models.py`, you **must** also add a corresponding `ALTER TABLE` statement to the `MIGRATIONS` list in `backend/init_db.py`. Each migration must be idempotent (use `IF NOT EXISTS` / `IF EXISTS`). `create_all` only creates new tables — it does not add columns to existing ones.

---

## Architecture Reminders

- **Private card hands are never in WebSocket broadcasts.** Only HTTP responses include `my_hand`. After `level_started`, clients must re-fetch via `GET /api/lobbies/{code}`.
- **`you` is never in WebSocket broadcasts.** Each client preserves their own identity from the initial HTTP join/create response.
- **All game logic runs server-side.** The frontend sends actions and renders state — it never computes game outcomes locally.
- **Lobby state is in-memory only.** Data loss on pod restart is acceptable. Do not attempt to persist lobby/game state to the database.
- See `SPEC.md` for full architecture and API reference.
- See `STYLES.md` for design system, component patterns, and game board aesthetics.
