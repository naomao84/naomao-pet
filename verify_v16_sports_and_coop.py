#!/usr/bin/env python3
"""Verification suite for Minipet v16:
1. All 5 dual-pet sports matches (soccer, basketball, badminton, tennis, volleyball) with ball overlay & rally progression
2. All 6 cooperative hobbies (camping, build_house, fishing, cooking, gardening, music_guitar)
3. Intermittent solo-to-coop hobby promotion in play_solo_action()
"""

from __future__ import annotations

import os
import sys
import time
import subprocess

os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false;qt.qpa.*=false")

from PyQt6.QtWidgets import QApplication

import main as app_main
from pet_interactive_ai import COOP_HOBBY_CATALOG, DUAL_SPORTS_CATALOG


def run_verification() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app_main.load_app_fonts(app_main.BUNDLE_DIR)

    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()
    shared_rpg = app_main.RPGWorldState(app_main.DATA_DIR)
    shared_chat = app_main.FloatingChatWindow(data_dir=app_main.DATA_DIR)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_rpg, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_rpg, chat_window=shared_chat)
    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    ppong.show()
    tree.show()
    ppong._character_ready = True
    tree._character_ready = True

    def _pump(sec: float) -> None:
        end_t = time.perf_counter() + sec
        while time.perf_counter() < end_t:
            app.processEvents()
            time.sleep(0.015)

    _pump(0.35)

    # Check 1: All 5 Sports Rallies
    for sport_key in DUAL_SPORTS_CATALOG:
        coord.start_sports_match(sport_key)
        assert coord._game_mode == "sports", f"Expected sports mode for {sport_key}"
        assert coord._sports_ball_widget.isVisible(), f"Ball overlay must be visible for {sport_key}"
        p0 = coord._sports_ball_widget.pos()
        _pump(0.4)
        p1 = coord._sports_ball_widget.pos()
        assert (p1 - p0).manhattanLength() > 15, f"Ball did not animate for {sport_key}: {p0} -> {p1}"
        # Pump through at least 1 rally completion for soccer
        if sport_key == "soccer":
            for _ in range(50):
                _pump(0.05)
                if coord._sport_rally_count >= 1:
                    break
            assert coord._sport_rally_count >= 1, f"Rally count should increment, got {coord._sport_rally_count} (t={coord._sport_t:.2f})"
        coord._stop_minigame()
        assert not coord._sports_ball_widget.isVisible()
        print(f"[CHECK 1] Dual-pet sport '{sport_key}' PASSED (ball moved {(p1 - p0).manhattanLength()}px)")

    # Check 2: All 6 Cooperative Shared Hobbies
    for hobby_key in COOP_HOBBY_CATALOG:
        coord.start_coop_hobby(hobby_key)
        assert coord._game_mode == "coop_hobby", f"Expected coop_hobby for {hobby_key}"
        assert ppong._state == app_main.PetState.MINIGAME and tree._state == app_main.PetState.MINIGAME
        assert ppong.speech_bubble.isVisible() and tree.speech_bubble.isVisible()
        coord._stop_minigame()
        print(f"[CHECK 2] Cooperative hobby '{hobby_key}' PASSED")

    # Check 3: Intermittent Solo-to-Coop Promotion (statistical test over 15 manual/auto rolls)
    promoted = False
    for _ in range(18):
        ppong.play_solo_action("camping", manual=False, allow_coop=True)
        if coord._game_mode == "coop_hobby":
            promoted = True
            coord._stop_minigame()
            break
        ppong.cancel_all_active_actions()
    assert promoted, "Expected intermittent promotion from solo 'camping' to coop_hobby when partner is visible & free"
    print("[CHECK 3] Intermittent Solo-to-Coop promotion PASSED")

    print("[ALL V16 SPORTS & COOP CHECKS PASSED]")
    sys.stdout.flush()

    coord._sports_ball_widget.close()
    for w in (ppong, tree):
        if w.tray_icon is not None:
            w.tray_icon.hide()
    asset_server.stop()
    try:
        subprocess.run(
            ["wmic", "process", "where", f"ParentProcessId={os.getpid()} and Name='QtWebEngineProcess.exe'", "delete"],
            capture_output=True,
            timeout=3,
        )
    except Exception:
        pass
    os._exit(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_verification())
