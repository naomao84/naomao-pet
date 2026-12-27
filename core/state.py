"""Persistent preferences, state enum, ambient collection catalogs, and zero-penalty progression state."""

from __future__ import annotations

import json
import os
import random
import sys
import time
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Any, Optional

from core.runtime import CONFIG_FILE_PATH, DATA_DIR

RAON_DEFAULT_URL = "https://raon-api.krafton.ai/v1/chat/completions"
RAON_DEFAULT_MODEL = "raon-1-mini"
RAON_DEFAULT_API_KEY = os.environ.get("PPONG_LLM_API_KEY", "")
_LEGACY_LLM_URLS = {"", "http://localhost:8080/v1/chat/completions"}

AMBIENT_SAVE_FILE = "pet_ambient_save.json"
LEGACY_RPG_SAVE_FILE = "pet_rpg_save.json"

WORLDVIEW_INFO = {
    "cozy": {
        "label": "코지 힐링 쉼터",
        "accent": "#34d399",
        "desc": "따스한 햇살과 풀내음 가득한 평화로운 바탕화면 쉼터",
    },
    "fantasy": {
        "label": "동화 숲속 산책길",
        "accent": "#a78bfa",
        "desc": "반짝이는 이슬과 요정 가루가 날리는 아늑한 숲길",
    },
    "cyberpunk": {
        "label": "네온 야근 카페",
        "accent": "#22d3ee",
        "desc": "잔잔한 네온 불빛이 비치는 심야 코딩 아지트",
    },
    "scifi": {
        "label": "별빛 관측 테라스",
        "accent": "#38bdf8",
        "desc": "은하수 별빛이 반짝이는 조용한 궤도 테라스",
    },
}

RARE_STONE_CATALOG: dict[str, dict[str, str]] = {
    "crystal_quartz": {"name": "투명 크리스탈석", "icon": "💎", "color": "#bae6fd", "desc": "25분 집중 리듬으로 맑게 벼려낸 수정 원석"},
    "moss_agate": {"name": "초록 이끼돌", "icon": "🌿", "color": "#6ee7b7", "desc": "50분 몰입 후 숲의 온기를 머금은 이끼 조약돌"},
    "golden_pebble": {"name": "황금 조약돌", "icon": "✨", "color": "#fde047", "desc": "하루 목표 달성이나 칼퇴근 완공으로 빛나는 행운석"},
    "starlight_opal": {"name": "별빛 오팔석", "icon": "🔮", "color": "#c4b5fd", "desc": "PC 청소와 부지런한 손길로 찾아낸 오팔 원석"},
    "rose_riverstone": {"name": "장미 조약돌", "icon": "🌸", "color": "#fda4af", "desc": "메일 확인과 꾸준한 일상 교감에서 얻은 따스한 돌"},
}

RARITY_META: dict[str, dict[str, Any]] = {
    "Common": {"label": "일반", "badge": "⚪ 일반", "shard_refund": 1, "weight": 76.5},
    "Rare": {"label": "희귀", "badge": "🔵 희귀", "shard_refund": 1, "weight": 18.0},
    "Epic": {"label": "영웅", "badge": "🟣 영웅", "shard_refund": 2, "weight": 4.8},
    "Legendary": {"label": "전설", "badge": "🟡 전설", "shard_refund": 3, "weight": 0.7},
}

RARITY_META_V2: dict[str, dict[str, Any]] = {
    "Common": {
        "label": "일반",
        "symbol": "●",
        "color": "#F8FAFC",
        "border_color": "#CBD5E1",
        "badge": "● 일반",
        "weight": 55.0,
        "starter_weight": 50.0,
        "shard_refund": 1,
        "direct_cost": 5,
        "legacy_tier": "Common",
    },
    "Uncommon": {
        "label": "고급",
        "symbol": "◆",
        "color": "#38BDF8",
        "border_color": "#38BDF8",
        "badge": "◆ 고급",
        "weight": 26.0,
        "starter_weight": 28.0,
        "shard_refund": 2,
        "direct_cost": 10,
        "legacy_tier": "Common",
    },
    "Rare": {
        "label": "희귀",
        "symbol": "★",
        "color": "#A78BFA",
        "border_color": "#A78BFA",
        "badge": "★ 희귀",
        "weight": 13.0,
        "starter_weight": 14.5,
        "shard_refund": 4,
        "direct_cost": 20,
        "legacy_tier": "Rare",
    },
    "Epic": {
        "label": "영웅",
        "symbol": "◈",
        "color": "#F59E0B",
        "border_color": "#F59E0B",
        "badge": "◈ 영웅",
        "weight": 5.0,
        "starter_weight": 6.0,
        "shard_refund": 10,
        "direct_cost": 45,
        "legacy_tier": "Epic",
    },
    "Legendary": {
        "label": "전설",
        "symbol": "♛",
        "color": "#FBBF24",
        "border_color": "#FBBF24",
        "badge": "♛ 전설",
        "weight": 1.0,
        "starter_weight": 1.5,
        "shard_refund": 25,
        "direct_cost": 100,
        "legacy_tier": "Legendary",
    },
}

LEGACY_TO_V2_RARITY: dict[str, str] = {
    "Common": "Common",
    "Uncommon": "Uncommon",
    "Rare": "Rare",
    "Epic": "Epic",
    "Legendary": "Legendary",
}


def normalize_rarity_v2(rarity: str) -> str:
    """Normalizes legacy 4-tier or v2 5-tier rarity keys into RARITY_META_V2."""
    key = str(rarity or "Common").strip().capitalize()
    return LEGACY_TO_V2_RARITY.get(key, "Common")


def rarity_to_legacy_tier(rarity: str) -> str:
    """Maps a 5-tier rarity back to the legacy 4-tier RARITY_META key."""
    v2 = normalize_rarity_v2(rarity)
    return str(RARITY_META_V2.get(v2, RARITY_META_V2["Common"])["legacy_tier"])


def _is_known_gacha_key(kind: str, key: str) -> bool:
    """Checks whether {kind}:{key} exists in gacha.catalog.GACHA_CATALOG if installed."""
    if not key:
        return False
    try:
        from gacha import catalog as _gacha_catalog  # type: ignore

        cat = getattr(_gacha_catalog, "GACHA_CATALOG", None)
        if isinstance(cat, dict) and f"{kind}:{key}" in cat:
            return True
    except Exception:
        pass
    return False

CAMP_PROP_CATALOG: dict[str, dict[str, str]] = {
    "potted_plant": {"name": "미니 화분", "icon": "🪴", "rarity": "Common", "desc": "작업표시줄 구석을 싱그럽게 밝혀주는 다육이 화분"},
    "warm_teacup": {"name": "따스한 찻잔", "icon": "🍵", "rarity": "Common", "desc": "김이 모락모락 피어오르는 허브티 머그"},
    "snack_plate": {"name": "간식 바구니", "icon": "🧺", "rarity": "Common", "desc": "동물 손님을 불러모으는 달콤한 피크닉 바구니"},
    "camp_lantern": {"name": "캠핑 랜턴", "icon": "🏮", "rarity": "Rare", "desc": "밤 작업 때도 은은하게 켜지는 미니 랜턴"},
    "mini_bonsai": {"name": "미니 분재 소나무", "icon": "🌲", "rarity": "Rare", "desc": "차분한 집중 기운을 돋우는 수제 소나무 분재"},
    "music_box": {"name": "태엽 오르골", "icon": "🎶", "rarity": "Epic", "desc": "맑은 음표가 감도는 클래식 원목 오르골"},
    "star_telescope": {"name": "별빛 망원경", "icon": "🔭", "rarity": "Epic", "desc": "밤하늘과 우주 손님의 신호를 포착하는 황동 망원경"},
    "golden_fountain": {"name": "황금 요정 분수", "icon": "⛲", "rarity": "Legendary", "desc": "영롱한 물방울과 행운이 솟아나는 전설의 미니 분수"},
}

PET_HAT_CATALOG: dict[str, dict[str, str]] = {
    "none": {"name": "모자 벗기", "icon": "🦄", "rarity": "Common", "desc": "기본 순정 모습"},
    "leaf_sprout": {"name": "새싹 머리핀", "icon": "🌱", "rarity": "Common", "desc": "귀여운 봄날의 2잎 새싹 핀"},
    "cozy_beret": {"name": "화가 베레모", "icon": "🎨", "rarity": "Common", "desc": "포근한 테라코타 감성 베레모"},
    "camping_cap": {"name": "탐험 모자", "icon": "🧢", "rarity": "Common", "desc": "야외 발굴과 산책에 어울리는 햇살 캡"},
    "sakura_hairpin": {"name": "벚꽃 머리핀", "icon": "🌸", "rarity": "Common", "desc": "분홍 꽃잎이 살랑이는 봄바람 머리핀"},
    "cat_ears": {"name": "고양이 귀 밴드", "icon": "🐱", "rarity": "Rare", "desc": "쫑긋 움직이는 벨벳 고양이 귀 머리띠"},
    "chef_toque": {"name": "파티시에 모자", "icon": "👩‍🍳", "rarity": "Rare", "desc": "달콤한 간식을 굽는 꼬마 요리사 모자"},
    "flower_wreath": {"name": "들꽃 화관", "icon": "💐", "rarity": "Rare", "desc": "향기로운 숲속 들꽃으로 엮은 화관"},
    "star_antenna": {"name": "별빛 안테나", "icon": "📡", "rarity": "Rare", "desc": "반짝이는 별 전파를 수신하는 귀여운 안테나"},
    "wizard_hat": {"name": "별빛 고깔모자", "icon": "🎩", "rarity": "Epic", "desc": "반짝이는 별 문양이 수놓인 마법사 모자"},
    "astronaut_visor": {"name": "우주 비행 헬멧", "icon": "🧑‍🚀", "rarity": "Epic", "desc": "무중력 별빛 산책용 투명 우주 바이저"},
    "dragon_horns": {"name": "아기용 뿔 머리띠", "icon": "🐲", "rarity": "Epic", "desc": "에메랄드 빛이 감도는 신비한 용족 뿔"},
    "golden_crown": {"name": "미니 왕관", "icon": "👑", "rarity": "Legendary", "desc": "돌탑 완공과 목표 달성을 기념하는 황금 티아라"},
    "aurora_halo": {"name": "오로라 천사링", "icon": "😇", "rarity": "Legendary", "desc": "머리 위에서 무지개 오로라가 빛나는 전설 헤일로"},
}

TREASURE_CATALOG: dict[str, dict[str, str]] = {
    "mystery_box": {"name": "수상한 상자", "icon": "📦", "desc": "펫이 바탕화면 바닥을 파서 찾아낸 귀여운 보물 상자"},
    "lost_note": {"name": "응원 쪽지", "icon": "💌", "desc": "기분 좋은 응원 한마디가 적힌 접힌 종이 쪽지"},
    "shiny_shard": {"name": "반짝이는 별조각", "icon": "✨", "desc": "3개를 모으면 아직 없는 최고등급 모자·소품으로 100% 교환해 주는 마법 조각"},
}

