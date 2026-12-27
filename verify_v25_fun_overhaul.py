"""Automated Verification Suite for naomao-pet v25 Fun & Retention Overhaul (Stage 2 + Stage 3).

Covers all 11 mandatory acceptance checks (strict assertions):
  1. Anonymous input counter privacy (zero key chars/VK names/window text stored or emitted;
     only aggregate (key_count, click_count, avg_interval_ms)) & callback overhead < 0.5ms.
  2. Core loop chain: INPUT_PULSE + FOCUS_SESSION_COMPLETE -> work_seed -> WORK_SEED_EARNED
     auto-drop + PET_JUICE_TRIGGER -> BONUS_CAPSULE_READY -> bonus capsule credited & opened
     in gacha/economy.py & gacha/engine.py (with daily cap enforcement).
  3. Duplicate recycle (gacha/recycle.py) -> unlock all 5 functional upgrades in
     gacha/functional.py (auto_harvester, night_expedition_boost, synergy_slot_plus,
     rare_radar, auto_cairn_stacker) with measurable before vs after effect for ALL 5.
  4. All 6 corner diorama synergies activate & emit v25.synergy_activated with real multiplier
     effect + 6+ rare/hybrid visitor variants spawn via ambient/visitor_ecosystem.py
     (v25.rare_visitor_spawned) and persist in gacha/codex.py across save/load.
  5. Zero-demand & 72-hour absence simulation on workday_cairn.py (zero stone decay, zero
     streak reset, cairn_decay_enabled=False) + >= 24h return grants one-time idempotent
     'Rest Gift' in core/state.py (no double-grant).
  6. 7-day & 30-day evolution timestamp simulation across all 4 axes (focus, night_owl,
     social, explorer) verifying accessory / idle-habit / seasonal-tone unlocks and
     save/load persistence.
  7. fun_balance_v25.json schema & mtime hot-reload test (modify temp copy -> live value
     updates; write corrupt JSON -> safely falls back to previous valid config without crash).
  8. (REQ-08.1 & REQ-08.2) Body-doubling focus session (25m/50m presets, auto motion/ASMR,
     v25.focus_session_complete -> FunLoopController work seeds/bonus capsule) & Mock Outlook
     mail/meeting -> v25.outlook_story_event (strict 4 keys, zero subject/body leakage) +
     legacy HUD fallback option.
  9. (REQ-07.1, REQ-07.2, REQ-07.3) FloatingChatWindow default hidden, proactive whisper
     hard <=25-char truncation, 600s cooldown & fullscreen/DND/zen/ghost/work-safe 100%
     suppression, raw window title discarded into {coding, docs, browser, meeting}, and
     100% offline 3-line Korean daily work diary fallback when LLM is None/offline.
 10. (REQ-09.1 & REQ-09.2) Local PNG custom poster apply + SHA-256 hash cache + restart
     persistence in diorama_controller.py; services/social_snapshot.py PNG snapshot export +
     visit seed (v25.<b64url>.<sha256_8>, <=2048 B) round-trip + tampered/bad-version/
     oversize/unknown-catalog-ID rejection.
 11. (NFR-01 & NFR-02) Automated static + runtime assertions confirming zero key-char/
     window-body collection (NFR-01) and zero external HTTP/HTTPS CDN/API URLs across all
     v25 files (NFR-02).
"""

from __future__ import annotations

import inspect
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

# Ensure isolated headless-friendly Qt / no startup side effects
os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ["MINIPET_DISABLE_LIVE_OUTLOOK_COM"] = "1"
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu-sandbox")

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from ambient.visitor_ecosystem import (
    RARE_VISITOR_VARIANTS,
    VISITOR_GLB_CATALOG,
    evaluate_rare_visitor_variant,
)
from core.fun_loop_v25 import BalanceConfigLoader, FunLoopController, load_balance_v25
from core.state import AmbientCompanionState
from core.win32_desktop import AnonymousInputCounter, GlobalTypingTracker
from diorama_controller import DioramaStateStore
from gacha.codex import CollectionCodexService
from gacha.economy import CoreLoopRewardBridge
from gacha.engine import GachaEngine
from gacha.functional import (
    V25_UPGRADE_IDS,
    get_auto_cairn_daily_stack,
    get_auto_harvester_seeds_per_hour,
    get_max_active_synergies,
    get_night_expedition_multiplier,
    get_rare_radar_bonus,
    get_upgrade_level,
    purchase_functional_upgrade,
)
from gacha.recycle import (
    get_star_shards,
    get_total_duplication_tokens,
    process_duplicate,
    unlock_item_on_state,
)
from gacha.synergy import (
    compute_synergy_multipliers,
    evaluate_and_publish_synergies,
)
from game_event_bus import GameEventBus, PetWorldStateStore
import workday_cairn
from workday_cairn import WorkdayCairnState


BALANCE_PATH = APP_DIR / "assets" / "data" / "fun_balance_v25.json"

FORBIDDEN_PRIVACY_KEYS = {
    "key",
    "char",
    "character",
    "vk",
    "vk_code",
    "vkey",
    "key_name",
    "keycode",
    "scan_code",
    "window_title",
    "window_text",
    "title",
    "text",
    "body",
    "subject",
    "clipboard",
    "x",
    "y",
    "pos",
    "coords",
}


def _make_tmp_dir(tag: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=f"minipet_v25_{tag}_"))


