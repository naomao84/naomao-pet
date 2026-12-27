"""Cozy Tactile Twilight UI Design Tokens & QSS Loader (Layer 0 — Zero internal UI dependencies)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core import runtime as _rt


# ---------------------------------------------------------------------------
# 1. 3-Level Surface Elevation Palette (Twilight Dark — WCAG 4.5:1+ verified)
# ---------------------------------------------------------------------------
SHELL_BG = "#0F172A"
SHELL_BG_RGBA = "rgba(15, 23, 42, 244)"
CARD_BG = "#1E293B"
SLOT_BG = "#283548"
SLOT_HOVER_BG = "#334155"
BORDER_SUBTLE = "rgba(255, 255, 255, 0.09)"
BORDER_STRONG = "rgba(148, 163, 184, 0.28)"

# Text Tokens (WCAG AA/AAA on #0F172A / #1E293B / #283548)
TEXT_PRIMARY = "#F8FAFC"    # ~17.6:1 on Shell, ~14.2:1 on Card
TEXT_SECONDARY = "#CBD5E1"  # ~12.4:1 on Shell, ~10.0:1 on Card
TEXT_ACCENT_GOLD = "#FBBF24"
TEXT_ACCENT_MINT = "#34D399"
TEXT_ACCENT_SKY = "#38BDF8"
TEXT_ACCENT_VIOLET = "#A78BFA"

# Tactile 3D Bevel CTA Tokens (all foreground/background pairs >= 4.5:1)
CTA_EMERALD_BG = "#047857"
CTA_EMERALD_TOP = "#059669"
CTA_EMERALD_HOVER = "#059669"
CTA_EMERALD_BEVEL = "#022C22"
CTA_EMERALD_HIGHLIGHT = "#34D399"
CTA_EMERALD_TEXT = "#F8FAFC"  # 5.3:1 on #047857

CTA_AMBER_BG = "#F59E0B"
CTA_AMBER_TOP = "#FBBF24"
CTA_AMBER_HOVER = "#FBBF24"
CTA_AMBER_BEVEL = "#B45309"
CTA_AMBER_HIGHLIGHT = "#FDE68A"
CTA_AMBER_TEXT = "#1C1917"    # 9.1:1 on #F59E0B

CTA_SKY_BG = "#0369A1"
CTA_SKY_TOP = "#0284C7"
CTA_SKY_HOVER = "#0284C7"
CTA_SKY_BEVEL = "#0C4A6E"
CTA_SKY_HIGHLIGHT = "#38BDF8"
CTA_SKY_TEXT = "#F8FAFC"      # 5.7:1 on #0369A1

CTA_VIOLET_BG = "#6D28D9"
CTA_VIOLET_TOP = "#7C3AED"
CTA_VIOLET_BEVEL = "#4C1D95"
CTA_VIOLET_HIGHLIGHT = "#A78BFA"
CTA_VIOLET_TEXT = "#F8FAFC"   # 7.4:1 on #6D28D9

# Semantic Cluster Colors (Radial Menu REF 01)
CLUSTER_GROWTH_MINT = "#10B981"
CLUSTER_GROWTH_GOLD = "#F59E0B"
CLUSTER_INTERACT_SKY = "#38BDF8"
CLUSTER_FOCUS_VIOLET = "#A78BFA"
PULSE_BADGE_RED = "#EF4444"

# Layout & Typography Quantitative Constants
RADIUS_SHELL = 18
RADIUS_CARD = 14
RADIUS_SLOT = 11
SPACING_BASE = 8
PADDING_CARD = 12
MIN_BTN_HEIGHT = 44
MIN_FONT_PX = 12

# Rarity Double-Coding (5-Tier V2: Color + 2px Border + Symbol, WCAG >= 4.5:1)
RARITY_ORDER: tuple[str, ...] = ("Common", "Uncommon", "Rare", "Epic", "Legendary")

RARITY_TOKENS: dict[str, dict[str, Any]] = {
    "Common": {
        "color": "#F8FAFC",
        "border_color": "#CBD5E1",
        "symbol": "●",
        "label": "Common",
        "kr": "일반",
        "bg": "rgba(248, 250, 252, 0.12)",
        "pill_bg": "#334155",
        "pill_fg": "#F8FAFC",
        "glow_alpha": 90,
        "rings": 0,
    },
    "Uncommon": {
        "color": "#38BDF8",
        "border_color": "#38BDF8",
        "symbol": "◆",
        "label": "Uncommon",
        "kr": "고급",
        "bg": "rgba(56, 189, 248, 0.15)",
        "pill_bg": "#0C4A6E",
        "pill_fg": "#BAE6FD",
        "glow_alpha": 125,
        "rings": 1,
    },
    "Rare": {
        "color": "#A78BFA",
        "border_color": "#A78BFA",
        "symbol": "★",
        "label": "Rare",
        "kr": "희귀",
        "bg": "rgba(167, 139, 250, 0.17)",
        "pill_bg": "#4C1D95",
        "pill_fg": "#DDD6FE",
        "glow_alpha": 155,
        "rings": 1,
    },
    "Epic": {
        "color": "#F59E0B",
        "border_color": "#F59E0B",
        "symbol": "◈",
        "label": "Epic",
        "kr": "영웅",
        "bg": "rgba(245, 158, 11, 0.18)",
        "pill_bg": "#78350F",
        "pill_fg": "#FEF08A",
        "glow_alpha": 190,
        "rings": 2,
    },
    "Legendary": {
        "color": "#FBBF24",
        "border_color": "#FBBF24",
        "symbol": "♛",
        "label": "Legendary",
        "kr": "전설",
        "bg": "rgba(251, 191, 36, 0.21)",
        "pill_bg": "#78350F",
        "pill_fg": "#FEF9C3",
        "glow_alpha": 230,
        "rings": 3,
        "prism": ("#F472B6", "#A78BFA", "#38BDF8", "#34D399", "#FBBF24", "#FB923C"),
    },
}

RARITY_TOKENS_V2 = RARITY_TOKENS

# Extensible Theme Registry (future Warm Cream switch without breaking callers)
THEMES: dict[str, dict[str, str]] = {
    "twilight_dark": {
        "shell_bg": SHELL_BG,
        "shell_rgba": SHELL_BG_RGBA,
        "card_bg": CARD_BG,
        "slot_bg": SLOT_BG,
        "text_primary": TEXT_PRIMARY,
        "text_secondary": TEXT_SECONDARY,
    },
    "warm_cream": {
        "shell_bg": "#FAF5EE",
        "shell_rgba": "rgba(250, 245, 238, 246)",
        "card_bg": "#FFFDF9",
        "slot_bg": "#F3ECE4",
        "text_primary": "#2B201B",
        "text_secondary": "#5C463C",
    },
}

ACTIVE_THEME_NAME = "twilight_dark"


def _rel_luminance(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        return 0.0
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [(c / 12.92) if c <= 0.03928 else (((c + 0.055) / 1.055) ** 2.4) for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Computes WCAG 2.1 contrast ratio between two #RRGGBB hex colors."""
    l1 = _rel_luminance(fg_hex)
    l2 = _rel_luminance(bg_hex)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def get_wcag_audit_pairs() -> list[tuple[str, str, str]]:
    """Returns critical (label, fg_hex, bg_hex) pairs audited for >= 4.5:1 compliance."""
    return [
        ("Primary text on Shell", TEXT_PRIMARY, SHELL_BG),
        ("Primary text on Card", TEXT_PRIMARY, CARD_BG),
        ("Primary text on Slot", TEXT_PRIMARY, SLOT_BG),
        ("Secondary text on Shell", TEXT_SECONDARY, SHELL_BG),
        ("Secondary text on Card", TEXT_SECONDARY, CARD_BG),
        ("Secondary text on Slot", TEXT_SECONDARY, SLOT_BG),
        ("Emerald CTA text", CTA_EMERALD_TEXT, CTA_EMERALD_BG),
        ("Amber CTA text", CTA_AMBER_TEXT, CTA_AMBER_BG),
        ("Sky CTA text", CTA_SKY_TEXT, CTA_SKY_BG),
        ("Violet CTA text", CTA_VIOLET_TEXT, CTA_VIOLET_BG),
        ("Common rarity pill", RARITY_TOKENS["Common"]["pill_fg"], RARITY_TOKENS["Common"]["pill_bg"]),
        ("Uncommon rarity pill", RARITY_TOKENS["Uncommon"]["pill_fg"], RARITY_TOKENS["Uncommon"]["pill_bg"]),
        ("Rare rarity pill", RARITY_TOKENS["Rare"]["pill_fg"], RARITY_TOKENS["Rare"]["pill_bg"]),
        ("Epic rarity pill", RARITY_TOKENS["Epic"]["pill_fg"], RARITY_TOKENS["Epic"]["pill_bg"]),
        ("Legendary rarity pill", RARITY_TOKENS["Legendary"]["pill_fg"], RARITY_TOKENS["Legendary"]["pill_bg"]),
    ]


