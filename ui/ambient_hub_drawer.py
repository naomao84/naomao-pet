"""Cozy Tactile Twilight 4-Tab Healing Sanctuary Drawer (Phase C — 5-Tier Gacha, Shop, Synthesis & 78-Item Codex)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from PyQt6.QtCore import QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core import runtime as _rt
from core.state import (
    CAMP_PROP_CATALOG,
    PET_HAT_CATALOG,
    RARITY_META,
    TREASURE_CATALOG,
    VISITOR_GLB_CATALOG,
    WORLDVIEW_INFO,
    AmbientCompanionState,
)
from ui.components.popup_shell import (
    DualPityGaugeBar,
    FocusShieldState,
    RarityItemCard,
    UnifiedPopupShell,
    WalletSnapshot,
)
from ui.gacha_machine_modal import GachaMachineModal
from ui.theme_tokens import (
    RARITY_ORDER,
    TEXT_ACCENT_GOLD,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    rarity_token,
)

try:
    from gacha.catalog import (
        GACHA_CATALOG,
        RARITY_META_V2,
        get_all_codex_items,
    )
except Exception:
    GACHA_CATALOG = {}
    RARITY_META_V2 = {}
    get_all_codex_items = None

try:
    from gacha.recycle import (
        DIRECT_EXCHANGE_COSTS,
        FUSION_RECIPES,
        direct_exchange as _direct_exchange,
        fuse_duplicates as _fuse_duplicates,
        get_awakened_stars_map as _get_awakened_stars_map,
        get_duplication_tokens as _get_duplication_tokens,
        is_item_owned as _is_item_owned,
    )
except Exception:
    DIRECT_EXCHANGE_COSTS = {"Common": 5, "Uncommon": 10, "Rare": 20, "Epic": 45, "Legendary": 100}
    FUSION_RECIPES = {
        "Common": {"from_rarity": "Common", "to_rarity": "Uncommon", "cost_tokens": 5},
        "Uncommon": {"from_rarity": "Uncommon", "to_rarity": "Rare", "cost_tokens": 4},
        "Rare": {"from_rarity": "Rare", "to_rarity": "Epic", "cost_tokens": 4},
        "Epic": {"from_rarity": "Epic", "to_rarity": "Legendary", "cost_tokens": 3},
    }
    _direct_exchange = None
    _fuse_duplicates = None
    _get_awakened_stars_map = None
    _get_duplication_tokens = None
    _is_item_owned = None

try:
    from gacha.codex import get_codex_summary as _get_codex_summary
except Exception:
    _get_codex_summary = None

try:
    from gacha.synergy import evaluate_from_state as _evaluate_synergies
except Exception:
    _evaluate_synergies = None


BANNER_UI_SPECS: dict[str, dict[str, Any]] = {
    "starter": {
        "label": "🌱 스타터",
        "title": "🌱 스타터 20회 한정 (20% 할인 · 20회 영웅85%/전설15%)",
        "single_cost": 120,
        "ten_cost": 1080,
        "ticket_key": "starter",
        "epic_cap": 10,
        "leg_cap": 20,
        "showcase_key": "celestial_orrery",
        "showcase_title": "천체 오러리",
        "showcase_rarity": "Legendary",
    },
    "standard": {
        "label": "✨ 상시",
        "title": "✨ 상시 별빛 캡슐 (5등급 · 10연차 ★Rare+ 확정)",
        "single_cost": 150,
        "ten_cost": 1350,
        "ticket_key": "standard",
        "epic_cap": 15,
        "leg_cap": 60,
        "showcase_key": "golden_crown",
        "showcase_title": "미니 왕관",
        "showcase_rarity": "Legendary",
    },
    "pickup": {
        "label": "🌟 픽업",
        "title": "🌟 픽업 확률 UP (50/50 이월 · Shiny 5.0%)",
        "single_cost": 150,
        "ten_cost": 1350,
        "ticket_key": "pickup",
        "epic_cap": 15,
        "leg_cap": 60,
        "showcase_key": "celestial_orrery",
        "showcase_title": "픽업 천체 오러리",
        "showcase_rarity": "Legendary",
    },
}


def _guests_loving_prop(prop_key: str) -> list[str]:
    return [f"{v['icon']} {v['name']}" for v in VISITOR_GLB_CATALOG if v.get("fav_prop") == prop_key]


def _merged_hat_catalog() -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {k: dict(v) for k, v in PET_HAT_CATALOG.items()}
    for uid, spec in GACHA_CATALOG.items():
        if spec.get("kind") == "hat":
            key = str(spec["key"])
            if key not in merged:
                merged[key] = {
                    "name": spec["name"],
                    "icon": spec.get("icon", "👑"),
                    "rarity": spec.get("rarity", "Common"),
                    "desc": spec.get("desc", ""),
                }
            else:
                merged[key]["rarity"] = spec.get("rarity", merged[key].get("rarity", "Common"))
    return merged


def _merged_prop_catalog() -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {k: dict(v) for k, v in CAMP_PROP_CATALOG.items()}
    for uid, spec in GACHA_CATALOG.items():
        if spec.get("kind") == "prop":
            key = str(spec["key"])
            if key not in merged:
                merged[key] = {
                    "name": spec["name"],
                    "icon": spec.get("icon", "🏡"),
                    "rarity": spec.get("rarity", "Common"),
                    "desc": spec.get("desc", ""),
                }
            else:
                merged[key]["rarity"] = spec.get("rarity", merged[key].get("rarity", "Common"))
    return merged


class _RarityItemCardV2(RarityItemCard):
    """5-tier extension of RarityItemCard supporting Uncommon without modifying popup_shell.py."""

    def __init__(
        self,
        title: str,
        rarity: str = "Common",
        thumb: Optional[QPixmap] = None,
        fallback_emoji: str = "🎁",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(title, rarity=rarity, thumb=thumb, fallback_emoji=fallback_emoji, parent=parent)
        norm = rarity_token(rarity)["label"]
        self._rarity = norm
        self.setProperty("rarity", norm)

    def set_card_state(
        self,
        *,
        title: Optional[str] = None,
        rarity: Optional[str] = None,
        equipped: bool = False,
        equipped_label: str = "착용중",
        is_new: bool = False,
        thumb: Optional[QPixmap] = None,
    ) -> None:
        super().set_card_state(
            title=title,
            rarity=rarity if rarity in ("Common", "Rare", "Epic", "Legendary") else None,
            equipped=equipped,
            equipped_label=equipped_label,
            is_new=is_new,
            thumb=thumb,
        )
        if rarity is not None and rarity in RARITY_ORDER:
            self._rarity = rarity
            self.setProperty("rarity", self._rarity)
            self.update()


class _CapsuleHeroStage(QFrame):
    """Left hero showcase dome displaying the latest gacha 3D reward or featured banner preview."""

    clicked = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setProperty("surface", "slot")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(198)
        self.setMinimumHeight(232)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pixmap: Optional[QPixmap] = None
        self._badge = "전설 ♛"
        self._title = "미니 왕관"
        self._subtitle = "무료 캡슐 30:00 남음 · Lv.1"
        self._rarity = "Legendary"

    def set_showcase(
        self,
        pixmap: Optional[QPixmap],
        *,
        badge: str,
        title: str,
        subtitle: str,
        rarity: str = "Legendary",
    ) -> None:
        self._pixmap = pixmap
        self._badge = badge
        self._title = title
        self._subtitle = subtitle
        self._rarity = rarity_token(rarity)["label"]
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w, h = float(self.width()), float(self.height())
        tok = rarity_token(self._rarity)
        accent = QColor(tok["color"])

        p.setBrush(QColor("#172033"))
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 125), 1.6))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 13.0, 13.0)

        cx, cy = w * 0.5, 96.0
        rg = QRadialGradient(cx, cy, 74.0)
        alpha = int(tok.get("glow_alpha", 90))
        rg.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), min(200, alpha)))
        rg.setColorAt(0.65, QColor(167, 139, 250, 42))
        rg.setColorAt(1.0, QColor(15, 23, 42, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QRectF(cx - 72.0, cy - 72.0, 144.0, 144.0))

        p.setBrush(QColor(30, 41, 59, 135))
        p.setPen(QPen(QColor(255, 255, 255, 58), 1.5))
        p.drawEllipse(QRectF(cx - 54.0, cy - 54.0, 108.0, 108.0))

        p.setBrush(QColor("#334155"))
        p.setPen(QPen(accent, 1.2))
        p.drawRoundedRect(QRectF(cx - 44.0, cy + 40.0, 88.0, 14.0), 7.0, 7.0)

        if self._pixmap is not None and not self._pixmap.isNull():
            sc = self._pixmap.scaled(80, 80, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int(round(cx - sc.width() * 0.5)), int(round(cy - sc.height() * 0.5 - 4)), sc)
        else:
            f_ico = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 30)
            p.setFont(f_ico)
            p.setPen(QColor(TEXT_ACCENT_GOLD))
            p.drawText(QRectF(cx - 42, cy - 42, 84, 84), Qt.AlignmentFlag.AlignCenter, "👑")

        f_title = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 11, QFont.Weight.ExtraBold)
        f_title.setPixelSize(12)
        p.setFont(f_title)
        p.setPen(QColor(TEXT_PRIMARY))
        p.drawText(QRectF(8.0, h - 54.0, w - 16.0, 20.0), Qt.AlignmentFlag.AlignCenter, f"{self._badge} · {self._title}")

        pill_r = QRectF(10.0, h - 30.0, w - 20.0, 22.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0F172A"))
        p.drawRoundedRect(pill_r, 11.0, 11.0)
        f_sub = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 10, QFont.Weight.Bold)
        f_sub.setPixelSize(11)
        p.setFont(f_sub)
        p.setPen(QColor(TEXT_SECONDARY))
        p.drawText(pill_r, Qt.AlignmentFlag.AlignCenter, self._subtitle)
        p.end()


class _WardrobeFittingStage(QFrame):
    """Left 38% character fitting pedestal preview matching REF 02 Tab 1."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setProperty("surface", "slot")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(210)
        self._hat_pix: Optional[QPixmap] = None
        self._hat_name = "모자 벗기"
        self._props_cnt = 0
        self._mood_color = QColor("#F59E0B")

    def set_fitting(self, hat_pix: Optional[QPixmap], hat_name: str, props_cnt: int, worldview: str) -> None:
        self._hat_pix = hat_pix
        self._hat_name = hat_name
        self._props_cnt = props_cnt
        mood_map = {
            "cozy": "#F59E0B",
            "fantasy": "#34D399",
            "cyberpunk": "#38BDF8",
            "scifi": "#A78BFA",
        }
        self._mood_color = QColor(mood_map.get(worldview, "#F59E0B"))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = float(self.width()), float(self.height())

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor("#1E293B"))
        grad.setColorAt(1.0, QColor("#0F172A"))
        p.setBrush(grad)
        p.setPen(QPen(QColor(self._mood_color.red(), self._mood_color.green(), self._mood_color.blue(), 120), 1.5))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 13.0, 13.0)

        cx, cy = w * 0.5, 92.0
        rg = QRadialGradient(cx, cy - 10, 78.0)
        rg.setColorAt(0.0, QColor(self._mood_color.red(), self._mood_color.green(), self._mood_color.blue(), 80))
        rg.setColorAt(1.0, QColor(15, 23, 42, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QRectF(cx - 75, cy - 82, 150, 150))

        p.setBrush(QColor("#334155"))
        p.setPen(QPen(self._mood_color, 1.4))
        p.drawEllipse(QRectF(cx - 52, cy + 40, 104, 22))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#EF4444"))
        p.drawRoundedRect(QRectF(cx - 24, cy + 4, 48, 42), 18, 18)
        p.setBrush(QColor("#F8FAFC"))
        p.drawEllipse(QRectF(cx - 28, cy - 42, 56, 52))
        p.drawEllipse(QRectF(cx - 26, cy - 48, 16, 18))
        p.drawEllipse(QRectF(cx + 10, cy - 48, 16, 18))
        p.setBrush(QColor("#0F172A"))
        p.drawEllipse(QRectF(cx - 13, cy - 22, 6, 7))
        p.drawEllipse(QRectF(cx + 7, cy - 22, 6, 7))
        p.setBrush(QColor("#FDA4AF"))
        p.drawEllipse(QRectF(cx - 20, cy - 13, 8, 5))
        p.drawEllipse(QRectF(cx + 12, cy - 13, 8, 5))

        if self._hat_pix is not None and not self._hat_pix.isNull():
            sc = self._hat_pix.scaled(52, 52, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int(round(cx - sc.width() * 0.5)), int(round(cy - 68)), sc)

        f1 = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 10, QFont.Weight.ExtraBold)
        f1.setPixelSize(12)
        p.setFont(f1)
        p.setPen(QColor(TEXT_PRIMARY))
        p.drawText(QRectF(8, h - 42, w - 16, 18), Qt.AlignmentFlag.AlignCenter, f"착용: {self._hat_name}")

        f2 = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 9, QFont.Weight.DemiBold)
        f2.setPixelSize(11)
        p.setFont(f2)
        p.setPen(QColor(TEXT_SECONDARY))
        p.drawText(QRectF(8, h - 22, w - 16, 16), Qt.AlignmentFlag.AlignCenter, f"정원 소품 {self._props_cnt}개 배치 중")
        p.end()


