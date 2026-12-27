"""Automated Verification Suite for Minipet v24 Gacha & Reward System Upgrade.

Covers all Phase A-D acceptance gates from docs/gacha-upgrade/MASTER-IMPLEMENTATION-PLAN.md:
  1. Monte-Carlo 100,000-pull simulation (E[N_Leg] ~= 36.08, P_eff ~= 2.77%),
     10-pull Rare+ >= 1 invariant (100%), dual pity reset rules, 50/50 pickup carryover,
     and Starter 20-pull cap & archive (Epic 85% / Legendary 15%).
  2. Economy & Core Loop: 8h weekday target band, AFK 24h cap (<=15G/h, <=160G, zero penalty),
     focus milestones carryover, expedition 3rd-pull ticket pity, cairn & utility caps, privacy check.
  3. Rewards & Recycle: 52-item gacha pool (+18 new), 3 Shiny variants, duplicate star_shards
     refund (+1/+2/+4/+10/+25 & ★5 1.5x overflow), craft_mileage (100 -> +1 std ticket),
     duplication_tokens synthesis (5:1/4:1/4:1/3:1 + all-owned fallback), 1-5★ awakening caps (+25%),
     atomic direct-buy shop (5/10/20/45/100 shards).
  4. Collection Meta & Functional Unlocks: 78-item unified codex (silhouettes + hints + idempotent
     25/50/75/100% milestones + personality +4), 6 set synergies (max 2 active), 10 3D motions,
     4 AI speech packs, rare_memories (cap 8 FIFO) & chat recall, QoL hard caps (-35% exp / +35%p stone
     / -30% micro-event), and JSON schema_version=2 non-destructive migration.
  5. 5-tier non-intrusive suppression (Ghost > Fullscreen > Meeting > Zen > Work-Safe),
     DeferredGachaNoticeQueue (max 10 -> 1-line summary), and ambient/coordinator.py min_x
     crash regression test across all minigame modes + degenerate geometry.
  6. UI, SFX, 3D WebView, Performance & Packaging:
     - 5-tier double-coded tokens & WCAG contrast >= 4.5:1
     - Offline SFX pack (7 valid WAVs, total < 65KB)
     - GachaMachineModal (WindowDoesNotAcceptFocus, 10-pull skip <= 150ms, quiet 0-timer/0-SFX,
       50 repeated pulls Python heap delta <= 1.0 MB, clean timer stop on close)
     - AmbientSanctuaryDrawer 78-item codex grid & v18-v22 attribute preservation
     - JS syntax (`node --check`) & 18 new IDs / 3 Shiny / 10 motions / 24-slot pool checks
     - Live 3D WebView: 50 repeated gacha reveals (0 geometry/texture leaks, JS heap delta <= 1.0 MB),
       spin CPU delta < +5.0%, 0/15 FPS restore <= 100ms
     - main.py < 250,000 B & Minipet.spec includes gacha/ + assets/sfx
"""

from __future__ import annotations

import ast
import ctypes
from ctypes import wintypes
import gc
import json
import math
import os
import py_compile
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tracemalloc
import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from PyQt6.QtCore import QEventLoop, QRect, Qt, QTimer
from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401 - must import before QApplication
from PyQt6.QtWidgets import QApplication

# Configure isolated temp WebEngine profile BEFORE importing main
_TMP_ROOT = Path(tempfile.mkdtemp(prefix="minipet_v24_verify_"))
os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ["MINIPET_DISABLE_LIVE_OUTLOOK_COM"] = "1"
os.environ["MINIPET_WEB_PROFILE_DIR"] = str(_TMP_ROOT / "chromium")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --enable-gpu-rasterization --disable-extensions")

APP_DIR = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Pure Win32 ctypes CPU sampler (Python + QtWebEngine child tree)
# ---------------------------------------------------------------------------
_TH32CS_SNAPPROCESS = 0x00000002
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


_k32 = ctypes.windll.kernel32
_k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
_k32.Process32FirstW.restype = wintypes.BOOL
_k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
_k32.Process32NextW.restype = wintypes.BOOL
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.CloseHandle.restype = wintypes.BOOL
_k32.GetProcessTimes.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(_FILETIME),
    ctypes.POINTER(_FILETIME),
    ctypes.POINTER(_FILETIME),
    ctypes.POINTER(_FILETIME),
]
_k32.GetProcessTimes.restype = wintypes.BOOL


def _ft_sec(ft: _FILETIME) -> float:
    return ((ft.dwHighDateTime << 32) | ft.dwLowDateTime) * 1e-7


def _tree_pids(root_pid: int) -> set[int]:
    snap = _k32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if snap in (0, -1, wintypes.HANDLE(-1).value):
        return {root_pid}
    children: dict[int, list[int]] = {}
    try:
        pe = _PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok = _k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            children.setdefault(int(pe.th32ParentProcessID), []).append(int(pe.th32ProcessID))
            ok = _k32.Process32NextW(snap, ctypes.byref(pe))
    finally:
        _k32.CloseHandle(snap)
    res = {root_pid}
    stack = [root_pid]
    while stack:
        cur = stack.pop()
        for ch in children.get(cur, ()):
            if ch not in res:
                res.add(ch)
                stack.append(ch)
    return res


def _tree_cpu_seconds(root_pid: int) -> float:
    total = 0.0
    for pid in _tree_pids(root_pid):
        h = _k32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            continue
        try:
            c, e, k, u = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
            if _k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
                total += _ft_sec(k) + _ft_sec(u)
        finally:
            _k32.CloseHandle(h)
    return total


def _pump(ms: int) -> None:
    app = QApplication.instance()
    deadline = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < deadline:
        if app is not None:
            app.processEvents()
        time.sleep(0.012)


def _mk_dir(name: str) -> Path:
    d = _TMP_ROOT / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _eval_js(page: Any, expr: str, timeout_ms: int = 5000) -> Any:
    box: dict[str, Any] = {"done": False, "val": None}
    loop = QEventLoop()

    def _cb(v: Any) -> None:
        box["val"] = v
        box["done"] = True
        try:
            if loop.isRunning():
                loop.quit()
        except RuntimeError:
            pass

    QTimer.singleShot(timeout_ms, loop.quit)
    page.runJavaScript(expr, _cb)
    if not box["done"]:
        loop.exec()
    return box["val"]


