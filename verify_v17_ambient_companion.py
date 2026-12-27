"""Automated Verification for v17 Ambient Desktop Companion Refactoring (REQ-01..REQ-10)."""

from __future__ import annotations

import datetime
import inspect
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QPoint, QTimer
from PyQt6.QtWidgets import QApplication, QWidget

import main as app_main
from core.state import VISITOR_GLB_CATALOG, AmbientCompanionState, PetState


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
    # Check 1: REQ-01 & REQ-02 (Defense removal, main.py < 250KB, packages)
    # ------------------------------------------------------------------
    deleted_targets = [
        app_dir / "world_rpg_defense.js",
        app_dir / "rpg_world_hub.py",
        app_dir / "office_defense_enemies.js",
        app_dir / "office_defense_towers.js",
        app_dir / "assets" / "enemies",
        app_dir / "assets" / "weapons",
    ]
    for p in deleted_targets:
        assert not p.exists(), f"Deleted target still exists: {p}"

    main_size = (app_dir / "main.py").stat().st_size
    assert main_size < 250_000, f"main.py size {main_size} >= 250000 bytes"

    for pkg in ("core", "ui", "services", "ambient"):
        assert (app_dir / pkg / "__init__.py").exists(), f"Missing package: {pkg}"

    for sym in (
        "LocalAssetServer",
        "AmbientCompanionState",
        "RPGWorldState",
        "FloatingChatWindow",
        "DesktopPetWindow",
        "MultiPetCoordinator",
        "PetState",
        "PetPreferences",
        "GlobalTypingTracker",
        "load_app_fonts",
        "APP_DIR",
        "BUNDLE_DIR",
        "DATA_DIR",
    ):
        assert hasattr(app_main, sym), f"Missing re-exported symbol on main: {sym}"

    assert not hasattr(PetState, "SKIRMISH"), "PetState.SKIRMISH must be removed"
    assert not hasattr(PetState, "WAVE_DEFENSE"), "PetState.WAVE_DEFENSE must be removed"
    print(f"[Check 1 PASS] Defense files purged; main.py={main_size}B (<250KB); modules & exports OK")

    # Isolated temporary data directory so live pet_config.json / save files stay untouched
    tmp_dir_obj = tempfile.TemporaryDirectory()
    tmp_dir = Path(tmp_dir_obj.name)

    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()

    shared_state = AmbientCompanionState(tmp_dir)
    shared_chat = app_main.FloatingChatWindow(data_dir=tmp_dir)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_state, chat_window=shared_chat)

    # Prevent tests from overwriting user's real pet_config*.json
    ppong._prefs.save = lambda *_a, **_kw: None
    tree._prefs.save = lambda *_a, **_kw: None
    ppong._prefs.avoid_typing_caret = True
    ppong._prefs.zen_mode = False
    ppong._prefs.auto_hide_fullscreen = True
    tree._prefs.zen_mode = False
    tree._prefs.auto_hide_fullscreen = True

    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)
    typing_tracker = app_main.GlobalTypingTracker(shared_state, [ppong, tree])
    typing_tracker.activity_flushed.connect(coord.ambient_bridge.on_activity_flushed)
    coord.perch_controller.set_typing_tracker(typing_tracker)

    ppong.show()
    tree.show()

    test_win = None
    try:
        # Wait for WebGL stage & character_ready
        wait_start = time.perf_counter()
        while (time.perf_counter() - wait_start) < 24.0:
            app.processEvents()
            if ppong._character_ready and tree._character_ready:
                break
            time.sleep(0.03)
        assert ppong._character_ready and tree._character_ready, "WebGL characters did not reach ready state"
        _pump(450)

        # ------------------------------------------------------------------
        # Check 2: REQ-08 (Low-power WebGL, 3-tier FPS, 0-FPS render suspend)
        # ------------------------------------------------------------------
        diag0 = _eval_js(ppong, "typeof window.getPerformanceDiagnostics === 'function' ? window.getPerformanceDiagnostics() : null")
        assert isinstance(diag0, dict), f"Diagnostics missing: {diag0}"
        assert diag0.get("powerPreference") == "low-power", f"Unexpected powerPreference: {diag0}"
        assert int(diag0.get("maxTextureDim", 9999)) <= 1024, f"maxTextureDim > 1024: {diag0}"
        assert diag0.get("powerTier") in {"ambient", "active", "sleep"}

        _eval_js(ppong, "window.setMicroToyActive && window.setMicroToyActive(true); true;")
        _pump(120)
        d_active = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_active.get("powerTier") == "active" and int(d_active.get("targetFps", 0)) >= 55, f"Active tier mismatch: {d_active}"

        _eval_js(ppong, "window.setMicroToyActive && window.setMicroToyActive(false); true;")
        _pump(120)
        d_amb = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_amb.get("powerTier") == "ambient" and 15 <= int(d_amb.get("targetFps", 0)) <= 30, f"Ambient tier mismatch: {d_amb}"

        ppong.set_render_suspended(True)
        _pump(150)
        d_susp = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_susp.get("renderSuspended") is True and int(d_susp.get("targetFps", -1)) == 0, f"Render suspend failed: {d_susp}"

        ppong.set_render_suspended(False)
        _pump(150)
        d_res = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_res.get("renderSuspended") is False and int(d_res.get("targetFps", 0)) > 0, f"Render resume failed: {d_res}"
        print(f"[Check 2 PASS] WebGL powerPreference=low-power, 3-tier FPS, 0-FPS suspend verified ({d_res})")

        # ------------------------------------------------------------------
        # Check 3: REQ-03 (Typing/Click rhythm -> Cairn + milestones + 0 penalty)
        # ------------------------------------------------------------------
        if hasattr(coord.cairn_manager, "_trip_timer"):
            coord.cairn_manager._trip_timer.start(120000)
        rem_before = coord.cairn_manager._trip_timer.remainingTime() if hasattr(coord.cairn_manager, "_trip_timer") else 0

        shared_state.record_activity(keystrokes=160, clicks=35, active_seconds=1500.0, live_cpm=210)
        coord.ambient_bridge.on_activity_flushed({"keys": 160, "clicks": 35, "live_cpm": 210})
        if rem_before > 45000:
            rem_after = coord.cairn_manager._trip_timer.remainingTime()
            assert rem_after < rem_before, f"Cairn trip timer not accelerated: {rem_before} -> {rem_after}"

        assert "25m" in shared_state.typing_stats["focus_milestones_claimed"]
        assert "crystal_quartz" in shared_state.unlocked_rare_stones
        assert "warm_teacup" in shared_state.unlocked_props
        assert "cozy_beret" in shared_state.unlocked_hats

        shared_state.record_activity(keystrokes=180, clicks=40, active_seconds=1500.0, live_cpm=230)
        shared_state.record_activity(keystrokes=260, clicks=60, active_seconds=4200.0, live_cpm=240)
        assert "50m" in shared_state.typing_stats["focus_milestones_claimed"]
        assert "120m" in shared_state.typing_stats["focus_milestones_claimed"]
        assert "moss_agate" in shared_state.unlocked_rare_stones
        assert "golden_pebble" in shared_state.unlocked_rare_stones

        # Zero negative penalty across skipped days (ensure_current_date AND WorkdayCairnState.load)
        cairn_st = coord.cairn_manager.state
        cairn_st.streak_days = 6
        cairn_st.last_completed_date = "2020-01-01"
        cairn_st.date = "2020-01-01"
        cairn_st.save()
        cairn_st.load()
        assert cairn_st.streak_days == 6, f"load() reset streak_days across skipped days: {cairn_st.streak_days}"
        cairn_st.date = "2020-01-01"
        cairn_st.ensure_current_date()
        shared_state.typing_stats["today_date"] = "2020-01-01"
        shared_state.ensure_today_counters()
        assert cairn_st.streak_days == 6, f"Negative penalty reset streak_days: {cairn_st.streak_days}"
        print("[Check 3 PASS] Typing rhythm, 25m/50m/120m milestones, rare unlocks, zero-penalty streak verified")

        # ------------------------------------------------------------------
        # Check 4: REQ-04 (Window perching, follow drag, minimize -> FALLING, caret avoid)
        # ------------------------------------------------------------------
        ppong.cancel_all_active_actions()
        test_win = QWidget()
        test_win.setGeometry(280, 260, 460, 280)
        test_win.show()
        _pump(180)

        perch_ok = coord.perch_controller.try_perch_on_active_window(ppong, manual=True, target_widget=test_win)
        assert perch_ok and ppong._state == PetState.PERCHING, f"Perch failed: ok={perch_ok}, state={ppong._state}"
        x_before_drag = ppong._pos_x
        test_win.move(380, 310)
        _pump(100)
        coord.perch_controller._update_perch_tracking()
        assert ppong._pos_x > x_before_drag + 40.0, f"Perch did not follow moved window: {x_before_drag} -> {ppong._pos_x}"

        test_win.showMinimized()
        _pump(100)
        coord.perch_controller._update_perch_tracking()
        assert ppong._state == PetState.FALLING, f"Minimized perched window did not transition to FALLING: {ppong._state}"

        ppong.cancel_all_active_actions()
        avail = ppong._current_available_geometry()
        ppong._pos_x = float(avail.left() + avail.width() * 0.5 - ppong.WINDOW_W * 0.5)
        ppong._pos_y = ppong._taskbar_floor_y(avail)
        ppong._update_window_pos()
        cx = int(round(ppong._pos_x + ppong.WINDOW_W * 0.5))
        cy = int(round(ppong._pos_y + 420.0))
        old_px = ppong._pos_x
        avoided = coord.perch_controller.avoid_typing_caret(QPoint(cx, cy))
        assert avoided and abs(ppong._pos_x - old_px) > 50.0, f"Caret avoidance failed: avoided={avoided}, {old_px}->{ppong._pos_x}"
        test_win.close()
        test_win = None
        print("[Check 4 PASS] Window PERCHING -> drag follow -> minimize FALLING & typing caret avoidance verified")

        # ------------------------------------------------------------------
        # Check 5: REQ-05 (idle_dig + 14 GLB Visitor Ecosystem + dispose)
        # ------------------------------------------------------------------
        assert len(VISITOR_GLB_CATALOG) == 14, f"Expected 14 visitors, got {len(VISITOR_GLB_CATALOG)}"
        for v in VISITOR_GLB_CATALOG:
            assert (app_dir / "assets" / "models" / v["file"]).exists(), f"Missing GLB: {v['file']}"

        dig = coord.visitor_manager.trigger_idle_dig(manual=True)
        assert shared_state.treasures[dig["key"]] >= 1
        _pump(300)
        ppong.cancel_all_active_actions()

        coord.visitor_manager.invite_visitor("Duck.glb", duration_sec=120.0)
        assert shared_state.visitor_codex.get("Duck.glb", {}).get("visits", 0) >= 1
        vis_wait_start = time.perf_counter()
        while (time.perf_counter() - vis_wait_start) < 6.0:
            _pump(250)
            dv = _eval_js(ppong, "window.getPerformanceDiagnostics()")
            if isinstance(dv, dict) and dv.get("visitorLoaded") == "Duck.glb":
                break

        coord.visitor_manager.dismiss_current_visitor()
        _pump(350)
        d_vis = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_vis.get("visitorLoaded") == "", f"Visitor not dismissed cleanly: {d_vis}"
        assert int(d_vis.get("disposedResourceCount", 0)) > 0, f"Visitor disposal count stayed 0: {d_vis}"
        print(f"[Check 5 PASS] 14 GLBs verified, idle_dig + Duck.glb visit + disposal count={d_vis.get('disposedResourceCount')}")

        # ------------------------------------------------------------------
        # Check 6: REQ-06 (Office Theater: Mail, 10m Meeting, DustBunny, Wit)
        # ------------------------------------------------------------------
        gold_before_mail = shared_state.gold
        coord.office_theater.on_urgent_mail("김팀장", "오후 스탠드업 회의 안건 공유")
        assert shared_state.gold > gold_before_mail and "rose_riverstone" in shared_state.unlocked_rare_stones
        _pump(200)
        ppong.cancel_all_active_actions()

        ppong.alarm_manager.upcoming_alarm_warning.emit("v17_test_alarm", "디자인 리뷰", 10)
        _pump(200)
        assert ppong._state == PetState.SOLO_PLAY or ppong.speech_bubble.isVisible()
        ppong.cancel_all_active_actions()

        reward = coord.office_theater.on_pc_cleaned(64.0, 42, show_bubble=True)
        assert reward >= 12 and coord.office_theater.dust_bunny.isVisible()
        chomped = coord.office_theater.chomp_dust_bunny_now()
        assert chomped == reward and not coord.office_theater.dust_bunny.isVisible()

        wit_lunch = coord.office_theater.generate_contextual_wit(datetime.datetime(2026, 12, 6, 12, 10))
        wit_close = coord.office_theater.generate_contextual_wit(datetime.datetime(2026, 12, 6, 16, 40))
        wit_night = coord.office_theater.generate_contextual_wit(datetime.datetime(2026, 12, 6, 22, 15))
        assert wit_lunch and wit_lunch[0] == "lunch_time"
        assert wit_close and wit_close[0] == "pre_clockout"
        assert wit_night and wit_night[0] == "late_night"
        print("[Check 6 PASS] Mail letter acting, 10m alarm flag, DustBunny chomp & contextual wit verified")

        # ------------------------------------------------------------------
        # Check 7: REQ-07 (4 On-Demand Micro-Toys; never in autonomous FSM)
        # ------------------------------------------------------------------
        auto_src = inspect.getsource(app_main.DesktopPetWindow._decide_next_autonomous_state)
        assert "start_micro_toy" not in auto_src, "Micro-toys must never appear in _decide_next_autonomous_state"

        for toy_key in ("toy_fetch_ball", "toy_paper_plane", "toy_craft_prop", "toy_dash_challenge"):
            ok_t = ppong.start_micro_toy(toy_key)
            assert ok_t and ppong._state == PetState.MICRO_TOY, f"Failed micro-toy {toy_key}"
            _pump(120)
            coord.micro_toys.stop_active_toy()
            assert ppong._state == PetState.IDLE, f"Micro-toy {toy_key} did not stop cleanly"
        print("[Check 7 PASS] All 4 micro-toys user-triggered cleanly & absent from autonomous FSM")

        # ------------------------------------------------------------------
        # Check 8: REQ-09 (Click-through, Fullscreen Auto-Hide, Zen Mode)
        # ------------------------------------------------------------------
        ppong.set_work_safe_mode(True, show_bubble=False)
        assert ppong.is_click_through_active() is True
        ppong.set_work_safe_mode(False, show_bubble=False)

        import ambient.window_physics as wp_mod
        orig_fs_fn = wp_mod.is_foreground_fullscreen
        try:
            wp_mod.is_foreground_fullscreen = lambda **_kw: True
            coord.perch_controller._on_tick()
            _pump(150)
            assert not ppong.isVisible() and ppong._render_suspended is True
            wp_mod.is_foreground_fullscreen = lambda **_kw: False
            coord.perch_controller._on_tick()
            _pump(150)
            assert ppong.isVisible() and ppong._render_suspended is False
        finally:
            wp_mod.is_foreground_fullscreen = orig_fs_fn

        ppong.set_zen_mode(True, show_bubble=False)
        _pump(180)
        assert shared_state.zen_mode is True
        assert ppong.is_click_through_active() is True
        assert ppong._render_suspended is True
        assert abs(ppong.windowOpacity() - 0.72) < 0.05
        d_zen = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_zen.get("renderSuspended") is True

        # Zen Mode: cross-screen cairn trip blocked; quiet local stacking allowed
        blocked_trip = ppong.start_cairn_mining_trip((100.0, 200.0), (500.0, 500.0), 1, 20, manual=True)
        assert blocked_trip is False, "Zen mode must block cross-screen start_cairn_mining_trip"
        stones_before = coord.cairn_manager.state.stones_placed
        coord.cairn_manager.dispatch_stone_trip(ppong, manual=False)
        assert coord.cairn_manager.state.stones_placed == min(coord.cairn_manager.state.target_stones, stones_before + 1)
        assert ppong._state == PetState.IDLE

        ppong.set_zen_mode(False, show_bubble=False)
        _pump(150)
        assert shared_state.zen_mode is False and not ppong._render_suspended
        print("[Check 8 PASS] Click-through, Fullscreen Auto-Hide, and Zen Mode verified")
        print("verify_v17_ambient_companion: ALL PASSED")
    finally:
        if test_win is not None:
            test_win.close()
        typing_tracker.stop()
        coord.stop()
        if hasattr(coord, "cairn_manager"):
            coord.cairn_manager.cleanup()
        if hasattr(coord, "_sports_ball_widget"):
            coord._sports_ball_widget.close()
        ppong.close()
        tree.close()
        shared_chat.cleanup()
        for w in (ppong, tree):
            if w.tray_icon is not None:
                w.tray_icon.hide()
        asset_server.stop()
        tmp_dir_obj.cleanup()
        try:
            pid = os.getpid()
            subprocess.run(
                [
                    "wmic",
                    "process",
                    "where",
                    f"ParentProcessId={pid} and Name='QtWebEngineProcess.exe'",
                    "delete",
                ],
                capture_output=True,
                timeout=3,
            )
        except Exception:
            pass

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
