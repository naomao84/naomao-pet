"""Workday Cairn & typing/click rhythm ambient bridge."""

from __future__ import annotations

import time
from typing import Any, Optional

from PyQt6.QtCore import QObject

from core.state import AmbientCompanionState


class WorkdayAmbientBridge(QObject):
    """Connects local typing/click activity bursts to WorkdayCairnManager pacing and subtle 3D reactions."""

    def __init__(
        self,
        state: AmbientCompanionState,
        cairn_manager: Any,
        ppong_win: Any,
        tree_win: Any,
        event_bus: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._state = state
        self._cairn = cairn_manager
        self._event_bus = event_bus
        self.ppong_win = ppong_win
        self.tree_win = tree_win
        self._last_rhythm_pulse = 0.0
        self._activity_bucket = 0

    def on_activity_flushed(self, info: dict) -> None:
        keys = int(info.get("keys", 0) or 0)
        clicks = int(info.get("clicks", 0) or 0)
        live_cpm = int(info.get("live_cpm", 0) or 0)
        delta = keys + clicks
        if delta <= 0:
            return
        if self._event_bus is not None:
            self._event_bus.publish(
                "activity.tick",
                {
                    "keys": keys,
                    "clicks": clicks,
                    "active_seconds": float(info.get("active_seconds", 2.0) or 2.0),
                    "live_cpm": live_cpm,
                },
            )
        self._activity_bucket += delta
        now = time.perf_counter()

        # Subtle rhythm feedback without moving window or stealing focus
        if self._activity_bucket >= 28 and (now - self._last_rhythm_pulse) >= 45.0:
            self._activity_bucket = 0
            self._last_rhythm_pulse = now
            p = self.ppong_win
            if p.isVisible() and getattr(p, "_web_ready", False) and p._state.name == "IDLE":
                p._run_js("typeof window.triggerEmotionEmote === 'function' && window.triggerEmotionEmote('happy');")

        # Accelerate next cairn stone trip smoothly when live input rhythm is active
        if self._cairn is not None and live_cpm >= 40 and hasattr(self._cairn, "_trip_timer"):
            timer = self._cairn._trip_timer
            if timer.isActive() and timer.remainingTime() > 45000 and not self._cairn.state.completed_today:
                reduced_ms = max(40000, int(timer.remainingTime() * 0.88))
                timer.start(reduced_ms)