# ---------------------------------------------------------------------------
# Check 1: Monte-Carlo 100,000-pull, Dual Pity, 50/50 Carryover, Starter Cap
# ---------------------------------------------------------------------------
def check_1_gacha_mechanics_and_monte_carlo() -> None:
    from core.state import AmbientCompanionState
    from gacha.engine import BANNERS, GachaEngine, simulate_pulls
    from gacha.pity import (
        CRAFT_MILEAGE_THRESHOLD,
        RARITY_ORDER,
        RARITY_RANK,
        STANDARD_BASE_RATES,
        STANDARD_EPIC_PITY,
        STANDARD_LEG_PITY,
        STARTER_BASE_RATES,
        STARTER_MAX_PULLS,
        DualPityState,
        add_craft_mileage,
        advance_pity,
        analytical_expectation,
        compute_tier_probabilities,
    )

    assert abs(sum(STANDARD_BASE_RATES.values()) - 1.0) < 1e-9
    assert abs(sum(STARTER_BASE_RATES.values()) - 1.0) < 1e-9

    # Analytical Legendary expectation: E[N_Leg] ~= 36.0795, P_eff ~= 2.7717%
    ana_e, ana_p = analytical_expectation(STANDARD_LEG_PITY)
    assert abs(ana_e - 36.08) < 0.05, f"Unexpected analytical E[N_Leg]: {ana_e}"
    assert abs(ana_p - 0.027717) < 0.0005, f"Unexpected analytical P_eff: {ana_p}"

    # 100,000-pull Monte-Carlo simulation
    mc = simulate_pulls("standard", total_pulls=100_000, seed=42, ten_pull_mode=False)
    mc_e = mc["expected_pulls_per_leg"]
    mc_p = mc["eff_leg_rate"]
    assert abs(mc_p - ana_p) <= 0.0012, f"MC P_eff {mc_p:.5f} deviated from {ana_p:.5f}"
    assert 34.8 <= mc_e <= 37.5, f"MC E[N_Leg] out of expected band: {mc_e:.2f}"
    assert mc["max_pity_leg_seen"] <= 59, f"Hard Legendary pity breached: {mc['max_pity_leg_seen']}"
    assert mc["max_pity_epic_seen"] <= 14, f"Hard Epic pity breached: {mc['max_pity_epic_seen']}"

    # 10-pull Rare+ >= 1 invariant (100% over 2,000 10-pulls = 20,000 pulls)
    mc10 = simulate_pulls("standard", total_pulls=20_000, seed=1337, ten_pull_mode=True)
    assert mc10["ten_pull_rare_plus_failures"] == 0, f"10-pull Rare+ invariant violated: {mc10}"

    # Pity reset rules & decoupling from craft_mileage
    p = DualPityState(pity_epic=5, pity_leg=20, pickup_guaranteed=False)
    advance_pity(p, "Common", banner_id="standard")
    assert (p.pity_epic, p.pity_leg) == (6, 21)
    advance_pity(p, "Rare", banner_id="standard")
    assert (p.pity_epic, p.pity_leg) == (7, 22)
    advance_pity(p, "Epic", banner_id="standard")
    assert p.pity_epic == 0 and p.pity_leg == 23, f"Epic must reset pity_epic only: {p}"
    advance_pity(p, "Legendary", banner_id="standard")
    assert p.pity_epic == 0 and p.pity_leg == 0, f"Legendary must reset both pity counters: {p}"

    # Decoupled craft_mileage (100 -> +1 standard_ticket)
    rem, bonus = add_craft_mileage(98, 5)
    assert rem == 3 and bonus == 1 and CRAFT_MILEAGE_THRESHOLD == 100

    # Pickup 50/50 carryover across rotation IDs & Epic does NOT consume Legendary guarantee
    p_pick = DualPityState(pity_epic=0, pity_leg=59, pickup_guaranteed=False)
    advance_pity(p_pick, "Legendary", banner_id="pickup_hat", won_featured=False)
    assert p_pick.pickup_guaranteed is True
    # Epic pull should not clear Legendary pickup_guaranteed
    advance_pity(p_pick, "Epic", banner_id="pickup_diorama", won_featured=True)
    assert p_pick.pickup_guaranteed is True
    # Next Legendary guaranteed featured -> clears pickup_guaranteed
    advance_pity(p_pick, "Legendary", banner_id="pickup_diorama", won_featured=True)
    assert p_pick.pickup_guaranteed is False

    # Live GachaEngine tests: costs, 10-pull Rare+ guarantee, pickup 50/50 carryover, starter 20-pull cap & archive
    tmp_d = _TMP_ROOT / "mc_engine"
    tmp_d.mkdir(parents=True, exist_ok=True)
    st = AmbientCompanionState(tmp_d)
    st.gold = 100
    st.gacha_tickets = {"standard": 0, "pickup": 0, "starter": 0}
    eng = GachaEngine(st, rng=random.Random(2026))

    # Insufficient funds blocked atomically
    bad = eng.pull("standard", count=1)
    assert not bad.ok and st.gold == 100

    # Standard 1-pull = 150G, 10-pull = 1,350G or 9 tickets
    st.gold = 2000
    b1 = eng.pull("standard", count=1, use_ticket=False)
    assert b1.ok and b1.gold_spent == 150 and st.gold == 1850
    b10 = eng.pull("standard", count=10, use_ticket=False)
    assert b10.ok and b10.gold_spent == 1350 and st.gold == 500
    assert any(RARITY_RANK[r.rarity] >= RARITY_RANK["Rare"] for r in b10.results)
    st.gacha_tickets["standard"] = 9
    b10t = eng.pull("standard", count=10, use_ticket=True)
    assert b10t.ok and b10t.tickets_spent == 9 and st.gacha_tickets["standard"] == 0
    assert any(RARITY_RANK[r.rarity] >= RARITY_RANK["Rare"] for r in b10t.results)

    # Pickup 50/50 carryover live across pickup_hat -> pickup_diorama
    st.pity_states["pickup"] = {"pity_epic": 0, "pity_leg": 59, "pickup_guaranteed": True, "epic_pickup_guaranteed": False}
    st.gold = 1500
    b_pick = eng.pull("pickup_diorama", count=1, use_ticket=False)
    assert b_pick.ok and b_pick.results[0].rarity == "Legendary"
    assert b_pick.results[0].is_featured is True
    assert st.pity_states["pickup"]["pickup_guaranteed"] is False

    # Starter banner: 120G / 1,080G, 20-pull cap & archive, 20th pull Epic 85% / Leg 15%
    st_s = AmbientCompanionState(_mk_dir("starter_test"))
    st_s.gold = 3000
    st_s.gacha_tickets = {"standard": 0, "pickup": 0, "starter": 0}
    eng_s = GachaEngine(st_s, rng=random.Random(77))
    r_s10a = eng_s.pull("starter", count=10, use_ticket=False)
    assert r_s10a.ok and r_s10a.gold_spent == 1080 and st_s.starter_pulls_used == 10
    assert not st_s.starter_archived
    assert any(RARITY_RANK[x.rarity] >= RARITY_RANK["Epic"] for x in r_s10a.results), "Starter Epic+ hard@10 failed"
    r_s10b = eng_s.pull("starter", count=10, use_ticket=False)
    assert r_s10b.ok and r_s10b.gold_spent == 1080 and st_s.starter_pulls_used == STARTER_MAX_PULLS
    assert st_s.starter_archived is True and r_s10b.starter_archived is True
    r_s21 = eng_s.pull("starter", count=1, use_ticket=False)
    assert not r_s21.ok and st_s.starter_pulls_used == 20

    # Verify Starter 20th pull hard-pity probabilities (Epic 85% / Leg 15%)
    probs_s20 = compute_tier_probabilities("starter", DualPityState(pity_epic=9, pity_leg=19))
    assert abs(probs_s20["Epic"] - 0.85) < 1e-6 and abs(probs_s20["Legendary"] - 0.15) < 1e-6

    print(
        f"[Check 1 PASS] 100k MC E[N_Leg]={mc_e:.2f} (P_eff={mc_p*100:.2f}%, ana={ana_p*100:.2f}%), "
        f"10-pull Rare+ 100% (0/2000 fail), DualPity/50-50/Starter20 OK"
    )