FISH_CATALOG: dict[str, dict[str, Any]] = {
    "killifish":         {"name": "주황 송사리",     "icon": "🐟", "rarity": "Common",    "color": "#fb923c", "accent": "#fed7aa", "size": 0.90},
    "goldfish":          {"name": "복주머니 금붕어", "icon": "🐠", "rarity": "Common",    "color": "#ef4444", "accent": "#fde047", "size": 1.05},
    "neon_tetra":        {"name": "네온 테트라",     "icon": "🐟", "rarity": "Common",    "color": "#38bdf8", "accent": "#f43f5e", "size": 0.85},
    "glass_shrimp":      {"name": "유리 새우",       "icon": "🦐", "rarity": "Common",    "color": "#e2e8f0", "accent": "#fca5a5", "size": 0.82},
    "koi_calico":        {"name": "삼색 비단잉어",   "icon": "🎏", "rarity": "Rare",      "color": "#f97316", "accent": "#ffffff", "size": 1.18},
    "moon_betta":        {"name": "달빛 베타",       "icon": "🐠", "rarity": "Rare",      "color": "#818cf8", "accent": "#c4b5fd", "size": 1.08},
    "pearl_scale":       {"name": "진주비늘 붕어",   "icon": "🐡", "rarity": "Rare",      "color": "#fde047", "accent": "#fffbeb", "size": 1.06},
    "coral_seahorse":    {"name": "산호 해마",       "icon": "🪸", "rarity": "Rare",      "color": "#f472b6", "accent": "#fbcfe8", "size": 0.96},
    "starlight_jelly":   {"name": "별빛 해파리",     "icon": "🪼", "rarity": "Epic",      "color": "#c084fc", "accent": "#e9d5ff", "size": 1.10},
    "rainbow_carp":      {"name": "무지개 잉어",     "icon": "🌈", "rarity": "Epic",      "color": "#34d399", "accent": "#fde047", "size": 1.22},
    "crystal_turtle":    {"name": "수정 꼬마거북",   "icon": "🐢", "rarity": "Epic",      "color": "#67e8f9", "accent": "#a7f3d0", "size": 1.15},
    "celestial_arowana": {"name": "전설의 별빛용어", "icon": "🐉", "rarity": "Legendary", "color": "#facc15", "accent": "#fef08a", "size": 1.32},
}

# All 14 GLBs under assets/models/ mapped as peaceful surprise visitors with Neko-Atsume attraction hints
VISITOR_GLB_CATALOG: list[dict[str, Any]] = [
    {"file": "Fox.glb", "name": "여우 손님", "icon": "🦊", "rarity": "Common", "fav_prop": "camp_lantern", "hint": "캠핑 랜턴의 포근한 불빛 냄새를 따라 놀러 와요.", "gift": "단풍잎 브로치", "line": "폴짝! 쉼터 냄새가 포근해서 잠깐 쉬러 왔어요~", "lazy_heavy": False},
    {"file": "Duck.glb", "name": "노란 오리", "icon": "🦆", "rarity": "Common", "fav_prop": "potted_plant", "hint": "싱그러운 미니 화분 근처에서 경쾌한 타자 소리가 날 때 찾아와요.", "gift": "물수제비 돌", "line": "꽥! 오늘 타자 치는 소리가 경쾌해서 놀러 왔어요!", "lazy_heavy": False},
    {"file": "Flamingo.glb", "name": "분홍 플라밍고", "icon": "🦩", "rarity": "Epic", "fav_prop": "golden_fountain", "hint": "반짝이는 분수 물방울이나 다과 자리에 우아하게 나타나요.", "gift": "산호빛 깃털", "line": "우아하게 한 발로 서서 응원 중이에요~ ✨", "lazy_heavy": False},
    {"file": "Parrot.glb", "name": "무지개 앵무새", "icon": "🦜", "rarity": "Rare", "fav_prop": "music_box", "hint": "태엽 오르골의 맑은 멜로디가 흐를 때 날아와요.", "gift": "음표 열매", "line": "짹짹! 잠깐 기지개 한 번 펴고 가는 건 어때요?", "lazy_heavy": False},
    {"file": "Stork.glb", "name": "하얀 황새", "icon": "🕊️", "rarity": "Rare", "fav_prop": "mini_bonsai", "hint": "미니 분재 소나무와 돌탑이 어우러진 고요한 쉼터에 내려앉아요.", "gift": "행운의 깃털", "line": "창공을 날다가 예쁜 돌탑을 보고 내려앉았어요!", "lazy_heavy": False},
    {"file": "Horse.glb", "name": "갈색 조랑말", "icon": "🐴", "rarity": "Rare", "fav_prop": "snack_plate", "hint": "달콤한 간식 바구니가 놓여 있을 때 힘차게 달려와요.", "gift": "클로버 편자", "line": "히히힝~ 오늘 하루도 끝까지 힘차게 달려봐요!", "lazy_heavy": False},
    {"file": "RobotExpressive.glb", "name": "표정부자 로봇", "icon": "🤖", "rarity": "Epic", "fav_prop": "star_telescope", "hint": "활발한 타이핑 리듬과 별빛 망원경이 있는 책상에 호기심을 보여요.", "gift": "반짝 기어", "line": "삐리릭! 오늘의 집중 에너지가 아주 안정적입니다!", "lazy_heavy": False},
    {"file": "CesiumMan.glb", "name": "산책가 세슘맨", "icon": "🚶", "rarity": "Common", "fav_prop": "potted_plant", "hint": "다육이 화분이 놓인 산책길을 따라 조용히 걸어와요.", "gift": "모래시계 뱃지", "line": "저도 옆에서 같이 걸으며 응원할게요!", "lazy_heavy": False},
    {"file": "RiggedFigure.glb", "name": "미니 피규어 친구", "icon": "🧍", "rarity": "Common", "fav_prop": "warm_teacup", "hint": "따스한 찻잔에서 허브티 김이 피어오를 때 찾아와요.", "gift": "종이별", "line": "잠깐 커피 한 잔 마실 시간 챙기셨나요?", "lazy_heavy": False},
    {"file": "Soldier.glb", "name": "돌탑 지킴이", "icon": "🪖", "rarity": "Rare", "fav_prop": "camp_lantern", "hint": "캠핑 랜턴이 밝혀진 돌탑 옆을 든든하게 순찰하러 와요.", "gift": "튼튼 자물쇠", "line": "오늘 쌓은 돌탑은 제가 안전하게 망봐드릴게요!", "lazy_heavy": False},
    {"file": "Michelle.glb", "name": "댄서 미셸", "icon": "💃", "rarity": "Epic", "fav_prop": "music_box", "hint": "태엽 오르골 선율이 울리는 휴식 시간에 춤추러 방문해요.", "gift": "리본 헤어끈", "line": "어깨 뭉쳤을 땐 가볍게 리듬을 타보세요~", "lazy_heavy": True},
    {"file": "Xbot.glb", "name": "미래형 엑스봇", "icon": "🦾", "rarity": "Epic", "fav_prop": "star_telescope", "hint": "별빛 망원경 옆에서 저전력 절전 모드로 곁을 지켜요.", "gift": "실버 칩셋", "line": "저전력 절전 모드로 조용히 곁을 지키는 중!", "lazy_heavy": True},
    {"file": "BrainStem.glb", "name": "아이디어 브레인봇", "icon": "🧠", "rarity": "Legendary", "fav_prop": "golden_fountain", "hint": "황금 요정 분수와 깊은 몰입 에너지가 만날 때 영감을 주러 나타나요.", "gift": "반짝 전구", "line": "멋진 영감이 떠오를 때까지 조용히 기다릴게요!", "lazy_heavy": True},
    {"file": "DamagedHelmet.glb", "name": "우주 헬멧 유물", "icon": "🪖", "rarity": "Legendary", "fav_prop": "star_telescope", "hint": "별빛 망원경 너머 밤하늘 신호에 응답해 내려오는 전설 유물이에요.", "gift": "성운 조약돌", "line": "멀리 우주에서 날아온 반짝이는 기념품이에요!", "lazy_heavy": True},
]
VISITOR_BY_FILE: dict[str, dict[str, Any]] = {v["file"]: v for v in VISITOR_GLB_CATALOG}

SOLO_ACTIONS_INFO = {
    "mining": {"title": "⛏️ 바탕화면 채굴", "speech": "💎 반짝이는 원석을 찾아 살살 캐볼게요! ⛏️✨"},
    "build_house": {"title": "🏗️ 블록 집 짓기", "speech": "영차영차! 나만의 아늑한 블록 집을 짓고 있어요~ 🏠✨"},
    "fishing": {"title": "🎣 대어 낚시", "speech": "월척이여 오라! 조용히 찌를 바라보며 대어를 기다리는 중... 🐟"},
    "hunting": {"title": "🦋 나비·곤충 채집", "speech": "살금살금... 저 반짝이는 나비 친구한테 인사할래요! 🦋✨"},
    "explorer": {"title": "🧭 대륙 탐험", "speech": "나침반을 들고 새로운 바탕화면 보물을 찾아 모험 출발! 🗺️"},
    "camping": {"title": "🏕️ 감성 캠핑", "speech": "타닥타닥 모닥불에 마시멜로 구우며 소소한 휴식 타임~! 🔥🍡"},
    "drinking": {"title": "🍻 시원한 건배!", "speech": "오늘 하루도 수고했어요! 우리 둘의 힐링 타임에 짠~!! 🍻✨"},
    "cooking": {"title": "🍳 쉐프의 요리", "speech": "지글지글~ 달콤한 팬케이크 뒤집기 대성공!! 🥞😋"},
    "gardening": {"title": "🌻 정원 가꾸기", "speech": "물뿌리개로 쑥쑥~ 예쁜 해바라기가 활짝 피어났어요! 🌻💧"},
    "music_guitar": {"title": "🎸 기타 연주회", "speech": "딩가딩가~ 🎶 기분 좋아지는 어쿠스틱 힐링 세레나데! 💕"},
    "painting": {"title": "🎨 천재 화가", "speech": "슥삭슥삭~ 무지개빛 붓터치로 명화 한 편 완성! 🖼️✨"},
    "fitness": {"title": "🏋️ 득근 헬스장", "speech": "헛둘 헛둘! 바벨 들고 건강 에너지 충전 중!! 💪🔥"},
    "bubbles": {"title": "🫧 비눗방울 놀이", "speech": "후~ 🫧 영롱한 무지개 비눗방울이 두둥실 떠올라요! ✨"},
    "skateboard": {"title": "🛹 스케이트보드", "speech": "우와아~ 🛹 공중 360도 킥플립 완벽 착지!! ⚡"},
    "kite": {"title": "🪁 연 날리기", "speech": "바람을 타고 하늘 높이 무지개 연을 날려보아요~ 🪁🌬️"},
    "telescope": {"title": "🔭 천체 관측", "speech": "우와! 망원경 너머로 반짝이는 별똥별이 보여요! 🌠✨"},
    "treasure": {"title": "💎 보물찾기", "speech": "여기가 X 표시! 영차영차~ 반짝이는 보물을 찾았어요!! 👑💎"},
    "picnic": {"title": "🧺 감성 피크닉", "speech": "체크 돗자리 위에서 딸기 샌드위치 먹으며 햇살 힐링~ 🍓☕"},
    "snowman": {"title": "⛄ 눈사람 만들기", "speech": "데구르르~ 동글동글 귀요미 겨울 눈사람 완성!! ❄️⛄"},
    "party_dj": {"title": "🎧 파티 DJ 믹싱", "speech": "둠칫둠칫! 🎧 휴식 시간엔 신나는 비트 타임!! 🪩✨"},
    "paper_plane": {"title": "✈️ 종이비행기", "speech": "기분 좋은 소식과 함께 종이비행기 슝~! ✈️💫"},
    "surfing": {"title": "🏄 파도 서핑", "speech": "시원한 파도를 가르며 서핑 보드 밸런스 대성공! 🌊🤙"},
    "wizard": {"title": "🪄 마법사 변신", "speech": "수리수리 마수리! 🪄 반짝이는 룬 마법 주문 발동~! ✨"},
    "detective": {"title": "🔍 명탐정 추리", "speech": "돋보기로 꼼꼼히 단서 추적 중... 범인은 바로 이 근처야! 🕵️"},
    "barista": {"title": "☕ 라떼 바리스타", "speech": "향긋한 스팀 밀크로 하트 라떼아트 한 잔 대령이요~ ☕💕"},
    "gamer": {"title": "🎮 레트로 게이머", "speech": "다다다닥! 콘솔 패드 콤보로 오늘도 신기록 달성!! 🏆🎮"},
    "ninja": {"title": "🥷 닌자 은신술", "speech": "슈슉! 연막탄과 함께 닌자 분신술 대성공!! 💨✨"},
    "astronaut": {"title": "🧑‍🚀 우주비행사", "speech": "카운트다운 3, 2, 1... 무중력 우주 유영 시작! 🚀🌌"},
    "timemachine": {"title": "⏳ 타임머신", "speech": "시공간 포털 오픈! 미래에서 멋진 아이디어 가져올게요~! 🌀✨"},
    "reading": {"title": "📖 마법서 독서", "speech": "한 장, 한 장... 조용히 독서하며 지식을 쌓는 중이에요 📖✨"},
    "sleeping": {"title": "💤 꿀잠 낮잠", "speech": "새근새근... 폭신한 베개 위에서 잠깐 충전할게요~ 💤🌙"},
    "idle_dig": {"title": "🪴 보물 발굴", "speech": "바탕화면 구석을 살살 파보니 반짝이는 게 나왔어요! ✨"},
    "meeting_flag": {"title": "🚩 일정 응원 깃발", "speech": "잠시 뒤 일정이 있어요! 작은 깃발 흔들며 응원할게요~ 🚩✨"},
    "craft_prop": {"title": "🧶 3D 소품 공방", "speech": "반짝이는 조각으로 아기자기한 쉼터 소품을 만들고 있어요! 🧶✨"},
}

