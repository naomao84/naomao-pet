"""Automated Verification for v17 Zero-Friction Ambient Minipet Core Loop MVP."""

from __future__ import annotations

import ctypes
import importlib
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWidgets import QApplication

import main as app_main
from core.state import VISITOR_GLB_CATALOG, AmbientCompanionState
from expedition_engine import EXPEDITION_ZONES, MAX_DAILY_EXPEDITIONS, ExpeditionEngine
from game_event_bus import ENERGY_PER_CAIRN_STONE, GameEventBus, PetWorldStateStore


def _pump(ms: int) -> None:
    app = QApplication.instance()
    deadline = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < deadline:
        app.processEvents()
        time.sleep(0.015)


def _eval_js(pet, js_expr: str, timeout_ms: int = 4500):
    box = {"done": False, "val": None}
    loop = QEventLoop()

    def _cb(res) -> None:
        box["val"] = res
        box["done"] = True
        loop.quit()

    QTimer.singleShot(timeout_ms, loop.quit)
    pet.web_view.page().runJavaScript(js_expr, _cb)
    if not box["done"]:
        loop.exec()
    return box["val"]


def main() -> int:
    os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
    app = QApplication(sys.argv)
    app_dir = Path(app_main.APP_DIR)

    # ------------------------------------------------------------------
    # Check 1: Legacy Isolation, py_compile, Core Imports & Zero 404/JS Errors
    # ------------------------------------------------------------------
    legacy_dir = app_dir / "_legacy_archive"
    assert legacy_dir.is_dir(), "_legacy_archive/ directory must exist"
    archived_expected = [
        legacy_dir / "world_rpg_defense.js",
        legacy_dir / "office_defense_enemies.js",
        legacy_dir / "office_defense_towers.js",
        legacy_dir / "rpg_world_hub.py",
        legacy_dir / "assets" / "enemies",
        legacy_dir / "assets" / "weapons",
    ]
    for p in archived_expected:
        assert p.exists(), f"Archived legacy item missing: {p}"

    removed_from_root = [
        app_dir / "world_rpg_defense.js",
        app_dir / "office_defense_enemies.js",
        app_dir / "office_defense_towers.js",
        app_dir / "rpg_world_hub.py",
        app_dir / "assets" / "enemies",
        app_dir / "assets" / "weapons",
    ]
    for p in removed_from_root:
        assert not p.exists(), f"Legacy target still in active root: {p}"

    # All 14 visitor GLBs remain intact
    for v in VISITOR_GLB_CATALOG:
        assert (app_dir / "assets" / "models" / v["file"]).is_file(), f"Missing visitor model: {v['file']}"

    # Syntax check all active Python modules
    py_files: list[Path] = []
    for sub in (".", "core", "ambient", "services", "ui"):
        base = app_dir / sub
        if base.is_dir():
            py_files.extend(p for p in base.glob("*.py") if p.is_file())
    assert len(py_files) >= 15, f"Unexpectedly few Python files found: {len(py_files)}"
    for pyf in py_files:
        py_compile.compile(str(pyf), doraise=True)

    # Core module imports
    for mod_name in (
        "main",
        "game_event_bus",
        "expedition_engine",
        "workday_cairn",
        "radial_menu",
        "chat_window",
        "alarm_service",
        "alarm_dialog",
        "alarm_manager_dialog",
        "outlook_service",
        "outlook_hud",
        "pet_interactive_ai",
    ):
        importlib.import_module(mod_name)

    main_size = (app_dir / "main.py").stat().st_size
    assert main_size < 250_000, f"main.py size {main_size} >= 250000 bytes"

    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v17_core_"))
    os.environ.setdefault("MINIPET_SKIP_STARTUP_REG", "1")
    os.environ.setdefault("MINIPET_DISABLE_LIVE_OUTLOOK_COM", "1")
    os.environ.setdefault("MINIPET_WEB_PROFILE_DIR", str(tmp_dir / "chromium"))
    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()

    # Verify HTTP 200 (zero 404s) for core offline assets served locally
    base_url = f"http://127.0.0.1:{asset_server.port}"
    for rel_url in (
        "/index.html",
        "/solo_play.js",
        "/vendor/three/three.module.js",
        "/assets/fonts/PretendardVariable.woff2",
        "/assets/models/Fox.glb",
    ):
        with urllib.request.urlopen(base_url + rel_url, timeout=3.0) as resp:
            _ = resp.read()
            assert resp.status == 200, f"Non-200 status for {rel_url}: {resp.status}"

    shared_state = AmbientCompanionState(tmp_dir)
    shared_chat = app_main.FloatingChatWindow(data_dir=tmp_dir)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_state, chat_window=shared_chat)
    ppong._prefs.save = lambda *_a, **_kw: None
    tree._prefs.save = lambda *_a, **_kw: None
    ppong._prefs.zen_mode = False
    tree._prefs.zen_mode = False

    js_errors: list[str] = []
    orig_console = ppong._web_page.javaScriptConsoleMessage

    def _capture_console(level, message: str, line_id: int, source_id: str) -> None:
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            js_errors.append(f"{source_id}:{line_id}: {message}")
        orig_console(level, message, line_id, source_id)

    ppong._web_page.javaScriptConsoleMessage = _capture_console
    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    ppong.show()
    tree.show()

    passed = False
    try:
        wait_start = time.perf_counter()
        while (time.perf_counter() - wait_start) < 24.0:
            app.processEvents()
            if ppong._character_ready and tree._character_ready:
                break
            time.sleep(0.03)
        assert ppong._character_ready and tree._character_ready, "WebGL characters did not become ready"
        _pump(300)
        assert not js_errors, f"WebGL JS console errors detected: {js_errors}"

        # Verify 1-click radial menu expedition pill & popup
        ppong.radial_menu.open_around_pet()
        _pump(180)
        assert ppong.radial_menu._exp_pill_rect.width() > 50, "Radial menu expedition pill not rendered"
        ppong.radial_menu.close_all()
        ppong.open_expedition_popup()
        _pump(120)
        assert coord._expedition_popup.isVisible(), "Expedition popup failed to open"
        coord._expedition_popup.hide()

        print(f"[Check 1 PASS] Legacy archived, {len(py_files)} py_compile OK, core imports OK, 0 JS/404 errors, main.py={main_size}B")

        # ------------------------------------------------------------------
        # Check 2: GameEventBus -> Focus Energy -> WorkdayCairn -> Settlement -> Expedition -> Persistence
        # ------------------------------------------------------------------
        store = coord.world_store
        bus = coord.event_bus
        cairn_mgr = coord.cairn_manager
        exp_eng = coord.expedition_engine

        stones_before = cairn_mgr.state.stones_placed
        energy_before = store.today_focus_energy
        shards_before = store.star_shards

        # Publish activity ticks (counts only; triggers >=2 stones at ENERGY_PER_CAIRN_STONE=30)
        bus.publish("activity.tick", {"keys": 45, "clicks": 15, "active_seconds": 10.0, "live_cpm": 120})
        bus.publish("activity.tick", {"keys": 20, "clicks": 10, "active_seconds": 6.0, "live_cpm": 110})

        assert store.today_focus_energy >= energy_before + 90, f"Focus energy not accumulated: {store.today_focus_energy}"
        assert cairn_mgr.state.stones_placed >= stones_before + 3, (
            f"Cairn stones not incremented from Focus Energy: {stones_before} -> {cairn_mgr.state.stones_placed}"
        )
        assert cairn_mgr.state.focus_energy_today == store.today_focus_energy

        # Daily manual settlement -> permanent cairn_history + Star Shards
        ok_settle, settle_rec = cairn_mgr.settle_today(mode="manual")
        assert ok_settle, f"Daily settlement failed: {settle_rec}"
        assert cairn_mgr.state.settled_today is True
        assert store.star_shards >= shards_before + 1
        assert shared_state.treasures["shiny_shard"] == store.star_shards
        assert len(store.cairn_history) == 1
        assert store.cairn_history[0]["stones_placed"] == cairn_mgr.state.stones_placed

        # Duplicate settlement same day blocked gracefully
        ok_dup, _ = cairn_mgr.settle_today(mode="manual")
        assert ok_dup is False

        # Expeditions: dispatch all 3 distinct zones with shortened duration, verify 4th blocked
        for idx, zid in enumerate(("misty_pantry", "ancient_archive", "clockout_forest"), start=1):
            ok_exp, act_rec = exp_eng.start_expedition(zid, duration_override_sec=0.12)
            assert ok_exp, f"Failed starting expedition {zid}: {act_rec}"
            assert exp_eng.is_active()
            _pump(260)
            exp_eng.check_completion()
            assert not exp_eng.is_active(), f"Expedition {zid} did not complete"
            assert exp_eng.daily_count() == idx

        ok_4th, _ = exp_eng.start_expedition("misty_pantry", duration_override_sec=0.1)
        assert ok_4th is False, "4th daily expedition must be rejected (max 3/day)"

        assert store.snacks_stash >= 1, "Pantry expedition did not grant snacks"
        assert store.blueprints >= 1, "Archive expedition did not grant blueprints"
        assert store.traits_xp.get("calm", 0) > 0, "Forest expedition did not grant trait XP"
        assert len(exp_eng.recent_logs()) == 3, f"Expected 3 expedition logs, got {len(exp_eng.recent_logs())}"

        # Verify pet_world_state.json persistence on reload and privacy safety (no raw keylog strings)
        raw_json_text = store.save_path.read_text(encoding="utf-8")
        raw_data = json.loads(raw_json_text)
        assert "keystrokes_text" not in raw_data and "vk_codes" not in raw_data
        reloaded = PetWorldStateStore(tmp_dir)
        assert reloaded.today_focus_energy == store.today_focus_energy
        assert reloaded.star_shards == store.star_shards
        assert reloaded.blueprints == store.blueprints
        assert reloaded.snacks_stash == store.snacks_stash
        assert len(reloaded.cairn_history) == 1
        assert len(reloaded.expedition["logs"]) == 3
        print("[Check 2 PASS] EventBus -> Focus Energy -> Cairn & Settlement -> 3x Expeditions -> pet_world_state.json persisted")

        # ------------------------------------------------------------------
        # Check 3: Zero-Punishment & 4h+ Return Gift
        # ------------------------------------------------------------------
        now_ts = time.time()
        reloaded.last_active_ts = now_ts - (6.0 * 3600.0)
        reloaded.last_return_gift_ts = 0.0
        pre_gold = reloaded.gold
        pre_shards = reloaded.star_shards
        pre_mood = reloaded.mood_score
        pre_streak = cairn_mgr.state.streak_days

        gift = reloaded.check_return_gift(now_ts=now_ts)
        assert gift is not None, "Expected Return Gift after 6h absence"
        assert reloaded.gold == pre_gold + 60
        assert reloaded.star_shards == pre_shards + 1
        assert reloaded.mood_score >= pre_mood, "Mood score must never decrease"
        assert cairn_mgr.state.streak_days == pre_streak, "Cairn streak must never decrease"

        # Calling immediately again must NOT double-grant
        gift2 = reloaded.check_return_gift(now_ts=now_ts + 60.0)
        assert gift2 is None, "Return Gift should be granted only once per >=4h absence"
        print("[Check 3 PASS] Zero-Punishment verified & 4h+ Return Gift granted exactly once")

        print("ALL V17 AMBIENT CORE VERIFICATION CHECKS PASSED!")
        passed = True
    finally:
        try:
            coord.stop()
            coord.cairn_manager.cleanup()
            coord._sports_ball_widget.close()
            shared_chat.cleanup()
            for w in (ppong, tree):
                if getattr(w, "tray_icon", None) is not None:
                    w.tray_icon.hide()
            if getattr(ppong, "_web_page", None) is not None:
                ppong._web_page.__dict__.pop("javaScriptConsoleMessage", None)
            ppong.close()
            tree.close()
        except Exception:
            pass
        asset_server.stop()
        shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            subprocess.run(
                [
                    "wmic",
                    "process",
                    "where",
                    f"ParentProcessId={os.getpid()} and Name='QtWebEngineProcess.exe'",
                    "delete",
                ],
                capture_output=True,
                timeout=3,
            )
        except Exception:
            pass

    if passed:
        sys.stdout.flush()
        sys.stderr.flush()
        if os.name == "nt":
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k32.TerminateProcess(k32.GetCurrentProcess(), 0)
        os._exit(0)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
