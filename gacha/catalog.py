"""5-tier 52-item gacha pool, 78-item unified codex definitions, and Shiny/Variant roll helpers."""

from __future__ import annotations

import random
from typing import Any, Optional

from core.state import (
    CAMP_PROP_CATALOG,
    FISH_CATALOG,
    PET_HAT_CATALOG,
    RARE_STONE_CATALOG,
    VISITOR_GLB_CATALOG,
)

RARITIES: tuple[str, ...] = ("Common", "Uncommon", "Rare", "Epic", "Legendary")

RARITY_META_V2: dict[str, dict[str, Any]] = {
    "Common": {
        "label": "일반",
        "symbol": "●",
        "badge": "● 일반",
        "color": "#F8FAFC",
        "border_color": "#CBD5E1",
        "weight": 55.0,
        "starter_weight": 50.0,
        "shard_refund": 1,
        "overflow_shard_refund": 2,
        "craft_mileage": 1,
        "dupe_xp": 12,
        "direct_cost": 5,
    },
    "Uncommon": {
        "label": "고급",
        "symbol": "◆",
        "badge": "◆ 고급",
        "color": "#38BDF8",
        "border_color": "#38BDF8",
        "weight": 26.0,
        "starter_weight": 28.0,
        "shard_refund": 2,
        "overflow_shard_refund": 3,
        "craft_mileage": 1,
        "dupe_xp": 15,
        "direct_cost": 10,
    },
    "Rare": {
        "label": "희귀",
        "symbol": "★",
        "badge": "★ 희귀",
        "color": "#A78BFA",
        "border_color": "#A78BFA",
        "weight": 13.0,
        "starter_weight": 14.5,
        "shard_refund": 4,
        "overflow_shard_refund": 6,
        "craft_mileage": 2,
        "dupe_xp": 20,
        "direct_cost": 20,
    },
    "Epic": {
        "label": "영웅",
        "symbol": "◈",
        "badge": "◈ 영웅",
        "color": "#F59E0B",
        "border_color": "#F59E0B",
        "weight": 5.0,
        "starter_weight": 6.0,
        "shard_refund": 10,
        "overflow_shard_refund": 15,
        "craft_mileage": 3,
        "dupe_xp": 30,
        "direct_cost": 45,
    },
    "Legendary": {
        "label": "전설",
        "symbol": "♛",
        "badge": "♛ 전설",
        "color": "#FBBF24",
        "border_color": "#FBBF24",
        "weight": 1.0,
        "starter_weight": 1.5,
        "shard_refund": 25,
        "overflow_shard_refund": 38,
        "craft_mileage": 5,
        "dupe_xp": 50,
        "direct_cost": 100,
    },
}

# 3 Shiny / Variant material finishes (08-reward-cosmetic-3d.md)
SHINY_VARIANTS: dict[str, dict[str, Any]] = {
    "pastel_prism": {
        "id": "pastel_prism",
        "name": "파스텔 프리즘",
        "icon": "🌈",
        "weight": 50.0,
        "color": "#F9A8D4",
        "desc": "파스텔 무지개 광택과 프리즘 반사가 감도는 희귀 변이",
    },
    "midnight_neon": {
        "id": "midnight_neon",
        "name": "미드나잇 네온",
        "icon": "💠",
        "weight": 30.0,
        "color": "#22D3EE",
        "desc": "깊은 슬레이트 바탕 위 시안·보라 네온이 발광하는 변이",
    },
    "champagne_gold": {
        "id": "champagne_gold",
        "name": "샴페인 골드",
        "icon": "✨",
        "weight": 20.0,
        "color": "#FFE28F",
        "desc": "24K 샴페인 골드 클리어코트로 마감된 최고급 변이",
    },
}

SHINY_VARIANT_IDS: tuple[str, ...] = tuple(SHINY_VARIANTS.keys())

SHINY_RATES: dict[str, float] = {
    "standard": 0.035,
    "starter": 0.035,
    "craft": 0.040,
    "pickup": 0.050,
}

# ---------------------------------------------------------------------------
# 52-item Gacha Pool (34 existing + 18 new):
#   hats: 20 (13 existing + 7 new)
#   props: 12 (8 existing + 4 new)
#   diorama: 12 (8 existing + 4 new)
#   stones: 8 (5 existing + 3 new)
# ---------------------------------------------------------------------------

