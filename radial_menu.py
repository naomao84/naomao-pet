#!/usr/bin/env python3
"""
Radial Floating Ring Menu & Contextual Sub-Panel for Ppong-ppong-i
==================================================================
Warm ivory & terracotta orbital ring menu anchored cleanly around the pet's
live screen center, consolidating chat, 3D RPG world, 30 solo-play hobbies,
special desktop actions, emotions, assistant utilities, settings, hide, and quit.
"""

from __future__ import annotations

import ctypes
import math
import sys
import time
from typing import Callable, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PyQt6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.theme_tokens import (
    CARD_BG,
    CLUSTER_FOCUS_VIOLET,
    CLUSTER_GROWTH_GOLD,
    CLUSTER_GROWTH_MINT,
    CLUSTER_INTERACT_SKY,
    PULSE_BADGE_RED,
    SHELL_BG,
    SLOT_BG,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)

# Cozy Tactile Twilight palette tokens (REF 01)
IVORY_BG = QColor(SHELL_BG)
IVORY_HOVER = QColor(SLOT_BG)
IVORY_BORDER = QColor(148, 163, 184, 72)
TERRACOTTA = QColor(CLUSTER_GROWTH_MINT)
TERRACOTTA_TOP = QColor("#059669")
TERRACOTTA_BOTTOM = QColor("#047857")
TERRACOTTA_HOVER = QColor("#10B981")
ESPRESSO = QColor(TEXT_PRIMARY)
MUTED_TAUPE = QColor(TEXT_SECONDARY)
WHITE = QColor(TEXT_PRIMARY)


def _draw_soft_shadow_circle(painter: QPainter, cx: float, cy: float, r: float) -> None:
    """Draws a multi-ring soft drop shadow without QGraphicsDropShadowEffect clipping."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    for dr, alpha in ((5.0, 12), (3.5, 20), (2.0, 28), (0.8, 38)):
        painter.setBrush(QColor(22, 14, 10, alpha))
        painter.drawEllipse(QPointF(cx, cy + 3.0), r + dr, r + dr)
    painter.restore()


def _draw_button_icon(painter: QPainter, key: str, cx: float, cy: float, color: QColor) -> None:
    """Renders crisp custom vector QPainterPath icons cleanly inside orbital circles."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if key == "chat":
        # Rounded speech bubble + tail
        path = QPainterPath()
        path.moveTo(cx - 8.5, cy - 6.5)
        path.quadTo(cx - 8.5, cy - 9.0, cx - 5.5, cy - 9.0)
        path.lineTo(cx + 5.5, cy - 9.0)
        path.quadTo(cx + 8.5, cy - 9.0, cx + 8.5, cy - 6.5)
        path.lineTo(cx + 8.5, cy + 2.5)
        path.quadTo(cx + 8.5, cy + 5.0, cx + 5.5, cy + 5.0)
        path.lineTo(cx - 1.5, cy + 5.0)
        path.lineTo(cx - 5.5, cy + 8.5)
        path.lineTo(cx - 4.5, cy + 5.0)
        path.lineTo(cx - 5.5, cy + 5.0)
        path.quadTo(cx - 8.5, cy + 5.0, cx - 8.5, cy + 2.5)
        path.closeSubpath()
        painter.drawPath(path)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        for dx in (-3.6, 0.0, 3.6):
            painter.drawEllipse(QPointF(cx + dx, cy - 2.0), 1.15, 1.15)

    elif key == "wardrobe":
        # Cozy leaf icon for Healing Sanctuary & Wardrobe (REF 01)
        leaf = QPainterPath()
        leaf.moveTo(cx - 7.0, cy + 6.5)
        leaf.cubicTo(cx - 8.5, cy - 3.5, cx + 1.5, cy - 9.0, cx + 8.0, cy - 7.5)
        leaf.cubicTo(cx + 8.5, cy + 1.5, cx + 1.0, cy + 8.0, cx - 7.0, cy + 6.5)
        painter.drawPath(leaf)
        painter.drawLine(QPointF(cx - 7.5, cy + 7.2), QPointF(cx + 4.5, cy - 3.5))

    elif key == "diorama":
        # Cozy sofa / workshop icon (REF 01)
        painter.drawRoundedRect(QRectF(cx - 7.5, cy - 4.5, 15.0, 6.5), 2.5, 2.5)
        painter.drawRoundedRect(QRectF(cx - 9.0, cy + 0.5, 18.0, 5.0), 2.0, 2.0)
        painter.drawLine(QPointF(cx - 6.5, cy + 5.5), QPointF(cx - 6.5, cy + 8.0))
        painter.drawLine(QPointF(cx + 6.5, cy + 5.5), QPointF(cx + 6.5, cy + 8.0))

    elif key == "cleaner":
        # Crisp broom sweep icon (REF 01)
        painter.drawLine(QPointF(cx + 5.5, cy - 8.2), QPointF(cx - 1.5, cy + 0.5))
        head = QPainterPath()
        head.moveTo(cx - 4.5, cy - 1.0)
        head.lineTo(cx + 2.5, cy + 3.2)
        head.lineTo(cx - 2.0, cy + 8.5)
        head.lineTo(cx - 8.2, cy + 4.8)
        head.closeSubpath()
        painter.drawPath(head)

    elif key == "ghost":
        # Friendly ghost silhouette (REF 01)
        g = QPainterPath()
        g.moveTo(cx - 6.5, cy + 7.2)
        g.lineTo(cx - 6.5, cy - 1.5)
        g.cubicTo(cx - 6.5, cy - 9.0, cx + 6.5, cy - 9.0, cx + 6.5, cy - 1.5)
        g.lineTo(cx + 6.5, cy + 7.2)
        g.lineTo(cx + 3.2, cy + 4.8)
        g.lineTo(cx, cy + 7.2)
        g.lineTo(cx - 3.2, cy + 4.8)
        g.closeSubpath()
        painter.drawPath(g)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx - 2.4, cy - 1.8), 1.25, 1.25)
        painter.drawEllipse(QPointF(cx + 2.4, cy - 1.8), 1.25, 1.25)

    elif key in ("zen", "focus"):
        # Calm lotus / meditation silhouette (REF 01)
        painter.drawEllipse(QPointF(cx, cy - 5.6), 2.4, 2.4)
        body = QPainterPath()
        body.moveTo(cx, cy - 2.2)
        body.lineTo(cx - 6.8, cy + 4.2)
        body.quadTo(cx, cy + 8.2, cx + 6.8, cy + 4.2)
        body.closeSubpath()
        painter.drawPath(body)

    elif key in ("world", "codex"):
        # Compass icon for codex & synergy sanctuary
        painter.drawEllipse(QPointF(cx, cy), 8.2, 8.2)
        needle = QPainterPath()
        needle.moveTo(cx, cy - 5.4)
        needle.lineTo(cx + 2.8, cy)
        needle.lineTo(cx, cy + 5.4)
        needle.lineTo(cx - 2.8, cy)
        needle.closeSubpath()
        painter.drawPath(needle)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), 1.3, 1.3)

    elif key == "play":
        # 4-point gleam sparkle + mini satellite star
        path = QPainterPath()
        pts = [
            (0, -8.5), (2.2, -2.2), (8.5, 0), (2.2, 2.2),
            (0, 8.5), (-2.2, 2.2), (-8.5, 0), (-2.2, -2.2),
        ]
        path.moveTo(cx + pts[0][0], cy + pts[0][1])
        for px, py in pts[1:]:
            path.lineTo(cx + px, cy + py)
        path.closeSubpath()
        painter.drawPath(path)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx + 6.8, cy - 6.5), 1.4, 1.4)

    elif key == "action":
        # Dynamic lightning bolt
        path = QPainterPath()
        path.moveTo(cx + 1.5, cy - 8.8)
        path.lineTo(cx - 5.8, cy + 0.6)
        path.lineTo(cx - 0.5, cy + 0.6)
        path.lineTo(cx - 2.0, cy + 8.8)
        path.lineTo(cx + 5.8, cy - 0.8)
        path.lineTo(cx + 0.5, cy - 0.8)
        path.closeSubpath()
        painter.drawPath(path)

    elif key == "emotion":
        # Clean symmetric heart
        path = QPainterPath()
        path.moveTo(cx, cy + 7.6)
        path.cubicTo(cx - 10.5, cy + 1.2, cx - 9.5, cy - 8.2, cx, cy - 2.8)
        path.cubicTo(cx + 9.5, cy - 8.2, cx + 10.5, cy + 1.2, cx, cy + 7.6)
        painter.drawPath(path)

    elif key == "assistant":
        # Sleek service bell / portfolio badge
        arc = QPainterPath()
        arc.moveTo(cx - 6.5, cy + 3.5)
        arc.lineTo(cx - 6.5, cy - 0.5)
        arc.quadTo(cx - 6.5, cy - 6.5, cx, cy - 6.5)
        arc.quadTo(cx + 6.5, cy - 6.5, cx + 6.5, cy - 0.5)
        arc.lineTo(cx + 6.5, cy + 3.5)
        painter.drawPath(arc)
        painter.drawLine(QPointF(cx - 8.5, cy + 3.5), QPointF(cx + 8.5, cy + 3.5))
        painter.drawLine(QPointF(cx, cy - 8.5), QPointF(cx, cy - 6.5))
        painter.drawArc(QRectF(cx - 2.2, cy + 3.5, 4.4, 4.0), 180 * 16, 180 * 16)

    elif key == "settings":
        # Radial sun-gear (inner ring + 8 crisp spokes)
        painter.drawEllipse(QPointF(cx, cy), 3.6, 3.6)
        for i in range(8):
            ang = math.radians(i * 45.0)
            painter.drawLine(
                QPointF(cx + math.cos(ang) * 5.6, cy + math.sin(ang) * 5.6),
                QPointF(cx + math.cos(ang) * 8.4, cy + math.sin(ang) * 8.4),
            )

    elif key == "hide":
        # Eye with diagonal hide slash
        eye = QPainterPath()
        eye.moveTo(cx - 8.5, cy)
        eye.quadTo(cx, cy - 6.5, cx + 8.5, cy)
        eye.quadTo(cx, cy + 6.5, cx - 8.5, cy)
        painter.drawPath(eye)
        painter.drawEllipse(QPointF(cx, cy), 2.4, 2.4)
        painter.drawLine(QPointF(cx - 7.5, cy + 6.5), QPointF(cx + 7.5, cy - 6.5))

    elif key == "quit":
        # Clean power symbol (open arc + top stem)
        painter.drawArc(QRectF(cx - 7.2, cy - 6.2, 14.4, 14.4), 128 * 16, 284 * 16)
        painter.drawLine(QPointF(cx, cy - 8.5), QPointF(cx, cy - 1.0))

    painter.restore()