# ---------------------------------------------------------------------------
# Check 2: Economy (8h weekday, AFK 24h cap, focus/expedition/cairn/utility)
# ---------------------------------------------------------------------------
def check_2_economy_and_core_loop() -> None:
    from core.state import AmbientCompanionState
    from gacha.economy import (
        AFK_MAX_ENERGY,
        AFK_MAX_GOLD,
        DAILY_ACTIVITY_GOLD_CAP,
        DAILY_ACTIVITY_TICKET_CAP,
        DAILY_UTILITY_GOLD_CAP,
        CoreLoopRewardBridge,
        compute_afk_reward,
        sanitize_activity_payload,
    )
    from game_event_bus import GameEventBus, PetWorldStateStore

    # Privacy check: sanitize_activity_payload strips keycodes / window titles
    san = sanitize_activity_payload({
        "keys": 50,
        "clicks": 10,
        "active_seconds": 30.0,
        "live_cpm": 120,
        "window_title": "SECRET_DOC.docx",
        "keystrokes_text": "hunter2",
    })
    assert set(san.keys()) == {"keys", "clicks", "active_seconds", "live_cpm"}

    # AFK 24h cap & <=15G/h & <=160G & zero punishment
    r0 = compute_afk_reward(0)
    r4 = compute_afk_reward(4 * 3600)
    r12 = compute_afk_reward(12 * 3600)
    r24 = compute_afk_reward(24 * 3600)
    r72 = compute_afk_reward(72 * 3600)
    assert r0["gold"] == 0 and r0["mood_floor"] >= 80
    assert r4["gold"] == 60 and r4["star_shards"] == 1
    assert r12["standard_tickets"] == 1
    assert r24["gold"] <= AFK_MAX_GOLD == 160 and r24["focus_energy"] <= AFK_MAX_ENERGY == 360
    assert r24["gold"] / 24.0 <= 15.0
    assert r72 == r24, f"72h AFK must clamp identically to 24h cap: {r72} vs {r24}"

    # Focus pause carryover & non-duplication + Expedition 3rd-run ticket pity + Cairn + Utility cap
    tmp_d = _TMP_ROOT / "econ_unit"
    tmp_d.mkdir(parents=True, exist_ok=True)
    st = AmbientCompanionState(tmp_d)
    st.gold = 0
    st.gacha_tickets = {"standard": 0, "pickup": 0, "starter": 0}
    ws = PetWorldStateStore(tmp_d)
    bus = GameEventBus()
    notifs: list[tuple[str, dict[str, Any]]] = []
    bridge = CoreLoopRewardBridge(
        st,
        world_store=ws,
        event_bus=bus,
        notification_callback=lambda m, p: notifs.append((m, p)),
        rng=random.Random(101),
    ).attach()

    # Focus 24m -> pause -> +1m triggers 25m milestone once
    f1 = bridge.record_focus_seconds(1440.0)
    assert f1["gold"] == 0 and not f1["milestones"]
    f2 = bridge.record_focus_seconds(60.0)
    assert "25m" in f2["milestones"] and f2["gold"] == 20 and f2["standard_tickets"] == 1
    f3 = bridge.record_focus_seconds(60.0)
    assert not f3["milestones"], "25m milestone must not duplicate"

    # Expedition 3 runs -> at least 1 standard ticket guaranteed (3rd-run pity)
    exp_tickets = 0
    for i in range(3):
        er = bridge.on_expedition_completed({"zone_id": "ancient_archive", "run": i + 1})
        exp_tickets += int(er.get("standard_tickets", 0))
    assert exp_tickets >= 1, f"Expedition 3rd-run ticket guarantee failed: {exp_tickets}"

    # Utility daily gold cap <= 80G
    util_gold = 0
    for _ in range(10):
        u1 = bridge.on_micro_event_resolved({"event_id": "test"})
        u2 = bridge.on_outlook_meeting_finished({"subject": "sync"})
        util_gold += int(u1.get("gold", 0)) + int(u2.get("gold", 0))
    assert util_gold <= DAILY_UTILITY_GOLD_CAP, f"Utility gold exceeded cap: {util_gold}"

    # Activity daily gold & ticket caps
    act_gold = 0
    act_ticks = 0
    for _ in range(300):
        ar = bridge.on_activity_tick({"keys": 30, "clicks": 10, "active_seconds": 60.0, "live_cpm": 150})
        act_gold += int(ar.get("gold", 0))
        act_ticks += int(ar.get("standard_tickets", 0))
    assert act_gold <= DAILY_ACTIVITY_GOLD_CAP
    assert act_ticks <= DAILY_ACTIVITY_TICKET_CAP

    # Ghost/Focus suppression: rewards still credit, notifications = 0
    notifs_before = len(notifs)
    bus.publish("ux.ghost_mode_changed", {"enabled": True})
    assert bridge.is_notification_suppressed() is True
    gold_before = st.gold
    bridge.on_cairn_daily_settled({"layers": 9, "stones": 90})
    assert st.gold > gold_before, "Rewards must still credit in Ghost mode"
    assert len(notifs) == notifs_before, "Notifications must be suppressed in Ghost mode"
    flushed = bridge.flush_suppressed_notifications()
    assert len(flushed) >= 1
    bus.publish("ux.ghost_mode_changed", {"enabled": False})
    bridge.detach()

    # 8h weekday simulation average over 14 days
    tot_gold = tot_std = tot_pick = tot_shards = 0
    days = 14
    for d in range(days):
        sd = AmbientCompanionState(_mk_dir(f"wk_{d}"))
        sd.gold = 0
        sd.gacha_tickets = {"standard": 0, "pickup": 0, "starter": 0}
        sd.treasures["shiny_shard"] = 0
        b = CoreLoopRewardBridge(sd, rng=random.Random(500 + d))
        # Morning parcel (~70G + 1 std + 1 shard baseline) + 8h activity + 120m focus + 3 expeditions + cairn Tier 2-3 + utilities
        for _ in range(240):
            b.on_activity_tick({"keys": 25, "clicks": 10, "active_seconds": 60.0, "live_cpm": 130})
        b.record_focus_seconds(7200.0)
        for _ in range(3):
            b.on_expedition_completed({"zone_id": "ancient_archive"})
        b.on_cairn_daily_settled({"layers": 9 if d % 2 == 0 else 5, "stones": 90 if d % 2 == 0 else 50})
        b.on_micro_event_resolved({"event_id": "m1"})
        b.on_micro_event_resolved({"event_id": "m2"})
        b.on_outlook_meeting_finished({"subject": "standup"})
        b.on_alarm_acknowledged({"label": "stretch"})
        b.on_cleaner_completed({"freed_mb": 120})
        tot_gold += sd.gold
        tot_std += sd.gacha_tickets["standard"]
        tot_pick += sd.gacha_tickets["pickup"]
        tot_shards += sd.star_shards

    avg_g = tot_gold / days
    avg_std = tot_std / days
    avg_pick = tot_pick / days
    avg_sh = tot_shards / days
    assert 380.0 <= avg_g <= 560.0, f"8h weekday avg gold out of range: {avg_g:.1f}"
    assert 1.8 <= avg_std <= 3.5, f"8h weekday avg std tickets out of range: {avg_std:.2f}"
    assert 0.3 <= avg_pick <= 1.5, f"8h weekday avg pickup tickets out of range: {avg_pick:.2f}"
    print(
        f"[Check 2 PASS] 8h Economy avg: {avg_g:.1f}G, std={avg_std:.2f}, pickup={avg_pick:.2f}, "
        f"shards={avg_sh:.1f}; AFK 24h cap={r24['gold']}G; Focus/Exp/Utility/Ghost OK"
    )


