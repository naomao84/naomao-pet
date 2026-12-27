"""6 Set Synergies (hat + 3D prop/diorama) with max 2 simultaneously active, dedicated motion & dialogue."""

from __future__ import annotations

from typing import Any, Iterable, Optional

MAX_ACTIVE_SYNERGIES: int = 2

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

    cap = max(0, min(MAX_ACTIVE_SYNERGIES, int(max_active)))
    active: list[dict[str, Any]] = []
    for spec in SET_SYNERGY_CATALOG.values():
        matched_hats = [h for h in spec["required_hats"] if h in hats]
        matched_items = [it for it in spec["required_items"] if it in placed]
        if matched_hats and matched_items:
            motion = spec["motion"]
            if spec["id"] == "garden_fisher_set" and "fishing_pond" in matched_items and "watering_planter" not in matched_items:
                motion = spec.get("alt_motion", motion)
            active.append({
                **spec,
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
    max_active: int = MAX_ACTIVE_SYNERGIES,
) -> list[dict[str, Any]]:
    """Convenience helper reading equipped_hat, active_props, and placed_items directly from stores."""
    if ambient_state is None:
        return []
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
    return evaluate_active_synergies(hat, props, dioramas, max_active=max_active)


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
