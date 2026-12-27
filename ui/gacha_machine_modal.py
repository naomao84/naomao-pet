"""UnifiedPopupShell-based Gacha Capsule Machine Modal (Phase C — 5-Tier VFX, Tease & 10-Pull Skip)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

from PyQt6.QtCore import QElapsedTimer, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QKeyEvent,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import runtime as _rt
from gacha.sfx import GachaSfxPlayer, get_gacha_sfx_player
from ui.components.popup_shell import UnifiedPopupShell
from ui.theme_tokens import (
    RARITY_ORDER,
    SLOT_BG,
    TEXT_ACCENT_GOLD,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    rarity_token,
)

RARITY_RANK: dict[str, int] = {r: idx for idx, r in enumerate(RARITY_ORDER)}

# Pure visual fakeout probabilities (NEVER alters actual rolled item or rarity)
TEASE_RATES: dict[str, float] = {
    "Common": 0.0,
    "Uncommon": 0.0,
    "Rare": 0.12,
    "Epic": 0.22,
    "Legendary": 0.35,
}
TEASE_FAKE_TIER: dict[str, str] = {
    "Rare": "Uncommon",
    "Epic": "Rare",
    "Legendary": "Epic",
}

SINGLE_DURATION_MS = 2400
MULTI_DURATION_MS = 3200
ANIM_INTERVAL_MS = 33  # ~30 FPS active, 0 FPS idle


@dataclass(frozen=True)
class NormalizedPullCard:
    """Normalized pull result consumed by the modal regardless of engine return shape."""

    item_uid: str
    kind: str
    key: str
    name: str
    rarity: str
    icon: str = "🎁"
    is_duplicate: bool = False
    shards_refunded: int = 0
    shiny_variant: Optional[str] = None
    awakening_level: int = 0

    @property
    def is_new(self) -> bool:
        return not self.is_duplicate


def normalize_pull_result(raw: Any) -> NormalizedPullCard:
    """Converts dict or dataclass pull results from GachaEngine / legacy state into NormalizedPullCard."""
    if isinstance(raw, NormalizedPullCard):
        return raw

    def _get(obj: Any, *names: str, default: Any = None) -> Any:
        for n in names:
            if isinstance(obj, dict) and n in obj and obj[n] is not None:
                return obj[n]
            if hasattr(obj, n):
                val = getattr(obj, n)
                if val is not None:
                    return val
        return default

    item = _get(raw, "item", default=None)
    src = item if item is not None else raw
    uid = str(_get(raw, "item_uid", "uid", default="") or _get(src, "item_uid", "uid", "id", default=""))
    kind = str(_get(src, "kind", "category", default="") or "")
    key = str(_get(src, "key", "item_key", "id", default="") or "")
    if ":" in uid and (not kind or not key):
        p_kind, p_key = uid.split(":", 1)
        kind = kind or p_kind
        key = key or p_key
    if not uid and kind and key:
        uid = f"{kind}:{key}"
    name = str(_get(src, "name", default=key or uid or "신비한 선물"))
    rarity = str(_get(raw, "rarity", default=_get(src, "rarity", default="Common")) or "Common")
    if rarity not in RARITY_RANK:
        rarity = rarity_token(rarity)["label"]
    icon = str(_get(src, "icon", default="🎁") or "🎁")

    is_dup_val = _get(raw, "is_duplicate", default=None)
    if is_dup_val is None:
        is_new_val = _get(raw, "is_new", default=None)
        is_dup = (not bool(is_new_val)) if is_new_val is not None else False
    else:
        is_dup = bool(is_dup_val)

    shards = int(
        _get(raw, "shards_refunded", "star_shards_refunded", "refund_shards", "shards_gained", default=0) or 0
    )
    shiny = _get(raw, "shiny_variant", "variant", default=None)
    if shiny in ("", "normal", None):
        shiny = None
    awakening = int(_get(raw, "awakening_level", "awakening", default=0) or 0)
    return NormalizedPullCard(
        item_uid=uid,
        kind=kind or "hat",
        key=key or uid,
        name=name,
        rarity=rarity,
        icon=icon,
        is_duplicate=is_dup,
        shards_refunded=shards,
        shiny_variant=str(shiny) if shiny else None,
        awakening_level=awakening,
    )


def roll_tease(actual_rarity: str, rng: Optional[random.Random] = None) -> tuple[bool, str]:
    """Pure visual fakeout roll. Returns (is_tease, initial_preview_rarity). Never mutates actual rarity."""
    norm = rarity_token(actual_rarity)["label"]
    prob = TEASE_RATES.get(norm, 0.0)
    if prob <= 0.0:
        return False, norm
    r = rng.random() if rng is not None else random.random()
    if r < prob:
        return True, TEASE_FAKE_TIER.get(norm, norm)
    return False, norm


def _out_bounce(t: float) -> float:
    t = max(0.0, min(1.0, t))
    if t < 1.0 / 2.75:
        return 7.5625 * t * t
    if t < 2.0 / 2.75:
        t -= 1.5 / 2.75
        return 7.5625 * t * t + 0.75
    if t < 2.5 / 2.75:
        t -= 2.25 / 2.75
        return 7.5625 * t * t + 0.9375
    t -= 2.625 / 2.75
    return 7.5625 * t * t + 0.984375


class _CapsuleStageCanvas(QWidget):
    """Lightweight QPainter capsule machine dome rendering drop -> shake/tease -> 5-tier reveal."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(188)
        self._stage = "idle"
        self._elapsed_ms = 0
        self._is_multi = False
        self._actual_rarity = "Common"
        self._preview_rarity = "Common"
        self._is_tease = False
        self._hero_card: Optional[NormalizedPullCard] = None
        self._hero_pix: Optional[QPixmap] = None
        self._banner_label = "상시 별빛 캡슐"

    def set_state(
        self,
        *,
        stage: str,
        elapsed_ms: int,
        is_multi: bool,
        actual_rarity: str,
        preview_rarity: str,
        is_tease: bool,
        hero_card: Optional[NormalizedPullCard],
        hero_pix: Optional[QPixmap],
        banner_label: str,
    ) -> None:
        self._stage = stage
        self._elapsed_ms = elapsed_ms
        self._is_multi = is_multi
        self._actual_rarity = actual_rarity
        self._preview_rarity = preview_rarity
        self._is_tease = is_tease
        self._hero_card = hero_card
        self._hero_pix = hero_pix
        self._banner_label = banner_label
        self.update()

    def _active_rarity(self) -> str:
        if self._is_tease and self._stage in ("insert", "shake"):
            return self._preview_rarity
        return self._actual_rarity

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w, h = float(self.width()), float(self.height())
        rar = self._active_rarity()
        tok = rarity_token(rar)
        accent = QColor(tok["color"])
        t_ms = float(self._elapsed_ms)

        # Stage background card
        bg_grad = QLinearGradient(0.0, 0.0, 0.0, h)
        bg_grad.setColorAt(0.0, QColor("#172033"))
        bg_grad.setColorAt(1.0, QColor("#0F172A"))
        p.setBrush(bg_grad)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 120), 1.6))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 14.0, 14.0)

        # Top banner & coin slot indicator
        slot_lit = self._stage != "idle"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FBBF24") if slot_lit else QColor("#334155"))
        p.drawRoundedRect(QRectF(w - 64.0, 10.0, 50.0, 8.0), 4.0, 4.0)

        ff = getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard")
        f_top = QFont(ff, 10, QFont.Weight.Bold)
        f_top.setPixelSize(11)
        p.setFont(f_top)
        p.setPen(QColor(TEXT_SECONDARY))
        p.drawText(QRectF(14.0, 7.0, w - 90.0, 18.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._banner_label)

        cx, cy = w * 0.5, h * 0.48
        # Compute capsule offsets & split based on stage
        ox, oy = 0.0, 0.0
        split_gap = 0.0
        glow_alpha = int(tok.get("glow_alpha", 110))
        flash_alpha = 0.0
        crack_progress = 0.0

        if self._stage == "insert":
            dur = 250.0 if self._is_multi else 350.0
            u = min(1.0, t_ms / dur)
            oy = -28.0 * (1.0 - _out_bounce(u))
            glow_alpha = int(glow_alpha * (0.45 + 0.35 * u))
        elif self._stage == "shake":
            start = 250.0 if self._is_multi else 350.0
            dur = 650.0 if self._is_multi else 800.0
            local = max(0.0, t_ms - start)
            if self._is_tease and not self._is_multi and local >= 400.0:
                # 180ms dramatic stillness before crack
                ox = 0.0
            else:
                u = min(1.0, local / dur)
                amp = 3.0 + 4.0 * u
                ox = math.sin(local * 0.001 * 18.0 * 2.0 * math.pi) * amp
            pulse = 0.75 + 0.25 * math.sin(local * 0.015)
            glow_alpha = int(glow_alpha * pulse)
        elif self._stage == "tease":
            local = max(0.0, t_ms - (700.0 if self._is_multi else 930.0))
            crack_progress = min(1.0, local / 200.0)
            oy = -8.0 * math.sin(crack_progress * math.pi)
            if self._actual_rarity == "Legendary":
                ox = math.sin(local * 0.08) * 2.5
            glow_alpha = min(245, int(glow_alpha * 1.15))
        elif self._stage == "reveal":
            start = 900.0 if self._is_multi else 1150.0
            dur = 800.0 if self._is_multi else 500.0
            u = min(1.0, max(0.0, (t_ms - start) / dur))
            split_gap = 28.0 * min(1.0, u * 1.5)
            flash_alpha = 0.85 * (1.0 - u) + 0.22
        elif self._stage == "card":
            split_gap = 28.0
            flash_alpha = 0.20

        # Glow aura (Legendary uses rotating 6-color prism QConicalGradient)
        aura_r = 74.0 if self._stage in ("reveal", "card") else 62.0
        if rar == "Legendary" and self._stage in ("tease", "reveal", "card"):
            cg = QConicalGradient(cx, cy, (t_ms * 0.18) % 360.0)
            prism = tok.get("prism", ("#F472B6", "#A78BFA", "#38BDF8", "#34D399", "#FBBF24", "#FB923C"))
            for idx, col in enumerate(prism):
                c = QColor(col)
                c.setAlpha(min(220, glow_alpha))
                cg.setColorAt(idx / float(len(prism)), c)
            c0 = QColor(prism[0])
            c0.setAlpha(min(220, glow_alpha))
            cg.setColorAt(1.0, c0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(cg)
            p.drawEllipse(QRectF(cx - aura_r, cy - aura_r, aura_r * 2.0, aura_r * 2.0))
        else:
            rg = QRadialGradient(cx, cy, aura_r)
            rg.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), min(235, glow_alpha)))
            rg.setColorAt(0.65, QColor(accent.red(), accent.green(), accent.blue(), max(20, glow_alpha // 3)))
            rg.setColorAt(1.0, QColor(15, 23, 42, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rg)
            p.drawEllipse(QRectF(cx - aura_r, cy - aura_r, aura_r * 2.0, aura_r * 2.0))

        # Concentric rarity rings on reveal/card
        rings = int(tok.get("rings", 0))
        if rings > 0 and self._stage in ("tease", "reveal", "card"):
            for r_idx in range(rings):
                rad = 46.0 + r_idx * 13.0
                rc = QColor(accent)
                rc.setAlpha(max(45, 160 - r_idx * 42))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(rc, 1.8))
                p.drawEllipse(QRectF(cx - rad, cy - rad, rad * 2.0, rad * 2.0))

        # Capsule halves (hidden once hero card settles in single mode)
        if self._stage in ("idle", "insert", "shake", "tease", "reveal"):
            cap_x = cx + ox
            cap_y = cy + oy
            r_cap = 34.0
            # Lower half
            p.setBrush(QColor("#334155"))
            p.setPen(QPen(QColor("#CBD5E1"), 1.6))
            p.drawChord(
                QRectF(cap_x - r_cap, cap_y - r_cap + split_gap * 0.5, r_cap * 2.0, r_cap * 2.0),
                180 * 16,
                180 * 16,
            )
            # Upper glass dome tinted by active tier
            top_c = QColor(accent)
            top_c.setAlpha(185)
            p.setBrush(top_c)
            p.setPen(QPen(QColor("#F8FAFC"), 1.6))
            p.drawChord(
                QRectF(cap_x - r_cap, cap_y - r_cap - split_gap * 0.5, r_cap * 2.0, r_cap * 2.0),
                0,
                180 * 16,
            )
            # Center latch band
            if split_gap < 8.0:
                p.setBrush(QColor("#F8FAFC"))
                p.setPen(QPen(QColor("#0F172A"), 1.4))
                p.drawEllipse(QRectF(cap_x - 8.0, cap_y - 8.0, 16.0, 16.0))

            # Tease zigzag cracks
            if crack_progress > 0.0:
                upg_col = QColor(rarity_token(self._actual_rarity)["color"])
                p.setPen(QPen(upg_col, 2.4))
                branches = 5 if self._actual_rarity == "Legendary" else (3 if self._actual_rarity == "Epic" else 1)
                for b in range(branches):
                    angle = -math.pi * 0.5 + (b - (branches - 1) * 0.5) * 0.45
                    dist = 32.0 * crack_progress
                    mid_x = cap_x + math.cos(angle + 0.25) * dist * 0.55
                    mid_y = cap_y + math.sin(angle + 0.25) * dist * 0.55
                    end_x = cap_x + math.cos(angle) * dist
                    end_y = cap_y + math.sin(angle) * dist
                    p.drawLine(QPointF(cap_x, cap_y), QPointF(mid_x, mid_y))
                    p.drawLine(QPointF(mid_x, mid_y), QPointF(end_x, end_y))

        # Reveal flash veil
        if flash_alpha > 0.05 and self._stage == "reveal":
            fc = QColor(accent)
            fc.setAlpha(int(min(210, flash_alpha * 180)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fc)
            p.drawEllipse(QRectF(cx - 56.0, cy - 56.0, 112.0, 112.0))

        # Hero item showcase in card stage
        if self._stage == "card" and self._hero_card is not None:
            card = self._hero_card
            if self._hero_pix is not None and not self._hero_pix.isNull():
                sc = self._hero_pix.scaled(74, 74, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(int(round(cx - sc.width() * 0.5)), int(round(cy - sc.height() * 0.5 - 8.0)), sc)
            else:
                f_ico = QFont(ff, 28)
                p.setFont(f_ico)
                p.setPen(QColor(TEXT_PRIMARY))
                p.drawText(QRectF(cx - 40.0, cy - 44.0, 80.0, 72.0), Qt.AlignmentFlag.AlignCenter, card.icon)

            # NEW! pulse badge or duplicate shard tag
            badge_txt = f"중복 → ✨+{card.shards_refunded}" if card.is_duplicate else "NEW!"
            if card.shiny_variant:
                badge_txt = f"✨SHINY · {badge_txt}"
            bf = QFont(ff, 9, QFont.Weight.ExtraBold)
            bf.setPixelSize(11)
            p.setFont(bf)
            bw = max(54.0, float(QFontMetrics(bf).horizontalAdvance(badge_txt)) + 16.0)
            brect = QRectF(w - bw - 14.0, 26.0, bw, 22.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#334155") if card.is_duplicate else QColor("#EF4444"))
            p.drawRoundedRect(brect, 11.0, 11.0)
            p.setPen(QColor("#F8FAFC"))
            p.drawText(brect, Qt.AlignmentFlag.AlignCenter, badge_txt)

            # Bottom title + double-coded rarity pill
            f_name = QFont(ff, 12, QFont.Weight.ExtraBold)
            f_name.setPixelSize(14)
            p.setFont(f_name)
            p.setPen(QColor(TEXT_PRIMARY))
            title_line = f"{tok['symbol']} [{tok['kr']}] {card.name}"
            if self._is_multi:
                title_line = f"최고 등급 · {title_line}"
            p.drawText(QRectF(12.0, h - 34.0, w - 24.0, 26.0), Qt.AlignmentFlag.AlignCenter, title_line)
        else:
            stage_caption = {
                "idle": "캡슐 투입 대기 중...",
                "insert": "🪙 캡슐 투입!",
                "shake": "✨ 두근두근 흔들리는 중...",
                "tease": "⚡ 승격 균열 발생!!",
                "reveal": f"{tok['symbol']} {tok['kr']} 등급 개방!",
            }.get(self._stage, "")
            f_cap = QFont(ff, 11, QFont.Weight.ExtraBold)
            f_cap.setPixelSize(12)
            p.setFont(f_cap)
            p.setPen(QColor(TEXT_ACCENT_GOLD if self._stage in ("tease", "reveal") else TEXT_SECONDARY))
            p.drawText(QRectF(12.0, h - 32.0, w - 24.0, 24.0), Qt.AlignmentFlag.AlignCenter, stage_caption)

        p.end()


class _MiniResultCard(QFrame):
    """Reusable slot card for the 2x5 10-pull summary grid (zero per-pull allocation)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(78)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 5, 6, 5)
        lay.setSpacing(2)
        self._top_lbl = QLabel("", self)
        self._top_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._top_lbl.setStyleSheet("background: transparent; border: none; font-size: 11px; font-weight: 800;")
        self._name_lbl = QLabel("", self)
        self._name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._name_lbl.setWordWrap(True)
        self._name_lbl.setStyleSheet("background: transparent; border: none; color: #F8FAFC; font-size: 11px; font-weight: 700;")
        self._tag_lbl = QLabel("", self)
        self._tag_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tag_lbl.setStyleSheet("background: transparent; border: none; color: #CBD5E1; font-size: 10px; font-weight: 800;")
        lay.addWidget(self._top_lbl)
        lay.addWidget(self._name_lbl, 1)
        lay.addWidget(self._tag_lbl)

    def bind_card(self, card: NormalizedPullCard) -> None:
        tok = rarity_token(card.rarity)
        border = tok["color"]
        bg = "#2E2A1E" if card.rarity == "Legendary" else ("#2B251B" if card.rarity == "Epic" else SLOT_BG)
        self.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border: 2px solid {border}; border-radius: 10px; }}"
        )
        self._top_lbl.setText(f"{card.icon} {tok['symbol']} {tok['kr']}")
        self._top_lbl.setStyleSheet(
            f"background: transparent; border: none; color: {tok['pill_fg']}; font-size: 10.5px; font-weight: 800;"
        )
        short_name = card.name if len(card.name) <= 10 else card.name[:9] + "…"
        self._name_lbl.setText(short_name)
        if card.is_duplicate:
            self._tag_lbl.setText(f"중복 ✨+{card.shards_refunded}")
            self._tag_lbl.setStyleSheet("background: transparent; border: none; color: #38BDF8; font-size: 10px; font-weight: 800;")
        else:
            shiny_pfx = "✨" if card.shiny_variant else ""
            self._tag_lbl.setText(f"{shiny_pfx}NEW!")
            self._tag_lbl.setStyleSheet("background: transparent; border: none; color: #F87171; font-size: 10px; font-weight: 800;")


class GachaMachineModal(UnifiedPopupShell):
    """UnifiedPopupShell capsule machine modal with 5-tier reveal, tease fakeout, 10-pull skip & keyboard support."""

    sequence_started = pyqtSignal(str, int)  # banner_id, count
    tease_triggered = pyqtSignal(str, str)   # fake_tier, actual_tier
    sequence_completed = pyqtSignal(list)    # list[NormalizedPullCard]
    pull_again_requested = pyqtSignal(str, int)  # banner_id, count

    def __init__(
        self,
        *,
        sfx_player: Optional[GachaSfxPlayer] = None,
        on_3d_trigger: Optional[Callable[[str, bool, bool], None]] = None,
        accept_focus: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(
            title="별빛 캡슐 머신",
            icon_text="🎰",
            show_currency=True,
            show_shield=False,
            accept_focus=accept_focus,
            always_on_top=True,
            parent=parent,
        )
        self.setFixedSize(548, 488)
        self._sfx = sfx_player or get_gacha_sfx_player()
        self._on_3d_trigger = on_3d_trigger
        self._thumb_cache: dict[str, QPixmap] = {}

        self._banner_id = "standard"
        self._cards: list[NormalizedPullCard] = []
        self._hero_card: Optional[NormalizedPullCard] = None
        self._is_multi = False
        self._is_tease = False
        self._preview_rarity = "Common"
        self._quiet_mode = False
        self._sfx_enabled = True
        self._stage = "idle"
        self._fired_stages: set[str] = set()
        self._revealed_grid_count = 0

        self._elapsed = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(ANIM_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)

        self._build_ui()
        self._bind_shortcuts()
        self.hide()

    def _bind_shortcuts(self) -> None:
        self._shortcuts: list[QShortcut] = []
        for seq, handler in (
            ("Escape", self._on_escape_shortcut),
            ("Space", self._on_skip_or_close_shortcut),
            ("Return", self._on_skip_or_close_shortcut),
            ("S", self._on_skip_or_close_shortcut),
        ):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(handler)
            self._shortcuts.append(sc)

    def _on_escape_shortcut(self) -> None:
        self.stop_sequence()
        self._on_shell_close_clicked()

    def _on_skip_or_close_shortcut(self) -> None:
        if self._timer.isActive():
            self.skip_animation()
        else:
            self._on_shell_close_clicked()

    def _build_ui(self) -> None:
        # Stage canvas
        self._stage_canvas = _CapsuleStageCanvas(self._shell_card)
        self.body_layout.addWidget(self._stage_canvas)

        # Reusable 2x5 mini result grid (shown for 10-pull, hidden for 1-pull)
        self._grid_frame = QFrame(self._shell_card)
        self._grid_frame.setProperty("surface", "card")
        self._grid_frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        glay = QGridLayout(self._grid_frame)
        glay.setContentsMargins(8, 8, 8, 8)
        glay.setSpacing(6)
        self._result_cards: list[_MiniResultCard] = []
        for idx in range(10):
            mc = _MiniResultCard(self._grid_frame)
            mc.hide()
            self._result_cards.append(mc)
            glay.addWidget(mc, idx // 5, idx % 5)
        self._grid_frame.hide()
        self.body_layout.addWidget(self._grid_frame)

        # Single-pull summary card strip
        self._summary_lbl = QLabel("캡슐을 투입하면 결과가 여기에 표시됩니다.", self._shell_card)
        self._summary_lbl.setWordWrap(True)
        self._summary_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._summary_lbl.setStyleSheet(
            "background: #1E293B; color: #CBD5E1; border: 1px solid rgba(255,255,255,0.08); "
            "border-radius: 10px; padding: 8px 12px; font-size: 12px; font-weight: 700;"
        )
        self.body_layout.addWidget(self._summary_lbl)

        # Footer action bar: Skip / Pull Again / Close (all >= 42px tactile targets)
        foot = QHBoxLayout()
        foot.setSpacing(8)

        self._btn_skip = QPushButton("건너뛰기 ⏭ (Space)", self._shell_card)
        self._btn_skip.setProperty("variant", "secondary")
        self._btn_skip.setMinimumHeight(42)
        self._btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_skip.setToolTip("연출을 즉시 건너뛰고 결과를 모두 확인합니다 (Space / S)")
        self._btn_skip.clicked.connect(self.skip_animation)
        foot.addWidget(self._btn_skip, 1)

        self._btn_again = QPushButton("🎰 한 번 더 뽑기", self._shell_card)
        self._btn_again.setProperty("variant", "amber")
        self._btn_again.setMinimumHeight(42)
        self._btn_again.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_again.clicked.connect(self._on_pull_again_clicked)
        self._btn_again.setEnabled(False)
        foot.addWidget(self._btn_again, 1)

        self._btn_confirm = QPushButton("확인 (Esc)", self._shell_card)
        self._btn_confirm.setProperty("variant", "emerald")
        self._btn_confirm.setMinimumHeight(42)
        self._btn_confirm.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_confirm.clicked.connect(self._on_shell_close_clicked)
        foot.addWidget(self._btn_confirm, 1)

        self.body_layout.addLayout(foot)

    @property
    def stage(self) -> str:
        return self._stage

    @property
    def is_animating(self) -> bool:
        return self._timer.isActive()

    @property
    def is_tease(self) -> bool:
        return self._is_tease

    def _thumb_pixmap(self, kind: str, key: str) -> Optional[QPixmap]:
        ck = f"{kind}:{key}"
        if ck in self._thumb_cache:
            return self._thumb_cache[ck]
        base = Path(getattr(_rt, "BASE_DIR", ".")) / "assets" / "thumbnails"
        p = base / f"{kind}_{key}.png"
        if not p.exists():
            return None
        pm = QPixmap(str(p))
        if pm.isNull():
            return None
        sc = pm.scaled(74, 74, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._thumb_cache[ck] = sc
        return sc

    def play_pull_results(
        self,
        results: Sequence[Any],
        *,
        banner_id: str = "standard",
        banner_label: Optional[str] = None,
        quiet_mode: bool = False,
        sfx_enabled: bool = True,
        rng: Optional[random.Random] = None,
    ) -> list[NormalizedPullCard]:
        """Starts the capsule reveal sequence for 1 or 10 pull results (0ms instant in quiet_mode)."""
        self.stop_sequence()
        self._banner_id = str(banner_id or "standard")
        self._cards = [normalize_pull_result(r) for r in results]
        if not self._cards:
            return []

        self._is_multi = len(self._cards) > 1
        self._hero_card = max(self._cards, key=lambda c: RARITY_RANK.get(c.rarity, 0))
        self._quiet_mode = bool(quiet_mode)
        self._sfx_enabled = bool(sfx_enabled) and not self._quiet_mode
        self._fired_stages.clear()
        self._revealed_grid_count = 0

        b_names = {
            "starter": "🌱 스타터 20회 한정 배너",
            "standard": "✨ 상시 별빛 캡슐",
            "pickup": "🌟 픽업 확률 UP 배너",
        }
        self._banner_label = banner_label or b_names.get(self._banner_id, "✨ 별빛 캡슐")
        self._is_tease, self._preview_rarity = roll_tease(self._hero_card.rarity, rng=rng)

        # Pre-bind reusable 2x5 cards without allocating new widgets
        for idx, slot in enumerate(self._result_cards):
            if idx < len(self._cards):
                slot.bind_card(self._cards[idx])
            slot.hide()
        self._grid_frame.setVisible(self._is_multi)

        self.sequence_started.emit(self._banner_id, len(self._cards))

        if self._quiet_mode:
            # Ghost / Zen / Quiet mode: 0ms immediate result, zero timer, zero SFX
            self._finish_to_cards(play_sfx=False, trigger_3d=False)
            return list(self._cards)

        self._stage = "insert"
        self._btn_skip.setEnabled(True)
        self._btn_again.setEnabled(False)
        self._summary_lbl.setText("캡슐 머신이 돌아가고 있어요... (Space / 건너뛰기 가능)")
        self._elapsed.restart()
        self._play_sfx("sfx_coin_insert")
        self._fired_stages.add("insert")
        self._update_canvas(0)
        self._timer.start()
        return list(self._cards)

    def _play_sfx(self, sfx_id: str) -> None:
        if not self._sfx_enabled:
            return
        self._sfx.play(sfx_id, muted=self._quiet_mode)

    def _trigger_3d(self, rarity: str, is_new: bool, is_tease: bool) -> None:
        if self._on_3d_trigger is not None:
            try:
                self._on_3d_trigger(rarity, is_new, is_tease)
            except Exception:
                pass

    def _update_canvas(self, elapsed_ms: int) -> None:
        pix = (
            self._thumb_pixmap(self._hero_card.kind, self._hero_card.key)
            if self._hero_card is not None
            else None
        )
        self._stage_canvas.set_state(
            stage=self._stage,
            elapsed_ms=elapsed_ms,
            is_multi=self._is_multi,
            actual_rarity=self._hero_card.rarity if self._hero_card else "Common",
            preview_rarity=self._preview_rarity,
            is_tease=self._is_tease,
            hero_card=self._hero_card,
            hero_pix=pix,
            banner_label=self._banner_label,
        )

    def _on_tick(self) -> None:
        ms = int(self._elapsed.elapsed())
        if self._is_multi:
            self._tick_multi(ms)
        else:
            self._tick_single(ms)

    def _tick_single(self, ms: int) -> None:
        if ms < 350:
            self._stage = "insert"
        elif ms < 930 or (not self._is_tease and ms < 1150):
            self._stage = "shake"
            if "shake" not in self._fired_stages:
                self._fired_stages.add("shake")
                self._play_sfx("sfx_capsule_rattle")
        elif self._is_tease and ms < 1150:
            self._stage = "tease"
            if "tease" not in self._fired_stages:
                self._fired_stages.add("tease")
                self._play_sfx("sfx_crack_tease")
                if self._hero_card is not None:
                    self.tease_triggered.emit(self._preview_rarity, self._hero_card.rarity)
        elif ms < 1650:
            self._stage = "reveal"
            if "reveal" not in self._fired_stages and self._hero_card is not None:
                self._fired_stages.add("reveal")
                self._play_sfx("sfx_pop_open")
                if self._sfx_enabled:
                    self._sfx.play_reveal(self._hero_card.rarity, muted=self._quiet_mode)
                self._trigger_3d(self._hero_card.rarity, self._hero_card.is_new, self._is_tease)
        elif ms < SINGLE_DURATION_MS:
            self._stage = "card"
            if "card" not in self._fired_stages:
                self._fired_stages.add("card")
                if self._hero_card is not None and self._hero_card.is_new:
                    self._play_sfx("sfx_new_badge")
                self._render_summary_text()
        else:
            self._finish_to_cards(play_sfx=False, trigger_3d=False)
            return
        self._update_canvas(ms)

    def _tick_multi(self, ms: int) -> None:
        if ms < 250:
            self._stage = "insert"
        elif ms < 700 or (not self._is_tease and ms < 900):
            self._stage = "shake"
            if "shake" not in self._fired_stages:
                self._fired_stages.add("shake")
                self._play_sfx("sfx_capsule_rattle")
        elif self._is_tease and ms < 900:
            self._stage = "tease"
            if "tease" not in self._fired_stages:
                self._fired_stages.add("tease")
                self._play_sfx("sfx_crack_tease")
                if self._hero_card is not None:
                    self.tease_triggered.emit(self._preview_rarity, self._hero_card.rarity)
        elif ms < 1700:
            self._stage = "reveal"
            if "reveal" not in self._fired_stages and self._hero_card is not None:
                self._fired_stages.add("reveal")
                self._play_sfx("sfx_pop_open")
                if self._sfx_enabled:
                    self._sfx.play_reveal(self._hero_card.rarity, muted=self._quiet_mode)
                self._trigger_3d(self._hero_card.rarity, self._hero_card.is_new, self._is_tease)
        elif ms < MULTI_DURATION_MS:
            self._stage = "card"
            stagger_n = min(len(self._cards), 1 + (ms - 1700) // 120)
            while self._revealed_grid_count < stagger_n:
                self._result_cards[self._revealed_grid_count].show()
                self._revealed_grid_count += 1
            if "card" not in self._fired_stages:
                self._fired_stages.add("card")
                if any(c.is_new for c in self._cards):
                    self._play_sfx("sfx_new_badge")
                self._render_summary_text()
        else:
            self._finish_to_cards(play_sfx=False, trigger_3d=False)
            return
        self._update_canvas(ms)

    def _render_summary_text(self) -> None:
        if not self._cards:
            return
        if not self._is_multi:
            c = self._cards[0]
            tok = rarity_token(c.rarity)
            if c.is_duplicate:
                self._summary_lbl.setText(
                    f"{tok['symbol']} [{tok['kr']}] {c.name} 중복 획득! ✨별조각 +{c.shards_refunded} 환급"
                )
            else:
                shiny_note = f" ✨({c.shiny_variant})" if c.shiny_variant else ""
                self._summary_lbl.setText(
                    f"{tok['symbol']} [{tok['kr']}] {c.name}{shiny_note} 신규 획득! 도감에 등록되었어요!"
                )
            return

        new_cnt = sum(1 for c in self._cards if c.is_new)
        total_shards = sum(c.shards_refunded for c in self._cards)
        hero = self._hero_card
        htok = rarity_token(hero.rarity if hero else "Common")
        self._summary_lbl.setText(
            f"10연차 완료! 최고 {htok['symbol']} {htok['kr']} · 신규 {new_cnt}종 · 중복 환급 ✨+{total_shards}"
        )

    def _finish_to_cards(self, *, play_sfx: bool, trigger_3d: bool) -> None:
        self._timer.stop()
        self._stage = "card"
        if self._is_multi:
            for idx in range(min(10, len(self._cards))):
                self._result_cards[idx].show()
            self._revealed_grid_count = min(10, len(self._cards))
        if trigger_3d and self._hero_card is not None and "reveal" not in self._fired_stages:
            self._fired_stages.add("reveal")
            self._trigger_3d(self._hero_card.rarity, any(c.is_new for c in self._cards), self._is_tease)
        if play_sfx and self._sfx_enabled and self._hero_card is not None:
            self._sfx.play_reveal(self._hero_card.rarity, muted=self._quiet_mode)
        self._render_summary_text()
        self._btn_skip.setEnabled(False)
        self._btn_again.setEnabled(True)
        self._btn_again.setText("🎰 10연차 다시 뽑기" if self._is_multi else "🎰 1회 다시 뽑기")
        self._update_canvas(MULTI_DURATION_MS if self._is_multi else SINGLE_DURATION_MS)
        self.sequence_completed.emit(list(self._cards))

    def skip_animation(self) -> None:
        """Immediately terminates any active animation and shows all result cards (<= 150ms, synchronous)."""
        if self._stage == "card" and not self._timer.isActive():
            return
        self._finish_to_cards(play_sfx=False, trigger_3d=True)

    def stop_sequence(self) -> None:
        if self._timer.isActive():
            self._timer.stop()

    def _on_pull_again_clicked(self) -> None:
        self.pull_again_requested.emit(self._banner_id, 10 if self._is_multi else 1)

    def open_centered_near(self, anchor_rect: Optional[QRect] = None) -> None:
        screen = (
            QGuiApplication.screenAt(anchor_rect.center())
            if anchor_rect is not None
            else QGuiApplication.primaryScreen()
        ) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        x = avail.center().x() - self.width() // 2
        y = avail.center().y() - self.height() // 2
        self.move(max(avail.left() + 8, x), max(avail.top() + 8, y))
        self.show()
        self.raise_()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.stop_sequence()
            self._on_shell_close_clicked()
            event.accept()
            return
        if key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_S):
            if self._timer.isActive():
                self.skip_animation()
            else:
                self._on_shell_close_clicked()
            event.accept()
            return
        super().keyPressEvent(event)

    def hideEvent(self, event) -> None:
        self.stop_sequence()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        self.stop_sequence()
        super().closeEvent(event)
