"""Automated Verification for Phase 3 (Office Utility Events, Ghost/Focus/Fullscreen UX, Adaptive FPS & Packaging)."""

from __future__ import annotations

import ctypes
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWidgets import QApplication

# Configure isolated test environment BEFORE creating QtWebEngineProfile
_TMP_BASE = Path(tempfile.mkdtemp(prefix="minipet_v19_ux_"))
os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ["MINIPET_DISABLE_LIVE_OUTLOOK_COM"] = "1"
os.environ["MINIPET_WEB_PROFILE_DIR"] = str(_TMP_BASE / "chromium")

import ambient.window_physics as wp_mod
import main as app_main
from core.state import AmbientCompanionState
from core.win32_desktop import parse_hotkey_spec


def _pump(ms: int) -> None:
    app = QApplication.instance()
    deadline = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < deadline:
        app.processEvents()
        time.sleep(0.015)


def _eval_js(pet, js_expr: str, timeout_ms: int = 15000):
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


def _dir_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main() -> int:
    app = QApplication(sys.argv)
    app_dir = Path(app_main.APP_DIR)

    # Syntax & size baseline
    for js_file in ("diorama_manager.js", "solo_play.js"):
        res = subprocess.run(["node", "--check", str(app_dir / js_file)], capture_output=True, text=True)
        assert res.returncode == 0, f"JS syntax failed for {js_file}: {res.stderr}"
    for sub in (".", "core", "ambient", "services", "ui"):
        base = app_dir / sub
        if base.is_dir():
            for pyf in base.glob("*.py"):
                py_compile.compile(str(pyf), doraise=True)
    main_size = (app_dir / "main.py").stat().st_size
    assert main_size < 250_000, f"main.py size {main_size} >= 250000 bytes"

    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()

    shared_state = AmbientCompanionState(_TMP_BASE)
    shared_chat = app_main.FloatingChatWindow(data_dir=_TMP_BASE)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_state, chat_window=shared_chat)
    ppong._prefs.save = lambda *_a, **_kw: None
    tree._prefs.save = lambda *_a, **_kw: None
    ppong._prefs.zen_mode = False
    tree._prefs.zen_mode = False
    ppong._prefs.auto_focus_during_meeting = True

    js_errors: list[str] = []
    orig_console = ppong._web_page.javaScriptConsoleMessage

    def _capture_console(level, message: str, line_id: int, source_id: str) -> None:
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            js_errors.append(f"{source_id}:{line_id}: {message}")
        orig_console(level, message, line_id, source_id)

    ppong._web_page.javaScriptConsoleMessage = _capture_console
    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    seen_topics: list[str] = []
    coord.event_bus.subscribe("*", lambda _d: None)
    coord.event_bus.event_published.connect(lambda topic, _d: seen_topics.append(topic))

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
        _pump(350)

        store = coord.world_store

        # ------------------------------------------------------------------
        # Check 1: Outlook (Offline Fallback + Meeting), Alarm Ack & Cleaner -> GameEventBus
        # ------------------------------------------------------------------
        # Offline fallback Outlook inbox fetch (with COM disabled)
        fb_box: list[tuple[int, bool]] = []
        ppong.outlook_service.emails_updated.connect(lambda items, is_live, _m: fb_box.append((len(items), is_live)))
        ppong.outlook_service.refresh_inbox()
        _pump(250)
        assert fb_box and fb_box[-1][0] >= 3 and fb_box[-1][1] is False, f"Outlook fallback failed: {fb_box}"

        e_before = store.today_focus_energy
        arch_before = store.personality_scores["archivist"]
        guard_before = store.personality_scores["clockout_guardian"]
        ppong.outlook_service.start_meeting_session("아키텍처 싱크", 30)
        _pump(120)
        assert coord.is_focus_active() is True, "Meeting start must activate Focus mode when auto_focus_during_meeting=True"
        ppong.outlook_service.finish_meeting_session()
        _pump(120)
        assert coord.is_focus_active() is False, "Meeting finish must restore Focus mode"
        assert "outlook.meeting_finished" in seen_topics
        assert store.today_focus_energy >= e_before + 45
        assert store.personality_scores["archivist"] >= arch_before + 6
        assert store.personality_scores["clockout_guardian"] >= guard_before + 6

        # Alarm acknowledge
        shards_before = store.star_shards
        ppong.alarm_manager.acknowledge_alarm("v19_alm", "오후 스트레칭")
        _pump(80)
        assert "alarm.acknowledged" in seen_topics
        assert store.star_shards >= shards_before + 1

        # System cleaner completed
        shards_mid = store.star_shards
        energy_mid = store.today_focus_energy
        ppong.run_pc_cleanup(show_bubble=False)
        _pump(120)
        assert "cleaner.completed" in seen_topics
        assert store.star_shards >= shards_mid + 1
        assert store.today_focus_energy >= energy_mid + 25
        print("[Check 1 PASS] Outlook offline/meeting, Alarm ack, and Cleaner -> GameEventBus rewards verified")

        # ------------------------------------------------------------------
        # Check 2: Ghost Mode (Alt+Shift+H), Focus Mode Unification & Fullscreen/Session Lock
        # ------------------------------------------------------------------
        mods, vk = parse_hotkey_spec("Alt+Shift+H")
        assert mods == (0x0001 | 0x0004 | 0x4000) and vk == ord("H")

        assert coord.set_ghost_mode(True) is True
        _pump(160)
        assert coord.ghost_mode_active is True
        assert abs(ppong.windowOpacity() - 0.25) < 0.03, f"Ghost opacity mismatch: {ppong.windowOpacity()}"
        assert ppong.is_click_through_active() is True
        assert ppong._render_suspended is True
        assert coord.is_focus_active() is True
        assert coord.micro_event_director.is_focus_busy() is True
        d_ghost = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_ghost.get("powerTier") == "suspended" and int(d_ghost.get("targetFps", -1)) == 0
        assert d_ghost.get("rafRunning") is False

        assert coord.set_ghost_mode(False) is False
        _pump(180)
        assert abs(ppong.windowOpacity() - 1.0) < 0.03
        assert ppong._render_suspended is False

        # Unified Focus Mode (work_safe_mode -> focusCalmMode)
        ppong.set_work_safe_mode(True, show_bubble=False)
        _pump(140)
        assert coord.is_focus_active() is True
        d_focus = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_focus.get("focusCalmMode") is True
        ppong.set_work_safe_mode(False, show_bubble=False)
        _pump(120)

        # Fullscreen Auto-Hide + Session Lock
        orig_fs_fn = wp_mod.is_foreground_fullscreen
        try:
            wp_mod.is_foreground_fullscreen = lambda **_kw: True
            coord.perch_controller._on_tick()
            _pump(140)
            assert not ppong.isVisible() and ppong._render_suspended is True
            wp_mod.is_foreground_fullscreen = lambda **_kw: False
            coord.perch_controller._on_tick()
            _pump(140)
            assert ppong.isVisible() and ppong._render_suspended is False
        finally:
            wp_mod.is_foreground_fullscreen = orig_fs_fn

        coord.perch_controller.set_session_locked(True)
        _pump(120)
        assert not ppong.isVisible() and ppong._render_suspended is True
        coord.perch_controller.set_session_locked(False)
        _pump(140)
        assert ppong.isVisible() and ppong._render_suspended is False
        print("[Check 2 PASS] Ghost Mode (0.25/click-through/0FPS), Unified Focus & Fullscreen/Lock verified")

        # ------------------------------------------------------------------
        # Check 3: Adaptive FPS Throttling (60 / 15~20 / 0 FPS) & Zero JS Errors
        # ------------------------------------------------------------------
        ppong.cancel_all_active_actions()
        _pump(150)
        d_idle = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_idle.get("powerTier") == "ambient", f"Expected ambient idle tier: {d_idle}"
        assert 15 <= int(d_idle.get("targetFps", 0)) <= 20, f"Idle FPS out of 15~20 range: {d_idle}"

        # Active during diorama interaction -> 60 FPS
        ok_dio, _ = coord.diorama_controller.trigger_interaction("plush_cushion", manual=False, duration_sec=0.55)
        assert ok_dio
        _pump(150)
        d_dio = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert d_dio.get("powerTier") == "active" and int(d_dio.get("targetFps", 0)) == 60, f"Expected 60 FPS during diorama: {d_dio}"
        _pump(700)
        d_back = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        assert 15 <= int(d_back.get("targetFps", 0)) <= 20, f"Did not throttle back to 15~20 FPS after diorama: {d_back}"

        assert not js_errors, f"WebGL JS console errors detected: {js_errors}"
        print(f"[Check 3 PASS] Adaptive FPS verified (idle={d_idle['targetFps']}FPS, diorama={d_dio['targetFps']}FPS, ghost=0FPS, 0 JS errors, main.py={main_size}B)")

        # ------------------------------------------------------------------
        # Check 4: Legacy Exclusion & Final Distribution Asset Footprint Report
        # ------------------------------------------------------------------
        assert not (app_dir / "assets" / "enemies").exists()
        assert not (app_dir / "assets" / "weapons").exists()
        assert not (app_dir / "pet_rpg_save.json").exists()
        gitignore_txt = (app_dir / ".gitignore").read_text(encoding="utf-8")
        build_bat_txt = (app_dir / "build_exe.bat").read_text(encoding="utf-8")
        spec_txt = (app_dir / "Minipet.spec").read_text(encoding="utf-8")
        assert "_legacy_archive/" in gitignore_txt
        assert "_legacy_archive" in build_bat_txt and "diorama_manager.js" in build_bat_txt
        assert "_legacy_archive" in spec_txt and "diorama_manager.js" in spec_txt

        active_dist_bytes = sum(
            _dir_bytes(app_dir / rel)
            for rel in ("index.html", "solo_play.js", "diorama_manager.js", "alarm_3d.html", "vendor", "assets")
        )
        legacy_bytes = _dir_bytes(app_dir / "_legacy_archive")
        print(
            f"[Check 4 PASS] Distribution footprint: active={active_dist_bytes / (1024 * 1024):.2f}MB "
            f"(archived legacy={legacy_bytes / (1024 * 1024):.2f}MB excluded)"
        )
        print("ALL V19 UX & PERF VERIFICATION CHECKS PASSED!")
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
        shutil.rmtree(_TMP_BASE, ignore_errors=True)
        try:
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"Get-CimInstance Win32_Process -Filter \"ParentProcessId={os.getpid()} AND Name='QtWebEngineProcess.exe'\" | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}",
                ],
                capture_output=True,
                timeout=4,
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
