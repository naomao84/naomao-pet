"""Idle treasure excavation & Neko-Atsume style 14-GLB visitor ecosystem with explicit GPU disposal."""

from __future__ import annotations

import datetime
import json
import random
import time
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

# 6 Rare / Hybrid Visitor Variants spawned from (pet hat + placed prop + base visitor) combinations (REQ-05.2)
RARE_VISITOR_VARIANTS: dict[str, dict[str, Any]] = {
    "starlight_fox": {
        "id": "starlight_fox",
        "name": "별빛 캠프 여우",
        "icon": "🦊✨",
        "visitor_file": "Fox.glb",
        "required_hat": "camping_cap",
        "required_prop": "camp_lantern",
        "rarity": "Epic",
        "base_chance": 0.35,
        "gift": "별빛 랜턴 부적",
    },
    "celestial_parrot": {
        "id": "celestial_parrot",
        "name": "은하수 관측 앵무",
        "icon": "🦜🌠",
        "visitor_file": "Parrot.glb",
        "required_hat": "star_antenna",
        "required_prop": "star_telescope",
        "rarity": "Epic",
        "base_chance": 0.35,
        "gift": "성운 깃털",
    },
    "barista_duck": {
        "id": "barista_duck",
        "name": "라떼아트 오리",
        "icon": "🦆☕",
        "visitor_file": "Duck.glb",
        "required_hat": "chef_toque",
        "required_prop": "warm_teacup",
        "rarity": "Rare",
        "base_chance": 0.40,
        "gift": "크레마 원두 주머니",
    },
    "clockwork_stork": {
        "id": "clockwork_stork",
        "name": "황금 오르골 황새",
        "icon": "🦩👑",
        "visitor_file": "Stork.glb",
        "required_hat": "golden_crown",
        "required_prop": "music_box",
        "rarity": "Legendary",
        "base_chance": 0.25,
        "gift": "황금 태엽 열쇠",
    },
    "botanical_flamingo": {
        "id": "botanical_flamingo",
        "name": "분재 정원 플라밍고",
        "icon": "🦩🌿",
        "visitor_file": "Flamingo.glb",
        "required_hat": "leaf_sprout",
        "required_prop": "mini_bonsai",
        "rarity": "Rare",
        "base_chance": 0.40,
        "gift": "이슬 맺힌 새싹",
    },
    "nebula_robot": {
        "id": "nebula_robot",
        "name": "벚꽃 서재 로봇",
        "icon": "🤖🌸",
        "visitor_file": "RobotExpressive.glb",
        "required_hat": "cozy_beret",
        "required_prop": "cherry_blossom_lamp",
        "rarity": "Legendary",
        "base_chance": 0.25,
        "gift": "홀로그램 책갈피",
    },
}


def evaluate_rare_visitor_variant(
    state: Any,
    base_visitor_file: Optional[str] = None,
    *,
    event_bus: Any = None,
    rng: Optional[random.Random] = None,
    force_spawn: bool = False,
    balance_config: Optional[dict[str, Any]] = None,
) -> Optional[dict[str, Any]]:
    """Checks pet hat + placed prop + base visitor recipes, applies rare_radar bonus, persists to codex, and emits v25.rare_visitor_spawned."""
    from gacha.functional import get_rare_radar_bonus

    equipped_hat = str(
        state.get("equipped_hat", "none") if isinstance(state, dict) else getattr(state, "equipped_hat", "none")
    )
    active_props = set(
        (state.get("active_props", ()) if isinstance(state, dict) else getattr(state, "active_props", ())) or ()
    )
    radar_bonus = get_rare_radar_bonus(state, balance_config=balance_config)
    r = rng if rng is not None else random

    candidates: list[dict[str, Any]] = []
    for spec in RARE_VISITOR_VARIANTS.values():
        if base_visitor_file and spec["visitor_file"] != base_visitor_file:
            continue
        if spec["required_hat"] == equipped_hat and spec["required_prop"] in active_props:
            candidates.append(spec)

    if not candidates:
        return None

    picked = candidates[0] if len(candidates) == 1 else r.choice(candidates)
    effective_chance = min(1.0, float(picked.get("base_chance", 0.35)) + radar_bonus)
    if not force_spawn and r.random() >= effective_chance:
        return None

    # Persist in state.unlocked_rare_visitors & codex
    now_ts = float(time.time())
    unlocked_map = (
        state.setdefault("unlocked_rare_visitors", {})
        if isinstance(state, dict)
        else getattr(state, "unlocked_rare_visitors", None)
    )
    if not isinstance(unlocked_map, dict):
        unlocked_map = {}
        if state is not None and not isinstance(state, dict):
            setattr(state, "unlocked_rare_visitors", unlocked_map)
    prev = unlocked_map.get(picked["id"])
    count = int(prev.get("count", 0)) + 1 if isinstance(prev, dict) else 1
    first_seen = str(prev.get("first_seen", "")) if isinstance(prev, dict) else ""
    if not first_seen:
        first_seen = time.strftime("%Y-%m-%d")
    record = {
        "id": picked["id"],
        "name": picked["name"],
        "icon": picked["icon"],
        "visitor_file": picked["visitor_file"],
        "rarity": picked["rarity"],
        "required_hat": picked["required_hat"],
        "required_prop": picked["required_prop"],
        "count": count,
        "first_seen": first_seen,
    }
    unlocked_map[picked["id"]] = record
    if hasattr(state, "save"):
        state.save()

    source = "rare_radar" if radar_bonus > 0.0 else "ecosystem"
    if event_bus is not None and hasattr(event_bus, "publish"):
        event_bus.publish(
            "v25.rare_visitor_spawned",
            {
                "visitor_file": picked["visitor_file"],
                "rarity": picked["rarity"],
                "source": source,
                "boosted_by_radar": bool(radar_bonus > 0.0),
                "ts": now_ts,
            },
        )
    return {
        **record,
        "effective_chance": round(effective_chance, 4),
        "boosted_by_radar": bool(radar_bonus > 0.0),
        "source": source,
    }


