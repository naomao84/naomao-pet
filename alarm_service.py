"""
Alarm Service for Ppong-ppong-i Desktop Pet:
- Parses Korean natural language alarm / timer commands from chat.
- Manages scheduled alarms, one-shot timers, and snoozes.
- Persists alarms across sessions in 'pet_alarms.json'.
- Emits Qt signals when alarm time is reached to display the 3D Visual Alarm Dialog.
"""

from __future__ import annotations
import datetime
import json
import os
import re
import sys
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple
from PyQt6.QtCore import QObject, QTimer, pyqtSignal

FOCUS_PRESETS_MIN: Tuple[int, int] = (25, 50)
TOPIC_FOCUS_SESSION_COMPLETE = "v25.focus_session_complete"


if getattr(sys, "frozen", False):
    _DATA_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    _DATA_DIR = os.path.dirname(os.path.abspath(__file__))
ALARM_STORAGE_PATH = os.path.join(_DATA_DIR, "pet_alarms.json")


class AlarmItem:
    def __init__(
        self,
        alarm_id: str,
        trigger_timestamp: float,
        label: str,
        raw_text: str = "",
        is_snoozed: bool = False,
    ) -> None:
        self.alarm_id = alarm_id
        self.trigger_timestamp = trigger_timestamp
        self.label = label
        self.raw_text = raw_text
        self.is_snoozed = is_snoozed
        self.triggered = False

    @property
    def target_time_str(self) -> str:
        dt = datetime.datetime.fromtimestamp(self.trigger_timestamp)
        return dt.strftime("%H:%M:%S")

    @property
    def target_datetime_str(self) -> str:
        dt = datetime.datetime.fromtimestamp(self.trigger_timestamp)
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    @property
    def remaining_seconds(self) -> float:
        return max(0.0, self.trigger_timestamp - time.time())

    @property
    def remaining_str(self) -> str:
        rem = int(self.remaining_seconds)
        hours = rem // 3600
        mins = (rem % 3600) // 60
        secs = rem % 60
        if hours > 0:
            return f"{hours:02d}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "alarm_id": self.alarm_id,
            "trigger_timestamp": self.trigger_timestamp,
            "label": self.label,
            "raw_text": self.raw_text,
            "is_snoozed": self.is_snoozed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AlarmItem":
        return cls(
            alarm_id=data.get("alarm_id", f"alarm_{int(time.time()*1000)}"),
            trigger_timestamp=float(data.get("trigger_timestamp", time.time() + 60)),
            label=data.get("label", "알람 시간이에요!"),
            raw_text=data.get("raw_text", ""),
            is_snoozed=bool(data.get("is_snoozed", False)),
        )


