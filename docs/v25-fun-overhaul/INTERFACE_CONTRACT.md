# naomao-pet v25 "Fun & Retention Overhaul" — Stage 0 Interface Contract

- **Status**: Stage 0 Design Freeze (`schema_version`: `"v25.0"`)
- **Owner**: `@worker-architect`
- **Companion Balance File**: [`assets/data/fun_balance_v25.json`](../../assets/data/fun_balance_v25.json) (owned by `@worker-schema`)
- **Scope**: Exclusive interface freeze for Stage 1~3 implementation workers. No production source files are modified in Stage 0.

---

## 0. Immutable Clauses (NFR-01 ~ NFR-04) & Traceability

### 0.1 Non-Functional Requirements (Hard Invariants)

1. **NFR-01 (Privacy — Zero Content Capture)**:
   - Never collect, log, persist, or emit key identity, characters, virtual-key codes, window titles/body text, email subjects/bodies, or mouse click coordinates beyond aggregate counters.
   - `v25.input_pulse` (`INPUT_PULSE`) MUST carry only aggregate counts (`clicks`, `keys`, `window_sec`, `ts`) sourced from `GlobalTypingTracker` rising-edge counters (`core/win32_desktop.py`).
   - `v25.outlook_story_event` (`OUTLOOK_STORY_EVENT`) MUST carry only `category`, `count`, `time_bucket`, and `ts` — never email/meeting subject, sender, attendee list, or body text.
   - No screen pixels, screenshots, or clipboard contents may be persisted by any v25 feature.

2. **NFR-02 (100% Offline Execution)**:
   - Zero external CDN, external HTTP API, font, audio, or telemetry calls.
   - All runtime assets (`assets/js/juice_audio_v25.js`, `assets/data/fun_balance_v25.json`, `assets/sfx/*.wav`, `assets/thumbnails/*.png`, GLB models, local poster images) MUST be served locally via `LocalAssetServer` (`core/runtime.py`) under the existing `/assets/` or `/vendor/` allowlist (`http://127.0.0.1:<port>/assets/...`).
   - LLM (`services/llm_client.py`) is strictly optional and **off-path** for all v25 features; `PROACTIVE_WHISPER` and `DAILY_DIARY_READY` MUST function 100% deterministically offline via local templates.

3. **NFR-03 (Performance & Power-Tier Parity)**:
   - Idle CPU MUST NOT regress against the v24 baseline (**Idle ~6.17% WebEngine CPU**).
   - `setAdaptiveFpsMode` MUST integrate cleanly with existing `index.html` power tiers (`suspended`, `active`, `gacha` 22 FPS, `ambient` 15 FPS, `deep-idle` 4 FPS after 4s still) and `assets/data/fun_balance_v25.json` `adaptive_fps` (`active_fps: 60`, `idle_fps: 30`, `deep_idle_fps: 15`, `idle_timeout_sec: 60`, `deep_idle_timeout_sec: 180`, `gacha_fps: 22`, `ultra_still_fps: 4`, `ultra_still_timeout_sec: 4`).
   - Input hook overhead MUST stay within `input_loop.hook_max_latency_ms` (`5 ms`).

4. **NFR-04 (File-Size Hard Cap & Build Gate)**:
   - **`main.py` hard cap: `< 250,000` bytes.**
   - Current verified size of `main.py`: **`249,288` bytes (4,906 lines)** — only **`712` bytes of real headroom**!
   - **Critical Stage 1~3 Flag**: REQ-10.3's `main.py <= 120 net lines` cap **cannot be met by adding raw lines to `main.py`**. Any v25 wiring in `main.py` MUST be net-zero or net-negative in bytes by extracting/moving existing non-core helpers out into `core/` or `services/` and keeping `main.py` strictly as a thin adapter calling `core/fun_loop_v25.py` and `services/social_snapshot.py`.
   - `index.html` (currently `384,916` bytes / 8,891 lines) MUST add **`<= 100` net lines** (REQ-10.3); all new audio/SFX/ASMR/aura/poster/guest logic lives in `assets/js/juice_audio_v25.js`.
   - After any runtime edit (`*.py`, `*.js`, `*.html`, `*.qss`, `assets/*`, `Minipet.spec`), PyInstaller single-EXE build (`dist\Minipet.exe`) MUST pass with exit code `0`.

---

### 0.2 Rule Constraints for Stage 1~3 Workers (`.agents/rules/*.md`)

| Rule File | Mandatory Constraint for Stage 1~3 Workers |
|---|---|
| `caveman.md` | Terse chat output (answer first, short sentences, exact paths/symbols/errors); break terse mode for security warnings, irreversible actions, and persisted docs/code/comments. |
| `gemini_division.md` | Announce execution mode upfront (`[진행 방식: graphify 직접 처리]` vs `[진행 방식: gemini-cli MCP 위임]`). Use direct `graphify` for 1~2 file reads, edits, builds, and `verify_*.py`; delegate >=3-file design/review to `ask-gemini` (`gemini-4-carbon-medium`, read-only). **Never attach secrets** (e.g. `pet_config.json` API keys). |
| `graphify.md` | Query code graph first (`graphify explain <sym>`, `graphify query "<q>" --budget 5248`, `graphify path <A> <B>`) and read only reported line ranges. Run `graphify update .` after adding/moving functions or files. Ignore `vendor/`. |
| `ponytail.md` | Smallest complete change; zero speculative abstractions, wrappers, or unused options. Reuse `GameEventBus`, `GlobalTypingTracker`, `DesktopPetWindow._run_js`, and `SET_SYNERGY_CATALOG`. Add one small test or assert self-check for every non-trivial logic block. End replies with skipped items and user-facing risks. |
| `post_work_build.md` | After runtime code/asset edits, stop running `Minipet`, run `.venv\Scripts\python.exe -m PyInstaller Minipet.spec --noconfirm --clean`, and report `dist\Minipet.exe` existence, exit code `0`, size (MB), and timestamp. Skip only for doc/rule/test-only edits. |
| `token_report.md` | Append exact token estimate line at the end of every response: `📊 [Token Est.] 입력(탐색·컨텍스트): ~{N} tok | 출력(응답·코드): ~{M} tok | 합계: ~{N+M} tok`. |

---

### 0.3 Codebase Survey (Verified Read-Only Signatures)

