"""UnifiedPopupShell, WalletBridge, FocusShieldPopover & Shared Twilight HUD Components (AGENT_1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from PyQt6.QtCore import QObject, QPoint, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import runtime as _rt
from ui.theme_tokens import (
    CARD_BG,
    CLUSTER_FOCUS_VIOLET,
    CLUSTER_GROWTH_MINT,
    CLUSTER_INTERACT_SKY,
    SHELL_BG,
    SLOT_BG,
    TEXT_ACCENT_GOLD,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    load_twilight_stylesheet,
    rarity_token,
)


@dataclass(frozen=True)
class WalletSnapshot:
    """Immutable 3-currency snapshot rendered in every UnifiedPopupShell header pill."""

    gold: int = 0
    star_shards: int = 0
    blueprints: int = 0


@dataclass(frozen=True)
class FocusShieldState:
    """Unified non-intrusive protection toggles shared across header popover & hotkeys."""

    work_safe_mode: bool = False
    zen_mode: bool = False
    auto_hide_fullscreen: bool = True
    avoid_mouse_cursor: bool = True


class WalletBridge(QObject):
    """Single broadcaster unifying AmbientCompanionState and PetWorldStateStore currencies."""

    wallet_changed = pyqtSignal(object)  # WalletSnapshot
    shield_changed = pyqtSignal(object)  # FocusShieldState

    def __init__(
        self,
        ambient_state: Optional[Any] = None,
        world_store: Optional[Any] = None,
        host_pet: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._ambient = ambient_state
        self._world = world_store
        self._host_pet = host_pet

    def bind_sources(
        self,
        ambient_state: Optional[Any] = None,
        world_store: Optional[Any] = None,
        host_pet: Optional[Any] = None,
    ) -> None:
        if ambient_state is not None:
            self._ambient = ambient_state
        if world_store is not None:
            self._world = world_store
        if host_pet is not None:
            self._host_pet = host_pet
        self.notify_sync()

    def snapshot(self) -> WalletSnapshot:
        gold = int(getattr(self._ambient, "gold", getattr(self._world, "gold", 0)) or 0)
        amb_shards = 0
        if self._ambient is not None and hasattr(self._ambient, "treasures"):
            amb_shards = int(self._ambient.treasures.get("shiny_shard", 0) or 0)
        world_shards = int(getattr(self._world, "star_shards", amb_shards) or 0)
        shards = amb_shards if self._ambient is not None else world_shards
        if self._world is not None and self._ambient is not None and self._world.star_shards != shards:
            self._world.star_shards = shards
        blueprints = int(getattr(self._world, "blueprints", 0) or 0)
        return WalletSnapshot(gold=max(0, gold), star_shards=max(0, shards), blueprints=max(0, blueprints))

    def shield_snapshot(self) -> FocusShieldState:
        prefs = getattr(self._host_pet, "_prefs", None)
        return FocusShieldState(
            work_safe_mode=bool(getattr(self._ambient, "work_safe_mode", False)),
            zen_mode=bool(getattr(self._ambient, "zen_mode", False)),
            auto_hide_fullscreen=bool(getattr(self._ambient, "auto_hide_fullscreen", True)),
            avoid_mouse_cursor=bool(getattr(prefs, "avoid_mouse_cursor", True)),
        )

    def notify_sync(self) -> None:
        self.wallet_changed.emit(self.snapshot())
        self.shield_changed.emit(self.shield_snapshot())


def apply_non_intrusive_window_flags(
    widget: QWidget,
    *,
    always_on_top: bool = True,
    accept_focus: bool = False,
) -> None:
    """Applies Cozy Tactile frameless flags while preventing keyboard focus theft from work windows."""
    flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
    if not accept_focus:
        flags |= Qt.WindowType.WindowDoesNotAcceptFocus
        widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    if always_on_top:
        flags |= Qt.WindowType.WindowStaysOnTopHint
    widget.setWindowFlags(flags)


class CurrencyPillBar(QFrame):
    """Compact 32px unified currency pill: 🪙G · ✨별조각 · 📜설계도."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("CurrencyPillBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(32)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(8)
        self._lbl = QLabel("🪙 0G  ·  ✨ 0  ·  📜 0", self)
        self._lbl.setObjectName("CurrencyPillText")
        lay.addWidget(self._lbl)
        self.setToolTip("보유 재화: 골드(G) · 별조각(✨) · 디오라마 설계도(📜)")

    def update_wallet(self, snap: WalletSnapshot) -> None:
        self._lbl.setText(
            f"<span style='color:#FBBF24;'>🪙 {snap.gold:,}G</span>"
            f"  <span style='color:#64748B;'>·</span>  "
            f"<span style='color:#38BDF8;'>✨ {snap.star_shards}</span>"
            f"  <span style='color:#64748B;'>·</span>  "
            f"<span style='color:#CBD5E1;'>📜 {snap.blueprints}</span>"
        )