class FocusSessionController(QObject):
    """Body-Doubling Focus Session controller (25m/50m presets, motion & ASMR hooks, v25 event emission)."""

    focus_session_started = pyqtSignal(dict)
    focus_session_cancelled = pyqtSignal(dict)
    focus_session_completed = pyqtSignal(dict)
    focus_motion_changed = pyqtSignal(bool, str)
    asmr_layer_changed = pyqtSignal(str, bool)

    def __init__(
        self,
        event_bus: Optional[Any] = None,
        on_motion_change: Optional[Callable[[bool, str], None]] = None,
        on_asmr_change: Optional[Callable[[str, bool], None]] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._event_bus = event_bus
        self._on_motion_change = on_motion_change
        self._on_asmr_change = on_asmr_change
        self._active_session: Optional[dict[str, Any]] = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.complete_focus_session)

    def set_event_bus(self, event_bus: Any) -> None:
        self._event_bus = event_bus

    def set_hooks(
        self,
        on_motion_change: Optional[Callable[[bool, str], None]] = None,
        on_asmr_change: Optional[Callable[[str, bool], None]] = None,
    ) -> None:
        if on_motion_change is not None:
            self._on_motion_change = on_motion_change
        if on_asmr_change is not None:
            self._on_asmr_change = on_asmr_change

    def is_active(self) -> bool:
        return self._active_session is not None

    def get_state(self) -> dict[str, Any]:
        if self._active_session is None:
            return {"active": False, "preset_min": 0, "duration_sec": 0, "remaining_sec": 0, "asmr_layer": ""}
        now = time.time()
        rem = max(0.0, float(self._active_session["ends_at"]) - now)
        return {
            "active": True,
            "preset_min": int(self._active_session["preset_min"]),
            "duration_sec": int(self._active_session["duration_sec"]),
            "remaining_sec": int(round(rem)),
            "auto_asmr": bool(self._active_session["auto_asmr"]),
            "asmr_layer": str(self._active_session["asmr_layer"]),
        }

    def _apply_motion(self, active: bool, motion_name: str) -> None:
        self.focus_motion_changed.emit(active, motion_name)
        if callable(self._on_motion_change):
            try:
                self._on_motion_change(active, motion_name)
            except Exception:
                pass

    def _apply_asmr(self, layer_id: str, enabled: bool) -> None:
        self.asmr_layer_changed.emit(layer_id, enabled)
        if callable(self._on_asmr_change):
            try:
                self._on_asmr_change(layer_id, enabled)
            except Exception:
                pass

    def start_focus_session(
        self,
        preset_min: int = 25,
        duration_sec: Optional[int] = None,
        auto_asmr: bool = True,
        asmr_layer: str = "rain_soft",
        now_ts: Optional[float] = None,
    ) -> dict[str, Any]:
        if self._active_session is not None:
            self.cancel_focus_session(now_ts=now_ts)

        preset = max(1, int(preset_min))
        dur = max(1, int(duration_sec)) if duration_sec is not None else preset * 60
        ts = float(time.time() if now_ts is None else now_ts)
        layer = str(asmr_layer or "rain_soft")

        session = {
            "preset_min": preset,
            "duration_sec": dur,
            "auto_asmr": bool(auto_asmr),
            "asmr_layer": layer,
            "started_at": ts,
            "ends_at": ts + dur,
        }
        self._active_session = session
        self._timer.start(min(dur * 1000, 2_000_000_000))

        self._apply_motion(True, "FocusWork")
        if session["auto_asmr"]:
            self._apply_asmr(layer, True)

        self.focus_session_started.emit(dict(session))
        return dict(session)

    def cancel_focus_session(self, now_ts: Optional[float] = None) -> Optional[dict[str, Any]]:
        if self._active_session is None:
            return None
        session = self._active_session
        self._active_session = None
        self._timer.stop()

        self._apply_motion(False, "Idle")
        if session.get("auto_asmr"):
            self._apply_asmr(str(session.get("asmr_layer") or "rain_soft"), False)

        ts = float(time.time() if now_ts is None else now_ts)
        info = {
            "preset_min": int(session["preset_min"]),
            "duration_sec": int(session["duration_sec"]),
            "elapsed_sec": max(0, int(round(ts - float(session["started_at"])))),
            "cancelled": True,
            "ts": ts,
        }
        self.focus_session_cancelled.emit(info)
        return info

    def complete_focus_session(self, now_ts: Optional[float] = None) -> Optional[dict[str, Any]]:
        if self._active_session is None:
            return None
        session = self._active_session
        self._active_session = None
        self._timer.stop()

        self._apply_motion(False, "Idle")
        if session.get("auto_asmr"):
            self._apply_asmr(str(session.get("asmr_layer") or "rain_soft"), False)

        ts = float(time.time() if now_ts is None else now_ts)
        dur = max(1, int(session["duration_sec"]))
        preset = int(session["preset_min"])
        mins = max(1, dur // 60)
        hr = datetime.datetime.fromtimestamp(ts).hour
        axis_delta: dict[str, int] = {"focus": mins}
        if hr >= 20 or hr < 5:
            axis_delta["night_owl"] = mins

        payload = {
            "duration_sec": dur,
            "preset_min": preset,
            "completed": True,
            "seeds_awarded": max(1, min(500, mins)),
            "focus_energy": max(1, min(1000, mins * 2)),
            "axis_delta": axis_delta,
            "ts": ts,
        }
        if self._event_bus is not None and hasattr(self._event_bus, "publish"):
            self._event_bus.publish(TOPIC_FOCUS_SESSION_COMPLETE, payload)
        self.focus_session_completed.emit(dict(payload))
        return payload


class AlarmManager(QObject):
    alarm_triggered = pyqtSignal(str, str, str)  # alarm_id, label, time_str
    upcoming_alarm_warning = pyqtSignal(str, str, int)  # alarm_id, label, minutes_left
    alarm_acknowledged = pyqtSignal(str, str)  # alarm_id, label
    alarms_changed = pyqtSignal()
    focus_session_started = pyqtSignal(dict)
    focus_session_cancelled = pyqtSignal(dict)
    focus_session_completed = pyqtSignal(dict)
    focus_motion_changed = pyqtSignal(bool, str)
    asmr_layer_changed = pyqtSignal(str, bool)

    def __init__(self, parent: Optional[QObject] = None, event_bus: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._alarms: Dict[str, AlarmItem] = {}
        self.focus_controller = FocusSessionController(event_bus=event_bus, parent=self)
        self.focus_controller.focus_session_started.connect(self.focus_session_started.emit)
        self.focus_controller.focus_session_cancelled.connect(self.focus_session_cancelled.emit)
        self.focus_controller.focus_session_completed.connect(self.focus_session_completed.emit)
        self.focus_controller.focus_motion_changed.connect(self.focus_motion_changed.emit)
        self.focus_controller.asmr_layer_changed.connect(self.asmr_layer_changed.emit)

        self._check_timer = QTimer(self)
        self._check_timer.setInterval(2000)  # Check every 2000ms
        self._check_timer.timeout.connect(self._check_alarms)
        self._check_timer.start()

        self._load_from_storage()

    def set_event_bus(self, event_bus: Any) -> None:
        self.focus_controller.set_event_bus(event_bus)

    def set_focus_hooks(
        self,
        on_motion_change: Optional[Callable[[bool, str], None]] = None,
        on_asmr_change: Optional[Callable[[str, bool], None]] = None,
    ) -> None:
        self.focus_controller.set_hooks(on_motion_change=on_motion_change, on_asmr_change=on_asmr_change)

    def start_focus_session(
        self,
        preset_min: int = 25,
        duration_sec: Optional[int] = None,
        auto_asmr: bool = True,
        asmr_layer: str = "rain_soft",
        now_ts: Optional[float] = None,
    ) -> dict[str, Any]:
        return self.focus_controller.start_focus_session(
            preset_min=preset_min,
            duration_sec=duration_sec,
            auto_asmr=auto_asmr,
            asmr_layer=asmr_layer,
            now_ts=now_ts,
        )

    def cancel_focus_session(self, now_ts: Optional[float] = None) -> Optional[dict[str, Any]]:
        return self.focus_controller.cancel_focus_session(now_ts=now_ts)

    def complete_focus_session(self, now_ts: Optional[float] = None) -> Optional[dict[str, Any]]:
        return self.focus_controller.complete_focus_session(now_ts=now_ts)

    def get_focus_session_state(self) -> dict[str, Any]:
        return self.focus_controller.get_state()

    def _load_from_storage(self) -> None:
        if not os.path.exists(ALARM_STORAGE_PATH):
            return
        try:
            with open(ALARM_STORAGE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            now = time.time()
            for d in data:
                item = AlarmItem.from_dict(d)
                # Keep future alarms, or alarms due within last 10s
                if item.trigger_timestamp > now - 10.0:
                    self._alarms[item.alarm_id] = item
        except Exception as e:
            sys_err = getattr(__import__("sys"), "stderr")
            sys_err.write(f"[AlarmManager] Error loading alarms: {e}\n")

    def _save_to_storage(self) -> None:
        try:
            data = [item.to_dict() for item in self._alarms.values()]
            tmp_path = f"{ALARM_STORAGE_PATH}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, ALARM_STORAGE_PATH)
        except Exception as e:
            sys_err = getattr(__import__("sys"), "stderr")
            sys_err.write(f"[AlarmManager] Error saving alarms: {e}\n")

    def get_all_alarms(self) -> List[AlarmItem]:
        """Returns sorted list of alarms by trigger time."""
        return sorted(self._alarms.values(), key=lambda x: x.trigger_timestamp)

    def schedule_alarm(
        self, delay_seconds: float, label: str = "알람 시간이에요!", raw_text: str = ""
    ) -> AlarmItem:
        alarm_id = f"alarm_{uuid.uuid4().hex[:12]}"
        trigger_time = time.time() + max(1.0, delay_seconds)
        item = AlarmItem(alarm_id, trigger_time, label, raw_text)
        self._alarms[alarm_id] = item
        self._save_to_storage()
        self.alarms_changed.emit()
        return item

    def schedule_absolute_alarm(
        self, target_dt: datetime.datetime, label: str = "알람 시간이에요!", raw_text: str = ""
    ) -> AlarmItem:
        delay = (target_dt - datetime.datetime.now()).total_seconds()
        if delay <= 0:
            delay += 86400.0  # If past today, schedule for tomorrow
        return self.schedule_alarm(delay, label, raw_text)

    def update_alarm(self, alarm_id: str, new_label: str, new_timestamp: float) -> bool:
        if alarm_id in self._alarms:
            item = self._alarms[alarm_id]
            item.label = new_label
            item.trigger_timestamp = new_timestamp
            self._save_to_storage()
            self.alarms_changed.emit()
            return True
        return False

    def cancel_alarm(self, alarm_id: str) -> bool:
        if alarm_id in self._alarms:
            del self._alarms[alarm_id]
            self._save_to_storage()
            self.alarms_changed.emit()
            return True
        return False

    def clear_all_alarms(self) -> None:
        self._alarms.clear()
        self._save_to_storage()
        self.alarms_changed.emit()

    def snooze_alarm(self, label: str, snooze_minutes: int = 5) -> AlarmItem:
        clean_lbl = label.replace("[다시 알림] ", "")
        item = self.schedule_alarm(
            snooze_minutes * 60, f"[다시 알림] {clean_lbl}", "snooze"
        )
        item.is_snoozed = True
        return item

    def acknowledge_alarm(self, alarm_id: str, label: str = "") -> dict[str, Any]:
        payload = {"alarm_id": str(alarm_id or ""), "label": str(label or "알람")}
        self.alarm_acknowledged.emit(payload["alarm_id"], payload["label"])
        return payload

    def _check_alarms(self) -> None:
        if not self._alarms:
            return
        now = time.time()
        for alarm_id, item in list(self._alarms.items()):
            rem = item.trigger_timestamp - now
            if not item.triggered and 0.0 < rem <= 600.0 and not getattr(item, "pre_warned", False):
                item.pre_warned = True
                mins = max(1, int(round(rem / 60.0)))
                self.upcoming_alarm_warning.emit(item.alarm_id, item.label, mins)
            if not item.triggered and now >= item.trigger_timestamp:
                item.triggered = True
                del self._alarms[alarm_id]
                self._save_to_storage()
                self.alarm_triggered.emit(item.alarm_id, item.label, item.target_time_str)
                self.alarms_changed.emit()

    def try_parse_chat_alarm(self, text: str) -> Optional[Tuple[AlarmItem, str]]:
        """
        Parses user Korean chat prompt for alarm requests.
        Supports:
          - '10초 뒤에 알람 맞춰줘'
          - '5분 뒤 약 먹기'
          - '1분 뒤 라면 먹기'
          - '오후 5시 30분 회의 알람'
          - '오후 7시 운동'
          - '내일 오전 9시 스트레칭'
        """
        t = text.strip()
        has_alarm_intent = any(w in t for w in ("알람", "타이머", "알림", "리마인더", "깨워", "알려줘", "맞춰", "설정"))
        if not has_alarm_intent and re.search(r"(먹었어|갔어|왔어|했어|봤어|할까|갈까|먹을까)\b", t):
            return None

        # Check for relative time pattern: (\d+)\s*(초|분|시간)\s*(뒤|후)
        rel_match = re.search(r"(\d+)\s*(초|분|시간)\s*(뒤|후)", t)
        if rel_match:
            amount = int(rel_match.group(1))
            if amount <= 0 or amount > 10080:
                return None
            unit = rel_match.group(2)
            seconds = amount
            if unit == "분":
                seconds *= 60
            elif unit == "시간":
                seconds *= 3600

            # Extract label
            label = t
            label = re.sub(r"(\d+)\s*(초|분|시간)\s*(뒤|후)에?", "", label)
            label = re.sub(r"(알람|타이머|알림|리마인더|맞춰줘|해줘|설정해줘|알려줘|등록해줘|부탁해)", "", label).strip()
            # Clean up residual words
            label = re.sub(r"\s+", " ", label).strip()
            if not label:
                label = "알람 시간이에요!"
            else:
                label = f"{label} 시간이에요!"

            item = self.schedule_alarm(seconds, label, t)
            msg = f"⏰ 알람 설정 완료! {amount}{unit} 뒤 ({item.target_time_str})에 [{item.label}]을(를) 3D 입체 팝업으로 알려드릴게요! ✨"
            return item, msg

        # Check for absolute time pattern: (오늘|내일)?\s*(오전|오후)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분)?
        abs_match = re.search(r"(오늘|내일)?\s*(오전|오후)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분)?", t)
        if abs_match:
            day_mod = abs_match.group(1)
            ampm = abs_match.group(2)
            hour = int(abs_match.group(3))
            minute = int(abs_match.group(4) or 0)

            if minute < 0 or minute > 59:
                return None
            if ampm in ("오전", "오후"):
                if hour < 1 or hour > 12:
                    return None
                if ampm == "오후" and hour < 12:
                    hour += 12
                elif ampm == "오전" and hour == 12:
                    hour = 0
            elif hour < 0 or hour > 23:
                return None

            now = datetime.datetime.now()
            target_dt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if day_mod == "내일":
                target_dt += datetime.timedelta(days=1)
            elif target_dt <= now:
                target_dt += datetime.timedelta(days=1)

            label = t
            label = re.sub(r"(오늘|내일)?\s*(오전|오후)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분)?에?", "", label)
            label = re.sub(r"(알람|타이머|알림|리마인더|맞춰줘|해줘|설정해줘|알려줘|등록해줘|부탁해)", "", label).strip()
            label = re.sub(r"\s+", " ", label).strip()
            if not label:
                label = "알람 시간이에요!"
            else:
                label = f"{label} 시간이에요!"

            item = self.schedule_absolute_alarm(target_dt, label, t)
            msg = f"⏰ 알람 설정 완료! {target_dt.strftime('%m월 %d일 %H:%M')}에 [{item.label}]을(를) 3D 입체 팝업으로 알려드릴게요! ✨"
            return item, msg

        return None