- **`game_event_bus.py`**:
  - `GameEventBus(QObject)`: `subscribe(topic: str, callback: Callable[[dict[str, Any]], None]) -> Callable[[], None]`, `unsubscribe(topic: str, callback)`, `publish(topic: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]`, signal `event_published = pyqtSignal(str, dict)`. Wildcard `"*"` supported.
  - `PetWorldStateStore(data_dir: Path, event_bus: Optional[GameEventBus] = None, ambient_state: Optional[Any] = None)`: `schema_version = 1`, zero-punishment counters (`star_shards`, `gold`, `blueprints`, `mood_score` clamped `80..100`).
  - **Existing 30 topics** (verified zero collision with `v25.*`): `activity.tick`, `alarm.acknowledged`, `cairn.daily_settled`, `cairn.stone_added`, `cairn.stone_ready`, `cleaner.completed`, `codex.milestone_claimed`, `codex.unlocked`, `diorama.interacted`, `diorama.placed_changed`, `diorama.unlocked`, `expedition.completed`, `expedition.started`, `fishing.fish_caught`, `focus.energy_gained`, `gacha.awakened`, `gacha.duplicate_recycled`, `gacha.fusion_completed`, `gacha.item_exchanged`, `gacha.pull_completed`, `micro_event.resolved`, `micro_event.spawned`, `milestone.unlocked`, `outlook.meeting_finished`, `outlook.meeting_started`, `personality.evolved`, `personality.updated`, `return_gift.granted`, `ux.focus_mode_changed`, `ux.ghost_mode_changed`.
- **`core/state.py`**:
  - `AmbientCompanionState(data_dir)` (`schema_version: int = 2`).
  - `PetState` (20 states: `IDLE`, `WALK`, `RUN`, `SITTING`, `FALLING`, `PETTING`, `INTERACTING`, `DRAGGING`, `SPIDER_SWING`, `HIDE_AND_SEEK`, `WINDOW_HEIST`, `MAGIC_DOODLE`, `SUPERMAN_FLY`, `SOLO_PLAY`, `EVADING`, `EXCAVATING`, `MINIGAME`, `CAIRN_WORK`, `PERCHING`, `MICRO_TOY`).
  - **27 thumbnail-backed legacy catalog IDs** (`assets/thumbnails/{hat,prop,stone}_*.png`) + **18 v24 gacha items** (`gacha/catalog.py` = 52 collectible items + `none`):
    - `PET_HAT_CATALOG` ∪ `HATS_V2` (21 incl. `none`): `astronaut_visor`, `aurora_halo`, `autumn_beret`, `bunny_hood`, `camping_cap`, `cat_ears`, `celestial_orrery`, `chef_toque`, `cozy_beret`, `cyber_headset`, `dragon_horns`, `flower_wreath`, `golden_crown`, `knit_beanie`, `leaf_sprout`, `none`, `paper_crown`, `sakura_hairpin`, `snowflake_tiara`, `star_antenna`, `wizard_hat`.
    - `CAMP_PROP_CATALOG` ∪ `PROPS_V2` (12): `aurora_prism_tree`, `camp_lantern`, `cherry_blossom_lamp`, `golden_fountain`, `mini_bonsai`, `music_box`, `potted_plant`, `snack_plate`, `snowglobe_shrine`, `star_telescope`, `warm_teacup`, `wooden_windchime`.
    - `RARE_STONE_CATALOG` ∪ `STONES_V2` (8): `amber_fossil`, `aurora_fluorite`, `celestial_meteorite`, `crystal_quartz`, `golden_pebble`, `moss_agate`, `rose_riverstone`, `starlight_opal`.
- **`gacha/synergy.py` & `gacha/catalog.py` & `diorama_controller.py`**:
  - `SET_SYNERGY_CATALOG` (6 sets): `camping_set`, `stargazer_set`, `archivist_set`, `barista_set`, `garden_fisher_set`, `royal_melody_set`; `MAX_ACTIVE_SYNERGIES = 2` (expandable via `upgrades.synergy_slot_plus`).
  - `DIORAMA_CATALOG` ∪ `DIORAMAS_V2` (12): `corner_telescope`, `cozy_hammock`, `espresso_station`, `fishing_pond`, `kotatsu_table`, `mini_study_desk`, `moonlight_gazebo`, `plush_cushion`, `record_player`, `starlight_lamp`, `terrarium_dome`, `watering_planter` (`MAX_PLACED_DIORAMA_ITEMS = 4`).
  - `VISITOR_GLB_CATALOG` (14 GLB files): `Fox.glb`, `Duck.glb`, `Flamingo.glb`, `Parrot.glb`, `Stork.glb`, `Horse.glb`, `RobotExpressive.glb`, `CesiumMan.glb`, `RiggedFigure.glb`, `Soldier.glb`, `Michelle.glb`, `Xbot.glb`, `BrainStem.glb`, `DamagedHelmet.glb`.
- **`index.html` (8,891 lines, 81 existing `window.*` symbols)**:
  - Verified bridges: `window.playAnimation`, `window.setLocomotionBatch`, `window.triggerGachaJuice`, `window.spawnVisitorGLB`, `window.dismissVisitorGLB`. None of the 7 new v25 bridge names exist yet (zero clash).
  - Power tiers: `getPowerTier()` returns `'suspended' | 'active' | 'deep-idle' | 'ambient'`; `getTargetFrameIntervalMs()` returns `-1` (`suspended`), `1000/22` (`gacha`), `0` (`active`), `1000/4` (`deep-idle` >4s still), `1000/15` (`ambient`).
- **`main.py` (4,906 lines, 249,288 B)**:
  - `DesktopPetWindow._run_js(self, js_code: str) -> None` (guards `self._web_ready`).
  - `DesktopPetWindow.trigger_3d_action(self, action_name, duration_ms=0, emotion=None, speech_ms=0)` (uses `json.dumps` + `typeof window.playAnimation === 'function'`).
- **`core/win32_desktop.py`**:
  - `GlobalTypingTracker(QWidget)`: `activity_flushed = pyqtSignal(dict)`, `flush_now() -> Optional[dict]` (2000ms timer, rising-edge counters `_pending_keys`, `_pending_clicks`, zero key identity/coordinates).
