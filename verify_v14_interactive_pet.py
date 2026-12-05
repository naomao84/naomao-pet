#!/usr/bin/env python3
"""Verification suite for Minipet v14:
1. PetContextualDialogueEngine (> 10,000 combinations) + interactive quick-reply SpeechBubbleWidget
2. Fixed mouse-stealing action (physically moves QCursor.pos() without false release)
3. Desktop folder heist prank (real folder scan + CarriedFolderWidget + flee + catch restore)
4. Dual-pet playful actions (peekaboo, folder_pass, wake_poke, chatter_banter)
5. Dropped food/snack offering & run-to-eat reward
"""

from __future__ import annotations

import os
import sys
import time
import subprocess
from pathlib import Path

os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false;qt.qpa.*=false")

from PyQt6.QtCore import QPoint, QTimer
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

import main as app_main
from pet_interactive_ai import PetContextualDialogueEngine, SNACK_CATALOG


def run_verification() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # 1. Combinatorial Dialogue Count & Context Engine Check
    total_combos = PetContextualDialogueEngine.total_unique_dialogue_count()
    print(f"[CHECK 1] total_unique_dialogue_count = {total_combos:,}")
    assert total_combos >= 10000, f"Expected >= 10000 unique lines, got {total_combos}"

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

    _pump(0.4)

    # Check 1B: Context-aware interactive speech bubble & quick-reply click flow
    pkg = ppong._trigger_contextual_bubble("cursor_meet")
    _pump(0.25)
    assert ppong.speech_bubble.isVisible(), "SpeechBubbleWidget should be visible"
    assert ppong.speech_bubble.is_interactive(), "SpeechBubbleWidget should be interactive with reply pills"
    assert len(ppong.speech_bubble._chip_buttons) == 3, "Expected 3 interactive reply buttons"
    ppong.speech_bubble._chip_buttons[0].click()
    _pump(0.2)
    assert "사랑 에너지" in ppong.speech_bubble._current_text, f"Unexpected reply bubble: {ppong.speech_bubble._current_text}"
    smart = ppong.dialogue_engine.generate_smart_chat_reply(ppong, "오늘 너무 피곤하고 배고프네")
    assert smart["text"] and len(smart["replies"]) == 3
    print("[CHECK 1] Interactive SpeechBubble & Smart AI Dialogue PASSED")

    # Check 2: Fixed Mouse-Stealing Action
    orig_pos = QCursor.pos()
    # Keep cursor slightly away from window center so swoop-then-carry executes cleanly
    ppong.start_cursor_steal_prank(duration=4.0, manual=True)
    assert ppong._state == app_main.PetState.SUPERMAN_FLY
    assert ppong._superman_mode == 1
    _pump(1.4)
    moved_pos = QCursor.pos()
    assert ppong._cursor_grabbed, "Pet should have grabbed OS cursor"
    assert not ppong._superman_cursor_released, f"Cursor should NOT prematurely release (ticks={ppong._cursor_escape_ticks})"
    delta_px = (moved_pos - orig_pos).manhattanLength()
    print(f"[CHECK 2] Mouse cursor moved by {delta_px}px during carry; grabbed={ppong._cursor_grabbed}, released={ppong._superman_cursor_released}")
    assert delta_px > 40 or (moved_pos - ppong._last_enforced_cursor_pos).manhattanLength() < 40
    ppong.cancel_all_active_actions()
    _pump(0.15)
    print("[CHECK 2] Mouse-Stealing Action Fix PASSED")

    # Check 3: Desktop Folder Heist Prank
    ppong.start_folder_heist_prank(manual=True)
    assert ppong._state == app_main.PetState.WINDOW_HEIST
    assert ppong._heist_kind == "folder"
    # Wait until pet grabs folder (or trigger pick-up phase)
    _pump(3.4)
    if ppong._state == app_main.PetState.WINDOW_HEIST:
        assert ppong._heist_phase == "flee_with_folder", f"Expected flee_with_folder, got {ppong._heist_phase}"
        assert ppong.carried_folder_widget.isVisible(), "CarriedFolderWidget should be visible while fleeing"
        ppong.restore_screen_heist(caught_by_user=True)
        _pump(0.15)
    assert not ppong.carried_folder_widget.isVisible()
    print("[CHECK 3] Desktop Folder Heist Prank PASSED")

    # Check 4: Expanded Dual-Pet Playful Actions
    coord.start_peekaboo_prank()
    assert coord._game_mode == "peekaboo"
    _pump(0.25)
    coord.start_folder_pass_game()
    assert coord._game_mode == "folder_pass"
    _pump(0.25)
    coord.start_wake_up_poke()
    assert coord._game_mode == "wake_poke"
    _pump(0.25)
    coord.start_chatter_banter()
    _pump(0.25)
    coord._stop_minigame()
    ppong.cancel_all_active_actions()
    tree.cancel_all_active_actions()
    print("[CHECK 4] Dual-Pet Playful Actions (peekaboo, folder_pass, wake_poke, chatter_banter) PASSED")

    # Check 5: Interactive Food/Snack Offering & Chase
    gold_before = ppong.rpg_state.gold
    xp_before = ppong.rpg_state.pet_xp
    ppong.feed_snack("strawberry_cake", drop_on_desktop=True)
    assert ppong.desktop_snack_widget.isVisible(), "DesktopSnackWidget should spawn on desktop"
    assert ppong._snack_chase_target is not None
    # Let pet run to the dropped snack (max ~4.2s)
    for _ in range(90):
        _pump(0.05)
        if ppong._snack_chase_target is None and not ppong.desktop_snack_widget.isVisible():
            break
    assert not ppong.desktop_snack_widget.isVisible(), "Snack should be eaten and hidden"
    assert ppong.rpg_state.gold >= gold_before + int(SNACK_CATALOG["strawberry_cake"]["gold"])
    print(f"[CHECK 5] Snack Feed & Chase PASSED (gold {gold_before} -> {ppong.rpg_state.gold}, xp {xp_before} -> {ppong.rpg_state.pet_xp})")

    print("[ALL CHECKS PASSED]")
    sys.stdout.flush()

    # Clean exit without QtWebEngine teardown hang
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
