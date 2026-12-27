"""Idle treasure excavation & Neko-Atsume style 14-GLB visitor ecosystem with explicit GPU disposal."""

from __future__ import annotations

import datetime
import json
import random
from collections import deque
from typing import Any, Optional

from PyQt6.QtCore import QObject, QTimer

from core.state import (
    CAMP_PROP_CATALOG,
    RARITY_META,
    VISITOR_BY_FILE,
    VISITOR_GLB_CATALOG,
    AmbientCompanionState,
    PetState,
)


class AmbientVisitorManager(QObject):
    """Drives idle treasure digging, prop/bait-weighted 14-GLB visits, and interactive visitor greetings."""

    def __init__(
        self,
        ppong_win: Any,
        state: AmbientCompanionState,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.ppong_win = ppong_win
        self._state = state
        self._current_visitor: Optional[dict[str, Any]] = None
        self._greeted_current_visitor: bool = False
        self._recent_visitors: deque[str] = deque(maxlen=5)
        self._visitor_leave_timer = QTimer(self)
        self._visitor_leave_timer.setSingleShot(True)
        self._visitor_leave_timer.timeout.connect(self.dismiss_current_visitor)

        self._visitor_react_timer = QTimer(self)
        self._visitor_react_timer.setSingleShot(True)
        self._visitor_react_timer.timeout.connect(self._on_visitor_reaction_tick)

        self._auto_visit_timer = QTimer(self)
        self._auto_visit_timer.setSingleShot(True)
        self._auto_visit_timer.timeout.connect(self._on_auto_visit_tick)
        self._schedule_next_auto_visit()

    def _roll_auto_visit_delay_ms(self) -> int:
        if self._state.is_treat_active():
            return random.randint(55_000, 115_000)
        return random.randint(95_000, 195_000)

    def _schedule_next_auto_visit(self) -> None:
        self._auto_visit_timer.stop()
        self._auto_visit_timer.start(self._roll_auto_visit_delay_ms())

    @property
    def current_visitor(self) -> Optional[dict[str, Any]]:
        return self._current_visitor

    def _is_suppressed(self, pet: Optional[Any] = None) -> bool:
        p = pet or self.ppong_win
        if p is None or not p.isVisible():
            return True
        coord = getattr(p, "coordinator", None)
        if coord is not None:
            if getattr(coord, "ghost_mode_active", False):
                return True
            pc = getattr(coord, "perch_controller", None)
            if pc is not None and pc.is_fullscreen_hidden():
                return True
        if getattr(self._state, "zen_mode", False):
            return True
        if getattr(getattr(p, "rpg_state", None), "zen_mode", False):
            return True
        if getattr(getattr(p, "_prefs", None), "zen_mode", False):
            return True
        return False

    def trigger_idle_dig(self, manual: bool = False, pet: Optional[Any] = None) -> Optional[dict[str, Any]]:
        """Runs idle_dig animation on target pet and unlocks a treasure item when eligible."""
        p = pet or self.ppong_win
        if p is None or self._is_suppressed(p):
            return None
        if not manual and (p._state != PetState.IDLE or p.is_action_busy(include_locomotion=True)):
            return None
        treasure = self._state.record_treasure_dig()
        self._state.save()
        p.play_solo_action(
            "idle_dig",
            custom_speech=f"🪴 꼼지락 발굴 성공! [{treasure['icon']} {treasure['name']}] 획득! (+18G)",
            manual=manual,
        )
        if not manual and p._state == PetState.IDLE and hasattr(p, "_schedule_next_decision") and not p._decision_timer.isActive():
            p._schedule_next_decision()
        if hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.refresh_ui()
        return treasure

    def _select_weighted_visitor(self) -> dict[str, Any]:
        """Selects a visitor weighted by active camp props, typing rhythm, time-of-day, and gourmet bait."""
        base_weights = {"Common": 50.0, "Rare": 30.0, "Epic": 15.0, "Legendary": 5.0}
        treat_on = self._state.is_treat_active()
        active_props = set(self._state.active_props)
        live_cpm = int(getattr(self._state, "live_cpm", 0))
        hour = datetime.datetime.now().hour

        weights: list[float] = []
        for spec in VISITOR_GLB_CATALOG:
            rarity = spec.get("rarity", "Common")
            w = base_weights.get(rarity, 30.0)
            fav = spec.get("fav_prop", "")
            if fav and fav in active_props:
                w *= 4.5
            if treat_on and rarity in {"Rare", "Epic", "Legendary"}:
                w *= 2.4
            if spec["file"] in {"Parrot.glb", "Stork.glb", "Duck.glb", "Flamingo.glb", "Fox.glb", "Horse.glb"}:
                w *= 1.65
            if spec["file"] == "RobotExpressive.glb" and live_cpm >= 140:
                w *= 3.0
            if spec["file"] == "DamagedHelmet.glb" and (hour >= 21 or hour <= 5):
                w *= 3.5
            if spec["file"] not in self._state.visitor_codex:
                w *= 1.8 if treat_on else 1.25
            if spec["file"] in self._recent_visitors:
                w *= 0.12
            weights.append(max(0.25, w))

        return random.choices(VISITOR_GLB_CATALOG, weights=weights, k=1)[0]

    def place_visitor_treat(self, cost: int = 80) -> tuple[bool, str]:
        """Spends Gold (`gold -= cost`) to place gourmet snack bait and attract a prop-matched guest."""
        return self.place_treat_and_attract(cost=cost)

    def place_treat_and_attract(self, cost: int = 80) -> tuple[bool, str]:
        """Spends Gold (`gold -= cost`) to set gourmet snack bait and attract a matching guest."""
        ok, msg = self._state.spend_gold_for_treat(cost=cost, duration_sec=900.0)
        p = self.ppong_win
        if not ok:
            if p.isVisible():
                p.speech_bubble.show_message(msg, duration_ms=3200)
            if hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
                p.ambient_hub.set_feedback(msg)
                p.ambient_hub.refresh_ui()
            return False, msg

        res = self.invite_visitor(glb_file=None, duration_sec=420.0)
        vis = res["visitor"]
        rmeta = RARITY_META.get(vis.get("rarity", "Common"), RARITY_META["Common"])
        prop_spec = CAMP_PROP_CATALOG.get(vis.get("fav_prop", ""), {})
        prop_hint = f" ({prop_spec.get('icon', '')}{prop_spec.get('name', '')} 덕분!)" if vis.get("fav_prop") in self._state.active_props else ""
        attract_msg = (
            f"🧺 맛있는 간식(-{cost}G) 냄새를 맡고 [{rmeta['badge']}] {vis['icon']} [{vis['name']}] 방문!{prop_hint} "
            f"[👋 손님 인사하기]를 눌러 선물(✨별조각+1 · +25G)을 받아보세요!"
        )
        self._schedule_next_auto_visit()
        if hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.set_feedback(attract_msg)
            p.ambient_hub.refresh_ui()
        return True, attract_msg

    def invite_visitor(self, glb_file: Optional[str] = None, duration_sec: float = 420.0) -> dict[str, Any]:
        """Loads a surprise visitor GLB beside the pet, records it in visitor_codex, and schedules dismissal."""
        if glb_file and glb_file in VISITOR_BY_FILE:
            spec = VISITOR_BY_FILE[glb_file]
        else:
            spec = self._select_weighted_visitor()

        self._current_visitor = dict(spec)
        self._greeted_current_visitor = False
        self._recent_visitors.append(spec["file"])
        entry = self._state.record_visitor_arrival(spec["file"])
        p = self.ppong_win
        if getattr(p, "_web_ready", False):
            opts = json.dumps({"lazyHeavy": bool(spec.get("lazy_heavy", False))})
            p._run_js(
                f"typeof window.spawnVisitorGLB === 'function' && "
                f"window.spawnVisitorGLB({json.dumps(spec['file'])}, {opts});"
            )
        rmeta = RARITY_META.get(spec.get("rarity", "Common"), RARITY_META["Common"])
        if not self._is_suppressed(p):
            if p._state in {PetState.IDLE, PetState.SITTING} and not p.is_action_busy(include_locomotion=True):
                p.trigger_3d_action("Wave", emotion="happy")
            p.speech_bubble.show_message(
                f"{spec['icon']} 깜짝 손님 [{rmeta['badge']} · {spec['name']}] 도착! (+20G)\n"
                f"\"{spec['line']}\"\n💡 아래 버튼을 누르면 친밀도 선물(✨별조각+1 · +25G)을 줘요!",
                duration_ms=6200,
                replies=[("👋 반갑게 인사하고 선물 받기!", "reply_greet_visitor")],
            )
        if hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.set_feedback(f"{spec['icon']} {spec['name']} 방문! 선물: {spec['gift']}")
            p.ambient_hub.refresh_ui()

        self._visitor_leave_timer.stop()
        self._visitor_leave_timer.start(max(1500, int(duration_sec * 1000.0)))
        self._visitor_react_timer.stop()
        self._visitor_react_timer.start(7200)
        return {"visitor": spec, "codex_entry": entry}

    def _on_visitor_reaction_tick(self) -> None:
        """Natural pet-to-bird/animal companion follow-up interaction during a visit."""
        vis = self._current_visitor
        p = self.ppong_win
        if vis is None or self._is_suppressed(p):
            return
        if p._state == PetState.IDLE and not p.is_action_busy(include_locomotion=True):
            is_bird = vis["file"] in {"Parrot.glb", "Stork.glb", "Duck.glb", "Flamingo.glb"}
            motion = "Jump" if is_bird else "HappySpin"
            line = (
                f"{vis['icon']} {vis['name']} 친구가 날개를 파닥이며 응원해 줘요!\n같이 리듬 타볼까요? 🎵"
                if is_bird
                else f"{vis['icon']} {vis['name']} 친구가 옆에서 살랑살랑 놀고 있어요!\n정말 포근한 쉼터네요~ 🌿"
            )
            p.trigger_3d_action(motion, duration_ms=1800, emotion="happy")
            if not p.speech_bubble.isVisible():
                p.speech_bubble.show_message(line, duration_ms=3400)

    def greet_current_visitor(self) -> tuple[bool, str]:
        """Interactive greeting with the currently visiting GLB guest (+1 shiny_shard, +25G once per visit)."""
        if self._current_visitor is None:
            return False, "지금 머물고 있는 방문 손님이 없어요! (특식 미끼를 놓아보세요)"
        vis = self._current_visitor
        if self._greeted_current_visitor:
            return False, f"{vis['icon']} [{vis['name']}] 친구와는 이미 반갑게 인사를 나눴어요!"

        self._greeted_current_visitor = True
        fname = vis["file"]
        entry = self._state.visitor_codex.get(fname) or self._state.record_visitor_arrival(fname)
        entry["bonds"] = int(entry.get("bonds", 0)) + 1
        self._state.visitor_codex[fname] = entry
        self._state.gold += 25
        self._state.treasures["shiny_shard"] = int(self._state.treasures.get("shiny_shard", 0)) + 1
        self._state.add_pet_xp(20)
        self._state.save()

        p = self.ppong_win
        msg = (
            f"💖 {vis['icon']} [{vis['name']}] 친구가 답례로 [{vis['gift']}]과 "
            f"✨ 반짝이는 조각 +1, +25G를 건네줬어요! (친밀도 ♥{entry['bonds']})"
        )
        if p.isVisible():
            p.trigger_3d_action("HappySpin", emotion="loving")
            p.speech_bubble.show_message(msg, duration_ms=4200)
        if hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.set_feedback(msg)
            p.ambient_hub.refresh_ui()
        return True, msg

    def dismiss_current_visitor(self) -> Optional[dict[str, Any]]:
        self._visitor_leave_timer.stop()
        self._visitor_react_timer.stop()
        vis = self._current_visitor
        self._current_visitor = None
        self._greeted_current_visitor = False
        p = self.ppong_win
        if getattr(p, "_web_ready", False):
            p._run_js("typeof window.dismissVisitorGLB === 'function' && window.dismissVisitorGLB();")
        if vis and not self._is_suppressed(p):
            self._state.gold += 12
            self._state.save()
            p.speech_bubble.show_message(
                f"👋 {vis['icon']} {vis['name']} 친구가 [{vis['gift']}]을 남기고 인사했어요! (+12G)",
                duration_ms=3400,
            )
        if hasattr(p, "ambient_hub") and p.ambient_hub.isVisible():
            p.ambient_hub.refresh_ui()
        return vis

    def _on_auto_visit_tick(self) -> None:
        self._schedule_next_auto_visit()
        if self._current_visitor is not None:
            return
        p = self.ppong_win
        if self._is_suppressed(p):
            return
        if self._state.is_treat_active():
            chance = 0.85
        elif self._state.active_props:
            chance = 0.58
        else:
            chance = 0.35
        if random.random() < chance:
            self.invite_visitor(duration_sec=random.uniform(240.0, 480.0))

    def stop(self) -> None:
        self._auto_visit_timer.stop()
        self._visitor_leave_timer.stop()
        self._visitor_react_timer.stop()