- **`core/runtime.py` & `Minipet.spec`**:
  - `_QuietAssetHandler._ALLOW_PREFIXES = ("/vendor/", "/assets/")` — `/assets/js/juice_audio_v25.js` and `/assets/data/fun_balance_v25.json` are already permitted with `Cache-Control: public, max-age=86400`.
  - `Minipet.spec` `datas` bundles `('assets', 'assets')` and `('assets/sfx', 'assets/sfx')`.

---

### 0.4 REQ-01.1 ~ REQ-10.3 Traceability Matrix (27 Requirements)

| REQ ID | Feature Summary | Event Bus Topic | JS Bridge | Owning Module | Balance Key Path (`assets/data/fun_balance_v25.json`) |
|---|---|---|---|---|---|
| `REQ-01.1` | Privacy-safe global click/key pulse aggregation | `v25.input_pulse` | — | `core/win32_desktop.py` -> `core/fun_loop_v25.py` | `input_loop.hook_max_latency_ms` |
| `REQ-01.2` | Convert input counts into work seeds & micro-drops | `v25.work_seed_earned` | `playJuiceSfx` | `core/fun_loop_v25.py` | `input_loop.clicks_per_seed`, `input_loop.keys_per_seed`, `input_loop.seeds_per_drop` |
| `REQ-01.3` | Trigger bonus gacha capsule at seed threshold w/ daily cap | `v25.bonus_capsule_ready` | `playJuiceSfx` | `core/fun_loop_v25.py` | `input_loop.seeds_per_bonus_capsule`, `input_loop.daily_bonus_capsule_cap` |
| `REQ-02.1` | Complete focus session & grant seeds/evolution progress | `v25.focus_session_complete` | `playJuiceSfx` | `core/fun_loop_v25.py` | `evolution.axes.focus` |
| `REQ-02.2` | Zero-demand cairn non-decay guarantee across idle/absence | — | — | `core/fun_loop_v25.py` | `zero_demand.cairn_decay_enabled` |
| `REQ-02.3` | Welcome-back gift after 24h+ absence (no punishment) | `v25.work_seed_earned` | `playJuiceSfx` | `core/fun_loop_v25.py` | `zero_demand.absence_gift_min_hours` |
| `REQ-03.1` | 15-key local WAV SFX engine with per-key gain & cooldown | `v25.pet_juice_trigger` | `playJuiceSfx` | `assets/js/juice_audio_v25.js` | `audio.default_sfx_volume`, `audio.sfx_catalog` |
| `REQ-03.2` | Offline WebAudio ASMR ambient layer mixer | — | `setAsmrLayer` | `assets/js/juice_audio_v25.js` | `audio.default_asmr_volume` |
| `REQ-03.3` | Tactile squash-and-stretch reaction on tap/reward | `v25.pet_juice_trigger` | `triggerSquash` | `assets/js/juice_audio_v25.js` | `audio.sfx_catalog.pet_tap` |
| `REQ-04.1` | Evaluate 6 set synergies against real catalog items | `v25.synergy_activated` | `playJuiceSfx` | `core/fun_loop_v25.py` + `gacha/synergy.py` | `synergies` (6 entries by `id`) |
| `REQ-04.2` | Render 3D color-coded synergy aura on active set | `v25.synergy_activated` | `applySynergyAura` | `assets/js/juice_audio_v25.js` | `synergies[].aura_color`, `audio.sfx_catalog.synergy_chime` |
| `REQ-04.3` | Expand simultaneous synergy cap from 2 to 3 via upgrade | `v25.synergy_activated` | `applySynergyAura` | `core/fun_loop_v25.py` | `upgrades.synergy_slot_plus` |
| `REQ-05.1` | 5 persistent upgrades priced in `star_shards`/`duplication_tokens` | — | `playJuiceSfx` | `core/fun_loop_v25.py` | `upgrades.{auto_harvester,night_expedition_boost,synergy_slot_plus,rare_radar,auto_cairn_stacker}` |
| `REQ-05.2` | Passive seed harvest & auto cairn stacking ticks | `v25.work_seed_earned` | `playJuiceSfx` | `core/fun_loop_v25.py` | `upgrades.auto_harvester`, `upgrades.auto_cairn_stacker`, `audio.sfx_catalog.cairn_stack` |
| `REQ-05.3` | Night expedition bonus & rare visitor radar multiplier | `v25.rare_visitor_spawned` | `playJuiceSfx` | `core/fun_loop_v25.py` | `upgrades.night_expedition_boost`, `upgrades.rare_radar` |
| `REQ-06.1` | Track 4 evolution axes (`focus`, `night_owl`, `social`, `explorer`) | `v25.focus_session_complete` | — | `core/fun_loop_v25.py` | `evolution.axes.{focus,night_owl,social,explorer}` |
| `REQ-06.2` | Day-7 & Day-30 milestone trait/cosmetic unlock checks | `v25.pet_juice_trigger` | `playJuiceSfx`, `triggerSquash` | `core/fun_loop_v25.py` | `evolution.milestone_days` |
| `REQ-07.1` | Spawn rare 3D GLB visitor boosted by synergy & radar | `v25.rare_visitor_spawned` | `playJuiceSfx` | `core/fun_loop_v25.py` | `upgrades.rare_radar`, `audio.sfx_catalog.visitor_bell` |
| `REQ-07.2` | Privacy-safe Outlook category/count/time-bucket story cue | `v25.outlook_story_event` | — | `services/office_theater.py` -> `core/fun_loop_v25.py` | `proactive_ai.whisper_cooldown_sec` |
| `REQ-08.1` | Proactive offline-first micro-whisper (<=25 chars, 3s, 600s cd) | `v25.proactive_whisper` | `playJuiceSfx` | `core/fun_loop_v25.py` | `proactive_ai.{whisper_max_chars,whisper_duration_ms,whisper_cooldown_sec}`, `audio.sfx_catalog.whisper_soft` |
| `REQ-08.2` | Scheduled daily diary digest at 12:00 and 18:00 | `v25.daily_diary_ready` | `playJuiceSfx` | `core/fun_loop_v25.py` | `proactive_ai.diary_hours`, `audio.sfx_catalog.diary_page` |
| `REQ-09.1` | Local desk poster image display on 3D frame | — | `setPosterImage` | `assets/js/juice_audio_v25.js` | — |
| `REQ-09.2` | Offline visit seed code (`v25`, zlib+b64url+sha256<=2KB) | — | — | `services/social_snapshot.py` | `evolution.axes.social` |
| `REQ-09.3` | Spawn visiting guest pet from decoded offline seed code | `v25.rare_visitor_spawned` | `spawnGuestPet` | `services/social_snapshot.py` + `assets/js/juice_audio_v25.js` | `audio.sfx_catalog.visitor_bell` |
| `REQ-10.1` | Single JSON balance manifest (`fun_balance_v25.json`) | — | — | `core/fun_loop_v25.py` | `schema_version` + all 8 root sections |
| `REQ-10.2` | Adaptive FPS tier controller preserving `deep-idle` baseline | — | `setAdaptiveFpsMode` | `core/fun_loop_v25.py` + `assets/js/juice_audio_v25.js` | `adaptive_fps.{active_fps,idle_fps,deep_idle_fps,idle_timeout_sec,deep_idle_timeout_sec,gacha_fps,ultra_still_fps,ultra_still_timeout_sec}` |
| `REQ-10.3` | Minimal adapter boundary (`main.py` <=120L & <250KB; `index.html` <=100L) | — | All 7 bridges | `main.py`, `index.html`, `Minipet.spec` | — |