# ---------------------------------------------------------------------------
# Check 3: 52-Item Catalog, Shiny Variants, Recycle, Synthesis, Awakening, Shop
# ---------------------------------------------------------------------------
def check_3_catalog_and_recycle() -> None:
    from core.state import AmbientCompanionState
    from gacha.catalog import (
        DIORAMAS_V2,
        GACHA_CATALOG,
        HATS_V2,
        NEW_ITEM_IDS,
        PROPS_V2,
        SHINY_RATES,
        SHINY_VARIANT_IDS,
        STONES_V2,
        get_all_codex_items,
        get_pool_by_rarity,
        roll_shiny_variant,
    )
    from gacha.recycle import (
        AWAKENING_CAPS,
        DIRECT_EXCHANGE_COSTS,
        DUPLICATE_SHARD_REFUND,
        OVERFLOW_SHARD_REFUND,
        RecycleEngine,
    )

    assert len(HATS_V2) == 20, f"Expected 20 hats, got {len(HATS_V2)}"
    assert len(PROPS_V2) == 12, f"Expected 12 props, got {len(PROPS_V2)}"
    assert len(DIORAMAS_V2) == 12, f"Expected 12 dioramas, got {len(DIORAMAS_V2)}"
    assert len(STONES_V2) == 8, f"Expected 8 stones, got {len(STONES_V2)}"
    assert len(GACHA_CATALOG) == 52, f"Expected 52 gacha items, got {len(GACHA_CATALOG)}"
    assert len(NEW_ITEM_IDS) == 18, f"Expected 18 new items, got {len(NEW_ITEM_IDS)}"
    assert set(SHINY_VARIANT_IDS) == {"pastel_prism", "midnight_neon", "champagne_gold"}
    assert abs(SHINY_RATES["standard"] - 0.035) < 1e-6
    assert abs(SHINY_RATES["pickup"] - 0.050) < 1e-6
    assert len(get_all_codex_items()) == 78, f"Expected 78 codex items, got {len(get_all_codex_items())}"

    # Shiny variant rate check (5,000 rolls)
    rng = random.Random(99)
    hits_std = sum(1 for _ in range(5000) if roll_shiny_variant("standard", rng=rng) is not None)
    assert 0.022 <= hits_std / 5000.0 <= 0.050, f"Unexpected shiny rate: {hits_std/5000.0:.4f}"

    # Duplicate refund (+1/+2/+4/+10/+25), ★5 overflow (1.5x ceil), craft_mileage (100 -> +1 std ticket)
    st = AmbientCompanionState(_mk_dir("recycle_test"))
    st.treasures["shiny_shard"] = 0
    st.craft_mileage = 0
    st.gacha_tickets["standard"] = 0
    rec = RecycleEngine()

    expected_refund = {"Common": 1, "Uncommon": 2, "Rare": 4, "Epic": 10, "Legendary": 25}
    assert DUPLICATE_SHARD_REFUND == expected_refund
    for rar, exp_sh in expected_refund.items():
        sample = get_pool_by_rarity(rar)[0]
        uid = sample["uid"]
        before_sh = st.star_shards
        info = rec.process_duplicate(st, uid, rarity=rar)
        assert info["shard_gain"] == exp_sh, f"{rar} shard refund mismatch: {info}"
        assert st.star_shards == before_sh + exp_sh
        assert st.treasures["shiny_shard"] == st.star_shards

    # ★5 overflow (1.5x ceil: +2/+3/+6/+15/+38)
    leg_uid = get_pool_by_rarity("Legendary")[0]["uid"]
    st.awakened_stars[leg_uid] = 5
    ov = rec.process_duplicate(st, leg_uid, rarity="Legendary")
    assert ov["shard_gain"] == OVERFLOW_SHARD_REFUND["Legendary"] == 38

    # craft_mileage 100 -> +1 standard ticket
    st.craft_mileage = 97
    std_before = st.gacha_tickets["standard"]
    rec.process_duplicate(st, leg_uid, rarity="Legendary")  # +5 mileage -> 102 -> +1 ticket, rem 2
    assert st.gacha_tickets["standard"] == std_before + 1 and st.craft_mileage == 2

    # 1-5 star awakening passive cap (+25% Gold/XP, +15% Exp/Focus)
    for uid in GACHA_CATALOG:
        st.awakened_stars[uid] = 5
    bonuses = rec.get_awakening_bonuses(st)
    assert bonuses["gold_pct"] == AWAKENING_CAPS["gold_pct"] == 0.25
    assert bonuses["xp_pct"] == AWAKENING_CAPS["xp_pct"] == 0.25
    assert bonuses["expedition_pct"] == AWAKENING_CAPS["expedition_pct"] == 0.15
    assert bonuses["focus_energy_pct"] == AWAKENING_CAPS["focus_energy_pct"] == 0.15

    # Duplication tokens synthesis (5:1 / 4:1 / 4:1 / 3:1) + all-owned fallback
    st2 = AmbientCompanionState(_mk_dir("fusion_test"))
    st2.duplication_tokens = {"Common": 4, "Uncommon": 4, "Rare": 4, "Epic": 3, "Legendary": 0}
    ok_fail, _ = rec.fuse_duplicates(st2, "Common")
    assert not ok_fail and st2.duplication_tokens["Common"] == 4
    st2.duplication_tokens["Common"] = 5
    for frm, cost, to_rar in (("Common", 5, "Uncommon"), ("Uncommon", 4, "Rare"), ("Rare", 4, "Epic"), ("Epic", 3, "Legendary")):
        ok_f, res_f = rec.fuse_duplicates(st2, frm, rng=random.Random(12))
        assert ok_f and res_f["cost_tokens"] == cost and res_f["to_rarity"] == to_rar
        assert st2.duplication_tokens[frm] == 0
        assert res_f["fallback"] is False

    # All-owned Legendary fallback reward
    for it in get_pool_by_rarity("Legendary"):
        if it["kind"] == "hat":
            st2.unlock_hat(it["key"])
        elif it["kind"] == "prop":
            st2.unlock_prop(it["key"])
        elif it["kind"] == "diorama":
            st2.unlock_diorama(it["key"])
        elif it["kind"] == "stone":
            st2.unlock_rare_stone(it["key"])
    st2.duplication_tokens["Epic"] = 3
    sh_b = st2.star_shards
    pk_b = st2.gacha_tickets["pickup"]
    ok_fb, res_fb = rec.fuse_duplicates(st2, "Epic", rng=random.Random(12))
    assert ok_fb and res_fb["fallback"] is True
    assert st2.star_shards == sh_b + 50 and st2.gacha_tickets["pickup"] == pk_b + 2

    # Direct-buy shop (5/10/20/45/100 shards), atomic & rejects already owned
    assert DIRECT_EXCHANGE_COSTS == {"Common": 5, "Uncommon": 10, "Rare": 20, "Epic": 45, "Legendary": 100}
    st3 = AmbientCompanionState(_mk_dir("shop_test"))
    target = "hat:celestial_orrery"
    st3.treasures["shiny_shard"] = 99
    ok_low, _ = rec.direct_exchange(st3, target)
    assert not ok_low and st3.star_shards == 99
    st3.treasures["shiny_shard"] = 100
    ok_buy, _ = rec.direct_exchange(st3, target)
    assert ok_buy and st3.star_shards == 0 and "celestial_orrery" in st3.unlocked_hats
    st3.treasures["shiny_shard"] = 200
    ok_dup, _ = rec.direct_exchange(st3, target)
    assert not ok_dup and st3.star_shards == 200

    print("[Check 3 PASS] 52-item catalog (+18 new), 3 Shiny, refund/overflow/mileage, 5:1~3:1 fusion, ★5 +25% cap, direct-buy shop OK")