HATS_V2: dict[str, dict[str, Any]] = {
    # Existing 13 (excluding "none")
    "leaf_sprout": {"name": "새싹 머리핀", "icon": "🌱", "rarity": "Common", "is_new": False, "theme": "spring", "desc": "귀여운 봄날의 2잎 새싹 핀", "hint": "기본 지급 또는 별빛 캡슐에서 획득"},
    "cozy_beret": {"name": "화가 베레모", "icon": "🎨", "rarity": "Common", "is_new": False, "theme": "cozy", "desc": "포근한 테라코타 감성 베레모", "hint": "25분 집중 달성 또는 별빛 캡슐에서 획득"},
    "camping_cap": {"name": "탐험 모자", "icon": "🧢", "rarity": "Common", "is_new": False, "theme": "cozy", "desc": "야외 발굴과 산책에 어울리는 햇살 캡", "hint": "50분 집중 달성 또는 별빛 캡슐에서 획득"},
    "sakura_hairpin": {"name": "벚꽃 머리핀", "icon": "🌸", "rarity": "Uncommon", "is_new": False, "theme": "spring", "desc": "분홍 꽃잎이 살랑이는 봄바람 머리핀", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "chef_toque": {"name": "파티시에 모자", "icon": "👩‍🍳", "rarity": "Uncommon", "is_new": False, "theme": "cozy", "desc": "달콤한 간식을 굽는 꼬마 요리사 모자", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "flower_wreath": {"name": "들꽃 화관", "icon": "💐", "rarity": "Uncommon", "is_new": False, "theme": "spring", "desc": "향기로운 숲속 들꽃으로 엮은 화관", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "cat_ears": {"name": "고양이 귀 밴드", "icon": "🐱", "rarity": "Rare", "is_new": False, "theme": "cozy", "desc": "쫑긋 움직이는 벨벳 고양이 귀 머리띠", "hint": "별빛 캡슐 또는 별조각 20개 확정 직구"},
    "star_antenna": {"name": "별빛 안테나", "icon": "📡", "rarity": "Rare", "is_new": False, "theme": "scifi", "desc": "반짝이는 별 전파를 수신하는 귀여운 안테나", "hint": "별빛 캡슐 또는 별조각 20개 확정 직구"},
    "wizard_hat": {"name": "별빛 고깔모자", "icon": "🎩", "rarity": "Epic", "is_new": False, "theme": "fantasy", "desc": "반짝이는 별 문양이 수놓인 마법사 모자", "hint": "PC 청소 보상 또는 별빛 캡슐(Epic)"},
    "astronaut_visor": {"name": "우주 비행 헬멧", "icon": "🧑‍🚀", "rarity": "Epic", "is_new": False, "theme": "scifi", "desc": "무중력 별빛 산책용 투명 우주 바이저", "hint": "별빛 캡슐(Epic) 또는 별조각 45개 직구"},
    "dragon_horns": {"name": "아기용 뿔 머리띠", "icon": "🐲", "rarity": "Epic", "is_new": False, "theme": "fantasy", "desc": "에메랄드 빛이 감도는 신비한 용족 뿔", "hint": "별빛 캡슐(Epic) 또는 별조각 45개 직구"},
    "golden_crown": {"name": "미니 왕관", "icon": "👑", "rarity": "Legendary", "is_new": False, "theme": "royal", "desc": "돌탑 완공과 목표 달성을 기념하는 황금 티아라", "hint": "120분 집중/돌탑 완공 또는 별빛 캡슐(Legendary)"},
    "aurora_halo": {"name": "오로라 천사링", "icon": "😇", "rarity": "Legendary", "is_new": False, "theme": "celestial", "desc": "머리 위에서 무지개 오로라가 빛나는 전설 헤일로", "hint": "별빛 캡슐(Legendary) 또는 별조각 100개 직구"},
    # New 7 hats
    "knit_beanie": {"name": "포근 뜨개 비니", "icon": "🧶", "rarity": "Uncommon", "is_new": True, "theme": "winter", "desc": "포근한 니트 직조 패턴과 폼폼이 달린 겨울 비니", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "paper_crown": {"name": "종이별 왕관", "icon": "⭐", "rarity": "Uncommon", "is_new": True, "theme": "cozy", "desc": "파스텔 줄무늬가 아기자기한 종이접기 별 왕관", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "bunny_hood": {"name": "토끼 귀 후드", "icon": "🐰", "rarity": "Rare", "is_new": True, "theme": "cozy", "desc": "살랑살랑 흔들리는 2단 꺾임 토끼 귀 후드", "hint": "별빛 캡슐 또는 별조각 20개 확정 직구"},
    "autumn_beret": {"name": "단풍잎 베레모", "icon": "🍁", "rarity": "Rare", "is_new": True, "theme": "autumn", "desc": "붉게 빛나는 단풍잎 브로치가 달린 가을 베레모", "hint": "별빛 캡슐 또는 별조각 20개 확정 직구"},
    "snowflake_tiara": {"name": "눈꽃 결정 티아라", "icon": "❄️", "rarity": "Epic", "is_new": True, "theme": "winter", "desc": "육각 눈꽃 결정과 냉기 오라가 맴도는 겨울 티아라", "hint": "별빛 캡슐(Epic) 또는 픽업 배너"},
    "cyber_headset": {"name": "네온 고양이 헤드셋", "icon": "🎧", "rarity": "Epic", "is_new": True, "theme": "cyberpunk", "desc": "시안·마젠타 네온 펄스가 빛나는 고양이 귀 헤드셋", "hint": "별빛 캡슐(Epic) 또는 픽업 배너"},
    "celestial_orrery": {"name": "천체 오러리 왕관", "icon": "🪐", "rarity": "Legendary", "is_new": True, "theme": "celestial", "desc": "머리 위에서 이중 행성 고리가 자전하는 전설의 천체 왕관", "hint": "별빛 캡슐(Legendary) 또는 픽업 배너"},
}

PROPS_V2: dict[str, dict[str, Any]] = {
    # Existing 8
    "potted_plant": {"name": "미니 화분", "icon": "🪴", "rarity": "Common", "is_new": False, "theme": "cozy", "desc": "작업표시줄 구석을 싱그럽게 밝혀주는 다육이 화분", "hint": "기본 지급 또는 별빛 캡슐에서 획득"},
    "warm_teacup": {"name": "따스한 찻잔", "icon": "🍵", "rarity": "Common", "is_new": False, "theme": "cozy", "desc": "김이 모락모락 피어오르는 허브티 머그", "hint": "25분 집중/메일 확인 또는 별빛 캡슐"},
    "snack_plate": {"name": "간식 바구니", "icon": "🧺", "rarity": "Uncommon", "is_new": False, "theme": "cozy", "desc": "동물 손님을 불러모으는 달콤한 피크닉 바구니", "hint": "120분 집중 또는 별빛 캡슐(Uncommon)"},
    "mini_bonsai": {"name": "미니 분재 소나무", "icon": "🌲", "rarity": "Uncommon", "is_new": False, "theme": "cozy", "desc": "차분한 집중 기운을 돋우는 수제 소나무 분재", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "camp_lantern": {"name": "캠핑 랜턴", "icon": "🏮", "rarity": "Rare", "is_new": False, "theme": "cozy", "desc": "밤 작업 때도 은은하게 켜지는 미니 랜턴", "hint": "50분 집중/PC 청소 또는 별빛 캡슐(Rare)"},
    "music_box": {"name": "태엽 오르골", "icon": "🎶", "rarity": "Epic", "is_new": False, "theme": "fantasy", "desc": "맑은 음표가 감도는 클래식 원목 오르골", "hint": "별빛 캡슐(Epic) 또는 별조각 45개 직구"},
    "star_telescope": {"name": "별빛 망원경", "icon": "🔭", "rarity": "Epic", "is_new": False, "theme": "scifi", "desc": "밤하늘과 우주 손님의 신호를 포착하는 황동 망원경", "hint": "별빛 캡슐(Epic) 또는 별조각 45개 직구"},
    "golden_fountain": {"name": "황금 요정 분수", "icon": "⛲", "rarity": "Legendary", "is_new": False, "theme": "royal", "desc": "영롱한 물방울과 행운이 솟아나는 전설의 미니 분수", "hint": "별빛 캡슐(Legendary) 또는 별조각 100개 직구"},
    # New 4 props
    "wooden_windchime": {"name": "원목 여름 풍경", "icon": "🎐", "rarity": "Uncommon", "is_new": True, "theme": "summer", "desc": "여름 바람에 살랑이며 맑은 소리를 내는 원목 유리 풍경", "hint": "별빛 캡슐 또는 별조각 10개 확정 직구"},
    "cherry_blossom_lamp": {"name": "벚꽃 가지 램프", "icon": "🌸", "rarity": "Rare", "is_new": True, "theme": "spring", "desc": "분홍빛 꽃봉오리 5송이가 은은하게 빛나는 봄 램프", "hint": "별빛 캡슐 또는 별조각 20개 확정 직구"},
    "snowglobe_shrine": {"name": "겨울 스노우볼", "icon": "🔮", "rarity": "Epic", "is_new": True, "theme": "winter", "desc": "투명 유리 돔 안에서 눈송이가 천천히 공전하는 스노우볼", "hint": "별빛 캡슐(Epic) 또는 픽업 배너"},
    "aurora_prism_tree": {"name": "오로라 수정 나무", "icon": "🌳", "rarity": "Legendary", "is_new": True, "theme": "celestial", "desc": "결정질 잎사귀와 무지개 스파클이 피어오르는 전설의 수정 나무", "hint": "별빛 캡슐(Legendary) 또는 픽업 배너"},
}

DIORAMAS_V2: dict[str, dict[str, Any]] = {
    # Existing 8
    "plush_cushion": {"name": "푹신한 구름 방석", "icon": "🛋️", "rarity": "Common", "is_new": False, "cost_blueprints": 0, "fav_persona": "balanced", "desc": "펫이 올라앉아 동글동글 휴식을 취하는 포근한 코너 방석", "hint": "기본 지급 코너 디오라마"},
    "cozy_hammock": {"name": "구름 해먹", "icon": "🛏️", "rarity": "Uncommon", "is_new": False, "cost_blueprints": 1, "fav_persona": "dreamer", "desc": "살랑살랑 흔들리며 달콤한 낮잠을 자는 코너 해먹", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐"},
    "espresso_station": {"name": "미니 커피머신", "icon": "☕", "rarity": "Uncommon", "is_new": False, "cost_blueprints": 1, "fav_persona": "caffeine", "desc": "모락모락 김이 피어오르며 에스프레소를 추출하는 바리스타 코너", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐"},
    "watering_planter": {"name": "미니 화분 정원", "icon": "🪴", "rarity": "Uncommon", "is_new": False, "cost_blueprints": 1, "fav_persona": "clockout_guardian", "desc": "물뿌리개로 물을 주면 분홍 꽃봉오리가 활짝 피어나는 화분", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐"},
    "corner_telescope": {"name": "작은 별 망원경", "icon": "🔭", "rarity": "Rare", "is_new": False, "cost_blueprints": 1, "fav_persona": "dreamer", "desc": "경통을 돌리며 밤하늘과 별자리를 관측하는 황동 망원경", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐"},
    "mini_study_desk": {"name": "작은 서재 책상", "icon": "📚", "rarity": "Rare", "is_new": False, "cost_blueprints": 2, "fav_persona": "archivist", "desc": "황동 스탠드를 켜고 탐험 일지와 도감을 정리하는 미니 책상", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐"},
    "starlight_lamp": {"name": "야광 별 램프", "icon": "🌟", "rarity": "Epic", "is_new": False, "cost_blueprints": 2, "fav_persona": "dreamer", "desc": "빙글빙글 도는 별빛 고리로 책상 구석을 은은하게 비추는 램프", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐(Epic)"},
    "fishing_pond": {"name": "미니 낚시 연못", "icon": "🐟", "rarity": "Epic", "is_new": False, "cost_blueprints": 2, "fav_persona": "clockout_guardian", "desc": "주황빛 잉어가 폴짝 뛰어오르는 고요한 돌테두리 연못", "hint": "고대 도면 서고 탐험(설계도) 또는 별빛 캡슐(Epic)"},
    # New 4 dioramas
    "record_player": {"name": "레트로 턴테이블", "icon": "📀", "rarity": "Rare", "is_new": True, "cost_blueprints": 1, "fav_persona": "caffeine", "desc": "회전하는 LP판과 음표 링이 감도는 감성 턴테이블", "hint": "별빛 캡슐(Rare) 또는 설계도 제작"},
    "kotatsu_table": {"name": "따스한 코타츠", "icon": "🍊", "rarity": "Epic", "is_new": True, "cost_blueprints": 2, "fav_persona": "clockout_guardian", "desc": "귤 바구니와 포근한 주황 온기가 감도는 겨울 코타츠", "hint": "별빛 캡슐(Epic) 또는 설계도 제작"},
    "terrarium_dome": {"name": "요정 이끼 테라리움", "icon": "🌿", "rarity": "Epic", "is_new": True, "cost_blueprints": 2, "fav_persona": "archivist", "desc": "유리 돔 안으로 반딧불이 3마리가 공전하는 숲속 테라리움", "hint": "별빛 캡슐(Epic) 또는 설계도 제작"},
    "moonlight_gazebo": {"name": "달빛 정자 미니어처", "icon": "🌙", "rarity": "Legendary", "is_new": True, "cost_blueprints": 3, "fav_persona": "dreamer", "desc": "부유하는 초승달과 프리즘 기둥이 빛나는 전설의 달빛 정자", "hint": "별빛 캡슐(Legendary) 또는 픽업 배너"},
}

STONES_V2: dict[str, dict[str, Any]] = {
    # Existing 5
    "rose_riverstone": {"name": "장미 조약돌", "icon": "🌸", "rarity": "Common", "is_new": False, "color": "#fda4af", "desc": "메일 확인과 꾸준한 일상 교감에서 얻은 따스한 돌", "hint": "메일 정리 또는 집중 리듬 채굴 · 별빛 캡슐"},
    "moss_agate": {"name": "초록 이끼돌", "icon": "🌿", "rarity": "Uncommon", "is_new": False, "color": "#6ee7b7", "desc": "50분 몰입 후 숲의 온기를 머금은 이끼 조약돌", "hint": "50분 집중 채굴 또는 별빛 캡슐"},
    "crystal_quartz": {"name": "투명 크리스탈석", "icon": "💎", "rarity": "Rare", "is_new": False, "color": "#bae6fd", "desc": "25분 집중 리듬으로 맑게 벼려낸 수정 원석", "hint": "25분 집중 채굴 또는 별빛 캡슐"},
    "golden_pebble": {"name": "황금 조약돌", "icon": "✨", "rarity": "Epic", "is_new": False, "color": "#fde047", "desc": "하루 목표 달성이나 칼퇴근 완공으로 빛나는 행운석", "hint": "120분 집중/돌탑 완공 또는 별빛 캡슐(Epic)"},
    "starlight_opal": {"name": "별빛 오팔석", "icon": "🔮", "rarity": "Epic", "is_new": False, "color": "#c4b5fd", "desc": "PC 청소와 부지런한 손길로 찾아낸 오팔 원석", "hint": "PC 청소 또는 별빛 캡슐(Epic)"},
    # New 3 stones
    "amber_fossil": {"name": "호박 화석석", "icon": "🟠", "rarity": "Rare", "is_new": True, "color": "#f59e0b", "desc": "반투명 호박빛 결정 속에 고대 나뭇잎이 잠든 원석", "hint": "돌탑 채굴 또는 별빛 캡슐(Rare)"},
    "aurora_fluorite": {"name": "오로라 형석", "icon": "💠", "rarity": "Epic", "is_new": True, "color": "#38bdf8", "desc": "보라와 시안이 그라데이션으로 발광하는 다면체 형석", "hint": "돌탑 채굴 또는 별빛 캡슐(Epic)"},
    "celestial_meteorite": {"name": "별똥별 운석", "icon": "☄️", "rarity": "Legendary", "is_new": True, "color": "#fbbf24", "desc": "다크 메탈릭 코어에 황금빛 맥이 흐르는 전설의 운석", "hint": "돌탑 채굴 또는 별빛 캡슐(Legendary)"},
}

NEW_ITEM_IDS_BY_KIND: dict[str, tuple[str, ...]] = {
    "hat": tuple(k for k, v in HATS_V2.items() if v["is_new"]),
    "prop": tuple(k for k, v in PROPS_V2.items() if v["is_new"]),
    "diorama": tuple(k for k, v in DIORAMAS_V2.items() if v["is_new"]),
    "stone": tuple(k for k, v in STONES_V2.items() if v["is_new"]),
}

NEW_ITEM_IDS: tuple[str, ...] = tuple(
    key for keys in NEW_ITEM_IDS_BY_KIND.values() for key in keys
)

# Featured pickup pool (new high-tier seasonal/celestial items for 50/50 pickup banner)
PICKUP_FEATURED_BY_RARITY: dict[str, tuple[str, ...]] = {
    "Legendary": ("hat:celestial_orrery", "prop:aurora_prism_tree", "diorama:moonlight_gazebo", "stone:celestial_meteorite"),
    "Epic": ("hat:snowflake_tiara", "hat:cyber_headset", "prop:snowglobe_shrine", "diorama:kotatsu_table", "diorama:terrarium_dome", "stone:aurora_fluorite"),
    "Rare": ("hat:bunny_hood", "hat:autumn_beret", "prop:cherry_blossom_lamp", "diorama:record_player", "stone:amber_fossil"),
}


def item_uid(kind: str, key: str) -> str:
    """Canonical namespaced identifier: '{kind}:{key}'."""
    k = str(kind or "").strip().lower()
    if k == "hats":
        k = "hat"
    elif k == "props":
        k = "prop"
    elif k == "dioramas":
        k = "diorama"
    elif k == "stones":
        k = "stone"
    elif k == "visitors":
        k = "visitor"
    return f"{k}:{str(key or '').strip()}"


def parse_item_uid(uid: str) -> tuple[str, str]:
    raw = str(uid or "").strip()
    if ":" in raw:
        kind, key = raw.split(":", 1)
        return kind.strip().lower(), key.strip()
    # Fallback search by bare key across gacha catalogs
    if raw in HATS_V2:
        return "hat", raw
    if raw in PROPS_V2:
        return "prop", raw
    if raw in DIORAMAS_V2:
        return "diorama", raw
    if raw in STONES_V2:
        return "stone", raw
    if raw in FISH_CATALOG:
        return "fish", raw
    return "unknown", raw


def _build_gacha_catalog() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    sources = (
        ("hat", "hats", HATS_V2),
        ("prop", "props", PROPS_V2),
        ("diorama", "diorama", DIORAMAS_V2),
        ("stone", "stones", STONES_V2),
    )
    for kind, category, table in sources:
        for key, spec in table.items():
            uid = item_uid(kind, key)
            rarity = str(spec["rarity"])
            rmeta = RARITY_META_V2[rarity]
            out[uid] = {
                "uid": uid,
                "kind": kind,
                "category": category,
                "key": key,
                "name": spec["name"],
                "icon": spec["icon"],
                "rarity": rarity,
                "rarity_symbol": rmeta["symbol"],
                "rarity_color": rmeta["color"],
                "is_new": bool(spec.get("is_new", False)),
                "desc": spec.get("desc", ""),
                "hint": spec.get("hint", "별빛 캡슐에서 획득"),
                "shiny_eligible": kind in ("hat", "prop", "diorama"),
                "meta": dict(spec),
            }
    return out


GACHA_CATALOG: dict[str, dict[str, Any]] = _build_gacha_catalog()

def sync_legacy_catalogs() -> None:
    """No-op hook kept for API compatibility; legacy core.state catalogs stay untouched for v17-v23."""
    return None


def get_item(uid_or_key: str, kind: Optional[str] = None) -> Optional[dict[str, Any]]:
    if kind:
        uid = item_uid(kind, uid_or_key)
        return GACHA_CATALOG.get(uid)
    raw = str(uid_or_key or "").strip()
    if raw in GACHA_CATALOG:
        return GACHA_CATALOG[raw]
    inferred_kind, key = parse_item_uid(raw)
    return GACHA_CATALOG.get(item_uid(inferred_kind, key))


def get_pool(
    banner_id: str = "standard",
    rarity: Optional[str] = None,
    kind: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Returns gacha items filtered by optional rarity and kind, tagging pickup featured items."""
    bid = str(banner_id or "standard").strip().lower()
    is_pickup = bid.startswith("pickup")
    featured_kind = bid.split("_", 1)[1] if (is_pickup and "_" in bid) else None
    featured_uids = {u for uids in PICKUP_FEATURED_BY_RARITY.values() for u in uids}

    items: list[dict[str, Any]] = []
    for raw in GACHA_CATALOG.values():
        if rarity is not None and raw["rarity"] != rarity:
            continue
        if kind is not None:
            norm_k = item_uid(kind, "x").split(":", 1)[0]
            if raw["kind"] != norm_k:
                continue
        entry = dict(raw)
        if is_pickup:
            if featured_kind:
                entry["featured"] = (entry["kind"] == featured_kind) and (entry["is_new"] or entry["uid"] in featured_uids)
            else:
                entry["featured"] = entry["uid"] in featured_uids
        else:
            entry["featured"] = False
        items.append(entry)
    return items


def get_pool_by_rarity(rarity: str, banner_id: str = "standard") -> list[dict[str, Any]]:
    return get_pool(banner_id=banner_id, rarity=rarity)


def get_pickup_featured(rarity: Optional[str] = None, banner_id: str = "pickup") -> list[dict[str, Any]]:
    if rarity is not None:
        uids = PICKUP_FEATURED_BY_RARITY.get(rarity, ())
        return [GACHA_CATALOG[u] for u in uids if u in GACHA_CATALOG]
    out: list[dict[str, Any]] = []
    for uids in PICKUP_FEATURED_BY_RARITY.values():
        for u in uids:
            if u in GACHA_CATALOG:
                out.append(GACHA_CATALOG[u])
    return out


def roll_shiny_variant(
    banner_id: str = "standard",
    rng: Optional[random.Random] = None,
    item_kind: Optional[str] = None,
) -> Optional[str]:
    """Independently rolls Shiny/Variant finish (3.5% standard/starter, 4.0% craft, 5.0% pickup)."""
    if item_kind is not None and item_kind not in ("hat", "prop", "diorama"):
        return None
    r = rng if rng is not None else random
    bid = str(banner_id or "standard").strip().lower()
    if bid.startswith("pickup"):
        rate = SHINY_RATES["pickup"]
    else:
        rate = SHINY_RATES.get(bid, SHINY_RATES["standard"])
    if r.random() >= rate:
        return None
    keys = list(SHINY_VARIANTS.keys())
    weights = [float(SHINY_VARIANTS[k]["weight"]) for k in keys]
    return r.choices(keys, weights=weights, k=1)[0]


def get_shiny_variant_meta(variant_id: str) -> Optional[dict[str, Any]]:
    return SHINY_VARIANTS.get(str(variant_id or "").strip())


def get_all_codex_items() -> dict[str, dict[str, Any]]:
    """Returns all 78 unified codex entries (52 gacha + 12 fish + 14 visitors)."""
    items = dict(GACHA_CATALOG)
    for fk, fspec in FISH_CATALOG.items():
        uid = item_uid("fish", fk)
        rar = str(fspec.get("rarity", "Common"))
        if rar not in RARITY_META_V2:
            rar = "Common"
        rmeta = RARITY_META_V2[rar]
        items[uid] = {
            "uid": uid,
            "kind": "fish",
            "category": "fish",
            "key": fk,
            "name": fspec["name"],
            "icon": fspec["icon"],
            "rarity": rar,
            "rarity_symbol": rmeta["symbol"],
            "rarity_color": rmeta["color"],
            "is_new": False,
            "desc": f"{fspec['name']} 어항 컬렉션",
            "hint": "어항 물고기 낚시 및 집중 보상으로 획득",
            "shiny_eligible": False,
            "meta": dict(fspec),
        }
    for vspec in VISITOR_GLB_CATALOG:
        vfile = str(vspec["file"])
        uid = item_uid("visitor", vfile)
        rar = str(vspec.get("rarity", "Common"))
        if rar not in RARITY_META_V2:
            rar = "Common"
        rmeta = RARITY_META_V2[rar]
        items[uid] = {
            "uid": uid,
            "kind": "visitor",
            "category": "visitors",
            "key": vfile,
            "name": vspec["name"],
            "icon": vspec["icon"],
            "rarity": rar,
            "rarity_symbol": rmeta["symbol"],
            "rarity_color": rmeta["color"],
            "is_new": False,
            "desc": vspec.get("line", ""),
            "hint": vspec.get("hint", "쉼터 소품을 배치하면 놀러 와요."),
            "shiny_eligible": False,
            "meta": dict(vspec),
        }
    return items