---

## 1. Event Bus Contract (`GameEventBus`, 10 Topics)

### 1.1 Topic Naming Convention & Routing Table

All v25 topics use the `v25.<snake_case>` namespace on the existing `GameEventBus` (`game_event_bus.py`), guaranteeing zero collision with the 30 existing topics. Publishers call `bus.publish(topic, payload)`; subscribers bind via `bus.subscribe(topic, cb)` and store the returned unsubscribe thunk for clean teardown.

| Logical Constant | Exact Bus Topic String | Publisher Module | Subscriber Modules |
|---|---|---|---|
| `INPUT_PULSE` | `v25.input_pulse` | `core/win32_desktop.py` (via adapter in `core/fun_loop_v25.py`) | `core/fun_loop_v25.py` |
| `FOCUS_SESSION_COMPLETE` | `v25.focus_session_complete` | `core/fun_loop_v25.py` | `core/fun_loop_v25.py`, `ambient/coordinator.py` |
| `WORK_SEED_EARNED` | `v25.work_seed_earned` | `core/fun_loop_v25.py` | `core/fun_loop_v25.py`, `main.py` (thin UI/JS adapter) |
| `BONUS_CAPSULE_READY` | `v25.bonus_capsule_ready` | `core/fun_loop_v25.py` | `main.py` (thin UI/JS adapter), `ambient/coordinator.py` |
| `SYNERGY_ACTIVATED` | `v25.synergy_activated` | `core/fun_loop_v25.py` | `main.py` (thin JS adapter), `ambient/coordinator.py` |
| `RARE_VISITOR_SPAWNED` | `v25.rare_visitor_spawned` | `core/fun_loop_v25.py`, `services/social_snapshot.py` | `main.py` (thin JS adapter), `ambient/visitor_ecosystem.py` |
| `PET_JUICE_TRIGGER` | `v25.pet_juice_trigger` | `core/fun_loop_v25.py` | `main.py` (thin JS adapter) |
| `OUTLOOK_STORY_EVENT` | `v25.outlook_story_event` | `services/office_theater.py` | `core/fun_loop_v25.py` |
| `PROACTIVE_WHISPER` | `v25.proactive_whisper` | `core/fun_loop_v25.py` | `main.py` (thin speech-bubble/SFX adapter) |
| `DAILY_DIARY_READY` | `v25.daily_diary_ready` | `core/fun_loop_v25.py` | `main.py` (thin UI/SFX adapter), `services/pet_memory.py` |

### 1.2 Payload JSON Schemas (Draft 2020-12)

