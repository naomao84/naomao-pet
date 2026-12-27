"""Automated Verification for v19 Non-Repeating Shuffle Decks, Relaxed Random Pacing & Intuitive UX (REQ-01..REQ-06)."""

from __future__ import annotations

from datetime import datetime
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QApplication, QLabel, QProgressBar, QPushButton

import main as app_main
from core.state import SOLO_ACTIONS_INFO, AmbientCompanionState


def _pump(ms: int) -> None:
    app = QApplication.instance()
    deadline = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < deadline:
        app.processEvents()
        time.sleep(0.015)


def main() -> int:
    os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
    app = QApplication(sys.argv)
    app_dir = Path(app_main.APP_DIR)
    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v19_"))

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
    ppong._prefs.action_frequency = "normal"
    tree._prefs.action_frequency = "normal"

    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    ppong.show()
    tree.show()

    exit_code = 1
    try:
        wait_start = time.perf_counter()
        while (time.perf_counter() - wait_start) < 24.0:
            app.processEvents()
            if ppong._character_ready and tree._character_ready:
                break
            time.sleep(0.03)
        assert ppong._character_ready and tree._character_ready, "WebGL characters did not reach ready state"
        _pump(300)

        # ------------------------------------------------------------------
        # Check 1: REQ-01 (Dual-Pet Weighted Shuffle Bag & Zero Boundary Repeat)
        # ------------------------------------------------------------------
        assert not hasattr(coord, "_interaction_cycle"), "Legacy fixed modulo _interaction_cycle must be removed"
        social_map = coord._build_social_action_map()
        assert len(social_map) >= 26, f"Expected >=26 dual social actions, got {len(social_map)}: {list(social_map.keys())}"

        coord._social_deck.clear()
        coord._last_social_key = ""
        first_k = coord._pop_next_social_action()[0]
        rem = len(coord._social_deck)
        cycle1 = [first_k] + [coord._pop_next_social_action()[0] for _ in range(rem)]
        assert set(cycle1) == set(social_map.keys()), f"Social shuffle bag missed actions: {set(social_map.keys()) - set(cycle1)}"
        second_first = coord._pop_next_social_action()[0]
        assert second_first != cycle1[-1], f"Boundary repeat across reshuffle: {cycle1[-1]} -> {second_first}"
        print(f"[Check 1 PASS] {len(social_map)}-action weighted dual-pet shuffle bag verified ({len(cycle1)} draws/deck, boundary {cycle1[-1]} -> {second_first})")

        # ------------------------------------------------------------------
        # Check 2: REQ-02 (32-Item Solo Hobby Shuffle Bag, Special & Visitor Anti-Repeat)
        # ------------------------------------------------------------------
        expected_solo = {k for k in SOLO_ACTIONS_INFO if k not in {"meeting_flag", "craft_prop"}}
        assert len(expected_solo) == 32, f"Expected 32 auto solo actions, got {len(expected_solo)}"

        ppong._solo_deck.clear()
        ppong._last_solo_key = ""
        solo_c1 = [ppong._pop_next_solo_action() for _ in range(32)]
        assert set(solo_c1) == expected_solo and len(solo_c1) == 32, "Solo shuffle bag missed or duplicated hobbies"
        solo_c2 = [ppong._pop_next_solo_action() for _ in range(32)]
        assert solo_c2[0] != solo_c1[-1], f"Solo boundary repeat: {solo_c1[-1]} -> {solo_c2[0]}"

        ppong._recent_special_actions.clear()
        sample_special = [(f"sp_{i}", lambda i=i: i) for i in range(7)]
        picked_sp = []
        for _ in range(6):
            fn = ppong._pop_next_special_action(sample_special)
            picked_sp.append(fn())
        assert len(set(picked_sp)) == 6, f"Special action repeated within history window: {picked_sp}"

        coord.visitor_manager._recent_visitors.clear()
        visited_seq = []
        for _ in range(6):
            res = coord.visitor_manager.invite_visitor(glb_file=None, duration_sec=60.0)
            visited_seq.append(res["visitor"]["file"])
            coord.visitor_manager.dismiss_current_visitor()
        assert len(set(visited_seq)) >= 4, f"Visitor anti-repeat failed, too repetitive: {visited_seq}"
        print(f"[Check 2 PASS] 32-hobby shuffle bag, 6-window special anti-repeat & visitor diversity ({len(set(visited_seq))}/6 unique) verified")

        # ------------------------------------------------------------------
        # Check 3: REQ-03 (Relaxed Non-Uniform Random Intervals & Zero Cairn Spam)
        # ------------------------------------------------------------------
        ppong._state = app_main.PetState.IDLE
        ppong._schedule_next_decision()
        rem_dec = ppong._decision_timer.remainingTime()
        assert 8_000 <= rem_dec <= 45_000, f"Decision delay out of v20+ normal range: {rem_dec}ms"

        for _ in range(10):
            sp_cd = ppong._roll_next_special_cooldown()
            assert 210.0 <= sp_cd <= 480.0, f"Special cooldown out of 210~480s range: {sp_cd}"
            soc_cd = coord._roll_social_cooldown()
            assert 60.0 <= soc_cd <= 145.0, f"Social cooldown out of v20+ 65~135s range: {soc_cd}"

        shared_state.treat_active_until = 0.0
        vis_ms_normal = coord.visitor_manager._roll_auto_visit_delay_ms()
        assert 95_000 <= vis_ms_normal <= 195_000, f"Auto visit delay out of 95~195s range: {vis_ms_normal}"
        shared_state.treat_active_until = time.time() + 600.0
        vis_ms_treat = coord.visitor_manager._roll_auto_visit_delay_ms()
        assert 55_000 <= vis_ms_treat <= 115_000, f"Treat auto visit delay out of 55~115s range: {vis_ms_treat}"
        shared_state.treat_active_until = 0.0

        assert ppong._curiosity_cooldown_sec >= 180.0
        assert ppong._cursor_meet_cooldown_sec >= 180.0
        assert ppong._evasion_cooldown_sec >= 150.0
        assert ppong._nap_idle_threshold_sec >= 360.0

        cairn_st = coord.cairn_manager.state
        cairn_st.completed_today = False
        cairn_st.stones_placed = 12
        today_now = datetime.now()
        late_1655 = today_now.replace(hour=16, minute=55, second=0)
        past_1730 = today_now.replace(hour=17, minute=30, second=0)
        d_late = cairn_st.compute_next_mining_delay_sec(now_dt=late_1655, live_cpm=120)
        d_past = cairn_st.compute_next_mining_delay_sec(now_dt=past_1730, live_cpm=120)
        assert d_late is not None and d_late >= 150.0, f"Late afternoon cairn delay spammed (<150s): {d_late}"
        assert d_past is not None and d_past >= 180.0, f"Post-17:00 cairn delay spammed (<180s): {d_past}"
        assert coord.cairn_manager._is_parallel_catchup_needed() is False
        print(f"[Check 3 PASS] Relaxed random timers verified (decision={rem_dec}ms, cairn_1655={d_late:.0f}s, cairn_1730={d_past:.0f}s)")

        # ------------------------------------------------------------------
        # Check 4: REQ-04 (Intuitive AmbientSanctuaryDrawer UX, Memory Diary & Live Guest)
        # ------------------------------------------------------------------
        hub = ppong.ambient_hub
        hub.refresh_ui()
        assert len(hub._tab_btns) == 4, f"Expected 4 top-level sanctuary tabs, got {len(hub._tab_btns)}"
        assert hub._gacha_card is not None and len(hub._codex_cards) >= 78, (
            f"Expected gacha card and >=78 codex cards, got {len(hub._codex_cards)}"
        )

        all_texts = []
        for w in hub.findChildren((QLabel, QPushButton)):
            all_texts.append(w.text())
        joined_ui = "\n".join(all_texts)
        for banned_jargon in ("방해 제로 가드레일", "유휴 발굴"):
            assert banned_jargon not in joined_ui, f"Confusing jargon still present in UI: {banned_jargon}"

        # Teach memory via chat and verify PetMemoryStore learns nickname and favorite item
        ppong._on_user_chat_submitted("내 이름은 지수야! 나는 딸기 케이크 좋아해.")
        _pump(120)
        ppong.cancel_all_active_actions()
        assert ppong.memory_store.nickname == "지수" and "케이크" in ppong.memory_store.favorite_item, (
            f"Memory store did not learn info: nickname={ppong.memory_store.nickname!r}, fav={ppong.memory_store.favorite_item!r}"
        )

        # Verify prop hover tooltip explains which visitor loves it
        lantern_tip = hub._prop_btns["camp_lantern"].toolTip()
        assert "여우 손님" in lantern_tip, f"Prop tooltip missing visitor attraction hint: {lantern_tip}"

        # Verify live visitor banner updates when guest arrives
        coord.visitor_manager.invite_visitor("Fox.glb", duration_sec=60.0)
        hub.refresh_ui()
        assert "여우 손님" in hub._visitor_live_lbl.text()
        coord.visitor_manager.dismiss_current_visitor()
        print("[Check 4 PASS] 4-tab sanctuary UI, codex, memory learning, prop tooltips & live guest banner verified")

        # ------------------------------------------------------------------
        # Check 5: REQ-05 (Cairn Garden Evolution Popup & Radial Menu Clarity)
        # ------------------------------------------------------------------
        cairn_st.total_completions = 4
        summary = cairn_st.garden_progress_summary()
        assert "Lv.2/5" in summary and "반딧불" in summary, f"Unexpected garden summary: {summary}"
        coord.cairn_manager.status_popup.show_above_cairn(coord.cairn_manager.widget.frameGeometry(), duration_ms=1000)
        _pump(80)
        popup_pix = coord.cairn_manager.status_popup.grab()
        assert not popup_pix.isNull()
        coord.cairn_manager.status_popup.hide()

        assert [s[0] for s in ppong.radial_menu.BUTTON_SPECS] == ["focus", "diorama", "codex", "settings"]
        sub = ppong.radial_menu._sub_panel
        sub.open_for("settings", QPoint(500, 500))
        _pump(80)
        radial_btns = [b.text() for b in sub.findChildren(QPushButton) if b.text() != "✕"]
        assert any("고급 도구" in k for k in radial_btns), f"Expected isolated 고급 도구 toggle in settings subpanel: {radial_btns}"
        assert not any("PC 정리" in k for k in radial_btns), f"PC 정리 must stay collapsed under 고급 도구 by default: {radial_btns}"
        sub.hide_panel()
        print("[Check 5 PASS] Cairn 5-stage garden popup & v25 4-action radial menu verified")

        # ------------------------------------------------------------------
        # Check 6: REQ-06 (main.py < 250KB Guardrail)
        # ------------------------------------------------------------------
        main_bytes = (app_dir / "main.py").stat().st_size
        assert main_bytes < 250_000, f"main.py exceeded 250KB guardrail: {main_bytes}"
        print(f"[Check 6 PASS] main.py={main_bytes}B (<250,000B guardrail)")
        print("verify_v19_random_and_ux: ALL PASSED")
        exit_code = 0
    except Exception:
        import traceback
        traceback.print_exc()
        exit_code = 1
    finally:
        coord.stop()
        if hasattr(coord, "cairn_manager"):
            coord.cairn_manager.cleanup()
        if hasattr(coord, "_sports_ball_widget"):
            coord._sports_ball_widget.close()
        for w in (ppong, tree):
            if w.tray_icon is not None:
                w.tray_icon.hide()
        asset_server.stop()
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
        shutil.rmtree(tmp_dir, ignore_errors=True)
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(exit_code)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
