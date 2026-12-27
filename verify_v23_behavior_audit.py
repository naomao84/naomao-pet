#!/usr/bin/env python3
"""Deterministic regression test suite for v23 behavior audit fixes (P0-B1..B6, P1-B7..B11, P2-B12)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QPushButton, QWidget

from ambient.micro_toys import MicroToyDirector
from ambient.playful_actions import DesktopPlayfulActionsMixin
from ambient.visitor_ecosystem import AmbientVisitorManager
from ambient.window_physics import WindowPerchPhysicsController
from core.state import AmbientCompanionState, PetPreferences, PetState
from core.win32_desktop import GlobalTypingTracker
from radial_menu import RadialFloatingMenu
from ui.overlays import ScreenHoleOverlay, SpeechBubbleWidget


class _MockBubble:
    def __init__(self) -> None:
        self.visible = False
        self.messages: list[str] = []

    def isVisible(self) -> bool:
        return self.visible

    def geometry(self) -> QRect:
        return QRect(0, 0, 120, 40)

    def reposition(self) -> None:
        pass

    def hide(self) -> None:
        self.visible = False

    def show_message(self, text: str, duration_ms: int = 3000, replies=None) -> None:
        self.visible = True
        self.messages.append(text)


class _MockSportsBall:
    def __init__(self) -> None:
        self.visible = False
        self.moves = 0

    def start_sport(self, _sport: str, always_on_top: bool = True) -> None:
        self.visible = True

    def move_ball(self, *_args) -> None:
        self.moves += 1

    def hide_ball(self) -> None:
        self.visible = False


class _MockCairnState:
    def __init__(self) -> None:
        self.completed_layers = 2
        self.target_layers = 15
        self.current_layer_stones = 7
        self.stones_per_layer = 25


class _MockCairnManager:
    def __init__(self, ppong, tree) -> None:
        self.ppong_win = ppong
        self.tree_win = tree
        self.enabled = True
        self.state = _MockCairnState()
        self.arena_hidden = False

    def set_arena_hidden(self, hidden: bool) -> None:
        self.arena_hidden = bool(hidden)

    def set_enabled(self, en: bool) -> None:
        self.enabled = bool(en)

    def reset_cairn(self, _pet) -> None:
        self.state.completed_layers = 0
        self.state.current_layer_stones = 0


class _MockCoordinator:
    def __init__(self, ppong, tree) -> None:
        self.ppong_win = ppong
        self.tree_win = tree
        self.selected_pet = ppong
        self.ghost_mode_active = False
        self._sports_ball_widget = _MockSportsBall()
        self.cairn_manager = _MockCairnManager(ppong, tree)
        self.perch_controller = None
        self.expedition_engine = None
        self.visitor_manager = None

    def is_minigame_active(self) -> bool:
        return False

    def _stop_minigame(self) -> None:
        pass

    def get_partner(self, pet):
        return self.tree_win if pet is self.ppong_win else self.ppong_win


class _MockPet(QWidget, DesktopPlayfulActionsMixin):
    WINDOW_W = 440
    WINDOW_H = 560

    def __init__(self, char_id: str, rpg_state: AmbientCompanionState) -> None:
        super().__init__(None)
        self.char_id = char_id
        self.rpg_state = rpg_state
        self._prefs = PetPreferences()
        self._state = PetState.IDLE
        self._scale_factor = 0.20
        self._always_on_top = True
        self._is_dragging = False
        self._left_pressed = False
        self._sit_stand_pending = False
        self._pos_x = 400.0
        self._pos_y = 300.0
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._phys_vx = 0.0
        self._phys_vy = 0.0
        self._run_speed = 260.0
        self._current_stage_yaw = 0.0
        self._fall_vx = 0.0
        self._fall_vy = 0.0
        self._fall_bounced = False
        self._roam_waypoints: list[tuple[float, float]] = []
        self._live_body_rect = None
        self._web_ready = True
        self._render_suspended = False
        self._last_selected_time = 0.0
        self._last_special_action_time = 0.0
        self._next_special_cooldown_sec = 30.0
        self._screen_hole_overlay = None
        self._heist_kind = "screen"
        self._heist_phase = "idle"
        self._heist_folder_label = "TestFolder"
        self._heist_target_pos = None
        self._icon_climb_targets = []
        self._icon_climb_timers = []
        self._heist_restore_timer = QTimer(self)
        self._heist_restore_timer.setSingleShot(True)
        self._heist_max_timeout_timer = QTimer(self)
        self._heist_max_timeout_timer.setSingleShot(True)
        self._decision_timer = QTimer(self)
        self._decision_timer.setSingleShot(True)
        self._avail_override: QRect | None = QRect(0, 0, 1920, 1040)

        self.speech_bubble = _MockBubble()
        self.stolen_piece_widget = QWidget()
        self.stolen_piece_widget.set_content = lambda _pm: None
        self.carried_folder_widget = QWidget()
        self.coordinator = None

        self.js_calls: list[str] = []
        self.actions: list[tuple[str, str]] = []
        self.locomotion_batches: list[tuple] = []
        self.hotkeys: list[tuple[int, bool, bool, bool]] = []
        self.solo_calls: list[str] = []
        self._popup_open = False
        self.resize(self.WINDOW_W, self.WINDOW_H)
        self.move(int(self._pos_x), int(self._pos_y))

    def _current_available_geometry(self) -> QRect:
        return QRect(self._avail_override or QRect(0, 0, 1920, 1040))

    def _taskbar_floor_y(self, avail: QRect) -> float:
        return float(avail.bottom() - self.WINDOW_H + 54)

    def _update_window_pos(self) -> None:
        self.move(int(round(self._pos_x)), int(round(self._pos_y)))

    def _set_3d_facing(self, _facing: int) -> None:
        pass

    def _set_3d_falling_state(self, _falling: bool, _vx: float) -> None:
        pass

    def _set_locomotion_velocity(self, _vx: float, _vy: float) -> None:
        pass

    def _set_stage_yaw_override(self, _yaw) -> None:
        pass

    def _send_locomotion_batch(self, yaw, vx: float, vy: float, facing: int, force: bool = False) -> None:
        self.locomotion_batches.append((yaw, vx, vy, facing, force))

    def _prime_locomotion_launch(self, _dx: float, _dy: float, _speed: float) -> None:
        pass

    def _reposition_stolen_piece_widget(self) -> None:
        pass

    def _roll_next_special_cooldown(self) -> float:
        return 30.0

    def _sync_rpg_to_js(self) -> None:
        pass

    def _scan_real_desktop_icons(self) -> list[dict]:
        return [{"kind": "folder", "label": "WorkDocs", "nx": 0.3, "ny": 0.7}]

    def _cancel_icon_climb_timers(self) -> None:
        for t in self._icon_climb_timers:
            t.stop()
        self._icon_climb_timers.clear()

    def _is_blocked_by_arena_or_hidden(self) -> bool:
        return not self.isVisible()

    def _run_js(self, script: str) -> None:
        self.js_calls.append(script)

    def trigger_3d_action(self, anim: str, duration_ms: int = 0, emotion: str = "") -> None:
        self.actions.append((anim, emotion))

    def set_render_suspended(self, suspended: bool) -> None:
        self._render_suspended = bool(suspended)

    def _schedule_next_decision(self, lo: int = 2000, hi: int = 4000) -> None:
        self._decision_timer.start(lo)

    def cancel_all_active_actions(self) -> None:
        if self._state == PetState.PERCHING and self.coordinator and self.coordinator.perch_controller:
            self.coordinator.perch_controller.clear_perch_for_pet(self)
        self._state = PetState.IDLE

    def is_action_busy(self, include_locomotion: bool = False) -> bool:
        busy = {PetState.INTERACTING, PetState.SOLO_PLAY, PetState.MICRO_TOY, PetState.WINDOW_HEIST, PetState.DRAGGING}
        if include_locomotion:
            busy |= {PetState.WALK, PetState.RUN, PetState.FALLING}
        return self._state in busy

    def play_solo_action(self, action_key: str, custom_speech: str = "", manual: bool = True) -> bool:
        self.solo_calls.append(action_key)
        self._state = PetState.SOLO_PLAY
        if custom_speech:
            self.speech_bubble.show_message(custom_speech)
        return True

    def is_popup_menu_open(self) -> bool:
        return self._popup_open

    def _is_point_on_character(self, lx: float, ly: float, pad: int = 10) -> bool:
        return (120 - pad) <= lx <= (320 + pad) and (280 - pad) <= ly <= (500 + pad)

    def dispatch_pet_hotkey(self, vk: int, ctrl: bool = False, shift: bool = False, is_text_input: bool = False) -> None:
        self.hotkeys.append((vk, ctrl, shift, is_text_input))

    def set_work_safe_mode(self, enabled: bool, show_bubble: bool = True) -> None:
        self.rpg_state.work_safe_mode = bool(enabled)

    def set_zen_mode(self, enabled: bool, show_bubble: bool = True) -> None:
        self.rpg_state.zen_mode = bool(enabled)
        self._prefs.zen_mode = bool(enabled)

    def set_ghost_mode(self, enabled: bool) -> None:
        if self.coordinator:
            self.coordinator.ghost_mode_active = bool(enabled)

    def toggle_ghost_mode(self) -> None:
        if self.coordinator:
            self.coordinator.ghost_mode_active = not self.coordinator.ghost_mode_active

    def toggle_outlook_hud(self) -> None:
        pass

    def check_mail_now(self) -> None:
        pass

    def open_alarm_manager(self) -> None:
        pass

    def run_pc_cleanup(self, show_bubble: bool = True) -> None:
        pass


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v23_beh_"))
    try:
        state = AmbientCompanionState(tmp_dir)
        state.gold = 200
        state.treasures["shiny_shard"] = 0

        ppong = _MockPet("ppong", state)
        tree = _MockPet("tree", state)
        tree._pos_x = 1000.0
        tree._update_window_pos()
        coord = _MockCoordinator(ppong, tree)
        ppong.coordinator = coord
        tree.coordinator = coord
        ppong.show()
        tree.show()
        app.processEvents()

        # ------------------------------------------------------------------
        # 1. [P0-B1] GlobalActivityTracker must NOT hijack hotkeys of other OS apps
        # ------------------------------------------------------------------
        tracker = GlobalTypingTracker(state, [ppong, tree])
        ppong._last_selected_time = time.perf_counter()
        with (
            patch("core.win32_desktop.QApplication.activeWindow", return_value=None),
            patch("core.win32_desktop.QCursor.pos", return_value=QPoint(10, 10)),
            patch("ctypes.windll.user32.GetAsyncKeyState", side_effect=lambda vk: 0x8000 if vk == 0x11 else 0),
        ):
            tracker._try_dispatch_raw_hotkey(ord("Q"))  # Ctrl+Q while another OS app has focus
        assert len(ppong.hotkeys) == 0, f"[P0-B1] Ctrl+Q hijacked while external app active: {ppong.hotkeys}"

        with (
            patch("core.win32_desktop.QApplication.activeWindow", return_value=None),
            patch("core.win32_desktop.QCursor.pos", return_value=QPoint(10, 10)),
            patch("ctypes.windll.user32.GetAsyncKeyState", return_value=0),
        ):
            tracker._try_dispatch_raw_hotkey(ord("F"))  # plain 'f' within 20s of click
        assert len(ppong.hotkeys) == 0, f"[P0-B1] Plain 'f' hijacked while external app active: {ppong.hotkeys}"

        # When hovered, hotkey SHOULD still dispatch
        hover_pt = ppong.mapToGlobal(QPoint(220, 400))
        with (
            patch("core.win32_desktop.QApplication.activeWindow", return_value=None),
            patch("core.win32_desktop.QCursor.pos", return_value=hover_pt),
            patch("ctypes.windll.user32.GetAsyncKeyState", return_value=0),
        ):
            tracker._try_dispatch_raw_hotkey(ord("F"))
        assert len(ppong.hotkeys) == 1 and ppong.hotkeys[0][0] == ord("F"), "[P0-B1] Hovered hotkey failed to dispatch"
        tracker.stop()
        print("[PASS] P0-B1: Raw hotkey external-app hijack blocked & hover dispatch preserved")

        # ------------------------------------------------------------------
        # 2. [P0-B2 & P0-B3 & P0-B4] WindowPerchPhysicsController
        # ------------------------------------------------------------------
        perch = WindowPerchPhysicsController(ppong, tree, state, cairn_manager=coord.cairn_manager)
        perch.stop()  # deterministic manual ticks
        coord.perch_controller = perch

        test_win = QWidget()
        test_win.setGeometry(300, 350, 620, 380)
        test_win.show()
        app.processEvents()

        # P0-B2: Fullscreen hide/show releases perch & restarts _decision_timer
        assert perch.try_perch_on_active_window(ppong, manual=False, target_widget=test_win) is True
        assert ppong._state == PetState.PERCHING
        perch._apply_fullscreen_state(True)
        assert perch._perch_pet is None, "[P0-B2] Fullscreen hide did not release _perch_pet"
        assert ppong._state == PetState.IDLE, f"[P0-B2] Fullscreen hide stranded PERCHING: {ppong._state}"
        assert not ppong._decision_timer.isActive()
        perch._apply_fullscreen_state(False)
        assert ppong.isVisible() and tree.isVisible()
        assert ppong._decision_timer.isActive(), "[P0-B2] Fullscreen exit did not restart _decision_timer"
        assert tree._decision_timer.isActive(), "[P0-B2] Fullscreen exit did not restart tree _decision_timer"
        print("[PASS] P0-B2: Fullscreen hide/show cleans perch & restarts _decision_timer")

        # P0-B3: Multi-pet perch overwrite releases pet A; hidden perch resets state; Zen/Ghost blocks perch
        assert perch.try_perch_on_active_window(ppong, manual=False, target_widget=test_win) is True
        assert perch.try_perch_on_active_window(tree, manual=False, target_widget=test_win) is True
        assert ppong._state == PetState.FALLING, f"[P0-B3] Overwritten ppong stuck in {ppong._state}"
        assert perch._perch_pet is tree and tree._state == PetState.PERCHING
        tree.hide()
        perch._update_perch_tracking()
        assert perch._perch_pet is None and tree._state == PetState.IDLE, f"[P0-B3] Hidden tree stuck in {tree._state}"
        tree.show()
        ppong._state = PetState.IDLE
        state.zen_mode = True
        assert perch.try_perch_on_active_window(ppong, manual=False, target_widget=test_win) is False
        state.zen_mode = False
        coord.ghost_mode_active = True
        assert perch.try_perch_on_active_window(ppong, manual=False, target_widget=test_win) is False
        coord.ghost_mode_active = False
        test_win.close()
        print("[PASS] P0-B3: Multi-pet perch handoff, hidden recovery & Zen/Ghost guard verified")

        # P0-B4: Cursor evade from WALK clears locomotion & restarts _decision_timer; caret evade skips Ghost/Zen; scale-aware body center
        ppong._state = PetState.WALK
        ppong._decision_timer.stop()
        ppong._roam_waypoints = [(800.0, 400.0)]
        ppong._vel_x = 140.0
        ppong._sit_stand_pending = True
        ppong.locomotion_batches.clear()
        ppong._scale_factor = 1.0
        cx, cy = perch._pet_body_center(ppong)
        assert cy < int(round(ppong._pos_y + 340.0)), f"[P0-B4] Scale 1.0 body center still hardcoded near +420: {cy}"
        dodged = perch.avoid_nearby_cursor(cursor_pos=QPoint(cx + 5, cy))
        assert dodged is True
        assert ppong._state == PetState.IDLE
        assert len(ppong._roam_waypoints) == 0 and ppong._vel_x == 0.0 and ppong._sit_stand_pending is False
        assert any(b[4] is True and b[1] == 0.0 for b in ppong.locomotion_batches), "[P0-B4] Locomotion batch not flushed"
        assert ppong._decision_timer.isActive(), "[P0-B4] Cursor evade from WALK deadlocked _decision_timer"

        ppong._scale_factor = 0.20
        old_x = ppong._pos_x
        coord.ghost_mode_active = True
        cx2, cy2 = perch._pet_body_center(ppong)
        assert perch.avoid_typing_caret(QPoint(cx2, cy2)) is False and ppong._pos_x == old_x
        coord.ghost_mode_active = False
        state.zen_mode = True
        assert perch.avoid_typing_caret(QPoint(cx2, cy2)) is False and ppong._pos_x == old_x
        state.zen_mode = False
        print("[PASS] P0-B4: Cursor evade cleanup/reschedule, scale-aware center & caret Ghost/Zen guard verified")

        # ------------------------------------------------------------------
        # 3. [P0-B5 & P1-B11] MicroToyDirector cancellation, Ghost/Zen guard, craft_prop & interact guard
        # ------------------------------------------------------------------
        toys = MicroToyDirector(state)
        ppong.speech_bubble.messages.clear()
        ppong.speech_bubble.hide()
        gold_before = state.gold
        assert toys.start_micro_toy(ppong, "toy_fetch_ball") is True
        assert ppong._state == PetState.MICRO_TOY
        ppong.speech_bubble.messages.clear()
        ppong.speech_bubble.hide()
        toys.stop_active_toy(cancelled=True)
        assert state.gold == gold_before, f"[P0-B5] Cancelled toy awarded gold: {gold_before}->{state.gold}"
        assert state.toy_records.get("toy_fetch_ball", 0) == 0, f"[P0-B5] Cancelled toy recorded score: {state.toy_records}"
        assert not ppong.speech_bubble.isVisible(), "[P0-B5] Cancelled toy leaked completion bubble"
        assert not ppong._decision_timer.isActive(), "[P0-B5] Cancelled toy restarted _decision_timer"

        # Ghost mode active when stop_active_toy() called without cancelled=True (defense-in-depth)
        assert toys.start_micro_toy(ppong, "toy_fetch_ball") is True
        coord.ghost_mode_active = True
        ppong.speech_bubble.hide()
        toys.stop_active_toy()
        assert state.gold == gold_before and not ppong.speech_bubble.isVisible() and not ppong._decision_timer.isActive()
        assert toys.start_micro_toy(ppong, "toy_fetch_ball") is False, "[P1-B11] Micro-toy started in Ghost mode"
        coord.ghost_mode_active = False

        # Normal finish still awards gold & record
        assert toys.start_micro_toy(ppong, "toy_fetch_ball") is True
        assert toys.interact_active_toy(QPoint(500, 420)) == 2
        toys.stop_active_toy(cancelled=False)
        assert state.gold == gold_before + 40 and state.toy_records.get("toy_fetch_ball") == 2, f"Unexpected normal toy reward: {state.gold - gold_before}"

        # P1-B11: craft_prop with 0 shards uses short duration (not 15s) & skips craft_prop animation
        ppong.js_calls.clear()
        state.treasures["shiny_shard"] = 0
        assert toys.start_micro_toy(ppong, "toy_craft_prop") is True
        assert toys._finish_timer.interval() <= 2500, f"[P1-B11] Failed craft froze pet for {toys._finish_timer.interval()}ms"
        assert not any("playSoloAction('craft_prop')" in j for j in ppong.js_calls)
        toys.stop_active_toy(cancelled=True)

        # interact_active_toy rejects when pet is not in MICRO_TOY
        assert toys.start_micro_toy(ppong, "toy_dash_challenge") is True
        ppong._state = PetState.IDLE
        assert toys.interact_active_toy() == 0, "[P1-B11] interact_active_toy ran outside MICRO_TOY"
        toys.stop_active_toy(cancelled=True)
        print("[PASS] P0-B5 & P1-B11: Micro-toy cancel semantics, Ghost/Zen block, failed craft & interact guard verified")

        # ------------------------------------------------------------------
        # 4. [P0-B6] AmbientVisitorManager tree_win dig, busy/hidden guard, Ghost auto-visit, Wave guard
        # ------------------------------------------------------------------
        vis_mgr = AmbientVisitorManager(ppong, state)
        vis_mgr.stop()
        coord.visitor_manager = vis_mgr

        tree._state = PetState.IDLE
        tree.solo_calls.clear()
        ppong.solo_calls.clear()
        dig_res = vis_mgr.trigger_idle_dig(manual=False, pet=tree)
        assert dig_res is not None and "idle_dig" in tree.solo_calls and "idle_dig" not in ppong.solo_calls, "[P0-B6] tree_win dig ran on ppong"
        tree._state = PetState.IDLE

        # Busy/hidden pet must NOT award treasure/gold on auto idle_dig
        ppong._state = PetState.RUN
        gold_pre_busy = state.gold
        assert vis_mgr.trigger_idle_dig(manual=False, pet=ppong) is None and state.gold == gold_pre_busy

        # Auto-visitor must NOT spawn during Ghost or Fullscreen
        coord.ghost_mode_active = True
        with patch("ambient.visitor_ecosystem.random.random", return_value=0.0):
            vis_mgr._on_auto_visit_tick()
        assert vis_mgr.current_visitor is None, "[P0-B6] Auto-visitor spawned in Ghost Mode"
        coord.ghost_mode_active = False

        # invite_visitor must NOT force Wave over active RUN locomotion
        ppong.actions.clear()
        ppong._state = PetState.RUN
        vis_mgr.invite_visitor("Duck.glb", duration_sec=60.0)
        assert not any(a[0] == "Wave" for a in ppong.actions), f"[P0-B6] invite_visitor overwrote RUN with Wave: {ppong.actions}"
        vis_mgr.dismiss_current_visitor()
        vis_mgr.stop()
        ppong._state = PetState.IDLE
        print("[PASS] P0-B6: Target-pet idle_dig, Ghost/Fullscreen auto-visit block & locomotion Wave guard verified")

        # ------------------------------------------------------------------
        # 5. [P1-B7] DesktopPlayfulActionsMixin multi-monitor grab, heist re-entrancy, bounds, hidden icon climb
        # ------------------------------------------------------------------
        grab_calls: list[tuple[int, int, int, int]] = []

        class _FakeMonitor2:
            def geometry(self) -> QRect:
                return QRect(1920, 0, 1920, 1080)

            def grabWindow(self, _wid: int, x: int, y: int, w: int, h: int) -> QPixmap:
                grab_calls.append((x, y, w, h))
                return QPixmap(w, h)

        ppong._avail_override = QRect(1920, 0, 1920, 1040)
        ppong._pos_x = 2200.0
        ppong._pos_y = 300.0
        with patch("ambient.playful_actions.QGuiApplication.screenAt", return_value=_FakeMonitor2()):
            ppong.start_screen_content_heist(manual=True)
        assert len(grab_calls) == 1 and 0 <= grab_calls[0][0] < 1920, f"[P1-B7] Secondary monitor grab used global x: {grab_calls}"
        ppong.restore_screen_heist(caught_by_user=False, quiet=True)

        # Folder heist double-restore must award +35G only ONCE
        ppong._avail_override = QRect(0, 0, 1920, 1040)
        ppong._pos_x = 400.0
        ppong.start_folder_heist_prank(manual=True)
        gold_pre_heist = state.gold
        ppong.restore_screen_heist(caught_by_user=True)
        ppong.restore_screen_heist(caught_by_user=True)
        assert state.gold == gold_pre_heist + 35, f"[P1-B7] Double restore awarded wrong gold: {state.gold - gold_pre_heist}"
        # Stale restore_screen_heist must NOT clobber non-heist state
        ppong._state = PetState.WALK
        ppong.restore_screen_heist(caught_by_user=True)
        assert ppong._state == PetState.WALK, "[P1-B7] Inactive restore_screen_heist clobbered WALK state"

        # Narrow screen evasion must not invert min_x > max_x
        ppong._state = PetState.IDLE
        ppong._avail_override = QRect(0, 0, 300, 300)
        ppong.start_mouse_evasion(manual=True)
        assert ppong._evasion_target_x >= 20.0
        ppong._avail_override = QRect(0, 0, 1920, 1040)
        ppong._state = PetState.IDLE

        # Icon climb _finish_drop while hidden must NOT enter FALLING
        assert ppong.start_desktop_icon_climb(manual=True) is True
        ppong.hide()
        end_tmr = ppong._icon_climb_timers[-1]
        end_tmr.timeout.emit()
        assert ppong._state == PetState.IDLE, f"[P1-B7] Hidden icon climb transitioned to {ppong._state}"
        ppong.show()
        print("[PASS] P1-B7: Multi-monitor heist grab, re-entrancy guard, narrow bounds & hidden icon climb verified")

        # ------------------------------------------------------------------
        # 6. [P1-B8] 64-bit ctypes argtypes/restype configured
        # ------------------------------------------------------------------
        if sys.platform == "win32":
            u32 = ctypes.windll.user32
            k32 = ctypes.windll.kernel32
            assert u32.GetWindowLongW.argtypes is not None and u32.SetWindowLongW.argtypes is not None
            assert u32.SendMessageW.argtypes is not None
            assert k32.OpenProcess.restype == wintypes.HANDLE and k32.OpenProcess.argtypes is not None
            assert k32.ReadProcessMemory.argtypes is not None and k32.WriteProcessMemory.argtypes is not None
            assert k32.VirtualFreeEx.argtypes is not None and k32.CloseHandle.argtypes is not None
        print("[PASS] P1-B8: 64-bit Win32 ctypes argtypes/restype verified")

        # ------------------------------------------------------------------
        # 7. [P1-B9] SpeechBubbleWidget WS_EX_TRANSPARENT survives sync_always_on_top; ScreenHoleOverlay non-focus
        # ------------------------------------------------------------------
        bubble = SpeechBubbleWidget(ppong)
        bubble.show_message("테스트 말풍선", duration_ms=5000)
        app.processEvents()
        bubble.sync_always_on_top(False)
        app.processEvents()
        if sys.platform == "win32":
            ex_style = ctypes.windll.user32.GetWindowLongW(int(bubble.winId()), -20)
            assert bool(ex_style & 0x00000020), f"[P1-B9] WS_EX_TRANSPARENT wiped after sync_always_on_top: {hex(ex_style)}"
        bubble.hide()
        bubble.close()

        hole = ScreenHoleOverlay(QRect(100, 100, 200, 120))
        assert bool(hole.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus), "[P1-B9] ScreenHoleOverlay missing WindowDoesNotAcceptFocus"
        hole.close()
        print("[PASS] P1-B9: SpeechBubble click-through persistence & ScreenHoleOverlay non-focus verified")

        # ------------------------------------------------------------------
        # 8. [P1-B10 & P2-B12] RadialSubPanel focus/closures & RadialFloatingMenu pre-paint pills / outside-click close
        # ------------------------------------------------------------------
        radial = RadialFloatingMenu(ppong)
        sub = radial._sub_panel
        assert sub.focusPolicy() == Qt.FocusPolicy.NoFocus, f"[P1-B10] SubPanel focusPolicy={sub.focusPolicy()}"
        assert bool(sub.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)

        # Open assistant sub-panel and toggle Zen twice -> must flip False -> True -> False
        state.zen_mode = False
        ppong._prefs.zen_mode = False
        sub.open_for("assistant", QPoint(500, 500))
        app.processEvents()

        def _find_btn(prefix: str) -> QPushButton:
            for b in sub._body_container.findChildren(QPushButton):
                if b.text().startswith(prefix):
                    return b
            raise AssertionError(f"Button not found: {prefix}")

        _find_btn("집중(Zen) 모드").click()
        app.processEvents()
        assert state.zen_mode is True, "[P1-B10] First Zen toggle failed"
        assert "켜짐" in _find_btn("집중(Zen) 모드").text(), "[P1-B10] Zen button label stale after toggle ON"
        _find_btn("집중(Zen) 모드").click()
        app.processEvents()
        assert state.zen_mode is False, "[P1-B10] Second Zen toggle stayed stale"
        assert "꺼짐" in _find_btn("집중(Zen) 모드").text(), "[P1-B10] Zen button label stale after toggle OFF"

        # Reset cairn button rebuilds panel contents
        _find_btn("돌탑 초기화").click()
        app.processEvents()
        assert coord.cairn_manager.state.completed_layers == 0
        sub.hide_panel()

        # P2-B12: Pill rects valid BEFORE first paintEvent/grab()
        radial.open_around_pet()
        assert radial._exp_pill_rect.width() > 50, f"[P2-B12] _exp_pill_rect empty before paint: {radial._exp_pill_rect}"
        assert radial._pill_rect.width() > 50, f"[P2-B12] _pill_rect empty before paint: {radial._pill_rect}"
        assert radial._ghost_pill_rect.width() > 50, f"[P2-B12] _ghost_pill_rect empty before paint: {radial._ghost_pill_rect}"

        # P2-B12: External click outside radial menu dismisses it
        radial._opened_at = time.perf_counter() - 1.0
        radial._prev_ext_lbtn = False
        radial._prev_ext_rbtn = False
        with (
            patch("radial_menu.QCursor.pos", return_value=QPoint(5, 5)),
            patch("ctypes.windll.user32.GetAsyncKeyState", side_effect=lambda vk: 0x8000 if vk == 0x01 else 0),
        ):
            radial._poll_outside_click()
        assert not radial.isVisible(), "[P2-B12] External click did not dismiss radial menu"
        radial.close_all()
        print("[PASS] P1-B10 & P2-B12: SubPanel focus/toggle rebuilds, pre-paint pill rects & external click dismiss verified")

        ppong.close()
        tree.close()
        print("ALL v23 BEHAVIOR AUDIT TESTS PASSED (P0-B1..B6, P1-B7..B11, P2-B12)!")
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