#### 1) `INPUT_PULSE` -> `"v25.input_pulse"` (NFR-01 Counts-Only)
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.input_pulse",
  "type": "object",
  "additionalProperties": false,
  "required": ["clicks", "keys", "window_sec", "ts"],
  "properties": {
    "clicks": { "type": "integer", "minimum": 0, "maximum": 5000 },
    "keys": { "type": "integer", "minimum": 0, "maximum": 5000 },
    "window_sec": { "type": "number", "exclusiveMinimum": 0, "maximum": 60 },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 2) `FOCUS_SESSION_COMPLETE` -> `"v25.focus_session_complete"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.focus_session_complete",
  "type": "object",
  "additionalProperties": false,
  "required": ["duration_sec", "seeds_awarded", "focus_energy", "axis_delta", "ts"],
  "properties": {
    "duration_sec": { "type": "integer", "minimum": 60, "maximum": 28800 },
    "seeds_awarded": { "type": "integer", "minimum": 0, "maximum": 500 },
    "focus_energy": { "type": "integer", "minimum": 0, "maximum": 1000 },
    "axis_delta": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "focus": { "type": "integer", "minimum": 0 },
        "night_owl": { "type": "integer", "minimum": 0 },
        "social": { "type": "integer", "minimum": 0 },
        "explorer": { "type": "integer", "minimum": 0 }
      }
    },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 3) `WORK_SEED_EARNED` -> `"v25.work_seed_earned"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.work_seed_earned",
  "type": "object",
  "additionalProperties": false,
  "required": ["delta_seeds", "total_seeds", "source", "drop_triggered", "ts"],
  "properties": {
    "delta_seeds": { "type": "integer", "minimum": 1, "maximum": 500 },
    "total_seeds": { "type": "integer", "minimum": 0 },
    "source": {
      "type": "string",
      "enum": ["input_pulse", "focus_session", "auto_harvester", "absence_gift", "synergy_bonus"]
    },
    "drop_triggered": { "type": "boolean" },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 4) `BONUS_CAPSULE_READY` -> `"v25.bonus_capsule_ready"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.bonus_capsule_ready",
  "type": "object",
  "additionalProperties": false,
  "required": ["seeds_spent", "daily_count", "daily_cap", "capsule_tier", "ts"],
  "properties": {
    "seeds_spent": { "type": "integer", "minimum": 1 },
    "daily_count": { "type": "integer", "minimum": 1, "maximum": 10 },
    "daily_cap": { "type": "integer", "minimum": 1, "maximum": 10 },
    "capsule_tier": { "type": "string", "enum": ["standard", "bonus_v25"] },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 5) `SYNERGY_ACTIVATED` -> `"v25.synergy_activated"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.synergy_activated",
  "type": "object",
  "additionalProperties": false,
  "required": ["synergy_id", "active", "aura_color", "effect_type", "multiplier", "active_slot_count", "max_slots", "ts"],
  "properties": {
    "synergy_id": {
      "type": "string",
      "enum": [
        "camping_set",
        "stargazer_set",
        "archivist_set",
        "barista_set",
        "garden_fisher_set",
        "royal_melody_set"
      ]
    },
    "active": { "type": "boolean" },
    "aura_color": { "type": "string", "pattern": "^#[0-9A-Fa-f]{6}$" },
    "effect_type": { "type": "string", "minLength": 1, "maxLength": 64 },
    "multiplier": { "type": "number", "minimum": 1.0, "maximum": 5.0 },
    "active_slot_count": { "type": "integer", "minimum": 0, "maximum": 3 },
    "max_slots": { "type": "integer", "minimum": 2, "maximum": 3 },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 6) `RARE_VISITOR_SPAWNED` -> `"v25.rare_visitor_spawned"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.rare_visitor_spawned",
  "type": "object",
  "additionalProperties": false,
  "required": ["visitor_file", "rarity", "source", "boosted_by_radar", "ts"],
  "properties": {
    "visitor_file": {
      "type": "string",
      "enum": [
        "Fox.glb",
        "Duck.glb",
        "Flamingo.glb",
        "Parrot.glb",
        "Stork.glb",
        "Horse.glb",
        "RobotExpressive.glb",
        "CesiumMan.glb",
        "RiggedFigure.glb",
        "Soldier.glb",
        "Michelle.glb",
        "Xbot.glb",
        "BrainStem.glb",
        "DamagedHelmet.glb"
      ]
    },
    "rarity": { "type": "string", "enum": ["Common", "Rare", "Epic", "Legendary"] },
    "source": { "type": "string", "enum": ["ecosystem", "rare_radar", "synergy", "offline_visit_seed"] },
    "boosted_by_radar": { "type": "boolean" },
    "guest_nickname": { "type": "string", "maxLength": 24 },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 7) `PET_JUICE_TRIGGER` -> `"v25.pet_juice_trigger"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.pet_juice_trigger",
  "type": "object",
  "additionalProperties": false,
  "required": ["sfx_key", "squash_intensity", "squash_duration_ms", "ts"],
  "properties": {
    "sfx_key": {
      "type": "string",
      "enum": [
        "coin_insert",
        "capsule_rattle",
        "crack_tease",
        "pop_open",
        "reveal_low",
        "reveal_high",
        "new_badge",
        "pet_tap",
        "seed_pop",
        "bonus_capsule_chime",
        "synergy_chime",
        "visitor_bell",
        "whisper_soft",
        "diary_page",
        "cairn_stack"
      ]
    },
    "squash_intensity": { "type": "number", "minimum": 0.0, "maximum": 1.0 },
    "squash_duration_ms": { "type": "integer", "minimum": 0, "maximum": 1500 },
    "volume_override": { "type": ["number", "null"], "minimum": 0.0, "maximum": 1.0 },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 8) `OUTLOOK_STORY_EVENT` -> `"v25.outlook_story_event"` (NFR-01 No Subject/Body)
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.outlook_story_event",
  "type": "object",
  "additionalProperties": false,
  "required": ["category", "count", "time_bucket", "ts"],
  "properties": {
    "category": {
      "type": "string",
      "enum": ["meeting_start", "meeting_end", "busy_block", "free_window", "inbox_burst"]
    },
    "count": { "type": "integer", "minimum": 0, "maximum": 999 },
    "time_bucket": {
      "type": "string",
      "enum": ["morning", "midday", "afternoon", "evening", "late_night"]
    },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 9) `PROACTIVE_WHISPER` -> `"v25.proactive_whisper"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.proactive_whisper",
  "type": "object",
  "additionalProperties": false,
  "required": ["text", "duration_ms", "trigger_reason", "sfx_key", "ts"],
  "properties": {
    "text": { "type": "string", "minLength": 1, "maxLength": 25 },
    "duration_ms": { "type": "integer", "minimum": 1000, "maximum": 5000 },
    "trigger_reason": {
      "type": "string",
      "enum": ["focus_milestone", "outlook_story", "synergy", "night_owl", "return_welcome", "idle_check"]
    },
    "sfx_key": { "type": "string", "const": "whisper_soft" },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

#### 10) `DAILY_DIARY_READY` -> `"v25.daily_diary_ready"`
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25.daily_diary_ready",
  "type": "object",
  "additionalProperties": false,
  "required": ["date", "diary_hour", "seeds_today", "focus_minutes", "dominant_axis", "summary_line", "ts"],
  "properties": {
    "date": { "type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$" },
    "diary_hour": { "type": "integer", "enum": [12, 18] },
    "seeds_today": { "type": "integer", "minimum": 0 },
    "focus_minutes": { "type": "integer", "minimum": 0, "maximum": 1440 },
    "dominant_axis": { "type": "string", "enum": ["focus", "night_owl", "social", "explorer"] },
    "summary_line": { "type": "string", "minLength": 1, "maxLength": 120 },
    "ts": { "type": "number", "minimum": 0 }
  }
}
```

---

## 2. JS ↔ Python Bridge Signatures (7 Functions)

### 2.1 Mandatory Invocation Rules
1. **Zero raw f-string interpolation**: Every Python-to-JS argument MUST be serialized via `json.dumps(arg, ensure_ascii=False)` before constructing the JS call string.
2. **No-op safety**: Every call MUST guard against an unloaded/missing function:
   ```python
   # Pattern used by DesktopPetWindow._run_js
   self._run_js(f"typeof window.{fn_name} === 'function' && window.{fn_name}({args_json});")
   ```
3. **Offline-only asset paths**: Any asset path argument (`setPosterImage`, SFX audio URLs) MUST begin with `/assets/` (never `http://`, `https://`, `file://`, or `..`).
4. **Zero collision**: Verified against all 81 existing `window.*` symbols in `index.html`.

### 2.2 Bridge Manifest (Machine-Readable JSON)

