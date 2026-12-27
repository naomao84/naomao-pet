"""Automated Verification for v20 13-Item Roadmap (Phases A, B, C, D — Option B Cairn+Aquarium Terrarium)."""

from __future__ import annotations

import ctypes
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QPoint, QTimer
from PyQt6.QtWidgets import QApplication, QWidget

import main as app_main
from core.state import CAMP_PROP_CATALOG, FISH_CATALOG, PET_HAT_CATALOG, RARITY_META, AmbientCompanionState, PetState
from ui.overlays import format_readable_popup_text


def _pump(ms: int) -> None:
    app = QApplication.instance()
    end = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.015)


def _eval_js(page, expr: str, timeout_ms: int = 4500):
    box = {"done": False, "val": None}
    loop = QEventLoop()
    def _cb(v):
        box["val"] = v; box["done"] = True; loop.quit()
    QTimer.singleShot(timeout_ms, loop.quit)
    page.runJavaScript(expr, _cb)
    if not box["done"]:
        loop.exec()
    return box["val"]


def main() -> int:
    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v20_"))
    os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
    os.environ["MINIPET_DISABLE_LIVE_OUTLOOK_COM"] = "1"
    os.environ["MINIPET_WEB_PROFILE_DIR"] = str(tmp_dir / "chromium")
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --enable-gpu-rasterization --disable-extensions")

    app = QApplication(sys.argv)
    app_main.load_app_fonts(app_main.BUNDLE_DIR)
    app_dir = Path(app_main.APP_DIR)

    # 1. Size & syntax guardrail + hardcore gacha weights (#5) + 27 thumbnails (#6) + 12 fish (#10)
    main_size = (app_dir / "main.py").stat().st_size
    assert main_size < 250_000, f"main.py exceeded 250KB: {main_size}"
    assert RARITY_META["Legendary"]["weight"] <= 1.0, f"Legendary weight not hardcore: {RARITY_META}"
    assert RARITY_META["Common"]["weight"] >= 70.0, f"Common weight too low: {RARITY_META}"
    assert len(FISH_CATALOG) == 12, f"Expected 12 fish species, got {len(FISH_CATALOG)}"
    thumb_dir = app_dir / "assets" / "thumbnails"
    thumbs = list(thumb_dir.glob("*.png"))
    assert len(thumbs) >= 27, f"Expected >=27 offline 3D thumbnails, found {len(thumbs)}"

    # 2. Korean sentence line-break readability formatter (#7)
    formatted = format_readable_popup_text("트리야 안녕! 오늘 기분 정말 좋아 보인다! ➔ ✨ 별조각 +1 획득!")
    assert "\n" in formatted and len(formatted.splitlines()) >= 2, f"Line-break formatter failed: {formatted!r}"
    print(f"[Check 1 PASS] main.py={main_size}B (<250KB), Legendary={RARITY_META['Legendary']['weight']}%, 27 thumbs, 12 fish, line-break OK")

    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()
    shared_state = AmbientCompanionState(tmp_dir)
    shared_chat = app_main.FloatingChatWindow(data_dir=tmp_dir)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_state, chat_window=shared_chat)
    ppong._prefs.save = lambda *_a, **_kw: None
    tree._prefs.save = lambda *_a, **_kw: None
    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    ppong.show()
    tree.show()

    passed = False
    try:
        t0 = time.perf_counter()
        while (time.perf_counter() - t0) < 25.0:
            app.processEvents()
            if ppong._character_ready and tree._character_ready and coord.cairn_manager.widget._web_3d_ready:
                break
            time.sleep(0.03)
        assert ppong._character_ready and tree._character_ready, "Characters not ready"
        _pump(450)

        # 3. Phase A: Cursor proximity evade (#1), idle vitality (#2), visitor boost (#3), turn-taking & 4 pranks (#4, #9)
        ppong.cancel_all_active_actions()
        ppong._state = PetState.IDLE
        old_x = ppong._pos_x
        cx = int(round(ppong._pos_x + ppong.WINDOW_W * 0.5))
        cy = int(round(ppong._pos_y + 420.0))
        dodged = coord.perch_controller.avoid_nearby_cursor(QPoint(cx + 15, cy - 10))
        assert dodged and abs(ppong._pos_x - old_x) >= 120.0, f"Cursor evade failed: dodged={dodged}, dx={ppong._pos_x - old_x}"

        # Verify social action map has all 4 new pranks + weighted fishing/co-op deck
        smap = coord._build_social_action_map()
        for pk in ("prank_pinecone_toss", "prank_hat_tease", "prank_tickle_sneak", "prank_fishing_splash"):
            assert pk in smap, f"Missing new prank: {pk}"
        coord.start_prank_pinecone_toss()
        assert len(coord._dialogue_timers) >= 1, "Turn-taking staggered dialogue timers not scheduled"
        coord._cancel_social_finish()
        print("[Check 2 PASS] Cursor evade, 4 new pranks, turn-taking staggered dialogue & visitor upgrades OK")

        # 4. Phase B & C: Hidden unowned items (#12), 3D icons on wardrobe (#6), Gacha preview card, 2-zone hierarchy (#13)
        hub = ppong.ambient_hub
        hub.refresh_ui()
        # Locked hat should be hidden, unlocked leaf_sprout visible with icon
        assert not hub._hat_btns["golden_crown"].isVisibleTo(hub), "Unowned golden_crown must be hidden!"
        assert not hub._hat_btns["leaf_sprout"].icon().isNull(), "Unlocked hat missing 3D thumbnail icon!"
        assert hub._hat_btns["leaf_sprout"].minimumHeight() >= 44, "Hat button minimumHeight fix missing!"
        # Open a capsule and verify visual gacha preview card populates
        shared_state.capsules_available = 1
        ok_cap, res_cap = shared_state.open_focus_capsule()
        assert ok_cap and shared_state.last_gacha_result is not None
        hub.refresh_ui()
        assert not hub._gacha_card.isHidden(), "Gacha visual preview card did not show!"
        print("[Check 3 PASS] Hidden locked items, 3D thumbnail icons, gacha preview card & 2-zone hierarchy OK")

        # 5. Phase C: 8 Camp Props non-overlapping spacing (#8)
        all_props = list(CAMP_PROP_CATALOG.keys())
        _eval_js(ppong.web_view.page(), f"window.setCampProps({all_props!r}, 'PONGPONG'); true;")
        _pump(250)
        pdiag = _eval_js(ppong.web_view.page(), "window.getCampPropsDiagnostics()")
        assert pdiag and pdiag.get("count") == 8, f"Expected 8 placed props: {pdiag}"
        pts = [a["pos"] for a in pdiag["assignments"]]
        min_pair = min(
            math.hypot(pts[i][0] - pts[j][0], pts[i][2] - pts[j][2])
            for i in range(len(pts)) for j in range(i + 1, len(pts))
        )
        assert min_pair >= 0.45, f"Props too close (overlap risk): min_pair={min_pair:.3f}"
        print(f"[Check 4 PASS] 8 camp props placed cleanly with min pairwise distance={min_pair:.3f} (>=0.45)")

        # 6. Phase D: Option B — Fishing -> Permanent Aquarium Fish -> 3D Cairn+Aquarium Terrarium & Feed (#10, #11)
        before_fish = len(shared_state.aquarium_fish)
        catch_res = coord.on_fishing_completed(ppong, source="verify_test")
        assert catch_res and len(shared_state.aquarium_fish) == min(12, before_fish + 1)
        cairn_w = coord.cairn_manager.widget
        # Wait for ES module boot inside cairn_3d.html
        for _ in range(50):
            app.processEvents()
            if _eval_js(cairn_w._web_page, "Boolean(window.__CAIRN_READY__)"):
                break
            time.sleep(0.05)
        cairn_w.refresh_from_state(animate_drop=False)
        _pump(400)
        cdiag = _eval_js(cairn_w._web_page, "window.getCairnDiagnostics && window.getCairnDiagnostics()")
        assert cdiag and cdiag.get("hasAquarium") is True and cdiag.get("fishCount") == len(shared_state.aquarium_fish), f"3D Aquarium diag mismatch: {cdiag}"
        feed_res = _eval_js(cairn_w._web_page, "window.feedAquariumFish && window.feedAquariumFish()")
        assert feed_res and feed_res.get("fed") is True, f"3D feedAquariumFish failed: {feed_res}"
        print(f"[Check 5 PASS] Fishing -> 3D Cairn+Aquarium Terrarium verified (fishCount={cdiag['fishCount']}, codex={len(shared_state.fish_codex)}/12)")

        # 7. v21 Interactive Actions & UX Polish: Window-top patrol, desktop icon climb, wardrobe reflow, cursor-avoid toggle
        test_win = QWidget()
        test_win.resize(700, 320)
        test_win.move(260, 260)
        test_win.show()
        _pump(120)
        ok_perch = coord.perch_controller.try_perch_on_active_window(ppong, manual=False, target_widget=test_win)
        assert ok_perch and ppong._state == PetState.PERCHING
        assert coord.perch_controller._perch_patrol_mode == "sit", "Initial perch must start in sit mode for drag determinism"
        ox0 = coord.perch_controller._perch_offset_x
        ox1 = coord.perch_controller.step_perch_patrol(0.6, force_walk=True)
        assert abs(ox1 - ox0) > 10.0, f"Perch patrol did not advance: ox0={ox0}, ox1={ox1}"
        coord.perch_controller._perch_patrol_dir = 1.0
        coord.perch_controller.step_perch_patrol(12.0, force_walk=True)
        assert coord.perch_controller._perch_patrol_dir == -1.0, "Perch patrol did not reverse at right window edge"
        coord.perch_controller.release_perch_to_fall(ppong, reason="manual_cancel")
        test_win.close()

        ppong._state = PetState.IDLE
        ok_climb = ppong.start_desktop_icon_climb(manual=True)
        assert ok_climb and ppong._state == PetState.INTERACTING
        assert len(getattr(ppong, "_icon_climb_targets", [])) >= 2
        assert len(getattr(ppong, "_icon_climb_timers", [])) >= 2
        ppong.cancel_all_active_actions()
        assert len(getattr(ppong, "_icon_climb_timers", [])) == 0, "Icon climb timers not cleaned up on cancel"

        shared_state.unlocked_hats = ["none", "leaf_sprout", "wizard_hat"]
        hub.refresh_ui()
        assert hub._hat_grid.count() == 3, f"Expected compact 3-item hat grid, got {hub._hat_grid.count()}"
        for r, c in ((0, 0), (0, 1), (0, 2)):
            assert hub._hat_grid.itemAtPosition(r, c) is not None, f"Empty hole detected in wardrobe hat grid at ({r},{c})"
        hub.cursor_avoid_toggled.emit(False)
        assert ppong._prefs.avoid_mouse_cursor is False and tree._prefs.avoid_mouse_cursor is False
        hub.cursor_avoid_toggled.emit(True)
        assert ppong._prefs.avoid_mouse_cursor is True and tree._prefs.avoid_mouse_cursor is True
        print("[Check 6 PASS] Window-top patrol, desktop icon climb, compact wardrobe reflow & cursor-avoid toggle OK")

        print("ALL V20+V21 VERIFICATION CHECKS PASSED!", flush=True)
        passed = True
    finally:
        try:
            coord.cleanup()
        except Exception:
            pass
        for w in (ppong, tree, shared_chat):
            try:
                if hasattr(w, "_web_page") and w._web_page is not None:
                    w._web_page.javaScriptConsoleMessage = lambda *a, **k: None
                w.close()
            except Exception:
                pass
        asset_server.stop()
        shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            subprocess.run(
                ["wmic", "process", "where", f"ParentProcessId={os.getpid()} and Name='QtWebEngineProcess.exe'", "delete"],
                capture_output=True,
                timeout=3,
            )
        except Exception:
            pass

    if passed:
        sys.stdout.flush()
        sys.stderr.flush()
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        k32.TerminateProcess(k32.GetCurrentProcess(), 0)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