class _TogglePillButton(QPushButton):
    """Tactile sliding ON/OFF pill switch with circular thumb knob (REF 01 / REF 04)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("", parent)
        self._on = False
        self.setFixedSize(56, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_checked_visual(False)

    def set_checked_visual(self, on: bool) -> None:
        self._on = bool(on)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        w, h = float(self.width()), float(self.height())
        track = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        if self._on:
            p.setBrush(QColor("#047857"))
            p.setPen(QPen(QColor("#34D399"), 1.5))
        else:
            p.setBrush(QColor("#334155"))
            p.setPen(QPen(QColor("#64748B"), 1.2))
        p.drawRoundedRect(track, h * 0.5, h * 0.5)

        # Sliding circular white thumb knob
        knob_d = h - 8.0
        knob_x = (w - knob_d - 4.0) if self._on else 4.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#F8FAFC"))
        p.drawEllipse(QRectF(knob_x, 4.0, knob_d, knob_d))

        f = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 8, QFont.Weight.ExtraBold)
        f.setPixelSize(10)
        p.setFont(f)
        p.setPen(QColor("#F8FAFC") if self._on else QColor("#CBD5E1"))
        txt_r = QRectF(6.0, 0.0, w - knob_d - 10.0, h) if self._on else QRectF(knob_d + 6.0, 0.0, w - knob_d - 10.0, h)
        p.drawText(txt_r, Qt.AlignmentFlag.AlignCenter, "ON" if self._on else "OFF")
        p.end()


class FocusShieldPopover(QWidget):
    """Header shield popover housing non-intrusive office protection toggles (REF 01)."""

    work_safe_toggled = pyqtSignal(bool)
    zen_mode_toggled = pyqtSignal(bool)
    fullscreen_hide_toggled = pyqtSignal(bool)
    cursor_avoid_toggled = pyqtSignal(bool)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._state = FocusShieldState()
        apply_non_intrusive_window_flags(self, always_on_top=True, accept_focus=False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(342)
        self.setStyleSheet(load_twilight_stylesheet())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 12)
        card = QFrame(self)
        card.setObjectName("PopupShellCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(18)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(2, 6, 23, 185))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        hdr = QLabel("🛡️ <b>업무 집중 보호</b><br><span style='color:#CBD5E1;font-size:11.5px;'>작업 방해 즉시 차단</span>", card)
        hdr.setStyleSheet("color: #F8FAFC; font-size: 13.5px; background: transparent;")
        lay.addWidget(hdr)

        self._rows: dict[str, _TogglePillButton] = {}
        specs = [
            ("work_safe", "🖱️ 마우스 통과", "Ctrl+Shift+W · 뒤쪽 창 바로 클릭", lambda: self.work_safe_toggled.emit(not self._state.work_safe_mode)),
            ("zen", "🧘 얌전 모드", "Ctrl+Shift+Z · 알림 보류·조용히 대기", lambda: self.zen_mode_toggled.emit(not self._state.zen_mode)),
            ("fullscreen", "🎬 전체화면 숨김", "발표·영상 시 0 FPS 자동 잠복", lambda: self.fullscreen_hide_toggled.emit(not self._state.auto_hide_fullscreen)),
            ("cursor", "🏃 커서 회피", "작업 커서가 다가오면 살짝 비켜줌", lambda: self.cursor_avoid_toggled.emit(not self._state.avoid_mouse_cursor)),
        ]
        for key, title, sub, handler in specs:
            slot = QFrame(card)
            slot.setProperty("surface", "slot")
            slot.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            slot.setMinimumHeight(54)
            rlay = QHBoxLayout(slot)
            rlay.setContentsMargins(10, 6, 10, 6)
            rlay.setSpacing(8)
            txt = QLabel(
                f"<b>{title}</b><br><span style='color:#CBD5E1;font-size:11.5px;'>{sub}</span>",
                slot,
            )
            txt.setStyleSheet("color: #F8FAFC; font-size: 12.5px; background: transparent;")
            rlay.addWidget(txt, 1)
            sw = _TogglePillButton(slot)
            sw.clicked.connect(handler)
            rlay.addWidget(sw)
            self._rows[key] = sw
            lay.addWidget(slot)

        foot = QLabel("※ 단축키 또는 상단 방패 토글로 즉시 제어", card)
        foot.setStyleSheet("color: #CBD5E1; font-size: 11.5px; background: transparent;")
        lay.addWidget(foot)
        self.hide()

    def sync_state(self, state: FocusShieldState) -> None:
        self._state = state
        self._rows["work_safe"].set_checked_visual(state.work_safe_mode)
        self._rows["zen"].set_checked_visual(state.zen_mode)
        self._rows["fullscreen"].set_checked_visual(state.auto_hide_fullscreen)
        self._rows["cursor"].set_checked_visual(state.avoid_mouse_cursor)

    def toggle_below(self, anchor_widget: QWidget) -> None:
        if self.isVisible():
            self.hide()
            return
        self.adjustSize()
        gpos = anchor_widget.mapToGlobal(QPoint(anchor_widget.width() - self.width() + 14, anchor_widget.height() + 4))
        screen = QGuiApplication.screenAt(gpos) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        x = max(avail.left() + 6, min(avail.right() - self.width() - 6, gpos.x()))
        y = max(avail.top() + 6, min(avail.bottom() - self.height() - 6, gpos.y()))
        self.move(x, y)
        self.show()
        self.raise_()


class UnifiedPopupShell(QWidget):
    """Base Twilight shell with translucent shadow frame, WA_StyledBackground root card & 36px unified header."""

    close_requested = pyqtSignal()
    work_safe_toggled = pyqtSignal(bool)
    zen_mode_toggled = pyqtSignal(bool)
    fullscreen_hide_toggled = pyqtSignal(bool)
    cursor_avoid_toggled = pyqtSignal(bool)

    def __init__(
        self,
        title: str = "",
        icon_text: str = "",
        *,
        show_currency: bool = True,
        show_shield: bool = False,
        accept_focus: bool = False,
        always_on_top: bool = True,
        font_family: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._font_family = font_family or getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard") or "Pretendard"
        self._accept_focus = bool(accept_focus)
        self._always_on_top = bool(always_on_top)
        self._wallet_bridge: Optional[WalletBridge] = None

        apply_non_intrusive_window_flags(self, always_on_top=self._always_on_top, accept_focus=self._accept_focus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(load_twilight_stylesheet(self._font_family))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 12)
        outer.setSpacing(0)

        self._shell_card = QFrame(self)
        self._shell_card.setObjectName("PopupShellCard")
        self._shell_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        shadow = QGraphicsDropShadowEffect(self._shell_card)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(2, 6, 23, 185))
        self._shell_card.setGraphicsEffect(shadow)
        outer.addWidget(self._shell_card)

        card_root = QVBoxLayout(self._shell_card)
        card_root.setContentsMargins(14, 12, 14, 14)
        card_root.setSpacing(10)

        # Unified 36px Top Header Bar
        self._header_bar = QFrame(self._shell_card)
        self._header_bar.setFixedHeight(36)
        self._header_bar.setStyleSheet("background: transparent; border: none;")
        hdr = QHBoxLayout(self._header_bar)
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(8)

        title_str = f"{icon_text} {title}".strip() if icon_text else title
        self._header_title_lbl = QLabel(title_str, self._header_bar)
        self._header_title_lbl.setObjectName("PopupTitleLabel")
        hdr.addWidget(self._header_title_lbl, 1)

        self._header_extra_layout = QHBoxLayout()
        self._header_extra_layout.setContentsMargins(0, 0, 0, 0)
        self._header_extra_layout.setSpacing(6)
        hdr.addLayout(self._header_extra_layout)

        self.currency_bar = CurrencyPillBar(self._header_bar)
        self.currency_bar.setVisible(show_currency)
        hdr.addWidget(self.currency_bar)

        self.shield_popover = FocusShieldPopover(None)
        self.shield_popover.work_safe_toggled.connect(self.work_safe_toggled.emit)
        self.shield_popover.zen_mode_toggled.connect(self.zen_mode_toggled.emit)
        self.shield_popover.fullscreen_hide_toggled.connect(self.fullscreen_hide_toggled.emit)
        self.shield_popover.cursor_avoid_toggled.connect(self.cursor_avoid_toggled.emit)

        self.shield_btn = QPushButton("🛡️ ▾", self._header_bar)
        self.shield_btn.setObjectName("HeaderShieldBtn")
        self.shield_btn.setFixedHeight(32)
        self.shield_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.shield_btn.setToolTip("업무 집중 보호 설정 (마우스 통과 · 얌전 모드 · 전체화면 숨김 · 커서 회피)")
        self.shield_btn.clicked.connect(lambda: self.shield_popover.toggle_below(self.shield_btn))
        self.shield_btn.setVisible(show_shield)
        hdr.addWidget(self.shield_btn)

        self._close_btn = QPushButton("✕", self._header_bar)
        self._close_btn.setObjectName("HeaderCloseBtn")
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.clicked.connect(self._on_shell_close_clicked)
        hdr.addWidget(self._close_btn)

        card_root.addWidget(self._header_bar)

        # Subclass body container (zero 1px flat lines; elevated cards stack here)
        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(10)
        card_root.addLayout(self.body_layout, 1)

    def set_shell_title(self, text: str) -> None:
        self._header_title_lbl.setText(text)

    def add_header_widget(self, w: QWidget) -> None:
        self._header_extra_layout.addWidget(w)

    def _on_shell_close_clicked(self) -> None:
        self.shield_popover.hide()
        self.hide()
        self.close_requested.emit()

    def hideEvent(self, event) -> None:
        if hasattr(self, "shield_popover"):
            self.shield_popover.hide()
        super().hideEvent(event)

    def attach_wallet_bridge(self, bridge: WalletBridge) -> None:
        if self._wallet_bridge is bridge:
            return
        if self._wallet_bridge is not None:
            try:
                self._wallet_bridge.wallet_changed.disconnect(self.currency_bar.update_wallet)
                self._wallet_bridge.shield_changed.disconnect(self._on_shield_state_synced)
            except Exception:
                pass
        self._wallet_bridge = bridge
        bridge.wallet_changed.connect(self.currency_bar.update_wallet)
        bridge.shield_changed.connect(self._on_shield_state_synced)
        self.currency_bar.update_wallet(bridge.snapshot())
        self._on_shield_state_synced(bridge.shield_snapshot())

    def _on_shield_state_synced(self, state: FocusShieldState) -> None:
        self.shield_popover.sync_state(state)
        any_on = bool(state.work_safe_mode or state.zen_mode)
        self.shield_btn.setProperty("shieldActive", "true" if any_on else "false")
        self.shield_btn.style().unpolish(self.shield_btn)
        self.shield_btn.style().polish(self.shield_btn)


class CircularProgressRing(QWidget):
    """80px gradient workday progress ring with bold percentage center and remaining-time caption."""

    def __init__(self, diameter: int = 84, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._diameter = max(68, int(diameter))
        self._ratio = 0.0
        self._center_text = "0%"
        self._sub_text = ""
        self.setFixedSize(self._diameter + 12, self._diameter + 24)

    def set_progress(self, ratio: float, center_text: Optional[str] = None, sub_text: str = "") -> None:
        self._ratio = max(0.0, min(1.0, float(ratio)))
        self._center_text = center_text if center_text is not None else f"{int(round(self._ratio * 100))}%"
        self._sub_text = str(sub_text or "")
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        d = float(self._diameter)
        x0 = (self.width() - d) * 0.5
        y0 = 4.0
        ring_rect = QRectF(x0 + 6.0, y0 + 6.0, d - 12.0, d - 12.0)

        # Base track
        p.setPen(QPen(QColor("#283548"), 8.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(ring_rect, 0, 360 * 16)

        # Gradient progress arc (starts at 12:00 clockwise)
        if self._ratio > 0.005:
            grad = QLinearGradient(ring_rect.left(), ring_rect.top(), ring_rect.right(), ring_rect.bottom())
            grad.setColorAt(0.0, QColor("#34D399"))
            grad.setColorAt(1.0, QColor("#38BDF8"))
            p.setPen(QPen(grad, 8.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            span = -int(round(360.0 * self._ratio * 16.0))
            p.drawArc(ring_rect, 90 * 16, span)

        # Center percentage
        f_main = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 14, QFont.Weight.ExtraBold)
        f_main.setPixelSize(19)
        p.setFont(f_main)
        p.setPen(QColor(TEXT_PRIMARY))
        p.drawText(ring_rect, Qt.AlignmentFlag.AlignCenter, self._center_text)

        # Subtitle below ring
        if self._sub_text:
            f_sub = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 10, QFont.Weight.DemiBold)
            f_sub.setPixelSize(11)
            p.setFont(f_sub)
            p.setPen(QColor(TEXT_SECONDARY))
            p.drawText(
                QRectF(0.0, y0 + d + 1.0, float(self.width()), 18.0),
                Qt.AlignmentFlag.AlignCenter,
                self._sub_text,
            )
        p.end()


class DualPityGaugeBar(QWidget):
    """Dual pity gauge (Rare /15 + Epic-Legendary /35) with progressive-disclosure '?' odds tooltip."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._pity = 0
        self._rare_cap = 15
        self._epic_cap = 35
        self._owned = 0
        self._total = 21
        self.setMinimumHeight(46)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        self._caption_lbl = QLabel("희귀 천장 0/15 · 전설 천장 0/35", self)
        self._caption_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 700; background: transparent;")
        top.addWidget(self._caption_lbl, 1)

        self._info_btn = QPushButton("?", self)
        self._info_btn.setFixedSize(22, 22)
        self._info_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._info_btn.setStyleSheet(
            "QPushButton { background: #283548; color: #CBD5E1; border: 1px solid #475569; "
            "border-radius: 11px; font-size: 12px; font-weight: 800; }"
            "QPushButton:hover { background: #38BDF8; color: #0F172A; border-color: #38BDF8; }"
        )
        self._info_btn.setToolTip(
            "🍀 극악 뽑기 확률 안내\n"
            "• 일반(Common ●): 76.5%\n"
            "• 희귀(Rare ◆): 18.0%\n"
            "• 영웅(Epic ★): 4.8%\n"
            "• 전설(Legendary ♛): 0.7%\n"
            "※ 15회 천장 희귀+ / 35회 천장 영웅+ 확정 · 중복 시 ✨별조각 환급"
        )
        top.addWidget(self._info_btn)
        lay.addLayout(top)

        self._bar_canvas = _DualPityCanvas(self)
        lay.addWidget(self._bar_canvas)

    def set_pity(self, pity_count: int, rare_cap: int = 15, epic_cap: int = 35, owned: int = 0, total: int = 21) -> None:
        self._pity = max(0, int(pity_count))
        self._rare_cap = max(1, int(rare_cap))
        self._epic_cap = max(1, int(epic_cap))
        self._owned = max(0, int(owned))
        self._total = max(1, int(total))
        rare_cur = min(self._rare_cap, self._pity)
        epic_cur = min(self._epic_cap, self._pity)
        self._caption_lbl.setText(
            f"희귀 천장 <span style='color:#38BDF8;'>{rare_cur}/{self._rare_cap}</span> · "
            f"전설 천장 <span style='color:#FBBF24;'>{epic_cur}/{self._epic_cap}</span> "
            f"<span style='color:#94A3B8;'>({self._owned}/{self._total}종)</span>"
        )
        self._bar_canvas.set_ratio(epic_cur / float(self._epic_cap))


