"""6 Set Synergies (hat + 3D prop/diorama) with max 2 simultaneously active, dedicated motion & dialogue."""

from __future__ import annotations

import time
from typing import Any, Iterable, Optional

MAX_ACTIVE_SYNERGIES: int = 2

_SYNERGY_V25_META: dict[str, dict[str, Any]] = {
    "camping_set": {"aura_color": "#FF9E57", "effect_type": "night_visitor_weight", "multiplier": 1.35},
    "stargazer_set": {"aura_color": "#7C8CFF", "effect_type": "expedition_shard_chance", "multiplier": 1.15},
    "archivist_set": {"aura_color": "#B884FF", "effect_type": "archive_blueprint_chance", "multiplier": 1.2},
    "barista_set": {"aura_color": "#D98C4A", "effect_type": "typing_gold_bonus", "multiplier": 1.15},
    "garden_fisher_set": {"aura_color": "#63D471", "effect_type": "focus_energy_efficiency", "multiplier": 1.1},
    "royal_melody_set": {"aura_color": "#FFD54F", "effect_type": "high_tier_visitor_weight", "multiplier": 1.3},
}

SET_SYNERGY_CATALOG: dict[str, dict[str, Any]] = {
    "camping_set": {
        "id": "camping_set",
        "name": "🏕️ 밤별 캠핑 세트",
        "required_hats": ("camping_cap",),
        "required_items": ("camp_lantern",),
        "aux_items": ("snack_plate",),
        "motion": "camping",
        "speech": "랜턴 불빛 아래 모자 챙 눌러쓰니 진짜 캠핑 온 것 같아요! 🔥",
        "personality_axis": "clockout_guardian",
        "personality_points": 2,
        "expedition_zones": ("clockout_forest",),
        "expedition_tag": "[세트 시너지: 밤별 캠핑 랜턴 불빛 보너스 🔥]",
        "bonus": {"night_visitor_weight_pct": 0.35},
        "bonus_desc": "야간(18~06시) 손님 방문 가중치 +35%",
    },
    "stargazer_set": {
        "id": "stargazer_set",
        "name": "🔭 별빛 천문대 세트",
        "required_hats": ("astronaut_visor", "star_antenna"),
        "required_items": ("corner_telescope", "star_telescope"),
        "aux_items": (),
        "motion": "telescope",
        "speech": "수신 양호! 별빛 안테나에 은하수 신호가 잡혔어요! 🌠",
        "personality_axis": "dreamer",
        "personality_points": 2,
        "expedition_zones": ("ancient_archive", "clockout_forest", "misty_pantry"),
        "expedition_tag": "[세트 시너지: 은하수 천문대 별조각 수신 보너스 🌠]",
        "bonus": {"expedition_shard_bonus_prob": 0.15},
        "bonus_desc": "dreamer +2/회 · 탐험 완료 시 별조각 +1 확률 +15%",
    },
    "archivist_set": {
        "id": "archivist_set",
        "name": "📚 서재의 현자 세트",
        "required_hats": ("cozy_beret", "wizard_hat"),
        "required_items": ("mini_study_desk",),
        "aux_items": ("warm_teacup",),
        "motion": "reading",
        "speech": "베레모 쓰고 책상 앞에 앉으니 도감 정리가 술술 돼요! 📖",
        "personality_axis": "archivist",
        "personality_points": 2,
        "expedition_zones": ("ancient_archive",),
        "expedition_tag": "[세트 시너지: 도감 색인 보너스 설계도 체크! 📚]",
        "bonus": {"archive_blueprint_bonus_prob": 0.20},
        "bonus_desc": "archivist +2/회 · 고대 도면 서고 설계도 확률 +20%",
    },
    "barista_set": {
        "id": "barista_set",
        "name": "☕ 심야 바리스타 세트",
        "required_hats": ("chef_toque",),
        "required_items": ("espresso_station", "warm_teacup"),
        "aux_items": (),
        "motion": "barista",
        "speech": "치이익~ 오늘도 향긋한 크레마 한 잔 내려드릴게요! ☕",
        "personality_axis": "caffeine",
        "personality_points": 2,
        "expedition_zones": ("misty_pantry",),
        "expedition_tag": "[세트 시너지: 심야 바리스타 크레마 부스트 ☕]",
        "bonus": {"typing_gold_bonus_pct": 0.15},
        "bonus_desc": "caffeine +2/회 · 타이핑 리듬 골드 보상 +15%",
    },
    "garden_fisher_set": {
        "id": "garden_fisher_set",
        "name": "🌿 고요한 쉼터 세트",
        "required_hats": ("leaf_sprout", "flower_wreath"),
        "required_items": ("watering_planter", "fishing_pond", "mini_bonsai"),
        "aux_items": (),
        "motion": "gardening",
        "alt_motion": "fishing",
        "speech": "새싹 핀에 물방울이 맺혀서 정원이 더 싱그러워졌어요! 🌱",
        "personality_axis": "clockout_guardian",
        "personality_points": 2,
        "expedition_zones": ("clockout_forest",),
        "expedition_tag": "[세트 시너지: 고요한 쉼터 집중 에너지 충전 🌱]",
        "bonus": {"focus_energy_bonus_pct": 0.10},
        "bonus_desc": "clockout_guardian +2/회 · 일일 집중 에너지 변환 효율 +10%",
    },
    "royal_melody_set": {
        "id": "royal_melody_set",
        "name": "👑 황금 오르골 무도회",
        "required_hats": ("golden_crown", "aurora_halo"),
        "required_items": ("golden_fountain", "music_box"),
        "aux_items": (),
        "motion": "party_dj",
        "alt_motion": "HappySpin",
        "speech": "오르골 선율에 맞춰 전설의 춤을 춰볼까요~! 👑🎶",
        "personality_axis": "dreamer",
        "personality_points": 2,
        "expedition_zones": ("misty_pantry", "ancient_archive", "clockout_forest"),
        "expedition_tag": "[세트 시너지: 황금 오르골 전설의 축복 👑🎶]",
        "bonus": {"high_tier_visitor_weight_pct": 0.30},
        "bonus_desc": "Epic/Legendary 손님 방문 가중치 +30%",
    },
}

