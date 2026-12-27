"""Desktop playful action starters mixin extracted from main.py for lean modularity."""

from __future__ import annotations

import math
import random
import time
from typing import Optional

from PyQt6.QtCore import QPoint, QPointF, QRect, QTimer
from PyQt6.QtGui import QCursor, QGuiApplication

from core.state import PetState
from ui.overlays import ScreenHoleOverlay, SpiderWebOverlay


class DesktopPlayfulActionsMixin:
    """Mixin providing playful desktop behaviors (spider swing, hide-and-seek, heist, roam, evade, doodle, flight)."""

    def start_spider_swing(self, manual: bool = True) -> None:
        """Shoots a thin dark silk web to the upper ceiling and swings across the desktop in realistic
        gravity-driven Spider-Man circular pendulum arcs before a smooth parabolic landing!"""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()
        self._spider_total_swings = random.randint(2, 3)
        self._spider_current_swing = 1
        avail = self._current_available_geometry()
        mid_x = (avail.left() + avail.right() - self.WINDOW_W) / 2.0
        self._spider_dir = 1.0 if self._pos_x <= mid_x else -1.0
        self._setup_spider_swing_segment()
        self._state = PetState.SPIDER_SWING
        self.trigger_3d_action("Jump")
        self.speech_bubble.show_message(
            f"🕸️ 거미줄 스윙 출발! 원호를 그리며 {self._spider_total_swings}연속 이동!",
            duration_ms=2400,
        )

    def _setup_spider_swing_segment(self) -> None:
        avail = self._current_available_geometry()
        floor_y = self._taskbar_floor_y(avail)
        self._spider_floor_y = floor_y
        self._spider_phase = "swing"
        self._spider_t = 0.0
        self._spider_seg_dur = random.uniform(1.18, 1.38)

        hand_anchor = getattr(self, "_live_hand_anchor", None)
        if hand_anchor is not None:
            hx, hy = float(hand_anchor[0]), float(hand_anchor[1])
        else:
            hx = float(self.WINDOW_W // 2)
            hy = float(469.1 - 150.0 * max(0.10, self._scale_factor))
        self._spider_hand_offset = (hx, hy)

        min_win_x = float(avail.left() + 24)
        max_win_x = float(max(avail.left() + 80, avail.right() - self.WINDOW_W - 24))

        if self._spider_dir > 0 and self._pos_x > (max_win_x - 320.0):
            self._spider_dir = -1.0
        elif self._spider_dir < 0 and self._pos_x < (min_win_x + 320.0):
            self._spider_dir = 1.0

        h0_x = self._pos_x + hx
        h0_y = self._pos_y + hy

        anchor_y = float(avail.top() + 8)
        lead_span = random.uniform(215.0, 295.0) * self._spider_dir
        anchor_x = max(float(avail.left() + 140), min(float(avail.right() - 140), h0_x + lead_span))
        if abs(anchor_x - h0_x) < 95.0:
            self._spider_dir = -self._spider_dir
            anchor_x = max(
                float(avail.left() + 140),
                min(float(avail.right() - 140), h0_x + 250.0 * self._spider_dir),
            )

        dx0 = h0_x - anchor_x
        dy0 = max(65.0, h0_y - anchor_y)
        l_start = math.hypot(dx0, dy0)
        theta_start = math.atan2(dx0, dy0)

        max_safe_l = max(140.0, (floor_y + hy - 22.0) - anchor_y)
        l_arc = min(l_start * 0.90, max_safe_l * random.uniform(0.76, 0.89))

        raw_theta_end = self._spider_dir * random.uniform(0.62, 0.80)
        max_hand_x = max_win_x + hx
        min_hand_x = min_win_x + hx
        if self._spider_dir > 0:
            max_sin = min(0.84, max(0.22, (max_hand_x - anchor_x) / max(1.0, l_arc)))
            theta_end = min(raw_theta_end, math.asin(max_sin))
        else:
            min_sin = max(-0.84, min(-0.22, (min_hand_x - anchor_x) / max(1.0, l_arc)))
            theta_end = max(raw_theta_end, math.asin(min_sin))

        self._spider_anchor_global = QPointF(anchor_x, anchor_y)
        self._spider_l_start = l_start
        self._spider_l_arc = l_arc
        self._spider_theta_start = theta_start
        self._spider_theta_end = theta_end

        init_yaw = 1.24 * self._spider_dir
        self._current_stage_yaw = init_yaw
        self._send_locomotion_batch(init_yaw, self._spider_dir * 160.0, 0.0, int(self._spider_dir), force=True, snap=True)
        if self._spider_overlay is None:
            self._spider_overlay = SpiderWebOverlay()

    def start_hide_and_seek(self, manual: bool = True) -> None:
        """Hides body behind the taskbar edge, peeking with eyes and horn, and emerges automatically after a timer if not found!"""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()
        avail = self._current_available_geometry()
        self._peek_normal_y = self._taskbar_floor_y(avail)
        self._pos_y = self._peek_normal_y
        self._peek_depth = 0.0
        self._peek_revealed = False
        self._peek_start_time = time.perf_counter()
        self._peek_max_duration = random.uniform(7.5, 10.5)
        self._state = PetState.HIDE_AND_SEEK
        self.speech_bubble.show_message("나 찾아봐라~ 3초 센다! 1, 2, 3... 쏙! 🙈", duration_ms=2600)

    def start_screen_content_heist(self, manual: bool = True) -> None:
        """Captures desktop slice with ScreenHoleOverlay and sprints away with it before restoring."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()

        avail = self._current_available_geometry()
        center_pt = QPoint(int(self._pos_x + self.WINDOW_W * 0.5), int(self._pos_y + 260))
        screen = QGuiApplication.screenAt(center_pt) or QGuiApplication.primaryScreen()
        sgeo = screen.geometry()

        gw, gh = 220, 140
        gx = max(avail.left() + 40, min(avail.right() - gw - 40, int(self._pos_x + (self.WINDOW_W - gw) // 2)))
        gy = max(avail.top() + 60, min(avail.bottom() - gh - 80, int(self._pos_y + 140)))
        grab_rect = QRect(gx, gy, gw, gh)

        captured_pixmap = screen.grabWindow(0, gx - sgeo.x(), gy - sgeo.y(), gw, gh)

        if self._screen_hole_overlay is not None:
            try:
                self._screen_hole_overlay.close()
            except Exception:
                pass
            self._screen_hole_overlay = None

        self._screen_hole_overlay = ScreenHoleOverlay(grab_rect)
        self._screen_hole_overlay.hole_clicked.connect(lambda: self.restore_screen_heist(caught_by_user=True))
        self._screen_hole_overlay.show()

        self.stolen_piece_widget.set_content(captured_pixmap)
        self._reposition_stolen_piece_widget()
        self.stolen_piece_widget.show()
        self.stolen_piece_widget.raise_()

        self._state = PetState.WINDOW_HEIST
        self._heist_kind = "screen"
        self._heist_phase = "flee"
        self._heist_progress = 0.0
        self._heist_start_time = time.perf_counter()
        self._heist_duration = random.uniform(10.0, 15.0)

        self._heist_waypoints = self._generate_2d_desktop_waypoints(random.randint(4, 7))
        if self._heist_waypoints:
            hx0, hy0 = self._heist_waypoints[0]
            hdx, hdy = hx0 - self._pos_x, hy0 - self._pos_y
            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            self._prime_locomotion_launch(hdx, hdy, (self._run_speed * 1.0) * scale_mult)

        self.trigger_3d_action("Run", emotion="excited")
        self._run_js("typeof window.setWindowHeistState === 'function' && window.setWindowHeistState(true, '화면 조각 🪟');")
        self.speech_bubble.show_message("헤헤! 바탕화면 한 조각 훔쳤다~! 잡아봐라~!! 🪟💨", duration_ms=3500)

        self._heist_restore_timer.start(int(self._heist_duration * 1000))
        self._heist_max_timeout_timer.start(25000)

    def start_folder_heist_prank(self, manual: bool = True) -> None:
        """Scans real desktop folders/icons, picks one up with CarriedFolderWidget, and sprints around."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()

        icons = self._scan_real_desktop_icons()
        folders = [it for it in icons if it.get("kind") == "folder"] or icons
        avail = self._current_available_geometry()
        min_x = float(avail.left() + 24)
        max_x = float(max(avail.left() + 40, avail.right() - self.WINDOW_W - 24))
        min_y = float(avail.top() + 30)
        max_y = float(self._taskbar_floor_y(avail))

        if folders:
            picked = random.choice(folders)
            folder_label = str(picked.get("label") or "📁 비밀폴더")
            nx = float(picked.get("nx", 0.5))
            ny = float(picked.get("ny", 0.5))
            target_x = max(min_x, min(max_x, avail.left() + nx * avail.width() - self.WINDOW_W * 0.5))
            target_y = max(min_y, min(max_y, avail.top() + (1.0 - ny) * avail.height() - 320.0))
        else:
            folder_label = "📁 내 바탕화면 폴더"
            target_x = max(min_x, min(max_x, self._pos_x + random.choice([-220.0, 220.0])))
            target_y = max(min_y, min(max_y, self._pos_y - 80.0))

        self._heist_kind = "folder"
        self._heist_phase = "run_to_folder"
        self._heist_folder_label = folder_label
        self._heist_target_pos = (target_x, target_y)
        self._heist_start_time = time.perf_counter()
        self._heist_duration = random.uniform(12.0, 16.0)
        self._heist_waypoints = self._generate_2d_desktop_waypoints(random.randint(4, 6))
        self._state = PetState.WINDOW_HEIST

        dx, dy = target_x - self._pos_x, target_y - self._pos_y
        scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
        self._prime_locomotion_launch(dx, dy, (self._run_speed * 1.05) * scale_mult)
        self.trigger_3d_action("Run", emotion="excited")
        self.speech_bubble.show_message(
            f"후후... 바탕화면 [{folder_label}] 발견! 몰래 들고 도망가야지~! 📁🐾",
            duration_ms=2600,
        )
        self._heist_restore_timer.start(int(self._heist_duration * 1000))
        self._heist_max_timeout_timer.start(25000)

    def restore_screen_heist(self, caught_by_user: bool = False, quiet: bool = False) -> None:
        """Restores screen content or stolen desktop folder gracefully and returns to IDLE."""
        has_active_heist = (
            self._state == PetState.WINDOW_HEIST
            or getattr(self, "_heist_phase", "idle") != "idle"
            or self._screen_hole_overlay is not None
            or (hasattr(self, "stolen_piece_widget") and self.stolen_piece_widget.isVisible())
            or (hasattr(self, "carried_folder_widget") and self.carried_folder_widget.isVisible())
        )
        if not has_active_heist:
            return
        was_heist_state = self._state == PetState.WINDOW_HEIST
        was_folder = getattr(self, "_heist_kind", "screen") == "folder"
        folder_label = getattr(self, "_heist_folder_label", "📁 바탕화면 폴더")
        self._heist_restore_timer.stop()
        self._heist_max_timeout_timer.stop()
        self._heist_kind = "screen"
        self._heist_phase = "idle"
        self._heist_target_pos = None

        if self._screen_hole_overlay is not None:
            try:
                self._screen_hole_overlay.close()
            except Exception:
                pass
            self._screen_hole_overlay = None

        if hasattr(self, "stolen_piece_widget"):
            self.stolen_piece_widget.hide()
        if hasattr(self, "carried_folder_widget"):
            self.carried_folder_widget.hide()

        self._run_js("typeof window.setWindowHeistState === 'function' && window.setWindowHeistState(false);")
        self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
        self._current_stage_yaw = 0.0
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._phys_vx = 0.0
        self._phys_vy = 0.0

        if not quiet:
            if was_folder:
                if caught_by_user and hasattr(self, "rpg_state"):
                    self.rpg_state.gold += 35
                    self.rpg_state.save()
                    self._sync_rpg_to_js()
                if caught_by_user:
                    self.trigger_3d_action("Shy", emotion="shy")
                    self.speech_bubble.show_message(
                        f"앗 잡혔다! 헤헤 [{folder_label}] 안전하게 제자리에 돌려놓을게요! 📁💖 (+35G)",
                        duration_ms=4200,
                    )
                else:
                    self.trigger_3d_action("HappySpin", emotion="proud")
                    self.speech_bubble.show_message(
                        f"장난 끝~! [{folder_label}] 제자리에 반짝반짝 정돈해뒀어요! 📁✨",
                        duration_ms=3600,
                    )
            else:
                if caught_by_user:
                    self.trigger_3d_action("Shy", emotion="shy")
                    self.speech_bubble.show_message(
                        "앗 들켰다! 헤헤 장난이었어요~ 원래대로 찰칵 붙여둘게요! 🩹💖",
                        duration_ms=3500,
                    )
                else:
                    self.trigger_3d_action("HappySpin", emotion="proud")
                    self.speech_bubble.show_message(
                        "히히 실컷 구경했으니 다시 제자리에 쏙! 복구 완료! ✨",
                        duration_ms=3500,
                    )

        if was_heist_state:
            self._state = PetState.IDLE
            if not quiet:
                self._schedule_next_decision(2200, 4200)

    def _generate_2d_desktop_waypoints(self, count: int = 4) -> list[tuple[float, float]]:
        """Generates random 2D waypoints spanning full desktop bounds (min_x..max_x, min_y..max_y)."""
        avail = self._current_available_geometry()
        min_x = float(avail.left() + 20)
        max_x = float(max(avail.left() + 30, avail.right() - self.WINDOW_W - 20))
        min_y = float(avail.top() + 30)
        max_y = float(self._taskbar_floor_y(avail))

        pts: list[tuple[float, float]] = []
        curr_x, curr_y = self._pos_x, self._pos_y
        for _ in range(count):
            cand_x, cand_y = curr_x, curr_y
            for _attempt in range(12):
                cand_x = random.uniform(min_x, max_x)
                cand_y = random.uniform(min_y, max_y)
                if math.hypot(cand_x - curr_x, cand_y - curr_y) >= 340.0:
                    break
            pts.append((cand_x, cand_y))
            curr_x, curr_y = cand_x, cand_y
        return pts

    def start_omnidirectional_roam(
        self, mode: str = "walk", duration: Optional[float] = None, manual: bool = False
    ) -> None:
        """Walks or runs across full desktop bounds along randomized 2D waypoints."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()

        self._roam_duration = duration if duration is not None else random.uniform(6.0, 25.0)
        self._roam_start_time = time.perf_counter()
        self._last_tick_time = self._roam_start_time
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._roam_mode = mode
        self._roam_manual = bool(manual)
        self._state = PetState.RUN if mode == "run" else PetState.WALK

        self._roam_waypoints = self._generate_2d_desktop_waypoints(random.randint(3, 6))
        if self._roam_waypoints:
            wx0, wy0 = self._roam_waypoints[0]
            idx0, idy0 = wx0 - self._pos_x, wy0 - self._pos_y
            base_speed = self._run_speed if mode == "run" else self._walk_speed
            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            self._prime_locomotion_launch(idx0, idy0, base_speed * scale_mult)
        self.trigger_3d_action("Run" if mode == "run" else "Walk")

    def _finish_omnidirectional_roam(self) -> None:
        self._roam_waypoints.clear()
        self._roam_duration = 0.0
        self._roam_manual = False
        was_running = self._state == PetState.RUN
        self._state = PetState.IDLE
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._set_locomotion_velocity(0.0, 0.0)
        self._set_stage_yaw_override(None)
        self._current_stage_yaw = 0.0
        self._set_3d_facing(0)

        if random.random() < 0.45:
            arrival_act = "HappySpin" if (was_running and random.random() < 0.5) else random.choice(["Curious", "Wave", "Stretch"])
            self.trigger_3d_action(arrival_act)
            self._schedule_next_decision(2200, 3800)
        else:
            self.trigger_3d_action("Idle")
            self._schedule_next_decision(1800, 3400)

    def _pick_evasion_escape_target(
        self,
        min_x: float,
        max_x: float,
        min_y: float,
        max_y: float,
        cursor_x: float,
        cursor_y: float,
        escape_dist: float,
    ) -> tuple[float, float]:
        """Computes an evasion target that slides out of screen corners/edges instead of pinning in place."""
        pet_c = self.frameGeometry().center()
        dx = float(pet_c.x() - cursor_x)
        dy = float(pet_c.y() - cursor_y)
        dist = max(1.0, math.hypot(dx, dy))
        nx, ny = dx / dist, dy / dist

        raw_tx = max(min_x, min(max_x, self._pos_x + nx * escape_dist))
        raw_ty = max(min_y, min(max_y, self._pos_y + ny * escape_dist))
        if math.hypot(raw_tx - self._pos_x, raw_ty - self._pos_y) >= 140.0:
            return raw_tx, raw_ty

        # Wall/corner blocked: evaluate orthogonal slides & opposite interior points
        span_x = max(0.0, max_x - min_x)
        span_y = max(0.0, max_y - min_y)
        mid_x = min_x + span_x * 0.5
        mid_y = min_y + span_y * 0.5
        candidates = [
            (max(min_x, min(max_x, self._pos_x - nx * escape_dist)), raw_ty),
            (raw_tx, max(min_y, min(max_y, self._pos_y - ny * escape_dist))),
            (max(min_x, min(max_x, self._pos_x - ny * escape_dist)), max(min_y, min(max_y, self._pos_y + nx * escape_dist))),
            (max(min_x, min(max_x, self._pos_x + ny * escape_dist)), max(min_y, min(max_y, self._pos_y - nx * escape_dist))),
            (min_x + span_x * 0.25, max_y),
            (min_x + span_x * 0.75, max_y),
            (mid_x, mid_y),
            (min_x, min_y),
            (max_x, min_y),
        ]
        win_half_w = float(getattr(self, "WINDOW_W", 440)) * 0.5
        win_half_h = float(getattr(self, "WINDOW_H", 560)) * 0.5
        best = (mid_x, mid_y)
        best_score = -1.0
        for cx, cy in candidates:
            move_d = math.hypot(cx - self._pos_x, cy - self._pos_y)
            if move_d < 140.0:
                continue
            cur_d = math.hypot((cx + win_half_w) - cursor_x, (cy + win_half_h) - cursor_y)
            score = cur_d + min(move_d, 360.0) * 0.35
            if score > best_score:
                best_score = score
                best = (cx, cy)
        return best

    def start_mouse_evasion(
        self, mode: str = "velocity", custom_taunt: Optional[str] = None, manual: bool = False
    ) -> None:
        """Dodges fast cursor approaches or initiates playful tag across the desktop."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()

        self._pos_x = float(self.x())
        self._pos_y = float(self.y())
        self._evasion_mode = mode
        self._state = PetState.EVADING
        self._evasion_start_time = time.perf_counter()
        self._last_tick_time = self._evasion_start_time
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._evasion_duration = random.uniform(12.0, 18.0)
        self._last_taunt_time = time.perf_counter()
        self._last_evasion_trigger_time = time.perf_counter()

        cursor = QCursor.pos()
        escape_dist = random.uniform(480.0, 780.0)

        avail = self._current_available_geometry()
        min_x = float(avail.left() + 20)
        max_x = float(max(min_x, avail.right() - self.WINDOW_W - 20))
        min_y = float(avail.top() + 30)
        max_y = float(max(min_y, self._taskbar_floor_y(avail)))

        self._evasion_target_x, self._evasion_target_y = self._pick_evasion_escape_target(
            min_x, max_x, min_y, max_y, float(cursor.x()), float(cursor.y()), escape_dist
        )
        edx0 = self._evasion_target_x - self._pos_x
        edy0 = self._evasion_target_y - self._pos_y
        scale_mult = max(0.55, min(1.22, 0.50 + self._scale_factor * 0.72))
        self._prime_locomotion_launch(edx0, edy0, (self._run_speed * 1.12) * scale_mult)

        self.trigger_3d_action("Run", emotion="excited")
        taunt = custom_taunt or (
            "으악! 엄청 빠르다! 도망쳐~! ⚡💨" if mode == "velocity" else "잡아봐라~ 💨 못 잡겠지롱! 😝"
        )
        self.speech_bubble.show_message(taunt, duration_ms=2500)

    def _finish_mouse_evasion(self, caught: bool) -> None:
        self._state = PetState.IDLE
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._set_locomotion_velocity(0.0, 0.0)
        self._set_stage_yaw_override(None)
        self._current_stage_yaw = 0.0
        self._set_3d_facing(0)

        if caught:
            self.trigger_3d_action("HappySpin", emotion="surprised")
            reward_gold = 70 + getattr(self.rpg_state, "pet_level", 1) * 15
            reward_xp = 40
            bonus_item_text = ""
            if hasattr(self, "rpg_state"):
                self.rpg_state.gold += reward_gold
                leveled = self.rpg_state.add_pet_xp(reward_xp)
                if random.random() < 0.45 and hasattr(self.rpg_state, "record_treasure_dig"):
                    dig = self.rpg_state.record_treasure_dig()
                    bonus_item_text = f" + [{dig['name']}]"
                if leveled:
                    bonus_item_text += f" (🎉 Lv.{self.rpg_state.pet_level} 레벨 업!)"
                self.rpg_state.save()
                self._sync_rpg_to_js()
                if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
                    self.rpg_hub.refresh_ui()
                total_g = self.rpg_state.gold
            else:
                total_g = reward_gold
            msg = (
                f"🏳️ 술래잡기 잡혔다! (+{reward_gold}G, +{reward_xp}XP)\n"
                f"보유 포인트: {total_g:,}G{bonus_item_text} 🎁"
            )
            self.speech_bubble.show_message(msg, duration_ms=3800)
            if hasattr(self, "chat_window"):
                self.chat_window.add_message("pet", msg, "evasion_win")
        else:
            self.trigger_3d_action("Proud", emotion="proud")
            if hasattr(self, "rpg_state"):
                self.rpg_state.gold += 20
                self.rpg_state.add_pet_xp(12)
                self.rpg_state.save()
                self._sync_rpg_to_js()
            self.speech_bubble.show_message(
                f"🏆 끝까지 도망 성공!\n{self.char_display_name} 승리! (+20G)",
                duration_ms=3200,
            )

        self._schedule_next_decision(2400, 4200)

    def start_magic_doodle(self, shape: Optional[str] = None, manual: bool = True) -> None:
        """Draws glowing neon graffiti (heart, star, fireworks festival) reaching across the screen!"""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()
        shapes = ["heart", "star", "fireworks"]
        if shape == "smile":
            shape = "fireworks"
        self._doodle_shape = shape if shape in shapes else random.choice(shapes)
        self._doodle_progress = 0.0
        self._doodle_timer = 0.0
        self._doodle_proud_triggered = False
        self._state = PetState.MAGIC_DOODLE
        self._set_3d_facing(0)
        self.trigger_3d_action("Dance", emotion="excited")
        shape_kr = {"heart": "하트 💖", "star": "별 🌟", "fireworks": "불꽃 축제 🎆"}.get(self._doodle_shape, self._doodle_shape)
        self.speech_bubble.show_message(f"바탕화면에 화려한 마법 [{shape_kr}] 펼치는 중... 🎆✨", duration_ms=2800)

    def start_cursor_steal_prank(self, duration: Optional[float] = None, manual: bool = True) -> None:
        """Mischievous cursor-stealing flight carrying the Windows cursor along with the pet's hands."""
        self.start_superman_fly(duration=duration or random.uniform(7.5, 11.5), manual=manual, force_steal_cursor=True)

    def start_superman_fly(
        self,
        duration: Optional[float] = None,
        manual: bool = True,
        force_steal_cursor: bool = False,
    ) -> None:
        """Extended superhero flight randomized between 8.0 and 20.0 seconds across desktop."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()
        avail = self._current_available_geometry()
        floor_y = self._taskbar_floor_y(avail)
        self._superman_floor_y = floor_y
        self._superman_start_x = self._pos_x
        self._superman_start_y = self._pos_y
        self._superman_duration = duration if duration is not None else random.uniform(8.0, 20.0)
        self._superman_start_time = time.perf_counter()
        self._superman_progress = 0.0
        self._superman_waves = max(2, int(self._superman_duration / 3.8))
        if force_steal_cursor:
            self._superman_mode = 1
        elif manual:
            self._superman_mode = random.choices([1, 0, 2], weights=[75, 15, 10], k=1)[0]
        else:
            self._superman_mode = random.choices([1, 0, 2], weights=[65, 20, 15], k=1)[0]
        self._superman_cursor_released = False
        self._cursor_grabbed = False
        self._cursor_escape_ticks = 0
        self._last_enforced_cursor_pos = None
        self._stolen_cursor_pos = QCursor.pos()
        self._state = PetState.SUPERMAN_FLY

        mid_x = (avail.left() + avail.right() - self.WINDOW_W) / 2.0
        self._superman_dir = 1.0 if self._pos_x < mid_x else -1.0
        self._set_3d_facing(int(self._superman_dir))
        self.trigger_3d_action("WaveJump")
        self._run_js(
            f"typeof window.setSupermanFlyState === 'function' && "
            f"window.setSupermanFlyState(true, 0, {self._superman_mode});"
        )
        if self._superman_mode == 1:
            self.speech_bubble.show_message("쓩~! 🚀 마우스 커서 낚아채러 간다~! (크게 흔들면 놓아줄게!) 🖱️💨", duration_ms=3400)
        elif self._superman_mode == 2:
            self.speech_bubble.show_message("쓩~! 🚀 중요 서류 파일 들고 초고속 비행 출발~!! 📁💨", duration_ms=3200)
        else:
            self.speech_bubble.show_message(
                f"슈퍼맨 {self.char_display_name} 출동! 🚀 {int(self._superman_duration)}초 동안 전방위 무지개 비행 시작!",
                duration_ms=3200,
            )

    def _cancel_icon_climb_timers(self) -> None:
        timers = getattr(self, "_icon_climb_timers", None)
        if not timers:
            return
        for t in timers:
            try:
                t.stop()
                t.deleteLater()
            except Exception:
                pass
        self._icon_climb_timers = []

    def start_desktop_icon_climb(self, manual: bool = True) -> bool:
        """Hops playfully across 2~3 real Windows desktop folders/icons and drops softly back to the taskbar."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return False
        if getattr(getattr(self, "rpg_state", None), "zen_mode", False) or getattr(
            getattr(self, "_prefs", None), "zen_mode", False
        ):
            return False
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return False
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()

        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()

        avail = self._current_available_geometry()
        min_x = float(avail.left() + 18)
        max_x = float(max(avail.left() + 36, avail.right() - self.WINDOW_W - 18))
        min_y = float(avail.top() - 80)
        max_y = float(self._taskbar_floor_y(avail) - 40.0)
        foot_offset = 445.0 - float(getattr(self, "_scale_factor", 0.20)) * 2.0

        icons = self._scan_real_desktop_icons() if hasattr(self, "_scan_real_desktop_icons") else []
        folders = [it for it in icons if it.get("kind") == "folder"]
        others = [it for it in icons if it.get("kind") != "folder"]
        pool = folders + others

        hops: list[tuple[str, float, float]] = []
        if pool:
            chosen = random.sample(pool, k=min(random.choice([2, 3]), len(pool)))
            for it in chosen:
                label = str(it.get("label") or "📁 바탕화면 폴더")
                nx = float(it.get("nx", 0.5))
                ny = float(it.get("ny", 0.5))
                tx = max(min_x, min(max_x, avail.left() + nx * avail.width() - self.WINDOW_W * 0.5))
                ty = max(min_y, min(max_y, avail.top() + (1.0 - ny) * avail.height() - foot_offset))
                hops.append((label, tx, ty))
        if not hops:
            hops = [
                ("📁 바탕화면 폴더", max(min_x, min(max_x, avail.left() + avail.width() * 0.28 - self.WINDOW_W * 0.5)), max(min_y, max_y - 180.0)),
                ("🗂️ 내 문서", max(min_x, min(max_x, avail.left() + avail.width() * 0.52 - self.WINDOW_W * 0.5)), max(min_y, max_y - 120.0)),
            ]

        self._icon_climb_targets = hops
        self._icon_climb_timers = []
        self._state = PetState.INTERACTING

        def _hop_to(idx: int) -> None:
            if self._state != PetState.INTERACTING or self._is_dragging or not self.isVisible():
                return
            label, tx, ty = hops[idx]
            facing = 1 if tx >= self._pos_x else -1
            self._pos_x = tx
            self._pos_y = ty
            self._update_window_pos()
            self._set_3d_facing(facing)
            anim = "Proud" if idx == 0 else ("Wave" if idx == 1 else "Jump")
            self.trigger_3d_action(anim, emotion="excited")
            if idx == 0:
                msg = f"📁 [{label}] 꼭대기 등반 성공!\n잠깐 쉬었다 다음 폴더로 폴짝~ 🐾"
            elif idx == 1:
                msg = f"폴짝! 이번엔 [{label}] 위예요!\n바탕화면 풍경이 한눈에 보여요~ ✨"
            else:
                msg = f"야호! [{label}]까지 3연속 정복!\n이제 바닥으로 안전 착지할게요~ 🪂"
            self.speech_bubble.show_message(msg, duration_ms=2100)

        def _finish_drop() -> None:
            if self._state != PetState.INTERACTING or self._is_dragging:
                return
            self._cancel_icon_climb_timers()
            if not self.isVisible() or self._is_blocked_by_arena_or_hidden():
                self._state = PetState.IDLE
                return
            self._state = PetState.FALLING
            self._fall_vx = 0.0
            self._fall_vy = 16.0
            self._fall_bounced = False
            self._set_3d_facing(0)
            self._set_3d_falling_state(True, 0.0)
            self.trigger_3d_action("Jump", emotion="happy")

        _hop_to(0)
        for i in range(1, len(hops)):
            tmr = QTimer(self)
            tmr.setSingleShot(True)
            tmr.timeout.connect(lambda idx=i: _hop_to(idx))
            tmr.start(2200 * i)
            self._icon_climb_timers.append(tmr)
        end_tmr = QTimer(self)
        end_tmr.setSingleShot(True)
        end_tmr.timeout.connect(_finish_drop)
        end_tmr.start(2200 * len(hops))
        self._icon_climb_timers.append(end_tmr)
        return True
