"""Functional unlocks: 10 3D motions, 4 AI speech packs, rare_memories (cap 8), and capped QoL passives."""

from __future__ import annotations

from typing import Any, Optional

from gacha.catalog import GACHA_CATALOG, item_uid
from gacha.codex import CollectionCodexService

MAX_RARE_MEMORIES: int = 8

# Strict Hard Caps for non-combat QoL passives (09-reward-functional-unlock.md)
QOL_PASSIVE_CAPS: dict[str, float] = {
    "expedition_speed_pct": 0.35,         # max -35% expedition duration
    "rare_stone_boost_pct": 0.35,         # max +35%p cairn rare stone prob (0.45 -> 0.80 cap)
    "rare_stone_final_prob_cap": 0.80,    # hard ceiling for cairn rare stone placement
    "expedition_rare_stone_prob": 0.25,   # max 25% bonus rare stone roll on expedition completion
    "micro_event_freq_pct": 0.30,         # max -30% micro-event spawn interval
    "micro_event_min_delay_sec": 3600.0,  # hard floor: 1 hour minimum interval
    "expedition_shard_bonus_prob": 0.30,  # max 30% chance for +1 bonus star_shard on expedition
}

# 10 Unlockable 3D interaction motions (keys synchronized with solo_play.js)
UNLOCKABLE_MOTIONS: dict[str, dict[str, Any]] = {
    "starlight_waltz": {
        "id": "starlight_waltz",
        "title": "✨ 별빛 왈츠",
        "icon": "✨",
        "duration_sec": 6.5,
        "template": "register",
        "speech": "반짝이는 별빛 링 안에서 두 박자 왈츠를 춰볼게요~ ✨💃",
        "unlock_desc": "도감 10종 등록 또는 Rare 이상 모자 첫 획득",
    },
    "cloud_hammock": {
        "id": "cloud_hammock",
        "title": "☁️ 구름 해먹 낮잠",
        "icon": "☁️",
        "duration_sec": 8.0,
        "template": "simple(F)",
        "speech": "폭신한 구름 해먹에서 살랑살랑~ 잠깐 충전 타임이에요 ☁️💤",
        "unlock_desc": "누적 뽑기 15회 달성",
    },
    "moon_pond_fish": {
        "id": "moon_pond_fish",
        "title": "🌙 달빛 연못 낚시",
        "icon": "🌙",
        "duration_sec": 7.5,
        "template": "register",
        "speech": "달빛 비치는 연못에 낚싯대를 드리웠어요! 월척 예감~ 🌙🎣",
        "unlock_desc": "물고기 도감 5종 해금 또는 Uncommon 소품 3종 보유",
    },
    "kalimba_serenade": {
        "id": "kalimba_serenade",
        "title": "🎶 칼림바 연주",
        "icon": "🎶",
        "duration_sec": 6.0,
        "template": "simple(C)",
        "speech": "또롱또롱~ 원목 칼림바 선율로 마음의 피로를 녹여드릴게요 🎶✨",
        "unlock_desc": "누적 뽑기 30회 또는 Rare 등급 아이템 3종 수집",
    },
    "origami_crane": {
        "id": "origami_crane",
        "title": "🦢 종이학 접기",
        "icon": "🦢",
        "duration_sec": 5.5,
        "template": "simple(E)",
        "speech": "사각사각 정성껏 접은 종이학이 행운을 싣고 날아올랐어요! 🦢✨",
        "unlock_desc": "archivist 성격 30pt 또는 도감 20종 등록",
    },
    "tea_ceremony": {
        "id": "tea_ceremony",
        "title": "🍵 다도 티타임",
        "icon": "🍵",
        "duration_sec": 6.5,
        "template": "simple(A)",
        "speech": "향긋한 다도를 준비했어요~ 따뜻한 차 한 모금으로 쉬어가요 🍵🌿",
        "unlock_desc": "Epic 등급 이상 첫 획득 또는 dreamer 성격 30pt",
    },
    "firefly_jar": {
        "id": "firefly_jar",
        "title": "🏮 반딧불이 채집",
        "icon": "🏮",
        "duration_sec": 7.0,
        "template": "simple(B)",
        "speech": "유리병 안에서 반딧불이들이 별처럼 빙글빙글 춤추고 있어요! 🏮✨",
        "unlock_desc": "누적 뽑기 50회 또는 저녁/밤 뽑기 5회",
    },
    "prism_campfire": {
        "id": "prism_campfire",
        "title": "🔥 프리즘 모닥불",
        "icon": "🔥",
        "duration_sec": 8.5,
        "template": "register",
        "speech": "무지개빛 프리즘 모닥불 피웠어요! 잠깐 불멍하며 힐링해요 🔥🌈",
        "unlock_desc": "도감 완성도 50% 달성 또는 Epic 3종 보유",
    },
    "aurora_lantern": {
        "id": "aurora_lantern",
        "title": "🌌 오로라 풍등 날리기",
        "icon": "🌌",
        "duration_sec": 7.0,
        "template": "simple(D)",
        "speech": "소원을 담은 오로라 풍등이 밤하늘로 두둥실 떠올라요~ 🌌🏮",
        "unlock_desc": "Legendary 등급 아이템 1종 이상 획득",
    },
    "crown_parade": {
        "id": "crown_parade",
        "title": "♛ 전설의 팡파르",
        "icon": "♛",
        "duration_sec": 7.5,
        "template": "register",
        "speech": "황금빛 기둥과 왕관 팡파르!! 오늘 최고의 전설을 축하해요! ♛🎉",
        "unlock_desc": "도감 완성도 80% 달성 또는 Legendary 2종 수집",
    },
}