def _assert_no_private_strings(obj: Any, path: str = "root") -> None:
    """Recursively verify no key-char/window-text fields or unexpected strings exist."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            k_low = str(k).lower()
            assert k_low not in FORBIDDEN_PRIVACY_KEYS, f"Forbidden privacy key at {path}.{k}"
            _assert_no_private_strings(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple, set)):
        for idx, item in enumerate(obj):
            _assert_no_private_strings(item, f"{path}[{idx}]")
    elif isinstance(obj, str):
        raise AssertionError(f"Unexpected string value stored in anonymous counter at {path}: {obj!r}")


# ===========================================================================
# Check 1: Anonymous Input Counter Privacy & Callback Overhead < 0.5ms
# ===========================================================================
def check_1_anonymous_input_privacy_and_overhead() -> str:
    bus = GameEventBus()
    pulses: list[dict[str, Any]] = []
    bus.subscribe("v25.input_pulse", lambda p: pulses.append(dict(p)))

    counter = AnonymousInputCounter(bucket_sec=1.0, event_bus=bus)
    t0 = 1_700_000_000.0
    for i in range(5):
        counter.record_key(ts=t0 + i * 0.10)
    for i in range(3):
        counter.record_click(ts=t0 + 0.55 + i * 0.12)

    # Verify zero forbidden attributes/strings inside counter state before flush (supports __slots__)
    slot_names = getattr(type(counter), "__slots__", ())
    if slot_names:
        state_snapshot = {
            k: getattr(counter, k) for k in slot_names if k not in ("_event_bus", "event_bus")
        }
    else:
        state_snapshot = {
            k: v for k, v in counter.__dict__.items() if not k.startswith("_event_bus") and k != "event_bus"
        }
    _assert_no_private_strings(state_snapshot, "AnonymousInputCounter")

    # Static source privacy check: no Win32 text/char capture APIs inside AnonymousInputCounter
    src = inspect.getsource(AnonymousInputCounter)
    for forbidden_api in ("GetWindowText", "ToUnicode", "ToAscii", "MapVirtualKey", "GetKeyNameText"):
        assert forbidden_api not in src, f"Forbidden API {forbidden_api} found in AnonymousInputCounter"

    bucket = counter.flush_bucket(now_ts=t0 + 1.05, force=True)
    assert isinstance(bucket, dict), f"Expected bucket dict, got {bucket!r}"
    assert set(bucket.keys()) == {"key_count", "click_count", "avg_interval_ms", "window_sec", "ts"}, (
        f"Unexpected bucket keys: {set(bucket.keys())}"
    )
    assert bucket["key_count"] == 5, f"Expected key_count=5, got {bucket['key_count']}"
    assert bucket["click_count"] == 3, f"Expected click_count=3, got {bucket['click_count']}"
    assert isinstance(bucket["avg_interval_ms"], (int, float)) and bucket["avg_interval_ms"] > 0.0, (
        f"Expected positive avg_interval_ms, got {bucket['avg_interval_ms']}"
    )

    assert len(pulses) == 1, f"Expected 1 v25.input_pulse event, got {len(pulses)}"
    pulse = pulses[0]
    assert set(pulse.keys()) == {"clicks", "keys", "window_sec", "ts"}, (
        f"v25.input_pulse keys violated INTERFACE_CONTRACT.md: {set(pulse.keys())}"
    )
    assert pulse["keys"] == 5 and pulse["clicks"] == 3
    assert pulse["window_sec"] > 0

    # Verify GlobalTypingTracker exposes anon_counter & attach_event_bus
    assert hasattr(GlobalTypingTracker, "attach_event_bus"), "GlobalTypingTracker missing attach_event_bus"

    # Benchmark overhead: 2,000 calls (1,000 keys + 1,000 clicks) < 0.5ms/call
    bench_counter = AnonymousInputCounter(bucket_sec=60.0, event_bus=None)
    n_pairs = 1000
    t_start = time.perf_counter()
    base_ts = 1_700_000_100.0
    for i in range(n_pairs):
        bench_counter.record_key(ts=base_ts + i * 0.001)
        bench_counter.record_click(ts=base_ts + i * 0.001 + 0.0005)
    elapsed_ms = (time.perf_counter() - t_start) * 1000.0
    total_calls = n_pairs * 2
    avg_ms = elapsed_ms / total_calls
    assert avg_ms < 0.5, f"Input counter callback overhead too high: {avg_ms:.4f}ms >= 0.5ms"

    return f"privacy=STRICT_OK, calls={total_calls}, avg={avg_ms:.4f}ms (<0.5ms)"


# ===========================================================================
# Check 2: Core Loop Chain -> Bonus Capsule Credited & Opened
# ===========================================================================
def check_2_core_loop_chain_to_bonus_capsule() -> str:
    tmp_dir = _make_tmp_dir("check2")
    try:
        bus = GameEventBus()
        state = AmbientCompanionState(tmp_dir)
        world_store = PetWorldStateStore(tmp_dir, event_bus=bus, ambient_state=state)
        loader = BalanceConfigLoader(BALANCE_PATH)
        cfg = loader.load()

        controller = FunLoopController(
            state,
            world_store=world_store,
            event_bus=bus,
            balance_loader=loader,
        )
        controller.attach(bus)

        reward_bridge = CoreLoopRewardBridge(state, world_store=world_store, event_bus=bus)
        if hasattr(reward_bridge, "attach"):
            reward_bridge.attach()

        gacha_engine = GachaEngine(state, world_store=world_store, event_bus=bus, rng=random.Random(42))
        gacha_engine.attach_event_bus(bus)

        seed_events: list[dict[str, Any]] = []
        juice_events: list[dict[str, Any]] = []
        focus_events: list[dict[str, Any]] = []
        capsule_events: list[dict[str, Any]] = []

        bus.subscribe("v25.work_seed_earned", lambda p: seed_events.append(dict(p)))
        bus.subscribe("v25.pet_juice_trigger", lambda p: juice_events.append(dict(p)))
        bus.subscribe("v25.focus_session_complete", lambda p: focus_events.append(dict(p)))
        bus.subscribe("v25.bonus_capsule_ready", lambda p: capsule_events.append(dict(p)))

        sfx_keys = set(cfg["audio"]["sfx_catalog"].keys())
        clicks_per_seed = int(cfg["input_loop"]["clicks_per_seed"])
        seeds_per_drop = int(cfg["input_loop"]["seeds_per_drop"])
        seeds_per_capsule = int(cfg["input_loop"]["seeds_per_bonus_capsule"])
        daily_cap = int(cfg["input_loop"]["daily_bonus_capsule_cap"])

        initial_tickets = int(getattr(state, "gacha_tickets", {}).get("standard", 0))
        initial_bonus_capsules = int(getattr(state, "capsules_available", 0))

        # Step A: INPUT_PULSE -> work_seed -> WORK_SEED_EARNED auto-drop + PET_JUICE_TRIGGER
        bus.publish(
            "v25.input_pulse",
            {
                "clicks": clicks_per_seed * seeds_per_drop,
                "keys": 0,
                "window_sec": 1.0,
                "ts": time.time(),
            },
        )
        assert len(seed_events) >= 1, "Expected v25.work_seed_earned on input pulse"
        assert any(ev.get("drop_triggered") is True for ev in seed_events), (
            f"Expected drop_triggered=True after {seeds_per_drop} seeds, got {seed_events}"
        )
        assert len(juice_events) >= 1, "Expected v25.pet_juice_trigger on work drop"
        for je in juice_events:
            assert je.get("sfx_key") in sfx_keys, f"Unknown sfx_key in PET_JUICE_TRIGGER: {je}"

        # Step B: FOCUS_SESSION_COMPLETE -> work_seed accumulation
        seeds_before_focus = int(getattr(state, "work_seeds", 0))
        controller.complete_focus_session(duration_sec=1800, now_ts=time.time())
        assert len(focus_events) >= 1, "Expected v25.focus_session_complete event"
        assert int(getattr(state, "work_seeds", 0)) > seeds_before_focus or len(seed_events) >= 2, (
            "Focus session did not award work seeds"
        )

        # Step C: Push input pulses to cross seeds_per_bonus_capsule -> BONUS_CAPSULE_READY
        for _ in range(25):
            if len(capsule_events) >= 1:
                break
            bus.publish(
                "v25.input_pulse",
                {
                    "clicks": clicks_per_seed * 10,
                    "keys": 0,
                    "window_sec": 1.0,
                    "ts": time.time(),
                },
            )
        assert len(capsule_events) >= 1, (
            f"Expected v25.bonus_capsule_ready after {seeds_per_capsule} seeds, got 0"
        )
        cap_ev = capsule_events[0]
        assert cap_ev["seeds_spent"] >= seeds_per_capsule
        assert cap_ev["daily_count"] == 1
        assert cap_ev["daily_cap"] == daily_cap

        # Verify credit in gacha economy / engine
        after_tickets = int(getattr(state, "gacha_tickets", {}).get("standard", 0))
        after_bonus_capsules = int(getattr(state, "capsules_available", 0))
        assert (after_tickets > initial_tickets) or (after_bonus_capsules > initial_bonus_capsules), (
            f"Bonus capsule was not credited! tickets: {initial_tickets}->{after_tickets}, "
            f"capsules_available: {initial_bonus_capsules}->{after_bonus_capsules}"
        )

        # Open bonus capsule through GachaEngine and verify real pull result
        batch = gacha_engine.open_bonus_capsule(banner_id="standard", rng=random.Random(101), auto_save=False)
        assert batch is not None and batch.ok is True and len(batch.results) >= 1, (
            f"open_bonus_capsule failed or returned empty result: {batch}"
        )
        assert bool(batch.results[0].item_uid), f"Invalid pull item_uid: {batch.results[0]}"

        # Step D: Verify daily cap (push enough seeds for daily_cap + 2 capsules)
        for _ in range(daily_cap + 2):
            bus.publish(
                "v25.input_pulse",
                {
                    "clicks": clicks_per_seed * seeds_per_capsule,
                    "keys": 0,
                    "window_sec": 1.0,
                    "ts": time.time(),
                },
            )
        assert len(capsule_events) <= daily_cap, (
            f"Daily bonus capsule cap ({daily_cap}) exceeded: got {len(capsule_events)} events"
        )

        controller.detach()
        return (
            f"drops={sum(1 for e in seed_events if e.get('drop_triggered'))}, "
            f"juice={len(juice_events)}, capsules={len(capsule_events)}/{daily_cap}, "
            f"opened={batch.results[0].item_uid}"
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 3: Duplicate Recycle -> All 5 Functional Upgrades (Before vs After)
# ===========================================================================
def check_3_recycle_and_five_functional_upgrades() -> str:
    tmp_dir = _make_tmp_dir("check3")
    try:
        bus = GameEventBus()
        state = AmbientCompanionState(tmp_dir)
        world_store = PetWorldStateStore(tmp_dir, event_bus=bus, ambient_state=state)
        diorama_store = DioramaStateStore(tmp_dir)
        cairn = WorkdayCairnState(tmp_dir)
        loader = BalanceConfigLoader(BALANCE_PATH)
        cfg = loader.load()

        controller = FunLoopController(
            state,
            world_store=world_store,
            event_bus=bus,
            balance_loader=loader,
            diorama_store=diorama_store,
            cairn_state=cairn,
        )

        expected_ids = (
            "auto_harvester",
            "night_expedition_boost",
            "synergy_slot_plus",
            "rare_radar",
            "auto_cairn_stacker",
        )
        assert tuple(V25_UPGRADE_IDS) == expected_ids, f"Unexpected V25_UPGRADE_IDS: {V25_UPGRADE_IDS}"

        # Earn star_shards and duplication_tokens strictly via gacha/recycle.py
        sample_uid = "hat:camping_cap"
        unlock_item_on_state(state, sample_uid)
        for _ in range(45):
            process_duplicate(state, sample_uid, world_store=world_store, event_bus=bus)
        shards_earned = get_star_shards(state)
        tokens_earned = get_total_duplication_tokens(state)
        assert shards_earned >= 60, f"Expected >= 60 star_shards from duplicate recycle, got {shards_earned}"
        assert tokens_earned >= 25, f"Expected >= 25 duplication_tokens from duplicate recycle, got {tokens_earned}"

        # --- Upgrade 1: auto_harvester ---
        before_rate = get_auto_harvester_seeds_per_hour(state, balance_config=cfg)
        assert before_rate == 0, f"auto_harvester before rate should be 0, got {before_rate}"
        seeds_before_idle = int(getattr(state, "work_seeds", 0))
        controller.tick_passive(now_ts=1_700_000_000.0, elapsed_sec=3600.0)
        assert int(getattr(state, "work_seeds", 0)) == seeds_before_idle, (
            "auto_harvester should not harvest seeds at level 0"
        )

        res1 = purchase_functional_upgrade(state, "auto_harvester", world_store=world_store, balance_config=cfg, event_bus=bus)
        assert res1.get("ok") is True and get_upgrade_level(state, "auto_harvester") == 1, f"Failed auto_harvester: {res1}"
        after_rate = get_auto_harvester_seeds_per_hour(state, balance_config=cfg)
        assert after_rate > before_rate and after_rate == 12, f"Expected auto_harvester=12, got {after_rate}"
        seeds_pre = int(getattr(state, "work_seeds", 0))
        controller.tick_passive(now_ts=1_700_003_600.0, elapsed_sec=3600.0)
        seeds_post = int(getattr(state, "work_seeds", 0))
        assert seeds_post - seeds_pre >= 12, (
            f"auto_harvester tick_passive(3600s) expected +12 seeds, got +{seeds_post - seeds_pre}"
        )

        # --- Upgrade 2: night_expedition_boost ---
        reward_bridge = CoreLoopRewardBridge(state, world_store=world_store, event_bus=bus)
        before_night = get_night_expedition_multiplier(state, hour=22, balance_config=cfg)
        assert before_night == 1.0, f"night_expedition_boost before should be 1.0, got {before_night}"
        exp_before_night = reward_bridge.on_expedition_completed({"zone_id": "clockout_forest", "hour": 22})
        assert exp_before_night["gold"] == 28, (
            f"Expected 28G night expedition before upgrade, got {exp_before_night}"
        )

        res2 = purchase_functional_upgrade(state, "night_expedition_boost", world_store=world_store, balance_config=cfg, event_bus=bus)
        assert res2.get("ok") is True and get_upgrade_level(state, "night_expedition_boost") == 1, f"Failed night_expedition_boost: {res2}"
        after_night = get_night_expedition_multiplier(state, hour=22, balance_config=cfg)
        day_mult = get_night_expedition_multiplier(state, hour=12, balance_config=cfg)
        assert after_night > before_night and abs(after_night - 1.15) < 1e-6, (
            f"Expected night multiplier 1.15, got {after_night}"
        )
        assert day_mult == 1.0, f"Expected daytime multiplier 1.0, got {day_mult}"

        exp_after_night = reward_bridge.on_expedition_completed({"zone_id": "clockout_forest", "hour": 22})
        exp_after_day = reward_bridge.on_expedition_completed({"zone_id": "clockout_forest", "hour": 12})
        assert exp_after_night["gold"] == 32, (
            f"Expected 32G night expedition after night_expedition_boost, got {exp_after_night}"
        )
        assert exp_after_day["gold"] == 28, (
            f"Expected 28G daytime expedition after night_expedition_boost, got {exp_after_day}"
        )

        # --- Upgrade 3: synergy_slot_plus ---
        # Equip 3 complete synergy sets simultaneously: camping_set, stargazer_set, barista_set
        state.unlocked_hats = list(set(state.unlocked_hats) | {"camping_cap", "star_antenna", "chef_toque"})
        state.equipped_hat = "camping_cap"
        state.active_props = ["camp_lantern", "star_telescope", "warm_teacup"]
        # Give state all 3 hats if synergy checks unlocked/equipped; also verify via max_active
        before_slots = get_max_active_synergies(state, balance_config=cfg)
        assert before_slots == 2, f"synergy_slot_plus before should be 2, got {before_slots}"
        # Test with 3 synergies using unlocked/equipped hats
        from gacha.synergy import evaluate_active_synergies
        active_before = evaluate_active_synergies(
            equipped_hat="camping_cap",
            active_props=["camp_lantern", "star_telescope", "warm_teacup"],
            placed_dioramas=[],
            equipped_hats=["camping_cap", "star_antenna", "chef_toque"],
            max_active=before_slots,
        )
        assert len(active_before) == 2, f"Expected 2 active synergies before upgrade, got {len(active_before)}"

        res3 = purchase_functional_upgrade(state, "synergy_slot_plus", world_store=world_store, balance_config=cfg, event_bus=bus)
        assert res3.get("ok") is True and get_upgrade_level(state, "synergy_slot_plus") == 1, f"Failed synergy_slot_plus: {res3}"
        after_slots = get_max_active_synergies(state, balance_config=cfg)
        assert after_slots == 3 and after_slots > before_slots, f"Expected 3 synergy slots, got {after_slots}"
        active_after = evaluate_active_synergies(
            equipped_hat="camping_cap",
            active_props=["camp_lantern", "star_telescope", "warm_teacup"],
            placed_dioramas=[],
            equipped_hats=["camping_cap", "star_antenna", "chef_toque"],
            max_active=after_slots,
        )
        assert len(active_after) == 3, f"Expected 3 active synergies after synergy_slot_plus, got {len(active_after)}"

        # --- Upgrade 4: rare_radar ---
        before_radar = get_rare_radar_bonus(state, balance_config=cfg)
        assert before_radar == 0.0, f"rare_radar before should be 0.0, got {before_radar}"
        # Measure empirical rare variant spawn rate before vs after (seeded 2,000 trials)
        state.equipped_hat = "camping_cap"
        state.active_props = ["camp_lantern"]
        rng_before = random.Random(2025)
        hits_before = sum(
            1
            for _ in range(2000)
            if evaluate_rare_visitor_variant(
                state, "Fox.glb", event_bus=None, rng=rng_before, force_spawn=False, balance_config=cfg
            )
            is not None
        )

        res4 = purchase_functional_upgrade(state, "rare_radar", world_store=world_store, balance_config=cfg, event_bus=bus)
        assert res4.get("ok") is True and get_upgrade_level(state, "rare_radar") == 1, f"Failed rare_radar: {res4}"
        after_radar = get_rare_radar_bonus(state, balance_config=cfg)
        assert after_radar > before_radar and abs(after_radar - 0.10) < 1e-6, (
            f"Expected rare_radar bonus 0.10, got {after_radar}"
        )
        rng_after = random.Random(2025)
        hits_after = sum(
            1
            for _ in range(2000)
            if evaluate_rare_visitor_variant(
                state, "Fox.glb", event_bus=None, rng=rng_after, force_spawn=False, balance_config=cfg
            )
            is not None
        )
        assert hits_after > hits_before + 100, (
            f"rare_radar did not measurably boost spawn rate: before={hits_before}/2000, after={hits_after}/2000"
        )

        # --- Upgrade 5: auto_cairn_stacker ---
        before_stack = get_auto_cairn_daily_stack(state, balance_config=cfg)
        assert before_stack == 0, f"auto_cairn_stacker before should be 0, got {before_stack}"
        stones_before = int(cairn.stones_placed)
        added_before = cairn.apply_auto_cairn_stack(before_stack)
        assert added_before == 0 and int(cairn.stones_placed) == stones_before

        res5 = purchase_functional_upgrade(state, "auto_cairn_stacker", world_store=world_store, balance_config=cfg, event_bus=bus)
        assert res5.get("ok") is True and get_upgrade_level(state, "auto_cairn_stacker") == 1, f"Failed auto_cairn_stacker: {res5}"
        after_stack = get_auto_cairn_daily_stack(state, balance_config=cfg)
        assert after_stack >= 1 and after_stack > before_stack, f"Expected auto_cairn_daily_stack >= 1, got {after_stack}"
        added_after = cairn.apply_auto_cairn_stack(after_stack)
        assert added_after >= 1 and int(cairn.stones_placed) == stones_before + added_after, (
            f"auto_cairn_stacker did not stack stones: before={stones_before}, added={added_after}, now={cairn.stones_placed}"
        )

        return (
            f"all 5 upgrades unlocked & verified (harvester=+{seeds_post - seeds_pre}, "
            f"night={after_night:.2f}x, slots={before_slots}->{after_slots}, "
            f"radar={hits_before}->{hits_after}/2000, cairn=+{added_after})"
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 4: All 6 Synergies + 6+ Rare/Hybrid Visitor Variants Persisted in Codex
# ===========================================================================
def check_4_six_synergies_and_rare_visitors_codex() -> str:
    tmp_dir = _make_tmp_dir("check4")
    try:
        bus = GameEventBus()
        state = AmbientCompanionState(tmp_dir)
        diorama_store = DioramaStateStore(tmp_dir)
        cfg = load_balance_v25(BALANCE_PATH)

        synergy_events: list[dict[str, Any]] = []
        visitor_events: list[dict[str, Any]] = []
        bus.subscribe("v25.synergy_activated", lambda p: synergy_events.append(dict(p)))
        bus.subscribe("v25.rare_visitor_spawned", lambda p: visitor_events.append(dict(p)))

        # Part A: Activate all 6 synergies individually and verify event + multiplier
        activated_ids: set[str] = set()
        for syn in cfg["synergies"]:
            syn_id = syn["id"]
            req_items = list(syn["required_items"])
            expected_aura = syn["aura_color"]
            expected_type = syn["effect"]["type"]
            expected_mult = float(syn["effect"]["multiplier"])

            # Place/equip required items across hat, active_props, and diorama_store
            state.equipped_hat = req_items[0]
            state.active_props = [x for x in req_items[1:] if x != "mini_study_desk"]
            diorama_store.placed_items = ["mini_study_desk"] if "mini_study_desk" in req_items else []

            synergy_events.clear()
            active = evaluate_and_publish_synergies(
                state,
                diorama_store,
                event_bus=bus,
                max_active=2,
                balance_config=cfg,
            )
            matched = [a for a in active if a.get("id") == syn_id]
            assert len(matched) == 1, f"Synergy {syn_id} did not activate with {req_items}: got {active}"

            emitted = [e for e in synergy_events if e.get("synergy_id") == syn_id and e.get("active") is True]
            assert len(emitted) == 1, f"v25.synergy_activated not emitted for {syn_id}: {synergy_events}"
            ev = emitted[0]
            assert ev["aura_color"] == expected_aura, f"Aura mismatch for {syn_id}: {ev}"
            assert ev["effect_type"] == expected_type, f"Effect type mismatch for {syn_id}: {ev}"
            assert abs(float(ev["multiplier"]) - expected_mult) < 1e-6 and float(ev["multiplier"]) > 1.0

            mults = compute_synergy_multipliers(active)
            assert expected_type in mults and mults[expected_type] > 1.0, (
                f"compute_synergy_multipliers missing real multiplier for {syn_id}: {mults}"
            )
            activated_ids.add(syn_id)

        assert len(activated_ids) == 6, f"Expected 6 synergies activated, got {len(activated_ids)}"

        # Part A2: QA Round 1 wiring checks (auto-publish on layout/equip, slot #3 barista_set gold, garden_fisher_set focus_energy)
        world_store_c4 = PetWorldStateStore(tmp_dir, event_bus=bus, ambient_state=state)
        ctrl_c4 = FunLoopController(
            state,
            world_store=world_store_c4,
            event_bus=bus,
            balance_path=BALANCE_PATH,
            diorama_store=diorama_store,
        ).attach(bus)

        # (a) Layout & equip events auto-emit v25.synergy_activated via attached FunLoopController
        state.unlocked_hats = list(set(state.unlocked_hats) | {"cozy_beret", "camping_cap", "star_antenna", "chef_toque", "leaf_sprout"})
        state.equipped_hat = "cozy_beret"
        state.active_props = []
        diorama_store.placed_items = ["mini_study_desk"]
        synergy_events.clear()
        bus.publish("diorama.placed_changed", {"placed_items": list(diorama_store.placed_items)})
        assert any(e.get("synergy_id") == "archivist_set" and e.get("active") is True for e in synergy_events), (
            f"diorama.placed_changed did not auto-emit v25.synergy_activated for archivist_set: {synergy_events}"
        )

        state.active_props = ["camp_lantern"]
        diorama_store.placed_items = []
        synergy_events.clear()
        state.equip_hat("camping_cap", event_bus=bus)
        assert any(e.get("synergy_id") == "camping_set" and e.get("active") is True for e in synergy_events), (
            f"equip_hat(..., event_bus=bus) did not auto-emit v25.synergy_activated for camping_set: {synergy_events}"
        )

        # (b) barista_set in slot #3 (with synergy_slot_plus) boosts work-drop gold (10 -> 12)
        state.equipped_hat = "camping_cap"
        state.equipped_hats = ["camping_cap", "star_antenna", "chef_toque"]
        state.active_props = ["camp_lantern", "star_telescope", "warm_teacup"]
        state.functional_upgrades["synergy_slot_plus"] = 0
        clicks_per_drop = int(cfg["input_loop"]["clicks_per_seed"]) * int(cfg["input_loop"]["seeds_per_drop"])
        gold_before_2slots = int(world_store_c4.gold)
        ctrl_c4.ingest_input_pulse(clicks=clicks_per_drop, keys=0, window_sec=1.0, ts=time.time())
        drop_gold_2slots = int(world_store_c4.gold) - gold_before_2slots
        assert drop_gold_2slots == 10, (
            f"Expected 10G work drop without slot #3 barista_set, got {drop_gold_2slots}"
        )

        state.functional_upgrades["synergy_slot_plus"] = 1
        gold_before_3slots = int(world_store_c4.gold)
        ctrl_c4.ingest_input_pulse(clicks=clicks_per_drop, keys=0, window_sec=1.0, ts=time.time())
        drop_gold_3slots = int(world_store_c4.gold) - gold_before_3slots
        assert drop_gold_3slots == 12, (
            f"Expected 12G work drop with barista_set in slot #3, got {drop_gold_3slots}"
        )

        # (c) garden_fisher_set boosts complete_focus_session focus_energy (20 -> 22)
        delattr(state, "equipped_hats")
        state.equipped_hat = "none"
        state.active_props = []
        focus_base = ctrl_c4.complete_focus_session(duration_sec=600, now_ts=time.time())
        base_fe = int(focus_base["focus_energy"])
        state.equipped_hat = "leaf_sprout"
        state.active_props = ["mini_bonsai"]
        focus_boost = ctrl_c4.complete_focus_session(duration_sec=600, now_ts=time.time())
        boost_fe = int(focus_boost["focus_energy"])
        assert boost_fe > base_fe and base_fe == 20 and boost_fe == 22, (
            f"garden_fisher_set did not boost focus_energy (expected 20 -> 22): base={base_fe}, boost={boost_fe}"
        )
        ctrl_c4.detach()

        # Part B: Spawn all 6+ rare/hybrid visitor variants and verify codex persistence
        assert len(RARE_VISITOR_VARIANTS) >= 6, f"Expected >= 6 rare visitor variants, got {len(RARE_VISITOR_VARIANTS)}"
        valid_glbs = {v["file"] if isinstance(v, dict) else str(v) for v in VISITOR_GLB_CATALOG}
        spawned_variant_ids: set[str] = set()

        for vid, vdef in RARE_VISITOR_VARIANTS.items():
            state.equipped_hat = vdef["required_hat"]
            state.active_props = [vdef["required_prop"]]
            visitor_events.clear()

            spawned = evaluate_rare_visitor_variant(
                state,
                base_visitor_file=vdef["visitor_file"],
                event_bus=bus,
                rng=random.Random(7),
                force_spawn=True,
                balance_config=cfg,
            )
            assert spawned is not None and spawned.get("id") == vid, (
                f"Rare visitor variant {vid} failed to spawn: {spawned}"
            )
            assert len(visitor_events) == 1, f"Expected v25.rare_visitor_spawned for {vid}, got {visitor_events}"
            vev = visitor_events[0]
            assert vev["visitor_file"] in valid_glbs, f"Invalid visitor_file: {vev}"
            assert vev["rarity"] in {"Common", "Rare", "Epic", "Legendary"}, f"Invalid rarity: {vev}"
            spawned_variant_ids.add(vid)

        assert len(spawned_variant_ids) >= 6
        state.save()

        # Reload into fresh AmbientCompanionState and verify persistence + Codex
        reloaded = AmbientCompanionState(tmp_dir)
        persisted = set(getattr(reloaded, "unlocked_rare_visitors", []))
        assert spawned_variant_ids.issubset(persisted), (
            f"Rare visitors did not persist across save/load: expected {spawned_variant_ids}, got {persisted}"
        )

        codex_svc = CollectionCodexService()
        codex_entries = codex_svc.get_rare_visitor_codex(reloaded)
        unlocked_in_codex = {
            e["id"] for e in codex_entries if (e.get("locked") is False and int(e.get("count", 0)) >= 1)
        }
        assert spawned_variant_ids.issubset(unlocked_in_codex), (
            f"Rare visitors missing from codex: expected {spawned_variant_ids}, got {unlocked_in_codex}"
        )
        assert codex_svc.total_count == 78, (
            f"v24 codex total_count regression: expected 78, got {codex_svc.total_count}"
        )

        return f"synergies=6/6, rare_visitors={len(spawned_variant_ids)}/{len(RARE_VISITOR_VARIANTS)} persisted in codex"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 5: Zero-Demand 72h Absence Simulation + >= 24h One-Time Rest Gift
# ===========================================================================
def check_5_zero_demand_absence_and_rest_gift() -> str:
    tmp_dir = _make_tmp_dir("check5")
    try:
        cfg = load_balance_v25(BALANCE_PATH)
        assert cfg["zero_demand"]["cairn_decay_enabled"] is False, "fun_balance_v25.json cairn_decay_enabled must be False"
        assert workday_cairn.CAIRN_DECAY_ENABLED is False, "workday_cairn.CAIRN_DECAY_ENABLED must be False"

        # Part A: 72-hour absence on WorkdayCairnState -> ZERO stone decay & ZERO streak reset
        cairn = WorkdayCairnState(tmp_dir)
        for _ in range(5):
            cairn.add_stone()
        if hasattr(cairn, "streak_days"):
            cairn.streak_days = 4
        cairn.save()

        stones_before = int(cairn.stones_placed)
        streak_before = int(getattr(cairn, "streak_days", 0))
        assert stones_before >= 5

        sim = cairn.simulate_absence(hours=72.0, now_dt=datetime.now() + timedelta(hours=72))
        stones_after = int(cairn.stones_placed)
        streak_after = int(getattr(cairn, "streak_days", 0))
        assert stones_after == stones_before, (
            f"Cairn stones decayed after 72h absence! {stones_before} -> {stones_after} ({sim})"
        )
        assert streak_after == streak_before, (
            f"Cairn streak reset after 72h absence! {streak_before} -> {streak_after} ({sim})"
        )
        if isinstance(sim, dict):
            assert sim.get("decayed_stones", 0) == 0, f"Unexpected decayed_stones in sim: {sim}"

        # Reload cairn from disk and confirm zero loss
        cairn_reloaded = WorkdayCairnState(tmp_dir)
        assert int(cairn_reloaded.stones_placed) == stones_before, (
            f"Reloaded cairn lost stones after 72h absence: {cairn_reloaded.stones_placed} != {stones_before}"
        )

        # Part B: >= 24h return grants one-time idempotent 'Rest Gift' in core/state.py
        bus = GameEventBus()
        state = AmbientCompanionState(tmp_dir)
        now = 1_700_100_000.0
        min_hours = float(cfg["zero_demand"]["absence_gift_min_hours"])

        # < 24h absence: MUST NOT grant
        state.last_active_ts = now - 12.0 * 3600.0
        short_res = state.claim_absence_rest_gift(now_ts=now, min_hours=min_hours, event_bus=bus)
        assert short_res.get("granted") is False, f"Rest gift wrongly granted for 12h absence: {short_res}"

        # >= 24h absence (30h): MUST grant once
        state.last_active_ts = now - 30.0 * 3600.0
        seeds_before = int(getattr(state, "work_seeds", 0))
        claimed_before = int(getattr(state, "rest_gifts_claimed", 0))

        first_res = state.claim_absence_rest_gift(now_ts=now, min_hours=min_hours, event_bus=bus)
        assert first_res.get("granted") is True, f"Rest gift not granted after 30h absence: {first_res}"
        assert int(getattr(state, "rest_gifts_claimed", 0)) == claimed_before + 1
        assert int(getattr(state, "work_seeds", 0)) > seeds_before or first_res.get("seeds_awarded", 0) > 0, (
            f"Rest gift granted no reward: {first_res}"
        )

        # Immediate second call: MUST be idempotent (no double-grant)
        second_res = state.claim_absence_rest_gift(now_ts=now + 10.0, min_hours=min_hours, event_bus=bus)
        assert second_res.get("granted") is False, f"Rest gift double-granted! {second_res}"
        assert int(getattr(state, "rest_gifts_claimed", 0)) == claimed_before + 1

        return f"72h_cairn_stones={stones_before}->{stones_after} (0 decay), rest_gift_idempotent=OK"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 6: 7-Day & 30-Day Evolution Simulation Across All 4 Axes + Persistence
# ===========================================================================
def check_6_evolution_7d_30d_four_axes_persistence() -> str:
    tmp_dir = _make_tmp_dir("check6")
    try:
        cfg = load_balance_v25(BALANCE_PATH)
        axes_cfg = cfg["evolution"]["axes"]
        expected_axes = ("focus", "night_owl", "social", "explorer")
        assert tuple(axes_cfg.keys()) == expected_axes

        state = AmbientCompanionState(tmp_dir)
        t0 = 1_700_000_000.0
        state.first_seen_ts = t0

        t_day7 = t0 + 7 * 86400 + 60.0
        t_day30 = t0 + 30 * 86400 + 60.0

        # Simulate Day 7 across all 4 axes
        for axis in expected_axes:
            d7_thresh = float(axes_cfg[axis]["day_7_threshold"])
            state.record_evolution_activity(axis, d7_thresh, now_ts=t_day7)
        res_d7 = state.evaluate_evolution_milestones(now_ts=t_day7, balance_config=cfg)
        assert isinstance(res_d7, dict), f"Expected dict from evaluate_evolution_milestones, got {res_d7!r}"

        milestones_after_d7 = getattr(state, "evolution_milestones", {})
        assert 7 in milestones_after_d7.get("unlocked_days", []), f"Day 7 missing from unlocked_days: {milestones_after_d7}"
        axis_m_d7 = milestones_after_d7.get("axis_milestones", {})
        for axis in expected_axes:
            assert 7 in axis_m_d7.get(axis, []), f"Day-7 milestone not unlocked for axis '{axis}': {milestones_after_d7}"
        d7_acc = list(milestones_after_d7.get("accessories", []))
        d7_hab = list(milestones_after_d7.get("idle_habits", []))
        d7_tone = list(milestones_after_d7.get("seasonal_tones", []))
        assert len(d7_acc) >= 4, f"Expected >= 4 Day-7 accessories, got {d7_acc}"
        assert len(d7_hab) >= 4, f"Expected >= 4 Day-7 idle_habits, got {d7_hab}"
        assert len(d7_tone) >= 4, f"Expected >= 4 Day-7 seasonal_tones, got {d7_tone}"

        # Simulate Day 30 across all 4 axes
        for axis in expected_axes:
            d7_thresh = float(axes_cfg[axis]["day_7_threshold"])
            d30_thresh = float(axes_cfg[axis]["day_30_threshold"])
            state.record_evolution_activity(axis, max(1.0, d30_thresh - d7_thresh), now_ts=t_day30)
        res_d30 = state.evaluate_evolution_milestones(now_ts=t_day30, balance_config=cfg)
        assert isinstance(res_d30, dict)

        milestones_after_d30 = getattr(state, "evolution_milestones", {})
        assert 30 in milestones_after_d30.get("unlocked_days", []), f"Day 30 missing from unlocked_days: {milestones_after_d30}"
        axis_m_d30 = milestones_after_d30.get("axis_milestones", {})
        for axis in expected_axes:
            assert 7 in axis_m_d30.get(axis, []) and 30 in axis_m_d30.get(axis, []), (
                f"Day-30 milestone not unlocked for axis '{axis}': {milestones_after_d30}"
            )
        d30_acc = list(milestones_after_d30.get("accessories", []))
        d30_hab = list(milestones_after_d30.get("idle_habits", []))
        d30_tone = list(milestones_after_d30.get("seasonal_tones", []))
        assert len(d30_acc) > len(d7_acc), f"Day-30 did not unlock new accessories: {d7_acc} -> {d30_acc}"
        assert len(d30_hab) > len(d7_hab), f"Day-30 did not unlock new idle_habits: {d7_hab} -> {d30_hab}"
        assert len(d30_tone) > len(d7_tone), f"Day-30 did not unlock new seasonal_tones: {d7_tone} -> {d30_tone}"

        state.save()

        # Reload and verify full persistence
        reloaded = AmbientCompanionState(tmp_dir)
        for axis in expected_axes:
            assert float(reloaded.evolution_axes.get(axis, 0.0)) >= float(axes_cfg[axis]["day_30_threshold"]), (
                f"Evolution axis '{axis}' did not persist: {reloaded.evolution_axes}"
            )
            reloaded_axis_m = reloaded.evolution_milestones.get("axis_milestones", {}).get(axis, [])
            assert 7 in reloaded_axis_m and 30 in reloaded_axis_m, (
                f"7d/30d milestones lost after reload for '{axis}': {reloaded.evolution_milestones}"
            )
        assert set(d30_acc).issubset(set(reloaded.evolution_milestones.get("accessories", [])))
        assert set(d30_hab).issubset(set(reloaded.evolution_milestones.get("idle_habits", [])))
        assert set(d30_tone).issubset(set(reloaded.evolution_milestones.get("seasonal_tones", [])))

        return "4 axes x (7d, 30d) unlocked & persisted across save/load"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 7: fun_balance_v25.json Schema & mtime Hot-Reload + Corrupt Fallback
# ===========================================================================
def check_7_balance_json_hot_reload_and_fallback() -> str:
    # Part A: Validate production assets/data/fun_balance_v25.json
    raw = BALANCE_PATH.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "fun_balance_v25.json must be UTF-8 without BOM"
    text = raw.decode("utf-8")
    assert "$comment" not in text, "fun_balance_v25.json must not contain $comment"
    prod_cfg = json.loads(text)
    assert prod_cfg.get("schema_version") == "v25.0"
    required_sections = {
        "schema_version",
        "input_loop",
        "adaptive_fps",
        "audio",
        "synergies",
        "upgrades",
        "evolution",
        "proactive_ai",
        "zero_demand",
    }
    assert required_sections.issubset(set(prod_cfg.keys())), (
        f"Missing balance sections: {required_sections - set(prod_cfg.keys())}"
    )

    # Part B: mtime hot-reload + corrupt JSON safe fallback on temp copy
    tmp_dir = _make_tmp_dir("check7")
    try:
        tmp_json = tmp_dir / "fun_balance_v25_tmp.json"
        shutil.copy2(BALANCE_PATH, tmp_json)

        loader = BalanceConfigLoader(tmp_json)
        initial_cfg = loader.load()
        assert initial_cfg["input_loop"]["clicks_per_seed"] == 25
        assert loader.reload_if_changed() is False, "Unmodified file should not trigger reload"

        # Modify valid JSON & advance mtime by +2s
        modified = json.loads(tmp_json.read_text(encoding="utf-8"))
        modified["input_loop"]["clicks_per_seed"] = 11
        modified["input_loop"]["seeds_per_drop"] = 7
        tmp_json.write_text(json.dumps(modified, indent=2), encoding="utf-8")
        st = tmp_json.stat()
        os.utime(tmp_json, (st.st_atime, st.st_mtime + 2.0))

        reloaded = loader.reload_if_changed()
        assert reloaded is True, "Modified fun_balance_v25.json did not hot-reload on mtime change"
        assert loader.get("input_loop", "clicks_per_seed") == 11
        assert loader.get("input_loop", "seeds_per_drop") == 7
        assert not getattr(loader, "last_error", None), f"Unexpected last_error after valid reload: {loader.last_error}"

        # Write corrupt JSON & advance mtime by +4s -> MUST NOT crash, MUST retain previous valid values
        tmp_json.write_text("{corrupt json !!! [missing brace", encoding="utf-8")
        st2 = tmp_json.stat()
        os.utime(tmp_json, (st2.st_atime, st2.st_mtime + 4.0))

        corrupt_reloaded = loader.reload_if_changed()
        assert corrupt_reloaded is False, "Corrupt JSON should return False from reload_if_changed()"
        assert bool(getattr(loader, "last_error", None)), "Expected last_error to be populated on corrupt JSON"
        assert loader.get("input_loop", "clicks_per_seed") == 11, (
            "Corrupt JSON overwrote valid fallback config (clicks_per_seed)!"
        )
        assert loader.get("input_loop", "seeds_per_drop") == 7, (
            "Corrupt JSON overwrote valid fallback config (seeds_per_drop)!"
        )

        return "schema=v25.0, hot_reload=25->11, corrupt_fallback=SAFE_RETAINED(11)"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


_QAPP_INSTANCE = None


def _ensure_qapp():
    global _QAPP_INSTANCE
    from PyQt6.QtCore import QCoreApplication, Qt
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
        app = QApplication([])
    _QAPP_INSTANCE = app
    return app


# ===========================================================================
# Check 8: REQ-08.1 Focus Session (25m/50m) & REQ-08.2 Outlook Story Event
# ===========================================================================
def check_8_focus_session_and_outlook_story() -> str:
    _ensure_qapp()
    from alarm_service import FOCUS_PRESETS_MIN, AlarmManager, FocusSessionController
    from outlook_hud import OutlookHUDDrawer, OutlookStoryDispatcher

    tmp_dir = _make_tmp_dir("check8")
    try:
        bus = GameEventBus()
        state = AmbientCompanionState(tmp_dir)
        world_store = PetWorldStateStore(tmp_dir, event_bus=bus, ambient_state=state)
        loader = BalanceConfigLoader(BALANCE_PATH)
        cfg = loader.load()

        controller = FunLoopController(
            state,
            world_store=world_store,
            event_bus=bus,
            balance_loader=loader,
        )
        controller.attach(bus)

        focus_events: list[dict[str, Any]] = []
        seed_events: list[dict[str, Any]] = []
        capsule_events: list[dict[str, Any]] = []
        outlook_events: list[dict[str, Any]] = []
        bus.subscribe("v25.focus_session_complete", lambda p: focus_events.append(dict(p)))
        bus.subscribe("v25.work_seed_earned", lambda p: seed_events.append(dict(p)))
        bus.subscribe("v25.bonus_capsule_ready", lambda p: capsule_events.append(dict(p)))
        bus.subscribe("v25.outlook_story_event", lambda p: outlook_events.append(dict(p)))

        # --- Part A: REQ-08.1 Body-Doubling Focus Session (25m / 50m presets) ---
        assert 25 in FOCUS_PRESETS_MIN and 50 in FOCUS_PRESETS_MIN, (
            f"Expected 25 and 50 in FOCUS_PRESETS_MIN, got {FOCUS_PRESETS_MIN}"
        )

        motion_log: list[tuple[bool, str]] = []
        asmr_log: list[tuple[str, bool]] = []
        alarm_mgr = AlarmManager(event_bus=bus)
        alarm_mgr.set_focus_hooks(
            on_motion_change=lambda active, mode: motion_log.append((bool(active), str(mode))),
            on_asmr_change=lambda layer, enabled: asmr_log.append((str(layer), bool(enabled))),
        )

        # Start 25m preset -> motion & ASMR ON -> cancel -> motion & ASMR OFF
        st25 = alarm_mgr.start_focus_session(preset_min=25, duration_sec=1500, auto_asmr=True, asmr_layer="rain_soft")
        assert int(st25.get("preset_min", 0)) == 25 and int(st25.get("duration_sec", 0)) == 1500
        assert alarm_mgr.get_focus_session_state().get("active") is True
        assert any(active is True for active, _ in motion_log), f"Focus motion did not activate: {motion_log}"
        assert any(layer == "rain_soft" and enabled is True for layer, enabled in asmr_log), (
            f"Auto ASMR did not activate: {asmr_log}"
        )
        cancel_res = alarm_mgr.cancel_focus_session()
        assert cancel_res is not None
        assert alarm_mgr.get_focus_session_state().get("active") is False
        assert motion_log[-1][0] is False, f"Focus motion did not deactivate on cancel: {motion_log}"
        assert asmr_log[-1][1] is False, f"Auto ASMR did not deactivate on cancel: {asmr_log}"

        # Start 50m preset -> complete -> emits v25.focus_session_complete -> feeds FunLoopController
        seeds_before = int(getattr(state, "work_seeds", 0))
        alarm_mgr.start_focus_session(preset_min=50, duration_sec=3000, auto_asmr=True, asmr_layer="rain_soft")
        comp = alarm_mgr.complete_focus_session(now_ts=time.time())
        assert comp is not None and comp.get("completed") is True
        assert len(focus_events) == 1, f"Expected 1 v25.focus_session_complete event, got {len(focus_events)}"
        fev = focus_events[0]
        assert int(fev["duration_sec"]) == 3000 and int(fev.get("preset_min", 0)) == 50
        assert fev.get("completed") is True
        seeds_after = int(getattr(state, "work_seeds", 0))
        assert seeds_after > seeds_before and len(seed_events) >= 1, (
            f"Focus session completion did not feed FunLoopController work_seeds: {seeds_before} -> {seeds_after}"
        )

        # Complete enough focus sessions to verify bonus capsule gauge feeds through to BONUS_CAPSULE_READY
        seeds_per_cap = int(cfg["input_loop"]["seeds_per_bonus_capsule"])
        for _ in range(max(4, (seeds_per_cap // 20) + 2)):
            if capsule_events:
                break
            alarm_mgr.start_focus_session(preset_min=50, duration_sec=3000, auto_asmr=False)
            alarm_mgr.complete_focus_session(now_ts=time.time())
        assert len(capsule_events) >= 1, "Focus session chain did not feed bonus capsule gauge to BONUS_CAPSULE_READY"

        # --- Part B: REQ-08.2 Mock Outlook Story Event (NFR-01 zero leakage + legacy fallback) ---
        choreo_log: list[tuple[str, int]] = []
        legacy_log: list[tuple[str, int]] = []
        dispatcher = OutlookStoryDispatcher(
            event_bus=bus,
            story_mode_enabled=True,
            on_choreography=lambda cue, payload: choreo_log.append((str(cue), int(payload.get("count", 0)))),
            on_legacy_hud=lambda cat, cnt: legacy_log.append((str(cat), int(cnt))),
        )

        secret_subject = "SECRET_MERGER_SALARY_PLAN_991"
        secret_body = "CONFIDENTIAL_EXECUTIVE_BODY_882"
        secret_sender = "ceo_private@corp.local"
        mock_mails = [
            {"subject": secret_subject, "body": secret_body, "sender": secret_sender},
            {"subject": "SECRET_BONUS_SHEET", "body": "DO_NOT_LEAK", "sender": "hr@corp.local"},
        ]
        mock_meetings = [
            {"subject": "SECRET_BOARD_MEETING", "body": "PRIVATE_AGENDA", "organizer": "vp@corp.local"},
        ]

        mail_ev = dispatcher.notify_mail_arrived(mock_mails, now_ts=1_700_040_000.0)
        meet_ev = dispatcher.notify_meeting_soon(mock_meetings, now_ts=1_700_040_100.0)
        assert len(outlook_events) == 2, f"Expected 2 v25.outlook_story_event emissions, got {len(outlook_events)}"

        for ev, expected_cat, expected_cnt in (
            (outlook_events[0], "mail_arrived", 2),
            (outlook_events[1], "meeting_soon", 1),
        ):
            assert set(ev.keys()) == {"category", "count", "time_bucket", "ts"}, (
                f"v25.outlook_story_event keys violated NFR-01: {set(ev.keys())}"
            )
            assert ev["category"] == expected_cat, f"Unexpected category: {ev}"
            assert ev["count"] == expected_cnt, f"Unexpected count: {ev}"
            serialized = json.dumps(ev, ensure_ascii=False)
            for forbidden in (secret_subject, secret_body, secret_sender, "SECRET_BOARD_MEETING", "DO_NOT_LEAK"):
                assert forbidden not in serialized, f"NFR-01 leakage in outlook_story_event: {forbidden}"

        assert ("carry_letter", 2) in choreo_log, f"Expected carry_letter choreography, got {choreo_log}"
        assert ("mini_clock_jump", 1) in choreo_log, f"Expected mini_clock_jump choreography, got {choreo_log}"
        assert len(legacy_log) == 0, f"Legacy HUD should not fire when story_mode_enabled=True: {legacy_log}"

        # Toggle to legacy HUD fallback option
        assert dispatcher.set_story_mode_enabled(False) is False
        dispatcher.notify_mail_arrived(mock_mails, now_ts=1_700_040_200.0)
        assert len(legacy_log) >= 1, "Legacy HUD fallback did not fire when story_mode_enabled=False"

        # Verify OutlookHUDDrawer exposes story_mode_enabled & set_story_mode_enabled
        assert hasattr(OutlookHUDDrawer, "set_story_mode_enabled") and hasattr(OutlookHUDDrawer, "notify_mail_arrived")

        # Verify MultiPetCoordinator._on_v25_outlook_story_event dispatches distinct Wave vs Jump cues
        from ambient.coordinator import MultiPetCoordinator

        coord_actions: list[tuple[str, str]] = []
        coord_bubbles: list[str] = []
        coord_squashes: list[tuple[float, int]] = []

        class _StubBubble:
            def show_message(self, text: str, duration_ms: int = 3000) -> None:
                coord_bubbles.append(str(text))

        class _StubPetWin:
            speech_bubble = _StubBubble()

            def trigger_3d_action(self, action: str, duration_ms: int = 0, emotion: str = "") -> None:
                coord_actions.append((str(action), str(emotion)))

        class _StubBridge:
            def trigger_squash(self, intensity: float, duration_ms: int) -> None:
                coord_squashes.append((float(intensity), int(duration_ms)))

        stub_coord = MultiPetCoordinator.__new__(MultiPetCoordinator)
        stub_coord.is_focus_active = lambda: False
        stub_coord.ppong_win = _StubPetWin()
        stub_coord.fun_bridge = _StubBridge()

        MultiPetCoordinator._on_v25_outlook_story_event(stub_coord, mail_ev)
        MultiPetCoordinator._on_v25_outlook_story_event(stub_coord, meet_ev)
        assert len(coord_actions) == 2, f"Expected 2 coordinator 3D story actions, got {coord_actions}"
        assert coord_actions[0][0] == "Wave", f"Expected 'Wave' for mail_arrived, got {coord_actions[0]}"
        assert coord_actions[1][0] == "Jump", f"Expected 'Jump' for meeting_soon, got {coord_actions[1]}"
        assert coord_bubbles[0] != coord_bubbles[1] and "편지" in coord_bubbles[0] and "일정" in coord_bubbles[1], (
            f"Expected distinct mail/meeting bubbles, got {coord_bubbles}"
        )
        assert len(coord_squashes) == 2, f"Expected 2 squash triggers, got {coord_squashes}"

        controller.detach()
        return (
            f"focus_presets={FOCUS_PRESETS_MIN}, seeds={seeds_before}->{seeds_after}, "
            f"bonus_capsules={len(capsule_events)}, outlook_story=4-key_strict+Wave/Jump+legacy_fallback_OK"
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 9: REQ-07.1 Chat Hidden, REQ-07.2 Proactive Whisper, REQ-07.3 Offline Diary
# ===========================================================================
def check_9_chat_hidden_proactive_whisper_and_offline_diary() -> str:
    _ensure_qapp()
    from chat_window import FloatingChatWindow
    from pet_interactive_ai import (
        ProactiveWhisperEngine,
        classify_window_category_nfr01,
        generate_daily_diary_card,
    )
    from services.pet_memory import PetMemoryStore

    tmp_dir = _make_tmp_dir("check9")
    try:
        # --- Part A: REQ-07.1 Chat window default hidden ---
        assert getattr(FloatingChatWindow, "DEFAULT_VISIBLE", True) is False, (
            "FloatingChatWindow.DEFAULT_VISIBLE must be False"
        )
        chat_win = FloatingChatWindow(parent=None, data_dir=tmp_dir)
        try:
            assert not chat_win.isVisible(), "FloatingChatWindow must be hidden by default (not isVisible())"
            assert callable(getattr(chat_win, "focus_input", None)), "FloatingChatWindow.focus_input() missing"
        finally:
            chat_win.close()
            chat_win.deleteLater()

        # --- Part B: REQ-07.2 NFR-01 window category classification & ProactiveWhisperEngine ---
        allowed_cats = {"coding", "docs", "browser", "meeting"}
        raw_samples = [
            ("Visual Studio Code - secret_algo.py", "coding"),
            ("Quarterly_Confidential_Report.docx - Microsoft Word", "docs"),
            ("Google Chrome - Private Banking Portal", "browser"),
            ("Zoom Meeting - Executive Q4 Sync", "meeting"),
        ]
        for raw_title, expected_cat in raw_samples:
            cat = classify_window_category_nfr01(raw_title)
            assert cat in allowed_cats, f"Invalid window category {cat!r} for {raw_title!r}"
            assert cat == expected_cat, f"Expected {expected_cat!r} for {raw_title!r}, got {cat!r}"

        bus = GameEventBus()
        whisper_events: list[dict[str, Any]] = []
        diary_events: list[dict[str, Any]] = []
        bus.subscribe("v25.proactive_whisper", lambda p: whisper_events.append(dict(p)))
        bus.subscribe("v25.daily_diary_ready", lambda p: diary_events.append(dict(p)))

        engine = ProactiveWhisperEngine(balance_path=BALANCE_PATH, event_bus=bus)
        t0 = 1_700_050_000.0
        long_text = "이 메시지는 스물다섯 글자를 훨씬 초과하는 아주 긴 테스트 속삭임 문장입니다 확인하세요"
        secret_win_title = "VS Code - TOP_SECRET_CLIENT_KEY_777.py"

        ev1 = engine.maybe_whisper(
            raw_window_title=secret_win_title,
            now_ts=t0,
            custom_text=long_text,
            trigger_reason="idle_check",
        )
        assert isinstance(ev1, dict), f"Expected whisper dict, got {ev1!r}"
        assert len(ev1["text"]) <= 25 and len(ev1["text"]) >= 1, (
            f"Whisper text exceeded hard 25-char cap: len={len(ev1['text'])} ({ev1['text']!r})"
        )
        assert ev1["category"] in allowed_cats, f"Invalid whisper category: {ev1}"
        assert int(ev1["duration_ms"]) == 3000, f"Expected duration_ms=3000, got {ev1}"
        assert "TOP_SECRET_CLIENT_KEY_777" not in json.dumps(ev1, ensure_ascii=False), (
            f"Raw window title leaked into proactive whisper payload: {ev1}"
        )
        assert len(whisper_events) == 1

        # 600s cooldown enforcement
        ev_cd = engine.maybe_whisper(raw_window_title=secret_win_title, now_ts=t0 + 300.0)
        assert ev_cd is None, f"Cooldown (600s) failed to suppress whisper at +300s: {ev_cd}"

        # Fullscreen / focus_dnd / zen_mode / ghost_mode / work_safe 100% suppression even after cooldown
        for flag_name in ("fullscreen", "focus_dnd", "zen_mode", "ghost_mode", "work_safe"):
            suppressed = engine.maybe_whisper(
                raw_window_title=secret_win_title,
                now_ts=t0 + 700.0,
                **{flag_name: True},
            )
            assert suppressed is None, f"Proactive whisper was NOT suppressed under {flag_name}=True: {suppressed}"

        # After cooldown with all suppression flags False -> succeeds
        ev2 = engine.maybe_whisper(raw_window_title=secret_win_title, now_ts=t0 + 605.0)
        assert isinstance(ev2, dict) and len(ev2["text"]) <= 25, (
            f"Whisper failed to emit after 600s cooldown elapsed: {ev2}"
        )

        # --- Part C: REQ-07.3 100% offline 3-line Korean work diary fallback ---
        memory_store = PetMemoryStore(tmp_dir)
        sample_stats = {
            "keystrokes": 1420,
            "focus_minutes": 75,
            "cairn_stones": 4,
            "visitors": 2,
            "seeds_today": 58,
            "dominant_axis": "focus",
        }

        class _BrokenOfflineLLM:
            def chat(self, *args, **kwargs):
                raise RuntimeError("offline_network_disabled")

            def generate(self, *args, **kwargs):
                raise RuntimeError("offline_network_disabled")

        for label, client in (("none", None), ("offline_error", _BrokenOfflineLLM())):
            card = generate_daily_diary_card(
                sample_stats,
                llm_client=client,
                event_bus=bus,
                now_dt=datetime(2026, 4, 15, 18, 0, 0),
                memory_store=memory_store,
                balance_path=BALANCE_PATH,
            )
            assert isinstance(card, dict), f"Diary card ({label}) is not dict: {card!r}"
            lines = card.get("lines")
            assert isinstance(lines, list) and len(lines) == 3, (
                f"Diary card ({label}) must have exactly 3 lines, got {lines!r}"
            )
            for idx, line in enumerate(lines):
                assert isinstance(line, str) and len(line.strip()) > 0, f"Empty diary line[{idx}] ({label})"
                assert re.search(r"[\uac00-\ud7a3]", line), f"Diary line[{idx}] is not Korean ({label}): {line!r}"

        assert len(diary_events) >= 2, f"Expected v25.daily_diary_ready events, got {len(diary_events)}"

        # Confirm diary persisted in PetMemoryStore (pet_memory.json)
        reloaded_mem = PetMemoryStore(tmp_dir)
        persisted_diaries = getattr(reloaded_mem, "daily_diaries", [])
        assert len(persisted_diaries) >= 1, "Daily diary card did not persist in PetMemoryStore"

        return (
            f"chat_hidden=OK, whisper<=25ch(len={len(ev1['text'])}), "
            f"cd=600s+5_suppressions=100%, offline_3line_kr_diary=OK"
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 10: REQ-09.1 Custom Poster SHA-256 Cache & REQ-09.2 Visit Seed Codec
# ===========================================================================
def check_10_custom_poster_and_social_visit_seed() -> str:
    _ensure_qapp()
    import hashlib
    import zlib
    import base64
    from PyQt6.QtGui import QColor, QImage
    from services.social_snapshot import (
        VisitSeedError,
        build_snapshot_from_state,
        decode_visit_seed,
        encode_visit_seed,
        export_snapshot_png,
        import_visit_seed,
    )

    tmp_dir = _make_tmp_dir("check10")
    try:
        # --- Part A: REQ-09.1 Local PNG custom poster + SHA-256 hash cache + restart persistence ---
        posters_dir = tmp_dir / "posters"
        src_png = tmp_dir / "custom_poster_sample.png"
        img = QImage(32, 32, QImage.Format.Format_ARGB32)
        img.fill(QColor(80, 140, 220, 255))
        assert img.save(str(src_png), "PNG"), "Failed to generate sample PNG"
        png_bytes = src_png.read_bytes()
        expected_hash16 = hashlib.sha256(png_bytes).hexdigest()[:16]

        diorama_store = DioramaStateStore(tmp_dir)
        poster_url = diorama_store.apply_custom_poster(src_png, posters_dir=posters_dir)
        assert isinstance(poster_url, str) and poster_url.startswith("/assets/posters/"), (
            f"Poster URL must start with /assets/posters/: {poster_url!r}"
        )
        assert expected_hash16 in poster_url, (
            f"Poster URL missing SHA-256 hash prefix ({expected_hash16}): {poster_url!r}"
        )
        cached_files = list(posters_dir.glob("*.png"))
        assert len(cached_files) == 1 and expected_hash16 in cached_files[0].name, (
            f"Expected SHA-256 cached PNG in {posters_dir}, got {cached_files}"
        )
        assert diorama_store.get_poster_asset_url() == poster_url

        # Restart persistence check
        reloaded_diorama = DioramaStateStore(tmp_dir)
        assert reloaded_diorama.get_poster_asset_url() == poster_url, (
            f"Custom poster URL did not persist across restart: {reloaded_diorama.get_poster_asset_url()!r} != {poster_url!r}"
        )

        # Invalid file magic-bytes rejection
        bad_file = tmp_dir / "not_an_image.png"
        bad_file.write_bytes(b"THIS_IS_NOT_A_PNG_FILE_123456")
        try:
            diorama_store.apply_custom_poster(bad_file, posters_dir=posters_dir)
            raise AssertionError("apply_custom_poster accepted invalid non-PNG magic bytes!")
        except ValueError:
            pass

        # --- Part B: REQ-09.2 PNG snapshot export & Visit Seed round-trip + tamper/invalid rejection ---
        bus = GameEventBus()
        state = AmbientCompanionState(tmp_dir)
        world_store = PetWorldStateStore(tmp_dir, event_bus=bus, ambient_state=state)
        state.equipped_hat = "camping_cap"
        state.active_props = ["camp_lantern", "warm_teacup"]
        diorama_store.placed_items = ["mini_study_desk"]

        snap_out = tmp_dir / "desk_snapshot.png"
        exported_path = export_snapshot_png(state, snap_out)
        assert Path(exported_path).exists() and Path(exported_path).stat().st_size > 32
        assert Path(exported_path).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), (
            "Exported snapshot is not a valid PNG"
        )

        payload = build_snapshot_from_state(
            state,
            diorama_store=diorama_store,
            world_store=world_store,
            active_synergies=["camping_set"],
            nickname="나오마오",
        )
        seed = encode_visit_seed(payload)
        assert re.fullmatch(r"v25\.[A-Za-z0-9_-]+\.[0-9a-f]{8}", seed), (
            f"Visit seed does not match v25.<b64url>.<sha256_8> format: {seed!r}"
        )
        assert len(seed.encode("ascii")) <= 2048, f"Visit seed exceeds 2048 B: {len(seed.encode('ascii'))}"

        decoded = decode_visit_seed(seed)
        assert decoded["v"] == "v25"
        assert decoded["nickname"] == payload["nickname"]
        assert decoded["hat_id"] == payload["hat_id"]
        assert decoded["props"] == payload["props"]
        assert decoded["dioramas"] == payload["dioramas"]
        assert decoded["visitor_file"] == payload["visitor_file"]
        assert decoded["active_synergies"] == payload["active_synergies"]

        # Import visit seed -> spawns guest pet via js_bridge & emits v25.rare_visitor_spawned
        spawn_events: list[dict[str, Any]] = []
        bus.subscribe("v25.rare_visitor_spawned", lambda p: spawn_events.append(dict(p)))
        bridge_calls: list[dict[str, Any]] = []

        class _MockBridge:
            def spawn_guest_pet(self, guest_payload: dict[str, Any]) -> None:
                bridge_calls.append(dict(guest_payload))

        imp = import_visit_seed(seed, state=state, event_bus=bus, js_bridge=_MockBridge())
        assert isinstance(imp, dict) and len(bridge_calls) == 1, f"spawn_guest_pet not invoked: {bridge_calls}"
        assert len(spawn_events) == 1 and spawn_events[0].get("source") == "offline_visit_seed", (
            f"v25.rare_visitor_spawned not emitted on visit seed import: {spawn_events}"
        )

        # Rejection 1: Tampered checksum
        last_ch = seed[-1]
        tampered_seed = seed[:-1] + ("0" if last_ch != "0" else "1")
        try:
            decode_visit_seed(tampered_seed)
            raise AssertionError("decode_visit_seed accepted tampered checksum!")
        except (VisitSeedError, ValueError):
            pass

        # Rejection 2: Bad version prefix
        parts = seed.split(".")
        bad_ver_body = f"v24.{parts[1]}"
        bad_ver_chk = hashlib.sha256(bad_ver_body.encode("ascii")).hexdigest()[:8]
        try:
            decode_visit_seed(f"{bad_ver_body}.{bad_ver_chk}")
            raise AssertionError("decode_visit_seed accepted bad version prefix v24!")
        except (VisitSeedError, ValueError):
            pass

        # Rejection 3: Oversize (> 2048 B)
        oversize_body = "v25." + ("A" * 2100)
        oversize_chk = hashlib.sha256(oversize_body.encode("ascii")).hexdigest()[:8]
        try:
            decode_visit_seed(f"{oversize_body}.{oversize_chk}")
            raise AssertionError("decode_visit_seed accepted oversize > 2048 B seed!")
        except (VisitSeedError, ValueError):
            pass

        # Rejection 4: Unknown catalog ID (both encode & decode)
        bad_payload = dict(payload)
        bad_payload["hat_id"] = "nonexistent_fake_hat_999"
        try:
            encode_visit_seed(bad_payload)
            raise AssertionError("encode_visit_seed accepted unknown catalog ID!")
        except (VisitSeedError, ValueError):
            pass

        raw_bad = json.dumps(bad_payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
        b64_bad = base64.urlsafe_b64encode(zlib.compress(raw_bad, level=9)).decode("ascii").rstrip("=")
        bad_id_body = f"v25.{b64_bad}"
        bad_id_chk = hashlib.sha256(bad_id_body.encode("ascii")).hexdigest()[:8]
        try:
            decode_visit_seed(f"{bad_id_body}.{bad_id_chk}")
            raise AssertionError("decode_visit_seed accepted unknown catalog ID!")
        except (VisitSeedError, ValueError):
            pass

        return (
            f"poster_sha256_persist=OK, snapshot_png={Path(exported_path).stat().st_size}B, "
            f"seed={len(seed)}B_roundtrip+4_rejections=OK"
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# Check 11: NFR-01 Privacy & NFR-02 Zero External HTTP/HTTPS URLs Across v25
# ===========================================================================
def check_11_nfr01_privacy_and_nfr02_zero_external_urls() -> str:
    # --- Part A: NFR-01 Static scan (zero key-char / window-body collection in v25 modules) ---
    nfr01_strict_files = [
        APP_DIR / "core" / "fun_loop_v25.py",
        APP_DIR / "outlook_hud.py",
        APP_DIR / "alarm_service.py",
        APP_DIR / "services" / "social_snapshot.py",
    ]
    forbidden_win32_apis = ("ToUnicode", "ToAscii", "MapVirtualKey", "GetKeyNameText")
    for fpath in nfr01_strict_files:
        assert fpath.exists(), f"Missing v25 file for NFR-01 audit: {fpath}"
        src_text = fpath.read_text(encoding="utf-8")
        for api in forbidden_win32_apis:
            assert api not in src_text, f"NFR-01 violation: {api} found in {fpath.name}"

    # Verify AnonymousInputCounter & GlobalTypingTracker have zero key-char APIs
    for cls in (AnonymousInputCounter, GlobalTypingTracker):
        cls_src = inspect.getsource(cls)
        for api in forbidden_win32_apis:
            assert api not in cls_src, f"NFR-01 violation: {api} found in {cls.__name__}"

    # Runtime NFR-01 check on all 3 privacy-sensitive v25 event payloads
    from outlook_hud import OutlookStoryDispatcher
    from pet_interactive_ai import ProactiveWhisperEngine

    bus = GameEventBus()
    captured: list[tuple[str, dict[str, Any]]] = []
    for topic in ("v25.input_pulse", "v25.outlook_story_event", "v25.proactive_whisper"):
        bus.subscribe(topic, lambda p, t=topic: captured.append((t, dict(p))))

    anon = AnonymousInputCounter(bucket_sec=1.0, event_bus=bus)
    anon.record_key(ts=1_700_060_000.0)
    anon.record_click(ts=1_700_060_000.2)
    anon.flush_bucket(now_ts=1_700_060_002.0, force=True)

    disp = OutlookStoryDispatcher(event_bus=bus, story_mode_enabled=True)
    disp.notify_mail_arrived([{"subject": "TOP_SECRET_SUBJ", "body": "TOP_SECRET_BODY", "sender": "x@y.z"}])

    w_eng = ProactiveWhisperEngine(balance_path=BALANCE_PATH, event_bus=bus)
    w_eng.maybe_whisper(raw_window_title="TOP_SECRET_WINDOW_TITLE.docx", now_ts=1_700_060_100.0)

    assert len(captured) == 3, f"Expected 3 runtime privacy events, got {len(captured)}"
    forbidden_runtime_keys = {"key", "char", "vk_code", "subject", "body", "sender", "window_title", "raw_title"}
    for topic, payload in captured:
        overlap = forbidden_runtime_keys & {str(k).lower() for k in payload.keys()}
        assert not overlap, f"NFR-01 forbidden keys {overlap} emitted on {topic}: {payload}"
        blob = json.dumps(payload, ensure_ascii=False)
        for secret in ("TOP_SECRET_SUBJ", "TOP_SECRET_BODY", "TOP_SECRET_WINDOW_TITLE"):
            assert secret not in blob, f"NFR-01 secret leaked on {topic}: {payload}"

    # --- Part B: NFR-02 Zero external HTTP/HTTPS CDN/API URLs across all v25 files ---
    v25_files = [
        APP_DIR / "assets" / "data" / "fun_balance_v25.json",
        APP_DIR / "assets" / "data" / "micro_events.json",
        APP_DIR / "assets" / "js" / "juice_audio_v25.js",
        APP_DIR / "core" / "fun_loop_v25.py",
        APP_DIR / "services" / "social_snapshot.py",
        APP_DIR / "gacha" / "functional.py",
        APP_DIR / "gacha" / "recycle.py",
        APP_DIR / "gacha" / "synergy.py",
        APP_DIR / "diorama_controller.py",
        APP_DIR / "outlook_hud.py",
        APP_DIR / "alarm_service.py",
        APP_DIR / "alarm_dialog.py",
        APP_DIR / "workday_cairn.py",
    ]
    url_re = re.compile(r"https?://[^\s\"'<>)\]`]+", re.IGNORECASE)
    allowed_loopback_re = re.compile(r"^https?://(127\.0\.0\.1|localhost)(:(\d+|\{[^}]*\}?))?(/|$)", re.IGNORECASE)

    external_hits: list[str] = []
    scanned_count = 0
    for fpath in v25_files:
        assert fpath.exists(), f"Missing v25 file for NFR-02 scan: {fpath}"
        scanned_count += 1
        content = fpath.read_text(encoding="utf-8")
        for match in url_re.finditer(content):
            url = match.group(0)
            if not allowed_loopback_re.match(url):
                external_hits.append(f"{fpath.relative_to(APP_DIR)}: {url}")

    assert not external_hits, f"NFR-02 external HTTP/HTTPS URLs found in v25 files: {external_hits}"
    return f"NFR-01=ZERO_LEAKAGE(static+runtime), NFR-02=0_external_URLs({scanned_count}_files_scanned)"


# ===========================================================================
# Check 12: E2E UI Clicks (QTest) & Atomic JSON Persistence Smoke
# ===========================================================================
def check_12_e2e_ui_clicks_and_atomic_saves() -> str:
    app = _ensure_qapp()
    from unittest.mock import patch
    from PyQt6.QtCore import QObject, QRect, Qt, pyqtSignal
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QWidget
    import alarm_dialog
    from alarm_dialog import Visual3DAlarmDialog
    from alarm_service import AlarmManager
    from diorama_controller import DioramaStateStore
    from services.pet_memory import PetMemoryStore
    from ui.ambient_hub_drawer import AmbientSanctuaryDrawer
    from ui.overlays import CompactFunHudOverlay
    from workday_cairn import WorkdayCairnState

    class _StubWebSettings:
        def setAttribute(self, *_args) -> None:
            return None

    class _StubWebPage(QObject):
        loadFinished = pyqtSignal(bool)

        def __init__(self, *_args, **_kwargs) -> None:
            super().__init__(None)

        def setBackgroundColor(self, *_args) -> None:
            return None

        def settings(self) -> _StubWebSettings:
            return _StubWebSettings()

        def runJavaScript(self, *_args) -> None:
            return None

    class _StubWebView(QWidget):
        def __init__(self, parent=None) -> None:
            super().__init__(parent)
            self._page = None

        def setPage(self, page) -> None:
            self._page = page

        def page(self):
            return self._page

        def setUrl(self, _url) -> None:
            return None

    tmp_dir = _make_tmp_dir("check12")
    try:
        state = AmbientCompanionState(tmp_dir)
        # 1. AmbientSanctuaryDrawer: show_beside_pet + QTest clicks on 4 tabs + open_bag_tab + Esc close
        drawer = AmbientSanctuaryDrawer(state)
        try:
            drawer.show_beside_pet(QRect(1200, 400, 440, 560))
            app.processEvents()
            assert drawer.isVisible(), "AmbientSanctuaryDrawer.show_beside_pet() did not show drawer"
            assert len(drawer._tab_btns) == 4, f"Expected 4 top-level tab buttons, got {len(drawer._tab_btns)}"
            for idx, btn in enumerate(drawer._tab_btns):
                QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
                app.processEvents()
                assert drawer._stack.currentIndex() == idx, f"Tab click {idx} failed"
            drawer.open_bag_tab(QRect(1200, 400, 440, 560))
            app.processEvents()
            assert drawer.isVisible() and drawer._stack.currentIndex() == 1, "open_bag_tab did not open tab 1"
            QTest.keyClick(drawer, Qt.Key.Key_Escape)
            app.processEvents()
            assert not drawer.isVisible(), "Escape key did not close AmbientSanctuaryDrawer"
        finally:
            drawer.close()
            drawer.deleteLater()

        # 2. CompactFunHudOverlay: QTest mute click -> setAudioConfig JS bridge call
        js_calls: list[str] = []
        hud = CompactFunHudOverlay(run_js=lambda code: js_calls.append(str(code)))
        try:
            hud.show()
            app.processEvents()
            assert hud._muted is False
            QTest.mouseClick(hud.mute_btn, Qt.MouseButton.LeftButton)
            app.processEvents()
            assert hud._muted is True, "CompactFunHudOverlay mute click did not toggle _muted"
            assert any("setAudioConfig" in c for c in js_calls), f"Missing setAudioConfig JS call: {js_calls}"
        finally:
            hud.close()
            hud.deleteLater()

        # 3. Visual3DAlarmDialog + AlarmManager: QTest click on btn_focus_25 starts focus session
        am = AlarmManager()
        with (
            patch.object(alarm_dialog, "QWebEngineView", _StubWebView),
            patch.object(alarm_dialog, "AlarmWebEnginePage", _StubWebPage),
        ):
            dlg = Visual3DAlarmDialog(asset_server_port=18765, label="E2E 테스트", alarm_manager=am)
            dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
            try:
                QTest.mouseClick(dlg.btn_focus_25, Qt.MouseButton.LeftButton)
                app.processEvents()
                fstate = am.get_focus_session_state()
                assert fstate.get("active") is True and int(fstate.get("preset_min", 0)) == 25, (
                    f"Focus 25m button click did not start focus session: {fstate}"
                )
                am.cancel_focus_session()
            finally:
                try:
                    dlg.web_view.setPage(None)
                except Exception:
                    pass
                dlg.close()
                dlg.deleteLater()
                am._check_timer.stop()

        # 4. Atomic save smoke across all 5 JSON stores (valid JSON, zero leftover .tmp files)
        ws = PetWorldStateStore(tmp_dir, ambient_state=state)
        ds = DioramaStateStore(tmp_dir)
        cs = WorkdayCairnState(tmp_dir)
        ms = PetMemoryStore(tmp_dir)
        state.save()
        ws.save()
        ds.save()
        cs.save()
        ms.save()

        expected_files = [
            state.save_path,
            ws.save_path,
            ds.save_path,
            cs.save_path,
            ms.path,
        ]
        for fp in expected_files:
            assert fp.exists(), f"Missing persisted JSON file: {fp}"
            parsed = json.loads(fp.read_text(encoding="utf-8"))
            assert isinstance(parsed, dict), f"Invalid JSON root in {fp}"
        leftover_tmps = list(tmp_dir.glob("*.tmp"))
        assert not leftover_tmps, f"Leftover .tmp files found after atomic save: {leftover_tmps}"

        return f"e2e_ui_clicks=3_widgets_OK, atomic_saves={len(expected_files)}_stores_0_tmp"
    finally:
        app.processEvents()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    checks = [
        ("Check 1: Anonymous Input Privacy & Overhead (<0.5ms)", check_1_anonymous_input_privacy_and_overhead),
        ("Check 2: Core Loop Chain -> Bonus Capsule", check_2_core_loop_chain_to_bonus_capsule),
        ("Check 3: Duplicate Recycle -> All 5 Functional Upgrades", check_3_recycle_and_five_functional_upgrades),
        ("Check 4: 6 Synergies + 6+ Rare Visitors Codex Persistence", check_4_six_synergies_and_rare_visitors_codex),
        ("Check 5: Zero-Demand 72h Absence + >=24h Rest Gift", check_5_zero_demand_absence_and_rest_gift),
        ("Check 6: 7d & 30d Evolution Across All 4 Axes", check_6_evolution_7d_30d_four_axes_persistence),
        ("Check 7: Balance JSON mtime Hot-Reload & Corrupt Fallback", check_7_balance_json_hot_reload_and_fallback),
        ("Check 8: Focus Session (25m/50m) & Outlook Story Event", check_8_focus_session_and_outlook_story),
        ("Check 9: Chat Hidden, Proactive Whisper & Offline Diary", check_9_chat_hidden_proactive_whisper_and_offline_diary),
        ("Check 10: Custom Poster SHA-256 Cache & Visit Seed Codec", check_10_custom_poster_and_social_visit_seed),
        ("Check 11: NFR-01 Privacy & NFR-02 Zero External URLs", check_11_nfr01_privacy_and_nfr02_zero_external_urls),
        ("Check 12: E2E UI Clicks & Atomic JSON Saves", check_12_e2e_ui_clicks_and_atomic_saves),
    ]

    passed = 0
    failed = 0
    for label, fn in checks:
        try:
            detail = fn()
            print(f"[PASS] {label} -- {detail}")
            passed += 1
        except Exception as exc:
            print(f"[FAIL] {label} -- {type(exc).__name__}: {exc}")
            failed += 1

    print(f"\nSummary: {passed}/{len(checks)} checks passed, {failed} failed.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