# ---------------------------------------------------------------------------
# Check 4: Codex 78, 6 Set Synergies (max 2), Functional/AI, Schema v2 Migration
# ---------------------------------------------------------------------------
def check_4_codex_synergy_functional_and_migration() -> None:
    from core.state import AmbientCompanionState
    from expedition_engine import ExpeditionEngine
    from gacha.catalog import DIORAMAS_V2, HATS_V2, PROPS_V2, STONES_V2
    from gacha.codex import CODEX_MILESTONES, CollectionCodexService
    from gacha.functional import (
        AI_SPEECH_PACK_IDS,
        MAX_RARE_MEMORIES,
        QOL_PASSIVE_CAPS,
        UNLOCKABLE_MOTION_IDS,
        apply_expedition_duration_cap,
        apply_micro_event_delay_cap,
        apply_rare_stone_prob_cap,
        build_gacha_celebration,
        compute_qol_passives,
        evaluate_unlocked_motions,
        evaluate_unlocked_speech_packs,
    )
    from gacha.synergy import MAX_ACTIVE_SYNERGIES, SET_SYNERGY_CATALOG, evaluate_active_synergies
    from game_event_bus import GameEventBus, PetWorldStateStore
    from micro_event_director import MicroEventDirector
    from pet_interactive_ai import PetContextualDialogueEngine
    from services.pet_memory import PetMemoryStore

    # 78-item unified codex: silhouettes + hints + idempotent 25/50/75/100% milestones
    codex = CollectionCodexService()
    assert codex.total_count == 78
    st = AmbientCompanionState(_mk_dir("codex_test"))
    ws = PetWorldStateStore(_mk_dir("codex_test"))
    entries = codex.build_codex_entries(st, world_store=ws)
    assert len(entries) == 78
    locked = [e for e in entries if e["locked"]]
    assert len(locked) > 50 and all(e["display_name"] == "???" and bool(e["hint"]) for e in locked)

    # Unlock all 78 items and claim 25/50/75/100% milestones once
    for k in HATS_V2:
        st.unlock_hat(k)
    for k in PROPS_V2:
        st.unlock_prop(k)
    for k in DIORAMAS_V2:
        st.unlock_diorama(k)
    for k in STONES_V2:
        st.unlock_rare_stone(k)
    from core.state import FISH_CATALOG, VISITOR_GLB_CATALOG
    for k in FISH_CATALOG:
        st.fish_codex[k] = 1
    for v in VISITOR_GLB_CATALOG:
        st.visitor_codex[v["file"]] = 1

    summ = codex.get_summary(st, world_store=ws)
    assert summ["unlocked"] == 78 and summ["total"] == 78 and summ["pct"] == 100.0
    claimed1 = codex.claim_available_milestones(st, world_store=ws)
    assert [m["tier"] for m in claimed1] == [m["tier"] for m in CODEX_MILESTONES] == [25, 50, 75, 100]
    claimed2 = codex.claim_available_milestones(st, world_store=ws)
    assert claimed2 == [], f"Milestones must be idempotent: {claimed2}"

    # 6 set synergies & max 2 active simultaneously
    assert len(SET_SYNERGY_CATALOG) == 6 and MAX_ACTIVE_SYNERGIES == 2
    assert evaluate_active_synergies("camping_cap", active_props=()) == []
    assert evaluate_active_synergies("none", active_props=("camp_lantern",)) == []
    act1 = evaluate_active_synergies("camping_cap", active_props=("camp_lantern",))
    assert len(act1) == 1 and act1[0]["id"] == "camping_set" and act1[0]["motion"] and act1[0]["speech"]
    # Even if 4 hats + all props/dioramas match, strictly cap at 2 active synergies
    act_many = evaluate_active_synergies(
        "camping_cap",
        active_props=("camp_lantern", "star_telescope", "warm_teacup", "mini_bonsai", "music_box"),
        placed_dioramas=("mini_study_desk", "espresso_station", "golden_fountain"),
        equipped_hats=("camping_cap", "astronaut_visor", "wizard_hat", "chef_toque", "golden_crown"),
    )
    assert len(act_many) == 2, f"Active synergies must be capped at 2, got {len(act_many)}"

    # Functional unlocks: 10 motions, 4 AI speech packs, QoL caps
    assert len(UNLOCKABLE_MOTION_IDS) == 10
    assert len(AI_SPEECH_PACK_IDS) == 4
    st.total_pulls = 100
    motions = evaluate_unlocked_motions(st, world_store=ws)
    packs = evaluate_unlocked_speech_packs(st, world_store=ws, unlocked_motions=motions)
    assert len(motions) == 10 and len(packs) == 4
    qol = compute_qol_passives(st, world_store=ws, unlocked_motions=motions)
    assert qol["expedition_speed_pct"] <= QOL_PASSIVE_CAPS["expedition_speed_pct"] == 0.35
    assert qol["rare_stone_boost_pct"] <= QOL_PASSIVE_CAPS["rare_stone_boost_pct"] == 0.35
    assert qol["micro_event_freq_pct"] <= QOL_PASSIVE_CAPS["micro_event_freq_pct"] == 0.30
    assert abs(apply_expedition_duration_cap(900.0, 0.90) - 585.0) < 1e-6
    assert abs(apply_rare_stone_prob_cap(0.45, 0.90) - 0.80) < 1e-6
    assert abs(apply_micro_event_delay_cap(7200.0, 0.90) - 5040.0) < 1e-6
    assert apply_micro_event_delay_cap(4000.0, 0.50) >= 3600.0

    # Live hooks in ExpeditionEngine & MicroEventDirector
    old_fast_exp = os.environ.pop("MINIPET_FAST_EXPEDITION_SEC", None)
    old_fast_me = os.environ.pop("MINIPET_FAST_MICRO_EVENT_SEC", None)
    try:
        bus = GameEventBus()
        ws._ambient_state = st
        mock_ppong = SimpleNamespace(
            rpg_state=st,
            _always_on_top=True,
            _live_cpm=0,
            _is_focus_active=False,
            isVisible=lambda: False,
        )
        exp_eng = ExpeditionEngine(ws, bus, ppong_win=mock_ppong)
        ok_exp, exp_res = exp_eng.start_expedition("misty_pantry")
        assert ok_exp and 580.0 <= float(exp_res["duration_sec"]) <= 590.0, f"Expedition -35% cap failed: {exp_res}"
        exp_eng._tick_timer.stop()

        me_dir = MicroEventDirector(ws, bus, ppong_win=mock_ppong)
        delay_ms = me_dir._roll_spawn_delay_ms()
        assert 5_040_000 <= delay_ms <= 7_560_000, f"MicroEvent -30% cap delay out of band: {delay_ms}"
        me_dir._spawn_timer.stop()
        me_dir._defer_timer.stop()
        me_dir.beacon.close()
        me_dir.dialog.close()
    finally:
        if old_fast_exp is not None:
            os.environ["MINIPET_FAST_EXPEDITION_SEC"] = old_fast_exp
        if old_fast_me is not None:
            os.environ["MINIPET_FAST_MICRO_EVENT_SEC"] = old_fast_me

    # AI rare_memories (cap 8 FIFO), non-destructive PetMemoryStore load & chat recall
    mem_dir = _TMP_ROOT / "mem_test"
    mem_dir.mkdir(parents=True, exist_ok=True)
    (mem_dir / "pet_memory.json").write_text(
        json.dumps({"nickname": "지민", "favorite_item": "말차라떼", "notes": [{"date": "2026-01-01", "kind": "memo", "summary": "기존메모"}]}, ensure_ascii=False),
        encoding="utf-8",
    )
    mem = PetMemoryStore(mem_dir)
    assert mem.nickname == "지민" and mem.favorite_item == "말차라떼" and any(n.get("summary") == "기존메모" for n in mem.notes)
    for i in range(10):
        mem.observe_gacha_pull("Legendary", f"전설아이템{i}", True, pity_count=40 + i)
    assert len(mem.rare_memories) == MAX_RARE_MEMORIES == 8
    assert mem.rare_memories[-1]["item"] == "전설아이템9"
    assert mem.rare_memories[0]["item"] == "전설아이템2"
    assert "전설아이템9" in mem.build_prompt_context()

    ai = PetContextualDialogueEngine()
    assert build_gacha_celebration("Common", "새싹", is_new=False) is None
    leg_cel = build_gacha_celebration("Legendary", "천체 오러리 왕관", is_new=True, nickname="지민")
    assert isinstance(leg_cel, dict) and int(leg_cel.get("duration_ms", 0)) >= 6000
    dummy_pet = SimpleNamespace(
        char_id="ppong",
        char_display_name="퐁퐁이",
        rpg_state=st,
        world_store=ws,
        memory_store=mem,
        _is_focus_active=False,
    )
    reply = ai.generate_smart_chat_reply(dummy_pet, "오늘 가챠 운세 어때?")
    assert "전설아이템9" in reply.get("text", ""), f"AI chat did not recall rare_memory: {reply}"

    # JSON schema_version=2 non-destructive migration
    mig_dir = _TMP_ROOT / "mig_test"
    mig_dir.mkdir(parents=True, exist_ok=True)
    legacy_payload = {
        "gold": 777,
        "pity_counter": 18,
        "capsules_available": 3,
        "unlocked_hats": ["none", "leaf_sprout", "wizard_hat"],
        "unlocked_props": ["potted_plant", "camp_lantern"],
        "treasures": {"shiny_shard": 11, "mystery_box": 4},
        "zen_mode": False,
    }
    (mig_dir / "pet_ambient_save.json").write_text(json.dumps(legacy_payload), encoding="utf-8")
    mig = AmbientCompanionState(mig_dir)
    assert mig.schema_version == 2
    assert mig.gold == 777
    assert mig.pity_states["standard"]["pity_leg"] == 18
    assert mig.gacha_tickets["standard"] == 3 and mig.capsules_available == 3
    assert mig.star_shards == 11 and mig.treasures["shiny_shard"] == 11 and mig.treasures["mystery_box"] == 4
    assert "wizard_hat" in mig.unlocked_hats and "camp_lantern" in mig.unlocked_props
    mig.awakened_stars["hat:wizard_hat"] = 3
    mig.shiny_variants["hat:wizard_hat"] = ["pastel_prism"]
    mig.save()
    mig2 = AmbientCompanionState(mig_dir)
    assert mig2.schema_version == 2 and mig2.awakened_stars.get("hat:wizard_hat") == 3
    assert mig2.shiny_variants.get("hat:wizard_hat") == ["pastel_prism"]

    print("[Check 4 PASS] 78-codex milestones, 6 synergies (cap 2), 10 motions/4 AI packs, rare_memories(8), QoL caps, schema_v2 migration OK")