class _ShardSegmentsBar(QWidget):
    """3-segment amber progress bar for deterministic crafting (REF 02 Tab 3)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._filled = 0
        self.setFixedHeight(16)

    def set_shards(self, shards: int) -> None:
        self._filled = max(0, min(3, int(shards)))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        gap = 6.0
        seg_w = max(24.0, (float(self.width()) - gap * 2.0) / 3.0)
        for i in range(3):
            r = QRectF(i * (seg_w + gap), 2.0, seg_w, 12.0)
            if i < self._filled:
                p.setBrush(QColor("#F59E0B"))
                p.setPen(QPen(QColor("#FDE68A"), 1.0))
            else:
                p.setBrush(QColor("#0F172A"))
                p.setPen(QPen(QColor(148, 163, 184, 70), 1.0))
            p.drawRoundedRect(r, 6.0, 6.0)
        p.end()


class AmbientSanctuaryDrawer(UnifiedPopupShell):
    """Cozy Tactile Twilight 4-Tab Sanctuary Drawer compressed to 4 core v25 actions (REQ-06.1/06.2)."""

    TOP_LEVEL_TABS: tuple[str, ...] = (
        "집중 세션",
        "디오라마 꾸미기",
        "도감·시너지",
        "설정",
    )

    # Preserved 10 drawer signals (+ 4 UnifiedPopupShell signals = 14)
    hat_selected = pyqtSignal(str)
    props_changed = pyqtSignal()
    invite_visitor_requested = pyqtSignal()
    greet_visitor_requested = pyqtSignal()
    open_capsule_requested = pyqtSignal()
    buy_capsule_requested = pyqtSignal()
    morning_parcel_requested = pyqtSignal()
    micro_toy_requested = pyqtSignal(str)
    worldview_changed = pyqtSignal(str)
    cairn_mine_requested = pyqtSignal()

    # Phase C extended signals
    gacha_pull_requested = pyqtSignal(str, int)  # banner_id, count (1 or 10)
    direct_exchange_requested = pyqtSignal(str)  # item_uid
    fusion_requested = pyqtSignal(str)           # from_rarity
    banner_changed = pyqtSignal(str)             # banner_id

    def __init__(self, state: AmbientCompanionState, parent: Optional[QWidget] = None) -> None:
        super().__init__(
            title="힐링 쉼터",
            icon_text="🌿",
            show_currency=True,
            show_shield=True,
            accept_focus=False,
            always_on_top=True,
            parent=parent,
        )
        self._state = state
        self._host_pet: Optional[Any] = None
        self._gacha_modal: Optional[GachaMachineModal] = None
        self.setFixedSize(584, 608)

        self._hat_catalog = _merged_hat_catalog()
        self._prop_catalog = _merged_prop_catalog()
        self._codex_catalog = get_all_codex_items() if get_all_codex_items is not None else {}

        starter_done = bool(getattr(state, "starter_archived", False)) or int(getattr(state, "starter_pulls_used", 0) or 0) >= 20
        self._active_banner: str = "standard" if starter_done else "starter"
        self._shop_tier_filter: str = "All"

        self._tab_btns: list[QPushButton] = []
        self._banner_btns: dict[str, QPushButton] = {}
        self._hat_btns: dict[str, RarityItemCard] = {}
        self._prop_btns: dict[str, RarityItemCard] = {}
        self._world_btns: dict[str, QPushButton] = {}
        self._visitor_cards: dict[str, QLabel] = {}
        self._codex_cards: dict[str, QLabel] = {}
        self._codex_filter_btns: dict[str, QPushButton] = {}
        self._fusion_btns: dict[str, QPushButton] = {}
        self._shop_tier_btns: dict[str, QPushButton] = {}
        self._toy_btns: dict[str, QPushButton] = {}
        self._treasure_lbls: dict[str, QLabel] = {}
        self._thumb_cache: dict[str, QPixmap] = {}

        self._build_tabs_and_pages()
        self.refresh_ui()
        self.hide()

    def _thumb_pixmap(self, kind: str, key: str, size: int = 44) -> Optional[QPixmap]:
        cache_key = f"{kind}:{key}:{size}"
        if cache_key in self._thumb_cache:
            return self._thumb_cache[cache_key]
        base = Path(getattr(_rt, "BASE_DIR", ".")) / "assets" / "thumbnails"
        p = base / f"{kind}_{key}.png"
        if not p.exists():
            return None
        pm = QPixmap(str(p))
        if pm.isNull():
            return None
        scaled = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._thumb_cache[cache_key] = scaled
        return scaled

    def attach_host_pet(self, pet: Any) -> None:
        self._host_pet = pet
        coord = getattr(pet, "coordinator", None)
        bridge = getattr(coord, "wallet_bridge", None) if coord is not None else None
        if bridge is not None:
            self.attach_wallet_bridge(bridge)
        self.refresh_ui()

    def _get_world_and_diorama_stores(self) -> tuple[Any, Any, Any]:
        coord = getattr(self._host_pet, "coordinator", None) if self._host_pet is not None else None
        world_store = getattr(coord, "world_store", None) if coord is not None else None
        diorama_ctrl = getattr(coord, "diorama_controller", None) if coord is not None else None
        diorama_store = getattr(diorama_ctrl, "store", None) if diorama_ctrl is not None else None
        event_bus = getattr(coord, "event_bus", None) if coord is not None else None
        return world_store, diorama_store, event_bus

    def _is_quiet_vfx_mode(self) -> bool:
        coord = getattr(self._host_pet, "coordinator", None) if self._host_pet is not None else None
        ghost = bool(getattr(coord, "ghost_mode_active", False)) if coord is not None else False
        return bool(ghost or getattr(self._state, "zen_mode", False))

    def _ensure_gacha_modal(self) -> GachaMachineModal:
        if self._gacha_modal is None:
            def _on_3d(rarity: str, is_new: bool, is_tease: bool) -> None:
                if self._host_pet is None:
                    return
                if hasattr(self._host_pet, "trigger_3d_action"):
                    act = "Proud" if rarity == "Legendary" else ("HappySpin" if rarity in ("Rare", "Epic") else "Jump")
                    try:
                        self._host_pet.trigger_3d_action(act)
                    except Exception:
                        pass
                wv = getattr(self._host_pet, "web_view", None)
                if wv is not None and hasattr(wv, "page"):
                    try:
                        n_js = "true" if is_new else "false"
                        t_js = "true" if is_tease else "false"
                        wv.page().runJavaScript(
                            f"window.triggerGachaJuice && window.triggerGachaJuice('{rarity}', {n_js}, {t_js});"
                        )
                    except Exception:
                        pass

            self._gacha_modal = GachaMachineModal(on_3d_trigger=_on_3d, accept_focus=False, parent=None)
            self._gacha_modal.pull_again_requested.connect(self._on_modal_pull_again)
            if self._wallet_bridge is not None:
                self._gacha_modal.attach_wallet_bridge(self._wallet_bridge)
        return self._gacha_modal

    def abort_gacha_vfx(self) -> None:
        if self._gacha_modal is not None:
            self._gacha_modal.stop_sequence()

    def _wrap_scroll(self, content: QWidget) -> QScrollArea:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content.setObjectName("ScrollContent")
        content.setStyleSheet("QWidget#ScrollContent { background: transparent; }")
        sc.setWidget(content)
        return sc

    def _build_tabs_and_pages(self) -> None:
        tab_bar = QHBoxLayout()
        tab_bar.setContentsMargins(0, 0, 0, 0)
        tab_bar.setSpacing(8)
        tab_specs = [
            ("⏱️ 집중 세션", "violet"),
            ("🛋️ 디오라마 꾸미기", "emerald"),
            ("📖 도감·시너지", "sky"),
            ("⚙️ 설정", "purple"),
        ]
        for idx, (label, tone) in enumerate(tab_specs):
            b = QPushButton(label, self._shell_card)
            b.setProperty("variant", "tab")
            b.setProperty("tabTone", tone)
            b.setProperty("active", "true" if idx == 0 else "false")
            b.setMinimumHeight(42)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _chk=False, i=idx: self._switch_tab(i))
            self._tab_btns.append(b)
            tab_bar.addWidget(b, 1)
        self.body_layout.addLayout(tab_bar)

        self._stack = QStackedWidget(self._shell_card)
        self._stack.setObjectName("SanctuaryStack")
        self._stack.setStyleSheet("QStackedWidget#SanctuaryStack { background: transparent; border: none; }")
        self._stack.addWidget(self._build_tab_sanctuary())
        self._stack.addWidget(self._build_tab_wardrobe())
        self._stack.addWidget(self._build_tab_visitors())
        self._stack.addWidget(self._build_tab_settings())
        self.body_layout.addWidget(self._stack, 1)

        self._feedback_lbl = QLabel("버튼에 마우스를 올리면 상세 안내가 표시됩니다.", self._shell_card)
        self._feedback_lbl.setWordWrap(True)
        self._feedback_lbl.setStyleSheet(
            "background: #1E293B; color: #CBD5E1; border: 1px solid rgba(255,255,255,0.08); "
            "border-radius: 10px; padding: 7px 12px; font-size: 12px; font-weight: 600;"
        )
        self.body_layout.addWidget(self._feedback_lbl)

    # ------------------------------------------------------------------
    # Tab 0: Banner Switcher (Starter / Standard / Pickup) + 1/10-Pull
    # ------------------------------------------------------------------
    def _build_tab_sanctuary(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        # Banner Switcher Row
        b_row = QHBoxLayout()
        b_row.setContentsMargins(0, 0, 0, 0)
        b_row.setSpacing(6)
        for bid in ("starter", "standard", "pickup"):
            spec = BANNER_UI_SPECS[bid]
            btn = QPushButton(spec["label"], box)
            btn.setProperty("variant", "chip")
            btn.setProperty("active", "true" if bid == self._active_banner else "false")
            btn.setMinimumHeight(34)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=bid: self.select_banner(k))
            self._banner_btns[bid] = btn
            b_row.addWidget(btn, 1)
        lay.addLayout(b_row)

        # Level-1 Hero Card
        hero = QFrame(box)
        hero.setProperty("surface", "card")
        hero.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        hlay = QHBoxLayout(hero)
        hlay.setContentsMargins(12, 10, 12, 10)
        hlay.setSpacing(12)

        # Left Hero 3D Capsule Stage (preserves self._gacha_card invariant for verify_v20)
        self._gacha_card = _CapsuleHeroStage(hero)
        self._gacha_card.clicked.connect(self._on_hero_stage_clicked)
        hlay.addWidget(self._gacha_card)

        # Right Action Column
        rcol = QVBoxLayout()
        rcol.setContentsMargins(0, 0, 0, 0)
        rcol.setSpacing(7)

        self._banner_ribbon_lbl = QLabel(BANNER_UI_SPECS[self._active_banner]["title"], hero)
        self._banner_ribbon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._banner_ribbon_lbl.setMinimumHeight(28)
        self._banner_ribbon_lbl.setStyleSheet(
            "background: #4C1D95; color: #F8FAFC; border: 1px solid #A78BFA; "
            "border-radius: 10px; padding: 3px 8px; font-size: 11px; font-weight: 800;"
        )
        rcol.addWidget(self._banner_ribbon_lbl)

        self._pity_bar = DualPityGaugeBar(hero)
        rcol.addWidget(self._pity_bar)

        self._pity_detail_lbl = QLabel("", hero)
        self._pity_detail_lbl.setStyleSheet("color: #CBD5E1; font-size: 11px; font-weight: 700; background: transparent;")
        rcol.addWidget(self._pity_detail_lbl)

        cta_row = QHBoxLayout()
        cta_row.setSpacing(8)
        self._btn_open_cap = QPushButton("🎁 티켓 1회 (0)", hero)
        self._btn_open_cap.setProperty("variant", "emerald")
        self._btn_open_cap.setMinimumHeight(44)
        self._btn_open_cap.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_open_cap.setToolTip("보유 티켓 또는 무료 캡슐로 1회 뽑기를 진행해요!")
        self._btn_open_cap.clicked.connect(self._on_open_cap_clicked)

        self._btn_buy_cap = QPushButton("💰 골드 1회 150G", hero)
        self._btn_buy_cap.setProperty("variant", "amber")
        self._btn_buy_cap.setMinimumHeight(44)
        self._btn_buy_cap.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_buy_cap.setToolTip("골드로 1회 뽑기를 진행해요!")
        self._btn_buy_cap.clicked.connect(self._on_buy_cap_clicked)

        cta_row.addWidget(self._btn_open_cap, 1)
        cta_row.addWidget(self._btn_buy_cap, 1)
        rcol.addLayout(cta_row)

        self._btn_ten_pull = QPushButton("🌟 10연차 (1,350G / 티켓 9) · ★Rare+ 확정", hero)
        self._btn_ten_pull.setProperty("variant", "violet")
        self._btn_ten_pull.setMinimumHeight(44)
        self._btn_ten_pull.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_ten_pull.setToolTip("10% 할인(스타터 20%) + Rare 이상 1개 100% 확정!")
        self._btn_ten_pull.clicked.connect(self._on_ten_pull_clicked)
        rcol.addWidget(self._btn_ten_pull)

        # Slim Daily Attendance Banner
        att = QFrame(hero)
        att.setProperty("surface", "slot")
        att.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        att_lay = QHBoxLayout(att)
        att_lay.setContentsMargins(10, 6, 10, 6)
        att_lay.setSpacing(8)
        self._att_lbl = QLabel("📅 <b>오늘 출석 선물</b><br><span style='color:#FBBF24;'>+65G · ✨+1</span>", att)
        self._att_lbl.setStyleSheet("color: #F8FAFC; font-size: 11.5px; background: transparent;")
        att_lay.addWidget(self._att_lbl, 1)

        self._btn_morning = QPushButton("받기", att)
        self._btn_morning.setProperty("variant", "emerald")
        self._btn_morning.setMinimumHeight(40)
        self._btn_morning.setMinimumWidth(78)
        self._btn_morning.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_morning.clicked.connect(self.morning_parcel_requested.emit)
        att_lay.addWidget(self._btn_morning)
        rcol.addWidget(att)

        hlay.addLayout(rcol, 1)
        lay.addWidget(hero)

        # Compact Activity Rhythm & Ticket Wallet Card
        rhythm_card = QFrame(box)
        rhythm_card.setProperty("surface", "card")
        rhythm_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        rc_lay = QVBoxLayout(rhythm_card)
        rc_lay.setContentsMargins(12, 8, 12, 8)
        rc_lay.setSpacing(4)
        self._rhythm_lbl = QLabel("", rhythm_card)
        self._rhythm_lbl.setWordWrap(True)
        self._rhythm_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 600; background: transparent;")
        rc_lay.addWidget(self._rhythm_lbl)
        lay.addWidget(rhythm_card)

        lay.addStretch(1)
        return box

    def select_banner(self, banner_id: str) -> None:
        if banner_id not in BANNER_UI_SPECS:
            return
        if banner_id == "starter" and self._is_starter_archived():
            self.set_feedback("🌱 스타터 20회 배너를 모두 완료했어요! 상시·픽업 배너를 이용해 보세요.")
            banner_id = "standard"
        self._active_banner = banner_id
        for bid, btn in self._banner_btns.items():
            btn.setProperty("active", "true" if bid == banner_id else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.banner_changed.emit(banner_id)
        self.refresh_ui()

    def _is_starter_archived(self) -> bool:
        return bool(getattr(self._state, "starter_archived", False)) or int(getattr(self._state, "starter_pulls_used", 0) or 0) >= 20

    def _ticket_balance(self, banner_id: str) -> int:
        tickets = getattr(self._state, "gacha_tickets", None)
        if isinstance(tickets, dict):
            key = BANNER_UI_SPECS.get(banner_id, {}).get("ticket_key", "standard")
            return max(0, int(tickets.get(key, 0) or 0))
        if banner_id == "standard":
            return max(0, int(getattr(self._state, "capsules_available", 0) or 0))
        return 0

    def _on_hero_stage_clicked(self) -> None:
        last_g = getattr(self._state, "last_gacha_result", None)
        if isinstance(last_g, dict) and last_g.get("item"):
            modal = self._ensure_gacha_modal()
            modal.play_pull_results(
                [last_g],
                banner_id=self._active_banner,
                quiet_mode=True,
                sfx_enabled=False,
            )
            modal.open_centered_near(self.frameGeometry())

    def _on_open_cap_clicked(self) -> None:
        if self._active_banner == "standard":
            self.open_capsule_requested.emit()
            return
        self._execute_banner_pull(self._active_banner, count=1, use_ticket=True)

    def _on_buy_cap_clicked(self) -> None:
        if self._active_banner == "standard":
            self.buy_capsule_requested.emit()
            return
        self._execute_banner_pull(self._active_banner, count=1, use_ticket=False)

    def _on_ten_pull_clicked(self) -> None:
        self._execute_banner_pull(self._active_banner, count=10, use_ticket=True)

    def _on_modal_pull_again(self, banner_id: str, count: int) -> None:
        self._execute_banner_pull(banner_id, count=count, use_ticket=True)

    def _execute_banner_pull(self, banner_id: str, count: int = 1, *, use_ticket: bool = True) -> bool:
        self.gacha_pull_requested.emit(banner_id, count)
        world_store, _diorama_store, event_bus = self._get_world_and_diorama_stores()
        try:
            from gacha.engine import GachaEngine

            engine = GachaEngine(self._state, world_store=world_store, event_bus=event_bus)
            batch = engine.pull(banner_id=banner_id, count=count, use_ticket=use_ticket, spend_currency=True)
            if not getattr(batch, "ok", False):
                reason = str(getattr(batch, "error", "") or "재화가 부족합니다.")
                self.set_feedback(f"⚠️ 뽑기 실패: {reason}")
                return False
            results = list(getattr(batch, "results", []) or [])
            if results:
                modal = self._ensure_gacha_modal()
                modal.play_pull_results(
                    results,
                    banner_id=banner_id,
                    quiet_mode=self._is_quiet_vfx_mode(),
                    sfx_enabled=not self._is_quiet_vfx_mode(),
                )
                if not self._is_quiet_vfx_mode():
                    modal.open_centered_near(self.frameGeometry())
            if self._wallet_bridge is not None:
                self._wallet_bridge.notify_sync()
            if self._is_starter_archived() and self._active_banner == "starter":
                self._active_banner = "standard"
            self.set_feedback(f"🎰 {BANNER_UI_SPECS.get(banner_id, {}).get('label', banner_id)} {count}회 뽑기 완료!")
            self.refresh_ui()
            return True
        except Exception as exc:
            self.set_feedback(f"⚠️ 뽑기 엔진 대기 중: {exc}")
            return False

    # ------------------------------------------------------------------
    # Tab 1: Wardrobe (Preserves _hat_btns, _prop_btns, 3-col reflow)
    # ------------------------------------------------------------------
    def _build_tab_wardrobe(self) -> QWidget:
        box = QWidget()
        root = QHBoxLayout(box)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        left_card = QFrame(box)
        left_card.setProperty("surface", "card")
        left_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        left_card.setFixedWidth(196)
        llay = QVBoxLayout(left_card)
        llay.setContentsMargins(10, 10, 10, 10)
        llay.setSpacing(8)

        self._fitting_stage = _WardrobeFittingStage(left_card)
        llay.addWidget(self._fitting_stage, 1)

        mood_lbl = QLabel("🎨 쉼터 배경 분위기", left_card)
        mood_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 800; background: transparent;")
        llay.addWidget(mood_lbl)

        wv_grid = QGridLayout()
        wv_grid.setSpacing(6)
        short_mood = {"cozy": "🏡 코지", "fantasy": "🌲 숲", "cyberpunk": "🌃 네온", "scifi": "⭐ 별빛"}
        for idx, (wk, wspec) in enumerate(WORLDVIEW_INFO.items()):
            b = QPushButton(short_mood.get(wk, wspec["label"]), left_card)
            b.setProperty("variant", "secondary")
            b.setMinimumHeight(42)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(wspec["desc"])
            b.clicked.connect(lambda _c=False, k=wk: self.worldview_changed.emit(k))
            self._world_btns[wk] = b
            wv_grid.addWidget(b, idx // 2, idx % 2)
        llay.addLayout(wv_grid)

        self._btn_open_diorama = QPushButton("🛋️ 3D 디오라마 공방", left_card)
        self._btn_open_diorama.setProperty("variant", "emerald")
        self._btn_open_diorama.setMinimumHeight(42)
        self._btn_open_diorama.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_open_diorama.clicked.connect(self._on_open_diorama_clicked)
        llay.addWidget(self._btn_open_diorama)
        root.addWidget(left_card)

        right_card = QFrame(box)
        right_card.setProperty("surface", "card")
        right_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        rlay = QVBoxLayout(right_card)
        rlay.setContentsMargins(10, 10, 10, 10)
        rlay.setSpacing(8)

        sub_bar = QHBoxLayout()
        sub_bar.setSpacing(8)
        self._sub_hat_btn = QPushButton("👑 모자", right_card)
        self._sub_hat_btn.setProperty("variant", "secondary")
        self._sub_hat_btn.setProperty("active", "true")
        self._sub_hat_btn.setMinimumHeight(42)
        self._sub_hat_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sub_hat_btn.clicked.connect(lambda: self._switch_wardrobe_subtab(0))

        self._sub_prop_btn = QPushButton("🏡 소품", right_card)
        self._sub_prop_btn.setProperty("variant", "secondary")
        self._sub_prop_btn.setProperty("active", "false")
        self._sub_prop_btn.setMinimumHeight(42)
        self._sub_prop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sub_prop_btn.clicked.connect(lambda: self._switch_wardrobe_subtab(1))

        self._sub_craft_btn = QPushButton("✨ 제작·상점", right_card)
        self._sub_craft_btn.setProperty("variant", "secondary")
        self._sub_craft_btn.setProperty("active", "false")
        self._sub_craft_btn.setMinimumHeight(42)
        self._sub_craft_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sub_craft_btn.clicked.connect(lambda: self._switch_wardrobe_subtab(2))
        sub_bar.addWidget(self._sub_hat_btn, 1)
        sub_bar.addWidget(self._sub_prop_btn, 1)
        sub_bar.addWidget(self._sub_craft_btn, 1)
        rlay.addLayout(sub_bar)

        self._wardrobe_sub_stack = QStackedWidget(right_card)
        self._wardrobe_sub_stack.setObjectName("WardrobeSubStack")
        self._wardrobe_sub_stack.setStyleSheet("QStackedWidget#WardrobeSubStack { background: transparent; border: none; }")

        hat_page = QWidget()
        hat_vbox = QVBoxLayout(hat_page)
        hat_vbox.setContentsMargins(0, 0, 4, 0)
        hat_vbox.setSpacing(8)
        self._hat_grid = QGridLayout()
        self._hat_grid.setSpacing(8)
        for idx, (hk, spec) in enumerate(self._hat_catalog.items()):
            pm = self._thumb_pixmap("hat", hk, 44)
            card = _RarityItemCardV2(
                title=spec["name"],
                rarity=str(spec.get("rarity", "Common")),
                thumb=pm,
                fallback_emoji=str(spec.get("icon", "👑")),
                parent=hat_page,
            )
            card.clicked.connect(lambda _c=False, k=hk: self._on_hat_clicked(k))
            self._hat_btns[hk] = card
            self._hat_grid.addWidget(card, idx // 3, idx % 3)
        hat_vbox.addLayout(self._hat_grid)
        hat_vbox.addStretch(1)

        prop_page = QWidget()
        prop_vbox = QVBoxLayout(prop_page)
        prop_vbox.setContentsMargins(0, 0, 4, 0)
        prop_vbox.setSpacing(8)
        self._prop_grid = QGridLayout()
        self._prop_grid.setSpacing(8)
        for idx, (pk, spec) in enumerate(self._prop_catalog.items()):
            pm = self._thumb_pixmap("prop", pk, 44)
            card = _RarityItemCardV2(
                title=spec["name"],
                rarity=str(spec.get("rarity", "Common")),
                thumb=pm,
                fallback_emoji=str(spec.get("icon", "🏡")),
                parent=prop_page,
            )
            card.clicked.connect(lambda _c=False, k=pk: self._on_prop_clicked(k))
            self._prop_btns[pk] = card
            self._prop_grid.addWidget(card, idx // 3, idx % 3)
        prop_vbox.addLayout(self._prop_grid)
        prop_vbox.addStretch(1)

        self._wardrobe_sub_stack.addWidget(self._wrap_scroll(hat_page))
        self._wardrobe_sub_stack.addWidget(self._wrap_scroll(prop_page))
        self._wardrobe_sub_stack.addWidget(self._build_tab_toys())
        rlay.addWidget(self._wardrobe_sub_stack, 1)

        root.addWidget(right_card, 1)
        return box

    def _on_open_diorama_clicked(self) -> None:
        if self._host_pet is not None and hasattr(self._host_pet, "open_diorama_popup"):
            self._host_pet.open_diorama_popup()

    def _switch_wardrobe_subtab(self, idx: int) -> None:
        self._wardrobe_sub_stack.setCurrentIndex(idx)
        for i, b in enumerate((self._sub_hat_btn, self._sub_prop_btn, self._sub_craft_btn)):
            b.setProperty("active", "true" if i == idx else "false")
            b.style().unpolish(b)
            b.style().polish(b)

    # ------------------------------------------------------------------
    # Tab 2: Visitor Spotlight + 78-Item Unified Codex Silhouette Grid
    # ------------------------------------------------------------------
    def _build_tab_visitors(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        # Top Visitor Spotlight Card (preserves _btn_greet_vis, _btn_treat >= 44px)
        spot = QFrame(box)
        spot.setProperty("surface", "card")
        spot.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        slay = QHBoxLayout(spot)
        slay.setContentsMargins(10, 10, 10, 10)
        slay.setSpacing(10)

        self._vis_avatar_lbl = QLabel("🦊", spot)
        self._vis_avatar_lbl.setFixedSize(58, 58)
        self._vis_avatar_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._vis_avatar_lbl.setStyleSheet(
            "background: #283548; border: 2px solid #38BDF8; border-radius: 14px; font-size: 28px;"
        )
        slay.addWidget(self._vis_avatar_lbl)

        vcol = QVBoxLayout()
        vcol.setSpacing(6)
        self._visitor_live_lbl = QLabel("", spot)
        self._visitor_live_lbl.setWordWrap(True)
        self._visitor_live_lbl.setStyleSheet(
            "background: #283548; color: #F8FAFC; border: 1px solid rgba(255,255,255,0.08); "
            "border-radius: 10px; padding: 6px 10px; font-size: 11.5px; font-weight: 600;"
        )
        vcol.addWidget(self._visitor_live_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self._btn_greet_vis = QPushButton("👋 인사하기 (+✨1)", spot)
        self._btn_greet_vis.setProperty("variant", "emerald")
        self._btn_greet_vis.setMinimumHeight(44)
        self._btn_greet_vis.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_greet_vis.clicked.connect(self.greet_visitor_requested.emit)

        self._btn_treat = QPushButton("🧺 간식 초대 (80G)", spot)
        self._btn_treat.setProperty("variant", "amber")
        self._btn_treat.setMinimumHeight(44)
        self._btn_treat.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_treat.clicked.connect(self.invite_visitor_requested.emit)

        btn_row.addWidget(self._btn_greet_vis, 1)
        btn_row.addWidget(self._btn_treat, 1)
        vcol.addLayout(btn_row)
        slay.addLayout(vcol, 1)
        lay.addWidget(spot)

        # 78-Item Codex Milestone & Synergy Progress Bar
        self._codex_progress_lbl = QLabel("📖 통합 도감 0/78 (0.0%) · 마일스톤 25/50/75/100%", box)
        self._codex_progress_lbl.setStyleSheet(
            "background: #1E293B; color: #F8FAFC; border: 1px solid rgba(56,189,248,0.28); "
            "border-radius: 10px; padding: 6px 10px; font-size: 11.5px; font-weight: 700;"
        )
        lay.addWidget(self._codex_progress_lbl)

        # 5 Category Sub-Filters covering all 78 items (14 + 20 + 24 + 12 + 8 = 78)
        f_row = QHBoxLayout()
        f_row.setSpacing(5)
        filter_specs = [
            ("visitors", "🦊 손님"),
            ("hats", "👑 모자"),
            ("props_diorama", "🏡 소품·디오라마"),
            ("fish", "🐟 물고기"),
            ("stones", "💎 원석"),
        ]
        for idx, (fkey, flbl) in enumerate(filter_specs):
            fb = QPushButton(flbl, box)
            fb.setProperty("variant", "chip")
            fb.setProperty("active", "true" if idx == 0 else "false")
            fb.setMinimumHeight(32)
            fb.setCursor(Qt.CursorShape.PointingHandCursor)
            fb.clicked.connect(lambda _c=False, i=idx, k=fkey: self._switch_codex_filter(i, k))
            self._codex_filter_btns[fkey] = fb
            f_row.addWidget(fb, 1)
        lay.addLayout(f_row)

        self._codex_stack = QStackedWidget(box)
        self._codex_stack.setObjectName("CodexSubStack")
        self._codex_stack.setStyleSheet("QStackedWidget#CodexSubStack { background: transparent; border: none; }")

        # Page 0: Visitors (14 items — preserves self._visitor_cards[v["file"]])
        vis_host = QWidget()
        vis_lay = QVBoxLayout(vis_host)
        vis_lay.setContentsMargins(0, 0, 4, 0)
        vis_lay.setSpacing(6)
        v_grid = QGridLayout()
        v_grid.setSpacing(7)
        for idx, v in enumerate(VISITOR_GLB_CATALOG):
            lbl = QLabel("", vis_host)
            lbl.setWordWrap(True)
            lbl.setMinimumHeight(56)
            self._visitor_cards[v["file"]] = lbl
            self._codex_cards[f"visitor:{v['file']}"] = lbl
            v_grid.addWidget(lbl, idx // 3, idx % 3)
        vis_lay.addLayout(v_grid)
        vis_lay.addStretch(1)
        self._codex_stack.addWidget(self._wrap_scroll(vis_host))

        # Pages 1..4: Remaining 64 Codex items (hats=20, props+diorama=24, fish=12, stones=8)
        cat_groups = [
            ("hats", ("hats",)),
            ("props_diorama", ("props", "diorama")),
            ("fish", ("fish",)),
            ("stones", ("stones",)),
        ]
        for _gkey, cats in cat_groups:
            page = QWidget()
            play = QVBoxLayout(page)
            play.setContentsMargins(0, 0, 4, 0)
            play.setSpacing(6)
            grid = QGridLayout()
            grid.setSpacing(7)
            entries = [
                (uid, sp)
                for uid, sp in self._codex_catalog.items()
                if sp.get("category") in cats
            ]
            for idx, (uid, _sp) in enumerate(entries):
                lbl = QLabel("", page)
                lbl.setWordWrap(True)
                lbl.setMinimumHeight(58)
                self._codex_cards[uid] = lbl
                grid.addWidget(lbl, idx // 3, idx % 3)
            play.addLayout(grid)
            play.addStretch(1)
            self._codex_stack.addWidget(self._wrap_scroll(page))

        lay.addWidget(self._codex_stack, 1)
        return box

    def _switch_codex_filter(self, idx: int, active_key: str) -> None:
        self._codex_stack.setCurrentIndex(idx)
        for k, b in self._codex_filter_btns.items():
            b.setProperty("active", "true" if k == active_key else "false")
            b.style().unpolish(b)
            b.style().polish(b)

    # ------------------------------------------------------------------
    # Tab 3: Craft + Direct-Buy Shop + Duplication Synthesis + Minigames
    # ------------------------------------------------------------------
    def _build_tab_toys(self) -> QWidget:
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(10)

        # 1. Preserved 3-Shard Deterministic Craft Banner (_craft_btn >= 44px)
        craft_card = QFrame(content)
        craft_card.setProperty("surface", "card")
        craft_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        clay = QHBoxLayout(craft_card)
        clay.setContentsMargins(12, 10, 12, 10)
        clay.setSpacing(10)

        star_ico = QLabel("⭐", craft_card)
        star_ico.setFixedSize(44, 44)
        star_ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        star_ico.setStyleSheet(
            "background: #2E2A1E; border: 1.5px solid #FBBF24; border-radius: 12px; font-size: 22px;"
        )
        clay.addWidget(star_ico)

        mid = QVBoxLayout()
        mid.setSpacing(5)
        self._craft_title_lbl = QLabel("<b>별조각 3개 → 랜덤 미보유 보급</b> (0/3)", craft_card)
        self._craft_title_lbl.setStyleSheet("color: #F8FAFC; font-size: 12.5px; background: transparent;")
        mid.addWidget(self._craft_title_lbl)
        self._shard_bar = _ShardSegmentsBar(craft_card)
        mid.addWidget(self._shard_bar)
        clay.addLayout(mid, 1)

        self._craft_btn = QPushButton("🔨 제작하기", craft_card)
        self._craft_btn.setProperty("variant", "amber")
        self._craft_btn.setMinimumHeight(44)
        self._craft_btn.setMinimumWidth(100)
        self._craft_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._craft_btn.clicked.connect(lambda: self.micro_toy_requested.emit("toy_craft_prop"))
        clay.addWidget(self._craft_btn)
        lay.addWidget(craft_card)

        # 2. Direct-Buy Shop (Deterministic 5/10/20/45/100 star_shards)
        shop_card = QFrame(content)
        shop_card.setProperty("surface", "card")
        shop_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        slay = QVBoxLayout(shop_card)
        slay.setContentsMargins(12, 10, 12, 10)
        slay.setSpacing(7)

        shdr = QLabel("🛒 <b>확정 직구 상점</b> (별조각으로 미보유 지정 구매: 5/10/20/45/100✨)", shop_card)
        shdr.setStyleSheet("color: #F8FAFC; font-size: 12px; background: transparent;")
        slay.addWidget(shdr)

        tier_row = QHBoxLayout()
        tier_row.setSpacing(4)
        for tk in ("All", "Common", "Uncommon", "Rare", "Epic", "Legendary"):
            lbl = "전체" if tk == "All" else f"{rarity_token(tk)['symbol']}{DIRECT_EXCHANGE_COSTS.get(tk, 5)}"
            tb = QPushButton(lbl, shop_card)
            tb.setProperty("variant", "chip")
            tb.setProperty("active", "true" if tk == self._shop_tier_filter else "false")
            tb.setMinimumHeight(30)
            tb.setCursor(Qt.CursorShape.PointingHandCursor)
            tb.clicked.connect(lambda _c=False, r=tk: self._select_shop_tier(r))
            self._shop_tier_btns[tk] = tb
            tier_row.addWidget(tb, 1)
        slay.addLayout(tier_row)

        buy_row = QHBoxLayout()
        buy_row.setSpacing(8)
        self._direct_buy_combo = QComboBox(shop_card)
        self._direct_buy_combo.setMinimumHeight(40)
        self._direct_buy_combo.setStyleSheet(
            "QComboBox { background: #283548; color: #F8FAFC; border: 1px solid rgba(255,255,255,0.14); "
            "border-radius: 10px; padding: 6px 10px; font-size: 12px; font-weight: 700; }"
            "QComboBox QAbstractItemView { background: #1E293B; color: #F8FAFC; selection-background-color: #0369A1; }"
        )
        buy_row.addWidget(self._direct_buy_combo, 1)

        self._btn_direct_buy = QPushButton("🛒 직구 구매", shop_card)
        self._btn_direct_buy.setProperty("variant", "sky")
        self._btn_direct_buy.setMinimumHeight(42)
        self._btn_direct_buy.setMinimumWidth(104)
        self._btn_direct_buy.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_direct_buy.clicked.connect(self._on_direct_buy_clicked)
        buy_row.addWidget(self._btn_direct_buy)
        slay.addLayout(buy_row)
        lay.addWidget(shop_card)

        # 3. Duplication Token Synthesis (5:1 / 4:1 / 4:1 / 3:1)
        syn_card = QFrame(content)
        syn_card.setProperty("surface", "card")
        syn_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        syn_lay = QVBoxLayout(syn_card)
        syn_lay.setContentsMargins(12, 10, 12, 10)
        syn_lay.setSpacing(7)

        self._syn_hdr_lbl = QLabel("⚗️ <b>중복 토큰 승급 연성</b> (상위 등급 미보유 우선 확정 · 0G)", syn_card)
        self._syn_hdr_lbl.setStyleSheet("color: #F8FAFC; font-size: 12px; background: transparent;")
        syn_lay.addWidget(self._syn_hdr_lbl)

        syn_grid = QGridLayout()
        syn_grid.setSpacing(6)
        for idx, from_r in enumerate(("Common", "Uncommon", "Rare", "Epic")):
            rec = FUSION_RECIPES[from_r]
            to_r = rec["to_rarity"]
            ft = rarity_token(from_r)
            tt = rarity_token(to_r)
            btn = QPushButton(f"{ft['symbol']}→{tt['symbol']} (0/{rec['cost_tokens']})", syn_card)
            btn.setProperty("variant", "secondary")
            btn.setMinimumHeight(42)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, r=from_r: self._on_fusion_clicked(r))
            self._fusion_btns[from_r] = btn
            syn_grid.addWidget(btn, idx // 2, idx % 2)
        syn_lay.addLayout(syn_grid)
        lay.addWidget(syn_card)

        # 4. Preserved 2x2 Minigame Cards
        games_card = QFrame(content)
        games_card.setProperty("surface", "card")
        games_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        glay = QVBoxLayout(games_card)
        glay.setContentsMargins(12, 10, 12, 10)
        glay.setSpacing(8)

        g_hdr = QLabel("🎮 15초 미니게임 · 신기록 달성 시 ✨별조각 +1", games_card)
        g_hdr.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 800; background: transparent;")
        glay.addWidget(g_hdr)

        toys = [
            ("⚽ 공 던지기", "toy_fetch_ball", "바탕화면을 클릭해 공을 던져요!"),
            ("✈️ 종이비행기", "toy_paper_plane", "바람 불어주기 버튼으로 멀리 날려요!"),
            ("🏃 응원 달리기", "toy_dash_challenge", "응원 클릭 연타로 전력 질주!"),
            ("⛏️ 보물 찾기", "dig_now", "바닥을 파서 보물·별조각을 찾아요!"),
        ]
        t_grid = QGridLayout()
        t_grid.setSpacing(8)
        for idx, (lbl, tkey, tip) in enumerate(toys):
            b = QPushButton(f"{lbl}\n최고 기록 도전 · +✨1", games_card)
            b.setProperty("variant", "secondary")
            b.setMinimumHeight(58)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            if tkey == "dig_now":
                b.clicked.connect(self._on_dig_btn_clicked)
                self._toy_btns[tkey] = b
            else:
                b.clicked.connect(lambda _c=False, k=tkey: self.micro_toy_requested.emit(k))
                self._toy_btns[tkey] = b
            t_grid.addWidget(b, idx // 2, idx % 2)
        glay.addLayout(t_grid)
        lay.addWidget(games_card)

        # 5. Preserved Treasure Bag Summary
        bag_card = QFrame(content)
        bag_card.setProperty("surface", "card")
        bag_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        blay = QHBoxLayout(bag_card)
        blay.setContentsMargins(12, 10, 12, 10)
        blay.setSpacing(8)
        for tk in TREASURE_CATALOG.keys():
            lbl = QLabel("", bag_card)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                "background: #283548; color: #F8FAFC; border: 1px solid rgba(255,255,255,0.08); "
                "border-radius: 10px; padding: 6px 8px; font-size: 12px; font-weight: 700;"
            )
            self._treasure_lbls[tk] = lbl
            blay.addWidget(lbl, 1)
        lay.addWidget(bag_card)
        lay.addStretch(1)

        wrapper = QWidget()
        wlay = QVBoxLayout(wrapper)
        wlay.setContentsMargins(0, 0, 0, 0)
        wlay.addWidget(self._wrap_scroll(content))
        return wrapper

    # ------------------------------------------------------------------
    # Tab 3: Settings & Isolated Advanced Tools (REQ-06.1 / REQ-06.2)
    # ------------------------------------------------------------------
    def _build_tab_settings(self) -> QWidget:
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(10)

        # Standard user settings
        basic_card = QFrame(content)
        basic_card.setProperty("surface", "card")
        basic_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        blay = QVBoxLayout(basic_card)
        blay.setContentsMargins(12, 10, 12, 10)
        blay.setSpacing(8)

        bhdr = QLabel("⚙️ <b>기본 설정</b> (집중 방패 · 표시 동작)", basic_card)
        bhdr.setStyleSheet("color: #F8FAFC; font-size: 12.5px; background: transparent;")
        blay.addWidget(bhdr)

        b_grid = QGridLayout()
        b_grid.setSpacing(8)
        self._btn_set_zen = QPushButton("🧘 집중(Zen) 모드 전환", basic_card)
        self._btn_set_zen.setProperty("variant", "secondary")
        self._btn_set_zen.setMinimumHeight(42)
        self._btn_set_zen.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_set_zen.clicked.connect(
            lambda: self.zen_mode_toggled.emit(not bool(getattr(self._state, "zen_mode", False)))
        )

        self._btn_set_work_safe = QPushButton("🖱️ 클릭 관통 모드 전환", basic_card)
        self._btn_set_work_safe.setProperty("variant", "secondary")
        self._btn_set_work_safe.setMinimumHeight(42)
        self._btn_set_work_safe.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_set_work_safe.clicked.connect(
            lambda: self.work_safe_toggled.emit(not bool(getattr(self._state, "work_safe_mode", False)))
        )

        self._btn_set_fs_hide = QPushButton("🖥️ 전체화면 자동 숨김", basic_card)
        self._btn_set_fs_hide.setProperty("variant", "secondary")
        self._btn_set_fs_hide.setMinimumHeight(42)
        self._btn_set_fs_hide.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_set_fs_hide.clicked.connect(
            lambda: self.fullscreen_hide_toggled.emit(not bool(getattr(self._state, "auto_hide_fullscreen", True)))
        )

        self._btn_set_cursor_avoid = QPushButton("💨 커서 회피 전환", basic_card)
        self._btn_set_cursor_avoid.setProperty("variant", "secondary")
        self._btn_set_cursor_avoid.setMinimumHeight(42)
        self._btn_set_cursor_avoid.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_set_cursor_avoid.clicked.connect(
            lambda: self.cursor_avoid_toggled.emit(not self._is_cursor_avoid_enabled())
        )

        b_grid.addWidget(self._btn_set_zen, 0, 0)
        b_grid.addWidget(self._btn_set_work_safe, 0, 1)
        b_grid.addWidget(self._btn_set_fs_hide, 1, 0)
        b_grid.addWidget(self._btn_set_cursor_avoid, 1, 1)
        blay.addLayout(b_grid)
        lay.addWidget(basic_card)

        # REQ-06.2: Collapsible Settings > Advanced Tools (PC 정리 & Debug tools strictly isolated here)
        adv_card = QFrame(content)
        adv_card.setProperty("surface", "card")
        adv_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        alay = QVBoxLayout(adv_card)
        alay.setContentsMargins(12, 10, 12, 10)
        alay.setSpacing(8)

        self._btn_advanced_tools_toggle = QPushButton("🔧 고급 도구 (Advanced Tools) ▸", adv_card)
        self._btn_advanced_tools_toggle.setProperty("variant", "secondary")
        self._btn_advanced_tools_toggle.setMinimumHeight(42)
        self._btn_advanced_tools_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_advanced_tools_toggle.clicked.connect(self._toggle_advanced_tools_panel)
        alay.addWidget(self._btn_advanced_tools_toggle)

        self._advanced_tools_panel = QWidget(adv_card)
        self._advanced_tools_panel.setObjectName("SettingsAdvancedToolsPanel")
        ap_lay = QGridLayout(self._advanced_tools_panel)
        ap_lay.setContentsMargins(0, 4, 0, 0)
        ap_lay.setSpacing(8)

        self._btn_advanced_pc_cleanup = QPushButton("🧹 PC 정리 (메모리·임시파일)", self._advanced_tools_panel)
        self._btn_advanced_pc_cleanup.setProperty("variant", "secondary")
        self._btn_advanced_pc_cleanup.setMinimumHeight(42)
        self._btn_advanced_pc_cleanup.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_advanced_pc_cleanup.setToolTip("설정 > 고급 도구 전용: 메모리 워킹셋 및 임시파일 최적화")
        self._btn_advanced_pc_cleanup.clicked.connect(self._on_advanced_pc_cleanup_clicked)

        self._btn_advanced_ai = QPushButton("🤖 AI 연결 설정", self._advanced_tools_panel)
        self._btn_advanced_ai.setProperty("variant", "secondary")
        self._btn_advanced_ai.setMinimumHeight(42)
        self._btn_advanced_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_advanced_ai.clicked.connect(self._on_advanced_ai_settings_clicked)

        self._btn_advanced_reload = QPushButton("🔄 3D 뷰 새로고침", self._advanced_tools_panel)
        self._btn_advanced_reload.setProperty("variant", "secondary")
        self._btn_advanced_reload.setMinimumHeight(42)
        self._btn_advanced_reload.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_advanced_reload.clicked.connect(self._on_advanced_reload_clicked)

        self._btn_advanced_reset_pos = QPushButton("📍 작업표시줄 위치 복귀", self._advanced_tools_panel)
        self._btn_advanced_reset_pos.setProperty("variant", "secondary")
        self._btn_advanced_reset_pos.setMinimumHeight(42)
        self._btn_advanced_reset_pos.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_advanced_reset_pos.clicked.connect(self._on_advanced_reset_pos_clicked)

        ap_lay.addWidget(self._btn_advanced_pc_cleanup, 0, 0)
        ap_lay.addWidget(self._btn_advanced_ai, 0, 1)
        ap_lay.addWidget(self._btn_advanced_reload, 1, 0)
        ap_lay.addWidget(self._btn_advanced_reset_pos, 1, 1)
        self._advanced_tools_panel.hide()
        alay.addWidget(self._advanced_tools_panel)
        lay.addWidget(adv_card)
        lay.addStretch(1)

        wrapper = QWidget()
        wlay = QVBoxLayout(wrapper)
        wlay.setContentsMargins(0, 0, 0, 0)
        wlay.addWidget(self._wrap_scroll(content))
        return wrapper

    def _toggle_advanced_tools_panel(self) -> None:
        vis = not self._advanced_tools_panel.isVisible()
        self._advanced_tools_panel.setVisible(vis)
        self._btn_advanced_tools_toggle.setText(
            "🔧 고급 도구 (Advanced Tools) ▾" if vis else "🔧 고급 도구 (Advanced Tools) ▸"
        )

    def _on_advanced_pc_cleanup_clicked(self) -> None:
        if self._host_pet is not None and hasattr(self._host_pet, "run_pc_cleanup"):
            self._host_pet.run_pc_cleanup(show_bubble=True)
            self.set_feedback("🧹 [설정 > 고급 도구] PC 정리를 실행했어요!")
            return
        try:
            from system_cleaner import run_advanced_pc_cleanup

            res = run_advanced_pc_cleanup()
            self.set_feedback(f"🧹 [설정 > 고급 도구] PC 정리 완료 ({res.get('freed_mb', 0)}MB 확보)")
        except Exception as exc:
            self.set_feedback(f"⚠️ PC 정리 대기 중: {exc}")

    def _on_advanced_ai_settings_clicked(self) -> None:
        if self._host_pet is not None and hasattr(self._host_pet, "_open_llm_settings"):
            self._host_pet._open_llm_settings()

    def _on_advanced_reload_clicked(self) -> None:
        wv = getattr(self._host_pet, "web_view", None) if self._host_pet is not None else None
        if wv is not None and hasattr(wv, "reload"):
            wv.reload()
            self.set_feedback("🔄 [설정 > 고급 도구] 3D 뷰를 새로고침했어요.")

    def _on_advanced_reset_pos_clicked(self) -> None:
        if self._host_pet is not None and hasattr(self._host_pet, "_place_on_taskbar"):
            self._host_pet._place_on_taskbar()
            self.set_feedback("📍 [설정 > 고급 도구] 작업표시줄 위치로 복귀했어요.")

    def _select_shop_tier(self, tier: str) -> None:
        self._shop_tier_filter = tier
        for k, b in self._shop_tier_btns.items():
            b.setProperty("active", "true" if k == tier else "false")
            b.style().unpolish(b)
            b.style().polish(b)
        self._refresh_direct_buy_combo()

    def _refresh_direct_buy_combo(self) -> None:
        world_store, diorama_store, _event_bus = self._get_world_and_diorama_stores()
        shards = int(self._state.treasures.get("shiny_shard", 0))
        prev_uid = self._direct_buy_combo.currentData()
        self._direct_buy_combo.blockSignals(True)
        self._direct_buy_combo.clear()

        candidates: list[tuple[int, str, str]] = []
        for uid, sp in GACHA_CATALOG.items():
            rar = str(sp.get("rarity", "Common"))
            if self._shop_tier_filter != "All" and rar != self._shop_tier_filter:
                continue
            owned = (
                _is_item_owned(self._state, uid, diorama_store=diorama_store)
                if _is_item_owned is not None
                else False
            )
            if owned:
                continue
            cost = int(DIRECT_EXCHANGE_COSTS.get(rar, 5))
            tok = rarity_token(rar)
            label = f"{tok['symbol']} [{tok['kr']}] {sp.get('icon', '🎁')} {sp['name']} ({cost}✨)"
            candidates.append((cost, label, uid))

        candidates.sort(key=lambda x: (x[0], x[1]))
        restore_idx = 0
        for idx, (_cost, label, uid) in enumerate(candidates):
            self._direct_buy_combo.addItem(label, uid)
            if uid == prev_uid:
                restore_idx = idx
        if candidates:
            self._direct_buy_combo.setCurrentIndex(restore_idx)
            sel_uid = str(self._direct_buy_combo.currentData() or "")
            sel_rar = str(GACHA_CATALOG.get(sel_uid, {}).get("rarity", "Common"))
            sel_cost = int(DIRECT_EXCHANGE_COSTS.get(sel_rar, 5))
            self._btn_direct_buy.setEnabled(shards >= sel_cost)
            self._btn_direct_buy.setText(f"🛒 직구 ({sel_cost}✨)")
        else:
            self._direct_buy_combo.addItem("해당 등급 모두 보유 완료!", "")
            self._btn_direct_buy.setEnabled(False)
            self._btn_direct_buy.setText("🛒 보유 완료")
        self._direct_buy_combo.blockSignals(False)

    def _on_direct_buy_clicked(self) -> None:
        uid = str(self._direct_buy_combo.currentData() or "")
        if not uid:
            return
        self.direct_exchange_requested.emit(uid)
        if _direct_exchange is None:
            return
        world_store, diorama_store, event_bus = self._get_world_and_diorama_stores()
        ok, payload = _direct_exchange(
            self._state,
            uid,
            world_store=world_store,
            diorama_store=diorama_store,
            event_bus=event_bus,
        )
        if ok:
            item = payload.get("item", {}) if isinstance(payload, dict) else {}
            name = item.get("name", uid)
            self.set_feedback(f"🛒 [{name}] 별조각 확정 직구 완료!")
            if self._wallet_bridge is not None:
                self._wallet_bridge.notify_sync()
        else:
            reason = payload.get("error", "별조각이 부족합니다.") if isinstance(payload, dict) else "구매 불가"
            self.set_feedback(f"⚠️ 직구 실패: {reason}")
        self.refresh_ui()

    def _on_fusion_clicked(self, from_rarity: str) -> None:
        self.fusion_requested.emit(from_rarity)
        if _fuse_duplicates is None:
            return
        world_store, diorama_store, event_bus = self._get_world_and_diorama_stores()
        ok, payload = _fuse_duplicates(
            self._state,
            from_rarity,
            world_store=world_store,
            diorama_store=diorama_store,
            event_bus=event_bus,
        )
        if ok:
            if isinstance(payload, dict) and payload.get("fallback"):
                self.set_feedback(
                    f"⚗️ 상위 등급 올컬렉트! 대체 보상 ✨+{payload.get('fallback_shards', 0)} · 티켓 +{payload.get('fallback_tickets', 0)}"
                )
            else:
                item = payload.get("item", {}) if isinstance(payload, dict) else {}
                self.set_feedback(f"⚗️ 승급 연성 성공! [{item.get('name', from_rarity)}] 획득!")
            if self._wallet_bridge is not None:
                self._wallet_bridge.notify_sync()
        else:
            reason = payload.get("error", "토큰이 부족합니다.") if isinstance(payload, dict) else "연성 불가"
            self.set_feedback(f"⚠️ 연성 실패: {reason}")
        self.refresh_ui()

    def _is_cursor_avoid_enabled(self) -> bool:
        prefs = getattr(self._host_pet, "_prefs", None) if self._host_pet is not None else None
        return bool(getattr(prefs, "avoid_mouse_cursor", True))

    @staticmethod
    def _reflow_visible_grid(grid: QGridLayout, ordered_btns: list[QPushButton], cols: int = 3) -> None:
        while grid.count():
            grid.takeAt(0)
        vis_idx = 0
        for b in ordered_btns:
            if not b.isHidden():
                grid.addWidget(b, vis_idx // cols, vis_idx % cols)
                vis_idx += 1

    def _on_dig_btn_clicked(self) -> None:
        if self._host_pet is not None and hasattr(self._host_pet, "start_idle_dig"):
            self._host_pet.start_idle_dig(manual=True)
            self.set_feedback("⛏️ 펫이 바탕화면 바닥을 살살 파서 보물을 찾고 있어요!")

    def _switch_tab(self, idx: int) -> None:
        self._stack.setCurrentIndex(idx)
        for i, b in enumerate(self._tab_btns):
            b.setProperty("active", "true" if i == idx else "false")
            b.style().unpolish(b)
            b.style().polish(b)

    def _on_hat_clicked(self, hat_key: str) -> None:
        if hat_key not in self._state.unlocked_hats and hat_key != "none":
            return
        self._state.equip_hat(hat_key)
        self.hat_selected.emit(hat_key)
        spec = self._hat_catalog.get(hat_key, {})
        self.set_feedback(f"👑 [{spec.get('name', hat_key)}] 모자를 착용했어요!")
        self.refresh_ui()

    def _on_prop_clicked(self, prop_key: str) -> None:
        if prop_key not in self._state.unlocked_props:
            return
        ok, is_on = self._state.toggle_prop(prop_key)
        if not ok:
            return
        self.props_changed.emit()
        spec = self._prop_catalog.get(prop_key, {})
        guests = _guests_loving_prop(prop_key)
        hint = f" ({', '.join(guests)} 방문 확률 UP!)" if (is_on and guests) else ""
        self.set_feedback(
            f"🏡 [{spec.get('name', prop_key)}] 소품을 {'정원에 배치했어요!' + hint if is_on else '정원에서 회수했어요.'}"
        )
        self.refresh_ui()

    def set_feedback(self, msg: str) -> None:
        from ui.overlays import format_readable_popup_text

        self._feedback_lbl.setText(format_readable_popup_text(str(msg), max_lines=2))

    def _refresh_codex_tab(self, world_store: Any, diorama_store: Any) -> None:
        stars_map = _get_awakened_stars_map(self._state) if _get_awakened_stars_map is not None else {}

        # Summary & Synergy count
        if _get_codex_summary is not None:
            summary = _get_codex_summary(self._state, diorama_store=diorama_store, world_store=world_store)
            unlocked_cnt = int(summary.get("unlocked", 0))
            total_cnt = int(summary.get("total", 78))
            pct = float(summary.get("pct", 0.0))
            by_cat = summary.get("by_category", {})
        else:
            unlocked_cnt = len(self._state.visitor_codex)
            total_cnt = max(78, len(self._codex_cards))
            pct = (unlocked_cnt / float(max(1, total_cnt))) * 100.0
            by_cat = {}

        syn_list = (
            _evaluate_synergies(self._state, diorama_store=diorama_store)
            if _evaluate_synergies is not None
            else []
        )
        syn_names = [s.get("name", "") for s in syn_list[:2] if isinstance(s, dict)]
        syn_txt = f" · 세트 시너지 {len(syn_list)}/2" + (f" ({', '.join(syn_names)})" if syn_names else "")
        self._codex_progress_lbl.setText(
            f"📖 통합 도감 <b>{unlocked_cnt}/{total_cnt} ({pct:.1f}%)</b> · 마일스톤 25/50/75/100%{syn_txt}"
        )
        self._tab_btns[2].setText(f"📖 도감·시너지 ({unlocked_cnt}/{total_cnt})")

        # Filter chip live counts
        if by_cat:
            v_c = by_cat.get("visitors", {})
            h_c = by_cat.get("hats", {})
            p_c = by_cat.get("props", {})
            d_c = by_cat.get("diorama", {})
            f_c = by_cat.get("fish", {})
            s_c = by_cat.get("stones", {})
            self._codex_filter_btns["visitors"].setText(f"🦊 손님 {v_c.get('unlocked', 0)}/{v_c.get('total', 14)}")
            self._codex_filter_btns["hats"].setText(f"👑 모자 {h_c.get('unlocked', 0)}/{h_c.get('total', 20)}")
            self._codex_filter_btns["props_diorama"].setText(
                f"🏡 소품 {p_c.get('unlocked', 0) + d_c.get('unlocked', 0)}/{p_c.get('total', 12) + d_c.get('total', 12)}"
            )
            self._codex_filter_btns["fish"].setText(f"🐟 어류 {f_c.get('unlocked', 0)}/{f_c.get('total', 12)}")
            self._codex_filter_btns["stones"].setText(f"💎 원석 {s_c.get('unlocked', 0)}/{s_c.get('total', 8)}")

        # Visitor 14 cards (preserves verify_v18 '???' + '단서:' invariant!)
        for v in VISITOR_GLB_CATALOG:
            rec = self._state.visitor_codex.get(v["file"])
            lbl = self._visitor_cards[v["file"]]
            fav_name = CAMP_PROP_CATALOG.get(v.get("fav_prop", ""), {}).get("name", "자유 방문")
            hint_txt = str(v.get("hint", "") or f"선호 소품: {fav_name}")
            if rec:
                visits = int(rec.get("visits", 1))
                aff = int(rec.get("affinity", 1))
                lbl.setText(
                    f"<b>{v['icon']} {v['name']}</b><br>"
                    f"<span style='color:#38BDF8;font-size:11px;'>Lv.{aff} · {visits}회 방문</span>"
                )
                lbl.setStyleSheet(
                    "background: #283548; color: #F8FAFC; border: 1.5px solid #38BDF8; "
                    "border-radius: 11px; padding: 6px; font-size: 11.5px;"
                )
            else:
                lbl.setText(
                    f"<span style='color:#CBD5E1;'>🔒 <b>???</b></span><br>"
                    f"<span style='color:#94A3B8;font-size:10.5px;'>단서: {hint_txt}</span>"
                )
                lbl.setStyleSheet(
                    "background: #1E293B; color: #CBD5E1; border: 1.5px dashed #475569; "
                    "border-radius: 11px; padding: 6px; font-size: 11.5px;"
                )

        # Remaining 64 Codex silhouette + hint cards
        for uid, sp in self._codex_catalog.items():
            if sp.get("category") == "visitors":
                continue
            lbl = self._codex_cards.get(uid)
            if lbl is None:
                continue
            rar = str(sp.get("rarity", "Common"))
            tok = rarity_token(rar)
            owned = (
                _is_item_owned(self._state, uid, diorama_store=diorama_store)
                if _is_item_owned is not None
                else False
            )
            if owned:
                star = int(stars_map.get(uid, 0) or 0)
                star_txt = f" · ★{star}" if star > 0 else ""
                lbl.setText(
                    f"<b>{sp.get('icon', '🎁')} {sp['name']}</b><br>"
                    f"<span style='color:{tok['pill_fg']};font-size:10.5px;'>{tok['symbol']} {tok['kr']}{star_txt}</span>"
                )
                lbl.setStyleSheet(
                    f"background: #283548; color: #F8FAFC; border: 1.5px solid {tok['color']}; "
                    "border-radius: 11px; padding: 6px; font-size: 11.5px;"
                )
                lbl.setToolTip(f"[{tok['symbol']} {tok['kr']}] {sp['name']}\n{sp.get('desc', '')}")
            else:
                hint = str(sp.get("hint", "별빛 캡슐 또는 확정 직구로 획득"))
                short_hint = hint if len(hint) <= 18 else hint[:17] + "…"
                lbl.setText(
                    f"<span style='color:#CBD5E1;'>🔒 <b>???</b> ({tok['symbol']})</span><br>"
                    f"<span style='color:#94A3B8;font-size:10.5px;'>{short_hint}</span>"
                )
                lbl.setStyleSheet(
                    f"background: #172033; color: #CBD5E1; border: 1.5px dashed {tok['color']}; "
                    "border-radius: 11px; padding: 6px; font-size: 11.5px;"
                )
                lbl.setToolTip(f"미해금 ({tok['symbol']} {tok['kr']})\n획득 힌트: {hint}")

    def refresh_ui(self) -> None:
        tb = self._state.typing_bonuses()
        focus_min = int(tb["focus_seconds_today"] // 60)
        shards = int(self._state.treasures.get("shiny_shard", 0))
        rem_sec = max(0, int(round(1800.0 - float(self._state.capsule_progress_sec))))
        rem_mm, rem_ss = divmod(rem_sec, 60)

        world_store, diorama_store, _event_bus = self._get_world_and_diorama_stores()
        blueprints = int(getattr(world_store, "blueprints", 0) or 0)
        self.currency_bar.update_wallet(WalletSnapshot(gold=int(self._state.gold), star_shards=shards, blueprints=blueprints))
        self._on_shield_state_synced(
            FocusShieldState(
                work_safe_mode=bool(self._state.work_safe_mode),
                zen_mode=bool(self._state.zen_mode),
                auto_hide_fullscreen=bool(self._state.auto_hide_fullscreen),
                avoid_mouse_cursor=self._is_cursor_avoid_enabled(),
            )
        )

        # Starter banner status & switcher refresh
        starter_used = int(getattr(self._state, "starter_pulls_used", 0) or 0)
        starter_done = self._is_starter_archived()
        if starter_done and self._active_banner == "starter":
            self._active_banner = "standard"
        self._banner_btns["starter"].setText("🌱 스타터 완료" if starter_done else f"🌱 스타터 ({starter_used}/20)")
        self._banner_btns["starter"].setEnabled(not starter_done)
        self._banner_btns["standard"].setText(f"✨ 상시 (🎫{self._ticket_balance('standard')})")
        self._banner_btns["pickup"].setText(f"🌟 픽업 (🎫{self._ticket_balance('pickup')})")
        for bid, btn in self._banner_btns.items():
            btn.setProperty("active", "true" if bid == self._active_banner else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Tab 0: Active Banner Hero, Dual Pity, 1-Pull & 10-Pull CTAs
        bspec = BANNER_UI_SPECS[self._active_banner]
        self._banner_ribbon_lbl.setText(bspec["title"])
        total_collectibles = (len(self._hat_catalog) - 1) + len(self._prop_catalog)
        owned_collectibles = len([h for h in self._state.unlocked_hats if h != "none"]) + len(self._state.unlocked_props)

        last_g = getattr(self._state, "last_gacha_result", None)
        if isinstance(last_g, dict) and isinstance(last_g.get("item"), dict):
            it = last_g["item"]
            kind = str(it.get("kind", "hat"))
            key = str(it.get("key", ""))
            rar = str(it.get("rarity", "Common"))
            pm = self._thumb_pixmap(kind, key, 80)
            tag = "중복→✨" if last_g.get("is_duplicate") else "NEW!"
            self._gacha_card.set_showcase(
                pm,
                badge=tag,
                title=str(it.get("name", key)),
                subtitle=f"무료 캡슐 {rem_mm:02d}:{rem_ss:02d} · Lv.{int(self._state.pet_level)}",
                rarity=rar,
            )
        else:
            pm_default = self._thumb_pixmap("hat", bspec["showcase_key"], 80) or self._thumb_pixmap("hat", "golden_crown", 80)
            self._gacha_card.set_showcase(
                pm_default,
                badge="전설 ♛",
                title=bspec["showcase_title"],
                subtitle=f"무료 캡슐 {rem_mm:02d}:{rem_ss:02d} · Lv.{int(self._state.pet_level)}",
                rarity=bspec["showcase_rarity"],
            )
        self._gacha_card.show()

        pity_states = getattr(self._state, "pity_states", {}) or {}
        bpity = pity_states.get(self._active_banner, {}) if isinstance(pity_states, dict) else {}
        pity_epic = int(bpity.get("pity_epic", getattr(self._state, "pity_counter", 0)) or 0)
        pity_leg = int(bpity.get("pity_leg", getattr(self._state, "pity_counter", 0)) or 0)
        pickup_guar = bool(bpity.get("pickup_guaranteed", False))
        mileage = int(getattr(self._state, "craft_mileage", 0) or 0)

        self._pity_bar.set_pity(
            pity_leg,
            rare_cap=bspec["epic_cap"],
            epic_cap=bspec["leg_cap"],
            owned=owned_collectibles,
            total=total_collectibles,
        )
        guar_tag = " · 🎯픽업 확정!" if (self._active_banner == "pickup" and pickup_guar) else ""
        self._pity_detail_lbl.setText(
            f"◈영웅 {pity_epic}/{bspec['epic_cap']} · ♛전설 {pity_leg}/{bspec['leg_cap']} · 마일리지 {mileage}/100{guar_tag}"
        )

        tk_cnt = self._ticket_balance(self._active_banner)
        single_cost = int(bspec["single_cost"])
        ten_cost = int(bspec["ten_cost"])
        self._btn_open_cap.setText(f"🎁 티켓 1회 ({tk_cnt})" if self._active_banner != "standard" else f"🎁 무료 캡슐 ({self._state.capsules_available})")
        self._btn_open_cap.setEnabled(tk_cnt > 0 if self._active_banner != "standard" else self._state.capsules_available > 0)
        self._btn_buy_cap.setText(f"💰 골드 1회 {single_cost}G")
        self._btn_buy_cap.setEnabled(self._state.gold >= single_cost)
        self._btn_ten_pull.setText(f"🌟 10연차 ({ten_cost:,}G / 🎫9) · ★Rare+ 확정")
        can_ten = (tk_cnt >= 9) or (self._state.gold >= ten_cost)
        if self._active_banner == "starter" and starter_used + 10 > 20:
            can_ten = False
        self._btn_ten_pull.setEnabled(can_ten)

        can_morning = self._state.can_claim_morning_parcel()
        self._btn_morning.setText("받기" if can_morning else "완료")
        self._btn_morning.setEnabled(can_morning)

        self._rhythm_lbl.setText(
            f"⌨️ <b>오늘 활동 리듬</b> — 타자 {tb['today_keystrokes']:,}타 · 클릭 {tb['today_clicks']:,}회 · "
            f"집중 {focus_min}분 ({tb['rank_title']}) · 🎫상시 {self._ticket_balance('standard')} · 🌟픽업 {self._ticket_balance('pickup')}"
        )

        # Tab 1: Wardrobe Fitting Stage & 3-Col Reflow Grids (preserves verify_v20 & verify_v22!)
        hat_owned_cnt = len([h for h in self._state.unlocked_hats if h != "none"])
        prop_owned_cnt = len(self._state.unlocked_props)
        eq_key = self._state.equipped_hat if self._state.equipped_hat in self._hat_catalog else "none"
        eq_spec = self._hat_catalog[eq_key]
        self._fitting_stage.set_fitting(
            self._thumb_pixmap("hat", eq_key, 56) if eq_key != "none" else None,
            eq_spec["name"],
            len(self._state.active_props),
            self._state.worldview,
        )
        self._sub_hat_btn.setText(f"👑 모자 ({hat_owned_cnt}/{len(self._hat_catalog) - 1})")
        self._sub_prop_btn.setText(f"🏡 소품 ({prop_owned_cnt}/{len(self._prop_catalog)})")

        new_keys = set(getattr(self._state, "newly_unlocked_keys", []) or [])
        stars_map = _get_awakened_stars_map(self._state) if _get_awakened_stars_map is not None else {}
        for hk, card in self._hat_btns.items():
            unlocked = hk in self._state.unlocked_hats
            equipped = self._state.equipped_hat == hk
            spec = self._hat_catalog[hk]
            rar = str(spec.get("rarity", "Common"))
            tok = rarity_token(rar)
            star = int(stars_map.get(f"hat:{hk}", 0) or 0)
            star_line = f" · 각성 ★{star}" if star > 0 else ""
            card.setVisible(unlocked or hk == "none")
            card.set_card_state(
                title=spec["name"],
                rarity=rar,
                equipped=equipped,
                equipped_label="착용중",
                is_new=(f"hat:{hk}" in new_keys),
            )
            card.setToolTip(f"[{tok['symbol']} {tok['kr']}{star_line}] {spec['name']}\n{spec['desc']}\n(클릭하면 바로 착용해요!)")
        self._reflow_visible_grid(self._hat_grid, list(self._hat_btns.values()), cols=3)

        for pk, card in self._prop_btns.items():
            unlocked = pk in self._state.unlocked_props
            active = pk in self._state.active_props
            spec = self._prop_catalog[pk]
            rar = str(spec.get("rarity", "Common"))
            tok = rarity_token(rar)
            star = int(stars_map.get(f"prop:{pk}", 0) or 0)
            star_line = f" · 각성 ★{star}" if star > 0 else ""
            guests = _guests_loving_prop(pk)
            guest_line = f"\n🦊 선호 손님: {', '.join(guests)}" if guests else ""
            card.setVisible(unlocked)
            card.set_card_state(
                title=spec["name"],
                rarity=rar,
                equipped=active,
                equipped_label="배치중",
                is_new=(f"prop:{pk}" in new_keys),
            )
            card.setToolTip(f"[{tok['symbol']} {tok['kr']}{star_line}] {spec['name']}\n{spec['desc']}{guest_line}")
        self._reflow_visible_grid(self._prop_grid, list(self._prop_btns.values()), cols=3)

        for wk, b in self._world_btns.items():
            b.setProperty("active", "true" if self._state.worldview == wk else "false")
            b.style().unpolish(b)
            b.style().polish(b)

        # Tab 2: Visitor Spotlight + 78-Item Unified Codex
        coord = getattr(self._host_pet, "coordinator", None) if self._host_pet is not None else None
        vis_mgr = getattr(coord, "visitor_manager", None) if coord is not None else None
        cur_vis = getattr(vis_mgr, "current_visitor", None) if vis_mgr is not None else None
        if cur_vis is not None:
            greeted = bool(getattr(vis_mgr, "_greeted_current_visitor", False))
            self._vis_avatar_lbl.setText(str(cur_vis.get("icon", "🦊")))
            status_txt = "✅ 인사 완료!" if greeted else "👉 인사하면 ✨별조각 +1 선물!"
            self._visitor_live_lbl.setText(
                f"<b>{cur_vis['name']}</b> — \"{cur_vis['line']}\"<br><span style='color:#34D399;'>{status_txt}</span>"
            )
            self._btn_greet_vis.setEnabled(not greeted)
        else:
            self._vis_avatar_lbl.setText("🦊")
            if self._state.active_props:
                names = [self._prop_catalog[p]["name"] for p in self._state.active_props if p in self._prop_catalog]
                self._visitor_live_lbl.setText(
                    f"🏕️ 배치 소품: <b>{', '.join(names[:3])}</b><br><span style='color:#CBD5E1;'>간식 초대(80G)로 바로 부를 수 있어요.</span>"
                )
            else:
                self._visitor_live_lbl.setText(
                    "🏕️ 아직 정원에 소품이 없어요.<br><span style='color:#CBD5E1;'>[옷장·꾸미기]에서 소품을 배치해 보세요.</span>"
                )
            self._btn_greet_vis.setEnabled(False)

        self._refresh_codex_tab(world_store, diorama_store)

        # Tab 3: Craft Banner + Direct-Buy Shop + Duplication Synthesis + Minigames + Treasures
        self._craft_title_lbl.setText(f"<b>별조각 3개 → 랜덤 미보유 보급</b> ({min(3, shards)}/3 · 보유 {shards}개)")
        self._shard_bar.set_shards(shards)
        self._craft_btn.setEnabled(shards >= 3)

        self._refresh_direct_buy_combo()

        tokens = (
            _get_duplication_tokens(self._state)
            if _get_duplication_tokens is not None
            else (getattr(self._state, "duplication_tokens", {}) or {})
        )
        for from_r, btn in self._fusion_btns.items():
            rec = FUSION_RECIPES[from_r]
            need = int(rec["cost_tokens"])
            have = int(tokens.get(from_r, 0) or 0)
            ft = rarity_token(from_r)
            tt = rarity_token(rec["to_rarity"])
            btn.setText(f"{ft['symbol']}{ft['kr']} → {tt['symbol']}{tt['kr']} ({have}/{need})")
            btn.setEnabled(have >= need)
            btn.setToolTip(f"{ft['kr']} 중복 토큰 {need}개로 {tt['kr']} 등급 미보유 확정 캡슐 제작 (0G)")

        bests = getattr(self._state, "toy_best_scores", {}) or {}
        toy_labels = {
            "toy_fetch_ball": ("⚽ 공 던지기", f"최고 기록: {int(bests.get('toy_fetch_ball', 0))}점 · +✨1"),
            "toy_paper_plane": ("✈️ 종이비행기", f"최고 기록: {int(bests.get('toy_paper_plane', 0))}m · +✨1"),
            "toy_dash_challenge": ("🏃 응원 달리기", f"최고 기록: {int(bests.get('toy_dash_challenge', 0))}회 · +✨1"),
            "dig_now": ("⛏️ 보물 찾기", "바닥 발굴 보물 · +✨1"),
        }
        for tkey, (tname, tsub) in toy_labels.items():
            if tkey in self._toy_btns:
                self._toy_btns[tkey].setText(f"{tname}\n{tsub}")

        for tk, tspec in TREASURE_CATALOG.items():
            cnt = int(self._state.treasures.get(tk, 0))
            if tk in self._treasure_lbls:
                self._treasure_lbls[tk].setText(f"{tspec['icon']} {tspec['name']} {cnt}개")

    def hideEvent(self, event) -> None:
        if self._gacha_modal is not None:
            self._gacha_modal.stop_sequence()
        super().hideEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
            return
        super().keyPressEvent(event)

    def open_near_pet(self, pet_geom: QRect, tab_idx: int = 0) -> None:
        self._switch_tab(max(0, min(3, tab_idx)))
        self.refresh_ui()
        screen = QGuiApplication.screenAt(pet_geom.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        x = pet_geom.right() + 10
        if x + self.width() > avail.right() - 8:
            x = pet_geom.left() - self.width() - 10
        x = max(avail.left() + 8, min(avail.right() - self.width() - 8, x))
        y = max(avail.top() + 8, min(avail.bottom() - self.height() - 8, pet_geom.bottom() - self.height()))
        self.move(x, y)
        self.show()
        self.raise_()

    def show_beside_pet(self, pet_geom: QRect, tab_idx: int = 0) -> None:
        self.open_near_pet(pet_geom, tab_idx=tab_idx)

    def open_bag_tab(self, pet_geom: QRect) -> None:
        self.open_near_pet(pet_geom, tab_idx=1)
