"""Window-edge perching, drag balance, minimize-fall physics, fullscreen auto-hide, Zen mode & caret avoidance."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import os
import random
import time
from typing import Any, Optional

from PyQt6.QtCore import QEvent, QObject, QPoint, QRect, QTimer
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication, QWidget

from core.state import AmbientCompanionState, PetState
from core.win32_desktop import (
    get_active_typing_caret_point,
    get_perchable_foreground_window,
    get_window_frame_rect,
    is_foreground_fullscreen,
)

# REQ-06.3: Direct menu-less gestures -> v25.pet_juice_trigger + JS juice bridge
PET_JUICE_TRIGGER_TOPIC = "v25.pet_juice_trigger"

DIRECT_GESTURE_PROFILES: dict[str, tuple[str, float, int]] = {
    "click": ("pet_tap", 0.72, 220),
    "pet_click": ("pet_tap", 0.72, 220),
    "tap": ("pet_tap", 0.72, 220),
    "poke": ("pet_tap", 0.72, 220),
    "petting": ("pet_tap", 0.52, 260),
    "mouse_petting": ("pet_tap", 0.52, 260),
    "pet": ("pet_tap", 0.52, 260),
    "stroke": ("pet_tap", 0.52, 260),
    "drag_throw": ("seed_pop", 0.92, 320),
    "throw": ("seed_pop", 0.92, 320),
    "drag": ("seed_pop", 0.85, 300),
    "drop": ("seed_pop", 0.85, 300),
    "window_perch": ("cairn_stack", 0.68, 240),
    "perch": ("cairn_stack", 0.68, 240),
    "perching": ("cairn_stack", 0.68, 240),
}


def _dispatch_pet_js(pet: Any, script: str) -> None:
    if pet is None or not script:
        return
    run_js = getattr(pet, "_run_js", None)
    if callable(run_js):
        try:
            run_js(script)
            return
        except Exception:
            pass
    wv = getattr(pet, "web_view", None)
    if wv is not None and hasattr(wv, "page"):
        try:
            wv.page().runJavaScript(script)
        except Exception:
            pass


def emit_pet_juice_trigger(
    pet: Any,
    gesture: str,
    intensity: float = 1.0,
    *,
    event_bus: Optional[Any] = None,
    volume_override: Optional[float] = None,
) -> dict[str, Any]:
    """Emits v25.pet_juice_trigger and invokes JS triggerSquash/playJuiceSfx safely via json.dumps."""
    key = str(gesture or "click").strip().lower()
    sfx_key, base_intensity, duration_ms = DIRECT_GESTURE_PROFILES.get(key, DIRECT_GESTURE_PROFILES["click"])
    clamped_scale = max(0.0, min(1.0, float(intensity)))
    squash_intensity = round(max(0.0, min(1.0, base_intensity * (0.35 + 0.65 * clamped_scale))), 3)
    vol_arg = None if volume_override is None else round(max(0.0, min(1.0, float(volume_override))), 3)

    payload: dict[str, Any] = {
        "sfx_key": sfx_key,
        "squash_intensity": squash_intensity,
        "squash_duration_ms": int(max(0, min(1500, duration_ms))),
        "volume_override": vol_arg,
        "ts": time.time(),
    }

    bus = event_bus
    if bus is None and pet is not None:
        bus = getattr(pet, "event_bus", None)
        if bus is None:
            coord = getattr(pet, "coordinator", None)
            bus = getattr(coord, "event_bus", None) if coord is not None else None
    if bus is not None and hasattr(bus, "publish"):
        try:
            bus.publish(PET_JUICE_TRIGGER_TOPIC, dict(payload))
        except Exception:
            pass

    squash_args = f"{json.dumps(payload['squash_intensity'])}, {json.dumps(payload['squash_duration_ms'])}"
    sfx_args = f"{json.dumps(payload['sfx_key'], ensure_ascii=False)}, {json.dumps(payload['volume_override'])}"
    script = (
        f"typeof window.triggerSquash === 'function' && window.triggerSquash({squash_args}); "
        f"typeof window.playJuiceSfx === 'function' && window.playJuiceSfx({sfx_args});"
    )
    _dispatch_pet_js(pet, script)
    return payload


class DirectGestureJuiceBridge(QObject):
    """Non-invasive eventFilter connecting direct click, petting & drag-throw gestures to v25 juice."""

    def __init__(self, pet: Any, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._pet = pet
        self._press_pos: Optional[QPoint] = None
        self._press_ts: float = 0.0
        self._was_dragging: bool = False
        self._last_move_x: Optional[float] = None
        self._last_move_dir: int = 0
        self._pet_reversals: int = 0
        self._pet_window_start: float = -1e9
        self._last_pet_emit_ts: float = -1e9
        self._installed_on_app: bool = False
        self._installed_on_pet: bool = False
        self._orig_set_3d_petting: Optional[Any] = None

    def install(self) -> None:
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
            self._installed_on_app = True
        elif hasattr(self._pet, "installEventFilter"):
            self._pet.installEventFilter(self)
            self._installed_on_pet = True

        # Hook unfocused QCursor.pos() hover petting in main.py (_set_3d_petting_state)
        orig_petting = getattr(self._pet, "_set_3d_petting_state", None)
        if callable(orig_petting) and self._orig_set_3d_petting is None:
            self._orig_set_3d_petting = orig_petting

            def _wrapped_set_3d_petting(active: bool = False, *args: Any, **kwargs: Any) -> Any:
                if active:
                    now = time.perf_counter()
                    if (now - self._last_pet_emit_ts) >= 0.35:
                        self._last_pet_emit_ts = now
                        emit_pet_juice_trigger(self._pet, "petting", intensity=0.65)
                return orig_petting(active, *args, **kwargs)

            try:
                setattr(self._pet, "_set_3d_petting_state", _wrapped_set_3d_petting)
            except Exception:
                self._orig_set_3d_petting = None

    def uninstall(self) -> None:
        if self._installed_on_app:
            app = QApplication.instance()
            if app is not None:
                try:
                    app.removeEventFilter(self)
                except Exception:
                    pass
            self._installed_on_app = False
        if self._installed_on_pet:
            try:
                self._pet.removeEventFilter(self)
            except Exception:
                pass
            self._installed_on_pet = False
        if self._orig_set_3d_petting is not None:
            try:
                setattr(self._pet, "_set_3d_petting_state", self._orig_set_3d_petting)
            except Exception:
                pass
            self._orig_set_3d_petting = None

    def _is_pet_target(self, watched: QObject) -> bool:
        if watched is self._pet:
            return True
        if isinstance(watched, QWidget):
            wv = getattr(self._pet, "web_view", None)
            if isinstance(wv, QWidget) and (watched is wv or wv.isAncestorOf(watched)):
                return True
            if isinstance(self._pet, QWidget) and self._pet.isAncestorOf(watched):
                return True
        return False

    @staticmethod
    def _event_global_point(watched: QObject, event: QEvent) -> QPoint:
        if hasattr(event, "globalPosition"):
            try:
                return event.globalPosition().toPoint()
            except Exception:
                pass
        local_pt = event.position().toPoint() if hasattr(event, "position") else QPoint(0, 0)
        if isinstance(watched, QWidget):
            try:
                return watched.mapToGlobal(local_pt)
            except Exception:
                pass
        return local_pt

    def _point_on_pet(self, global_pt: QPoint) -> bool:
        fn = getattr(self._pet, "_is_point_on_character", None)
        if not callable(fn):
            return True
        wv = getattr(self._pet, "web_view", None)
        if isinstance(wv, QWidget) and hasattr(wv, "mapFromGlobal"):
            vp = wv.mapFromGlobal(global_pt)
        elif hasattr(self._pet, "mapFromGlobal"):
            vp = self._pet.mapFromGlobal(global_pt)
        else:
            vp = global_pt
        try:
            return bool(fn(float(vp.x()), float(vp.y()), pad=16))
        except Exception:
            return True

    def on_petting_stroke(self, intensity: float = 0.65) -> dict[str, Any]:
        return emit_pet_juice_trigger(self._pet, "petting", intensity=intensity)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if not self._is_pet_target(watched):
            return False
        etype = event.type()
        now = time.perf_counter()
        if etype == QEvent.Type.MouseButtonPress:
            if hasattr(event, "button") and event.button() == event.button().LeftButton:
                gpt = self._event_global_point(watched, event)
                if self._point_on_pet(gpt):
                    self._press_pos = gpt
                    self._press_ts = now
                    self._was_dragging = False
        elif etype == QEvent.Type.MouseMove:
            gpt = self._event_global_point(watched, event)
            if getattr(self._pet, "_is_dragging", False):
                self._was_dragging = True
            elif self._press_pos is not None:
                if (abs(gpt.x() - self._press_pos.x()) + abs(gpt.y() - self._press_pos.y())) >= 12:
                    self._was_dragging = True
            elif self._point_on_pet(gpt):
                cur_x = float(gpt.x())
                if self._last_move_x is None:
                    self._last_move_x = cur_x
                else:
                    dx = cur_x - self._last_move_x
                    if abs(dx) >= 6.0:
                        self._last_move_x = cur_x
                        cur_dir = 1 if dx > 0 else -1
                        if (now - self._pet_window_start) > 0.85:
                            self._pet_reversals = 0
                            self._pet_window_start = now
                        if self._last_move_dir != 0 and cur_dir != self._last_move_dir:
                            self._pet_reversals += 1
                            if self._pet_reversals >= 2 and (now - self._last_pet_emit_ts) >= 0.35:
                                self._last_pet_emit_ts = now
                                self._pet_reversals = 0
                                emit_pet_juice_trigger(self._pet, "petting", intensity=0.65)
                        self._last_move_dir = cur_dir
        elif etype == QEvent.Type.MouseButtonRelease:
            if hasattr(event, "button") and event.button() == event.button().LeftButton:
                if self._press_pos is not None:
                    gpt = self._event_global_point(watched, event)
                    dist = math.hypot(gpt.x() - self._press_pos.x(), gpt.y() - self._press_pos.y())
                    dt = max(0.02, now - self._press_ts)
                    dragged = self._was_dragging or bool(getattr(self._pet, "_is_dragging", False)) or dist >= 12.0
                    if dragged:
                        speed = dist / dt
                        emit_pet_juice_trigger(self._pet, "drag_throw", intensity=max(0.55, min(1.0, speed / 900.0)))
                    else:
                        emit_pet_juice_trigger(self._pet, "click", intensity=0.8)
                self._press_pos = None
                self._was_dragging = False
        return False


SUPPRESSION_TIER_ORDER: tuple[str, ...] = (
    "ghost",
    "fullscreen",
    "meeting",
    "zen",
    "work_safe",
    "normal",
)
SUPPRESSION_TIER_RANK: dict[str, int] = {
    "ghost": 5,
    "fullscreen": 4,
    "meeting": 3,
    "zen": 2,
    "work_safe": 1,
    "normal": 0,
}


@dataclass(frozen=True)
class GachaSuppressionPolicy:
    """5-tier non-intrusive gacha notification & VFX suppression policy (Ghost > Fullscreen > Meeting > Zen > Work-Safe)."""

    tier: str
    rank: int
    suppress_auto_notice: bool
    allow_auto_popup: bool
    allow_manual_popup: bool
    allow_3d_spin: bool
    allow_sfx: bool
    vfx_mode: str
    keep_zero_fps: bool


GACHA_SUPPRESSION_POLICIES: dict[str, GachaSuppressionPolicy] = {
    "ghost": GachaSuppressionPolicy(
        tier="ghost",
        rank=5,
        suppress_auto_notice=True,
        allow_auto_popup=False,
        allow_manual_popup=False,
        allow_3d_spin=False,
        allow_sfx=False,
        vfx_mode="blocked",
        keep_zero_fps=True,
    ),
    "fullscreen": GachaSuppressionPolicy(
        tier="fullscreen",
        rank=4,
        suppress_auto_notice=True,
        allow_auto_popup=False,
        allow_manual_popup=False,
        allow_3d_spin=False,
        allow_sfx=False,
        vfx_mode="blocked",
        keep_zero_fps=True,
    ),
    "meeting": GachaSuppressionPolicy(
        tier="meeting",
        rank=3,
        suppress_auto_notice=True,
        allow_auto_popup=False,
        allow_manual_popup=True,
        allow_3d_spin=False,
        allow_sfx=False,
        vfx_mode="text_only",
        keep_zero_fps=True,
    ),
    "zen": GachaSuppressionPolicy(
        tier="zen",
        rank=2,
        suppress_auto_notice=True,
        allow_auto_popup=False,
        allow_manual_popup=True,
        allow_3d_spin=False,
        allow_sfx=False,
        vfx_mode="text_only",
        keep_zero_fps=True,
    ),
    "work_safe": GachaSuppressionPolicy(
        tier="work_safe",
        rank=1,
        suppress_auto_notice=True,
        allow_auto_popup=False,
        allow_manual_popup=True,
        allow_3d_spin=False,
        allow_sfx=False,
        vfx_mode="lite_card",
        keep_zero_fps=False,
    ),
    "normal": GachaSuppressionPolicy(
        tier="normal",
        rank=0,
        suppress_auto_notice=False,
        allow_auto_popup=True,
        allow_manual_popup=True,
        allow_3d_spin=True,
        allow_sfx=True,
        vfx_mode="full",
        keep_zero_fps=False,
    ),
}


class DeferredGachaNoticeQueue:
    """Bounded in-memory queue (max 10 merged entries) for gacha notices deferred during focus/suppression."""

    MAX_ENTRIES = 10

    def __init__(self, max_entries: int = MAX_ENTRIES) -> None:
        self._max_entries = max(1, int(max_entries))
        self._entries: list[dict[str, Any]] = []
        self._totals: dict[str, int] = {
            "standard_ticket": 0,
            "pickup_ticket": 0,
            "star_shards": 0,
            "gold": 0,
            "events": 0,
        }

    def enqueue(
        self,
        notice: Any,
        *,
        kind: str = "gacha_reward",
        payload: Optional[dict[str, Any]] = None,
    ) -> int:
        data: dict[str, Any] = dict(payload or {})
        if isinstance(notice, dict):
            merged = dict(notice)
            merged.update(data)
            data = merged
            msg = str(data.get("message") or data.get("text") or "")
            eff_kind = str(data.get("kind") or kind or "gacha_reward")
        else:
            msg = str(notice or "")
            eff_kind = str(kind or "gacha_reward")

        std_t = int(data.get("standard_ticket", data.get("standard", data.get("tickets", 0))) or 0)
        pck_t = int(data.get("pickup_ticket", data.get("pickup", 0)) or 0)
        shards = int(data.get("star_shards", 0) or 0)
        gold = int(data.get("gold", 0) or 0)

        self._totals["standard_ticket"] += max(0, std_t)
        self._totals["pickup_ticket"] += max(0, pck_t)
        self._totals["star_shards"] += max(0, shards)
        self._totals["gold"] += max(0, gold)
        self._totals["events"] += 1

        entry_key = str(data.get("merge_key") or eff_kind)
        for existing in self._entries:
            if existing.get("merge_key") == entry_key:
                existing["count"] = int(existing.get("count", 1)) + 1
                existing["standard_ticket"] += max(0, std_t)
                existing["pickup_ticket"] += max(0, pck_t)
                existing["star_shards"] += max(0, shards)
                existing["gold"] += max(0, gold)
                if msg:
                    existing["message"] = msg
                return len(self._entries)

        item = {
            "kind": eff_kind,
            "merge_key": entry_key,
            "message": msg,
            "count": 1,
            "standard_ticket": max(0, std_t),
            "pickup_ticket": max(0, pck_t),
            "star_shards": max(0, shards),
            "gold": max(0, gold),
            "ts": time.time(),
        }
        if len(self._entries) >= self._max_entries:
            last = self._entries[-1]
            last["count"] = int(last.get("count", 1)) + 1
            last["standard_ticket"] += item["standard_ticket"]
            last["pickup_ticket"] += item["pickup_ticket"]
            last["star_shards"] += item["star_shards"]
            last["gold"] += item["gold"]
            if msg:
                last["message"] = msg
        else:
            self._entries.append(item)
        return len(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def pending_count(self) -> int:
        return len(self._entries)

    def total_events(self) -> int:
        return int(self._totals.get("events", 0))

    def peek_all(self) -> list[dict[str, Any]]:
        return [dict(e) for e in self._entries]

    def format_summary(self) -> str:
        if not self._entries and self._totals["events"] <= 0:
            return ""
        parts: list[str] = []
        if self._totals["standard_ticket"] > 0:
            parts.append(f"뽑기 티켓 +{self._totals['standard_ticket']}장")
        if self._totals["pickup_ticket"] > 0:
            parts.append(f"픽업 티켓 +{self._totals['pickup_ticket']}장")
        if self._totals["star_shards"] > 0:
            parts.append(f"별조각 +{self._totals['star_shards']}개")
        if self._totals["gold"] > 0:
            parts.append(f"+{self._totals['gold']:,}G")
        if parts:
            return f"🎁 집중하는 동안 {' · '.join(parts)} 모였어요!"
        ev_cnt = max(1, self._totals["events"])
        if ev_cnt == 1 and self._entries and self._entries[0].get("message"):
            return f"🎁 {self._entries[0]['message']}"
        return f"🎁 집중하는 동안 가챠 알림 {ev_cnt}건이 모였어요!"

    def flush_summary(self) -> Optional[str]:
        summary = self.format_summary()
        self.clear()
        return summary or None

    def clear(self) -> None:
        self._entries.clear()
        for k in self._totals:
            self._totals[k] = 0


class WindowPerchPhysicsController(QObject):
    """Manages non-intrusive desktop UX guardrails and live window-top perching physics."""

    def __init__(
        self,
        ppong_win: Any,
        tree_win: Any,
        state: AmbientCompanionState,
        cairn_manager: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.ppong_win = ppong_win
        self.tree_win = tree_win
        self._state = state
        self._cairn_manager = cairn_manager
        self._typing_tracker: Optional[Any] = None

        self._fullscreen_hidden = False
        self._session_locked = False
        self._pre_fs_visible: dict[str, bool] = {"ppong": True, "tree": True}
        self._last_caret_nudge_ts = 0.0
        self._last_cursor_evade_ts = 0.0
        self._last_cursor_speech_ts = 0.0
        self._last_cursor_pt: Optional[QPoint] = None

        self._perch_hwnd: int = 0
        self._perch_pet: Optional[Any] = None
        self._perch_offset_x: float = 0.0
        self._perch_last_rect: Optional[QRect] = None
        self._perch_test_widget: Optional[Any] = None  # optional Qt widget override for deterministic tests
        self._perch_patrol_mode: str = "sit"
        self._perch_patrol_dir: float = 1.0
        self._perch_patrol_until: float = 0.0
        self._perch_last_tick_ts: float = 0.0

        self.deferred_gacha_queue = DeferredGachaNoticeQueue(max_entries=10)
        self._last_suppression_tier: str = "normal"

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(400)
        self._poll_timer.timeout.connect(self._on_tick)
        self._poll_timer.start()

        self._gesture_bridges: list[DirectGestureJuiceBridge] = []
        for w in (self.ppong_win, self.tree_win):
            self._attach_gesture_bridge(w)

    def _attach_gesture_bridge(self, pet: Any) -> None:
        if pet is None or any(b._pet is pet for b in self._gesture_bridges):
            return
        if not hasattr(pet, "emit_pet_juice_trigger"):
            pet.emit_pet_juice_trigger = lambda gesture, intensity=1.0, p=pet, **kw: emit_pet_juice_trigger(
                p, gesture, intensity=intensity, **kw
            )
        bridge = DirectGestureJuiceBridge(pet, parent=self)
        try:
            bridge.install()
            pet._gesture_juice_bridge = bridge
            self._gesture_bridges.append(bridge)
        except Exception:
            pass

    def trigger_gesture_juice(self, pet: Optional[Any], gesture: str, intensity: float = 1.0) -> dict[str, Any]:
        return emit_pet_juice_trigger(pet or self.ppong_win, gesture, intensity=intensity)

    def set_typing_tracker(self, tracker: Any) -> None:
        self._typing_tracker = tracker

    def set_session_locked(self, locked: bool) -> None:
        self._session_locked = bool(locked)
        self._apply_fullscreen_state(
            self._session_locked
            or (
                getattr(self.ppong_win._prefs, "auto_hide_fullscreen", True)
                and is_foreground_fullscreen(exclude_pids={os.getpid()})
            )
        )

    def is_fullscreen_hidden(self) -> bool:
        return self._fullscreen_hidden

    def _is_meeting_active(self) -> bool:
        coord = getattr(self.ppong_win, "coordinator", None)
        if coord is None:
            return False
        return bool(
            getattr(coord, "_meeting_auto_focus_active", False)
            or getattr(coord, "_meeting_active", False)
        )

    def _is_zen_active(self, pet: Optional[Any] = None) -> bool:
        if getattr(self._state, "zen_mode", False):
            return True
        w = pet or self.ppong_win
        if w is not None:
            if getattr(getattr(w, "rpg_state", None), "zen_mode", False):
                return True
            if getattr(getattr(w, "_prefs", None), "zen_mode", False):
                return True
        return False

    def _is_work_safe_active(self, pet: Optional[Any] = None) -> bool:
        if getattr(self._state, "work_safe_mode", False):
            return True
        w = pet or self.ppong_win
        if w is not None:
            if getattr(getattr(w, "rpg_state", None), "work_safe_mode", False):
                return True
            if getattr(getattr(w, "_prefs", None), "work_safe_mode", False):
                return True
        return False

    def _is_zen_or_ghost(self, pet: Optional[Any] = None) -> bool:
        coord = getattr(self.ppong_win, "coordinator", None)
        if coord is not None and getattr(coord, "ghost_mode_active", False):
            return True
        return self._is_zen_active(pet)

    def get_gacha_suppression_tier(self, pet: Optional[Any] = None) -> str:
        """Evaluates 5-tier non-intrusive hierarchy: Ghost > Fullscreen > Meeting > Zen > Work-Safe > Normal."""
        coord = getattr(self.ppong_win, "coordinator", None)
        if coord is not None and getattr(coord, "ghost_mode_active", False):
            return "ghost"
        if self._fullscreen_hidden or self._session_locked:
            return "fullscreen"
        if self._is_meeting_active():
            return "meeting"
        if self._is_zen_active(pet):
            return "zen"
        if self._is_work_safe_active(pet):
            return "work_safe"
        return "normal"

    def get_gacha_suppression_policy(self, pet: Optional[Any] = None) -> GachaSuppressionPolicy:
        return GACHA_SUPPRESSION_POLICIES[self.get_gacha_suppression_tier(pet)]

    def should_suppress_gacha_notice(self, pet: Optional[Any] = None) -> bool:
        return self.get_gacha_suppression_policy(pet).suppress_auto_notice

    def can_play_gacha_spin_vfx(self, pet: Optional[Any] = None) -> bool:
        return self.get_gacha_suppression_policy(pet).allow_3d_spin

    def can_open_gacha_popup(self, manual: bool = False, pet: Optional[Any] = None) -> bool:
        policy = self.get_gacha_suppression_policy(pet)
        return policy.allow_manual_popup if manual else policy.allow_auto_popup

    def dispatch_gacha_notice(
        self,
        message: str,
        *,
        kind: str = "gacha_reward",
        payload: Optional[dict[str, Any]] = None,
        pet: Optional[Any] = None,
        duration_ms: int = 3200,
    ) -> bool:
        """Shows a gacha speech notice in Normal mode or merges it into DeferredGachaNoticeQueue when suppressed."""
        if self.should_suppress_gacha_notice(pet):
            self.deferred_gacha_queue.enqueue(message, kind=kind, payload=payload)
            return False
        target = pet or self.ppong_win
        if target is not None and target.isVisible() and hasattr(target, "speech_bubble"):
            target.speech_bubble.show_message(str(message), duration_ms=duration_ms)
            return True
        return False

    def flush_deferred_gacha_notices(self, pet: Optional[Any] = None) -> Optional[str]:
        """Flushes merged deferred gacha notices as a single 1-line bubble once back in Normal mode."""
        if self.should_suppress_gacha_notice(pet):
            return None
        coord = getattr(self.ppong_win, "coordinator", None)
        bridge = getattr(coord, "core_loop_bridge", None) if coord is not None else None
        if bridge is not None and hasattr(bridge, "flush_suppressed_notifications"):
            try:
                for item in bridge.flush_suppressed_notifications() or []:
                    self.deferred_gacha_queue.enqueue(item, kind="core_loop_reward")
            except Exception:
                pass
        if self.deferred_gacha_queue.pending_count() <= 0:
            return None
        summary = self.deferred_gacha_queue.flush_summary()
        if not summary:
            return None
        target = pet or self.ppong_win
        if target is not None and target.isVisible() and hasattr(target, "speech_bubble"):
            target.speech_bubble.show_message(summary, duration_ms=3600)
        return summary

    def abort_active_gacha_vfx(self) -> None:
        """Immediately halts any active 3D gacha spin VFX and hides non-allowed gacha modal to preserve 0 FPS."""
        for w in (self.ppong_win, self.tree_win):
            if w is None or not hasattr(w, "_run_js"):
                continue
            try:
                w._run_js(
                    "typeof window.disposeGachaRevealResources === 'function' && window.disposeGachaRevealResources(); "
                    "typeof window.stopGachaReveal === 'function' && window.stopGachaReveal();"
                )
            except Exception:
                pass
        coord = getattr(self.ppong_win, "coordinator", None)
        tier = self.get_gacha_suppression_tier()
        for owner in (coord, self.ppong_win, self.tree_win):
            if owner is None:
                continue
            modal = getattr(owner, "_gacha_modal", None) or getattr(owner, "gacha_modal", None)
            if modal is None:
                continue
            try:
                if hasattr(modal, "abort_animation"):
                    modal.abort_animation()
                if tier in {"ghost", "fullscreen"} and hasattr(modal, "hide"):
                    modal.hide()
            except Exception:
                pass

    def _sync_gacha_suppression_transition(self) -> None:
        cur_tier = self.get_gacha_suppression_tier()
        prev_tier = self._last_suppression_tier
        if cur_tier == prev_tier:
            return
        self._last_suppression_tier = cur_tier
        cur_policy = GACHA_SUPPRESSION_POLICIES[cur_tier]
        if cur_policy.keep_zero_fps:
            self.abort_active_gacha_vfx()
        elif cur_tier == "normal" and self.deferred_gacha_queue.pending_count() > 0:
            self.flush_deferred_gacha_notices()

    @staticmethod
    def _pet_body_center(w: Any) -> tuple[int, int]:
        live_rect = getattr(w, "_live_body_rect", None)
        if live_rect is not None and live_rect.width() > 4 and live_rect.height() > 4:
            c = live_rect.center()
            return int(round(w._pos_x + c.x())), int(round(w._pos_y + c.y()))
        sc = max(0.10, float(getattr(w, "_scale_factor", 0.20)))
        est_h = int(max(156, min(460, 460.0 * sc + 72.0)))
        return int(round(w._pos_x + w.WINDOW_W * 0.5)), int(round(w._pos_y + (508.0 - est_h * 0.5)))

    def clear_perch_for_pet(self, pet: Any) -> None:
        """Clears active perch tracking if `pet` is the currently perched pet."""
        if self._perch_pet is pet:
            self._perch_hwnd = 0
            self._perch_pet = None
            self._perch_last_rect = None
            self._perch_test_widget = None
            self._perch_patrol_mode = "sit"
            self._perch_patrol_until = 0.0
            self._perch_last_tick_ts = 0.0

    def _apply_fullscreen_state(self, hide_now: bool) -> None:
        if hide_now == self._fullscreen_hidden:
            return
        self._fullscreen_hidden = hide_now
        coord = getattr(self.ppong_win, "coordinator", None)
        if hide_now:
            self.abort_active_gacha_vfx()
            if self._perch_pet is not None:
                perched = self._perch_pet
                self.clear_perch_for_pet(perched)
                if perched._state == PetState.PERCHING:
                    perched._state = PetState.IDLE
            if coord is not None and hasattr(coord, "micro_event_director"):
                coord.micro_event_director.beacon.hide_beacon()
            for w in (self.ppong_win, self.tree_win):
                self._pre_fs_visible[w.char_id] = w.isVisible()
                if w._state == PetState.PERCHING:
                    w._state = PetState.IDLE
                if hasattr(w, "_decision_timer"):
                    w._decision_timer.stop()
                if hasattr(w, "speech_bubble"):
                    w.speech_bubble.hide()
                if hasattr(w, "radial_menu"):
                    w.radial_menu.close_all()
                if w.isVisible():
                    w.hide()
                if hasattr(w, "set_render_suspended"):
                    w.set_render_suspended(True)
            if self._cairn_manager is not None:
                self._cairn_manager.set_arena_hidden(True)
        else:
            keep_suspended = bool(
                (coord is not None and getattr(coord, "ghost_mode_active", False))
                or getattr(self._state, "zen_mode", False)
            )
            for w in (self.ppong_win, self.tree_win):
                if self._pre_fs_visible.get(w.char_id, True):
                    w.show()
                if hasattr(w, "set_render_suspended") and not keep_suspended:
                    w.set_render_suspended(False)
                if w._state == PetState.PERCHING and self._perch_pet is not w:
                    w._state = PetState.IDLE
                if (
                    not keep_suspended
                    and w.isVisible()
                    and w._state == PetState.IDLE
                    and hasattr(w, "_schedule_next_decision")
                    and not w._decision_timer.isActive()
                ):
                    w._schedule_next_decision()
            if self._cairn_manager is not None:
                self._cairn_manager.set_arena_hidden(False)
            self._sync_gacha_suppression_transition()

    def try_perch_on_active_window(
        self,
        pet: Optional[Any] = None,
        manual: bool = False,
        target_widget: Optional[Any] = None,
    ) -> bool:
        """Perches pet onto the top edge of a non-maximized foreground window (or test widget)."""
        p = pet or self.ppong_win
        if self._fullscreen_hidden or not p.isVisible() or self._is_zen_or_ghost(p):
            return False
        if p._is_dragging or p._left_pressed:
            return False

        avail = p._current_available_geometry()
        hwnd = 0
        wrect: Optional[QRect] = None
        if target_widget is not None:
            if not target_widget.isVisible() or target_widget.isMinimized() or target_widget.isMaximized():
                return False
            wrect = target_widget.frameGeometry()
            hwnd = int(target_widget.winId())
        else:
            res = get_perchable_foreground_window(avail, exclude_pids={os.getpid()})
            if res is None:
                return False
            hwnd, wrect = res

        # Release any previously perched different pet before overwriting slot
        prev_perched = self._perch_pet
        if prev_perched is not None and prev_perched is not p:
            if prev_perched.isVisible():
                self.release_perch_to_fall(prev_perched, reason="manual_cancel")
            else:
                self.clear_perch_for_pet(prev_perched)
                if prev_perched._state == PetState.PERCHING:
                    prev_perched._state = PetState.IDLE

        self._perch_test_widget = target_widget if target_widget is not None else None
        p.cancel_all_active_actions()
        p._decision_timer.stop()

        # Ground feet cleanly on target window top edge
        foot_offset = 472.0 - float(getattr(p, "_scale_factor", 0.20)) * 2.0
        target_y = float(max(avail.top() - 120, wrect.top() - foot_offset))
        max_ox = max(20.0, float(wrect.width()) - float(p.WINDOW_W) * 0.55)
        offset_x = max(12.0, min(max_ox, float(wrect.width()) * 0.5 - float(p.WINDOW_W) * 0.5))
        target_x = float(max(avail.left() + 8, min(avail.right() - p.WINDOW_W - 8, wrect.left() + offset_x)))

        p._state = PetState.PERCHING
        p._pos_x = target_x
        p._pos_y = target_y
        p._update_window_pos()
        p._set_3d_facing(0)
        p.trigger_3d_action("Sit", emotion="happy")
        emit_pet_juice_trigger(p, "window_perch", intensity=0.85)

        now = time.perf_counter()
        self._perch_hwnd = hwnd
        self._perch_pet = p
        self._perch_offset_x = target_x - float(wrect.left())
        self._perch_last_rect = QRect(wrect)
        self._perch_patrol_mode = "sit"
        self._perch_patrol_dir = random.choice([-1.0, 1.0])
        self._perch_patrol_until = now + random.uniform(2.5, 4.5)
        self._perch_last_tick_ts = now
        if manual:
            p.speech_bubble.show_message("🪟 창 위에 살포시 걸터앉았어요!\n잠시 쉬다가 창 테두리를 산책할게요~", duration_ms=3000)
        return True

    def step_perch_patrol(self, dt_sec: float = 0.5, force_walk: bool = False) -> float:
        """Advances perched pet along the target window top rim, bouncing cleanly at left/right edges."""
        p = self._perch_pet
        rect = self._perch_last_rect
        if p is None or rect is None or p._state != PetState.PERCHING:
            return self._perch_offset_x
        min_ox = 14.0
        max_ox = max(20.0, float(rect.width()) - float(p.WINDOW_W) * 0.55)
        if max_ox <= min_ox + 18.0:
            return self._perch_offset_x
        if force_walk and self._perch_patrol_mode != "walk":
            self._perch_patrol_mode = "walk"
            p.trigger_3d_action("Walk", emotion="happy")
        if self._perch_patrol_mode != "walk":
            return self._perch_offset_x

        speed = 68.0
        new_ox = self._perch_offset_x + self._perch_patrol_dir * speed * max(0.01, float(dt_sec))
        if new_ox <= min_ox:
            new_ox = min_ox
            self._perch_patrol_dir = 1.0
        elif new_ox >= max_ox:
            new_ox = max_ox
            self._perch_patrol_dir = -1.0
        self._perch_offset_x = new_ox

        avail = p._current_available_geometry()
        p._pos_x = float(max(avail.left() + 8, min(avail.right() - p.WINDOW_W - 8, rect.left() + self._perch_offset_x)))
        p._set_3d_facing(1 if self._perch_patrol_dir > 0 else -1)
        p._update_window_pos()
        return self._perch_offset_x

    def release_perch_to_fall(self, pet: Optional[Any] = None, reason: str = "window_closed") -> None:
        p = pet or self._perch_pet
        self._perch_hwnd = 0
        self._perch_pet = None
        self._perch_last_rect = None
        self._perch_test_widget = None
        self._perch_patrol_mode = "sit"
        self._perch_patrol_until = 0.0
        self._perch_last_tick_ts = 0.0
        if p is None:
            return
        if p._state == PetState.PERCHING:
            p._state = PetState.FALLING
            p._fall_vx = 0.0
            p._fall_vy = 18.0
            p._fall_bounced = False
            p._set_3d_facing(0)
            p._set_3d_falling_state(True, 0.0)
            p.trigger_3d_action("Jump", emotion="surprised")
            if reason != "manual_cancel" and p.isVisible():
                p.speech_bubble.show_message("앗! 창이 사라져서 작업표시줄로 착지~! 🪂", duration_ms=2400)

    def _update_perch_tracking(self) -> None:
        p = self._perch_pet
        if p is None or p._state != PetState.PERCHING:
            self._perch_hwnd = 0
            self._perch_pet = None
            self._perch_last_rect = None
            self._perch_test_widget = None
            return
        if p._is_dragging:
            self.clear_perch_for_pet(p)
            p._state = PetState.DRAGGING
            return
        if not p.isVisible():
            self.clear_perch_for_pet(p)
            p._state = PetState.IDLE
            return

        rect: Optional[QRect] = None
        is_iconic = False
        is_zoomed = False
        if self._perch_test_widget is not None:
            tw = self._perch_test_widget
            if not tw.isVisible() or tw.isMinimized() or tw.isMaximized():
                self.release_perch_to_fall(p, reason="window_minimized")
                return
            rect = tw.frameGeometry()
        else:
            info = get_window_frame_rect(self._perch_hwnd)
            if info is None:
                self.release_perch_to_fall(p, reason="window_hidden")
                return
            rect, is_iconic, is_zoomed = info
            if is_iconic or is_zoomed:
                self.release_perch_to_fall(p, reason="window_minimized")
                return

        now = time.perf_counter()
        dt = max(0.02, min(0.5, now - self._perch_last_tick_ts)) if self._perch_last_tick_ts > 0.0 else 0.12
        self._perch_last_tick_ts = now
        window_dragged = False

        if rect is not None and self._perch_last_rect is not None and rect != self._perch_last_rect:
            dx = abs(rect.left() - self._perch_last_rect.left())
            dy = abs(rect.top() - self._perch_last_rect.top())
            self._perch_last_rect = QRect(rect)
            avail = p._current_available_geometry()
            foot_offset = 472.0 - float(getattr(p, "_scale_factor", 0.20)) * 2.0
            p._pos_x = float(max(avail.left() + 8, min(avail.right() - p.WINDOW_W - 8, rect.left() + self._perch_offset_x)))
            p._pos_y = float(max(avail.top() - 120, rect.top() - foot_offset))
            p._update_window_pos()
            if (dx + dy) >= 6:
                window_dragged = True
                self._perch_patrol_mode = "sit"
                self._perch_patrol_until = now + 2.0
                p._set_3d_facing(0)
                p.trigger_3d_action("Wave", emotion="surprised")

        if not window_dragged and rect is not None and rect.width() >= 360:
            if now >= self._perch_patrol_until:
                if self._perch_patrol_mode == "sit":
                    self._perch_patrol_mode = "walk"
                    self._perch_patrol_until = now + random.uniform(3.0, 5.5)
                    p._set_3d_facing(1 if self._perch_patrol_dir > 0 else -1)
                    p.trigger_3d_action("Walk", emotion="happy")
                else:
                    self._perch_patrol_mode = "sit"
                    self._perch_patrol_until = now + random.uniform(3.5, 6.5)
                    p._set_3d_facing(0)
                    p.trigger_3d_action("Sit", emotion="happy")
            if self._perch_patrol_mode == "walk":
                self.step_perch_patrol(dt)

    def avoid_typing_caret(self, caret_pt: Optional[Any] = None) -> bool:
        """Gently steps idle pet toward nearest edge if active typing caret approaches pet center."""
        if self._fullscreen_hidden:
            return False
        now = time.perf_counter()
        if (now - self._last_caret_nudge_ts) < 2.2:
            return False
        pt = caret_pt or get_active_typing_caret_point()
        if pt is None:
            return False
        moved = False
        for w in (self.ppong_win, self.tree_win):
            if not w.isVisible() or not getattr(w._prefs, "avoid_typing_caret", True) or self._is_zen_or_ghost(w):
                continue
            if w._state not in {PetState.IDLE, PetState.SITTING} or w._is_dragging:
                continue
            char_cx, char_cy = self._pet_body_center(w)
            if abs(pt.x() - char_cx) <= 170 and abs(pt.y() - char_cy) <= 180:
                avail = w._current_available_geometry()
                left_edge = float(avail.left() + 18)
                right_edge = float(max(avail.left() + 24, avail.right() - w.WINDOW_W - 18))
                w._pos_x = left_edge if (pt.x() >= avail.center().x()) else right_edge
                w._update_window_pos()
                self._last_caret_nudge_ts = now
                moved = True
        return moved

    def avoid_nearby_cursor(self, cursor_pos: Optional[QPoint] = None) -> bool:
        """Gently scampers idle pet aside when an actively moving cursor sweeps close to its body."""
        if self._fullscreen_hidden:
            return False
        now = time.perf_counter()
        explicit_test = cursor_pos is not None
        if not explicit_test and (now - self._last_cursor_evade_ts) < 2.6:
            return False
        pt = cursor_pos if cursor_pos is not None else QCursor.pos()
        if not explicit_test:
            prev = self._last_cursor_pt
            self._last_cursor_pt = QPoint(pt)
            # Only dodge when the cursor is actively sweeping (never block stationary click/hover intent)
            if prev is None or (abs(pt.x() - prev.x()) + abs(pt.y() - prev.y())) < 18:
                return False

        coord = getattr(self.ppong_win, "coordinator", None)
        if coord is not None and getattr(coord, "ghost_mode_active", False):
            return False

        moved = False
        for w in (self.ppong_win, self.tree_win):
            if not w.isVisible():
                continue
            if not getattr(w._prefs, "avoid_mouse_cursor", True):
                continue
            if self._is_zen_or_ghost(w):
                continue
            if w._state not in {PetState.IDLE, PetState.SITTING, PetState.WALK}:
                continue
            if w._is_dragging or getattr(w, "_left_pressed", False):
                continue
            rm = getattr(w, "radial_menu", None)
            if rm is not None and rm.isVisible():
                continue

            char_cx, char_cy = self._pet_body_center(w)
            dx = char_cx - pt.x()
            dy = char_cy - pt.y()
            if (dx * dx + dy * dy) <= (95 * 95):
                avail = w._current_available_geometry()
                min_x = float(avail.left() + 18)
                max_x = float(max(avail.left() + 24, avail.right() - w.WINDOW_W - 18))
                step = 210.0
                # Scamper away from cursor horizontally; flip if near screen edge
                dir_sign = 1.0 if dx >= 0 else -1.0
                target_x = w._pos_x + dir_sign * step
                if target_x < min_x or target_x > max_x:
                    dir_sign = -dir_sign
                    target_x = max(min_x, min(max_x, w._pos_x + dir_sign * step))
                w._phys_vx = 0.0
                w._phys_vy = 0.0
                w._sit_stand_pending = False
                if explicit_test:
                    if hasattr(w, "_roam_waypoints"):
                        w._roam_waypoints.clear()
                    w._vel_x = 0.0
                    w._vel_y = 0.0
                    w._current_stage_yaw = 0.0
                    if hasattr(w, "_send_locomotion_batch"):
                        w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                    w._state = PetState.IDLE
                    w._pos_x = target_x
                    w._update_window_pos()
                    if hasattr(w, "_set_3d_facing"):
                        w._set_3d_facing(1 if dir_sign > 0 else -1)
                    if hasattr(w, "trigger_3d_action"):
                        w.trigger_3d_action("Run", duration_ms=680, emotion="surprised")
                    if hasattr(w, "_schedule_next_decision"):
                        w._schedule_next_decision()
                else:
                    # Smoothly sprint away across the desktop instead of teleporting + running in place
                    w._pos_x = float(w.x())
                    w._pos_y = float(w.y())
                    if hasattr(w, "_decision_timer"):
                        w._decision_timer.stop()
                    scale_mult = max(0.72, min(1.22, 0.64 + float(getattr(w, "_scale_factor", 1.0)) * 0.65))
                    run_speed = float(getattr(w, "_run_speed", 210.0)) * scale_mult
                    dist_x = abs(target_x - w._pos_x)
                    travel_sec = max(0.55, min(1.8, dist_x / max(90.0, run_speed)))
                    w._roam_waypoints = [(target_x, w._pos_y)]
                    w._roam_start_time = now
                    w._roam_duration = travel_sec
                    w._roam_manual = False
                    w._last_tick_time = now
                    w._state = PetState.RUN
                    if hasattr(w, "_prime_locomotion_launch"):
                        w._prime_locomotion_launch(target_x - w._pos_x, 0.0, run_speed)
                    if hasattr(w, "trigger_3d_action"):
                        w.trigger_3d_action("Run", emotion="surprised")
                if not explicit_test and (now - self._last_cursor_speech_ts) >= 14.0 and hasattr(w, "speech_bubble"):
                    self._last_cursor_speech_ts = now
                    w.speech_bubble.show_message("앗, 작업 방해 안 할게요!\n살짝 비켜서 있을게요~ 💨", duration_ms=2200)
                self._last_cursor_evade_ts = now
                moved = True
        return moved

    def _on_tick(self) -> None:
        # 1. Fullscreen auto-hide & Windows session lock check
        if self._session_locked:
            self._apply_fullscreen_state(True)
        elif getattr(self.ppong_win._prefs, "auto_hide_fullscreen", True):
            fs = is_foreground_fullscreen(exclude_pids={os.getpid()})
            self._apply_fullscreen_state(fs)
        elif self._fullscreen_hidden:
            self._apply_fullscreen_state(False)

        if self._fullscreen_hidden:
            self._sync_gacha_suppression_transition()
            if self._poll_timer.interval() != 400:
                self._poll_timer.setInterval(400)
            return

        self._sync_gacha_suppression_transition()

        # 2. Perched window tracking (fast 120ms only while perched, 400ms otherwise)
        if self._perch_pet is not None:
            if self._poll_timer.interval() != 120:
                self._poll_timer.setInterval(120)
            self._update_perch_tracking()
        elif self._poll_timer.interval() != 400:
            self._poll_timer.setInterval(400)

        # 3. Active typing caret avoidance & work-safe cursor proximity evade
        if self._typing_tracker is not None and (time.perf_counter() - self._typing_tracker.last_input_time) <= 2.5:
            self.avoid_typing_caret()
        self.avoid_nearby_cursor()

    def stop(self) -> None:
        self._poll_timer.stop()
        for bridge in list(self._gesture_bridges):
            bridge.uninstall()
        self._gesture_bridges.clear()