UNLOCKABLE_MOTION_IDS: tuple[str, ...] = tuple(UNLOCKABLE_MOTIONS.keys())

# 4 Unlockable Local AI Speech Tone Packs
AI_SPEECH_PACKS: dict[str, dict[str, Any]] = {
    "tone_lucky_oracle": {
        "id": "tone_lucky_oracle",
        "name": "행운의 점술가 톤",
        "icon": "🔮",
        "weight": 0.30,
        "unlock_desc": "Rare 등급 아이템 5종 해금",
        "openings": [
            "오늘 별자리가 유난히 반짝여요! 행운의 바람이 불어오는 신호랍니다 🔮",
            "수정구슬에 좋은 예감이 비쳤어요~ 오늘 뽑기·탐험 운세가 아주 맑아요 ✨",
        ],
        "endings": [
            "별빛의 축복이 오늘 하루를 감싸주길 바라요 🔮✨",
            "작은 행운이 꼭 찾아올 거예요, 점술가 보증! 🌟",
        ],
    },
    "tone_archivist_pro": {
        "id": "tone_archivist_pro",
        "name": "수석 큐레이터 톤",
        "icon": "🏛️",
        "weight": 0.35,
        "unlock_desc": "통합 도감 30종 해금",
        "openings": [
            "[수석 큐레이터 브리핑] 오늘의 컬렉션 컨디션과 작업 리듬을 보고드립니다 🏛️",
            "특별 전시관 도감 색인을 업데이트 완료했어요! 흐름이 아주 훌륭하네요 📖",
        ],
        "endings": [
            "오늘의 기록도 명예의 전당에 깔끔히 보존해 두겠습니다 🏛️🖋️",
            "큐레이터 기준 최고 등급의 완성도예요! ✨",
        ],
    },
    "tone_cozy_barista": {
        "id": "tone_cozy_barista",
        "name": "심야 카페지기 톤",
        "icon": "☕",
        "weight": 0.35,
        "unlock_desc": "tea_ceremony 해금 또는 도감 20종 달성",
        "openings": [
            "어서 오세요, 심야 단골 손님~ 오늘도 따뜻한 향기 한 잔 준비해 두었어요 ☕",
            "잔잔한 원두 볶는 소리처럼 편안한 페이스네요, 잠깐 쉬어가셔도 좋아요 🌙☕",
        ],
        "endings": [
            "언제든 지칠 땐 심야 카페 카운터로 놀러 오세요 ☕💛",
            "마음까지 데워주는 한 잔 같은 시간이 되길 바라요 ✨",
        ],
    },
    "tone_royal_fanfare": {
        "id": "tone_royal_fanfare",
        "name": "전설의 단짝 톤",
        "icon": "♛",
        "weight": 0.40,
        "unlock_desc": "Legendary 등급 아이템 1종 첫 획득",
        "openings": [
            "전설의 파트너님 등장!! 황금빛 팡파르와 함께 오늘도 최고로 빛나보아요 ♛✨",
            "왕관의 기운을 담아 인사드려요! 우리 전설 콤비에게 못 해낼 일은 없죠 👑",
        ],
        "endings": [
            "전설의 단짝은 언제나 곁에서 응원하고 있답니다! ♛💖",
            "오늘도 레전드 하루로 장식해 보아요! 🌟👑",
        ],
    },
}