# ---------------------------------------------------------------------------
# Check 5: 5-Tier Suppression Hierarchy & ambient/coordinator.py min_x Regression
# ---------------------------------------------------------------------------
def check_5_suppression_and_min_x_regression() -> None:
    from ambient.coordinator import MultiPetCoordinator
    from ambient.window_physics import (
        GACHA_SUPPRESSION_POLICIES,
        SUPPRESSION_TIER_ORDER,
        SUPPRESSION_TIER_RANK,
        DeferredGachaNoticeQueue,
        WindowPerchPhysicsController,
    )
    from core.state import AmbientCompanionState, PetState

    # 5-tier strict ordering: Ghost > Fullscreen > Meeting > Zen > Work-Safe > Normal
    assert SUPPRESSION_TIER_ORDER == ("ghost", "fullscreen", "meeting", "zen", "work_safe", "normal")
    ranks = [SUPPRESSION_TIER_RANK[t] for t in SUPPRESSION_TIER_ORDER]
    assert ranks == sorted(ranks, reverse=True) and len(set(ranks)) == 6

    for t in ("ghost", "fullscreen", "meeting", "zen", "work_safe"):
        pol = GACHA_SUPPRESSION_POLICIES[t]
        assert pol.suppress_auto_notice is True
        assert pol.allow_auto_popup is False
        assert pol.allow_3d_spin is False
        assert pol.allow_sfx is False
    for t in ("ghost", "fullscreen"):
        assert GACHA_SUPPRESSION_POLICIES[t].allow_manual_popup is False
        assert GACHA_SUPPRESSION_POLICIES[t].keep_zero_fps is True
    assert GACHA_SUPPRESSION_POLICIES["normal"].allow_auto_popup is True
    assert GACHA_SUPPRESSION_POLICIES["normal"].allow_3d_spin is True

    # Live precedence resolution on WindowPerchPhysicsController
    st = AmbientCompanionState(_mk_dir("supp_test"))
    mock_coord = SimpleNamespace(ghost_mode_active=False, _meeting_auto_focus_active=False)
    mock_pet = SimpleNamespace(
        coordinator=mock_coord,
        rpg_state=st,
        isVisible=lambda: True,
        web_view=None,
    )
    ctrl = WindowPerchPhysicsController(mock_pet, mock_pet, st)
    assert ctrl.get_gacha_suppression_tier() == "normal"
    st.work_safe_mode = True
    assert ctrl.get_gacha_suppression_tier() == "work_safe"
    st.zen_mode = True
    assert ctrl.get_gacha_suppression_tier() == "zen"
    mock_coord._meeting_auto_focus_active = True
    assert ctrl.get_gacha_suppression_tier() == "meeting"
    ctrl._fullscreen_hidden = True
    assert ctrl.get_gacha_suppression_tier() == "fullscreen"
    mock_coord.ghost_mode_active = True
    assert ctrl.get_gacha_suppression_tier() == "ghost"
    ctrl._poll_timer.stop()

    # DeferredGachaNoticeQueue: max 10 merged entries -> 1-line summary
    q = DeferredGachaNoticeQueue()
    for i in range(15):
        q.enqueue(f"notice {i}", kind=f"k_{i}", payload={"standard_ticket": 1, "gold": 10})
    assert len(q) <= 10 and q.total_events() == 15
    summary = q.flush_summary()
    assert summary and "\n" not in summary and "15" in summary or ("+15" in summary or "150G" in summary)
    assert len(q) == 0

    # Regression test for ambient/coordinator.py:879 NameError (`min_x` not defined in _on_physics_and_game_tick)
    class _StubBubble:
        def show_message(self, *_a: Any, **_kw: Any) -> None:
            pass

    class _StubBall:
        def move_ball(self, *_a: Any, **_kw: Any) -> None:
            pass
        def hide_ball(self) -> None:
            pass

    class _StubPet:
        WINDOW_W = 460
        def __init__(self, x: float, y: float, geom: Any = QRect(0, 0, 1920, 1080)) -> None:
            self._pos_x = x
            self._pos_y = y
            self._phys_vx = 0.0
            self._phys_vy = 0.0
            self._scale_factor = 1.0
            self._is_dragging = False
            self._character_ready = True
            self._state = PetState.IDLE
            self._roam_waypoints: list[Any] = []
            self._geom = geom
            self.char_display_name = "퐁퐁이"
            self.speech_bubble = _StubBubble()
        def isVisible(self) -> bool:
            return True
        def is_popup_menu_open(self) -> bool:
            return False
        def _current_screen_geometry(self) -> Any:
            return self._geom
        def _floor_y_for_screen(self, geom: Any) -> float:
            return float(geom.bottom() - 420) if geom is not None else 600.0
        def _update_window_pos(self) -> None:
            pass
        def _sync_movement_facing(self, *_a: Any, **_kw: Any) -> None:
            pass
        def trigger_3d_action(self, *_a: Any, **_kw: Any) -> None:
            pass
        def _generate_2d_desktop_waypoints(self, n: int) -> list[Any]:
            return [(200.0, 500.0)] * n

    coord = MultiPetCoordinator.__new__(MultiPetCoordinator)
    p_stub = _StubPet(300.0, 500.0)
    t_stub = _StubPet(700.0, 500.0)
    coord.ppong_win = p_stub
    coord.tree_win = t_stub
    coord._game_last_tick = time.perf_counter() - 0.016
    coord._game_mode = "sports"
    coord._sport_from_pet = p_stub
    coord._sport_to_pet = t_stub
    coord._sport_key = "soccer"
    coord._sport_t = 0.2
    coord._sport_spin = 0.0
    coord._sport_rally_count = 0
    coord._sport_target_rallies = 4
    coord._sports_ball_widget = _StubBall()
    coord._stop_minigame = lambda: setattr(coord, "_game_mode", "none")
    coord._face_each_other = lambda: None
    coord._check_physical_collision = lambda: None

    # Must NOT raise NameError: name 'min_x' is not defined
    coord._on_physics_and_game_tick()
    # Also test degenerate None screen geometry fallback
    p_stub._geom = None
    t_stub._geom = None
    coord._game_mode = "sports"
    coord._sport_t = 0.3
    min_x, max_x, min_y, max_y = coord._compute_pet_bounds(p_stub)
    assert max_x > min_x and max_y > min_y
    coord._on_physics_and_game_tick()

    print("[Check 5 PASS] 5-tier suppression (Ghost>Fullscreen>Meeting>Zen>Work-Safe), 10-cap queue, coordinator min_x regression OK")