TYPING_RANK_TITLES: list[tuple[int, str]] = [
    (1, "🌱 새싹 타자수"),
    (2, "⌨️ 리듬 타이피스트"),
    (3, "✨ 반짝 키보드 요정"),
    (4, "☕ 몰입 오피스 장인"),
    (5, "⚡ 광속 타건 마스터"),
    (6, "💎 수정 키캡 수집가"),
    (7, "🌟 황금 돌탑 건축가"),
    (8, "👑 코지 쉼터 수호자"),
    (9, "🏆 전설의 리듬 타자왕"),
    (10, "🌌 별빛 그랜드마스터"),
]


def typing_delta_for_level(level: int) -> int:
    lv = max(1, int(level))
    return int(round((10000.0 * (lv ** 1.35)) / 100.0)) * 100


def get_typing_rank_title(level: int) -> str:
    lv = max(1, int(level))
    title = TYPING_RANK_TITLES[0][1]
    for min_lv, label in TYPING_RANK_TITLES:
        if lv >= min_lv:
            title = label
    return title


def calc_typing_level_progress(total_keystrokes: int) -> tuple[int, int, int, str]:
    rem = max(0, int(total_keystrokes))
    lv = 1
    while lv < 99:
        req = typing_delta_for_level(lv)
        if rem < req:
            return lv, rem, req, get_typing_rank_title(lv)
        rem -= req
        lv += 1
    req = typing_delta_for_level(lv)
    return lv, rem, req, get_typing_rank_title(lv)


class PetState(Enum):
    IDLE = auto()
    WALK = auto()
    RUN = auto()
    SITTING = auto()
    FALLING = auto()
    PETTING = auto()
    INTERACTING = auto()
    DRAGGING = auto()
    SPIDER_SWING = auto()
    HIDE_AND_SEEK = auto()
    WINDOW_HEIST = auto()
    MAGIC_DOODLE = auto()
    SUPERMAN_FLY = auto()
    SOLO_PLAY = auto()
    EVADING = auto()
    EXCAVATING = auto()
    MINIGAME = auto()
    CAIRN_WORK = auto()
    PERCHING = auto()
    MICRO_TOY = auto()


LOCOMOTION_STATES = {
    PetState.WALK,
    PetState.RUN,
    PetState.EVADING,
    PetState.WINDOW_HEIST,
    PetState.EXCAVATING,
    PetState.CAIRN_WORK,
    PetState.SPIDER_SWING,
    PetState.SUPERMAN_FLY,
    PetState.MINIGAME,
    PetState.MICRO_TOY,
}


@dataclass
class PetPreferences:
    """User preferences saved and loaded automatically from pet_config.json."""

    scale_factor: float = 0.20
    scale_user_set: bool = False
    always_on_top: bool = True
    intermittent_gaze: bool = True
    meadow_trail: bool = True
    taskbar_gravity: bool = True
    action_frequency: str = "normal"  # "frequent", "normal", "rare", "off"
    enable_spider: bool = True
    enable_peek: bool = True
    enable_heist: bool = True
    enable_doodle: bool = True
    enable_superman: bool = True
    enable_pc_clean: bool = True
    enable_workday_cairn: bool = True
    auto_start_windows: bool = True
    zen_mode: bool = False
    auto_hide_fullscreen: bool = True
    avoid_typing_caret: bool = True
    avoid_mouse_cursor: bool = True
    ghost_mode_hotkey: str = "Alt+Shift+H"
    ghost_mode_opacity: float = 0.25
    auto_focus_during_meeting: bool = True
    llm_url: str = os.environ.get("PPONG_LLM_URL", RAON_DEFAULT_URL)
    llm_model: str = os.environ.get("PPONG_LLM_MODEL", RAON_DEFAULT_MODEL)
    llm_api_key: str = os.environ.get("PPONG_LLM_API_KEY", RAON_DEFAULT_API_KEY)

    @staticmethod
    def config_path_for(char_id: str = "ppong") -> Path:
        cid = (char_id or "ppong").strip().lower()
        if cid == "ppong":
            return CONFIG_FILE_PATH
        return DATA_DIR / f"pet_config_{cid}.json"

    @classmethod
    def load(cls, char_id: str = "ppong") -> "PetPreferences":
        cfg_path = cls.config_path_for(char_id)
        if not cfg_path.exists() and char_id != "ppong" and CONFIG_FILE_PATH.exists():
            cfg_path = CONFIG_FILE_PATH
        if cfg_path.exists():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                raw_scale = float(data.get("scale_factor", 0.20))
                scale_user_set = bool(data.get("scale_user_set", False))
                if not scale_user_set and abs(raw_scale - 0.10) < 0.005:
                    raw_scale = 0.20
                raw_scale = round(max(0.10, min(1.80, raw_scale)), 2)
                raw_url = str(data.get("llm_url", "") or "").strip()
                raw_model = str(data.get("llm_model", "") or "").strip()
                raw_key = str(data.get("llm_api_key", "") or "").strip()
                if raw_url in _LEGACY_LLM_URLS:
                    raw_url = os.environ.get("PPONG_LLM_URL", RAON_DEFAULT_URL)
                if raw_model in ("", "local-model"):
                    raw_model = os.environ.get("PPONG_LLM_MODEL", RAON_DEFAULT_MODEL)
                if raw_key in ("", "sk-local"):
                    raw_key = os.environ.get("PPONG_LLM_API_KEY", RAON_DEFAULT_API_KEY)
                return cls(
                    scale_factor=raw_scale,
                    scale_user_set=scale_user_set,
                    always_on_top=bool(data.get("always_on_top", True)),
                    intermittent_gaze=bool(data.get("intermittent_gaze", True)),
                    meadow_trail=bool(data.get("meadow_trail", True)),
                    taskbar_gravity=bool(data.get("taskbar_gravity", True)),
                    action_frequency=str(data.get("action_frequency", "normal")),
                    enable_spider=bool(data.get("enable_spider", True)),
                    enable_peek=bool(data.get("enable_peek", True)),
                    enable_heist=bool(data.get("enable_heist", True)),
                    enable_doodle=bool(data.get("enable_doodle", True)),
                    enable_superman=bool(data.get("enable_superman", True)),
                    enable_pc_clean=bool(data.get("enable_pc_clean", True)),
                    enable_workday_cairn=bool(data.get("enable_workday_cairn", True)),
                    auto_start_windows=bool(data.get("auto_start_windows", True)),
                    zen_mode=bool(data.get("zen_mode", False)),
                    auto_hide_fullscreen=bool(data.get("auto_hide_fullscreen", True)),
                    avoid_typing_caret=bool(data.get("avoid_typing_caret", True)),
                    avoid_mouse_cursor=bool(data.get("avoid_mouse_cursor", True)),
                    ghost_mode_hotkey=str(data.get("ghost_mode_hotkey", "Alt+Shift+H") or "Alt+Shift+H"),
                    ghost_mode_opacity=round(max(0.10, min(0.60, float(data.get("ghost_mode_opacity", 0.25)))), 2),
                    auto_focus_during_meeting=bool(data.get("auto_focus_during_meeting", True)),
                    llm_url=raw_url,
                    llm_model=raw_model,
                    llm_api_key=raw_key,
                )
            except Exception as e:
                sys.stderr.write(f"[Config] Error reading {cfg_path.name}: {e}\n")
        return cls()

    def save(self, char_id: str = "ppong") -> None:
        cfg_path = self.config_path_for(char_id)
        try:
            data = {
                "scale_factor": self.scale_factor,
                "scale_user_set": self.scale_user_set,
                "always_on_top": self.always_on_top,
                "intermittent_gaze": self.intermittent_gaze,
                "meadow_trail": self.meadow_trail,
                "taskbar_gravity": self.taskbar_gravity,
                "action_frequency": self.action_frequency,
                "enable_spider": self.enable_spider,
                "enable_peek": self.enable_peek,
                "enable_heist": self.enable_heist,
                "enable_doodle": self.enable_doodle,
                "enable_superman": self.enable_superman,
                "enable_pc_clean": self.enable_pc_clean,
                "enable_workday_cairn": self.enable_workday_cairn,
                "auto_start_windows": self.auto_start_windows,
                "zen_mode": self.zen_mode,
                "auto_hide_fullscreen": self.auto_hide_fullscreen,
                "avoid_typing_caret": self.avoid_typing_caret,
                "avoid_mouse_cursor": self.avoid_mouse_cursor,
                "ghost_mode_hotkey": self.ghost_mode_hotkey,
                "ghost_mode_opacity": self.ghost_mode_opacity,
                "auto_focus_during_meeting": self.auto_focus_during_meeting,
                "llm_url": self.llm_url,
                "llm_model": self.llm_model,
                "llm_api_key": self.llm_api_key,
            }
            cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            sys.stderr.write(f"[Config] Error writing {cfg_path.name}: {e}\n")