SET_SYNERGY_IDS: tuple[str, ...] = tuple(SET_SYNERGY_CATALOG.keys())


def evaluate_active_synergies(
    equipped_hat: str,
    active_props: Iterable[str] = (),
    placed_dioramas: Iterable[str] = (),
    *,
    equipped_hats: Optional[Iterable[str]] = None,
    max_active: int = MAX_ACTIVE_SYNERGIES,
) -> list[dict[str, Any]]:
    """Evaluates active set synergies (capped at max_active=2).

    A set activates when its required hat is worn AND at least one required 3D prop/diorama is placed.
    """
    hats: set[str] = set()
    if equipped_hat and str(equipped_hat) != "none":
        hats.add(str(equipped_hat).strip())
    if equipped_hats is not None:
        for h in equipped_hats:
            if h and str(h) != "none":
                hats.add(str(h).strip())
    if not hats:
        return []

    placed = {str(x).strip() for x in active_props if x} | {str(x).strip() for x in placed_dioramas if x}
    if not placed:
        return []

    cap = max(0, min(len(SET_SYNERGY_CATALOG), int(max_active)))
    active: list[dict[str, Any]] = []
    for spec in SET_SYNERGY_CATALOG.values():
        matched_hats = [h for h in spec["required_hats"] if h in hats]
        matched_items = [it for it in spec["required_items"] if it in placed]
        if matched_hats and matched_items:
            motion = spec["motion"]
            if spec["id"] == "garden_fisher_set" and "fishing_pond" in matched_items and "watering_planter" not in matched_items:
                motion = spec.get("alt_motion", motion)
            v25_meta = _SYNERGY_V25_META.get(spec["id"], {})
            active.append({
                **spec,
                "aura_color": v25_meta.get("aura_color", "#FFD54F"),
                "effect_type": v25_meta.get("effect_type", ""),
                "multiplier": float(v25_meta.get("multiplier", 1.0)),
                "matched_hat": matched_hats[0],
                "matched_items": matched_items,
                "resolved_motion": motion,
                "aux_matched": [a for a in spec.get("aux_items", ()) if a in placed],
            })
            if len(active) >= cap:
                break
    return active