```json
{
  "bridge_version": "v25.0",
  "js_module": "/assets/js/juice_audio_v25.js",
  "serialization_rule": "json.dumps_only",
  "noop_guard": "typeof window.<fn> === 'function'",
  "functions": [
    {
      "window_fn": "playJuiceSfx",
      "python_wrapper": "FunBridgeAdapter.play_juice_sfx",
      "params": [
        { "name": "sfxKey", "type": "string", "constraint": "15 keys in fun_balance_v25.json audio.sfx_catalog" },
        { "name": "volumeOverride", "type": "number|null", "range": [0.0, 1.0], "optional": true }
      ],
      "returns": "boolean (true if played, false if cooldown/muted/unknown)"
    },
    {
      "window_fn": "setAsmrLayer",
      "python_wrapper": "FunBridgeAdapter.set_asmr_layer",
      "params": [
        { "name": "layerId", "type": "string", "enum": ["rain_soft", "fireplace", "forest_wind", "cafe_hum", "none"] },
        { "name": "volume", "type": "number", "range": [0.0, 1.0] },
        { "name": "enabled", "type": "boolean" }
      ],
      "returns": "boolean (active layer state)"
    },
    {
      "window_fn": "triggerSquash",
      "python_wrapper": "FunBridgeAdapter.trigger_squash",
      "params": [
        { "name": "intensity", "type": "number", "range": [0.0, 1.0] },
        { "name": "durationMs", "type": "integer", "range": [80, 1500] }
      ],
      "returns": "boolean (true if animation armed)"
    },
    {
      "window_fn": "applySynergyAura",
      "python_wrapper": "FunBridgeAdapter.apply_synergy_aura",
      "params": [
        { "name": "synergyId", "type": "string", "enum": ["camping_set", "stargazer_set", "archivist_set", "barista_set", "garden_fisher_set", "royal_melody_set", "none"] },
        { "name": "auraHex", "type": "string", "pattern": "^#[0-9A-Fa-f]{6}$" },
        { "name": "active", "type": "boolean" }
      ],
      "returns": "boolean (aura active state)"
    },
    {
      "window_fn": "setAdaptiveFpsMode",
      "python_wrapper": "FunBridgeAdapter.set_adaptive_fps_mode",
      "params": [
        { "name": "mode", "type": "string", "enum": ["active", "idle", "deep-idle", "ultra-still", "gacha", "suspended"] },
        { "name": "config", "type": "object|null", "optional": true, "keys": ["active_fps", "idle_fps", "deep_idle_fps", "idle_timeout_sec", "deep_idle_timeout_sec", "gacha_fps", "ultra_still_fps", "ultra_still_timeout_sec"] }
      ],
      "returns": "number (resolved target frame interval in ms, or -1 if suspended)"
    },
    {
      "window_fn": "setPosterImage",
      "python_wrapper": "FunBridgeAdapter.set_poster_image",
      "params": [
        { "name": "localAssetPath", "type": "string", "pattern": "^/assets/[A-Za-z0-9_./-]+\\.(png|jpg|jpeg|webp)$" },
        { "name": "enabled", "type": "boolean" }
      ],
      "returns": "boolean (true if local path accepted and texture queued)"
    },
    {
      "window_fn": "spawnGuestPet",
      "python_wrapper": "FunBridgeAdapter.spawn_guest_pet",
      "params": [
        { "name": "guestPayload", "type": "object", "required_keys": ["nickname", "hat_id", "visitor_file", "evolution_axis", "duration_sec"] }
      ],
      "returns": "boolean (true if guest pet spawned via existing visitor/stage pipeline)"
    }
  ]
}
```

### 2.3 Adaptive FPS Integration with Existing `index.html` Power Tiers (NFR-03)

- `window.setAdaptiveFpsMode(mode, config)` MUST NOT break `getPowerTier()` (`index.html:L8489`) or `getTargetFrameIntervalMs()` (`index.html:L8539`).
- When Python pushes `mode`:
  - `"suspended"` -> `-1` (stops rAF).
  - `"ultra-still"` (or local >4s still when `ultra_still_fps: 4`) -> `1000 / 4` (250ms, preserves v24 idle baseline ~6.17% web CPU).
  - `"deep-idle"` (after `deep_idle_timeout_sec: 180` or `adaptive_fps.deep_idle_fps: 15`) -> `1000 / deep_idle_fps` (clamped down to `ultra_still_fps` when completely still > 4s).
  - `"idle"` (after `idle_timeout_sec: 60`) -> `1000 / idle_fps` (default 30 FPS, or 15 FPS ambient when calm).
  - `"gacha"` -> `1000 / gacha_fps` (22 FPS).
  - `"active"` -> `1000 / active_fps` (60 FPS / uncapped rAF).

---

## 3. New Modules & Minimal Adapter Boundary (REQ-10.3)

### 3.1 New Module Specifications

1. **`core/fun_loop_v25.py`** (Python — Core v25 Engine & Balance Loader)
   - **Responsibilities**:
     - Load and validate `assets/data/fun_balance_v25.json` (`load_balance_v25(path) -> dict[str, Any]`).
     - `FunLoopController(event_bus: GameEventBus, world_store: PetWorldStateStore, ambient_state: AmbientCompanionState, balance_path: Optional[Path] = None)`:
       - `on_input_pulse(clicks: int, keys: int, window_sec: float) -> dict[str, Any]` -> publishes `v25.input_pulse`, `v25.work_seed_earned`, `v25.bonus_capsule_ready`, `v25.pet_juice_trigger`.
       - `on_focus_complete(duration_sec: int) -> dict[str, Any]` -> publishes `v25.focus_session_complete`, updates `evolution.axes`.
       - `evaluate_synergies(diorama_store: Any = None) -> list[dict[str, Any]]` -> delegates matching to `gacha/synergy.evaluate_from_state` with `max_active = 2 + upgrade_level("synergy_slot_plus")` (aligned 1:1 with `fun_balance_v25.json` `synergies[].required_items`, e.g. `archivist_set` requires `cozy_beret`/`wizard_hat` + `mini_study_desk` with `warm_teacup` as `aux_items`), joins `aura_color`/`effect` from `fun_balance_v25.json` by `id`, and publishes `v25.synergy_activated`.
       - `purchase_upgrade(upgrade_id: str) -> dict[str, Any]` -> validates cost in `star_shards` or `duplication_tokens` against `upgrades.<id>`, increments level up to `max_level`.
       - `tick_passive(now_ts: float) -> None` -> handles `auto_harvester`, `auto_cairn_stacker`, zero-demand absence gift (`>= 24h`, never decays cairn), `proactive_whisper` (cooldown `600s`, <=25 chars), `daily_diary_ready` (`diary_hours: [12, 18]`), and adaptive FPS tier transitions.
       - `on_outlook_story(category: str, count: int, time_bucket: str) -> None` -> publishes `v25.outlook_story_event` (sanitized, no subject/body).
     - `FunBridgeAdapter(run_js: Callable[[str], None])`: holds all 7 `json.dumps`-safe JS bridge wrapper methods so `main.py` does NOT define 7 separate bridge methods.
   - **Dependencies**: `game_event_bus`, `core.state`, `gacha.synergy`, `gacha.catalog` (stdlib + existing modules only).