class AmbientCompanionState:
    """Zero-penalty ambient desktop companion progression, collection, focus milestones & visitor codex."""

    def __init__(self, data_dir: Path) -> None:
        self.save_path = data_dir / AMBIENT_SAVE_FILE
        self.legacy_save_path = data_dir / LEGACY_RPG_SAVE_FILE
        self.schema_version: int = 2
        self.worldview: str = "cozy"
        self.work_safe_mode: bool = False
        self.zen_mode: bool = False
        self.auto_hide_fullscreen: bool = True

        self.pet_level: int = 1
        self.pet_xp: int = 0
        self.gold: int = 250
        self.live_cpm: int = 0

        self.unlocked_rare_stones: list[str] = []
        self.last_gacha_result: Optional[dict[str, Any]] = None
        self.newly_unlocked_keys: list[str] = []
        self.aquarium_fish: list[dict[str, Any]] = [
            {"id": "killifish", "name": FISH_CATALOG["killifish"]["name"], "color": FISH_CATALOG["killifish"]["color"], "accent": FISH_CATALOG["killifish"]["accent"], "size": FISH_CATALOG["killifish"]["size"], "rarity": "Common"},
            {"id": "goldfish", "name": FISH_CATALOG["goldfish"]["name"], "color": FISH_CATALOG["goldfish"]["color"], "accent": FISH_CATALOG["goldfish"]["accent"], "size": FISH_CATALOG["goldfish"]["size"], "rarity": "Common"},
        ]
        self.fish_codex: dict[str, int] = {"killifish": 1, "goldfish": 1}
        self.aquarium_feed_count: int = 0
        self.rare_stone_counts: dict[str, int] = {}
        self.unlocked_props: list[str] = ["potted_plant"]
        self.active_props: list[str] = ["potted_plant"]
        self.unlocked_hats: list[str] = ["none", "leaf_sprout"]
        self.equipped_hat: str = "none"
        self.unlocked_dioramas: list[str] = []

        self.treasures: dict[str, int] = {k: 0 for k in TREASURE_CATALOG}
        self.visitor_codex: dict[str, dict[str, Any]] = {}
        self.skill_xp: dict[str, int] = {}
        self.gacha_tickets: dict[str, int] = {"standard": 1, "pickup": 0, "starter": 10}
        self.capsule_progress_sec: float = 0.0
        self.pity_counter: int = 0
        self._last_synced_pity_counter: int = 0
        self.total_capsules_opened: int = 0
        self.pity_states: dict[str, dict[str, Any]] = {
            "standard": {"pity_epic": 0, "pity_leg": 0, "pickup_guaranteed": False, "epic_pickup_guaranteed": False},
            "pickup": {"pity_epic": 0, "pity_leg": 0, "pickup_guaranteed": False, "epic_pickup_guaranteed": False},
            "starter": {"pity_epic": 0, "pity_leg": 0, "pickup_guaranteed": False, "epic_pickup_guaranteed": False},
        }
        self.craft_mileage: int = 0
        self.duplication_tokens: dict[str, int] = {r: 0 for r in RARITY_META_V2}
        self.awakened_stars: dict[str, int] = {}
        self.shiny_variants: dict[str, list[str]] = {}
        self.unlocked_motions: list[str] = []
        self.unlocked_speech_packs: list[str] = []
        self.active_speech_pack: str = ""
        self.active_synergies: list[str] = []
        self.rare_memories: list[dict[str, Any]] = []
        self.starter_pulls_used: int = 0
        self.starter_archived: bool = False
        self.starter_epic_obtained: bool = False
        self.total_pulls: int = 0
        self.pull_milestones_claimed: list[int] = []
        self.codex_milestones_claimed: list[int] = []
        self.daily_economy_state: dict[str, Any] = {}
        self.economy_sinks: dict[str, Any] = {
            "unlocked_dyes": [],
            "diorama_polish_level": 0,
            "aquarium_polish_level": 0,
            "premium_upgrades_used": 0,
        }
        self.treat_active_until: float = 0.0
        self.last_morning_parcel_date: str = ""
        self.toy_records: dict[str, int] = {
            "toy_fetch_ball": 0,
            "toy_paper_plane": 0,
            "toy_dash_challenge": 0,
        }
        self.inventory: dict[str, int] = {
            "ore_common": 4,
            "ore_rare": 1,
            "crops": 2,
            "wood": 2,
            "fish_common": 1,
        }
        self.farm_stage: int = 0
        self.farm_watered_at: float = 0.0

        # v25 core loop, zero-demand rest gift, upgrades, rare visitors & 4-axis evolution
        now_wall = time.time()
        self.work_seeds: int = 0
        self.functional_upgrades: dict[str, int] = {}
        self.unlocked_rare_visitors: dict[str, dict[str, Any]] = {}
        self.last_active_ts: float = now_wall
        self.last_rest_gift_ts: float = 0.0
        self.rest_gifts_claimed: int = 0
        self.first_seen_ts: float = now_wall
        self.evolution_axes: dict[str, float] = {
            "focus": 0.0,
            "night_owl": 0.0,
            "social": 0.0,
            "explorer": 0.0,
        }
        self.evolution_milestones: dict[str, Any] = {
            "unlocked_days": [],
            "axis_milestones": {},
            "accessories": [],
            "idle_habits": [],
            "seasonal_tones": [],
            "dominant_axis": "focus",
        }

        today_str = time.strftime("%Y-%m-%d")
        self.typing_stats: dict[str, Any] = {
            "total_keystrokes": 0,
            "total_clicks": 0,
            "today_date": today_str,
            "today_keystrokes": 0,
            "today_clicks": 0,
            "focus_seconds_today": 0.0,
            "focus_milestones_claimed": [],
            "peak_cpm_today": 0,
            "daily_milestones_claimed": [],
        }
        self.load()

    @property
    def capsules_available(self) -> int:
        return int(self.gacha_tickets.get("standard", 0))

    @capsules_available.setter
    def capsules_available(self, value: int) -> None:
        self.gacha_tickets["standard"] = max(0, int(value))

    @property
    def star_shards(self) -> int:
        return int(self.treasures.get("shiny_shard", 0))

    @star_shards.setter
    def star_shards(self, value: int) -> None:
        self.treasures["shiny_shard"] = max(0, int(value))

    def ensure_today_counters(self) -> bool:
        today_str = time.strftime("%Y-%m-%d")
        if str(self.typing_stats.get("today_date", "")) == today_str:
            return False
        # Zero negative penalty on new day or after days off: only reset daily accumulators cleanly.
        self.typing_stats["today_date"] = today_str
        self.typing_stats["today_keystrokes"] = 0
        self.typing_stats["today_clicks"] = 0
        self.typing_stats["focus_seconds_today"] = 0.0
        self.typing_stats["focus_milestones_claimed"] = []
        self.typing_stats["peak_cpm_today"] = 0
        self.typing_stats["daily_milestones_claimed"] = []
        return True

    def add_pet_xp(self, amount: int) -> bool:
        self.pet_xp += max(0, int(amount))
        leveled = False
        while self.pet_xp >= self._xp_needed_for(self.pet_level):
            self.pet_xp -= self._xp_needed_for(self.pet_level)
            self.pet_level += 1
            leveled = True
        return leveled

    @staticmethod
    def _xp_needed_for(level: int) -> int:
        return int(round(100.0 * (max(1, level) ** 1.25)))

    def unlock_rare_stone(self, stone_key: str) -> bool:
        if stone_key not in RARE_STONE_CATALOG and not _is_known_gacha_key("stone", stone_key):
            return False
        is_new = stone_key not in self.unlocked_rare_stones
        if is_new:
            self.unlocked_rare_stones.append(stone_key)
        self.rare_stone_counts[stone_key] = int(self.rare_stone_counts.get(stone_key, 0)) + 1
        return is_new

    def unlock_prop(self, prop_key: str, auto_activate: bool = True) -> bool:
        if prop_key not in CAMP_PROP_CATALOG and not _is_known_gacha_key("prop", prop_key):
            return False
        is_new = prop_key not in self.unlocked_props
        if is_new:
            self.unlocked_props.append(prop_key)
        if auto_activate and prop_key not in self.active_props:
            self.active_props.append(prop_key)
        return is_new

    def unlock_hat(self, hat_key: str) -> bool:
        if hat_key not in PET_HAT_CATALOG and not _is_known_gacha_key("hat", hat_key):
            return False
        if hat_key not in self.unlocked_hats:
            self.unlocked_hats.append(hat_key)
            return True
        return False

    def unlock_diorama(self, diorama_key: str) -> bool:
        if not diorama_key or (not _is_known_gacha_key("diorama", diorama_key) and not isinstance(diorama_key, str)):
            return False
        if diorama_key not in self.unlocked_dioramas:
            self.unlocked_dioramas.append(diorama_key)
            return True
        return False

    def add_rare_memory(self, entry: dict[str, Any], max_items: int = 8) -> None:
        if not isinstance(entry, dict):
            return
        self.rare_memories.append(dict(entry))
        if len(self.rare_memories) > max_items:
            self.rare_memories = self.rare_memories[-max_items:]

    def typing_bonuses(self) -> dict[str, Any]:
        self.ensure_today_counters()
        total = int(self.typing_stats.get("total_keystrokes", 0))
        lv, prog, req, title = calc_typing_level_progress(total)
        return {
            "typing_level": lv,
            "typing_progress": prog,
            "typing_required": req,
            "rank_title": title,
            "total_keystrokes": total,
            "total_clicks": int(self.typing_stats.get("total_clicks", 0)),
            "today_keystrokes": int(self.typing_stats.get("today_keystrokes", 0)),
            "today_clicks": int(self.typing_stats.get("today_clicks", 0)),
            "focus_seconds_today": float(self.typing_stats.get("focus_seconds_today", 0.0)),
            "live_cpm": int(self.live_cpm),
        }

    def record_activity(
        self,
        keystrokes: int = 0,
        clicks: int = 0,
        active_seconds: float = 0.0,
        live_cpm: int = 0,
    ) -> dict[str, Any]:
        """Records privacy-safe typing/click counts & focus time and evaluates 25m/50m/120m milestones."""
        self.ensure_today_counters()
        ks = max(0, int(keystrokes))
        cl = max(0, int(clicks))
        sec = max(0.0, float(active_seconds))
        self.live_cpm = max(0, int(live_cpm))

        prev_lv, _, _, _ = calc_typing_level_progress(int(self.typing_stats.get("total_keystrokes", 0)))
        self.typing_stats["total_keystrokes"] = int(self.typing_stats.get("total_keystrokes", 0)) + ks
        self.typing_stats["today_keystrokes"] = int(self.typing_stats.get("today_keystrokes", 0)) + ks
        self.typing_stats["total_clicks"] = int(self.typing_stats.get("total_clicks", 0)) + cl
        self.typing_stats["today_clicks"] = int(self.typing_stats.get("today_clicks", 0)) + cl
        self.typing_stats["focus_seconds_today"] = float(self.typing_stats.get("focus_seconds_today", 0.0)) + sec
        if self.live_cpm > int(self.typing_stats.get("peak_cpm_today", 0)):
            self.typing_stats["peak_cpm_today"] = self.live_cpm

        new_lv, _, _, rank_title = calc_typing_level_progress(int(self.typing_stats["total_keystrokes"]))
        leveled_up = new_lv > prev_lv
        if leveled_up:
            self.gold += 30
            self.add_pet_xp(25)

        unlocks: list[str] = []
        capsule_gain_sec = sec + ks * 1.2 + cl * 0.8
        if capsule_gain_sec > 0:
            self.capsule_progress_sec += capsule_gain_sec
            while self.capsule_progress_sec >= 1800.0:
                self.capsule_progress_sec -= 1800.0
                self.capsules_available += 1
                unlocks.append("🎁 30분 집중 보물 캡슐 +1 획득!")

        claimed = list(self.typing_stats.get("focus_milestones_claimed", []))
        focus_sec = float(self.typing_stats["focus_seconds_today"])

        milestone_specs = [
            ("25m", 1500.0, "crystal_quartz", "warm_teacup", "cozy_beret", "25분 집중 달성!"),
            ("50m", 3000.0, "moss_agate", "camp_lantern", "camping_cap", "50분 집중 달성!"),
            ("120m", 7200.0, "golden_pebble", "snack_plate", "golden_crown", "오늘 집중 목표(120분) 달성!"),
        ]
        for m_key, req_sec, stone_k, prop_k, hat_k, banner in milestone_specs:
            if focus_sec >= req_sec and m_key not in claimed:
                claimed.append(m_key)
                self.unlock_rare_stone(stone_k)
                self.unlock_prop(prop_k, auto_activate=True)
                self.unlock_hat(hat_k)
                self.gold += 35
                self.add_pet_xp(25)
                s_name = RARE_STONE_CATALOG[stone_k]["name"]
                p_name = CAMP_PROP_CATALOG[prop_k]["name"]
                h_name = PET_HAT_CATALOG[hat_k]["name"]
                unlocks.append(f"{banner} [{s_name} · {p_name} · {h_name}] 해금!")
        self.typing_stats["focus_milestones_claimed"] = claimed

        return {
            "leveled_up": leveled_up,
            "new_level": new_lv,
            "rank_title": rank_title,
            "unlocks": unlocks,
            "milestones": unlocks,
        }

    def record_keystrokes(self, count: int, live_cpm: int = 0) -> dict[str, Any]:
        return self.record_activity(keystrokes=count, clicks=0, active_seconds=0.0, live_cpm=live_cpm)

    def grant_office_milestone(self, source_key: str) -> Optional[str]:
        """Unlocks ambient rare stones & props on office completions (mail check, PC cleanup, cairn)."""
        if source_key == "pc_clean":
            self.unlock_rare_stone("starlight_opal")
            self.unlock_prop("camp_lantern", auto_activate=True)
            self.unlock_hat("wizard_hat")
            return f"🧹 PC 청소 보상: [{RARE_STONE_CATALOG['starlight_opal']['name']}] & [별빛 고깔모자] 획득!"
        if source_key == "mail_check":
            self.unlock_rare_stone("rose_riverstone")
            self.unlock_prop("warm_teacup", auto_activate=True)
            return f"✉️ 메일 정리 보상: [{RARE_STONE_CATALOG['rose_riverstone']['name']}] 획득!"
        if source_key == "cairn_complete":
            self.unlock_rare_stone("golden_pebble")
            self.unlock_prop("snack_plate", auto_activate=True)
            self.unlock_hat("golden_crown")
            return f"🪨 돌탑 완공 보상: [{RARE_STONE_CATALOG['golden_pebble']['name']}] & [미니 왕관] 해금!"
        return None

    def record_treasure_dig(self, treasure_key: Optional[str] = None) -> dict[str, Any]:
        if treasure_key not in TREASURE_CATALOG:
            treasure_key = random.choice(list(TREASURE_CATALOG.keys()))
        self.treasures[treasure_key] = int(self.treasures.get(treasure_key, 0)) + 1
        self.gold += 18
        self.add_pet_xp(15)
        spec = TREASURE_CATALOG[treasure_key]
        return {"key": treasure_key, **spec, "count": self.treasures[treasure_key]}

    def _build_capsule_loot_pool(self) -> list[dict[str, Any]]:
        pool: list[dict[str, Any]] = []
        for hk, spec in PET_HAT_CATALOG.items():
            if hk == "none":
                continue
            pool.append({
                "kind": "hat",
                "key": hk,
                "name": spec["name"],
                "icon": spec["icon"],
                "rarity": spec.get("rarity", "Common"),
                "owned": hk in self.unlocked_hats,
            })
        for pk, spec in CAMP_PROP_CATALOG.items():
            pool.append({
                "kind": "prop",
                "key": pk,
                "name": spec["name"],
                "icon": spec["icon"],
                "rarity": spec.get("rarity", "Common"),
                "owned": pk in self.unlocked_props,
            })
        return pool

    def equip_hat(self, hat_key: str, event_bus: Optional[Any] = None) -> bool:
        """Equips an unlocked hat (or 'none'), persists state, and notifies layout/equip listeners."""
        key = str(hat_key or "none")
        if key != "none" and key not in self.unlocked_hats:
            return False
        self.equipped_hat = key
        self.save()
        bus = event_bus if event_bus is not None else getattr(self, "_event_bus", None)
        if bus is not None and hasattr(bus, "publish"):
            bus.publish("diorama.equip_changed", {"hat": self.equipped_hat, "active_props": list(self.active_props)})
        return True

    def toggle_prop(self, prop_key: str, max_active: int = 4, event_bus: Optional[Any] = None) -> tuple[bool, bool]:
        """Toggles a camp prop on/off in the garden (auto-evicts oldest beyond max_active)."""
        key = str(prop_key or "")
        if key not in self.unlocked_props:
            return False, False
        bus = event_bus if event_bus is not None else getattr(self, "_event_bus", None)
        if key in self.active_props:
            self.active_props.remove(key)
            self.save()
            if bus is not None and hasattr(bus, "publish"):
                bus.publish("diorama.equip_changed", {"hat": self.equipped_hat, "active_props": list(self.active_props)})
            return True, False
        if len(self.active_props) >= max(1, int(max_active)):
            self.active_props.pop(0)
        self.active_props.append(key)
        self.save()
        if bus is not None and hasattr(bus, "publish"):
            bus.publish("diorama.equip_changed", {"hat": self.equipped_hat, "active_props": list(self.active_props)})
        return True, True

    def open_focus_capsule(self) -> tuple[bool, dict[str, Any]]:
        """Opens 1 Focus Capsule via the GachaEngine adapter while keeping v17-v23 callers intact."""
        if self.capsules_available <= 0:
            return False, {"message": "🎁 열 수 있는 무료 뽑기 캡슐이 없어요! (30분 활동마다 1개씩 쌓이거나, 상점에서 150G로 바로 뽑을 수 있어요)"}

        from gacha.engine import GachaEngine

        std_pity = self.pity_states.setdefault(
            "standard",
            {"pity_epic": 0, "pity_leg": 0, "pickup_guaranteed": False, "epic_pickup_guaranteed": False},
        )
        # Preserve v18 legacy contract when a caller manually bumps pity_counter >= 10 before open_focus_capsule().
        legacy_pity_override = (
            int(self.pity_counter) >= 10
            and int(self.pity_counter) != int(self._last_synced_pity_counter)
        )
        if legacy_pity_override:
            std_pity["pity_epic"] = 14

        engine = GachaEngine(self)
        batch = engine.pull(
            banner_id="standard",
            count=1,
            use_ticket=True,
            spend_currency=True,
            auto_save=False,
        )
        if not batch.ok or not batch.results:
            return False, {"message": batch.message or "뽑기에 실패했어요."}

        item_res = batch.results[0]
        if legacy_pity_override and item_res.rarity in {"Epic", "Legendary"}:
            self.pity_counter = 0
        else:
            self.pity_counter = int(self.pity_states.get("standard", {}).get("pity_leg", 0))
        self._last_synced_pity_counter = int(self.pity_counter)

        result_payload = {
            "item": {
                "uid": item_res.item_uid,
                "kind": item_res.kind,
                "key": item_res.key,
                "name": item_res.name,
                "icon": item_res.icon,
                "rarity": item_res.rarity,
                "owned": item_res.is_duplicate,
                "shiny_variant": item_res.shiny_variant,
            },
            "item_uid": item_res.item_uid,
            "rarity": item_res.rarity,
            "badge": item_res.badge,
            "is_duplicate": item_res.is_duplicate,
            "shard_gain": item_res.shard_gain,
            "pity_triggered": bool(item_res.pity_triggered or legacy_pity_override),
            "shiny_variant": item_res.shiny_variant,
            "banner_id": "standard",
            "mileage_gain": item_res.mileage_gain,
            "awakened_star": item_res.awakened_star,
            "message": item_res.message,
        }
        self.last_gacha_result = result_payload
        self.save()
        return True, result_payload

    def buy_and_open_capsule(self, cost: int = 150) -> tuple[bool, dict[str, Any]]:
        """Spends Gold (`gold -= cost`) to purchase and immediately open a Focus Capsule via GachaEngine."""
        cost = max(1, int(cost))
        if self.gold < cost:
            return False, {"message": f"💰 골드가 부족해요! ({self.gold:,}G / 필요 {cost:,}G)"}
        self.gold -= cost
        self.capsules_available += 1
        ok, res = self.open_focus_capsule()
        if not ok:
            self.gold += cost
            self.capsules_available = max(0, self.capsules_available - 1)
            return False, res
        res["gold_spent"] = cost
        return ok, res

    def is_treat_active(self) -> bool:
        return time.time() < float(self.treat_active_until)

    def spend_gold_for_treat(self, cost: int = 80, duration_sec: float = 900.0) -> tuple[bool, str]:
        """Spends Gold (`gold -= cost`) to place a 15-minute gourmet snack bait for visitors."""
        cost = max(1, int(cost))
        if self.gold < cost:
            return False, f"💰 특식 간식 비용이 부족해요! ({self.gold:,}G / 필요 {cost:,}G)"
        self.gold -= cost
        base_ts = max(time.time(), float(self.treat_active_until))
        self.treat_active_until = base_ts + max(60.0, float(duration_sec))
        self.save()
        return True, f"🧺 맛있는 손님 간식(-{cost}G)을 차려뒀어요! 정원에 꺼내둔 소품을 좋아하는 동물 손님이 놀러 와요!"

    def place_visitor_treat(self, cost: int = 80, duration_sec: float = 900.0) -> tuple[bool, str]:
        """Alias required by REQ-02: deducts `cost` Gold (`gold -= cost`) to place visitor treat bait."""
        return self.spend_gold_for_treat(cost=cost, duration_sec=duration_sec)

    def craft_random_unlock(self, shard_cost: int = 3) -> tuple[bool, str]:
        """Strictly consumes `shard_cost` shiny shards to guarantee an unowned hat/prop unlock."""
        shard_cost = max(1, int(shard_cost))
        shards = int(self.treasures.get("shiny_shard", 0))
        if shards < shard_cost:
            return False, (
                f"✨ 별조각이 {shard_cost}개 필요해요! (현재 {shards}/{shard_cost}개 보유 · "
                f"중복 뽑기, 오늘 출석 선물, 손님 인사, 15초 미니게임 신기록으로 모을 수 있어요)"
            )
        self.treasures["shiny_shard"] = shards - shard_cost

        rarity_rank = {"Legendary": 0, "Epic": 1, "Rare": 2, "Common": 3}
        locked_hats = [k for k in PET_HAT_CATALOG if k != "none" and k not in self.unlocked_hats]
        locked_props = [k for k in CAMP_PROP_CATALOG if k not in self.unlocked_props]
        candidates: list[tuple[int, str, str]] = []
        for hk in locked_hats:
            r = PET_HAT_CATALOG[hk].get("rarity", "Common")
            candidates.append((rarity_rank.get(r, 3), "hat", hk))
        for pk in locked_props:
            r = CAMP_PROP_CATALOG[pk].get("rarity", "Common")
            candidates.append((rarity_rank.get(r, 3), "prop", pk))

        if candidates:
            candidates.sort(key=lambda t: t[0])
            best_rank = candidates[0][0]
            top_tier = [c for c in candidates if c[0] == best_rank]
            _, kind, key = random.choice(top_tier)
            if kind == "hat":
                self.unlock_hat(key)
                self.equipped_hat = key
                spec = PET_HAT_CATALOG[key]
                badge = RARITY_META.get(spec.get("rarity", "Common"), RARITY_META["Common"])["badge"]
                self.save()
                return True, f"✨ 별조각 교환 대성공! [{badge}] 새 모자 {spec['icon']} [{spec['name']}] 획득 & 바로 착용! (-{shard_cost}조각)"
            self.unlock_prop(key, auto_activate=True)
            spec = CAMP_PROP_CATALOG[key]
            badge = RARITY_META.get(spec.get("rarity", "Common"), RARITY_META["Common"])["badge"]
            self.save()
            return True, f"✨ 별조각 교환 대성공! [{badge}] 새 정원 소품 {spec['icon']} [{spec['name']}] 획득 & 배치 완료! (-{shard_cost}조각)"

        sk = random.choice(list(RARE_STONE_CATALOG.keys()))
        self.unlock_rare_stone(sk)
        self.gold += 45
        self.save()
        return True, f"💎 모든 모자·소품 수집 완료! [{RARE_STONE_CATALOG[sk]['name']}] 연마 보너스 (+45G)"

    def can_claim_morning_parcel(self) -> bool:
        return self.last_morning_parcel_date != time.strftime("%Y-%m-%d")

    def claim_morning_parcel(self, memory_hint: str = "") -> tuple[bool, dict[str, Any]]:
        """Grants once-per-day Morning Parcel (45~95G + 1 shiny_shard + 300s capsule gauge)."""
        today_str = time.strftime("%Y-%m-%d")
        if self.last_morning_parcel_date == today_str:
            return False, {"message": "🌅 오늘의 무료 출석 선물은 이미 받았어요! 내일 아침에 또 푸짐하게 챙겨올게요~"}
        self.last_morning_parcel_date = today_str
        gold_gain = random.randint(45, 95)
        self.gold += gold_gain
        self.treasures["shiny_shard"] = int(self.treasures.get("shiny_shard", 0)) + 1
        self.capsule_progress_sec += 300.0
        bonus_cap = 0
        while self.capsule_progress_sec >= 1800.0:
            self.capsule_progress_sec -= 1800.0
            self.capsules_available += 1
            bonus_cap += 1
        self.add_pet_xp(20)
        self.save()
        mem_line = f"\n💭 {memory_hint}" if memory_hint else ""
        cap_txt = f" · 🎁 무료 캡슐 +{bonus_cap}개!" if bonus_cap else " · 무료 캡슐 시간 +5분 단축!"
        msg = f"🌅 [오늘의 무료 출석 선물!] +{gold_gain}G · ✨ 별조각 +1개{cap_txt}{mem_line}"
        return True, {
            "gold_gain": gold_gain,
            "shard_gain": 1,
            "bonus_capsules": bonus_cap,
            "message": msg,
        }

    def record_toy_score(self, toy_key: str, score: int) -> tuple[bool, int]:
        """Records interactive micro-toy score and rewards new personal bests."""
        score = max(0, int(score))
        prev = int(self.toy_records.get(toy_key, 0))
        if score > prev:
            self.toy_records[toy_key] = score
            self.gold += 25
            self.treasures["shiny_shard"] = int(self.treasures.get("shiny_shard", 0)) + 1
            self.add_pet_xp(18)
            self.save()
            return True, score
        return False, prev

    def record_visitor_arrival(self, glb_file: str) -> dict[str, Any]:
        meta = VISITOR_BY_FILE.get(glb_file, {"name": glb_file, "icon": "🐾", "gift": "작은 조약돌"})
        entry = self.visitor_codex.get(glb_file) or {
            "name": meta["name"],
            "icon": meta["icon"],
            "gift": meta["gift"],
            "visits": 0,
            "last_seen": "",
        }
        entry["visits"] = int(entry.get("visits", 0)) + 1
        entry["last_seen"] = time.strftime("%Y-%m-%d %H:%M")
        self.visitor_codex[glb_file] = entry
        self.gold += 20
        self.add_pet_xp(15)
        self.save()
        return entry

    def process_solo_reward(self, payload: dict[str, Any]) -> str:
        xp_gain = int(payload.get("xpGain", 15))
        gold_gain = int(payload.get("goldGain", 12))
        skill = str(payload.get("skill", "")).strip()
        if skill:
            self.skill_xp[skill] = int(self.skill_xp.get(skill, 0)) + xp_gain
        self.gold += gold_gain
        self.add_pet_xp(xp_gain)
        self.save()
        return f"+{gold_gain}G · +{xp_gain}XP"

    def water_farm(self) -> None:
        self.farm_watered_at = time.time()
        self.farm_stage = max(1, self.farm_stage)
        self.save()

    def tick_farm_growth(self) -> bool:
        if self.farm_watered_at <= 0:
            return False
        elapsed = time.time() - self.farm_watered_at
        prev = self.farm_stage
        if elapsed >= 90.0:
            self.farm_stage = 3
        elif elapsed >= 40.0:
            self.farm_stage = 2
        return prev < 3 and self.farm_stage == 3

    def harvest_farm(self) -> tuple[bool, str]:
        if self.farm_stage < 3:
            return False, "아직 작물이 자라고 있어요!"
        self.farm_stage = 0
        self.farm_watered_at = 0.0
        self.inventory["crops"] = int(self.inventory.get("crops", 0)) + 2
        self.gold += 25
        self.save()
        return True, "🌾 황금 작물 수확 완료! (+25G)"

    def to_js_payload(self) -> dict[str, Any]:
        return {
            "worldview": self.worldview,
            "equippedHat": self.equipped_hat,
            "activeProps": list(self.active_props),
            "unlockedProps": list(self.unlocked_props),
            "unlockedHats": list(self.unlocked_hats),
            "unlockedDioramas": list(self.unlocked_dioramas),
            "unlocked_motions": list(self.unlocked_motions),
            "shinyVariants": {k: list(v) for k, v in self.shiny_variants.items()},
            "rareStones": dict(self.rare_stone_counts),
            "typing": self.typing_bonuses(),
            "petLevel": self.pet_level,
            "gold": self.gold,
            "starShards": self.star_shards,
            "gachaTickets": dict(self.gacha_tickets),
            "farmStage": self.farm_stage,
        }

    def catch_random_fish(self, source: str = "fishing") -> dict[str, Any]:
        """Rolls a fish from FISH_CATALOG using RARITY_META weights and adds it to the permanent 3D aquarium."""
        tiers = ["Common", "Rare", "Epic", "Legendary"]
        weights = [RARITY_META[t]["weight"] for t in tiers]
        rolled = random.choices(tiers, weights=weights, k=1)[0]
        candidates = [k for k, v in FISH_CATALOG.items() if v["rarity"] == rolled] or list(FISH_CATALOG.keys())
        fid = random.choice(candidates)
        spec = FISH_CATALOG[fid]
        is_new = fid not in self.fish_codex
        self.fish_codex[fid] = int(self.fish_codex.get(fid, 0)) + 1
        entry = {
            "id": fid,
            "name": spec["name"],
            "color": spec["color"],
            "accent": spec["accent"],
            "size": spec["size"],
            "rarity": spec["rarity"],
        }
        self.aquarium_fish.append(entry)
        if len(self.aquarium_fish) > 12:
            # Prefer replacing oldest Common fish so rare/legendary catches stay swimming
            drop_idx = next((i for i, f in enumerate(self.aquarium_fish) if f.get("rarity") == "Common"), 0)
            self.aquarium_fish.pop(drop_idx)
        gold_gain = {"Common": 10, "Rare": 20, "Epic": 35, "Legendary": 80}.get(spec["rarity"], 10)
        self.gold += gold_gain
        self.add_pet_xp(18)
        self.save()
        return {
            "fish_id": fid,
            "name": spec["name"],
            "icon": spec["icon"],
            "rarity": spec["rarity"],
            "badge": RARITY_META[spec["rarity"]]["badge"],
            "is_new": is_new,
            "gold_gain": gold_gain,
            "source": source,
            "codex_count": len(self.fish_codex),
            "aquarium_count": len(self.aquarium_fish),
        }

    def feed_aquarium(self) -> dict[str, Any]:
        """Zero-punishment peaceful aquarium feeding interaction."""
        self.aquarium_feed_count += 1
        self.gold += 8
        self.add_pet_xp(10)
        self.save()
        return {
            "feed_count": self.aquarium_feed_count,
            "fish_count": len(self.aquarium_fish),
            "codex_count": len(self.fish_codex),
            "gold_gain": 8,
        }

    # --- v25 Zero-Demand Rest Gift & 4-Axis Evolution (REQ-05.3 / REQ-05.4) ---

    _EVOLUTION_AXES: tuple[str, ...] = ("focus", "night_owl", "social", "explorer")
    _EVOLUTION_DEFAULT_THRESHOLDS: dict[str, tuple[float, float]] = {
        "focus": (300.0, 1500.0),
        "night_owl": (180.0, 900.0),
        "social": (15.0, 75.0),
        "explorer": (10.0, 50.0),
    }
    _EVOLUTION_REWARDS: dict[str, dict[int, dict[str, str]]] = {
        "focus": {
            7: {"accessory": "cozy_beret", "idle_habit": "desk_note_scribble", "seasonal_tone": "warm_amber"},
            30: {"accessory": "wizard_hat", "idle_habit": "deep_focus_aura", "seasonal_tone": "golden_autumn"},
        },
        "night_owl": {
            7: {"accessory": "star_antenna", "idle_habit": "stargaze_stretch", "seasonal_tone": "twilight_indigo"},
            30: {"accessory": "aurora_halo", "idle_habit": "midnight_lantern_float", "seasonal_tone": "aurora_winter"},
        },
        "social": {
            7: {"accessory": "flower_wreath", "idle_habit": "cheerful_wave", "seasonal_tone": "spring_blossom"},
            30: {"accessory": "golden_crown", "idle_habit": "welcome_parade", "seasonal_tone": "festival_gold"},
        },
        "explorer": {
            7: {"accessory": "camping_cap", "idle_habit": "compass_peek", "seasonal_tone": "forest_breeze"},
            30: {"accessory": "astronaut_visor", "idle_habit": "horizon_leap", "seasonal_tone": "summer_solstice"},
        },
    }

    def claim_absence_rest_gift(
        self,
        now_ts: Optional[float] = None,
        min_hours: float = 24.0,
        event_bus: Optional[Any] = None,
    ) -> dict[str, Any]:
        """Grants a one-time Rest Gift when returning after >= min_hours (zero punishment, idempotent)."""
        now = float(time.time() if now_ts is None else now_ts)
        last_ts = float(self.last_active_ts or 0.0)
        elapsed_sec = max(0.0, now - last_ts) if last_ts > 0.0 else 0.0
        elapsed_hours = elapsed_sec / 3600.0

        already_claimed = self.last_rest_gift_ts >= last_ts and self.last_rest_gift_ts > 0.0
        if last_ts <= 0.0 or elapsed_hours < float(min_hours) or already_claimed:
            return {
                "granted": False,
                "elapsed_hours": round(elapsed_hours, 2),
                "gold": 0,
                "work_seeds": 0,
                "star_shards": 0,
                "rest_gifts_claimed": int(self.rest_gifts_claimed),
            }

        gold_gift = 60
        seed_gift = 20
        shard_gift = 1
        self.gold += gold_gift
        self.work_seeds = int(self.work_seeds) + seed_gift
        self.star_shards = int(self.star_shards) + shard_gift
        self.last_rest_gift_ts = now
        self.last_active_ts = now
        self.rest_gifts_claimed = int(self.rest_gifts_claimed) + 1
        self.save()

        if event_bus is not None and hasattr(event_bus, "publish"):
            event_bus.publish(
                "v25.work_seed_earned",
                {
                    "delta_seeds": seed_gift,
                    "total_seeds": int(self.work_seeds),
                    "source": "absence_gift",
                    "drop_triggered": False,
                    "ts": now,
                },
            )

        return {
            "granted": True,
            "elapsed_hours": round(elapsed_hours, 2),
            "gold": gold_gift,
            "work_seeds": seed_gift,
            "star_shards": shard_gift,
            "rest_gifts_claimed": int(self.rest_gifts_claimed),
        }

    def record_evolution_activity(
        self,
        axis: str,
        amount: float,
        now_ts: Optional[float] = None,
    ) -> dict[str, Any]:
        """Accumulates progress on one of the 4 work-personality evolution axes."""
        ax = str(axis or "").strip().lower()
        if ax not in self._EVOLUTION_AXES:
            raise ValueError(f"Unknown evolution axis: {axis}")
        delta = max(0.0, float(amount))
        self.evolution_axes[ax] = round(float(self.evolution_axes.get(ax, 0.0)) + delta, 4)
        if now_ts is not None:
            self.last_active_ts = max(float(self.last_active_ts or 0.0), float(now_ts))
        return {
            "axis": ax,
            "value": self.evolution_axes[ax],
            "axes": dict(self.evolution_axes),
        }

    def evaluate_evolution_milestones(
        self,
        now_ts: Optional[float] = None,
        balance_config: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Evaluates 7-day & 30-day milestones across the 4 axes, unlocking accessory, idle habit, and seasonal tone."""
        now = float(time.time() if now_ts is None else now_ts)
        if self.first_seen_ts <= 0.0:
            self.first_seen_ts = now
        elapsed_days = max(0.0, (now - float(self.first_seen_ts)) / 86400.0)

        evo_cfg = (balance_config or {}).get("evolution", {}) if isinstance(balance_config, dict) else {}
        axes_cfg = evo_cfg.get("axes", {}) if isinstance(evo_cfg, dict) else {}
        milestone_days = [int(d) for d in (evo_cfg.get("milestone_days") or [7, 30])]

        ms = self.evolution_milestones
        ms.setdefault("unlocked_days", [])
        ms.setdefault("axis_milestones", {})
        ms.setdefault("accessories", [])
        ms.setdefault("idle_habits", [])
        ms.setdefault("seasonal_tones", [])

        newly_unlocked: list[dict[str, Any]] = []
        for ax in self._EVOLUTION_AXES:
            val = float(self.evolution_axes.get(ax, 0.0))
            def_7, def_30 = self._EVOLUTION_DEFAULT_THRESHOLDS[ax]
            ax_cfg = axes_cfg.get(ax, {}) if isinstance(axes_cfg, dict) else {}
            thresholds = {
                7: float(ax_cfg.get("day_7_threshold", def_7)),
                30: float(ax_cfg.get("day_30_threshold", def_30)),
            }
            unlocked_for_ax = list(ms["axis_milestones"].get(ax, []))
            for day in milestone_days:
                th = thresholds.get(day)
                if th is None:
                    continue
                if elapsed_days >= float(day) and val >= th and day not in unlocked_for_ax:
                    unlocked_for_ax.append(day)
                    if day not in ms["unlocked_days"]:
                        ms["unlocked_days"].append(day)
                    rew = self._EVOLUTION_REWARDS[ax].get(day, {})
                    acc = rew.get("accessory", "")
                    habit = rew.get("idle_habit", "")
                    tone = rew.get("seasonal_tone", "")
                    if acc:
                        self.unlock_hat(acc)
                        if acc not in ms["accessories"]:
                            ms["accessories"].append(acc)
                    if habit and habit not in ms["idle_habits"]:
                        ms["idle_habits"].append(habit)
                    if tone and tone not in ms["seasonal_tones"]:
                        ms["seasonal_tones"].append(tone)
                    newly_unlocked.append({
                        "axis": ax,
                        "day": day,
                        "accessory": acc,
                        "idle_habit": habit,
                        "seasonal_tone": tone,
                    })
            if unlocked_for_ax:
                ms["axis_milestones"][ax] = sorted(set(unlocked_for_ax))

        ms["unlocked_days"] = sorted(set(int(d) for d in ms["unlocked_days"]))
        dominant = max(self._EVOLUTION_AXES, key=lambda a: float(self.evolution_axes.get(a, 0.0)))
        ms["dominant_axis"] = dominant

        if newly_unlocked:
            self.save()

        return {
            "elapsed_days": round(elapsed_days, 2),
            "dominant_axis": dominant,
            "newly_unlocked": newly_unlocked,
            "milestones": {
                "unlocked_days": list(ms["unlocked_days"]),
                "axis_milestones": {k: list(v) for k, v in ms["axis_milestones"].items()},
                "accessories": list(ms["accessories"]),
                "idle_habits": list(ms["idle_habits"]),
                "seasonal_tones": list(ms["seasonal_tones"]),
                "dominant_axis": dominant,
            },
        }

    def save(self) -> None:
        try:
            data = {
                "schema_version": self.schema_version,
                "worldview": self.worldview,
                "work_safe_mode": self.work_safe_mode,
                "zen_mode": self.zen_mode,
                "auto_hide_fullscreen": self.auto_hide_fullscreen,
                "pet_level": self.pet_level,
                "pet_xp": self.pet_xp,
                "gold": self.gold,
                "star_shards": self.star_shards,
                "unlocked_rare_stones": self.unlocked_rare_stones,
                "rare_stone_counts": self.rare_stone_counts,
                "unlocked_props": self.unlocked_props,
                "active_props": self.active_props,
                "unlocked_hats": self.unlocked_hats,
                "equipped_hat": self.equipped_hat,
                "unlocked_dioramas": self.unlocked_dioramas,
                "treasures": self.treasures,
                "visitor_codex": self.visitor_codex,
                "skill_xp": self.skill_xp,
                "capsules_available": self.capsules_available,
                "gacha_tickets": dict(self.gacha_tickets),
                "capsule_progress_sec": round(self.capsule_progress_sec, 2),
                "pity_counter": self.pity_counter,
                "pity_states": self.pity_states,
                "craft_mileage": self.craft_mileage,
                "duplication_tokens": dict(self.duplication_tokens),
                "awakened_stars": dict(self.awakened_stars),
                "shiny_variants": {k: list(v) for k, v in self.shiny_variants.items()},
                "unlocked_motions": list(self.unlocked_motions),
                "unlocked_speech_packs": list(self.unlocked_speech_packs),
                "active_speech_pack": self.active_speech_pack,
                "active_synergies": list(self.active_synergies)[:3],
                "rare_memories": list(self.rare_memories)[-8:],
                "starter_pulls_used": self.starter_pulls_used,
                "starter_archived": self.starter_archived,
                "starter_epic_obtained": self.starter_epic_obtained,
                "total_pulls": self.total_pulls,
                "pull_milestones_claimed": list(self.pull_milestones_claimed),
                "codex_milestones_claimed": list(self.codex_milestones_claimed),
                "daily_economy_state": dict(self.daily_economy_state),
                "economy_sinks": dict(self.economy_sinks),
                "total_capsules_opened": self.total_capsules_opened,
                "treat_active_until": round(self.treat_active_until, 2),
                "last_morning_parcel_date": self.last_morning_parcel_date,
                "toy_records": self.toy_records,
                "inventory": self.inventory,
                "farm_stage": self.farm_stage,
                "farm_watered_at": self.farm_watered_at,
                "typing_stats": self.typing_stats,
                "aquarium_fish": self.aquarium_fish,
                "fish_codex": self.fish_codex,
                "aquarium_feed_count": self.aquarium_feed_count,
                "work_seeds": int(self.work_seeds),
                "functional_upgrades": dict(self.functional_upgrades),
                "unlocked_rare_visitors": dict(self.unlocked_rare_visitors),
                "last_active_ts": round(float(self.last_active_ts), 3),
                "last_rest_gift_ts": round(float(self.last_rest_gift_ts), 3),
                "rest_gifts_claimed": int(self.rest_gifts_claimed),
                "first_seen_ts": round(float(self.first_seen_ts), 3),
                "evolution_axes": dict(self.evolution_axes),
                "evolution_milestones": dict(self.evolution_milestones),
            }
            tmp_path = self.save_path.with_suffix(".json.tmp")
            tmp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_path, self.save_path)
        except Exception as e:
            sys.stderr.write(f"[AmbientState] Save error: {e}\n")

    def load(self) -> None:
        src_path = self.save_path if self.save_path.exists() else (
            self.legacy_save_path if self.legacy_save_path.exists() else None
        )
        if src_path is None:
            return
        try:
            data = json.loads(src_path.read_text(encoding="utf-8"))
            wv = str(data.get("worldview", "cozy"))
            self.worldview = wv if wv in WORLDVIEW_INFO else "cozy"
            self.work_safe_mode = bool(data.get("work_safe_mode", False))
            self.zen_mode = bool(data.get("zen_mode", False))
            self.auto_hide_fullscreen = bool(data.get("auto_hide_fullscreen", True))
            self.pet_level = max(1, int(data.get("pet_level", 1)))
            self.pet_xp = max(0, int(data.get("pet_xp", 0)))
            self.gold = max(0, int(data.get("gold", 250)))
            if isinstance(data.get("unlocked_rare_stones"), list):
                self.unlocked_rare_stones = [
                    str(k) for k in data["unlocked_rare_stones"]
                    if k in RARE_STONE_CATALOG or _is_known_gacha_key("stone", str(k))
                ]
            if isinstance(data.get("rare_stone_counts"), dict):
                self.rare_stone_counts = {
                    str(k): int(v) for k, v in data["rare_stone_counts"].items()
                    if k in RARE_STONE_CATALOG or _is_known_gacha_key("stone", str(k))
                }
            if isinstance(data.get("unlocked_props"), list):
                self.unlocked_props = list(dict.fromkeys([
                    "potted_plant",
                    *[
                        str(k) for k in data["unlocked_props"]
                        if k in CAMP_PROP_CATALOG or _is_known_gacha_key("prop", str(k))
                    ],
                ]))
            if isinstance(data.get("active_props"), list):
                self.active_props = [
                    str(k) for k in data["active_props"]
                    if k in CAMP_PROP_CATALOG or _is_known_gacha_key("prop", str(k))
                ]
            if isinstance(data.get("unlocked_hats"), list):
                self.unlocked_hats = list(dict.fromkeys([
                    "none",
                    "leaf_sprout",
                    *[
                        str(k) for k in data["unlocked_hats"]
                        if k in PET_HAT_CATALOG or _is_known_gacha_key("hat", str(k))
                    ],
                ]))
            hat = str(data.get("equipped_hat", "none"))
            self.equipped_hat = hat if (hat in PET_HAT_CATALOG or _is_known_gacha_key("hat", hat)) else "none"
            if isinstance(data.get("unlocked_dioramas"), list):
                self.unlocked_dioramas = list(dict.fromkeys(str(k) for k in data["unlocked_dioramas"] if str(k)))
            if isinstance(data.get("treasures"), dict):
                for k in TREASURE_CATALOG:
                    self.treasures[k] = max(0, int(data["treasures"].get(k, 0)))
            if "star_shards" in data:
                self.star_shards = max(0, int(data.get("star_shards", 0)))
            if isinstance(data.get("visitor_codex"), dict):
                self.visitor_codex = dict(data["visitor_codex"])
            if isinstance(data.get("skill_xp"), dict):
                self.skill_xp = {str(k): int(v) for k, v in data["skill_xp"].items()}

            # Non-destructive migration for gacha_tickets & capsules_available
            if isinstance(data.get("gacha_tickets"), dict):
                gt = data["gacha_tickets"]
                self.gacha_tickets = {
                    "standard": max(0, int(gt.get("standard", data.get("capsules_available", 1)))),
                    "pickup": max(0, int(gt.get("pickup", 0))),
                    "starter": max(0, int(gt.get("starter", 10))),
                }
            else:
                self.gacha_tickets = {
                    "standard": max(0, int(data.get("capsules_available", 1))),
                    "pickup": 0,
                    "starter": 10,
                }

            self.capsule_progress_sec = max(0.0, float(data.get("capsule_progress_sec", 0.0)))
            self.pity_counter = max(0, int(data.get("pity_counter", 0)))
            self._last_synced_pity_counter = self.pity_counter
            self.total_capsules_opened = max(0, int(data.get("total_capsules_opened", 0)))

            # Non-destructive migration for dual pity_states
            raw_pity = data.get("pity_states")
            if isinstance(raw_pity, dict):
                for bucket in ("standard", "pickup", "starter"):
                    entry = raw_pity.get(bucket)
                    if isinstance(entry, dict):
                        self.pity_states[bucket] = {
                            "pity_epic": max(0, int(entry.get("pity_epic", entry.get("epic", 0)))),
                            "pity_leg": max(0, int(entry.get("pity_leg", entry.get("legendary", 0)))),
                            "pickup_guaranteed": bool(entry.get("pickup_guaranteed", False)),
                            "epic_pickup_guaranteed": bool(entry.get("epic_pickup_guaranteed", False)),
                        }
            elif self.pity_counter > 0:
                self.pity_states["standard"]["pity_leg"] = min(59, self.pity_counter)
                self.pity_states["standard"]["pity_epic"] = min(14, self.pity_counter)

            self.craft_mileage = max(0, int(data.get("craft_mileage", 0)))
            if isinstance(data.get("duplication_tokens"), dict):
                for tier in RARITY_META_V2:
                    self.duplication_tokens[tier] = max(0, int(data["duplication_tokens"].get(tier, 0)))
            if isinstance(data.get("awakened_stars"), dict):
                self.awakened_stars = {
                    str(k): max(0, min(5, int(v))) for k, v in data["awakened_stars"].items()
                }
            if isinstance(data.get("shiny_variants"), dict):
                self.shiny_variants = {
                    str(k): list(dict.fromkeys(str(x) for x in v if str(x)))
                    for k, v in data["shiny_variants"].items()
                    if isinstance(v, list)
                }
            if isinstance(data.get("unlocked_motions"), list):
                self.unlocked_motions = list(dict.fromkeys(str(k) for k in data["unlocked_motions"] if str(k)))
            if isinstance(data.get("unlocked_speech_packs"), list):
                self.unlocked_speech_packs = list(dict.fromkeys(str(k) for k in data["unlocked_speech_packs"] if str(k)))
            self.active_speech_pack = str(data.get("active_speech_pack", "") or "")
            if isinstance(data.get("active_synergies"), list):
                self.active_synergies = list(dict.fromkeys(str(k) for k in data["active_synergies"] if str(k)))[:3]
            if isinstance(data.get("rare_memories"), list):
                self.rare_memories = [dict(m) for m in data["rare_memories"] if isinstance(m, dict)][-8:]
            self.starter_pulls_used = max(0, int(data.get("starter_pulls_used", 0)))
            self.starter_archived = bool(data.get("starter_archived", self.starter_pulls_used >= 20))
            self.starter_epic_obtained = bool(data.get("starter_epic_obtained", False))
            self.total_pulls = max(
                self.total_capsules_opened,
                int(data.get("total_pulls", self.total_capsules_opened)),
            )
            if isinstance(data.get("pull_milestones_claimed"), list):
                self.pull_milestones_claimed = [int(x) for x in data["pull_milestones_claimed"]]
            if isinstance(data.get("codex_milestones_claimed"), list):
                self.codex_milestones_claimed = [int(x) for x in data["codex_milestones_claimed"]]
            if isinstance(data.get("daily_economy_state"), dict):
                self.daily_economy_state = dict(data["daily_economy_state"])
            if isinstance(data.get("economy_sinks"), dict):
                self.economy_sinks.update(dict(data["economy_sinks"]))

            self.schema_version = 2
            self.treat_active_until = max(0.0, float(data.get("treat_active_until", 0.0)))
            self.last_morning_parcel_date = str(data.get("last_morning_parcel_date", ""))
            if isinstance(data.get("toy_records"), dict):
                for tk in self.toy_records:
                    self.toy_records[tk] = max(0, int(data["toy_records"].get(tk, 0)))
            if isinstance(data.get("inventory"), dict):
                self.inventory.update({str(k): int(v) for k, v in data["inventory"].items()})
            self.farm_stage = max(0, int(data.get("farm_stage", self.farm_stage)))
            self.farm_watered_at = max(0.0, float(data.get("farm_watered_at", self.farm_watered_at)))
            if isinstance(data.get("aquarium_fish"), list):
                valid_fish = [f for f in data["aquarium_fish"] if isinstance(f, dict) and f.get("id") in FISH_CATALOG]
                if valid_fish:
                    self.aquarium_fish = valid_fish[:12]
            if isinstance(data.get("fish_codex"), dict):
                self.fish_codex = {str(k): max(1, int(v)) for k, v in data["fish_codex"].items() if k in FISH_CATALOG}
            self.aquarium_feed_count = max(0, int(data.get("aquarium_feed_count", 0)))
            self.work_seeds = max(0, int(data.get("work_seeds", 0)))
            if isinstance(data.get("functional_upgrades"), dict):
                self.functional_upgrades = {
                    str(k): max(0, int(v)) for k, v in data["functional_upgrades"].items()
                }
            if isinstance(data.get("unlocked_rare_visitors"), dict):
                self.unlocked_rare_visitors = {
                    str(k): dict(v) for k, v in data["unlocked_rare_visitors"].items() if isinstance(v, dict)
                }
            if "last_active_ts" in data:
                self.last_active_ts = max(0.0, float(data.get("last_active_ts", self.last_active_ts)))
            self.last_rest_gift_ts = max(0.0, float(data.get("last_rest_gift_ts", 0.0)))
            self.rest_gifts_claimed = max(0, int(data.get("rest_gifts_claimed", 0)))
            if "first_seen_ts" in data:
                self.first_seen_ts = max(0.0, float(data.get("first_seen_ts", self.first_seen_ts)))
            if isinstance(data.get("evolution_axes"), dict):
                for ax in self._EVOLUTION_AXES:
                    self.evolution_axes[ax] = max(0.0, float(data["evolution_axes"].get(ax, 0.0)))
            if isinstance(data.get("evolution_milestones"), dict):
                em = data["evolution_milestones"]
                self.evolution_milestones = {
                    "unlocked_days": sorted(set(int(x) for x in (em.get("unlocked_days") or []))),
                    "axis_milestones": {
                        str(k): sorted(set(int(d) for d in v))
                        for k, v in (em.get("axis_milestones") or {}).items()
                        if isinstance(v, list)
                    },
                    "accessories": list(dict.fromkeys(str(x) for x in (em.get("accessories") or []) if str(x))),
                    "idle_habits": list(dict.fromkeys(str(x) for x in (em.get("idle_habits") or []) if str(x))),
                    "seasonal_tones": list(dict.fromkeys(str(x) for x in (em.get("seasonal_tones") or []) if str(x))),
                    "dominant_axis": str(em.get("dominant_axis") or "focus"),
                }
            if isinstance(data.get("typing_stats"), dict):
                ts = data["typing_stats"]
                self.typing_stats["total_keystrokes"] = max(0, int(ts.get("total_keystrokes", 0)))
                self.typing_stats["total_clicks"] = max(0, int(ts.get("total_clicks", 0)))
                if str(ts.get("today_date", "")) == self.typing_stats["today_date"]:
                    self.typing_stats["today_keystrokes"] = max(0, int(ts.get("today_keystrokes", 0)))
                    self.typing_stats["today_clicks"] = max(0, int(ts.get("today_clicks", 0)))
                    self.typing_stats["focus_seconds_today"] = max(0.0, float(ts.get("focus_seconds_today", 0.0)))
                    self.typing_stats["focus_milestones_claimed"] = list(ts.get("focus_milestones_claimed", []))
                    self.typing_stats["daily_milestones_claimed"] = list(ts.get("daily_milestones_claimed", []))
                    self.typing_stats["peak_cpm_today"] = max(0, int(ts.get("peak_cpm_today", 0)))
        except Exception as e:
            sys.stderr.write(f"[AmbientState] Load error: {e}\n")


# Backward-compatible alias for existing verification tests
RPGWorldState = AmbientCompanionState
