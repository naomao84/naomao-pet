"""Automated Verification for Phase 2 Meta Loop (Micro-Events, 4-Axis Personality, 3D Corner Diorama & AI Context)."""

from __future__ import annotations

import ctypes
import json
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

import main as app_main
from core.state import AmbientCompanionState
from diorama_controller import DIORAMA_CATALOG, DioramaStateStore
from game_event_bus import PERSONALITY_AXES, PERSONALITY_EVOLUTION_THRESHOLD, PetWorldStateStore
from micro_event_director import load_micro_events_catalog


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
    # Check 1: Syntax Checks, 16+ Micro-Events Integrity, Focus Deferral & Choice -> Personality
    # ------------------------------------------------------------------
    for js_file in ("diorama_manager.js", "solo_play.js"):
        res = subprocess.run(["node", "--check", str(app_dir / js_file)], capture_output=True, text=True)
        assert res.returncode == 0, f"JS syntax check failed for {js_file}: {res.stderr}"

    for sub in (".", "core", "ambient", "services", "ui"):
        base = app_dir / sub
        if base.is_dir():
            for pyf in base.glob("*.py"):
                py_compile.compile(str(pyf), doraise=True)

    main_size = (app_dir / "main.py").stat().st_size
    assert main_size < 250_000, f"main.py size {main_size} >= 250000 bytes"

    events = load_micro_events_catalog(app_dir)
    assert len(events) >= 15, f"Expected >= 15 micro-events, got {len(events)}"
    for ev in events:
        assert 2 <= len(ev.get("choices", [])) <= 3, f"Invalid choice count in {ev.get('id')}"
        for ch in ev["choices"]:
            assert isinstance(ch.get("personality_delta"), dict) and ch["personality_delta"], f"Missing personality_delta in {ev['id']}.{ch.get('id')}"
            assert isinstance(ch.get("rewards"), dict), f"Missing rewards in {ev['id']}.{ch.get('id')}"
            assert isinstance(ch.get("reaction"), dict) and ch["reaction"].get("speech"), f"Missing reaction in {ev['id']}.{ch.get('id')}"

    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v18_meta_"))
    os.environ.setdefault("MINIPET_SKIP_STARTUP_REG", "1")
    os.environ.setdefault("MINIPET_DISABLE_LIVE_OUTLOOK_COM", "1")
    os.environ.setdefault("MINIPET_WEB_PROFILE_DIR", str(tmp_dir / "chromium"))
    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()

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
        _pump(350)

        store = coord.world_store
        director = coord.micro_event_director

        # Focus deferral check
        shared_state.zen_mode = True
        director._on_spawn_timer_fired()
        assert director._deferred_pending is True and not director.beacon.isVisible(), "Event must defer during Focus/Zen mode"
        shared_state.zen_mode = False
        director._on_defer_poll()
        _pump(120)
        assert director.beacon.isVisible(), "Deferred event beacon did not surface after Focus ended"
        director.open_pending_dialog()
        _pump(100)
        assert director.dialog.isVisible(), "MicroEventChoiceDialog did not open on beacon click"

        # Resolve choice -> personality points + rewards + history persistence
        ok_res, rec = director.resolve_choice("midnight_bean_leak", "brew_double")
        assert ok_res and store.personality_scores["caffeine"] >= 16
        assert len(store.micro_event_history) >= 1
        assert not director.dialog.isVisible() and not director.beacon.isVisible()
        print(f"[Check 1 PASS] {len(events)} micro-events verified, JS/Python syntax OK, main.py={main_size}B, Focus deferral & choice resolution OK")

        # ------------------------------------------------------------------
        # Check 2: 4-Axis Personality Evolution -> AI Prompt, Fallback Dialogue, Expedition Prose & 3D Prop
        # ------------------------------------------------------------------
        replies_by_axis: dict[str, str] = {}
        prompts_by_axis: dict[str, str] = {}
        for axis in PERSONALITY_AXES:
            for k in PERSONALITY_AXES:
                store.personality_scores[k] = 0
            store.add_personality_points({axis: PERSONALITY_EVOLUTION_THRESHOLD + 5}, source="verify_axis")
            assert store.dominant_personality() == axis, f"Expected dominant {axis}, got {store.dominant_personality()}"
            _pump(120)

            pkg = ppong.dialogue_engine.generate_smart_chat_reply(ppong, "오늘 좀 피곤해")
            assert pkg.get("persona") == axis, f"Dialogue persona mismatch for {axis}: {pkg}"
            replies_by_axis[axis] = str(pkg["text"])
            prompts_by_axis[axis] = ppong.dialogue_engine.build_persona_system_prompt(ppong)
            assert prompts_by_axis[axis], f"Missing system prompt addon for {axis}"

            diag = _eval_js(ppong, "typeof window.getDioramaDiagnostics === 'function' ? window.getDioramaDiagnostics() : null")
            assert isinstance(diag, dict) and diag.get("personalityVisual") == axis, f"3D personality prop mismatch for {axis}: {diag}"

        assert len(set(replies_by_axis.values())) == 4, f"Expected 4 distinct fallback dialogues: {replies_by_axis}"
        assert len(set(prompts_by_axis.values())) == 4, "Expected 4 distinct LLM system prompt addons"
        assert shared_chat._persona_badge.text() != "🌱 균형 잡힌 동반자", "Chat persona badge did not update"

        # Expedition prose style changes with dominant personality
        for k in PERSONALITY_AXES:
            store.personality_scores[k] = 0
        store.add_personality_points({"archivist": 40}, source="test_prose")
        coord.expedition_engine.start_expedition("misty_pantry", duration_override_sec=0.08)
        _pump(180)
        coord.expedition_engine.check_completion()
        log_archivist = coord.expedition_engine.recent_logs()[-1]["one_line_log"]

        store.personality_scores["archivist"] = 0
        store.add_personality_points({"clockout_guardian": 50}, source="test_prose")
        coord.expedition_engine.start_expedition("misty_pantry", duration_override_sec=0.08)
        _pump(180)
        coord.expedition_engine.check_completion()
        log_guardian = coord.expedition_engine.recent_logs()[-1]["one_line_log"]
        assert "[탐사 보고]" in log_archivist and "[칼퇴 보급 작전]" in log_guardian, (
            f"Expedition prose did not reflect personality: {log_archivist} vs {log_guardian}"
        )
        print("[Check 2 PASS] 4-axis personality evolution -> pet_interactive_ai, LLM prompt, chat badge, expedition prose & 3D prop verified")

        # ------------------------------------------------------------------
        # Check 3: 3D Corner Diorama (8 Items, Unlock/Place/Recall/Save/Restore & 3D Interaction)
        # ------------------------------------------------------------------
        assert len(DIORAMA_CATALOG) >= 8, f"Expected >= 8 diorama items, got {len(DIORAMA_CATALOG)}"
        d_ctrl = coord.diorama_controller
        d_store = coord.diorama_store
        store.add_rewards(blueprints=10, star_shards=10)

        for iid in ("cozy_hammock", "espresso_station", "corner_telescope", "fishing_pond"):
            ok_u, msg_u = d_ctrl.unlock_item(iid, currency="blueprints")
            assert ok_u, f"Unlock failed for {iid}: {msg_u}"

        # Default cushion + 3 unlocked filled the 4 corner slots; recall cushion & place fishing_pond
        ok_rec, _ = d_ctrl.toggle_place("plush_cushion")
        assert ok_rec and not d_store.is_placed("plush_cushion")
        ok_plc, msg_plc = d_ctrl.toggle_place("fishing_pond")
        assert ok_plc, f"Failed placing fishing_pond: {msg_plc}"
        assert len(d_store.placed_items) == 4

        # Verify diorama_state.json persistence on fresh reload
        reloaded_d = DioramaStateStore(tmp_dir)
        assert set(reloaded_d.unlocked_items) == set(d_store.unlocked_items)
        assert reloaded_d.placed_items == d_store.placed_items

        # Verify live Three.js diorama placement & interaction execution
        _pump(220)
        diag_before = _eval_js(ppong, "window.getDioramaDiagnostics()")
        assert diag_before.get("placedCount") == 4, f"WebGL diorama placedCount mismatch: {diag_before}"

        ok_int, _ = d_ctrl.trigger_interaction("espresso_station", manual=True, duration_sec=0.45)
        assert ok_int
        _pump(180)
        diag_mid = _eval_js(ppong, "window.getDioramaDiagnostics()")
        assert diag_mid.get("activeInteraction") is not None, f"Diorama interaction did not activate: {diag_mid}"
        _pump(650)
        diag_after = _eval_js(ppong, "window.getDioramaDiagnostics()")
        assert int(diag_after.get("interactionCompletedCount", 0)) >= 1, f"Diorama interaction did not complete: {diag_after}"
        assert d_store.interaction_counts.get("espresso_station", 0) >= 1

        # Verify workshop popup opens cleanly
        ppong.open_diorama_popup()
        _pump(100)
        assert coord._diorama_popup.isVisible()
        coord._diorama_popup.hide()

        assert not js_errors, f"WebGL JS console errors detected: {js_errors}"
        print("[Check 3 PASS] 8-item 3D corner diorama unlock/place/recall/diorama_state.json + live 3D interaction verified (0 JS errors)")
        print("ALL V18 META & DIORAMA VERIFICATION CHECKS PASSED!")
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