class _DualPityCanvas(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ratio = 0.0
        self.setFixedHeight(16)

    def set_ratio(self, ratio: float) -> None:
        self._ratio = max(0.0, min(1.0, float(ratio)))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 2.0, float(self.width()) - 1.0, 12.0)
        p.setPen(QPen(QColor(255, 255, 255, 24), 1.0))
        p.setBrush(QColor("#0F172A"))
        p.drawRoundedRect(rect, 6.0, 6.0)

        fill_w = max(10.0, (rect.width() - 2.0) * self._ratio) if self._ratio > 0.0 else 0.0
        if fill_w > 0.0:
            f_rect = QRectF(rect.left() + 1.0, rect.top() + 1.0, fill_w, rect.height() - 2.0)
            grad = QLinearGradient(f_rect.left(), 0.0, rect.right(), 0.0)
            grad.setColorAt(0.0, QColor("#38BDF8"))
            grad.setColorAt(0.55, QColor("#A78BFA"))
            grad.setColorAt(1.0, QColor("#FBBF24"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(f_rect, 5.0, 5.0)
        p.end()


class RarityItemCard(QPushButton):
    """Double-coded rarity item card (2px border + symbol pill + 3D thumbnail + equipped/NEW badge).

    Subclasses QPushButton and preserves .icon() and .minimumHeight() >= 44 for full test compatibility.
    """

    def __init__(
        self,
        title: str,
        rarity: str = "Common",
        thumb: Optional[QPixmap] = None,
        fallback_emoji: str = "🎁",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__("", parent)
        self._item_title = title
        self._rarity = rarity if rarity in ("Common", "Rare", "Epic", "Legendary") else "Common"
        self._thumb: Optional[QPixmap] = thumb
        self._fallback_emoji = fallback_emoji
        self._equipped = False
        self._equipped_label = "착용중"
        self._is_new = False
        self._hovered = False

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(96)
        self.setMinimumWidth(92)
        self.setIconSize(QSize(44, 44))
        if thumb is not None and not thumb.isNull():
            self.setIcon(QIcon(thumb))
        self.setProperty("rarity", self._rarity)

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
        if title is not None:
            self._item_title = title
        if rarity is not None and rarity in ("Common", "Rare", "Epic", "Legendary"):
            self._rarity = rarity
            self.setProperty("rarity", self._rarity)
        if thumb is not None and not thumb.isNull():
            self._thumb = thumb
            self.setIcon(QIcon(thumb))
        self._equipped = bool(equipped)
        self._equipped_label = equipped_label
        self._is_new = bool(is_new)
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        tok = rarity_token(self._rarity)
        rc = QColor(tok["color"])
        w, h = float(self.width()), float(self.height())
        rect = QRectF(2.0, 2.0, w - 4.0, h - 4.0)

        # Legendary or equipped soft outer glow
        if self._rarity == "Legendary" or self._equipped:
            glow_c = QColor(rc)
            glow_c.setAlpha(75 if self._hovered else 48)
            p.setPen(QPen(glow_c, 4.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(-0.5, -0.5, 0.5, 0.5), 12.0, 12.0)

        # Level 2 card surface
        bg = QColor("#334155") if self._hovered else (QColor("#2E2A1E") if self._rarity == "Legendary" else QColor(SLOT_BG))
        if self._equipped:
            bg = QColor("#1E3A5F") if self._rarity != "Legendary" else QColor("#3B2F14")
        p.setBrush(bg)
        p.setPen(QPen(rc, 2.4 if (self._equipped or self._hovered) else 1.8))
        p.drawRoundedRect(rect, 11.0, 11.0)

        # 3D Thumbnail centered in upper area
        thumb_sz = 44.0
        tx = (w - thumb_sz) * 0.5
        ty = 11.0
        if self._thumb is not None and not self._thumb.isNull():
            scaled = self._thumb.scaled(
                int(thumb_sz),
                int(thumb_sz),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            p.drawPixmap(int(round((w - scaled.width()) * 0.5)), int(round(ty + (thumb_sz - scaled.height()) * 0.5)), scaled)
        else:
            ef = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 20)
            p.setFont(ef)
            p.setPen(QColor(TEXT_PRIMARY))
            p.drawText(QRectF(0, ty, w, thumb_sz), Qt.AlignmentFlag.AlignCenter, self._fallback_emoji)

        # Top-right equipped or NEW badge
        if self._equipped or self._is_new:
            badge_txt = self._equipped_label if self._equipped else "NEW"
            bf = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 9, QFont.Weight.ExtraBold)
            bf.setPixelSize(10)
            p.setFont(bf)
            bw = max(34.0, float(QFontMetrics(bf).horizontalAdvance(badge_txt)) + 10.0)
            brect = QRectF(w - bw - 6.0, 5.0, bw, 16.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#F59E0B") if self._equipped else QColor("#047857"))
            p.drawRoundedRect(brect, 7.0, 7.0)
            p.setPen(QColor("#1C1917") if self._equipped else QColor("#F8FAFC"))
            p.drawText(brect, Qt.AlignmentFlag.AlignCenter, badge_txt)

        # Item title (elided cleanly)
        tf = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 10, QFont.Weight.Bold)
        tf.setPixelSize(11)
        p.setFont(tf)
        p.setPen(QColor(TEXT_PRIMARY))
        elided = QFontMetrics(tf).elidedText(self._item_title, Qt.TextElideMode.ElideRight, int(w - 12))
        p.drawText(QRectF(6.0, 56.0, w - 12.0, 17.0), Qt.AlignmentFlag.AlignCenter, elided)

        # Rarity Double-Coded Pill (Label + Symbol)
        pill_txt = f"{tok['kr']} {tok['symbol']}"
        pf = QFont(getattr(_rt, "GAME_DISPLAY_FONT_FAMILY", "Pretendard"), 9, QFont.Weight.ExtraBold)
        pf.setPixelSize(10)
        p.setFont(pf)
        pw = min(w - 14.0, float(QFontMetrics(pf).horizontalAdvance(pill_txt)) + 14.0)
        prect = QRectF((w - pw) * 0.5, h - 22.0, pw, 16.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(tok["pill_bg"]))
        p.drawRoundedRect(prect, 8.0, 8.0)
        p.setPen(QColor(tok["pill_fg"]))
        p.drawText(prect, Qt.AlignmentFlag.AlignCenter, pill_txt)
        p.end()