PLAY_CATEGORIES: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "모험",
        [
            ("집 짓기", "build_house"),
            ("낚시", "fishing"),
            ("곤충 채집", "hunting"),
            ("탐험", "explorer"),
            ("캠핑", "camping"),
            ("건배", "drinking"),
        ],
    ),
    (
        "취미",
        [
            ("요리", "cooking"),
            ("정원 가꾸기", "gardening"),
            ("기타 연주", "music_guitar"),
            ("그림 그리기", "painting"),
            ("독서", "reading"),
            ("눈사람", "snowman"),
        ],
    ),
    (
        "직업",
        [
            ("마법사", "wizard"),
            ("우주비행사", "astronaut"),
            ("게이머", "gamer"),
            ("닌자", "ninja"),
            ("탐정", "detective"),
            ("바리스타", "barista"),
        ],
    ),
    (
        "스포츠",
        [
            ("헬스", "fitness"),
            ("비눗방울", "bubbles"),
            ("스케이트", "skateboard"),
            ("연날리기", "kite"),
            ("망원경", "telescope"),
            ("보물찾기", "treasure"),
        ],
    ),
    (
        "힐링",
        [
            ("피크닉", "picnic"),
            ("낮잠", "sleeping"),
            ("타임머신", "timemachine"),
            ("서핑", "surfing"),
            ("종이비행기", "paper_plane"),
            ("파티 DJ", "party_dj"),
        ],
    ),
]