AI_SPEECH_PACK_IDS: tuple[str, ...] = tuple(AI_SPEECH_PACKS.keys())

GACHA_CELEBRATION_SPECS: dict[str, dict[str, Any]] = {
    "Common": {"duration_ms": 0, "action": None, "emotion": None, "bond_points": 0, "save_memory": False},
    "Uncommon": {"duration_ms": 2800, "action": "Wave", "emotion": "happy", "bond_points": 0, "save_memory": False},
    "Rare": {"duration_ms": 4000, "action": "HappySpin", "emotion": "excited", "bond_points": 3, "save_memory": True},
    "Epic": {"duration_ms": 5200, "action": "Jump", "emotion": "excited", "bond_points": 6, "save_memory": True},
    "Legendary": {"duration_ms": 6500, "action": "crown_parade", "emotion": "loving", "bond_points": 12, "save_memory": True},
}


def _get_attr(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _collect_unlock_metrics(
    state: Any,
    world_store: Any = None,
    diorama_store: Any = None,
) -> dict[str, Any]:
    codex = CollectionCodexService()
    summary = codex.get_summary(state, diorama_store=diorama_store, world_store=world_store)
    owned = codex.get_owned_counts(state, diorama_store=diorama_store)

    rarity_counts: dict[str, int] = {"Common": 0, "Uncommon": 0, "Rare": 0, "Epic": 0, "Legendary": 0}
    rare_plus_hats = 0
    uncommon_props = 0
    epic_hat_or_prop = 0
    rare_plus_props = 0

    for uid in owned:
        spec = GACHA_CATALOG.get(uid)
        if not spec:
            continue
        rar = spec["rarity"]
        rarity_counts[rar] = rarity_counts.get(rar, 0) + 1
        if spec["kind"] == "hat" and rar in ("Rare", "Epic", "Legendary"):
            rare_plus_hats += 1
        if spec["kind"] == "prop" and rar == "Uncommon":
            uncommon_props += 1
        if spec["kind"] in ("hat", "prop") and rar == "Epic":
            epic_hat_or_prop += 1
        if spec["kind"] == "prop" and rar in ("Rare", "Epic", "Legendary"):
            rare_plus_props += 1

    pscores = _get_attr(world_store, "personality_scores", {}) or {}
    total_pulls = max(
        int(_get_attr(state, "total_pulls", 0) or 0),
        int(_get_attr(state, "total_capsules_opened", 0) or 0) + int(_get_attr(state, "total_gacha_pulls", 0) or 0),
    )
    night_pulls = int(_get_attr(state, "night_gacha_pulls", 0) or 0)
    expedition_count = len(_get_attr(_get_attr(world_store, "expedition", {}) or {}, "logs", ()) or ())
    cairn_count = len(_get_attr(world_store, "cairn_history", ()) or ())

    return {
        "codex_unlocked": int(summary["unlocked"]),
        "codex_total": int(summary["total"]),
        "codex_pct": float(summary["pct"]),
        "fish_unlocked": int(summary["by_category"]["fish"]["unlocked"]),
        "rarity_counts": rarity_counts,
        "rare_plus_hats": rare_plus_hats,
        "uncommon_props": uncommon_props,
        "epic_hat_or_prop": epic_hat_or_prop,
        "rare_plus_props": rare_plus_props,
        "archivist_pt": int(pscores.get("archivist", 0) or 0),
        "dreamer_pt": int(pscores.get("dreamer", 0) or 0),
        "total_pulls": total_pulls,
        "night_pulls": night_pulls,
        "expedition_or_cairn": expedition_count + cairn_count,
    }


def evaluate_unlocked_motions(
    state: Any,
    world_store: Any = None,
    diorama_store: Any = None,
) -> list[str]:
    """Evaluates which of the 10 unlockable 3D interaction motions are unlocked."""
    m = _collect_unlock_metrics(state, world_store=world_store, diorama_store=diorama_store)
    rc = m["rarity_counts"]
    existing = set(_get_attr(state, "unlocked_motions", ()) or ()) | set(
        _get_attr(state, "unlocked_solo_actions", ()) or ()
    )

    checks: dict[str, bool] = {
        "starlight_waltz": m["codex_unlocked"] >= 10 or m["rare_plus_hats"] >= 1,
        "cloud_hammock": m["total_pulls"] >= 15,
        "moon_pond_fish": m["fish_unlocked"] >= 5 or m["uncommon_props"] >= 3,
        "kalimba_serenade": m["total_pulls"] >= 30 or rc["Rare"] >= 3,
        "origami_crane": m["archivist_pt"] >= 30 or m["codex_unlocked"] >= 20,
        "tea_ceremony": (rc["Epic"] + rc["Legendary"]) >= 1 or m["dreamer_pt"] >= 30,
        "firefly_jar": m["total_pulls"] >= 50 or m["night_pulls"] >= 5,
        "prism_campfire": m["codex_pct"] >= 50.0 or rc["Epic"] >= 3,
        "aurora_lantern": rc["Legendary"] >= 1,
        "crown_parade": m["codex_pct"] >= 80.0 or rc["Legendary"] >= 2,
    }
    unlocked = [k for k in UNLOCKABLE_MOTION_IDS if checks.get(k, False) or k in existing]
    return unlocked


def evaluate_unlocked_speech_packs(
    state: Any,
    world_store: Any = None,
    diorama_store: Any = None,
    unlocked_motions: Optional[list[str]] = None,
) -> list[str]:
    """Evaluates which of the 4 AI speech tone packs are unlocked."""
    m = _collect_unlock_metrics(state, world_store=world_store, diorama_store=diorama_store)
    rc = m["rarity_counts"]
    motions = set(
        unlocked_motions
        if unlocked_motions is not None
        else evaluate_unlocked_motions(state, world_store=world_store, diorama_store=diorama_store)
    )
    checks: dict[str, bool] = {
        "tone_lucky_oracle": rc["Rare"] >= 5,
        "tone_archivist_pro": m["codex_unlocked"] >= 30,
        "tone_cozy_barista": ("tea_ceremony" in motions) or m["codex_unlocked"] >= 20,
        "tone_royal_fanfare": rc["Legendary"] >= 1,
    }
    return [k for k in AI_SPEECH_PACK_IDS if checks.get(k, False)]


def compute_qol_passives(
    state: Any,
    world_store: Any = None,
    diorama_store: Any = None,
    unlocked_motions: Optional[list[str]] = None,
) -> dict[str, float]:
    """Computes non-combat QoL passives with strict hard caps (09-reward-functional-unlock.md)."""
    m = _collect_unlock_metrics(state, world_store=world_store, diorama_store=diorama_store)
    rc = m["rarity_counts"]
    motions = set(
        unlocked_motions
        if unlocked_motions is not None
        else evaluate_unlocked_motions(state, world_store=world_store, diorama_store=diorama_store)
    )

    # 1. Expedition time reduction (cap -35%)
    exp_speed = 0.0
    if m["codex_unlocked"] >= 10:
        exp_speed += 0.10
    if m["codex_unlocked"] >= 25:
        exp_speed += 0.10
    if m["epic_hat_or_prop"] >= 3:
        exp_speed += 0.10
    if rc["Legendary"] >= 1:
        exp_speed += 0.05
    exp_speed = min(QOL_PASSIVE_CAPS["expedition_speed_pct"], exp_speed)

    # 2. Rare cairn stone probability boost (cap +35%p -> max 80% final)
    stone_boost = 0.0
    if m["expedition_or_cairn"] >= 1:
        stone_boost += 0.10
    if m["codex_unlocked"] >= 20:
        stone_boost += 0.10
    if m["rare_plus_props"] >= 5:
        stone_boost += 0.15
    stone_boost = min(QOL_PASSIVE_CAPS["rare_stone_boost_pct"], stone_boost)

    exp_rare_stone_prob = min(QOL_PASSIVE_CAPS["expedition_rare_stone_prob"], round(stone_boost * 0.75, 4))

    # 3. Micro-event spawn interval reduction (cap -30%)
    micro_freq = 0.0
    if m["codex_unlocked"] >= 15:
        micro_freq += 0.10
    if "firefly_jar" in motions:
        micro_freq += 0.10
    if m["codex_unlocked"] >= 40:
        micro_freq += 0.10
    micro_freq = min(QOL_PASSIVE_CAPS["micro_event_freq_pct"], micro_freq)

    # 4. Expedition bonus star_shard probability (cap 30%)
    shard_bonus = 0.0
    if m["codex_unlocked"] >= 30:
        shard_bonus += 0.15
    if rc["Legendary"] >= 1:
        shard_bonus += 0.15
    shard_bonus = min(QOL_PASSIVE_CAPS["expedition_shard_bonus_prob"], shard_bonus)

    return {
        "expedition_speed_pct": round(exp_speed, 4),
        "rare_stone_boost_pct": round(stone_boost, 4),
        "expedition_rare_stone_prob": round(exp_rare_stone_prob, 4),
        "micro_event_freq_pct": round(micro_freq, 4),
        "expedition_shard_bonus_prob": round(shard_bonus, 4),
    }


def apply_expedition_duration_cap(base_duration_sec: float, speed_pct: float) -> float:
    """Applies expedition speed buff strictly clamped to -35% cap."""
    clamped = min(QOL_PASSIVE_CAPS["expedition_speed_pct"], max(0.0, float(speed_pct or 0.0)))
    return round(max(1.0, float(base_duration_sec) * (1.0 - clamped)), 2)


def apply_rare_stone_prob_cap(base_prob: float, boost_pct: float) -> float:
    """Applies rare cairn stone boost strictly clamped to +35%p and 0.80 hard ceiling."""
    clamped_boost = min(QOL_PASSIVE_CAPS["rare_stone_boost_pct"], max(0.0, float(boost_pct or 0.0)))
    return min(QOL_PASSIVE_CAPS["rare_stone_final_prob_cap"], max(0.0, float(base_prob) + clamped_boost))


def apply_micro_event_delay_cap(base_delay_sec: float, freq_pct: float) -> float:
    """Applies micro-event interval reduction clamped to -30% and 3,600s minimum floor."""
    clamped = min(QOL_PASSIVE_CAPS["micro_event_freq_pct"], max(0.0, float(freq_pct or 0.0)))
    reduced = float(base_delay_sec) * (1.0 - clamped)
    return max(QOL_PASSIVE_CAPS["micro_event_min_delay_sec"], reduced)


def build_gacha_celebration(
    rarity: str,
    item_name: str,
    *,
    persona: str = "balanced",
    is_new: bool = True,
    nickname: str = "",
    unlocked_motions: Optional[list[str]] = None,
    pity_count: int = 0,
) -> Optional[dict[str, Any]]:
    """Builds a persona-aware gacha pull celebration package (None for Common or duplicate Uncommon)."""
    rar = str(rarity or "Common")
    spec = GACHA_CELEBRATION_SPECS.get(rar)
    if spec is None or rar == "Common":
        return None
    if rar == "Uncommon" and not is_new:
        return None

    nick_str = f"{nickname}님" if nickname else "파트너"
    action = spec["action"]
    if rar == "Legendary":
        if unlocked_motions is not None and "crown_parade" not in unlocked_motions:
            action = "HappySpin"

    if rar == "Uncommon":
        text = f"오, 새로운 [{item_name}]이에요! 책상 분위기가 한결 산뜻해졌어요! ◆"
    elif rar == "Rare":
        by_persona = {
            "archivist": f"[희귀 등재] ★ [{item_name}] 확보! 도감에 반짝이는 색인을 추가했어요 📚",
            "caffeine": f"우와아! 보랏빛 대박!! [{item_name}] 기운으로 오늘 집중력 풀충전!! ☕★",
            "dreamer": f"보랏빛 별가루가 내려앉아 [{item_name}]이(가) 찾아왔어요~ ★🌙",
            "clockout_guardian": f"[희귀 보급] ★ [{item_name}] 확보 완료! 오늘 퇴근 운세도 쾌청해요 ⏰",
            "balanced": f"우와~ ★ 희귀 [{item_name}] 획득!! 반짝반짝 너무 예뻐요! ✨",
        }
        text = by_persona.get(persona, by_persona["balanced"])
    elif rar == "Epic":
        by_persona = {
            "archivist": f"[영웅 아카이브] ◈ [{item_name}] 영구 보존 등급 등재 완료! 대단해요! 📚✨",
            "caffeine": f"대박사건!! ◈ [{item_name}] 강림!! 에스프레소 트리플 샷급 텐션 폭발!! ☕🔥",
            "dreamer": f"황금빛 별똥별이 내려앉았어요... [{item_name}]과(와) 함께 꿈결 같은 순간이에요 🌙◈",
            "clockout_guardian": f"[특급 보급] ◈ [{item_name}] 획득! 오늘 칼퇴 운세가 최고조예요! ⏰",
            "balanced": f"우와아!! ◈ 영웅 등급 [{item_name}] 당첨!! 진심으로 축하해요!! 🎉✨",
        }
        text = by_persona.get(persona, by_persona["balanced"])
    else:  # Legendary
        pity_note = f" ({pity_count}회 만의 기적!)" if pity_count > 0 else ""
        text = f"♛ 전설의 순간!! {nick_str}과(와) 함께 뽑은 [{item_name}]을 평생 기억 노트에 새겨둘게요!!{pity_note} ✨"

    return {
        "rarity": rar,
        "item_name": item_name,
        "persona": persona,
        "text": text,
        "action": action,
        "emotion": spec["emotion"],
        "duration_ms": spec["duration_ms"],
        "bond_points": spec["bond_points"],
        "save_memory": spec["save_memory"],
    }


# ---------------------------------------------------------------------------
# v25 Rule-Changing Functional Upgrades (REQ-04.2)
# ---------------------------------------------------------------------------

V25_UPGRADE_IDS: tuple[str, ...] = (
    "auto_harvester",
    "night_expedition_boost",
    "synergy_slot_plus",
    "rare_radar",
    "auto_cairn_stacker",
)

_DEFAULT_V25_UPGRADES: dict[str, dict[str, Any]] = {
    "auto_harvester": {
        "id": "auto_harvester",
        "cost": {"currency": "star_shards", "amount": 15},
        "effect": {"type": "auto_seed_collect_per_hour", "value_per_level": 12},
        "max_level": 3,
    },
    "night_expedition_boost": {
        "id": "night_expedition_boost",
        "cost": {"currency": "star_shards", "amount": 20},
        "effect": {"type": "night_expedition_reward_multiplier", "value_per_level": 0.15},
        "max_level": 3,
    },
    "synergy_slot_plus": {
        "id": "synergy_slot_plus",
        "cost": {"currency": "duplication_tokens", "amount": 12},
        "effect": {"type": "extra_active_synergy_slots", "value_per_level": 1},
        "max_level": 1,
    },
    "rare_radar": {
        "id": "rare_radar",
        "cost": {"currency": "duplication_tokens", "amount": 10},
        "effect": {"type": "rare_visitor_spawn_bonus", "value_per_level": 0.1},
        "max_level": 3,
    },
    "auto_cairn_stacker": {
        "id": "auto_cairn_stacker",
        "cost": {"currency": "star_shards", "amount": 18},
        "effect": {"type": "auto_cairn_daily_stack", "value_per_level": 1},
        "max_level": 2,
    },
}


def _resolve_v25_upgrades_cfg(balance_config: Optional[dict[str, Any]] = None) -> dict[str, dict[str, Any]]:
    if isinstance(balance_config, dict) and isinstance(balance_config.get("upgrades"), dict):
        return balance_config["upgrades"]
    try:
        import json
        from pathlib import Path

        cfg_path = Path(__file__).resolve().parent.parent / "assets" / "data" / "fun_balance_v25.json"
        if cfg_path.exists():
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(data.get("upgrades"), dict):
                return data["upgrades"]
    except Exception:
        pass
    return _DEFAULT_V25_UPGRADES


def get_upgrade_levels(state: Any) -> dict[str, int]:
    """Returns {upgrade_id: level} stored on state.functional_upgrades."""
    raw = _get_attr(state, "functional_upgrades", None)
    if not isinstance(raw, dict):
        raw = {}
        if isinstance(state, dict):
            state["functional_upgrades"] = raw
        elif state is not None:
            setattr(state, "functional_upgrades", raw)
    return {uid: max(0, int(raw.get(uid, 0) or 0)) for uid in V25_UPGRADE_IDS}


def get_upgrade_level(state: Any, upgrade_id: str) -> int:
    return get_upgrade_levels(state).get(str(upgrade_id or ""), 0)


def purchase_functional_upgrade(
    state: Any,
    upgrade_id: str,
    *,
    world_store: Any = None,
    balance_config: Optional[dict[str, Any]] = None,
    event_bus: Any = None,
) -> dict[str, Any]:
    """Unlocks or upgrades one of the 5 v25 functional upgrades using recycle shards/tokens."""
    from gacha.recycle import spend_upgrade_currency

    uid = str(upgrade_id or "").strip()
    cfg_map = _resolve_v25_upgrades_cfg(balance_config)
    spec = cfg_map.get(uid) or _DEFAULT_V25_UPGRADES.get(uid)
    if not spec:
        return {"ok": False, "upgrade_id": uid, "error": "unknown_upgrade"}

    max_level = max(1, int(spec.get("max_level", 1)))
    cur_level = get_upgrade_level(state, uid)
    if cur_level >= max_level:
        return {"ok": False, "upgrade_id": uid, "level": cur_level, "max_level": max_level, "error": "max_level_reached"}

    cost = spec.get("cost") or {}
    currency = str(cost.get("currency", "star_shards"))
    amount = max(0, int(cost.get("amount", 0)))

    if not spend_upgrade_currency(state, currency, amount, world_store=world_store):
        return {
            "ok": False,
            "upgrade_id": uid,
            "level": cur_level,
            "max_level": max_level,
            "currency": currency,
            "cost": amount,
            "error": "insufficient_currency",
        }

    raw = _get_attr(state, "functional_upgrades", None)
    if not isinstance(raw, dict):
        raw = {}
        if isinstance(state, dict):
            state["functional_upgrades"] = raw
        elif state is not None:
            setattr(state, "functional_upgrades", raw)
    new_level = cur_level + 1
    raw[uid] = new_level

    if hasattr(state, "save"):
        state.save()
    if world_store is not None and hasattr(world_store, "save"):
        world_store.save()

    res = {
        "ok": True,
        "upgrade_id": uid,
        "level": new_level,
        "max_level": max_level,
        "currency": currency,
        "cost": amount,
        "effect": dict(spec.get("effect") or {}),
    }
    if event_bus is not None and hasattr(event_bus, "publish"):
        import time

        event_bus.publish(
            "v25.pet_juice_trigger",
            {
                "sfx_key": "new_badge",
                "squash_intensity": 0.75,
                "squash_duration_ms": 360,
                "ts": float(time.time()),
            },
        )
    return res


def get_auto_harvester_seeds_per_hour(
    state: Any,
    balance_config: Optional[dict[str, Any]] = None,
) -> float:
    """Returns passive work seeds collected per hour from auto_harvester upgrade."""
    lvl = get_upgrade_level(state, "auto_harvester")
    if lvl <= 0:
        return 0.0
    spec = _resolve_v25_upgrades_cfg(balance_config).get("auto_harvester", _DEFAULT_V25_UPGRADES["auto_harvester"])
    vpl = float((spec.get("effect") or {}).get("value_per_level", 12))
    return round(lvl * vpl, 4)


def get_night_expedition_multiplier(
    state: Any,
    hour: Optional[int] = None,
    balance_config: Optional[dict[str, Any]] = None,
) -> float:
    """Returns expedition speed/reward multiplier during night hours (20:00~05:00)."""
    import datetime

    hr = datetime.datetime.now().hour if hour is None else (int(hour) % 24)
    if not (hr >= 20 or hr < 5):
        return 1.0
    lvl = get_upgrade_level(state, "night_expedition_boost")
    if lvl <= 0:
        return 1.0
    spec = _resolve_v25_upgrades_cfg(balance_config).get(
        "night_expedition_boost", _DEFAULT_V25_UPGRADES["night_expedition_boost"]
    )
    vpl = float((spec.get("effect") or {}).get("value_per_level", 0.15))
    return round(1.0 + lvl * vpl, 4)


def get_max_active_synergies(
    state: Any,
    balance_config: Optional[dict[str, Any]] = None,
) -> int:
    """Returns max simultaneous synergies (base 2 + synergy_slot_plus upgrade)."""
    from gacha.synergy import MAX_ACTIVE_SYNERGIES

    lvl = get_upgrade_level(state, "synergy_slot_plus")
    if lvl <= 0:
        return MAX_ACTIVE_SYNERGIES
    spec = _resolve_v25_upgrades_cfg(balance_config).get(
        "synergy_slot_plus", _DEFAULT_V25_UPGRADES["synergy_slot_plus"]
    )
    vpl = int((spec.get("effect") or {}).get("value_per_level", 1))
    return MAX_ACTIVE_SYNERGIES + lvl * vpl


def get_rare_radar_bonus(
    state: Any,
    balance_config: Optional[dict[str, Any]] = None,
) -> float:
    """Returns additive rare visitor / hybrid variant discovery probability bonus."""
    lvl = get_upgrade_level(state, "rare_radar")
    if lvl <= 0:
        return 0.0
    spec = _resolve_v25_upgrades_cfg(balance_config).get("rare_radar", _DEFAULT_V25_UPGRADES["rare_radar"])
    vpl = float((spec.get("effect") or {}).get("value_per_level", 0.1))
    return round(lvl * vpl, 4)


def get_auto_cairn_daily_stack(
    state: Any,
    balance_config: Optional[dict[str, Any]] = None,
) -> int:
    """Returns automatic idle cairn stone stacks granted by auto_cairn_stacker."""
    lvl = get_upgrade_level(state, "auto_cairn_stacker")
    if lvl <= 0:
        return 0
    spec = _resolve_v25_upgrades_cfg(balance_config).get(
        "auto_cairn_stacker", _DEFAULT_V25_UPGRADES["auto_cairn_stacker"]
    )
    vpl = int((spec.get("effect") or {}).get("value_per_level", 1))
    return max(0, lvl * vpl)
