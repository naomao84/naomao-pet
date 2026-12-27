"""Office Theater Director: turns Outlook mail, upcoming meetings, PC cleanup & work context into 3D acting."""

from __future__ import annotations

import datetime
import random
import time
from typing import Any, Optional

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from core.state import AmbientCompanionState
from pet_interactive_ai import (
    ProactiveWhisperEngine,
    classify_window_category_nfr01,
    generate_daily_diary_card,
    should_trigger_daily_diary,
)
from ui.overlays import DustBunnyWidget


class OfficeTheaterDirector(QObject):
    """Coordinates restrained, delightful 3D pet acting for office workflows."""

    dust_bunny_cleaned = pyqtSignal(float, int)  # freed_mb, gold_reward

    def __init__(
        self,
        ppong_win: Any,
        tree_win: Any,
        state: AmbientCompanionState,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.ppong_win = ppong_win
        self.tree_win = tree_win
        self._state = state
        self.event_bus: Optional[Any] = None
        self.world_store: Optional[Any] = None
        self.dust_bunny = DustBunnyWidget()
        self.dust_bunny.clicked.connect(self.chomp_dust_bunny_now)
        self._active_dust_reward = 0
        self._active_dust_mb = 0.0
        self._last_wit_time = 0.0
        self._announced_wit_keys: set[str] = set()
        self._diary_slots_done: set[str] = set()
        self.whisper_engine = ProactiveWhisperEngine(event_bus=None)

        self._wit_timer = QTimer(self)
        self._wit_timer.setInterval(60 * 1000)
        self._wit_timer.timeout.connect(self.check_contextual_wit)
        self._wit_timer.start()

    def attach_event_bus(self, event_bus: Any, world_store: Any) -> None:
        self.event_bus = event_bus
        self.world_store = world_store
        self.whisper_engine.event_bus = event_bus

    def _is_quiet(self) -> bool:
        p = self.ppong_win
        coord = getattr(p, "coordinator", None)
        if coord is not None and hasattr(coord, "is_focus_active") and coord.is_focus_active():
            return True
        prefs = getattr(p, "_prefs", None)
        return bool(
            getattr(prefs, "zen_mode", False)
            or getattr(prefs, "ghost_mode", False)
            or getattr(prefs, "work_safe", False)
            or getattr(p, "_is_fullscreen_suppressed", False)
        )

    def on_urgent_mail(self, sender_name: str, subject: str) -> None:
        """Pet delivers a paper-plane/letter emote toward corner with a concise summary bubble."""
        p = self.ppong_win
        if not p.isVisible():
            return
        self._state.gold += 15
        milestone_msg = self._state.grant_office_milestone("mail_check")
        self._state.save()
        if not getattr(p._prefs, "zen_mode", False) and not p.is_action_busy(include_locomotion=True):
            p.play_solo_action("paper_plane", custom_speech=f"✉️ [{sender_name}]님 새 메일!\n'{subject[:24]}'")
        else:
            p.trigger_3d_action("Wave", emotion="curious")
            p.speech_bubble.show_message(f"✉️ [{sender_name}] 메일 도착! '{subject[:24]}'", duration_ms=5000)
        if milestone_msg and hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.set_feedback(milestone_msg)
            p.ambient_hub.refresh_ui()

    def on_upcoming_meeting(self, label: str, minutes_left: int) -> None:
        """10-minute pre-meeting warning: pet waves a mini cheering flag gently."""
        p = self.ppong_win
        if not p.isVisible():
            return
        if not p.is_action_busy(include_locomotion=True):
            p.play_solo_action("meeting_flag", custom_speech=f"🚩 {minutes_left}분 뒤 일정: {label[:24]}")
        else:
            p.trigger_3d_action("Wave", emotion="happy")
            p.speech_bubble.show_message(f"🚩 {minutes_left}분 뒤 일정이에요: {label[:24]}", duration_ms=4800)

    def on_pc_cleaned(self, freed_mb: float, load_pct: int, show_bubble: bool = True) -> int:
        """Spawns a cute DustBunnyWidget scaled to freed_mb and rewards cleanup snack chomping."""
        p = self.ppong_win
        freed = max(1.0, float(freed_mb))
        reward_gold = max(12, min(120, int(round(freed * 1.2)) + 12))
        self._active_dust_mb = freed
        self._active_dust_reward = reward_gold

        quiet = self._is_quiet()
        if not quiet:
            avail = p._current_available_geometry()
            dx = max(avail.left() + 40, min(avail.right() - 140, int(p._pos_x + p.WINDOW_W * 0.5 + random.choice((-110, 110)))))
            dy = int(p._taskbar_floor_y(avail) + p.WINDOW_H - 130)
            self.dust_bunny.spawn_at(dx, dy, freed)

        milestone_msg = self._state.grant_office_milestone("pc_clean")
        self._state.save()
        if self.world_store is not None:
            self.world_store.ingest_activity_tick(active_seconds=50.0)
            self.world_store.add_rewards(star_shards=1, mood_boost=3, pet_xp=20)
        if self.event_bus is not None:
            self.event_bus.publish(
                "cleaner.completed",
                {"freed_mb": round(freed, 1), "load_pct": int(load_pct), "star_shards": 1, "energy_gain": 25},
            )
        if show_bubble and not quiet and p.isVisible():
            p.trigger_3d_action("HappySpin", emotion="excited")
            p.speech_bubble.show_message(
                f"🧹 메모리 {freed:.1f}MB 정리! 별조각 +1 · 집중 +25pt (+{reward_gold}G · 사용률 {load_pct}%)",
                duration_ms=4200,
                replies=[("💨 먼지 뭉치 먹이기!", "reply_chomp_dust")],
            )
        if milestone_msg and hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.set_feedback(milestone_msg)
            p.ambient_hub.refresh_ui()
        if not quiet:
            QTimer.singleShot(2800, self.chomp_dust_bunny_now)
        return reward_gold

    def chomp_dust_bunny_now(self) -> int:
        if not self.dust_bunny.isVisible() and self._active_dust_reward <= 0:
            return 0
        self.dust_bunny.hide()
        reward = self._active_dust_reward or 15
        freed = self._active_dust_mb or 5.0
        self._active_dust_reward = 0
        self._state.gold += reward
        self._state.add_pet_xp(18)
        self._state.save()
        p = self.ppong_win
        if p.isVisible():
            p.trigger_3d_action("Snack", emotion="loving")
            p.speech_bubble.show_message(f"😋 먼지 뭉치({freed:.0f}MB) 싹싹 청소 완료! (+{reward}G)", duration_ms=3200)
        self.dust_bunny_cleaned.emit(freed, reward)
        return reward

    def generate_contextual_wit(self, now_dt: Optional[datetime.datetime] = None) -> Optional[tuple[str, str]]:
        """Returns (context_key, 1-line witty message) for lunch, pre-clockout, 2h focus, or late night."""
        dt = now_dt or datetime.datetime.now()
        hm = dt.hour * 60 + dt.minute
        focus_sec = float(self._state.typing_stats.get("focus_seconds_today", 0.0))

        if 11 * 60 + 50 <= hm <= 13 * 60:
            return ("lunch_time", "🍱 점심시간이에요! 맛있는 식사로 에너지 충전하고 오세요~")
        if 16 * 60 + 30 <= hm < 17 * 60:
            return ("pre_clockout", "🌅 퇴근 30분 전! 마무리 정리하고 산뜻하게 칼퇴 준비해요~")
        if focus_sec >= 7200.0:
            return ("continuous_typing_2h", "☕ 2시간 넘게 열일 중이시네요! 30초만 어깨 스트레칭 어때요?")
        if dt.hour >= 22:
            return ("late_night", "🌙 늦은 밤까지 고생 많으세요! 물 한 잔 마시며 쉬엄쉬엄 해요~")
        return None

    def check_contextual_wit(self, force: bool = False) -> Optional[str]:
        p = self.ppong_win
        if self._is_quiet():
            return None
        if not p.isVisible() or p.chat_bar.isVisible() or p.speech_bubble.isVisible():
            return None
        now = time.perf_counter()
        if not force and (now - self._last_wit_time) < 25 * 60.0:
            return None
        res = self.generate_contextual_wit()
        if res is None:
            return None
        ckey, msg = res
        day_key = f"{time.strftime('%Y-%m-%d')}:{ckey}"
        if not force and day_key in self._announced_wit_keys:
            return None
        self._announced_wit_keys.add(day_key)
        self._last_wit_time = now
        p.speech_bubble.show_message(msg, duration_ms=4600)
        return msg

    def maybe_emit_proactive_whisper(
        self,
        raw_window_title: str = "",
        *,
        now_ts: Optional[float] = None,
        fullscreen: Optional[bool] = None,
        focus_dnd: Optional[bool] = None,
        zen_mode: Optional[bool] = None,
        ghost_mode: Optional[bool] = None,
        work_safe: Optional[bool] = None,
        custom_text: Optional[str] = None,
        trigger_reason: str = "idle_check",
    ) -> Optional[dict[str, Any]]:
        """NFR-01/REQ-07.2 quiet proactive whisper gated by fullscreen/DND/Zen/Ghost/Work-Safe."""
        p = self.ppong_win
        prefs = getattr(p, "_prefs", None)
        coord = getattr(p, "coordinator", None)
        is_focus = bool(coord is not None and hasattr(coord, "is_focus_active") and coord.is_focus_active())
        payload = self.whisper_engine.maybe_whisper(
            raw_window_title,
            now_ts=now_ts,
            fullscreen=bool(getattr(p, "_is_fullscreen_suppressed", False)) if fullscreen is None else bool(fullscreen),
            focus_dnd=is_focus if focus_dnd is None else bool(focus_dnd),
            zen_mode=bool(getattr(prefs, "zen_mode", False)) if zen_mode is None else bool(zen_mode),
            ghost_mode=bool(getattr(prefs, "ghost_mode", False)) if ghost_mode is None else bool(ghost_mode),
            work_safe=bool(getattr(prefs, "work_safe", False)) if work_safe is None else bool(work_safe),
            custom_text=custom_text,
            trigger_reason=trigger_reason,
        )
        if payload is not None and p is not None and hasattr(p, "speech_bubble") and getattr(p, "isVisible", lambda: False)():
            try:
                p.speech_bubble.show_message(payload["text"], duration_ms=payload["duration_ms"])
            except Exception:
                pass
        return payload

    def emit_daily_diary(
        self,
        stats: Optional[dict[str, Any]] = None,
        llm_client: Optional[Any] = None,
        now_dt: Optional[datetime.datetime] = None,
        memory_store: Optional[Any] = None,
        force: bool = False,
    ) -> Optional[dict[str, Any]]:
        """Generates and publishes Today's 3-Line Work Diary (REQ-07.3, 100% offline fallback)."""
        dt = now_dt or datetime.datetime.now()
        if not force:
            slot_hour = should_trigger_daily_diary(dt, triggered_slots=self._diary_slots_done)
            if slot_hour is None:
                return None
            self._diary_slots_done.add(f"{dt.strftime('%Y-%m-%d')}:{slot_hour}")
        merged = dict(stats or {})
        if not merged and self._state is not None:
            tstats = getattr(self._state, "typing_stats", {}) or {}
            merged = {
                "keystrokes": int(tstats.get("keys_today", 0) or 0),
                "focus_seconds": float(tstats.get("focus_seconds_today", 0.0) or 0.0),
                "cairn_stones": int(getattr(self._state, "cairn_stones_today", 0) or 0),
                "visitors": int(getattr(self._state, "visitors_today", 0) or 0),
                "seeds_today": int(getattr(self._state, "work_seeds", 0) or 0),
            }
        mem = memory_store if memory_store is not None else getattr(self.ppong_win, "memory_store", None)
        return generate_daily_diary_card(
            merged,
            llm_client=llm_client,
            event_bus=self.event_bus,
            now_dt=dt,
            memory_store=mem,
        )

    def cleanup(self) -> None:
        self._wit_timer.stop()
        self.dust_bunny.close()