class AmbientVisitorManager(QObject):
    """Drives idle treasure digging, prop/bait-weighted 14-GLB visits, and interactive visitor greetings."""

    def __init__(
        self,
        ppong_win: Any,
        state: AmbientCompanionState,
        parent: Optional[QObject] = None,
        event_bus: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self.ppong_win = ppong_win
        self._state = state
        self._event_bus = event_bus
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

    def _select_weighted_visitor(self, hour: Optional[int] = None) -> dict[str, Any]:
        """Selects a visitor weighted by active camp props, synergies, rare_radar, typing rhythm, time-of-day, and bait."""
        base_weights = {"Common": 50.0, "Rare": 30.0, "Epic": 15.0, "Legendary": 5.0}
        treat_on = self._state.is_treat_active()
        active_props = set(self._state.active_props)
        live_cpm = int(getattr(self._state, "live_cpm", 0))
        hr = datetime.datetime.now().hour if hour is None else (int(hour) % 24)

        weights: list[float] = []
        from gacha.functional import get_rare_radar_bonus
        from gacha.synergy import compute_synergy_multipliers, evaluate_from_state

        radar_bonus = get_rare_radar_bonus(self._state)
        syn_mults = compute_synergy_multipliers(evaluate_from_state(self._state))
        night_syn_mult = float(syn_mults.get("night_visitor_weight", 1.0))
        high_tier_syn_mult = float(syn_mults.get("high_tier_visitor_weight", 1.0))

        for spec in VISITOR_GLB_CATALOG:
            rarity = spec.get("rarity", "Common")
            w = base_weights.get(rarity, 30.0)
            if radar_bonus > 0.0 and rarity in {"Rare", "Epic", "Legendary"}:
                w *= 1.0 + (radar_bonus * 4.0)
            if night_syn_mult > 1.0 and (hr >= 18 or hr < 6):
                w *= night_syn_mult
            if high_tier_syn_mult > 1.0 and rarity in {"Rare", "Epic", "Legendary"}:
                w *= high_tier_syn_mult
            fav = spec.get("fav_prop", "")
            if fav and fav in active_props:
                w *= 4.5
            if treat_on and rarity in {"Rare", "Epic", "Legendary"}:
                w *= 2.4
            if spec["file"] in {"Parrot.glb", "Stork.glb", "Duck.glb", "Flamingo.glb", "Fox.glb", "Horse.glb"}:
                w *= 1.65
            if spec["file"] == "RobotExpressive.glb" and live_cpm >= 140:
                w *= 3.0
            if spec["file"] == "DamagedHelmet.glb" and (hr >= 21 or hr <= 5):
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
        rare_variant = evaluate_rare_visitor_variant(
            self._state,
            base_visitor_file=spec["file"],
            event_bus=self._event_bus,
        )
        return {"visitor": spec, "codex_entry": entry, "rare_variant": rare_variant}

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
