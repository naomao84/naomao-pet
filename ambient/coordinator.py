"""MultiPetCoordinator: orchestrates dual-pet physics, games, cairn loop, window perching, visitors & theater."""

from __future__ import annotations

import math
import random
import time
from typing import Any, Optional

from PyQt6.QtCore import QObject, QTimer, Qt
from PyQt6.QtGui import QGuiApplication

from ambient.cairn_loop import WorkdayAmbientBridge
from ambient.micro_toys import MicroToyDirector
from ambient.visitor_ecosystem import AmbientVisitorManager
from ambient.window_physics import WindowPerchPhysicsController
from core import runtime as _rt
from core.state import PetState
from core.win32_desktop import DwmVSyncClock
from diorama_controller import DioramaController, DioramaStateStore, DioramaWorkshopPopup
from expedition_engine import ExpeditionEngine, ExpeditionPopupWidget
from game_event_bus import GameEventBus, PetWorldStateStore
from micro_event_director import MicroEventDirector
from pet_interactive_ai import COOP_HOBBY_CATALOG, DUAL_SPORTS_CATALOG, SportsBallOverlayWidget
from services.office_theater import OfficeTheaterDirector
from ui.components.popup_shell import WalletBridge
from workday_cairn import WorkdayCairnManager


class MultiPetCoordinator(QObject):
    """Coordinates desktop coexistence, mutual interactions, and ambient companion subsystems."""

    def __init__(
        self,
        ppong_win: Any,
        tree_win: Any,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.ppong_win = ppong_win
        self.tree_win = tree_win
        self.ppong_win.coordinator = self
        self.tree_win.coordinator = self
        self._last_social_time = time.perf_counter()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._social_deck: list[str] = []
        self._last_social_key: str = ""
        self._last_bump_time = 0.0

        self._game_mode = "none"
        self._game_start_time = 0.0
        self._game_last_tick = 0.0
        self._race_dir = 1.0
        self._race_finish_x = 0.0
        self._race_speed_p = 240.0
        self._race_speed_t = 240.0
        self._race_boost_timer = 0.0
        self._tag_chaser: Optional[Any] = None
        self._tag_runner: Optional[Any] = None
        self._tag_duration = 8.0
        self._duel_phase = 0
        self._duel_center_x = 500.0
        self._duel_center_y = 500.0
        self._peek_hider: Optional[Any] = None
        self._peek_seeker: Optional[Any] = None
        self._peek_popped = False
        self._pass_holder: Optional[Any] = None
        self._pass_count = 0
        self._pass_label = "📁 공유 폴더"
        self._wake_sleeper: Optional[Any] = None
        self._wake_poker: Optional[Any] = None
        self._wake_poked = False
        self._sports_ball_widget = SportsBallOverlayWidget()
        self._sport_key = "soccer"
        self._sport_from_pet: Optional[Any] = None
        self._sport_to_pet: Optional[Any] = None
        self._sport_t = 0.0
        self._sport_rally_count = 0
        self._sport_target_rallies = 6
        self._sport_spin = 0.0
        self._coop_hobby_key = "camping"
        self._coop_phase = 0
        self._recoil_vx_p = 0.0
        self._recoil_vy_p = 0.0
        self._recoil_vx_t = 0.0
        self._recoil_vy_t = 0.0
        self._recoil_timer = 0.0

        self._social_timer = QTimer(self)
        self._social_timer.setInterval(random.randint(11000, 22000))
        self._social_timer.timeout.connect(self._on_social_tick)
        self._social_timer.start()

        if hasattr(self.ppong_win, "_roam_tick_timer"):
            self.ppong_win._roam_tick_timer.stop()
        if hasattr(self.tree_win, "_roam_tick_timer"):
            self.tree_win._roam_tick_timer.stop()
        screen = QGuiApplication.primaryScreen()
        refresh_hz = float(screen.refreshRate() or 60.0) if screen else 60.0
        col_tick_ms = max(8, min(16, int(round(1000.0 / max(60.0, refresh_hz)))))
        self._collision_timer = QTimer(self)
        self._collision_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._collision_timer.setInterval(col_tick_ms)
        self._collision_timer.timeout.connect(self._on_master_frame_tick)

        self._vsync_clock: Optional[DwmVSyncClock] = DwmVSyncClock(self)
        self._vsync_clock.vsync_tick.connect(self._on_vsync_frame_tick, Qt.ConnectionType.QueuedConnection)
        self._vsync_clock.fallback_needed.connect(self._on_vsync_fallback, Qt.ConnectionType.QueuedConnection)
        self._vsync_clock.start()

        self._social_finish_timer = QTimer(self)
        self._social_finish_timer.setSingleShot(True)
        self._social_finish_cb = None
        self._social_finish_timer.timeout.connect(self._run_social_finish_cb)
        self._dialogue_timers: list[QTimer] = []

        shared_state = ppong_win.rpg_state
        data_dir = getattr(getattr(shared_state, "save_path", None), "parent", _rt.DATA_DIR)
        self.cairn_manager = WorkdayCairnManager(
            ppong_win,
            tree_win,
            self,
            data_dir,
            font_family=_rt.APP_FONT_FAMILY,
            parent=self,
        )
        self.event_bus = GameEventBus(parent=self)
        self.world_store = PetWorldStateStore(
            data_dir,
            event_bus=self.event_bus,
            ambient_state=shared_state,
        )
        self.cairn_manager.attach_event_bus(self.event_bus, self.world_store)
        self.ambient_bridge = WorkdayAmbientBridge(
            shared_state,
            self.cairn_manager,
            ppong_win,
            tree_win,
            event_bus=self.event_bus,
            parent=self,
        )
        self.expedition_engine = ExpeditionEngine(
            self.world_store,
            event_bus=self.event_bus,
            ppong_win=ppong_win,
            parent=self,
        )
        self._expedition_popup = ExpeditionPopupWidget(
            self.expedition_engine,
            font_family=_rt.APP_FONT_FAMILY,
            always_on_top=getattr(ppong_win, "_always_on_top", True),
        )
        self.diorama_store = DioramaStateStore(data_dir)
        self.diorama_controller = DioramaController(
            self.diorama_store,
            self.world_store,
            event_bus=self.event_bus,
            ppong_win=ppong_win,
            parent=self,
        )
        self._diorama_popup = DioramaWorkshopPopup(
            self.diorama_controller,
            font_family=_rt.APP_FONT_FAMILY,
            always_on_top=getattr(ppong_win, "_always_on_top", True),
        )
        self.wallet_bridge = WalletBridge(shared_state, self.world_store, ppong_win, parent=self)
        for hub_owner in (ppong_win, tree_win):
            hub = getattr(hub_owner, "ambient_hub", None)
            if hub is not None and hasattr(hub, "attach_wallet_bridge"):
                hub.attach_wallet_bridge(self.wallet_bridge)
        self._diorama_popup.attach_wallet_bridge(self.wallet_bridge)
        self._expedition_popup.attach_wallet_bridge(self.wallet_bridge)
        self.diorama_controller.state_changed.connect(self.wallet_bridge.notify_sync)
        self.expedition_engine.state_changed.connect(self.wallet_bridge.notify_sync)
        self.micro_event_director = MicroEventDirector(
            self.world_store,
            event_bus=self.event_bus,
            ppong_win=ppong_win,
            diorama_controller=self.diorama_controller,
            parent=self,
        )
        self.event_bus.subscribe("personality.updated", self._on_personality_updated)
        self.event_bus.subscribe("return_gift.granted", self._on_return_gift_granted)
        QTimer.singleShot(1800, self._check_startup_return_gift)
        self.perch_controller = WindowPerchPhysicsController(ppong_win, tree_win, shared_state, self.cairn_manager, parent=self)
        self.visitor_manager = AmbientVisitorManager(ppong_win, shared_state, parent=self, event_bus=self.event_bus)
        self.micro_toys = MicroToyDirector(shared_state, parent=self)
        self.office_theater = OfficeTheaterDirector(ppong_win, tree_win, shared_state, parent=self)
        self.office_theater.attach_event_bus(self.event_bus, self.world_store)

        self.ghost_mode_active: bool = False
        self._meeting_active: bool = False
        self._meeting_auto_focus_active: bool = False
        self._pre_meeting_zen: bool = False
        self.core_loop_bridge: Optional[Any] = None
        self._init_gacha_reward_bridge(shared_state)

        # Fuse Outlook meeting & Alarm acknowledgement into positive GameEventBus rewards
        outlook_svc = getattr(ppong_win, "outlook_service", None)
        if outlook_svc is not None:
            if hasattr(outlook_svc, "meeting_started"):
                outlook_svc.meeting_started.connect(self._on_outlook_meeting_started)
            if hasattr(outlook_svc, "meeting_finished"):
                outlook_svc.meeting_finished.connect(self._on_outlook_meeting_finished)

        alarm_mgr = getattr(ppong_win, "alarm_manager", None)
        if alarm_mgr is not None and hasattr(alarm_mgr, "alarm_acknowledged"):
            alarm_mgr.alarm_acknowledged.connect(self._on_alarm_acknowledged)

        self._init_v25_fun_runtime(shared_state)

    def _init_v25_fun_runtime(self, shared_state: Any) -> None:
        """Wires Stage 1-3 v25 FunLoopController, FunBridgeAdapter, CompactFunHudOverlay, and bus handlers."""
        self._v25_unsubs: list[Any] = []
        self._typing_tracker_v25: Optional[Any] = None
        self.fun_bridge: Optional[Any] = None
        self.fun_loop: Optional[Any] = None
        self.compact_fun_hud: Optional[Any] = None

        run_js = getattr(self.ppong_win, "_run_js", None)
        try:
            from core.fun_loop_v25 import FunBridgeAdapter, FunLoopController

            self.fun_bridge = FunBridgeAdapter(run_js if callable(run_js) else (lambda _js: None))
            self.fun_loop = FunLoopController(
                shared_state,
                self.world_store,
                self.event_bus,
                diorama_store=self.diorama_controller.store,
                cairn_state=self.cairn_manager.state,
            )
        except Exception:
            pass

        try:
            from ui.overlays import CompactFunHudOverlay

            self.compact_fun_hud = CompactFunHudOverlay(
                self.ppong_win,
                run_js=run_js if callable(run_js) else None,
                always_on_top=getattr(self.ppong_win, "_always_on_top", True),
            )
            self.compact_fun_hud.attach_event_bus(self.event_bus)
            self.compact_fun_hud.hide()
        except Exception:
            pass

        self._wire_v25_window_buses()

        for topic, handler in (
            ("v25.synergy_activated", self._on_v25_synergy_activated),
            ("v25.pet_juice_trigger", self._on_v25_pet_juice_trigger),
            ("v25.proactive_whisper", self._on_v25_proactive_whisper),
            ("v25.outlook_story_event", self._on_v25_outlook_story_event),
            ("v25.rare_visitor_spawned", self._on_v25_rare_visitor_spawned),
        ):
            unsub = self.event_bus.subscribe(topic, handler)
            if callable(unsub):
                self._v25_unsubs.append(unsub)

    def _wire_v25_window_buses(self) -> None:
        """Connects alarm_manager and outlook_hud on ppong_win to GameEventBus and focus hooks when present."""
        for attr in ("alarm_manager", "outlook_hud"):
            obj = getattr(self.ppong_win, attr, None)
            if obj is not None and hasattr(obj, "set_event_bus"):
                try:
                    obj.set_event_bus(self.event_bus)
                except Exception:
                    pass
        alarm_mgr = getattr(self.ppong_win, "alarm_manager", None)
        if alarm_mgr is not None and hasattr(alarm_mgr, "set_focus_hooks"):
            try:
                alarm_mgr.set_focus_hooks(
                    on_motion_change=self._on_v25_focus_motion,
                    on_asmr_change=self._on_v25_focus_asmr,
                )
            except Exception:
                pass

    def _on_v25_focus_motion(self, active: bool, motion_name: str = "") -> None:
        if self.is_focus_active():
            return
        if hasattr(self.ppong_win, "trigger_3d_action"):
            action = str(motion_name or ("Sit" if active else "Idle"))
            try:
                self.ppong_win.trigger_3d_action(action, duration_ms=2400, emotion="calm" if active else "happy")
            except Exception:
                pass

    def _on_v25_focus_asmr(self, layer_id: str, enabled: bool) -> None:
        if self.fun_bridge is None:
            return
        try:
            self.fun_bridge.set_asmr_layer(str(layer_id or "rain_soft"), 0.35 if enabled else 0.0, bool(enabled))
        except Exception:
            pass

    def _on_v25_rare_visitor_spawned(self, _payload: Optional[dict[str, Any]] = None) -> None:
        if self.fun_bridge is None:
            return
        try:
            self.fun_bridge.play_juice_sfx("visitor_bell")
        except Exception:
            pass

    def attach_v25_runtime(self, typing_tracker: Optional[Any] = None) -> None:
        """Attaches GlobalTypingTracker and window services to the v25 GameEventBus."""
        self._typing_tracker_v25 = typing_tracker
        if typing_tracker is not None and hasattr(typing_tracker, "attach_event_bus"):
            try:
                typing_tracker.attach_event_bus(self.event_bus)
            except Exception:
                pass
        self._wire_v25_window_buses()

    def _on_v25_synergy_activated(self, payload: Optional[dict[str, Any]] = None) -> None:
        if self.fun_bridge is None:
            return
        data = dict(payload or {})
        synergy_id = str(data.get("synergy_id") or "none")
        aura_hex = str(data.get("aura_color") or "#FFD54F")
        active = bool(data.get("active", False))
        try:
            self.fun_bridge.apply_synergy_aura(synergy_id, aura_hex, active)
        except Exception:
            pass

    def _on_v25_pet_juice_trigger(self, payload: Optional[dict[str, Any]] = None) -> None:
        if self.fun_bridge is None:
            return
        data = dict(payload or {})
        intensity = float(data.get("squash_intensity", 0.0) or 0.0)
        duration_ms = int(data.get("squash_duration_ms", 0) or 0)
        if intensity > 0.0 and duration_ms > 0:
            try:
                self.fun_bridge.trigger_squash(intensity, duration_ms)
            except Exception:
                pass
        sfx_key = str(data.get("sfx_key") or "").strip()
        if sfx_key:
            try:
                self.fun_bridge.play_juice_sfx(sfx_key, data.get("volume_override", None))
            except Exception:
                pass

    def _on_v25_proactive_whisper(self, payload: Optional[dict[str, Any]] = None) -> None:
        if self.is_focus_active():
            return
        data = dict(payload or {})
        text = str(data.get("text") or "").strip()
        if not text:
            return
        duration_ms = max(1000, min(5000, int(data.get("duration_ms", 3000) or 3000)))
        bubble = getattr(self.ppong_win, "speech_bubble", None)
        if bubble is not None and hasattr(bubble, "show_message"):
            try:
                bubble.show_message(text, duration_ms=duration_ms)
            except Exception:
                pass
        sfx_key = str(data.get("sfx_key") or "").strip()
        if sfx_key and self.fun_bridge is not None:
            try:
                self.fun_bridge.play_juice_sfx(sfx_key)
            except Exception:
                pass

    def _on_v25_outlook_story_event(self, payload: Optional[dict[str, Any]] = None) -> None:
        if self.is_focus_active():
            return
        data = dict(payload or {})
        category = str(data.get("category") or "")
        count = max(0, int(data.get("count", 0) or 0))
        if category in ("mail_arrived", "inbox_burst"):
            action, emotion = "Wave", "curious"
            cue_text = f"새 편지 {count}통이 도착했어요! ✉️" if count > 0 else "새 편지가 도착했어요! ✉️"
        elif category in ("meeting_soon", "meeting_start", "busy_block"):
            action, emotion = "Jump", "happy"
            cue_text = "곧 일정 시간이에요! ⏰"
        else:
            action, emotion = "HappySpin", "happy"
            cue_text = "잠깐 숨 돌려도 좋아요 ✨"
        if hasattr(self.ppong_win, "trigger_3d_action"):
            try:
                self.ppong_win.trigger_3d_action(action, duration_ms=2200, emotion=emotion)
            except Exception:
                pass
        bubble = getattr(self.ppong_win, "speech_bubble", None)
        if bubble is not None and hasattr(bubble, "show_message"):
            try:
                bubble.show_message(cue_text, duration_ms=3000)
            except Exception:
                pass
        if self.fun_bridge is not None:
            try:
                self.fun_bridge.trigger_squash(0.35, 220)
            except Exception:
                pass

    def _init_gacha_reward_bridge(self, shared_state: Any) -> None:
        """Binds CoreLoopRewardBridge (gacha.economy) and live WalletBridge sync hooks without bloating main.py."""
        sync_topics = (
            "gacha.pull_completed",
            "gacha.reward_granted",
            "gacha.ticket_granted",
            "gacha.pulled",
            "gacha.pity_reached",
            "gacha.currency_changed",
            "gacha.recycle_completed",
            "gacha.duplicate_recycled",
            "gacha.exchange_completed",
            "gacha.item_exchanged",
            "gacha.fusion_completed",
            "gacha.awakened",
            "expedition.completed",
            "cairn.daily_settled",
            "micro_event.resolved",
        )
        for topic in sync_topics:
            self.event_bus.subscribe(topic, self._on_gacha_economy_event)

        try:
            from gacha.economy import CoreLoopRewardBridge
        except Exception:
            return

        try:
            bridge = CoreLoopRewardBridge(
                shared_state,
                self.world_store,
                self.event_bus,
                self.wallet_bridge,
            )
        except Exception:
            return
        self.bind_gacha_reward_bridge(bridge)

    def bind_gacha_reward_bridge(self, bridge: Any) -> None:
        """Attaches a CoreLoopRewardBridge instance and connects its wallet sync signal if present."""
        self.core_loop_bridge = bridge
        if hasattr(bridge, "attach"):
            try:
                bridge.attach()
            except Exception:
                pass
        elif hasattr(bridge, "attach_event_bus") and not getattr(bridge, "_bus_attached", False):
            try:
                bridge.attach_event_bus(self.event_bus)
            except Exception:
                pass
        if hasattr(bridge, "reward_granted") and hasattr(bridge.reward_granted, "connect"):
            try:
                bridge.reward_granted.connect(self._on_gacha_economy_event)
            except Exception:
                pass
        if hasattr(bridge, "wallet_changed") and hasattr(bridge.wallet_changed, "connect"):
            try:
                bridge.wallet_changed.connect(self.sync_wallet_and_gacha_ui)
            except Exception:
                pass

    def sync_wallet_and_gacha_ui(self, *_args: Any) -> None:
        """Synchronizes gold, gacha tickets, and star_shards across state stores, WalletBridge, and visible hubs."""
        st = getattr(self.ppong_win, "rpg_state", None)
        ws = getattr(self, "world_store", None)
        if st is not None and ws is not None:
            if hasattr(ws, "sync_with_ambient_state"):
                try:
                    ws.sync_with_ambient_state(st)
                except Exception:
                    pass
            amb_tickets = getattr(st, "gacha_tickets", None)
            if isinstance(amb_tickets, dict) and hasattr(ws, "gacha_tickets"):
                try:
                    ws.gacha_tickets = dict(amb_tickets)
                except Exception:
                    pass
        if hasattr(self, "wallet_bridge") and self.wallet_bridge is not None:
            try:
                self.wallet_bridge.notify_sync()
            except Exception:
                pass
        for w in (self.ppong_win, self.tree_win):
            hub = getattr(w, "ambient_hub", None)
            if hub is not None and hub.isVisible() and hasattr(hub, "refresh_ui"):
                try:
                    hub.refresh_ui()
                except Exception:
                    pass

    def _on_gacha_economy_event(self, payload: Optional[dict[str, Any]] = None) -> None:
        """Handles economy/gacha bus events: updates WalletBridge live and routes notices through 5-tier suppression."""
        data = dict(payload or {})
        self.sync_wallet_and_gacha_ui()
        msg = str(data.get("notice") or data.get("message") or "")
        std_t = int(data.get("standard_ticket", data.get("standard", 0)) or 0)
        pck_t = int(data.get("pickup_ticket", data.get("pickup", 0)) or 0)
        shards = int(data.get("star_shards", 0) or 0)
        if not msg and (std_t > 0 or pck_t > 0):
            parts = []
            if std_t > 0:
                parts.append(f"뽑기 티켓 +{std_t}장")
            if pck_t > 0:
                parts.append(f"픽업 티켓 +{pck_t}장")
            if shards > 0:
                parts.append(f"별조각 +{shards}개")
            msg = f"🎁 {' · '.join(parts)} 획득!"
        if msg and not bool(data.get("silent", False)):
            self.dispatch_gacha_notice(
                msg,
                kind=str(data.get("kind") or "gacha_reward"),
                payload=data,
            )

    def get_gacha_suppression_tier(self, pet: Optional[Any] = None) -> str:
        return self.perch_controller.get_gacha_suppression_tier(pet or self.ppong_win)

    def get_gacha_suppression_policy(self, pet: Optional[Any] = None) -> Any:
        return self.perch_controller.get_gacha_suppression_policy(pet or self.ppong_win)

    def dispatch_gacha_notice(
        self,
        message: str,
        *,
        kind: str = "gacha_reward",
        payload: Optional[dict[str, Any]] = None,
        pet: Optional[Any] = None,
        duration_ms: int = 3200,
    ) -> bool:
        return self.perch_controller.dispatch_gacha_notice(
            message,
            kind=kind,
            payload=payload,
            pet=pet or self.ppong_win,
            duration_ms=duration_ms,
        )

    def flush_deferred_gacha_notices(self, pet: Optional[Any] = None) -> Optional[str]:
        if self.perch_controller.should_suppress_gacha_notice(pet or self.ppong_win):
            return None
        if self.core_loop_bridge is not None and hasattr(self.core_loop_bridge, "flush_suppressed_notifications"):
            try:
                suppressed = self.core_loop_bridge.flush_suppressed_notifications() or []
                for item in suppressed:
                    self.perch_controller.deferred_gacha_queue.enqueue(item, kind="core_loop_reward")
            except Exception:
                pass
        return self.perch_controller.flush_deferred_gacha_notices(pet or self.ppong_win)

    def is_focus_active(self) -> bool:
        """Unified focus/ghost/fullscreen/meeting/zen/work-safe check across all ambient subsystems."""
        if self.ghost_mode_active:
            return True
        if getattr(self, "_meeting_auto_focus_active", False):
            return True
        if hasattr(self, "perch_controller") and self.perch_controller.is_fullscreen_hidden():
            return True
        rpg = getattr(self.ppong_win, "rpg_state", None)
        prefs = getattr(self.ppong_win, "_prefs", None)
        return bool(
            getattr(rpg, "zen_mode", False)
            or getattr(prefs, "zen_mode", False)
            or getattr(rpg, "work_safe_mode", False)
            or getattr(prefs, "work_safe_mode", False)
        )

    def set_focus_mode(self, enabled: bool, source: str = "manual", show_bubble: bool = False) -> None:
        self.ppong_win.set_zen_mode(bool(enabled), show_bubble=show_bubble)
        if enabled:
            self.perch_controller.abort_active_gacha_vfx()
        else:
            self.perch_controller._sync_gacha_suppression_transition()
        self.wallet_bridge.notify_sync()
        self.event_bus.publish("ux.focus_mode_changed", {"enabled": bool(enabled), "source": source})

    def set_ghost_mode(self, enabled: bool, show_bubble: bool = False) -> bool:
        enabled = bool(enabled)
        if self.ghost_mode_active == enabled:
            return self.ghost_mode_active
        self.ghost_mode_active = enabled
        ghost_op = max(0.10, min(0.60, float(getattr(getattr(self.ppong_win, "_prefs", None), "ghost_mode_opacity", 0.25))))
        if enabled:
            self._stop_minigame()
            self.perch_controller.abort_active_gacha_vfx()
            self.micro_event_director.beacon.hide_beacon()
            self.micro_event_director.dialog.hide()
            self._expedition_popup.hide()
            self._diorama_popup.hide()
            if getattr(self, "compact_fun_hud", None) is not None:
                self.compact_fun_hud.hide()
            for w in (self.ppong_win, self.tree_win):
                if hasattr(w, "radial_menu"):
                    w.radial_menu.close_all()
                if hasattr(w, "speech_bubble"):
                    w.speech_bubble.hide()
                w.cancel_all_active_actions()
                w._set_win32_click_through(True)
                w._current_opacity = ghost_op
                w.setWindowOpacity(ghost_op)
                w.set_render_suspended(True)
            cw = getattr(self.cairn_manager, "widget", None)
            if cw is not None and hasattr(cw, "_set_3d_suspended"):
                cw._set_3d_suspended(True)
        else:
            rpg = getattr(self.ppong_win, "rpg_state", None)
            is_zen = bool(getattr(rpg, "zen_mode", False))
            is_ws = bool(getattr(rpg, "work_safe_mode", False))
            fs_hidden = self.perch_controller.is_fullscreen_hidden()
            restore_op = 0.72 if is_zen else (0.78 if is_ws else 1.0)
            for w in (self.ppong_win, self.tree_win):
                w._set_win32_click_through(is_zen or is_ws)
                w._current_opacity = restore_op
                w.setWindowOpacity(restore_op)
                if not is_zen and not fs_hidden:
                    w.set_render_suspended(False)
                    w._schedule_next_decision(2200, 3800)
            cw = getattr(self.cairn_manager, "widget", None)
            if cw is not None and hasattr(cw, "_set_3d_suspended") and not is_zen and not fs_hidden and cw.isVisible():
                cw._set_3d_suspended(False)
            if show_bubble and not is_zen and self.ppong_win.isVisible():
                self.ppong_win.speech_bubble.show_message("✨ 유령 모드 해제! 다시 함께해요~", duration_ms=2400)

        for w in (self.ppong_win, self.tree_win):
            act = getattr(w, "act_ghost_mode", None)
            if act is not None and act.isChecked() != enabled:
                act.blockSignals(True)
                act.setChecked(enabled)
                act.blockSignals(False)

        self.perch_controller._sync_gacha_suppression_transition()
        self.wallet_bridge.notify_sync()
        self.event_bus.publish("ux.ghost_mode_changed", {"enabled": enabled, "opacity": ghost_op if enabled else 1.0})
        return self.ghost_mode_active

    def toggle_ghost_mode(self) -> bool:
        return self.set_ghost_mode(not self.ghost_mode_active, show_bubble=False)

    def _on_outlook_meeting_started(self, info: dict) -> None:
        self._meeting_active = True
        self.event_bus.publish("outlook.meeting_started", info)
        auto_focus = bool(getattr(getattr(self.ppong_win, "_prefs", None), "auto_focus_during_meeting", True))
        if auto_focus and not self.ghost_mode_active:
            self._pre_meeting_zen = bool(getattr(self.ppong_win.rpg_state, "zen_mode", False))
            self._meeting_auto_focus_active = True
            self.perch_controller.abort_active_gacha_vfx()
            if not self._pre_meeting_zen:
                self.set_focus_mode(True, source="meeting", show_bubble=False)

    def _on_outlook_meeting_finished(self, info: dict) -> None:
        self._meeting_active = False
        if self._meeting_auto_focus_active:
            self._meeting_auto_focus_active = False
            if not self._pre_meeting_zen:
                self.set_focus_mode(False, source="meeting", show_bubble=False)
        self.perch_controller._sync_gacha_suppression_transition()

        energy_res = self.world_store.ingest_activity_tick(active_seconds=90.0)
        self.world_store.add_rewards(gold=35, mood_boost=4, pet_xp=25)
        self.world_store.add_personality_points(
            {"archivist": 6, "clockout_guardian": 6},
            source="outlook_meeting",
        )
        self.wallet_bridge.notify_sync()
        payload = {
            **dict(info or {}),
            "energy_gain": energy_res.get("energy_gain", 45),
            "gold_gain": 35,
        }
        self.event_bus.publish("outlook.meeting_finished", payload)
        if not self.is_focus_active() and self.ppong_win.isVisible():
            title = str(payload.get("title") or "회의")
            self.ppong_win.trigger_3d_action("Stretch", emotion="proud")
            self.ppong_win.speech_bubble.show_message(
                f"👏 [{title}] 회의 고생했어요! 집중 에너지 +{payload['energy_gain']}pt · +35G 응원 보너스!",
                duration_ms=4200,
            )

    def _on_alarm_acknowledged(self, alarm_id: str, label: str) -> None:
        energy_res = self.world_store.ingest_activity_tick(active_seconds=30.0)
        self.world_store.add_rewards(star_shards=1, gold=20, mood_boost=4, pet_xp=15)
        self.wallet_bridge.notify_sync()
        payload = {
            "alarm_id": alarm_id,
            "label": label,
            "star_shards": 1,
            "energy_gain": energy_res.get("energy_gain", 15),
        }
        self.event_bus.publish("alarm.acknowledged", payload)
        if not self.is_focus_active() and self.ppong_win.isVisible():
            self.ppong_win.trigger_3d_action("HappySpin", emotion="happy")
            self.ppong_win.speech_bubble.show_message(
                f"⏰ [{label}] 알람 확인 완료! ✨ 별조각 +1 · 기분 UP 응원 보너스!",
                duration_ms=3600,
            )

    def _on_personality_updated(self, info: dict) -> None:
        self.diorama_controller.sync_to_js()
        cw = getattr(self.ppong_win, "chat_window", None)
        if cw is not None and hasattr(cw, "refresh_persona_badge"):
            cw.refresh_persona_badge()
        if info.get("evolved") and self.ppong_win.isVisible():
            is_zen = bool(getattr(getattr(self.ppong_win, "rpg_state", None), "zen_mode", False))
            if not is_zen:
                prof = self.world_store.personality_profile()
                self.ppong_win.speech_bubble.show_message(
                    f"✨ 성격 분화 발현! [{prof['icon']} {prof['label']}] 성향이 자리 잡았어요!",
                    duration_ms=4200,
                )

    def _check_startup_return_gift(self) -> None:
        self.world_store.check_return_gift()

    def _on_return_gift_granted(self, gift: dict) -> None:
        self.sync_wallet_and_gacha_ui()
        msg = str(gift.get("message", ""))
        if msg:
            self.dispatch_gacha_notice(msg, kind="return_gift", payload=gift, duration_ms=4800)

    def open_expedition_popup(self, anchor_pet: Optional[Any] = None) -> None:
        target = anchor_pet or self.ppong_win
        self._expedition_popup.show_near_pet(target.frameGeometry())

    def open_diorama_popup(self, anchor_pet: Optional[Any] = None) -> None:
        target = anchor_pet or self.ppong_win
        self._diorama_popup.show_near_pet(target.frameGeometry())

    def trigger_micro_event_now(self, event_id: Optional[str] = None, open_card: bool = True) -> tuple[bool, Optional[dict]]:
        return self.micro_event_director.trigger_event_now(
            event_id=event_id,
            bypass_focus_guard=True,
            open_card_immediately=open_card,
        )

    def _run_social_finish_cb(self) -> None:
        cb = self._social_finish_cb
        self._social_finish_cb = None
        if callable(cb):
            cb()

    def _schedule_social_finish(self, delay_ms: int, cb) -> None:
        self._social_finish_timer.stop()
        self._social_finish_cb = cb
        self._social_finish_timer.start(max(10, int(delay_ms)))

    def _cancel_social_finish(self) -> None:
        self._social_finish_timer.stop()
        self._social_finish_cb = None
        for tm in self._dialogue_timers:
            try:
                tm.stop()
                tm.deleteLater()
            except Exception:
                pass
        self._dialogue_timers.clear()

    def _play_turn_dialogue(
        self,
        turns: list[tuple[Any, str, int, Optional[str], Optional[str]]],
        step_gap_ms: int = 1650,
    ) -> int:
        """Staggers Ppong<->Tree speech turns so conversations feel natural instead of simultaneous."""
        for tm in self._dialogue_timers:
            try:
                tm.stop()
                tm.deleteLater()
            except Exception:
                pass
        self._dialogue_timers.clear()
        total_ms = 0
        for idx, item in enumerate(turns):
            pet_w, text, dur_ms, motion, emotion = item
            delay = idx * step_gap_ms
            total_ms = max(total_ms, delay + dur_ms)

            def _fire(w=pet_w, msg=text, d=dur_ms, act=motion, emo=emotion) -> None:
                if not w.isVisible() or getattr(getattr(w, "_prefs", None), "zen_mode", False):
                    return
                if act:
                    w.trigger_3d_action(act, duration_ms=min(d, 2600), emotion=emo or "happy")
                if hasattr(w, "speech_bubble"):
                    w.speech_bubble.show_message(msg, duration_ms=d)

            if delay == 0:
                _fire()
            else:
                tm = QTimer(self)
                tm.setSingleShot(True)
                tm.timeout.connect(_fire)
                tm.start(delay)
                self._dialogue_timers.append(tm)
        return total_ms

    def _roll_social_cooldown(self) -> float:
        freq = getattr(getattr(self.ppong_win, "_prefs", None), "action_frequency", "normal")
        if freq == "frequent":
            return random.uniform(35.0, 75.0)
        if freq == "rare":
            return random.uniform(180.0, 320.0)
        return random.uniform(65.0, 135.0)

    def is_minigame_active(self) -> bool:
        return self._game_mode != "none"

    def is_any_in_arena(self) -> bool:
        """Legacy compatibility shim — defense arena has been permanently removed."""
        return False

    def _stop_minigame(self) -> None:
        self._cancel_social_finish()
        was_active = self._game_mode != "none"
        self._game_mode = "none"
        self._recoil_timer = 0.0
        if was_active:
            if hasattr(self, "_sports_ball_widget"):
                self._sports_ball_widget.hide_ball()
            for w in (self.ppong_win, self.tree_win):
                if hasattr(w, "carried_folder_widget"):
                    w.carried_folder_widget.hide()
                w._run_js(
                    "typeof window.setPeekState === 'function' && window.setPeekState(false); "
                    "typeof window.stopSoloAction === 'function' && window.stopSoloAction();"
                )
                if w._state == PetState.MINIGAME:
                    w._state = PetState.IDLE
                    w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                    w.trigger_3d_action("Idle")
                    w._schedule_next_decision()

    def _on_vsync_frame_tick(self) -> None:
        if self._vsync_clock is not None:
            self._vsync_clock.mark_tick_handled()
        now = time.perf_counter()
        p, t = self.ppong_win, self.tree_win
        both_susp = (
            self.ghost_mode_active
            or (getattr(p, "_render_suspended", False) and getattr(t, "_render_suspended", False))
            or (not p.isVisible() and not t.isVisible())
        )
        if both_susp:
            if (now - getattr(self, "_last_vsync_dispatch", 0.0)) < 0.25:
                return
        elif self._game_mode == "none" and self._recoil_timer <= 0.0:
            idle_set = {PetState.IDLE, PetState.SITTING}
            if (
                p._state in idle_set and t._state in idle_set
                and not p._is_dragging and not t._is_dragging
                and not getattr(p, "_choreo_active", False) and not getattr(t, "_choreo_active", False)
                and abs(getattr(p, "_phys_vx", 0.0)) < 1.0 and abs(getattr(p, "_phys_vy", 0.0)) < 1.0
                and abs(getattr(t, "_phys_vx", 0.0)) < 1.0 and abs(getattr(t, "_phys_vy", 0.0)) < 1.0
            ):
                if (now - getattr(self, "_last_vsync_dispatch", 0.0)) < 0.066:
                    return
        self._last_vsync_dispatch = now
        self._on_master_frame_tick()

    def _on_vsync_fallback(self) -> None:
        if not self._collision_timer.isActive():
            self._collision_timer.start()

    def stop(self) -> None:
        self._social_timer.stop()
        self._collision_timer.stop()
        if self._vsync_clock is not None:
            self._vsync_clock.stop_clock()
        self.perch_controller.stop()
        self.micro_toys.stop_active_toy(cancelled=True)
        self.visitor_manager.stop()
        self.office_theater.cleanup()
        self.expedition_engine.stop()
        self._expedition_popup.close()
        self.diorama_controller.stop()
        self._diorama_popup.close()
        self.micro_event_director.stop()
        self.micro_event_director.beacon.close()
        self.micro_event_director.dialog.close()
        if self.core_loop_bridge is not None:
            for fn_name in ("stop", "detach"):
                fn = getattr(self.core_loop_bridge, fn_name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass
                    break
        for unsub in getattr(self, "_v25_unsubs", []):
            try:
                unsub()
            except Exception:
                pass
        if hasattr(self, "_v25_unsubs"):
            self._v25_unsubs.clear()
        if getattr(self, "_typing_tracker_v25", None) is not None and hasattr(self._typing_tracker_v25, "attach_event_bus"):
            try:
                self._typing_tracker_v25.attach_event_bus(None)
            except Exception:
                pass
        if getattr(self, "fun_loop", None) is not None and hasattr(self.fun_loop, "detach"):
            try:
                self.fun_loop.detach()
            except Exception:
                pass
        if getattr(self, "compact_fun_hud", None) is not None:
            try:
                self.compact_fun_hud.detach_event_bus()
                self.compact_fun_hud.close()
            except Exception:
                pass

    def _on_master_frame_tick(self) -> None:
        self.ppong_win._on_roam_tick()
        self.tree_win._on_roam_tick()
        self._on_physics_and_game_tick()

    @staticmethod
    def _compute_pet_bounds(pet: Any) -> tuple[float, float, float, float]:
        """Safely computes (min_x, max_x, min_y, max_y) across multi-monitor and headless/degenerate geometries."""
        avail = pet._current_available_geometry() if hasattr(pet, "_current_available_geometry") else None
        win_w = float(getattr(pet, "WINDOW_W", 440) or 440)
        if avail is None:
            return 16.0, max(26.0, 1920.0 - win_w - 16.0), 20.0, 600.0
        min_x = float(avail.left() + 16)
        max_x = float(max(min_x + 10.0, avail.right() - win_w - 16))
        min_y = float(avail.top() + 20)
        floor_y = (
            float(pet._taskbar_floor_y(avail))
            if hasattr(pet, "_taskbar_floor_y")
            else float(avail.bottom() - 20)
        )
        max_y = float(max(min_y + 10.0, floor_y))
        return min_x, max_x, min_y, max_y

    def _on_physics_and_game_tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, max(0.005, now - self._game_last_tick)) if self._game_last_tick > 0 else 0.016
        self._game_last_tick = now

        p = self.ppong_win
        t = self.tree_win
        if not p.isVisible() or not t.isVisible():
            return
        if not getattr(p, "_character_ready", False) or not getattr(t, "_character_ready", False):
            return
        if p.is_popup_menu_open() or t.is_popup_menu_open():
            for w in (p, t):
                if w.is_popup_menu_open():
                    w._phys_vx = 0.0
                    w._phys_vy = 0.0
            if self._game_mode != "none":
                self._stop_minigame()
            return

        phys_decay = math.exp(-5.4 * dt)
        for w in (p, t):
            vx = getattr(w, "_phys_vx", 0.0)
            vy = getattr(w, "_phys_vy", 0.0)
            if (vx * vx + vy * vy) > 4.0 and not w._is_dragging and not w.is_popup_menu_open():
                w_min_x, w_max_x, w_min_y, w_max_y = self._compute_pet_bounds(w)
                prev_wx, prev_wy = w._pos_x, w._pos_y
                nx = w._pos_x + vx * dt
                ny = w._pos_y + vy * dt
                if nx < w_min_x:
                    nx, vx = w_min_x, abs(vx) * 0.75
                elif nx > w_max_x:
                    nx, vx = w_max_x, -abs(vx) * 0.75
                if ny < w_min_y:
                    ny, vy = w_min_y, abs(vy) * 0.75
                elif ny > w_max_y:
                    ny, vy = w_max_y, -abs(vy) * 0.75
                w._pos_x, w._pos_y = nx, ny
                w._update_window_pos()
                w._phys_vx = vx * phys_decay
                w._phys_vy = vy * phys_decay
                if w._state == PetState.IDLE and (vx * vx + vy * vy) > 36.0:
                    w._sync_movement_facing(prev_wx, prev_wy, dt, vx, vy)
            else:
                w._phys_vx = 0.0
                w._phys_vy = 0.0

        if self._game_mode == "none":
            self._check_physical_collision()
            return

        min_x, max_x, min_y, max_y = self._compute_pet_bounds(p)

        if self._game_mode == "race":
            if p._is_dragging or t._is_dragging:
                self._stop_minigame()
                return
            self._race_boost_timer -= dt
            if self._race_boost_timer <= 0:
                self._race_boost_timer = random.uniform(0.65, 1.15)
                self._race_speed_p = random.uniform(145.0, 225.0)
                self._race_speed_t = random.uniform(145.0, 225.0)
                if random.random() < 0.40:
                    leader = p if self._race_speed_p >= self._race_speed_t else t
                    leader.speech_bubble.show_message("💨 스퍼트! 내가 먼저 간다~!", duration_ms=1300)
            blend_r = 1.0 - math.exp(-8.0 * dt)
            cur_p = getattr(self, "_race_cur_speed_p", self._race_speed_p)
            cur_t = getattr(self, "_race_cur_speed_t", self._race_speed_t)
            cur_p += (self._race_speed_p - cur_p) * blend_r
            cur_t += (self._race_speed_t - cur_t) * blend_r
            self._race_cur_speed_p, self._race_cur_speed_t = cur_p, cur_t
            p._pos_x = max(min_x, min(max_x, p._pos_x + self._race_dir * cur_p * dt))
            t._pos_x = max(min_x, min(max_x, t._pos_x + self._race_dir * cur_t * dt))
            p._update_window_pos()
            t._update_window_pos()
            yaw = 1.48 if self._race_dir > 0 else -1.48
            for w, cur_spd in ((p, cur_p), (t, cur_t)):
                w._current_stage_yaw = yaw
                w._send_locomotion_batch(yaw, self._race_dir * cur_spd, 0.0, int(self._race_dir))
            p_done = (p._pos_x >= self._race_finish_x) if self._race_dir > 0 else (p._pos_x <= self._race_finish_x)
            t_done = (t._pos_x >= self._race_finish_x) if self._race_dir > 0 else (t._pos_x <= self._race_finish_x)
            if p_done or t_done or (now - self._game_start_time) > 11.5:
                self._game_mode = "none"
                if p_done and not t_done:
                    winner, loser = p, t
                elif t_done and not p_done:
                    winner, loser = t, p
                else:
                    winner, loser = (p, t) if abs(self._race_finish_x - p._pos_x) <= abs(self._race_finish_x - t._pos_x) else (t, p)
                for w in (p, t):
                    w._state = PetState.IDLE
                    w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                self._face_each_other()
                winner.trigger_3d_action("HappySpin", duration_ms=2800, emotion="proud")
                loser.trigger_3d_action("Sit", duration_ms=2600, emotion="surprised")
                winner.speech_bubble.show_message(f"🏆 달리기 1등! {winner.char_display_name} 승리! 🥇✨", duration_ms=3400)
                loser.speech_bubble.show_message("헉헉... 아깝게 2등이네! 다음엔 내가 이긴다! 😆", duration_ms=3400)
                self._last_social_time = now
                self._social_cooldown_sec = self._roll_social_cooldown()
                self._schedule_social_finish(3200, lambda: [w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True) for w in (p, t) if w._state == PetState.IDLE])
                p._schedule_next_decision()
                t._schedule_next_decision()
            return

        if self._game_mode == "tag":
            chaser, runner = self._tag_chaser, self._tag_runner
            if chaser is None or runner is None or chaser._is_dragging or runner._is_dragging:
                self._stop_minigame()
                return
            elapsed = now - self._game_start_time
            dx = runner._pos_x - chaser._pos_x
            dy = runner._pos_y - chaser._pos_y
            dist = math.hypot(dx, dy)
            if dist <= 46.0:
                self._game_mode = "none"
                nx = (dx / dist) if dist > 1e-3 else 1.0
                ny = (dy / dist) if dist > 1e-3 else 0.0
                runner._phys_vx, runner._phys_vy = nx * 320.0, ny * 220.0
                chaser._phys_vx, chaser._phys_vy = -nx * 220.0, -ny * 150.0
                for w in (chaser, runner):
                    w._state = PetState.IDLE
                    w._vel_x = w._vel_y = 0.0
                    w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                self._face_each_other()
                chaser.trigger_3d_action("Jump", duration_ms=2400, emotion="excited")
                runner.trigger_3d_action("HappySpin", duration_ms=2400, emotion="surprised")
                chaser.speech_bubble.show_message(f"✋ 터치! {runner.char_display_name} 잡았다! 술래잡기 승리! 🏆", duration_ms=3200)
                runner.speech_bubble.show_message("으악 잡혔다~! 엄청 빠르네! 🏳️😆", duration_ms=3200)
                self._last_social_time = now
                self._social_cooldown_sec = self._roll_social_cooldown()
                self._schedule_social_finish(3200, lambda: [w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True) for w in (chaser, runner) if w._state == PetState.IDLE])
                chaser._schedule_next_decision()
                runner._schedule_next_decision()
                return
            if elapsed >= self._tag_duration:
                self._game_mode = "none"
                for w in (chaser, runner):
                    w._state = PetState.IDLE
                    w._vel_x = w._vel_y = 0.0
                    w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                self._face_each_other()
                runner.trigger_3d_action("Proud", duration_ms=2600, emotion="proud")
                chaser.trigger_3d_action("Sit", duration_ms=2400, emotion="sleepy")
                runner.speech_bubble.show_message(f"🏃 끝까지 도망 성공! {runner.char_display_name} 승리! ✌️", duration_ms=3200)
                chaser.speech_bubble.show_message("휴우~ 너무 빨라서 못 잡았어! 💦", duration_ms=3200)
                self._last_social_time = now
                self._social_cooldown_sec = self._roll_social_cooldown()
                self._schedule_social_finish(3200, lambda: [w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True) for w in (chaser, runner) if w._state == PetState.IDLE])
                chaser._schedule_next_decision()
                runner._schedule_next_decision()
                return
            if not runner._roam_waypoints or math.hypot(runner._roam_waypoints[0][0] - runner._pos_x, runner._roam_waypoints[0][1] - runner._pos_y) < 36.0:
                runner._roam_waypoints = runner._generate_2d_desktop_waypoints(2)
            r_tx, r_ty = runner._roam_waypoints[0]
            r_goal_x = max(min_x, min(max_x, r_tx + (dx / max(1.0, dist)) * 140.0))
            r_goal_y = max(min_y, min(max_y, r_ty + (dy / max(1.0, dist)) * 90.0))
            blend_t = 1.0 - math.exp(-10.0 * dt)
            r_dx, r_dy = r_goal_x - runner._pos_x, r_goal_y - runner._pos_y
            r_dist = max(1.0, math.hypot(r_dx, r_dy))
            prev_rx, prev_ry = runner._pos_x, runner._pos_y
            runner._vel_x += ((r_dx / r_dist) * 172.0 - runner._vel_x) * blend_t
            runner._vel_y += ((r_dy / r_dist) * 172.0 - runner._vel_y) * blend_t
            runner._pos_x = max(min_x, min(max_x, runner._pos_x + runner._vel_x * dt))
            runner._pos_y = max(min_y, min(max_y, runner._pos_y + runner._vel_y * dt))
            runner._update_window_pos()
            runner._sync_movement_facing(prev_rx, prev_ry, dt, r_dx, r_dy)
            prev_cx, prev_cy = chaser._pos_x, chaser._pos_y
            chaser._vel_x += ((dx / max(1.0, dist)) * 196.0 - chaser._vel_x) * blend_t
            chaser._vel_y += ((dy / max(1.0, dist)) * 196.0 - chaser._vel_y) * blend_t
            chaser._pos_x = max(min_x, min(max_x, chaser._pos_x + chaser._vel_x * dt))
            chaser._pos_y = max(min_y, min(max_y, chaser._pos_y + chaser._vel_y * dt))
            chaser._update_window_pos()
            chaser._sync_movement_facing(prev_cx, prev_cy, dt, dx, dy)
            return

        if self._game_mode == "duel":
            if p._is_dragging or t._is_dragging:
                self._stop_minigame()
                return
            elapsed = now - self._game_start_time
            if self._duel_phase == 0:
                dx = p._pos_x - t._pos_x
                if abs(dx) > 26.0:
                    step = 215.0 * dt
                    sign = 1.0 if dx > 0 else -1.0
                    p._pos_x -= sign * min(abs(dx) * 0.5, step)
                    t._pos_x += sign * min(abs(dx) * 0.5, step)
                    p._update_window_pos()
                    t._update_window_pos()
                    p_dir, t_dir = int(-sign), int(sign)
                    p._current_stage_yaw, t._current_stage_yaw = 1.45 * p_dir, 1.45 * t_dir
                    p._send_locomotion_batch(1.45 * p_dir, p_dir * 215.0, 0.0, p_dir)
                    t._send_locomotion_batch(1.45 * t_dir, t_dir * 215.0, 0.0, t_dir)
                else:
                    self._duel_phase = 1
                    self._game_start_time = now
                    winner, loser = (p, t) if random.random() < 0.5 else (t, p)
                    self._duel_winner, self._duel_loser = winner, loser
                    sign = 1.0 if (p._pos_x >= t._pos_x) else -1.0
                    self._recoil_vx_p = sign * (290.0 if loser is p else 145.0)
                    self._recoil_vx_t = -sign * (290.0 if loser is t else 145.0)
                    p.trigger_3d_action("Jump", duration_ms=1200, emotion="surprised")
                    t.trigger_3d_action("Jump", duration_ms=1200, emotion="surprised")
                    p.speech_bubble.show_message("💥 쾅!! 초특급 박치기 충돌!", duration_ms=1600)
            elif self._duel_phase == 1:
                decay = math.exp(-4.8 * dt)
                self._recoil_vx_p *= decay
                self._recoil_vx_t *= decay
                p._pos_x = max(min_x, min(max_x, p._pos_x + self._recoil_vx_p * dt))
                t._pos_x = max(min_x, min(max_x, t._pos_x + self._recoil_vx_t * dt))
                p._update_window_pos()
                t._update_window_pos()
                if elapsed >= 0.75:
                    self._game_mode = "none"
                    winner = getattr(self, "_duel_winner", p)
                    loser = getattr(self, "_duel_loser", t)
                    for w in (p, t):
                        w._state = PetState.IDLE
                        w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                    self._face_each_other()
                    winner.trigger_3d_action("HappySpin", duration_ms=2600, emotion="proud")
                    loser.trigger_3d_action("Sit", duration_ms=2400, emotion="shy")
                    winner.speech_bubble.show_message(f"⚔️ 박치기 대결 승리! {winner.char_display_name} 완승! 🏆", duration_ms=3200)
                    loser.speech_bubble.show_message("으앗 튕겨 나갔다~! 파워 대단한걸! 💫😆", duration_ms=3200)
                    self._last_social_time = now
                    self._social_cooldown_sec = self._roll_social_cooldown()
                    self._schedule_social_finish(3200, lambda: [w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True) for w in (p, t) if w._state == PetState.IDLE])
                    p._schedule_next_decision()
                    t._schedule_next_decision()
            return

        if self._game_mode == "peekaboo":
            hider, seeker = self._peek_hider, self._peek_seeker
            if hider is None or seeker is None or hider._is_dragging or seeker._is_dragging:
                self._stop_minigame()
                return
            elapsed = now - self._game_start_time
            dx, dy = hider._pos_x - seeker._pos_x, hider._pos_y - seeker._pos_y
            dist = math.hypot(dx, dy)
            if not self._peek_popped:
                if dist > 155.0 and elapsed < 4.5:
                    prev_sx, prev_sy = seeker._pos_x, seeker._pos_y
                    seeker._pos_x = max(min_x, min(max_x, seeker._pos_x + (dx / max(1.0, dist)) * 135.0 * dt))
                    seeker._pos_y = max(min_y, min(max_y, seeker._pos_y + (dy / max(1.0, dist)) * 135.0 * dt))
                    seeker._update_window_pos()
                    seeker._sync_movement_facing(prev_sx, prev_sy, dt, dx, dy)
                else:
                    self._peek_popped = True
                    self._game_start_time = now
                    hider._run_js("typeof window.setPeekState === 'function' && window.setPeekState(false);")
                    seeker._phys_vx = (-1.0 if dx >= 0 else 1.0) * 280.0
                    seeker.trigger_3d_action("Jump", duration_ms=1800, emotion="surprised")
                    hider.trigger_3d_action("HappySpin", duration_ms=2200, emotion="excited")
                    hider.speech_bubble.show_message("까꿍!! 👻✨ 깜짝 놀랐지?!", duration_ms=2600)
                    seeker.speech_bubble.show_message("으아악 깜짝이야!! 😲💫 언제 거기 숨었어?! 😆", duration_ms=2600)
            elif elapsed >= 2.2:
                self._stop_minigame()
                self._last_social_time = now
                self._social_cooldown_sec = self._roll_social_cooldown()
            return

        if self._game_mode == "folder_pass":
            holder = self._pass_holder
            other = t if holder is p else p
            if holder is None or holder._is_dragging or other._is_dragging:
                self._stop_minigame()
                return
            if hasattr(holder, "carried_folder_widget"):
                holder._reposition_carried_folder_widget()
            elapsed = now - self._game_start_time
            dx, dy = other._pos_x - holder._pos_x, other._pos_y - holder._pos_y
            dist = math.hypot(dx, dy)
            if dist > 115.0 and elapsed < 2.6:
                prev_hx, prev_hy = holder._pos_x, holder._pos_y
                holder._pos_x = max(min_x, min(max_x, holder._pos_x + (dx / max(1.0, dist)) * 210.0 * dt))
                holder._pos_y = max(min_y, min(max_y, holder._pos_y + (dy / max(1.0, dist)) * 210.0 * dt))
                holder._update_window_pos()
                holder._sync_movement_facing(prev_hx, prev_hy, dt, dx, dy)
            else:
                if hasattr(holder, "carried_folder_widget"):
                    holder.carried_folder_widget.hide()
                holder._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                self._pass_count += 1
                if self._pass_count >= 3:
                    self._stop_minigame()
                    self._face_each_other()
                    p.trigger_3d_action("Proud", duration_ms=2200, emotion="proud")
                    t.trigger_3d_action("HappySpin", duration_ms=2200, emotion="happy")
                    p.speech_bubble.show_message(f"나이스 캐치! [{self._pass_label}] 패스 놀이 대성공! 📁✨", duration_ms=3000)
                    t.speech_bubble.show_message("환상의 팀워크였다~! 다음엔 더 멀리 던져봐! 🎄📁", duration_ms=3000)
                    self._last_social_time = now
                    self._social_cooldown_sec = self._roll_social_cooldown()
                else:
                    self._pass_holder = other
                    self._game_start_time = now
                    if hasattr(other, "carried_folder_widget"):
                        other.carried_folder_widget.set_folder(self._pass_label)
                        other._reposition_carried_folder_widget()
                        other.carried_folder_widget.show()
                        other.carried_folder_widget.raise_()
                    other.trigger_3d_action("Run", emotion="excited")
                    other.speech_bubble.show_message(f"받아라~! 이번엔 {holder.char_display_name}한테 패스! 📁💨", duration_ms=2000)
            return

        if self._game_mode == "wake_poke":
            sleeper, poker = self._wake_sleeper, self._wake_poker
            if sleeper is None or poker is None or sleeper._is_dragging or poker._is_dragging:
                self._stop_minigame()
                return
            elapsed = now - self._game_start_time
            dx, dy = sleeper._pos_x - poker._pos_x, sleeper._pos_y - poker._pos_y
            dist = math.hypot(dx, dy)
            if not self._wake_poked:
                if dist > 88.0 and elapsed < 4.5:
                    prev_px, prev_py = poker._pos_x, poker._pos_y
                    poker._pos_x = max(min_x, min(max_x, poker._pos_x + (dx / max(1.0, dist)) * 125.0 * dt))
                    poker._pos_y = max(min_y, min(max_y, poker._pos_y + (dy / max(1.0, dist)) * 125.0 * dt))
                    poker._update_window_pos()
                    poker._sync_movement_facing(prev_px, prev_py, dt, dx, dy)
                else:
                    self._wake_poked = True
                    self._game_start_time = now
                    sleeper._phys_vx = 210.0 if dx >= 0 else -210.0
                    sleeper.trigger_3d_action("Jump", duration_ms=1600, emotion="surprised")
                    poker.trigger_3d_action("HappySpin", duration_ms=2000, emotion="excited")
                    poker.speech_bubble.show_message("콕콕! 일어나서 나랑 놀자~! 👉😆", duration_ms=2200)
                    sleeper.speech_bubble.show_message("핫!! 간지러워~ 거기 서!! 🏃💨", duration_ms=2200)
            elif elapsed >= 1.9:
                self._tag_chaser = sleeper
                self._tag_runner = poker
                self._tag_duration = 5.0
                self._game_start_time = now
                self._game_mode = "tag"
                poker._roam_waypoints = poker._generate_2d_desktop_waypoints(2)
                for w in (sleeper, poker):
                    w.trigger_3d_action("Run", emotion="excited")
            return

        if self._game_mode == "sports":
            sender, receiver = self._sport_from_pet, self._sport_to_pet
            if sender is None or receiver is None or sender._is_dragging or receiver._is_dragging:
                self._stop_minigame()
                return
            spec = DUAL_SPORTS_CATALOG.get(self._sport_key, DUAL_SPORTS_CATALOG["soccer"])
            rally_dur = max(0.45, float(spec.get("rally_speed", 0.95)))
            self._sport_t += dt / rally_dur
            u = min(1.0, self._sport_t)
            x0 = sender._pos_x + sender.WINDOW_W * 0.5
            y0 = sender._pos_y + 420.0 - 95.0 * sender._scale_factor
            x1 = receiver._pos_x + receiver.WINDOW_W * 0.5
            y1 = receiver._pos_y + 420.0 - 95.0 * receiver._scale_factor
            ground_y = max(y0, y1) + 28.0
            arc_h = float(spec.get("arc_height", 110.0))
            bx = x0 + (x1 - x0) * u
            if bool(spec.get("bounces", False)) and u > 0.52:
                u2 = (u - 0.52) / 0.48
                by = y0 + (y1 - y0) * u - math.sin(u2 * math.pi) * (arc_h * 0.48)
            else:
                by = y0 + (y1 - y0) * u - math.sin(u * math.pi) * arc_h
            self._sport_spin = (self._sport_spin + dt * 520.0 * (1.0 if x1 >= x0 else -1.0)) % 360.0
            self._sports_ball_widget.move_ball(bx, by, ground_y, self._sport_spin, self._sport_rally_count)
            receiver._pos_x = max(min_x, min(max_x, receiver._pos_x + math.sin(now * 4.5) * 45.0 * dt * 0.35))
            receiver._update_window_pos()
            if u >= 1.0:
                self._sport_rally_count += 1
                self._face_each_other()
                if self._sport_rally_count >= self._sport_target_rallies:
                    self._sports_ball_widget.hide_ball()
                    winner, loser = receiver, sender
                    self._stop_minigame()
                    self._face_each_other()
                    winner.trigger_3d_action("HappySpin", duration_ms=3000, emotion="proud")
                    loser.trigger_3d_action("Jump", duration_ms=2600, emotion="excited")
                    winner.speech_bubble.show_message(str(spec["win_line"]), duration_ms=3800)
                    loser.speech_bubble.show_message(f"우와 대박!! {winner.char_display_name} 짱이다! 다음 판도 콜~!", duration_ms=3600)
                    if hasattr(winner, "rpg_state"):
                        winner.rpg_state.gold += 40
                        winner.rpg_state.add_pet_xp(25)
                        winner.rpg_state.save()
                        winner._sync_rpg_to_js()
                    self._last_social_time = now
                    self._social_cooldown_sec = self._roll_social_cooldown()
                else:
                    self._sport_t = 0.0
                    self._sport_from_pet, self._sport_to_pet = receiver, sender
                    receiver._phys_vx = 115.0 if receiver._pos_x >= sender._pos_x else -115.0
                    receiver.trigger_3d_action("Jump", duration_ms=720, emotion="excited")
                    hit_lines = list(spec.get("hit_lines") or ["나이스 패스! ⚡"])
                    if (self._sport_rally_count % 2 == 1) or self._sport_rally_count == 1:
                        receiver.speech_bubble.show_message(random.choice(hit_lines), duration_ms=1400)
            return

        if self._game_mode == "coop_hobby":
            if p._is_dragging or t._is_dragging:
                self._stop_minigame()
                return
            elapsed = now - self._game_start_time
            spec_h = COOP_HOBBY_CATALOG.get(self._coop_hobby_key, COOP_HOBBY_CATALOG["camping"])
            dur_s = max(6.0, float(spec_h.get("duration_ms", 10800)) / 1000.0)
            if self._coop_phase == 0 and elapsed >= 4.2:
                self._coop_phase = 1
                p.speech_bubble.show_message(str(spec_h["mid_p"]), duration_ms=4200)
                t.speech_bubble.show_message(str(spec_h["mid_t"]), duration_ms=4200)
            elif elapsed >= dur_s:
                self._stop_minigame()
                self._face_each_other()
                p.trigger_3d_action("HappySpin", duration_ms=2600, emotion="loving")
                t.trigger_3d_action("Proud", duration_ms=2600, emotion="happy")
                if hasattr(p, "rpg_state"):
                    p.rpg_state.gold += 30
                    p.rpg_state.add_pet_xp(20)
                    p.rpg_state.save()
                    p._sync_rpg_to_js()
                # Phase D hook: if co-op fishing completed, catch a fish into the shared aquarium
                if self._coop_hobby_key == "fishing" and hasattr(self, "on_fishing_completed"):
                    self.on_fishing_completed(p, source="coop_fishing")
                self._play_turn_dialogue([
                    (p, f"[{spec_h['title']}] 둘이 같이 하니까 진짜 금방 해냈어! (+30G)", 3000, "HappySpin", "loving"),
                    (t, "그러게, 다음엔 내가 더 크게 성공해 볼게~", 3000, "Proud", "happy"),
                ], step_gap_ms=1550)
                self._last_social_time = now
                self._social_cooldown_sec = self._roll_social_cooldown()
            return

        self._check_physical_collision()

    def _check_physical_collision(self) -> None:
        p, t = self.ppong_win, self.tree_win
        non_collidable = {
            PetState.HIDE_AND_SEEK,
            PetState.SPIDER_SWING,
            PetState.SUPERMAN_FLY,
            PetState.MINIGAME,
            PetState.SOLO_PLAY,
            PetState.CAIRN_WORK,
            PetState.EXCAVATING,
            PetState.FALLING,
            PetState.PERCHING,
            PetState.MICRO_TOY,
        }
        if p._state in non_collidable or t._state in non_collidable:
            return
        p_cx = p._pos_x + 220.0
        p_cy = p._pos_y + 469.1 - 75.0 * p._scale_factor
        t_cx = t._pos_x + 220.0
        t_cy = t._pos_y + 469.1 - 75.0 * t._scale_factor
        dx, dy = p_cx - t_cx, p_cy - t_cy
        dist = math.hypot(dx, dy)
        body_diameter = 16.0 + 135.0 * ((p._scale_factor + t._scale_factor) * 0.5)
        if dist >= body_diameter:
            return
        now = time.perf_counter()
        nx, ny = (1.0, 0.0) if dist < 1e-3 else (dx / dist, dy / dist)
        avail = p._current_available_geometry()
        min_x = float(avail.left() + 16)
        max_x = float(max(avail.left() + 26, avail.right() - p.WINDOW_W - 16))
        min_y = float(avail.top() + 20)
        max_y = float(p._taskbar_floor_y(avail))
        corr = (body_diameter - dist) * 0.52 + 2.0
        if not p._is_dragging:
            p._pos_x = max(min_x, min(max_x, p._pos_x + nx * corr))
            p._pos_y = max(min_y, min(max_y, p._pos_y + ny * corr * 0.65))
            p._update_window_pos()
        if not t._is_dragging:
            t_avail = t._current_available_geometry()
            t_min_x = float(t_avail.left() + 16)
            t_max_x = float(max(t_avail.left() + 26, t_avail.right() - t.WINDOW_W - 16))
            t_min_y = float(t_avail.top() + 20)
            t_max_y = float(t._taskbar_floor_y(t_avail))
            t._pos_x = max(t_min_x, min(t_max_x, t._pos_x - nx * corr))
            t._pos_y = max(t_min_y, min(t_max_y, t._pos_y - ny * corr * 0.65))
            t._update_window_pos()
        p_vx, p_vy = p._vel_x + getattr(p, "_phys_vx", 0.0), p._vel_y + getattr(p, "_phys_vy", 0.0)
        t_vx, t_vy = t._vel_x + getattr(t, "_phys_vx", 0.0), t._vel_y + getattr(t, "_phys_vy", 0.0)
        rel_vn = (p_vx - t_vx) * nx + (p_vy - t_vy) * ny
        impulse_j = max(145.0, -(1.0 + 0.85) * rel_vn * 0.55) if rel_vn < 0.0 else 135.0
        p._phys_vx = max(-360.0, min(360.0, nx * impulse_j))
        p._phys_vy = max(-220.0, min(220.0, ny * impulse_j * 0.55))
        t._phys_vx = max(-360.0, min(360.0, -nx * impulse_j))
        t._phys_vy = max(-220.0, min(220.0, -ny * impulse_j * 0.55))
        if (now - self._last_bump_time) >= 4.0:
            self._last_bump_time = now
            self._last_social_time = now
            p.speech_bubble.show_message("💥 쿵! 트리랑 톡 부딪혔다~!", duration_ms=1900)
            t.speech_bubble.show_message("🎄 앗 콩! 탄성 바운스~! 💫", duration_ms=1900)

    def get_partner(self, pet: Any) -> Optional[Any]:
        if pet is self.ppong_win:
            return self.tree_win
        if pet is self.tree_win:
            return self.ppong_win
        return None

    def toggle_partner_visibility(self, requester: Any) -> None:
        partner = self.get_partner(requester)
        if partner is None:
            return
        if partner.isVisible():
            partner.hide_to_tray()
            requester.speech_bubble.show_message(f"{partner.char_display_name} 친구가 잠시 쉬러 갔어요! 다시 부르려면 메뉴에서 눌러주세요~ ✨", duration_ms=2800)
        else:
            partner.show_pet_from_tray()
            self.greet_each_other()

    def _both_ready_and_free(self, allow_roam: bool = False) -> bool:
        if self.ghost_mode_active or self.perch_controller.is_fullscreen_hidden() or self.is_minigame_active():
            return False
        for w in (self.ppong_win, self.tree_win):
            if not w.isVisible() or not getattr(w, "_character_ready", False):
                return False
            if getattr(w._prefs, "zen_mode", False) or getattr(getattr(w, "rpg_state", None), "zen_mode", False):
                return False
            if w.is_action_busy(include_locomotion=not allow_roam):
                return False
            allowed = {PetState.IDLE} | ({PetState.WALK, PetState.RUN} if allow_roam else set())
            if w._state not in allowed:
                return False
        return True

    def _build_social_action_map(self) -> dict[str, Any]:
        mapping: dict[str, Any] = {
            "race": self.start_running_race,
            "tag": self.start_mutual_tag,
            "duel": self.start_friendly_duel,
            "peekaboo": self.start_peekaboo_prank,
            "folder_pass": self.start_folder_pass_game,
            "wake_up_poke": self.start_wake_up_poke,
            "duet_dance": self.duet_dance,
            "chatter_banter": self.start_chatter_banter,
            "greet_each_other": self.greet_each_other,
            "share_snack": self.share_snack,
            "roam_together": self.roam_together,
            "prank_pinecone_toss": self.start_prank_pinecone_toss,
            "prank_hat_tease": self.start_prank_hat_tease,
            "prank_tickle_sneak": self.start_prank_tickle_sneak,
            "prank_fishing_splash": self.start_prank_fishing_splash,
        }
        for sk in DUAL_SPORTS_CATALOG:
            mapping[f"sport:{sk}"] = lambda k=sk: self.start_sports_match(k)
        for hk in COOP_HOBBY_CATALOG:
            mapping[f"coop:{hk}"] = lambda k=hk: self.start_coop_hobby(k)
        return mapping

    def _pop_next_social_action(self) -> tuple[str, Any]:
        action_map = self._build_social_action_map()
        if not self._social_deck:
            # Weight co-op fishing (3x), co-op hobbies (2x), and Tree-Ppong pranks (2x) higher
            weighted_keys: list[str] = []
            for k in action_map.keys():
                if k == "coop:fishing" or k == "prank_fishing_splash":
                    weighted_keys.extend([k, k, k])
                elif k.startswith("coop:") or k.startswith("prank_") or k == "chatter_banter":
                    weighted_keys.extend([k, k])
                else:
                    weighted_keys.append(k)
            random.shuffle(weighted_keys)
            if len(weighted_keys) > 1 and weighted_keys[0] == self._last_social_key:
                swap_idx = random.randint(1, len(weighted_keys) - 1)
                weighted_keys[0], weighted_keys[swap_idx] = weighted_keys[swap_idx], weighted_keys[0]
            self._social_deck = weighted_keys
        chosen_key = self._social_deck.pop(0)
        self._last_social_key = chosen_key
        return chosen_key, action_map[chosen_key]

    def _on_social_tick(self) -> None:
        self._social_timer.setInterval(random.randint(8000, 15000))
        now = time.perf_counter()
        if self.ghost_mode_active or self.perch_controller.is_fullscreen_hidden() or self.is_minigame_active():
            return
        freq = getattr(getattr(self.ppong_win, "_prefs", None), "action_frequency", "normal")
        if freq == "off" or getattr(getattr(self.ppong_win, "_prefs", None), "zen_mode", False) or getattr(getattr(self.ppong_win, "rpg_state", None), "zen_mode", False):
            return
        if (now - self._last_social_time) < self._social_cooldown_sec:
            return
        if not self._both_ready_and_free(allow_roam=False):
            return
        self._last_social_time = now
        self._social_cooldown_sec = self._roll_social_cooldown()
        _key, action_fn = self._pop_next_social_action()
        action_fn()

    def _arrange_pair_on_screen(self, gap_px: float = 185.0) -> None:
        p, t = self.ppong_win, self.tree_win
        avail = p._current_available_geometry()
        min_x = float(avail.left() + 20)
        max_x = float(max(avail.left() + 30, avail.right() - p.WINDOW_W - 20))
        min_y = float(avail.top() + 30)
        max_y = float(p._taskbar_floor_y(avail))
        dist = math.hypot(p._pos_x - t._pos_x, p._pos_y - t._pos_y)
        if dist < 95.0 or dist > 380.0 or abs(p._pos_y - t._pos_y) > 90.0:
            mid_x = max(min_x + gap_px * 0.6, min(max_x - gap_px * 0.6, (p._pos_x + t._pos_x) * 0.5))
            shared_y = max(min_y, min(max_y, (p._pos_y + t._pos_y) * 0.5))
            t._pos_x, t._pos_y = max(min_x, min(max_x, mid_x - gap_px * 0.5)), shared_y
            p._pos_x, p._pos_y = max(min_x, min(max_x, mid_x + gap_px * 0.5)), shared_y
            t._update_window_pos()
            p._update_window_pos()

    def _face_each_other(self) -> None:
        p, t = self.ppong_win, self.tree_win
        if t._pos_x <= p._pos_x:
            t._set_3d_facing(1)
            t._set_stage_yaw_override(0.52)
            p._set_3d_facing(-1)
            p._set_stage_yaw_override(-0.52)
        else:
            t._set_3d_facing(-1)
            t._set_stage_yaw_override(-0.52)
            p._set_3d_facing(1)
            p._set_stage_yaw_override(0.52)

    def _prep_pair_game(self) -> tuple[Any, Any]:
        self._cancel_social_finish()
        self._last_social_time = time.perf_counter()
        p, t = self.ppong_win, self.tree_win
        for w in (p, t):
            if not w.isVisible():
                w.show_pet_from_tray()
            w.cancel_all_active_actions()
            w._decision_timer.stop()
        return p, t

    def start_running_race(self) -> None:
        p, t = self._prep_pair_game()
        avail = p._current_available_geometry()
        min_x = float(avail.left() + 30)
        max_x = float(max(avail.left() + 200, avail.right() - p.WINDOW_W - 30))
        floor_y = float(p._taskbar_floor_y(avail))
        self._race_dir = 1.0 if ((p._pos_x + t._pos_x) * 0.5) <= ((min_x + max_x) * 0.5) else -1.0
        start_x = min_x + 20.0 if self._race_dir > 0 else max_x - 20.0
        self._race_finish_x = max_x - 20.0 if self._race_dir > 0 else min_x + 20.0
        p._pos_x, p._pos_y = start_x, floor_y
        t._pos_x, t._pos_y = start_x, max(float(avail.top() + 30), floor_y - 52.0)
        p._update_window_pos()
        t._update_window_pos()
        self._race_speed_p = random.uniform(155.0, 215.0)
        self._race_speed_t = random.uniform(155.0, 215.0)
        self._race_cur_speed_p, self._race_cur_speed_t = self._race_speed_p, self._race_speed_t
        self._race_boost_timer = 0.7
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "race"
        init_yaw = 1.48 if self._race_dir > 0 else -1.48
        for w, spd in ((p, self._race_speed_p), (t, self._race_speed_t)):
            w._state = PetState.MINIGAME
            w._current_stage_yaw = init_yaw
            w._send_locomotion_batch(init_yaw, self._race_dir * spd, 0.0, int(self._race_dir), force=True, snap=True)
            w.trigger_3d_action("Run", emotion="excited")
        p.speech_bubble.show_message("🏁 트리야 달리기 시합하자! 준비~ 출발! 💨", duration_ms=2400)
        t.speech_bubble.show_message("🏃 좋아! 이번엔 내가 1등 할 거야! 🌟", duration_ms=2400)

    def start_mutual_tag(self) -> None:
        p, t = self._prep_pair_game()
        self._arrange_pair_on_screen(170.0)
        chaser, runner = (p, t) if random.random() < 0.5 else (t, p)
        self._tag_chaser, self._tag_runner = chaser, runner
        self._tag_duration = random.uniform(6.0, 8.5)
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "tag"
        runner._roam_waypoints = runner._generate_2d_desktop_waypoints(3)
        for w in (chaser, runner):
            w._state = PetState.MINIGAME
            w.trigger_3d_action("Run", emotion="excited")
        chaser.speech_bubble.show_message(f"👹 내가 술래다! {runner.char_display_name} 거기 서~!! 💨", duration_ms=2500)
        runner.speech_bubble.show_message("😝 메롱~ 못 잡겠지롱! 도망쳐라! 🏃", duration_ms=2500)

    def start_friendly_duel(self) -> None:
        p, t = self._prep_pair_game()
        self._arrange_pair_on_screen(210.0)
        self._face_each_other()
        self._duel_phase = 0
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "duel"
        for w in (p, t):
            w._state = PetState.MINIGAME
            w.trigger_3d_action("Run", emotion="excited")
        p.speech_bubble.show_message("⚔️ 트리야 1:1 박치기 대결이다! 간다~!! 🔥", duration_ms=2200)
        t.speech_bubble.show_message("🛡️ 덤벼라 뽕뽕아! 내 황금 별 파워를 받아라! 🌟", duration_ms=2200)

    def greet_each_other(self) -> None:
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(185.0)
        self._face_each_other()
        for w in (p, t):
            w._state = PetState.INTERACTING
        scripts = [
            (
                "트리야, 오늘 모자 별이 유난히 반짝이네?",
                "헤헤, 아침에 이슬로 닦아놨지! 뽕뽕이 뿔도 무지개빛이야~",
                "그럼 오늘도 둘이 합쳐 기분 업 시켜드리자!",
            ),
            (
                "트리야, 잠깐 스트레칭 같이 할래?",
                "좋아! 팔 쭉 뻗고 기지개 한 번 켜자~",
                "으쌰~ 몸이 훨씬 가벼워졌어!",
            ),
            (
                "어? 트리야, 방금 맛있는 냄새 안 났어?",
                "앗, 내 주머니에 숨겨둔 솔방울 쿠키 냄새 들켰나?!",
                "딱 걸렸다! 이따가 반씩 나눠 먹자~",
            ),
        ]
        line1, line2, line3 = random.choice(scripts)
        dur = self._play_turn_dialogue([
            (p, line1, 2600, "Wave", "happy"),
            (t, line2, 2800, "Jump", "excited"),
            (p, line3, 2600, "HappySpin", "loving"),
        ], step_gap_ms=1700)
        self._schedule_social_finish(dur + 200, lambda: [self._finish_interact(w) for w in (p, t)])

    def _finish_interact(self, w: Any) -> None:
        if w._state in {PetState.IDLE, PetState.INTERACTING}:
            w._state = PetState.IDLE
            w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
            w._schedule_next_decision()

    def on_fishing_completed(self, pet: Optional[Any] = None, source: str = "fishing") -> Optional[dict[str, Any]]:
        """Catches a fish into the shared Cairn+Aquarium terrarium and emits EventBus reward."""
        p = pet or self.ppong_win
        st = getattr(p, "rpg_state", None)
        if st is None or not hasattr(st, "catch_random_fish"):
            return None
        res = st.catch_random_fish(source=source)
        if hasattr(self, "event_bus") and self.event_bus is not None:
            try:
                self.event_bus.publish("fishing.fish_caught", res)
            except Exception:
                pass
        if hasattr(self, "cairn_manager") and self.cairn_manager is not None:
            try:
                self.cairn_manager.widget.refresh_from_state(animate_drop=False)
                if self.cairn_manager.status_popup.isVisible():
                    self.cairn_manager.status_popup.update()
            except Exception:
                pass
        if p.isVisible() and hasattr(p, "speech_bubble") and not getattr(getattr(p, "_prefs", None), "zen_mode", False):
            new_tag = " 🆕신규 어종!" if res.get("is_new") else ""
            p.speech_bubble.show_message(
                f"🎣 [{res['badge']}] {res['icon']} {res['name']} 획득!{new_tag}\n"
                f"돌탑 어항에 풀어줬어요~ (도감 {res['codex_count']}/12 · +{res['gold_gain']}G)",
                duration_ms=3600,
            )
        return res

    def duet_dance(self) -> None:
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(180.0)
        for w in (p, t):
            w._state = PetState.INTERACTING
            w._set_stage_yaw_override(None)
            w._set_3d_facing(0)
            w.trigger_3d_action("Dance", duration_ms=4600, emotion="excited", speech_ms=4200)
        dur = self._play_turn_dialogue([
            (p, "트리야, 박자 맞출 준비됐지? 하나, 둘, 셋!", 2400, None, "excited"),
            (t, "오케이! 스텝 완벽하게 따라갈게~ 🎶", 2600, None, "happy"),
        ], step_gap_ms=1650)
        self._schedule_social_finish(max(4400, dur + 200), lambda: [self._finish_interact(w) for w in (p, t)])

    def share_snack(self) -> None:
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(180.0)
        self._face_each_other()
        for w in (p, t):
            w._state = PetState.INTERACTING
            w.trigger_3d_action("Snack", duration_ms=4400, emotion="loving", speech_ms=4200)
        dur = self._play_turn_dialogue([
            (p, "트리야, 무지개 솜사탕 반 나눠줄게. 한 입 먹어봐!", 2600, None, "loving"),
            (t, "우와 달콤해! 그럼 나도 바삭한 별 쿠키 줄게~ 🍪", 2800, None, "happy"),
        ], step_gap_ms=1700)
        self._schedule_social_finish(max(4400, dur + 200), lambda: [self._finish_interact(w) for w in (p, t)])

    def roam_together(self) -> None:
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        base_wps = p._generate_2d_desktop_waypoints(4)
        avail = p._current_available_geometry()
        min_x = float(avail.left() + 20)
        max_x = float(max(avail.left() + 30, avail.right() - p.WINDOW_W - 20))
        p.start_omnidirectional_roam(mode="walk", duration=10.5, manual=True)
        t.start_omnidirectional_roam(mode="walk", duration=10.5, manual=True)
        p._roam_waypoints = [(max(min_x, min(max_x, wx)), wy) for (wx, wy) in base_wps]
        t._roam_waypoints = [(max(min_x, min(max_x, wx - 155.0)), wy) for (wx, wy) in base_wps]
        self._play_turn_dialogue([
            (p, "트리야, 저쪽 끝까지 바람 쐬러 걸어가 볼까?", 2500, None, "happy"),
            (t, "좋지! 나란히 걸어가면서 구경하자~ 🐾", 2600, None, "happy"),
        ], step_gap_ms=1600)

    def start_prank_pinecone_toss(self) -> None:
        """Playful prank #1: Tree gently tosses a pinecone/leaf at Ppong and laughs."""
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(195.0)
        self._face_each_other()
        for w in (p, t):
            w._state = PetState.INTERACTING
        dur = self._play_turn_dialogue([
            (t, "후후, 뽕뽕이 멍 때리네? 솔방울 톡~! 🌰", 2400, "Jump", "excited"),
            (p, "으악! 누가 내 머리 위로 솔방울 던졌어?! 😲", 2600, "Jump", "surprised"),
            (t, "메롱~ 잡을 테면 잡아봐라! 😝🎄", 2400, "HappySpin", "happy"),
        ], step_gap_ms=1650)
        self._schedule_social_finish(dur + 250, lambda: [self._finish_interact(w) for w in (p, t)])

    def start_prank_hat_tease(self) -> None:
        """Playful prank #2: Ppong playfully teases Tree's golden star hat."""
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(175.0)
        self._face_each_other()
        for w in (p, t):
            w._state = PetState.INTERACTING
        dur = self._play_turn_dialogue([
            (p, "트리야, 머리 위 황금 별 잠깐만 빌려갈게~ 쓱! ✨", 2500, "Wave", "excited"),
            (t, "야아! 그거 내 트레이드마크야, 빨리 돌려줘~! 🎄💦", 2700, "Jump", "surprised"),
            (p, "헤헤 농담이야~ 다시 반짝이게 씌워줄게! 💕", 2500, "HappySpin", "loving"),
        ], step_gap_ms=1700)
        self._schedule_social_finish(dur + 250, lambda: [self._finish_interact(w) for w in (p, t)])

    def start_prank_tickle_sneak(self) -> None:
        """Playful prank #3: Sneaky tickle surprise from behind."""
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(160.0)
        self._face_each_other()
        sneaker, target = (p, t) if random.random() < 0.5 else (t, p)
        for w in (p, t):
            w._state = PetState.INTERACTING
        dur = self._play_turn_dialogue([
            (sneaker, f"살금살금... {target.char_display_name} 옆구리 간질간질! 🤭", 2400, "Walk", "curious"),
            (target, "꺄악! 간지러워! 그만해 배꼽 빠지겠어~!! 😂", 2700, "Dance", "excited"),
            (sneaker, "히히, 웃으니까 기분 훨씬 좋아졌지? 😆", 2400, "HappySpin", "happy"),
        ], step_gap_ms=1650)
        self._schedule_social_finish(dur + 250, lambda: [self._finish_interact(w) for w in (p, t)])

    def start_prank_fishing_splash(self) -> None:
        """Playful prank #4: Co-op fishing with a playful water splash + real fish catch hook!"""
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(178.0)
        self._face_each_other()
        for w in (p, t):
            w._state = PetState.INTERACTING
            w._run_js("typeof window.playSoloAction === 'function' && window.playSoloAction('fishing');")
        dur = self._play_turn_dialogue([
            (p, "트리야 쉿! 찌가 움직인다... 대어 느낌이야! 🎣", 2500, None, "curious"),
            (t, "앗, 물고기랑 같이 물장구 첨벙! 미안 뽕뽕아~ 💦", 2600, "Jump", "excited"),
            (p, "으악 다 젖었잖아! 그래도 월척 낚았으니까 봐줄게~ 🐟✨", 2700, "HappySpin", "happy"),
        ], step_gap_ms=1800)

        def _finish_splash() -> None:
            if hasattr(self, "on_fishing_completed"):
                self.on_fishing_completed(p, source="prank_fishing_splash")
            for w in (p, t):
                w._run_js("typeof window.stopSoloAction === 'function' && window.stopSoloAction();")
                self._finish_interact(w)

        self._schedule_social_finish(dur + 250, _finish_splash)

    def start_peekaboo_prank(self) -> None:
        p, t = self._prep_pair_game()
        self._arrange_pair_on_screen(280.0)
        hider, seeker = (p, t) if random.random() < 0.5 else (t, p)
        self._peek_hider, self._peek_seeker = hider, seeker
        self._peek_popped = False
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "peekaboo"
        hider._state = PetState.MINIGAME
        seeker._state = PetState.MINIGAME
        hider.trigger_3d_action("Sit", emotion="shy")
        hider._run_js("typeof window.setPeekState === 'function' && window.setPeekState(true, 0.35);")
        seeker.trigger_3d_action("Walk", emotion="curious")
        seeker.speech_bubble.show_message(f"어라? {hider.char_display_name} 어디 숨었지~? 두리번 👀", duration_ms=2600)

    def start_folder_pass_game(self) -> None:
        p, t = self._prep_pair_game()
        self._arrange_pair_on_screen(270.0)
        icons = p._scan_real_desktop_icons()
        folders = [it for it in icons if it.get("kind") == "folder"] or icons
        self._pass_label = str(random.choice(folders).get("label")) if folders else "📁 놀이폴더"
        holder = p if random.random() < 0.5 else t
        self._pass_holder = holder
        self._pass_count = 0
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "folder_pass"
        for w in (p, t):
            w._state = PetState.MINIGAME
        if hasattr(holder, "carried_folder_widget"):
            holder.carried_folder_widget.set_folder(self._pass_label)
            holder._reposition_carried_folder_widget()
            holder.carried_folder_widget.show()
            holder.carried_folder_widget.raise_()
        holder.trigger_3d_action("Run", emotion="excited")
        (t if holder is p else p).trigger_3d_action("Wave", emotion="happy")
        holder.speech_bubble.show_message(f"야호! [{self._pass_label}] 패스 놀이 시작! 간다~! 📁💨", duration_ms=2400)

    def start_wake_up_poke(self) -> None:
        p, t = self._prep_pair_game()
        self._arrange_pair_on_screen(250.0)
        sleeper, poker = (t, p) if random.random() < 0.5 else (p, t)
        self._wake_sleeper, self._wake_poker = sleeper, poker
        self._wake_poked = False
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "wake_poke"
        sleeper._state = PetState.MINIGAME
        poker._state = PetState.MINIGAME
        sleeper.trigger_3d_action("Sleepy", duration_ms=4200, emotion="sleepy")
        sleeper.speech_bubble.show_message("새근새근... 낮잠 꿀맛이야... 💤", duration_ms=2500)
        poker.trigger_3d_action("Walk", emotion="curious")
        poker.speech_bubble.show_message(f"후후... {sleeper.char_display_name} 자네? 살금살금 콕 찔러야지! 👉😈", duration_ms=2400)

    def start_chatter_banter(self) -> None:
        p, t = self._prep_pair_game()
        self._social_cooldown_sec = self._roll_social_cooldown()
        self._arrange_pair_on_screen(185.0)
        self._face_each_other()
        for w in (p, t):
            w._state = PetState.INTERACTING
        pkg_p = p.dialogue_engine.get_interactive_package(p)
        sit_ko = {"coding": "열심히 코딩", "office": "열심히 문서 작업", "browser": "웹 탐험", "media": "즐겁게 휴식"}.get(str(pkg_p.get("situation", "")), "멋지게 활약")
        p.trigger_3d_action("Talk", duration_ms=3000, emotion="curious")
        p.speech_bubble.show_message(f"트리야 봐봐! 오늘도 여기서 {sit_ko} 중이신데 완전 멋지지?! ✨", duration_ms=3200)

        def _turn2() -> None:
            if p._state != PetState.INTERACTING and t._state != PetState.INTERACTING:
                return
            t.trigger_3d_action("Jump", duration_ms=2600, emotion="happy")
            t.speech_bubble.show_message("맞아 뽕뽕아! 우리가 옆에서 특급 응원 에너지 팍팍 쏴드리자! 🎄💪", duration_ms=3400)
            self._schedule_social_finish(2500, _turn3)

        def _turn3() -> None:
            for w in (p, t):
                if w._state == PetState.INTERACTING and not w._is_dragging:
                    w._state = PetState.IDLE
                    w._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                    w._schedule_next_decision()
            if p._state == PetState.IDLE and not self.ghost_mode_active:
                p.trigger_3d_action("HappySpin", duration_ms=2400, emotion="loving")
                p.speech_bubble.show_message("우리 콤비 응원 받아주실래요~? 💕✨", duration_ms=6400, replies=[("🥰 둘 다 고마워!", "reply_pet"), ("🍬 간식 파티!", "reply_dual_pass"), ("💃 같이 춤춰!", "reply_dual_dance")])

        self._schedule_social_finish(2400, _turn2)

    def start_sports_match(self, sport_key: Optional[str] = None) -> None:
        p, t = self._prep_pair_game()
        if not sport_key or sport_key not in DUAL_SPORTS_CATALOG:
            sport_key = random.choice(list(DUAL_SPORTS_CATALOG.keys()))
        spec = DUAL_SPORTS_CATALOG[sport_key]
        self._sport_key = sport_key
        self._arrange_pair_on_screen(340.0)
        self._face_each_other()
        self._sport_from_pet, self._sport_to_pet = p, t
        self._sport_t = 0.0
        self._sport_rally_count = 0
        self._sport_target_rallies = random.randint(5, 7)
        self._sport_spin = 0.0
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "sports"
        for w in (p, t):
            w._state = PetState.MINIGAME
        p.trigger_3d_action("Jump", emotion="excited")
        t.trigger_3d_action("Wave", emotion="excited")
        self._sports_ball_widget.start_sport(sport_key, always_on_top=p._always_on_top)
        gx0 = p._pos_x + p.WINDOW_W * 0.5
        gy0 = p._pos_y + 420.0 - 95.0 * p._scale_factor
        self._sports_ball_widget.move_ball(gx0, gy0, gy0 + 28.0, 0.0, 0)
        p.speech_bubble.show_message(str(spec["start_p"]), duration_ms=2600)
        t.speech_bubble.show_message(str(spec["start_t"]), duration_ms=2600)

    def start_coop_hobby(self, hobby_key: Optional[str] = None) -> None:
        p, t = self._prep_pair_game()
        if not hobby_key or hobby_key not in COOP_HOBBY_CATALOG:
            hobby_key = random.choice(list(COOP_HOBBY_CATALOG.keys()))
        spec_h = COOP_HOBBY_CATALOG[hobby_key]
        self._coop_hobby_key = hobby_key
        self._coop_phase = 0
        self._arrange_pair_on_screen(175.0)
        self._face_each_other()
        self._game_start_time = self._game_last_tick = time.perf_counter()
        self._game_mode = "coop_hobby"
        for w in (p, t):
            w._state = PetState.MINIGAME
            w._run_js(f"typeof window.playSoloAction === 'function' && window.playSoloAction('{hobby_key}');")
        QTimer.singleShot(140, lambda: self._game_mode == "coop_hobby" and self._face_each_other())
        self._play_turn_dialogue([
            (p, str(spec_h["msg_p"]), 2800, None, "happy"),
            (t, str(spec_h["msg_t"]), 2800, None, "happy"),
        ], step_gap_ms=1550)