# ---------------------------------------------------------------------------
# Check 6: UI Tokens, Offline SFX (<65KB), Modal Heap/Skip, JS Syntax & Spec
# ---------------------------------------------------------------------------
def check_6_ui_sfx_js_and_packaging() -> None:
    from core.state import AmbientCompanionState
    from gacha.catalog import NEW_ITEM_IDS, SHINY_VARIANT_IDS
    from gacha.engine import GachaEngine
    from gacha.functional import UNLOCKABLE_MOTION_IDS
    from gacha.sfx import MAX_PACK_BYTES, SFX_IDS, default_sfx_dir, generate_sfx_pack, total_pack_bytes
    from ui.ambient_hub_drawer import AmbientSanctuaryDrawer
    from ui.gacha_machine_modal import GachaMachineModal
    from ui.theme_tokens import RARITY_TOKENS, RARITY_TOKENS_V2, contrast_ratio

    # main.py size < 250,000 B
    main_size = (APP_DIR / "main.py").stat().st_size
    assert main_size < 250_000, f"main.py exceeded 250,000 B cap: {main_size} B"

    # py_compile all gacha/ and key UI/ambient modules
    py_targets = sorted((APP_DIR / "gacha").glob("*.py")) + [
        APP_DIR / "core" / "state.py",
        APP_DIR / "ambient" / "coordinator.py",
        APP_DIR / "ambient" / "window_physics.py",
        APP_DIR / "ui" / "gacha_machine_modal.py",
        APP_DIR / "ui" / "theme_tokens.py",
        APP_DIR / "ui" / "ambient_hub_drawer.py",
        APP_DIR / "pet_interactive_ai.py",
        APP_DIR / "services" / "pet_memory.py",
        APP_DIR / "expedition_engine.py",
        APP_DIR / "micro_event_director.py",
    ]
    for p in py_targets:
        py_compile.compile(str(p), doraise=True)

    # 5-tier double-coded tokens & WCAG contrast
    expected_tokens = {
        "Common": ("●", "#F8FAFC"),
        "Uncommon": ("◆", "#38BDF8"),
        "Rare": ("★", "#A78BFA"),
        "Epic": ("◈", "#F59E0B"),
        "Legendary": ("♛", "#FBBF24"),
    }
    for tier, (sym, hex_col) in expected_tokens.items():
        tok = RARITY_TOKENS_V2[tier]
        assert tier in RARITY_TOKENS
        assert tok["symbol"] == sym, f"{tier} symbol mismatch: {tok}"
        assert hex_col.upper() in str(tok.get("color", tok.get("border", ""))).upper() or hex_col.upper() in str(tok).upper()
        assert contrast_ratio(tok["pill_fg"], tok["pill_bg"]) >= 4.5, f"{tier} WCAG fail"

    # Offline SFX pack: 7 valid WAV files, total < 65KB
    sfx_dir = default_sfx_dir()
    if not sfx_dir.is_dir():
        generate_sfx_pack(sfx_dir)
    sfx_bytes = total_pack_bytes(sfx_dir)
    assert sfx_bytes > 0 and sfx_bytes < MAX_PACK_BYTES <= 65_536, f"assets/sfx total {sfx_bytes}B >= 65KB"
    for sid in SFX_IDS:
        wp = sfx_dir / f"{sid}.wav"
        assert wp.is_file(), f"Missing SFX WAV: {wp}"
        with wave.open(str(wp), "rb") as wf:
            assert wf.getnchannels() == 1 and wf.getnframes() > 0

    # GachaMachineModal: WindowDoesNotAcceptFocus, quiet mode 0-timer, 10-pull skip <= 150ms,
    # 50 repeated pulls Python heap delta <= 1.0 MB
    st = AmbientCompanionState(_mk_dir("modal_test"))
    st.gold = 200_000
    eng = GachaEngine(st, rng=random.Random(24))
    modal = GachaMachineModal()
    assert bool(modal.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus), "Modal must not steal focus"

    # Quiet mode -> 0ms / 0-timer
    b_q = eng.pull("standard", count=1, use_ticket=False)
    modal.play_pull_results(b_q.results, quiet_mode=True)
    assert modal.is_animating is False

    # 10-pull skip <= 150ms
    b10 = eng.pull("standard", count=10, use_ticket=False)
    modal.play_pull_results(b10.results, quiet_mode=False)
    t_skip = time.perf_counter()
    modal.skip_animation()
    skip_ms = (time.perf_counter() - t_skip) * 1000.0
    assert skip_ms <= 150.0 and modal.is_animating is False, f"10-pull skip too slow: {skip_ms:.2f}ms"

    # 50 repeated pulls Python heap delta <= 1.0 MB
    gc.collect()
    tracemalloc.start()
    snap_before = tracemalloc.take_snapshot()
    for _ in range(50):
        batch = eng.pull("standard", count=1, use_ticket=False)
        modal.play_pull_results(batch.results, quiet_mode=False)
        modal.skip_animation()
        modal.stop_sequence()
    gc.collect()
    snap_after = tracemalloc.take_snapshot()
    tracemalloc.stop()
    diff_bytes = sum(d.size_diff for d in snap_after.compare_to(snap_before, "lineno"))
    diff_mb = diff_bytes / (1024.0 * 1024.0)
    assert diff_mb <= 1.0, f"50-pull Python heap delta exceeded 1.0 MB: {diff_mb:.3f} MB"
    modal.close()
    assert modal.is_animating is False

    # AmbientSanctuaryDrawer 78-item codex grid + v18-v22 attribute preservation
    drawer = AmbientSanctuaryDrawer(st)
    drawer.refresh_ui()
    assert len(getattr(drawer, "_codex_cards", {})) == 78, "Drawer missing 78-item codex grid"
    for attr in ("_gacha_card", "_hat_btns", "_prop_btns", "_visitor_cards"):
        assert hasattr(drawer, attr), f"Drawer missing legacy attribute: {attr}"
    drawer.close()

    # JS syntax (`node --check`) & 18 new IDs / 3 Shiny / 10 motions / 24-slot pool checks
    node_exe = shutil.which("node")
    assert node_exe is not None, "node executable required for JS syntax check"
    js_texts: dict[str, str] = {}
    for jf in ("camp_props_manager.js", "diorama_manager.js", "solo_play.js"):
        jp = APP_DIR / jf
        js_texts[jf] = jp.read_text(encoding="utf-8")
        r = subprocess.run([node_exe, "--check", str(jp)], capture_output=True, text=True)
        assert r.returncode == 0, f"node --check failed for {jf}: {r.stderr}"

    index_txt = (APP_DIR / "index.html").read_text(encoding="utf-8")
    js_texts["index.html"] = index_txt
    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*importmap)[^>]*>(.*?)</script>", index_txt, re.S)
    assert inline_scripts, "No inline module script found in index.html"
    for idx_i, block in enumerate(inline_scripts):
        tmp_js = _TMP_ROOT / f"index_inline_{idx_i}.mjs"
        tmp_js.write_text(block, encoding="utf-8")
        r = subprocess.run([node_exe, "--check", str(tmp_js)], capture_output=True, text=True)
        assert r.returncode == 0, f"node --check failed for index.html inline block {idx_i}: {r.stderr}"

    combined_js = "\n".join(js_texts.values())
    for nid in NEW_ITEM_IDS:
        assert nid in combined_js, f"New 3D item ID missing from JS: {nid}"
    for sv in SHINY_VARIANT_IDS:
        assert sv in combined_js, f"Shiny variant ID missing from JS: {sv}"
    for mid in UNLOCKABLE_MOTION_IDS:
        assert mid in js_texts["solo_play.js"], f"Unlockable motion ID missing from solo_play.js: {mid}"
    assert "GACHA_VFX_POOL_SIZE" in index_txt and "24" in index_txt
    assert "triggerGachaReveal" in index_txt and "disposeGachaRevealResources" in index_txt

    # Minipet.spec AST parse & gacha/ + assets/sfx inclusion
    spec_txt = (APP_DIR / "Minipet.spec").read_text(encoding="utf-8")
    ast.parse(spec_txt)
    assert "gacha" in spec_txt and "assets/sfx" in spec_txt, "Minipet.spec must include gacha/ and assets/sfx"

    print(
        f"[Check 6 PASS] main.py={main_size}B (<250KB), SFX={sfx_bytes}B (<65KB, 7 WAVs), "
        f"50-pull PyHeap={diff_mb:.3f}MB (<=1MB), skip={skip_ms:.1f}ms, JS syntax/IDs/pool & Minipet.spec OK"
    )