def rarity_token(rarity: str) -> dict[str, Any]:
    key = str(rarity or "Common").strip()
    if key in RARITY_TOKENS:
        return RARITY_TOKENS[key]
    low = key.lower()
    for k, tok in RARITY_TOKENS.items():
        if k.lower() == low:
            return tok
    return RARITY_TOKENS["Common"]


def _qss_file_path() -> Path:
    candidates = [
        Path(__file__).resolve().parent / "styles" / "cozy_tactile_dark.qss",
        Path(getattr(_rt, "BASE_DIR", ".")) / "ui" / "styles" / "cozy_tactile_dark.qss",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


_QSS_CACHE: dict[str, str] = {}


def load_twilight_stylesheet(font_family: str | None = None) -> str:
    """Loads offline Cozy Tactile Twilight QSS and injects the active local font family."""
    ff = font_family or getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard") or "Pretendard"
    if ff in _QSS_CACHE:
        return _QSS_CACHE[ff]
    p = _qss_file_path()
    try:
        raw = p.read_text(encoding="utf-8")
    except Exception:
        raw = ""
    rendered = raw.replace("{{FONT_FAMILY}}", f"'{ff}', 'Malgun Gothic', sans-serif")
    _QSS_CACHE[ff] = rendered
    return rendered


def active_theme() -> dict[str, Any]:
    return dict(THEMES.get(ACTIVE_THEME_NAME, THEMES["twilight_dark"]))