2. **`services/social_snapshot.py`** (Python — Offline Visit Seed Codec, REQ-09.2 / REQ-09.3)
   - **Responsibilities**:
     - `encode_visit_seed(snapshot: dict[str, Any]) -> str`: canonical JSON -> zlib (level 9) -> Base64URL (no `=`) -> append `.` + SHA-256 first 8 lowercase hex chars -> enforce `<= 2048` bytes.
     - `decode_visit_seed(code: str) -> dict[str, Any]`: strict validation (prefix `v25.`, size `<= 2048` B, checksum match, zlib inflate cap `<= 8192` B, schema + real catalog ID filtering). Raises `VisitSeedError(code, reason)` on invalid input.
     - `build_snapshot_from_state(ambient_state: AmbientCompanionState, world_store: PetWorldStateStore, active_synergies: list[str], nickname: str) -> dict[str, Any]`.
     - `to_guest_pet_payload(decoded: dict[str, Any], duration_sec: int = 180) -> dict[str, Any]` -> returns payload for `window.spawnGuestPet` and publishes `v25.rare_visitor_spawned` (`source="offline_visit_seed"`).
   - **Dependencies**: stdlib (`json`, `zlib`, `base64`, `hashlib`, `re`), `core.state`, `gacha.catalog`, `diorama_controller`, `gacha.synergy`.

3. **`assets/js/juice_audio_v25.js`** (Browser JS — Offline Audio, Squash, Aura, Poster, Guest & Adaptive FPS)
   - **Responsibilities**:
     - Loaded via `<script src="/assets/js/juice_audio_v25.js"></script>` in `index.html` (served by `LocalAssetServer` under `/assets/`).
     - Fetches `/assets/data/fun_balance_v25.json` once on init from loopback origin (`127.0.0.1`).
     - Registers all 7 `window.*` functions (`playJuiceSfx`, `setAsmrLayer`, `triggerSquash`, `applySynergyAura`, `setAdaptiveFpsMode`, `setPosterImage`, `spawnGuestPet`).
     - Implements WebAudio `AudioContext` SFX playback with per-key `gain` & `cooldown_ms` and offline procedural noise/filter ASMR synthesizer (zero external files/URLs).
     - Hooks cleanly into `window.stageGroup` / `window.spawnVisitorGLB` / `getPowerTier` without duplicating Three.js setup.

### 3.2 Minimal Adapter Budget & Packaging Constraints

- **`main.py` (`249,288 B` currently; hard cap `< 250,000 B`, net `<= 120` lines)**:
  - **Mandatory Extraction Rule**: Because only `712 B` remain below `250,000 B`, Stage 1~3 MUST NOT net-grow `main.py`. Before adding the ~15~25 lines that instantiate `FunLoopController` + `FunBridgeAdapter` and connect `GlobalTypingTracker.activity_flushed`, workers MUST move an equivalent or larger self-contained helper block out of `main.py` into `core/` so `main.py` finishes **strictly `< 250,000 B`** (target `< 245,000 B`) and net `<= 120` added lines.
- **`index.html` (`8,891` lines; net `<= 100` lines)**:
  - Add only `<script src="/assets/js/juice_audio_v25.js"></script>` plus minimal hook exports (e.g. exposing power-tier override hook if not already on `window`), keeping net diff `<= 30` lines (well under the 100-line ceiling).
- **`core/runtime.py` (`LocalAssetServer`)**:
  - Already allows `/assets/` prefix (`_ALLOW_PREFIXES = ("/vendor/", "/assets/")`) — no allowlist change required for `/assets/js/juice_audio_v25.js` or `/assets/data/fun_balance_v25.json`.
- **`Minipet.spec`**:
  - `datas` already includes `('assets', 'assets')` and `('assets/sfx', 'assets/sfx')`. Stage 3 build verification MUST confirm `assets/js/juice_audio_v25.js` and `assets/data/fun_balance_v25.json` are bundled inside `dist\Minipet.exe` (and explicitly list `('assets/js', 'assets/js')`, `('assets/data', 'assets/data')` in `Minipet.spec` if needed for clarity/CI checks).

---

## 4. Offline Visit Seed Code Format (REQ-09.2)

### 4.1 Wire Grammar

```text
visit_seed := "v25." <payload_b64url> "." <checksum_hex8>
```

- **Prefix**: literal `"v25."` (4 ASCII bytes).
- **`payload_b64url`**: `base64.urlsafe_b64encode(zlib.compress(canonical_json_utf8, level=9)).rstrip(b"=")` (`[A-Za-z0-9_-]+`).
- **Separator**: literal `"."` (1 ASCII byte).
- **`checksum_hex8`**: `hashlib.sha256(f"v25.{payload_b64url}".encode("ascii")).hexdigest()[:8]` (8 lowercase hex chars `[0-9a-f]{8}`).
- **Total Size Cap**: `len(visit_seed.encode("ascii")) <= 2048` bytes (2 KB hard limit).
- **Canonical JSON**: `json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")`.