# ---------------------------------------------------------------------------
# Check 7: Live 3D WebView — 50-Pull Leak/Pool, Spin CPU Delta < +5%, 0/15 FPS Restore <= 100ms
# ---------------------------------------------------------------------------
def check_7_live_3d_perf_and_restore(app: QApplication) -> None:
    import main as app_main
    from core.state import AmbientCompanionState

    live_dir = _TMP_ROOT / "live_3d"
    live_dir.mkdir(parents=True, exist_ok=True)
    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()
    shared_state = AmbientCompanionState(live_dir)
    shared_chat = app_main.FloatingChatWindow(data_dir=live_dir)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    ppong._prefs.save = lambda *_a, **_kw: None
    ppong.show()

    try:
        t0 = time.perf_counter()
        while (time.perf_counter() - t0) < 25.0:
            app.processEvents()
            if ppong._character_ready:
                break
            time.sleep(0.03)
        assert ppong._character_ready, "ppong 3D character did not become ready"
        _pump(500)

        page = ppong.web_view.page()

        # Verify 24-slot VFX pool & 50 repeated gacha reveals -> 0 geometry/texture leak
        diag0 = _eval_js(page, "window.getGachaVfxDiagnostics ? window.getGachaVfxDiagnostics() : null")
        assert isinstance(diag0, dict) and int(diag0.get("poolSize", 0)) == 24, f"Bad VFX pool diag: {diag0}"

        leak_res = _eval_js(
            page,
            """(() => {
                const mem0 = (performance && performance.memory) ? performance.memory.usedJSHeapSize : null;
                const d0 = window.getGachaVfxDiagnostics();
                const tiers = ['Common', 'Uncommon', 'Rare', 'Epic', 'Legendary'];
                for (let i = 0; i < 50; i++) {
                    window.triggerGachaReveal(tiers[i % tiers.length], { isNew: (i % 2 === 0), durationMs: 400 });
                    window.stopGachaReveal();
                }
                window.disposeGachaRevealResources();
                const d1 = window.getGachaVfxDiagnostics();
                const mem1 = (performance && performance.memory) ? performance.memory.usedJSHeapSize : null;
                return {
                    poolSize: d1.poolSize,
                    activeAfter: Boolean(d1.activeGachaSpin),
                    geoDelta: (d1.sharedGeometries ?? 0) - (d0.sharedGeometries ?? 0),
                    texDelta: (d1.sharedTextures ?? 0) - (d0.sharedTextures ?? 0),
                    heapDeltaMB: (mem0 !== null && mem1 !== null) ? (mem1 - mem0) / (1024 * 1024) : null,
                };
            })()""",
            timeout_ms=8000,
        )
        assert isinstance(leak_res, dict), f"50-pull JS leak check returned invalid result: {leak_res}"
        assert leak_res["poolSize"] == 24 and leak_res["activeAfter"] is False, f"Pool not cleaned: {leak_res}"
        assert leak_res["geoDelta"] <= 0 and leak_res["texDelta"] <= 0, f"WebGL leak over 50 pulls: {leak_res}"
        if leak_res["heapDeltaMB"] is not None:
            assert leak_res["heapDeltaMB"] <= 1.0, f"JS Heap delta > 1.0 MB over 50 pulls: {leak_res}"

        # Verify 0/15 FPS restore within <= 100ms after reveal ends
        restore_res = _eval_js(
            page,
            """(() => {
                window.triggerGachaReveal('Legendary', { isNew: true, durationMs: 1800 });
                const duringTier = window.getPerformanceDiagnostics ? window.getPerformanceDiagnostics() : null;
                const t0 = performance.now();
                window.disposeGachaRevealResources();
                const dtMs = performance.now() - t0;
                const afterAmbient = window.getPerformanceDiagnostics ? window.getPerformanceDiagnostics() : null;
                window.setRenderSuspended(true);
                const afterSusp = window.getPerformanceDiagnostics ? window.getPerformanceDiagnostics() : null;
                window.setRenderSuspended(false);
                return { dtMs, duringTier, afterAmbient, afterSusp };
            })()""",
        )
        assert isinstance(restore_res, dict) and restore_res["dtMs"] <= 100.0, f"Restore > 100ms: {restore_res}"
        if isinstance(restore_res.get("afterAmbient"), dict):
            assert int(restore_res["afterAmbient"].get("targetFps", 0)) <= 15, f"Did not restore <=15 FPS: {restore_res}"
        if isinstance(restore_res.get("afterSusp"), dict):
            assert int(restore_res["afterSusp"].get("targetFps", -1)) == 0, f"Did not restore 0 FPS: {restore_res}"

        # Measure Idle CPU vs Gacha Spin CPU delta (< +5.0% system-wide)
        ncpu = max(1, os.cpu_count() or 1)
        pid = os.getpid()
        _pump(600)
        c0 = _tree_cpu_seconds(pid)
        w0 = time.perf_counter()
        _pump(1800)
        c1 = _tree_cpu_seconds(pid)
        w1 = time.perf_counter()
        idle_cpu_pct = ((c1 - c0) / max(0.1, (w1 - w0)) / ncpu) * 100.0

        _eval_js(page, "window.triggerGachaReveal('Legendary', { isNew: true, durationMs: 2000 }); true;")
        c2 = _tree_cpu_seconds(pid)
        w2 = time.perf_counter()
        _pump(1800)
        c3 = _tree_cpu_seconds(pid)
        w3 = time.perf_counter()
        _eval_js(page, "window.disposeGachaRevealResources(); true;")
        spin_cpu_pct = ((c3 - c2) / max(0.1, (w3 - w2)) / ncpu) * 100.0
        cpu_delta = spin_cpu_pct - idle_cpu_pct
        assert cpu_delta < 5.0, f"Spin CPU delta {cpu_delta:+.2f}% >= +5.0% (idle={idle_cpu_pct:.2f}%, spin={spin_cpu_pct:.2f}%)"

        heap_str = f"{leak_res['heapDeltaMB']:.3f}MB" if leak_res["heapDeltaMB"] is not None else "N/A"
        print(
            f"[Check 7 PASS] Live 3D: 50-pull geo/tex delta={leak_res['geoDelta']}/{leak_res['texDelta']}, "
            f"JSHeap={heap_str}, restore={restore_res['dtMs']:.2f}ms (<=100ms), "
            f"CPU delta={cpu_delta:+.2f}% (<+5.0%, idle={idle_cpu_pct:.2f}%)"
        )
    finally:
        try:
            ppong.close()
        except Exception:
            pass
        try:
            shared_chat.close()
        except Exception:
            pass
        try:
            asset_server.stop()
        except Exception:
            pass
        _pump(150)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    try:
        check_1_gacha_mechanics_and_monte_carlo()
        check_2_economy_and_core_loop()
        check_3_catalog_and_recycle()
        check_4_codex_synergy_functional_and_migration()
        check_5_suppression_and_min_x_regression()
        check_6_ui_sfx_js_and_packaging()
        check_7_live_3d_perf_and_restore(app)
        print("ALL V24 GACHA UPGRADE VERIFICATION CHECKS PASSED!")
        return 0
    finally:
        shutil.rmtree(_TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