class RadialSubPanel(QWidget):
    """Warm ivory contextual sub-panel docked neatly beside the radial menu."""

    SHADOW_PAD = 8

    def __init__(self, ring: "RadialFloatingMenu") -> None:
        super().__init__(None)
        self._ring = ring
        self._pet = ring._pet
        self._font_family = "Pretendard"
        self._active_key: str = ""
        self._play_tab_idx: int = 0
        self._social_tab_idx: int = 0
        self._show_advanced_tools: bool = False
        self._content_layout: Optional[QVBoxLayout] = None

        self._apply_window_flags(getattr(self._pet, "_always_on_top", True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(self.SHADOW_PAD + 14, self.SHADOW_PAD + 12, self.SHADOW_PAD + 14, self.SHADOW_PAD + 14)
        outer.setSpacing(10)
        self._outer = outer

        # Header row
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self._title_lbl = QLabel("", self)
        self._title_lbl.setFont(QFont(self._font_family, 12, QFont.Weight.Bold))
        self._title_lbl.setStyleSheet(f"color: #F8FAFC; font-family: '{self._font_family}', 'Malgun Gothic'; font-size: 15px; font-weight: 800; background: transparent;")

        self._close_btn = QPushButton("✕", self)
        self._close_btn.setFixedSize(28, 28)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setStyleSheet(
            f"QPushButton {{ background: #283548; color: #CBD5E1; border: 1px solid rgba(255,255,255,0.12); "
            f"border-radius: 14px; font-family: '{self._font_family}', 'Malgun Gothic'; font-size: 12px; font-weight: 700; }}"
            f"QPushButton:hover {{ background: #EF4444; color: #F8FAFC; border-color: #F87171; }}"
        )
        self._close_btn.clicked.connect(self.hide_panel)

        header.addWidget(self._title_lbl)
        header.addStretch(1)
        header.addWidget(self._close_btn)
        outer.addLayout(header)

        self._body_container = QWidget(self)
        self._body_container.setStyleSheet("background: transparent;")
        self._body_layout = QVBoxLayout(self._body_container)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(8)
        outer.addWidget(self._body_container)

        self.hide()

    def _apply_window_flags(self, always_on_top: bool) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowFlags(flags)

    def sync_always_on_top(self, enabled: bool) -> None:
        was_vis = self.isVisible()
        self._apply_window_flags(enabled)
        if was_vis:
            self.show()

    def hide_panel(self) -> None:
        self._active_key = ""
        self.hide()

    def set_font_family(self, family: str) -> None:
        self._font_family = family or "Pretendard"

    def _clear_body(self) -> None:
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
            sub_l = item.layout()
            if sub_l is not None:
                self._clear_sub_layout(sub_l)

    def _clear_sub_layout(self, lay) -> None:
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
            sub_l = item.layout()
            if sub_l is not None:
                self._clear_sub_layout(sub_l)

    def _pill_style(self, active: bool = False, featured: bool = False, pad: str = "8px 10px", font_px: int = 13) -> str:
        eff_px = max(12, int(font_px))
        ff = f"'{self._font_family}', 'Malgun Gothic', sans-serif"
        if featured:
            return (
                f"QPushButton {{ background: #047857; color: #F8FAFC; border: 1px solid #34D399; border-bottom: 3px solid #022C22; "
                f"border-radius: 10px; padding: {pad}; font-family: {ff}; font-size: {eff_px}px; font-weight: 800; }}"
                f"QPushButton:hover {{ background: #059669; }}"
            )
        if active:
            return (
                f"QPushButton {{ background: #1E3A5F; color: #F8FAFC; border: 1.5px solid #38BDF8; border-bottom: 3px solid #0C4A6E; "
                f"border-radius: 10px; padding: {pad}; font-family: {ff}; font-size: {eff_px}px; font-weight: 800; }}"
                f"QPushButton:hover {{ background: #264873; }}"
            )
        return (
            f"QPushButton {{ background: #283548; color: #F8FAFC; border: 1px solid rgba(255,255,255,0.10); border-bottom: 3px solid #0B1220; "
            f"border-radius: 10px; padding: {pad}; font-family: {ff}; font-size: {eff_px}px; font-weight: 700; }}"
            f"QPushButton:hover {{ background: #334155; border-color: #38BDF8; }}"
        )

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text, self._body_container)
        lbl.setStyleSheet(
            f"color: #CBD5E1; font-family: '{self._font_family}', 'Malgun Gothic'; "
            f"font-size: 12px; font-weight: 700; padding-top: 2px; background: transparent;"
        )
        return lbl

    def _make_btn(
        self,
        label: str,
        cb: Callable[[], None],
        active: bool = False,
        featured: bool = False,
        close_after: bool = True,
        font_px: int = 13,
        pad: str = "8px 10px",
    ) -> QPushButton:
        btn = QPushButton(label, self._body_container)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setMinimumHeight(34)
        btn.setStyleSheet(self._pill_style(active=active, featured=featured, pad=pad, font_px=font_px))

        def _on_click() -> None:
            if close_after:
                self._ring.close_all()
            cb()

        btn.clicked.connect(_on_click)
        return btn

    def open_for(self, key: str, btn_global_center: QPoint) -> None:
        self._active_key = key
        self._rebuild_contents()
        self.adjustSize()
        self._position_beside_ring(btn_global_center)
        self.show()
        self.raise_()

    def refresh_if_open(self) -> None:
        if not self.isVisible() or not self._active_key:
            return
        self._rebuild_contents()
        self.adjustSize()

    def _position_beside_ring(self, btn_global_center: QPoint) -> None:
        ring_rect = self._ring.frameGeometry()
        screen = QGuiApplication.screenAt(ring_rect.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()
        w = max(250, self.width())
        h = max(120, self.height())
        gap = 10

        if ring_rect.right() + gap + w <= avail.right() - 8:
            x = ring_rect.right() + gap
        elif ring_rect.left() - gap - w >= avail.left() + 8:
            x = ring_rect.left() - gap - w
        else:
            x = max(avail.left() + 8, min(avail.right() - w - 8, avail.right() - w - 8))

        y = btn_global_center.y() - h // 2
        y = max(avail.top() + 8, min(avail.bottom() - h - 8, y))
        self.move(x, y)

    def _rebuild_contents(self) -> None:
        self._clear_body()
        key = self._active_key
        pet = self._pet

        if key in ("diorama", "world"):
            self._title_lbl.setText("디오라마 꾸미기")
            self.setFixedWidth(284)
            self._body_layout.addWidget(
                self._make_btn("🛋️ 3D 디오라마 공방", pet.open_diorama_popup, featured=True, font_px=13)
            )
            grid = QGridLayout()
            grid.setSpacing(6)
            quick_items: list[tuple[str, str, Callable[[], None]]] = [
                ("🌿 힐링 쉼터 · 옷장", "모자·소품 꾸미기와 뽑기 쉼터를 열어요.", pet.toggle_rpg_hub),
                ("🧭 30초 탐험 파견", "30초 탐험을 보내 재화를 모아요.", pet.open_expedition_popup),
                ("✨ 돌발 이벤트", "10초 선택형 오피스·판타지 이벤트를 바로 열어요.", pet.trigger_micro_event_now),
                ("⛏️ 보물찾기", "바탕화면 바닥을 살살 파서 보물을 찾아요.", pet.start_idle_dig),
                ("🪟 창문 휴식", "열린 창 상단 테두리에 올라가 얌전히 쉬어요.", lambda: pet.start_window_perch(manual=True)),
                ("💬 대화하기", "펫과 대화 창을 열어요.", pet.on_pet_activated),
            ]
            for idx, (lbl, tip, fn) in enumerate(quick_items):
                r, c = divmod(idx, 2)
                b = self._make_btn(lbl, fn, font_px=12, pad="7px 8px")
                b.setToolTip(tip)
                grid.addWidget(b, r, c)
            self._body_layout.addLayout(grid)

        elif key == "play":
            self._title_lbl.setText("놀이 · 30종")
            self.setFixedWidth(308)
            tab_row = QHBoxLayout()
            tab_row.setSpacing(5)
            for idx, (cat_name, _acts) in enumerate(PLAY_CATEGORIES):
                is_cur = idx == self._play_tab_idx

                def _switch(i=idx) -> None:
                    self._play_tab_idx = i
                    self._rebuild_contents()
                    self.adjustSize()
                    avail = (QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()).availableGeometry()
                    y = max(avail.top() + 8, min(avail.bottom() - self.height() - 8, self.y()))
                    self.move(self.x(), y)

                tab_btn = self._make_btn(
                    cat_name,
                    _switch,
                    active=is_cur,
                    close_after=False,
                    font_px=12,
                    pad="6px 6px",
                )
                tab_btn.setMinimumHeight(30)
                tab_row.addWidget(tab_btn)
            self._body_layout.addLayout(tab_row)

            _cat_name, activities = PLAY_CATEGORIES[self._play_tab_idx]
            grid = QGridLayout()
            grid.setSpacing(7)
            for idx, (lbl, act_key) in enumerate(activities):
                r, c = divmod(idx, 2)
                grid.addWidget(
                    self._make_btn(lbl, lambda k=act_key: pet.play_solo_action(k)),
                    r,
                    c,
                )
            self._body_layout.addLayout(grid)

        elif key == "action":
            self._title_lbl.setText("특수 액션")
            self.setFixedWidth(284)
            grid = QGridLayout()
            grid.setSpacing(7)
            specs: list[tuple[str, Callable[[], None]]] = [
                ("거미줄 스윙", pet.start_spider_swing),
                ("숨바꼭질", pet.start_hide_and_seek),
                ("화면 훔치기", pet.start_screen_content_heist),
                ("폴더 들고 도망", pet.start_folder_heist_prank),
                ("마우스 훔치기", pet.start_cursor_steal_prank),
                ("불꽃 축제", lambda: pet.start_magic_doodle("fireworks")),
                ("무지개 낙서", lambda: pet.start_magic_doodle()),
                ("슈퍼맨 비행", lambda: pet.start_superman_fly()),
                ("술래잡기", lambda: pet.start_mouse_evasion(mode="velocity", manual=True)),
                ("자유 산책", lambda: pet.start_omnidirectional_roam(mode="walk", manual=True)),
            ]
            for idx, (lbl, fn) in enumerate(specs):
                r, c = divmod(idx, 2)
                if idx == len(specs) - 1 and len(specs) % 2 == 1:
                    grid.addWidget(self._make_btn(lbl, fn), r, 0, 1, 2)
                else:
                    grid.addWidget(self._make_btn(lbl, fn), r, c)
            self._body_layout.addLayout(grid)

            coord = getattr(pet, "coordinator", None)
            if coord is not None:
                self._body_layout.addWidget(self._section_label("친구와 교감 (뽕뽕이 & 트리)"))
                p_grid = QGridLayout()
                p_grid.setSpacing(6)
                partner_specs: list[tuple[str, Callable[[], None]]] = [
                    ("⚽ 축구 시합", lambda: coord.start_sports_match("soccer")),
                    ("🏀 농구 대결", lambda: coord.start_sports_match("basketball")),
                    ("🏸 배드민턴", lambda: coord.start_sports_match("badminton")),
                    ("🎾 테니스·배구", lambda: coord.start_sports_match(None)),
                    ("🏕️ 둘이 캠핑", lambda: coord.start_coop_hobby("camping")),
                    ("🏠 함께 집짓기", lambda: coord.start_coop_hobby("build_house")),
                    ("🎣 나란히 낚시", lambda: coord.start_coop_hobby("fishing")),
                    ("🍳 듀오 요리·합주", lambda: coord.start_coop_hobby(None)),
                    ("달리기 시합", coord.start_running_race),
                    ("서로 술래잡기", coord.start_mutual_tag),
                    ("1:1 박치기 대결", coord.start_friendly_duel),
                    ("까꿍 놀래키기", coord.start_peekaboo_prank),
                    ("폴더 패스놀이", coord.start_folder_pass_game),
                    ("낮잠 깨우기", coord.start_wake_up_poke),
                    ("꽁냥 수다타임", coord.start_chatter_banter),
                    ("둘이 인사", coord.greet_each_other),
                    ("함께 춤추기", coord.duet_dance),
                    ("간식 파티", coord.share_snack),
                ]
                for idx, (lbl, fn) in enumerate(partner_specs):
                    r, c = divmod(idx, 2)
                    p_grid.addWidget(self._make_btn(lbl, fn, font_px=13, pad="6px 8px"), r, c)
                self._body_layout.addLayout(p_grid)
                partner_win = coord.get_partner(pet)
                if partner_win is not None:
                    p_name = getattr(partner_win, "char_display_name", "친구")
                    p_vis = partner_win.isVisible()
                    vis_lbl = f"{p_name} 숨기기" if p_vis else f"{p_name} 부르기"
                    self._body_layout.addWidget(
                        self._make_btn(
                            vis_lbl,
                            lambda p=pet: coord.toggle_partner_visibility(p),
                            active=p_vis,
                            font_px=13,
                            pad="6px 8px",
                        )
                    )

        elif key == "emotion":
            self._title_lbl.setText("교감 · 감정 · 액션")
            self.setFixedWidth(296)
            tab_row = QHBoxLayout()
            tab_row.setSpacing(6)
            for idx, tlbl in enumerate(("🍬 간식 · 감정", "⚡ 특수 액션 · 친구")):
                def _switch_soc(i=idx) -> None:
                    self._social_tab_idx = i
                    self._rebuild_contents()
                    self.adjustSize()
                    avail = (QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()).availableGeometry()
                    y = max(avail.top() + 8, min(avail.bottom() - self.height() - 8, self.y()))
                    self.move(self.x(), y)

                tb = self._make_btn(tlbl, _switch_soc, active=(idx == self._social_tab_idx), close_after=False, font_px=12, pad="6px 8px")
                tb.setMinimumHeight(30)
                tab_row.addWidget(tb)
            self._body_layout.addLayout(tab_row)

            if self._social_tab_idx == 1:
                grid = QGridLayout()
                grid.setSpacing(6)
                specs: list[tuple[str, Callable[[], None]]] = [
                    ("거미줄 스윙", pet.start_spider_swing),
                    ("숨바꼭질", pet.start_hide_and_seek),
                    ("화면 훔치기", pet.start_screen_content_heist),
                    ("폴더 도망", pet.start_folder_heist_prank),
                    ("불꽃 축제", lambda: pet.start_magic_doodle("fireworks")),
                    ("슈퍼맨 비행", lambda: pet.start_superman_fly()),
                ]
                for idx, (lbl, fn) in enumerate(specs):
                    r, c = divmod(idx, 2)
                    grid.addWidget(self._make_btn(lbl, fn, font_px=12, pad="6px 8px"), r, c)
                self._body_layout.addLayout(grid)
                coord = getattr(pet, "coordinator", None)
                if coord is not None:
                    self._body_layout.addWidget(self._section_label("친구와 교감"))
                    p_grid = QGridLayout()
                    p_grid.setSpacing(6)
                    for idx, (lbl, fn) in enumerate([
                        ("⚽ 스포츠 대결", lambda: coord.start_sports_match(None)),
                        ("🏕️ 듀오 취미", lambda: coord.start_coop_hobby(None)),
                        ("달리기 시합", coord.start_running_race),
                        ("함께 춤추기", coord.duet_dance),
                        ("간식 파티", coord.share_snack),
                        ("둘이 인사", coord.greet_each_other),
                    ]):
                        r, c = divmod(idx, 2)
                        p_grid.addWidget(self._make_btn(lbl, fn, font_px=12, pad="6px 8px"), r, c)
                    self._body_layout.addLayout(p_grid)
                    partner_win = coord.get_partner(pet)
                    if partner_win is not None:
                        p_name = getattr(partner_win, "char_display_name", "친구")
                        p_vis = partner_win.isVisible()
                        self._body_layout.addWidget(
                            self._make_btn(
                                f"{p_name} 숨기기" if p_vis else f"{p_name} 부르기",
                                lambda p=pet: coord.toggle_partner_visibility(p),
                                active=p_vis,
                                font_px=12,
                                pad="6px 8px",
                            )
                        )
                return

            self._body_layout.addWidget(
                self._make_btn("랜덤 간식 던져주기 🎁", lambda: pet.feed_snack(drop_on_desktop=True), featured=True, font_px=13)
            )
            self._body_layout.addWidget(self._section_label("맛있는 음식 & 간식 주기"))
            snack_grid = QGridLayout()
            snack_grid.setSpacing(5)
            snack_items = [
                ("🍬 솜사탕", "cotton_candy"),
                ("🍪 별쿠키", "star_cookie"),
                ("🍓 케이크", "strawberry_cake"),
                ("🍗 치킨도시락", "chicken_bento"),
                ("🍕 치즈피자", "cheese_pizza"),
                ("🧋 버블티", "bubble_tea"),
            ]
            for s_idx, (s_lbl, s_key) in enumerate(snack_items):
                sr, sc = divmod(s_idx, 2)
                snack_grid.addWidget(
                    self._make_btn(s_lbl, lambda k=s_key: pet.feed_snack(k, drop_on_desktop=True), font_px=12, pad="5px 6px"),
                    sr,
                    sc,
                )
            self._body_layout.addLayout(snack_grid)
            self._body_layout.addWidget(self._section_label("감정 표현"))
            grid = QGridLayout()
            grid.setSpacing(6)
            emotions = [
                ("행복", "happy"),
                ("신남", "excited"),
                ("호기심", "curious"),
                ("졸림", "sleepy"),
                ("수줍음", "shy"),
                ("놀람", "surprised"),
                ("뾰로통", "pouty"),
                ("사랑", "loving"),
                ("슬픔", "sad"),
                ("뿌듯", "proud"),
            ]
            for idx, (lbl, em_key) in enumerate(emotions):
                r, c = divmod(idx, 2)
                grid.addWidget(
                    self._make_btn(lbl, lambda k=em_key: pet.trigger_emotion(k), font_px=13, pad="6px 8px"),
                    r,
                    c,
                )
            self._body_layout.addLayout(grid)

            self._body_layout.addWidget(self._section_label("기본 모션"))
            m_row = QHBoxLayout()
            m_row.setSpacing(6)

            def _play_basic_motion(act: str, dur: int) -> None:
                if pet._is_blocked_by_arena_or_hidden():
                    return
                coord_m = getattr(pet, "coordinator", None)
                if coord_m is not None and coord_m.is_minigame_active():
                    coord_m._stop_minigame()
                pet.cancel_all_active_actions()
                pet._decision_timer.stop()
                pet._set_3d_facing(0)
                pet.trigger_3d_action(act, duration_ms=dur)
                pet._schedule_next_decision(2600, 4200)

            for lbl, act_name, dur_ms in (
                ("인사", "Wave", 0),
                ("점프", "Jump", 0),
                ("댄스", "Dance", 3200),
                ("앉기", "Sit", 0),
            ):
                b = self._make_btn(
                    lbl,
                    lambda a=act_name, d=dur_ms: _play_basic_motion(a, d),
                    font_px=12,
                    pad="6px 6px",
                )
                b.setMinimumHeight(30)
                m_row.addWidget(b)
            self._body_layout.addLayout(m_row)

        elif key in ("focus", "assistant"):
            self._title_lbl.setText("집중 세션")
            self.setFixedWidth(266)
            grid = QGridLayout()
            grid.setSpacing(7)
            grid.addWidget(self._make_btn("메일함", pet.toggle_outlook_hud), 0, 0)
            grid.addWidget(self._make_btn("새 메일 확인", pet.check_mail_now), 0, 1)
            grid.addWidget(self._make_btn("알람", pet.open_alarm_manager), 1, 0)
            grid.addWidget(self._make_btn("대화하기", getattr(pet, "on_pet_activated", lambda: None)), 1, 1)
            self._body_layout.addLayout(grid)

            work_safe = bool(getattr(pet.rpg_state, "work_safe_mode", False))
            ws_lbl = "클릭 관통 모드 · 켜짐" if work_safe else "클릭 관통 모드 · 꺼짐"

            def _toggle_work_safe(cur=work_safe) -> None:
                pet.set_work_safe_mode(not cur, show_bubble=True)
                if cur:
                    self._rebuild_contents()

            self._body_layout.addWidget(
                self._make_btn(
                    ws_lbl,
                    _toggle_work_safe,
                    active=work_safe,
                    close_after=not work_safe,
                )
            )
            rpg_state = getattr(pet, "rpg_state", None)
            zen_on = bool(
                getattr(rpg_state, "zen_mode", getattr(pet._prefs, "zen_mode", False))
                if rpg_state is not None
                else getattr(pet._prefs, "zen_mode", False)
            )
            zen_lbl = "집중(Zen) 모드 · 켜짐" if zen_on else "집중(Zen) 모드 · 꺼짐"

            def _toggle_zen(cur=zen_on) -> None:
                pet.set_zen_mode(not cur, show_bubble=True)
                self._rebuild_contents()
                self._ring.update()

            self._body_layout.addWidget(
                self._make_btn(
                    zen_lbl,
                    _toggle_zen,
                    active=zen_on,
                    close_after=False,
                )
            )
            ghost_on = bool(getattr(getattr(pet, "coordinator", None), "ghost_mode_active", False))
            gh_lbl = "유령 모드(투명 25%) · 켜짐" if ghost_on else "유령 모드(투명 25%) · 꺼짐"
            self._body_layout.addWidget(
                self._make_btn(
                    gh_lbl,
                    lambda cur=ghost_on: pet.set_ghost_mode(not cur),
                    active=ghost_on,
                    close_after=True,
                )
            )

            coord = getattr(pet, "coordinator", None)
            cairn_mgr = getattr(coord, "cairn_manager", None) if coord is not None else None
            if cairn_mgr is not None:
                st = cairn_mgr.state
                self._body_layout.addWidget(
                    self._section_label(
                        f"출근~퇴근 돌탑 ({st.completed_layers}/{st.target_layers}층 · {st.current_layer_stones}/{st.stones_per_layer}돌)"
                    )
                )
                cairn_on = bool(cairn_mgr.enabled)
                c_lbl = "돌탑 쌓기 · 켜짐" if cairn_on else "돌탑 쌓기 · 꺼짐"

                def _toggle_cairn(cur=cairn_on, mgr=cairn_mgr) -> None:
                    nxt = not cur
                    for w in (mgr.ppong_win, mgr.tree_win):
                        w._prefs.enable_workday_cairn = nxt
                        w._prefs.save(w.char_id)
                    mgr.set_enabled(nxt)
                    self._rebuild_contents()

                self._body_layout.addWidget(
                    self._make_btn(
                        c_lbl,
                        _toggle_cairn,
                        active=cairn_on,
                        close_after=False,
                        font_px=12,
                        pad="6px 8px",
                    )
                )
                c_row = QHBoxLayout()
                c_row.setSpacing(6)
                c_row.addWidget(
                    self._make_btn(
                        "돌 1개 캐오기",
                        lambda m=cairn_mgr, p=pet: m.dispatch_stone_trip(p, manual=True),
                        font_px=12,
                        pad="6px 6px",
                    )
                )
                def _reset_cairn(m=cairn_mgr, p=pet) -> None:
                    m.reset_cairn(p)
                    self._rebuild_contents()

                c_row.addWidget(
                    self._make_btn(
                        "돌탑 초기화",
                        _reset_cairn,
                        close_after=False,
                        font_px=12,
                        pad="6px 6px",
                    )
                )
                self._body_layout.addLayout(c_row)

        elif key == "settings":
            self._title_lbl.setText("환경 설정")
            self.setFixedWidth(318)

            # 1. Size segmented row
            self._body_layout.addWidget(self._section_label("캐릭터 크기"))
            size_row = QHBoxLayout()
            size_row.setSpacing(5)
            cur_scale = round(float(getattr(pet, "_scale_factor", 0.20)), 2)
            scales = [0.10, 0.20, 0.30, 0.50, 0.80, 1.00]
            closest = min(scales, key=lambda v: abs(v - cur_scale))
            for s in scales:
                def _set_size(val=s) -> None:
                    pet.set_scale_factor(val)
                    self._rebuild_contents()
                    self._ring.reposition_around_pet()

                b = self._make_btn(
                    f"{int(round(s * 100))}%",
                    _set_size,
                    active=(abs(s - closest) < 0.01),
                    close_after=False,
                    font_px=12,
                    pad="6px 4px",
                )
                b.setMinimumHeight(30)
                size_row.addWidget(b)
            self._body_layout.addLayout(size_row)

            # 2. Autonomous action frequency
            self._body_layout.addWidget(self._section_label("자율 액션 빈도"))
            freq_row = QHBoxLayout()
            freq_row.setSpacing(6)
            cur_freq = getattr(pet._prefs, "action_frequency", "normal")
            for f_lbl, f_key in (("자주", "frequent"), ("보통", "normal"), ("가끔", "rare"), ("끄기", "off")):
                def _set_freq(k=f_key) -> None:
                    pet.set_action_frequency(k)
                    self._rebuild_contents()

                b = self._make_btn(
                    f_lbl,
                    _set_freq,
                    active=(cur_freq == f_key),
                    close_after=False,
                    font_px=12,
                    pad="6px 6px",
                )
                b.setMinimumHeight(30)
                freq_row.addWidget(b)
            self._body_layout.addLayout(freq_row)

            # 3. Display & physics toggles
            self._body_layout.addWidget(self._section_label("표시 및 동작"))
            env_grid = QGridLayout()
            env_grid.setSpacing(6)
            env_toggles: list[tuple[str, bool, Callable[[bool], None]]] = [
                ("항상 위", bool(getattr(pet, "_always_on_top", True)), pet.set_always_on_top),
                ("풀밭·발자국", bool(getattr(pet, "_meadow_trail_enabled", True)), pet.set_meadow_trail_enabled),
                ("작업표시줄 중력", bool(getattr(pet, "_taskbar_gravity_enabled", True)), pet._set_taskbar_gravity_enabled),
                ("간헐 시선", bool(getattr(pet, "_intermittent_gaze_enabled", True)), pet.set_intermittent_gaze_enabled),
                ("윈도우 자동 시작", bool(getattr(pet._prefs, "auto_start_windows", True)), pet.set_auto_start_windows),
            ]
            for idx, (lbl, is_on, setter) in enumerate(env_toggles):
                def _toggle(cur=is_on, fn=setter) -> None:
                    fn(not cur)
                    self._rebuild_contents()

                r, c = divmod(idx, 2)
                b = self._make_btn(lbl, _toggle, active=is_on, close_after=False, font_px=12, pad="6px 8px")
                b.setMinimumHeight(30)
                if idx == len(env_toggles) - 1 and len(env_toggles) % 2 == 1:
                    env_grid.addWidget(b, r, 0, 1, 2)
                else:
                    env_grid.addWidget(b, r, c)
            self._body_layout.addLayout(env_grid)

            # 4. Autonomous special action allow-list
            self._body_layout.addWidget(self._section_label("자율 액션 허용"))
            feat_grid = QGridLayout()
            feat_grid.setSpacing(6)
            feat_items = [
                ("거미줄", "enable_spider"),
                ("숨바꼭질", "enable_peek"),
                ("화면훔치기", "enable_heist"),
                ("불꽃·낙서", "enable_doodle"),
                ("비행", "enable_superman"),
            ]
            for idx, (lbl, attr) in enumerate(feat_items):
                cur_on = bool(getattr(pet._prefs, attr, True))

                def _toggle_feat(a=attr, val=cur_on) -> None:
                    pet.toggle_action_feature(a, not val)
                    self._rebuild_contents()

                r, c = divmod(idx, 3)
                b = self._make_btn(lbl, _toggle_feat, active=cur_on, close_after=False, font_px=12, pad="5px 6px")
                b.setMinimumHeight(28)
                feat_grid.addWidget(b, r, c)
            self._body_layout.addLayout(feat_grid)

            # 5. REQ-06.2: Advanced Tools (PC Cleanup & Debug tools isolated strictly under 설정 > 고급 도구)
            adv_arrow = "▾" if self._show_advanced_tools else "▸"

            def _toggle_adv() -> None:
                self._show_advanced_tools = not self._show_advanced_tools
                self._rebuild_contents()
                self.adjustSize()

            self._body_layout.addWidget(
                self._make_btn(
                    f"🔧 고급 도구 {adv_arrow}",
                    _toggle_adv,
                    active=self._show_advanced_tools,
                    close_after=False,
                    font_px=12,
                    pad="6px 8px",
                )
            )
            if self._show_advanced_tools:
                adv_grid = QGridLayout()
                adv_grid.setSpacing(6)
                adv_grid.addWidget(
                    self._make_btn("🧹 PC 정리", lambda: pet.run_pc_cleanup(show_bubble=True), close_after=True, font_px=12, pad="6px 6px"),
                    0,
                    0,
                )
                auto_clean_on = bool(getattr(pet._prefs, "enable_pc_clean", True))

                def _toggle_auto_clean(cur=auto_clean_on) -> None:
                    pet.toggle_action_feature("enable_pc_clean", not cur)
                    self._rebuild_contents()

                adv_grid.addWidget(
                    self._make_btn("PC 자동정리", _toggle_auto_clean, active=auto_clean_on, close_after=False, font_px=12, pad="6px 6px"),
                    0,
                    1,
                )
                adv_grid.addWidget(
                    self._make_btn("AI 설정", pet._open_llm_settings, close_after=True, font_px=12, pad="6px 6px"),
                    1,
                    0,
                )
                adv_grid.addWidget(
                    self._make_btn("위치 복귀", pet._place_on_taskbar, close_after=True, font_px=12, pad="6px 6px"),
                    1,
                    1,
                )
                adv_grid.addWidget(
                    self._make_btn("3D 새로고침", pet.web_view.reload, close_after=True, font_px=12, pad="6px 6px"),
                    2,
                    0,
                    1,
                    2,
                )
                self._body_layout.addLayout(adv_grid)

            app_row = QHBoxLayout()
            app_row.setSpacing(6)
            app_row.addWidget(self._make_btn("트레이로 숨기기", pet.hide_to_tray, close_after=True, font_px=12, pad="6px 8px"))
            app_row.addWidget(
                self._make_btn(
                    "앱 끝내기",
                    lambda: QApplication.instance().quit() if QApplication.instance() is not None else None,
                    close_after=True,
                    font_px=12,
                    pad="6px 8px",
                )
            )
            self._body_layout.addLayout(app_row)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._ring.close_all()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pad = self.SHADOW_PAD
        card_rect = QRectF(pad, pad, self.width() - 2 * pad, self.height() - 2 * pad)

        # Soft multi-ring rounded shadow
        painter.setPen(Qt.PenStyle.NoPen)
        for expand, alpha in ((5.0, 12), (3.5, 18), (2.0, 26), (1.0, 34)):
            painter.setBrush(QColor(22, 14, 10, alpha))
            painter.drawRoundedRect(card_rect.adjusted(-expand, -expand + 2.5, expand, expand + 2.5), 18.0 + expand, 18.0 + expand)

        painter.setBrush(IVORY_BG)
        painter.setPen(QPen(IVORY_BORDER, 1.5))
        painter.drawRoundedRect(card_rect, 18.0, 18.0)
        painter.end()


class RadialFloatingMenu(QWidget):
    """
    Orbital radial floating menu surrounding Ppong-ppong-i in screen coordinates.
    """

    menu_closed = pyqtSignal()

    CANVAS_W = 368
    CANVAS_H = 424
    RING_CX = 184.0
    RING_CY = 184.0
    ORBIT_R = 128.0
    STD_R = 38.0
    FEATURED_R = 42.0

    # REQ-06.1 & REQ-06.2: Strictly 4 top-level 1-depth core actions (no top-level cleaner/debug)
    TOP_LEVEL_ACTIONS: tuple[str, ...] = (
        "집중 세션",
        "디오라마 꾸미기",
        "도감·시너지",
        "설정",
    )

    BUTTON_SPECS: list[tuple[str, str, bool, bool]] = [
        ("focus", "집중 세션", False, True),          # 0: Top-left Violet (Focus Session)
        ("diorama", "디오라마 꾸미기", False, False),  # 1: Top-right Gold (Diorama / Decorate)
        ("codex", "도감·시너지", True, False),        # 2: Bottom-left Mint (Codex & Synergy)
        ("settings", "설정", False, False),           # 3: Bottom-right Sky (Settings + Advanced Tools)
    ]

    CLUSTER_ANGLES_DEG: tuple[float, ...] = (
        -135.0,  # 0: focus (집중 세션)
        -45.0,   # 1: diorama (디오라마 꾸미기)
        135.0,   # 2: codex (도감·시너지)
        45.0,    # 3: settings (설정)
    )

    CLUSTER_COLORS: dict[str, str] = {
        "focus": CLUSTER_FOCUS_VIOLET,
        "diorama": CLUSTER_GROWTH_GOLD,
        "codex": CLUSTER_GROWTH_MINT,
        "settings": CLUSTER_INTERACT_SKY,
    }

    def __init__(self, pet_window) -> None:
        super().__init__(None)
        self._pet = pet_window
        self._font_family = "Pretendard"
        self._progress = 1.0
        self._ring_scale = 1.0
        self._ring_cx = self.RING_CX
        self._ring_cy = self.RING_CY
        self._orbit_r = self.ORBIT_R
        self._hover_idx: Optional[int] = None
        self._active_sub_idx: Optional[int] = None
        self._pill_hovered = False
        self._pill_rect = QRectF()
        self._exp_pill_hovered = False
        self._exp_pill_rect = QRectF()
        self._ghost_pill_hovered = False
        self._ghost_pill_rect = QRectF()
        self._event_filter_installed = False
        self._pulse_phase = 0.0

        self._apply_window_flags(getattr(pet_window, "_always_on_top", True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(self.CANVAS_W, self.CANVAS_H)

        self._sub_panel = RadialSubPanel(self)

        self._open_anim = QVariantAnimation(self)
        self._open_anim.setDuration(210)
        self._open_anim.setStartValue(0.15)
        self._open_anim.setEndValue(1.0)
        self._open_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._open_anim.valueChanged.connect(self._on_anim_tick)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(95)
        self._pulse_timer.timeout.connect(self._on_pulse_tick)

        self._prev_ext_lbtn = False
        self._prev_ext_rbtn = False
        self._outside_click_timer = QTimer(self)
        self._outside_click_timer.setInterval(60)
        self._outside_click_timer.timeout.connect(self._poll_outside_click)

        self.hide()

    def _apply_window_flags(self, always_on_top: bool) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def _has_unclaimed_reward(self) -> bool:
        rpg = getattr(self._pet, "rpg_state", None)
        if rpg is not None:
            if hasattr(rpg, "can_claim_morning_parcel") and rpg.can_claim_morning_parcel():
                return True
            if int(getattr(rpg, "capsules_available", 0)) > 0:
                return True
        coord = getattr(self._pet, "coordinator", None)
        vis = getattr(coord, "visitor_manager", None) if coord is not None else None
        if vis is not None and getattr(vis, "current_visitor", None) is not None and not getattr(vis, "_greeted_current_visitor", False):
            return True
        return False

    def _is_zero_fps_protected(self) -> bool:
        coord = getattr(self._pet, "coordinator", None)
        if coord is not None and getattr(coord, "ghost_mode_active", False):
            return True
        rpg = getattr(self._pet, "rpg_state", None)
        return bool(getattr(rpg, "zen_mode", False))

    def _on_pulse_tick(self) -> None:
        if not self.isVisible() or self._is_zero_fps_protected() or not self._has_unclaimed_reward():
            self._pulse_timer.stop()
            return
        self._pulse_phase = (self._pulse_phase + 0.28) % (math.pi * 2.0)
        self.update()

    def sync_always_on_top(self, enabled: bool) -> None:
        was_vis = self.isVisible()
        self._apply_window_flags(enabled)
        self._sub_panel.sync_always_on_top(enabled)
        if was_vis:
            self.show()

    def set_font_family(self, family: str) -> None:
        self._font_family = family or "Pretendard"
        self._sub_panel.set_font_family(self._font_family)

    def _on_anim_tick(self, val) -> None:
        self._progress = float(val)
        self.update()

    def _button_center(self, idx: int, scale_mult: float = 1.0) -> QPointF:
        if 0 <= idx < len(self.CLUSTER_ANGLES_DEG):
            angle_deg = self.CLUSTER_ANGLES_DEG[idx]
        else:
            step_deg = 360.0 / max(1, len(self.BUTTON_SPECS))
            angle_deg = -90.0 + idx * step_deg
        angle_rad = math.radians(angle_deg)
        r = self._orbit_r * scale_mult
        return QPointF(self._ring_cx + r * math.cos(angle_rad), self._ring_cy + r * math.sin(angle_rad))

    def _button_radius(self, idx: int, scale_mult: float = 1.0) -> float:
        base = self.FEATURED_R if self.BUTTON_SPECS[idx][3] else self.STD_R
        return base * max(0.25, scale_mult)

    def _hit_button(self, pos: QPointF) -> Optional[int]:
        for idx in range(len(self.BUTTON_SPECS)):
            c = self._button_center(idx, self._progress)
            r = self._button_radius(idx, self._progress)
            dx = pos.x() - c.x()
            dy = pos.y() - c.y()
            if (dx * dx + dy * dy) <= r * r:
                return idx
        return None

    def open_around_pet(self) -> None:
        self._opened_at = time.perf_counter()
        self._hover_idx = None
        self._active_sub_idx = None
        self._pill_hovered = False
        self._exp_pill_hovered = False
        self._ghost_pill_hovered = False
        self._sub_panel.hide_panel()
        self.reposition_around_pet()

        if not self._event_filter_installed:
            app = QApplication.instance()
            if app is not None:
                app.installEventFilter(self)
                self._event_filter_installed = True

        self._progress = 0.15
        self._compute_pill_rects(prog=1.0)
        self.show()
        self.raise_()
        self._open_anim.stop()
        self._open_anim.start()
        if sys.platform == "win32":
            try:
                u32 = ctypes.windll.user32
                self._prev_ext_lbtn = bool(u32.GetAsyncKeyState(0x01) & 0x8000)
                self._prev_ext_rbtn = bool(u32.GetAsyncKeyState(0x02) & 0x8000)
                self._outside_click_timer.start()
            except Exception:
                pass
        if self._has_unclaimed_reward() and not self._is_zero_fps_protected():
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()

    def _compute_pill_rects(self, prog: float = 1.0) -> tuple[str, str, str, bool, QFont, float, float]:
        """Computes pill rects so hitboxes stay valid before first paint and during animation."""
        rpg = getattr(self._pet, "rpg_state", None)
        lv = int(getattr(rpg, "pet_level", 1))
        gold = int(getattr(rpg, "gold", 0))
        pill_text = f"Lv.{lv} · {gold:,}G"
        pill_font = QFont(self._font_family, 10, QFont.Weight.Bold)
        pill_font.setPixelSize(12)
        fm = QFontMetrics(pill_font)
        text_w = fm.horizontalAdvance(pill_text)
        pill_w = max(96.0, text_w + 28.0)
        pill_h = 26.0
        pill_cx = self._ring_cx
        pill_offset = max(72.0, self._orbit_r - self.FEATURED_R - 14.0)
        pill_cy = self._ring_cy - pill_offset * prog
        self._pill_rect = QRectF(pill_cx - pill_w / 2.0, pill_cy - pill_h / 2.0, pill_w, pill_h)

        coord = getattr(self._pet, "coordinator", None)
        exp_eng = getattr(coord, "expedition_engine", None)
        if exp_eng is not None and exp_eng.is_active():
            rem_s = int(round(exp_eng.remaining_sec()))
            mm, ss = divmod(max(0, rem_s), 60)
            exp_text = f"🧭 {mm:02d}:{ss:02d}"
        elif exp_eng is not None:
            exp_text = f"🧭 탐험 ({exp_eng.remaining_today()}/3)"
        else:
            exp_text = "🧭 탐험"
        exp_w = max(86.0, fm.horizontalAdvance(exp_text) + 22.0)
        ghost_on = bool(getattr(coord, "ghost_mode_active", False))
        gh_text = "👻 해제" if ghost_on else "👻 유령"
        gh_w = max(64.0, fm.horizontalAdvance(gh_text) + 18.0)
        total_bw = exp_w + 6.0 + gh_w
        exp_cy = self._ring_cy + (self._orbit_r + self.STD_R + 22.0) * prog
        left_x = pill_cx - total_bw / 2.0
        self._exp_pill_rect = QRectF(left_x, exp_cy - pill_h / 2.0, exp_w, pill_h)
        self._ghost_pill_rect = QRectF(left_x + exp_w + 6.0, exp_cy - pill_h / 2.0, gh_w, pill_h)
        return pill_text, exp_text, gh_text, ghost_on, pill_font, pill_cy, pill_h

    def _poll_outside_click(self) -> None:
        """Dismisses non-focus radial menu when user clicks an external OS window."""
        if not self.isVisible():
            self._outside_click_timer.stop()
            return
        if (time.perf_counter() - getattr(self, "_opened_at", 0.0)) < 0.42:
            return
        try:
            u32 = ctypes.windll.user32
            l_down = bool(u32.GetAsyncKeyState(0x01) & 0x8000)
            r_down = bool(u32.GetAsyncKeyState(0x02) & 0x8000)
            clicked = (l_down and not self._prev_ext_lbtn) or (r_down and not self._prev_ext_rbtn)
            self._prev_ext_lbtn = l_down
            self._prev_ext_rbtn = r_down
            if not clicked:
                return
            gp = QCursor.pos()
            inside_ring = self.frameGeometry().contains(gp)
            inside_sub = self._sub_panel.isVisible() and self._sub_panel.frameGeometry().contains(gp)
            if not inside_ring and not inside_sub:
                self.close_all()
        except Exception:
            pass

    def reposition_around_pet(self) -> None:
        pet = self._pet
        scale = float(getattr(pet, "_scale_factor", 0.20))
        ring_scale = 1.0 if scale <= 0.35 else min(1.52, 1.0 + (scale - 0.35) * 1.65)
        self._ring_scale = ring_scale
        self._orbit_r = self.ORBIT_R * ring_scale
        cw = int(round(2.0 * (self._orbit_r + self.FEATURED_R + 17.0)))
        ch = cw + 56
        self._ring_cx = cw / 2.0
        self._ring_cy = cw / 2.0 - 2.0
        if self.width() != cw or self.height() != ch:
            self.setFixedSize(cw, ch)

        pet_cx = pet.x() + 220
        pet_cy = int(round(pet.y() + 469.1 - 185.75 * scale))

        screen = QGuiApplication.screenAt(QPoint(pet_cx, pet_cy)) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()

        x = pet_cx - int(round(self._ring_cx))
        y = pet_cy - int(round(self._ring_cy))
        margin = 6
        x = max(avail.left() + margin, min(avail.right() - cw - margin, x))
        y = max(avail.top() + margin, min(avail.bottom() - ch - margin, y))
        self.move(x, y)

        if self._sub_panel.isVisible() and self._active_sub_idx is not None:
            btn_local = self._button_center(self._active_sub_idx, 1.0)
            self._sub_panel._position_beside_ring(self.mapToGlobal(btn_local.toPoint()))

    def close_all(self) -> None:
        was_vis = self.isVisible()
        self._open_anim.stop()
        self._pulse_timer.stop()
        self._outside_click_timer.stop()
        self._sub_panel.hide_panel()
        self._active_sub_idx = None
        self._hover_idx = None
        self._pill_hovered = False
        self._exp_pill_hovered = False
        self._ghost_pill_hovered = False
        if self._event_filter_installed:
            app = QApplication.instance()
            if app is not None:
                app.removeEventFilter(self)
            self._event_filter_installed = False
        self.hide()
        if was_vis:
            self.menu_closed.emit()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if self.isVisible() and event.type() == QEvent.Type.MouseButtonPress:
            if (time.perf_counter() - getattr(self, "_opened_at", 0.0)) < 0.42:
                return super().eventFilter(watched, event)
            if isinstance(watched, QWidget) and (
                watched is self
                or watched is self._sub_panel
                or self.isAncestorOf(watched)
                or self._sub_panel.isAncestorOf(watched)
            ):
                return super().eventFilter(watched, event)
            if hasattr(event, "globalPosition"):
                gp = event.globalPosition().toPoint()
            else:
                gp = QPoint(-9999, -9999)
            inside_ring = self.frameGeometry().contains(gp)
            inside_sub = self._sub_panel.isVisible() and self._sub_panel.frameGeometry().contains(gp)
            if not inside_ring and not inside_sub:
                self.close_all()
        return super().eventFilter(watched, event)

    def _activate_button(self, idx: int) -> None:
        key, _label, is_direct, _featured = self.BUTTON_SPECS[idx]
        if is_direct:
            self.close_all()
            if key == "codex":
                drawer = getattr(self._pet, "ambient_hub_drawer", None) or getattr(self._pet, "sanctuary_drawer", None)
                if drawer is not None and hasattr(drawer, "open_near_pet"):
                    drawer.open_near_pet(self._pet.frameGeometry(), tab_idx=2)
                else:
                    self._pet.toggle_rpg_hub()
            elif key == "chat":
                self._pet.on_pet_activated()
            elif key == "wardrobe":
                self._pet.toggle_rpg_hub()
            elif key == "world":
                self._pet.open_expedition_popup()
            elif key == "diorama":
                self._pet.open_diorama_popup()
            elif key == "ghost":
                self._pet.toggle_ghost_mode()
            elif key == "zen":
                rpg = getattr(self._pet, "rpg_state", None)
                self._pet.set_zen_mode(not bool(getattr(rpg, "zen_mode", False)), show_bubble=True)
            elif key == "hide":
                self._pet.hide_to_tray()
            elif key == "quit":
                app = QApplication.instance()
                if app is not None:
                    app.quit()
            return

        if self._active_sub_idx == idx and self._sub_panel.isVisible():
            self._active_sub_idx = None
            self._sub_panel.hide_panel()
            self.update()
            return

        self._active_sub_idx = idx
        btn_global = self.mapToGlobal(self._button_center(idx, 1.0).toPoint())
        self._sub_panel.open_for(key, btn_global)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        hit = self._hit_button(pos)
        pill_hit = (hit is None) and self._pill_rect.contains(pos)
        exp_hit = (hit is None) and (not pill_hit) and self._exp_pill_rect.contains(pos)
        gh_hit = (hit is None) and (not pill_hit) and (not exp_hit) and self._ghost_pill_rect.contains(pos)
        if hit != self._hover_idx or pill_hit != self._pill_hovered or exp_hit != self._exp_pill_hovered or gh_hit != self._ghost_pill_hovered:
            self._hover_idx = hit
            self._pill_hovered = pill_hit
            self._exp_pill_hovered = exp_hit
            self._ghost_pill_hovered = gh_hit
            if hit is not None or pill_hit or exp_hit or gh_hit:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_idx = None
        self._pill_hovered = False
        self._exp_pill_hovered = False
        self._ghost_pill_hovered = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            hit = self._hit_button(pos)
            if hit is not None:
                self._activate_button(hit)
                event.accept()
                return
            if self._pill_rect.contains(pos):
                self.close_all()
                self._pet.toggle_rpg_hub()
                event.accept()
                return
            if self._exp_pill_rect.contains(pos):
                self.close_all()
                self._pet.open_expedition_popup()
                event.accept()
                return
            if self._ghost_pill_rect.contains(pos):
                self.close_all()
                self._pet.toggle_ghost_mode()
                event.accept()
                return
            # Center transparent area or outside buttons -> close cleanly
            self.close_all()
            event.accept()
            return
        elif event.button() == Qt.MouseButton.RightButton:
            if (time.perf_counter() - getattr(self, "_opened_at", 0.0)) < 0.42:
                event.accept()
                return
            self.close_all()
            event.accept()
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event) -> None:
        event.accept()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close_all()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        prog = max(0.05, self._progress)
        alpha_mult = max(0.0, min(1.0, (prog - 0.1) / 0.9))
        painter.setOpacity(alpha_mult)

        # 1. Color-coded semantic cluster orbital ring (Mint-Gold Left / Sky Top / Violet Right)
        orbit_r = self._orbit_r * prog
        orbit_rect = QRectF(self._ring_cx - orbit_r, self._ring_cy - orbit_r, orbit_r * 2.0, orbit_r * 2.0)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Subtle twilight backdrop track
        painter.setPen(QPen(QColor(148, 163, 184, 52), 2.5))
        painter.drawEllipse(orbit_rect)
        # Cluster glowing arcs (Qt drawArc uses CCW degrees from 3:00)
        for col_hex, start_deg, span_deg in (
            (CLUSTER_INTERACT_SKY, 56, 68),
            (CLUSTER_GROWTH_MINT, 140, 38),
            (CLUSTER_GROWTH_GOLD, 178, 66),
            (CLUSTER_FOCUS_VIOLET, -62, 58),
        ):
            c_arc = QColor(col_hex)
            c_arc.setAlpha(185)
            painter.setPen(QPen(c_arc, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(orbit_rect, start_deg * 16, span_deg * 16)

        # 2. Compact Twilight status pill + Expedition & Ghost Mode pills (precomputed before first paint too)
        rpg = getattr(self._pet, "rpg_state", None)
        pill_text, exp_text, gh_text, ghost_on, pill_font, pill_cy, pill_h = self._compute_pill_rects(prog=prog)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(2, 6, 23, 110))
        painter.drawRoundedRect(self._pill_rect.adjusted(-1.5, 0.5, 1.5, 3.0), 13.0, 13.0)
        painter.setBrush(QColor("#283548") if self._pill_hovered else QColor(15, 23, 42, 240))
        painter.setPen(QPen(QColor("#FBBF24") if self._pill_hovered else QColor(148, 163, 184, 90), 1.4))
        painter.drawRoundedRect(self._pill_rect, 13.0, 13.0)

        dot_x = self._pill_rect.left() + 11.0
        painter.setBrush(QColor("#FBBF24"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(dot_x, pill_cy), 3.4, 3.4)

        painter.setFont(pill_font)
        painter.setPen(QColor(TEXT_PRIMARY))
        text_rect = QRectF(dot_x + 6.0, self._pill_rect.top(), self._pill_rect.right() - dot_x - 10.0, pill_h)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, pill_text)

        for r_box, txt, hov, act_flag, accent_hex in (
            (self._exp_pill_rect, exp_text, self._exp_pill_hovered, False, CLUSTER_GROWTH_GOLD),
            (self._ghost_pill_rect, gh_text, self._ghost_pill_hovered, ghost_on, CLUSTER_FOCUS_VIOLET),
        ):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(2, 6, 23, 110))
            painter.drawRoundedRect(r_box.adjusted(-1.5, 0.5, 1.5, 3.0), 13.0, 13.0)
            fill_c = QColor("#6D28D9") if act_flag else (QColor("#283548") if hov else QColor(15, 23, 42, 240))
            painter.setBrush(fill_c)
            painter.setPen(QPen(QColor(accent_hex) if (hov or act_flag) else QColor(148, 163, 184, 90), 1.4))
            painter.drawRoundedRect(r_box, 13.0, 13.0)
            painter.setFont(pill_font)
            painter.setPen(QColor(TEXT_PRIMARY))
            painter.drawText(r_box, Qt.AlignmentFlag.AlignCenter, txt)

        # 3. Render 4 Core Orbital Nodes (REQ-06.1)
        has_reward_dot = self._has_unclaimed_reward()
        zen_on = bool(getattr(rpg, "zen_mode", False))
        for idx in range(len(self.BUTTON_SPECS)):
            key, label, _direct, _is_featured = self.BUTTON_SPECS[idx]
            center = self._button_center(idx, prog)
            r = self._button_radius(idx, prog)
            is_hovered = idx == self._hover_idx
            is_active = (idx == self._active_sub_idx) or (key == "focus" and (zen_on or ghost_on))
            if is_hovered:
                r *= 1.06

            accent = QColor(self.CLUSTER_COLORS.get(key, CLUSTER_INTERACT_SKY))
            _draw_soft_shadow_circle(painter, center.x(), center.y(), r)

            # Soft outer cluster aura glow
            glow = QColor(accent)
            glow.setAlpha(95 if (is_hovered or is_active) else 50)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(center, r + 4.5, r + 4.5)

            # Twilight elevated circular button body
            grad = QLinearGradient(center.x(), center.y() - r, center.x(), center.y() + r)
            if is_active:
                top_c = QColor(accent).darker(140)
                bot_c = QColor(accent).darker(210)
            else:
                top_c = QColor("#334155") if is_hovered else QColor("#283548")
                bot_c = QColor("#1E293B") if is_hovered else QColor("#0F172A")
            grad.setColorAt(0.0, top_c)
            grad.setColorAt(1.0, bot_c)
            painter.setBrush(grad)
            painter.setPen(QPen(accent, 2.6 if (is_hovered or is_active) else 2.0))
            painter.drawEllipse(center, r, r)

            _draw_button_icon(painter, key, center.x(), center.y() - 9.0, QColor(TEXT_PRIMARY) if is_active else accent)
            lbl_font = QFont(self._font_family, 10, QFont.Weight.ExtraBold)
            lbl_font.setPixelSize(12)
            painter.setFont(lbl_font)
            painter.setPen(QColor(TEXT_PRIMARY))
            painter.drawText(
                QRectF(center.x() - r + 2.0, center.y() + 4.5, r * 2.0 - 4.0, 20.0),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

            # 6px pulsing unclaimed reward notification dot on 도감·시너지 (codex) node
            if key == "codex" and has_reward_dot:
                pulse_scale = 1.0 + 0.18 * math.sin(self._pulse_phase)
                dot_c = QPointF(center.x() + r * 0.68, center.y() - r * 0.68)
                ring_c = QColor(PULSE_BADGE_RED)
                ring_c.setAlpha(95)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(ring_c)
                painter.drawEllipse(dot_c, 6.2 * pulse_scale, 6.2 * pulse_scale)
                painter.setBrush(QColor(PULSE_BADGE_RED))
                painter.setPen(QPen(QColor(SHELL_BG), 1.4))
                painter.drawEllipse(dot_c, 4.2, 4.2)

        painter.end()