def evaluate_from_state(
    ambient_state: Any,
    diorama_store: Any = None,
    *,
    max_active: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Convenience helper reading equipped_hat, active_props, and placed_items directly from stores."""
    if ambient_state is None:
        return []
    if max_active is None:
        from gacha.functional import get_max_active_synergies

        resolved_max = get_max_active_synergies(ambient_state)
    else:
        resolved_max = int(max_active)
    hat = (
        ambient_state.get("equipped_hat", "none")
        if isinstance(ambient_state, dict)
        else getattr(ambient_state, "equipped_hat", "none")
    )
    props = (
        ambient_state.get("active_props", ())
        if isinstance(ambient_state, dict)
        else getattr(ambient_state, "active_props", ())
    ) or ()
    dioramas = ()
    if diorama_store is not None:
        dioramas = (
            diorama_store.get("placed_items", ())
            if isinstance(diorama_store, dict)
            else getattr(diorama_store, "placed_items", ())
        ) or ()
    elif isinstance(ambient_state, dict):
        dioramas = ambient_state.get("placed_dioramas", ()) or ()
    else:
        dioramas = getattr(ambient_state, "placed_dioramas", ()) or ()
    extra_hats = (
        ambient_state.get("equipped_hats", None)
        if isinstance(ambient_state, dict)
        else getattr(ambient_state, "equipped_hats", None)
    )
    return evaluate_active_synergies(hat, props, dioramas, equipped_hats=extra_hats, max_active=resolved_max)


def evaluate_and_publish_synergies(
    ambient_state: Any,
    diorama_store: Any = None,
    *,
    event_bus: Any = None,
    max_active: Optional[int] = None,
    balance_config: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    """Evaluates active synergies (respecting `synergy_slot_plus`) and emits `v25.synergy_activated`."""
    if max_active is None:
        from gacha.functional import get_max_active_synergies

        cap = get_max_active_synergies(ambient_state, balance_config=balance_config)
    else:
        cap = max(0, min(len(SET_SYNERGY_CATALOG), int(max_active)))

    # Overlay balance_config aura_color/effect if provided
    bal_by_id: dict[str, dict[str, Any]] = {}
    if isinstance(balance_config, dict) and isinstance(balance_config.get("synergies"), list):
        for entry in balance_config["synergies"]:
            if isinstance(entry, dict) and entry.get("id"):
                bal_by_id[str(entry["id"])] = entry

    active = evaluate_from_state(ambient_state, diorama_store=diorama_store, max_active=cap)
    for syn in active:
        b = bal_by_id.get(syn["id"])
        if b:
            if b.get("aura_color"):
                syn["aura_color"] = str(b["aura_color"])
            eff = b.get("effect") or {}
            if eff.get("type"):
                syn["effect_type"] = str(eff["type"])
            if eff.get("multiplier") is not None:
                syn["multiplier"] = float(eff["multiplier"])

    active_ids = [s["id"] for s in active]
    if isinstance(ambient_state, dict):
        ambient_state["active_synergies"] = active_ids
    elif ambient_state is not None and hasattr(ambient_state, "active_synergies"):
        ambient_state.active_synergies = active_ids

    if event_bus is not None and hasattr(event_bus, "publish"):
        now_ts = float(time.time())
        max_slots_clamped = max(2, min(3, cap))
        slot_count = min(max_slots_clamped, len(active))
        for syn in active:
            event_bus.publish(
                "v25.synergy_activated",
                {
                    "synergy_id": syn["id"],
                    "active": True,
                    "aura_color": str(syn.get("aura_color", "#FFD54F")),
                    "effect_type": str(syn.get("effect_type", "typing_gold_bonus")),
                    "multiplier": float(syn.get("multiplier", 1.0)),
                    "active_slot_count": slot_count,
                    "max_slots": max_slots_clamped,
                    "ts": now_ts,
                },
            )
    return active


def compute_synergy_multipliers(active_synergies: Iterable[dict[str, Any]]) -> dict[str, float]:
    """Aggregates real gameplay multipliers from active synergies."""
    mults: dict[str, float] = {
        "night_visitor_weight": 1.0,
        "expedition_shard_chance": 1.0,
        "archive_blueprint_chance": 1.0,
        "typing_gold_bonus": 1.0,
        "focus_energy_efficiency": 1.0,
        "high_tier_visitor_weight": 1.0,
    }
    for syn in active_synergies or ():
        et = str(syn.get("effect_type") or "")
        if not et:
            meta = _SYNERGY_V25_META.get(str(syn.get("id", "")), {})
            et = str(meta.get("effect_type", ""))
            m = float(meta.get("multiplier", 1.0))
        else:
            m = float(syn.get("multiplier", 1.0))
        if et in mults and m > 1.0:
            mults[et] = round(mults[et] * m, 4)
    return mults


def get_synergy_for_furniture(
    active_synergies: Iterable[dict[str, Any]],
    furniture_id: str,
) -> Optional[dict[str, Any]]:
    """Returns the first active synergy whose required or aux items include furniture_id."""
    fid = str(furniture_id or "").strip()
    for syn in active_synergies:
        if fid in syn.get("required_items", ()) or fid in syn.get("aux_items", ()):
            return syn
    return None


def get_synergy_expedition_bonus(
    active_synergies: Iterable[dict[str, Any]],
    zone_id: str,
) -> dict[str, Any]:
    """Aggregates expedition reward bonuses from active synergies for the given zone."""
    extra_shard_prob = 0.0
    extra_blueprint_prob = 0.0
    tags: list[str] = []
    for syn in active_synergies:
        bonus = syn.get("bonus") or {}
        extra_shard_prob += float(bonus.get("expedition_shard_bonus_prob", 0.0))
        if zone_id == "ancient_archive":
            extra_blueprint_prob += float(bonus.get("archive_blueprint_bonus_prob", 0.0))
        if zone_id in syn.get("expedition_zones", ()):
            tag = str(syn.get("expedition_tag", "")).strip()
            if tag:
                tags.append(tag)
    return {
        "extra_shard_prob": min(0.30, extra_shard_prob),
        "extra_blueprint_prob": min(0.30, extra_blueprint_prob),
        "tags": tags,
    }


def format_synergy_expedition_tag(
    active_synergies: Iterable[dict[str, Any]],
    zone_id: str,
    codex_pct: float = 0.0,
) -> str:
    """Formats an optional expedition log suffix combining active set synergy & codex milestone."""
    parts: list[str] = []
    bonus = get_synergy_expedition_bonus(active_synergies, zone_id)
    parts.extend(bonus["tags"])
    if codex_pct >= 100.0:
        parts.append("[🌌 마스터 콜렉터 100%]")
    elif codex_pct >= 75.0:
        parts.append("[도감 75% 달성 버프]")
    elif codex_pct >= 50.0:
        parts.append("[도감 50% 달성 버프]")
    elif codex_pct >= 25.0:
        parts.append("[도감 25% 달성 버프]")
    return " ".join(parts)