### 4.2 Decoded Payload JSON Schema (Draft 2020-12)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "v25_offline_visit_seed_payload",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "v",
    "nickname",
    "hat_id",
    "props",
    "stones",
    "dioramas",
    "visitor_file",
    "active_synergies",
    "evolution_axis",
    "day_streak",
    "created_day"
  ],
  "properties": {
    "v": { "type": "string", "const": "v25" },
    "nickname": { "type": "string", "minLength": 1, "maxLength": 24 },
    "hat_id": {
      "type": "string",
      "enum": [
        "astronaut_visor",
        "aurora_halo",
        "autumn_beret",
        "bunny_hood",
        "camping_cap",
        "cat_ears",
        "celestial_orrery",
        "chef_toque",
        "cozy_beret",
        "cyber_headset",
        "dragon_horns",
        "flower_wreath",
        "golden_crown",
        "knit_beanie",
        "leaf_sprout",
        "none",
        "paper_crown",
        "sakura_hairpin",
        "snowflake_tiara",
        "star_antenna",
        "wizard_hat"
      ]
    },
    "props": {
      "type": "array",
      "maxItems": 12,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "enum": [
          "aurora_prism_tree",
          "camp_lantern",
          "cherry_blossom_lamp",
          "golden_fountain",
          "mini_bonsai",
          "music_box",
          "potted_plant",
          "snack_plate",
          "snowglobe_shrine",
          "star_telescope",
          "warm_teacup",
          "wooden_windchime"
        ]
      }
    },
    "stones": {
      "type": "array",
      "maxItems": 8,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "enum": [
          "amber_fossil",
          "aurora_fluorite",
          "celestial_meteorite",
          "crystal_quartz",
          "golden_pebble",
          "moss_agate",
          "rose_riverstone",
          "starlight_opal"
        ]
      }
    },
    "dioramas": {
      "type": "array",
      "maxItems": 4,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "enum": [
          "corner_telescope",
          "cozy_hammock",
          "espresso_station",
          "fishing_pond",
          "kotatsu_table",
          "mini_study_desk",
          "moonlight_gazebo",
          "plush_cushion",
          "record_player",
          "starlight_lamp",
          "terrarium_dome",
          "watering_planter"
        ]
      }
    },
    "visitor_file": {
      "type": "string",
      "enum": [
        "Fox.glb",
        "Duck.glb",
        "Flamingo.glb",
        "Parrot.glb",
        "Stork.glb",
        "Horse.glb",
        "RobotExpressive.glb",
        "CesiumMan.glb",
        "RiggedFigure.glb",
        "Soldier.glb",
        "Michelle.glb",
        "Xbot.glb",
        "BrainStem.glb",
        "DamagedHelmet.glb"
      ]
    },
    "active_synergies": {
      "type": "array",
      "maxItems": 3,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "enum": [
          "camping_set",
          "stargazer_set",
          "archivist_set",
          "barista_set",
          "garden_fisher_set",
          "royal_melody_set"
        ]
      }
    },
    "evolution_axis": {
      "type": "string",
      "enum": ["focus", "night_owl", "social", "explorer"]
    },
    "day_streak": { "type": "integer", "minimum": 0, "maximum": 9999 },
    "created_day": { "type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$" }
  }
}
```

### 4.3 Encode / Decode Pseudocode

```python
MAX_SEED_BYTES = 2048
MAX_INFLATED_BYTES = 8192

def encode_visit_seed(payload: dict) -> str:
    validate_payload_schema_and_catalog_ids(payload)  # enforces real IDs & v == "v25"
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    compressed = zlib.compress(raw, level=9)
    b64 = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
    body = f"v25.{b64}"
    chk = hashlib.sha256(body.encode("ascii")).hexdigest()[:8]
    code = f"{body}.{chk}"
    if len(code.encode("ascii")) > MAX_SEED_BYTES:
        raise VisitSeedError("OVERSIZE", "Encoded seed exceeds 2048 bytes")
    return code

def decode_visit_seed(code: str) -> dict:
    s = (code or "").strip()
    if len(s.encode("utf-8")) > MAX_SEED_BYTES:
        raise VisitSeedError("OVERSIZE", "Seed exceeds 2048 bytes")
    parts = s.split(".")
    if len(parts) != 3:
        raise VisitSeedError("MALFORMED", "Expected v25.<b64url>.<chk8>")
    prefix, b64, chk = parts
    if prefix != "v25":
        raise VisitSeedError("VERSION_MISMATCH", f"Unsupported prefix: {prefix}")
    if not re.fullmatch(r"[0-9a-f]{8}", chk):
        raise VisitSeedError("BAD_CHECKSUM_FORMAT", "Checksum must be 8 lowercase hex chars")
    expected = hashlib.sha256(f"{prefix}.{b64}".encode("ascii")).hexdigest()[:8]
    if not hmac.compare_digest(chk, expected):
        raise VisitSeedError("CHECKSUM_MISMATCH", "SHA-256 checksum mismatch")
    pad = "=" * (-len(b64) % 4)
    compressed = base64.urlsafe_b64decode((b64 + pad).encode("ascii"))
    decomp = zlib.decompressobj()
    raw = decomp.decompress(compressed, MAX_INFLATED_BYTES + 1)
    if len(raw) > MAX_INFLATED_BYTES or not decomp.eof:
        raise VisitSeedError("DECOMPRESS_BOMB", "Inflated payload exceeds 8192 bytes")
    obj = json.loads(raw.decode("utf-8"))
    validate_payload_schema_and_catalog_ids(obj)
    return obj
```

### 4.4 Validation & Rejection Matrix

| Failure Condition | Error Code | Handling |
|---|---|---|
| Byte length `> 2048` | `OVERSIZE` | Reject before Base64/zlib decode; show user-safe error toast. |
| Segment count `!= 3` or non-ASCII | `MALFORMED` | Reject immediately. |
| Prefix `!= "v25"` or payload `v != "v25"` | `VERSION_MISMATCH` | Reject; never attempt cross-version coercion. |
| `chk` fails `hmac.compare_digest` vs SHA-256[:8] | `CHECKSUM_MISMATCH` | Reject corrupted/tampered seed. |
| Inflated zlib size `> 8192 B` | `DECOMPRESS_BOMB` | Abort inflate safely; reject. |
| Unknown `hat_id` / `props` / `stones` / `dioramas` / `visitor_file` / `active_synergies` | `UNKNOWN_CATALOG_ID` | Reject on decode (strict mode) so no broken GLB/mesh/thumbnail is ever requested. |
| Unexpected extra keys or control chars in `nickname` | `SCHEMA_INVALID` | Reject (`additionalProperties: false`; strip/reject control chars). |
