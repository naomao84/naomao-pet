"""Floating speech bubble, settings dialog, heist/spider-web overlays, dust bunny snack, and tray icons."""

from __future__ import annotations

import ctypes
import json
import math
import random
import re
import time
from pathlib import Path
from typing import Any, Callable, Optional

from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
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
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core import runtime as _rt
from core.state import LOCOMOTION_STATES, RAON_DEFAULT_API_KEY, RAON_DEFAULT_MODEL, RAON_DEFAULT_URL
from core.win32_desktop import set_window_click_through
from services.llm_client import LLMConfig

COLOR_SURFACE = "#0f172a"
COLOR_ACCENT = "#38bdf8"
COLOR_TEXT_MAIN = "#f8fafc"


def format_readable_popup_text(raw_text: str, max_lines: int = 3) -> str:
    """Formats Korean popup/bubble copy with clean sentence-level line breaks for fast scanning."""
    t = str(raw_text or "").strip()
    if not t:
        return ""
    t = re.sub(r"\([^)]*(?:Ctrl|사령부|대장간|구매\s*가능|해제:|흔들면)[^)]*\)", "", t)
    # Break cleanly after explicit sentence endings & arrow/divider tokens when clauses are long
    t = re.sub(r"\s*(➔|→)\s*", "\n\\1 ", t)
    raw_lines: list[str] = []
    for para in t.splitlines():
        p = re.sub(r"\s+", " ", para).strip()
        if not p:
            continue
        if len(p) > 26:
            # Split after Korean/punctuation sentence breaks (!, ?, .) followed by space + meaningful next clause
            parts = re.split(r"(?<=[!?\.])\s+(?=\S)", p)
            for pt in parts:
                pt = pt.strip()
                if not pt:
                    continue
                if raw_lines and len(pt) <= 8 and len(raw_lines[-1]) <= 22:
                    raw_lines[-1] = f"{raw_lines[-1]} {pt}"
                else:
                    raw_lines.append(pt)
        else:
            raw_lines.append(p)
    if not raw_lines:
        return str(raw_text or "").strip()
    if len(raw_lines) > max_lines:
        raw_lines = raw_lines[: max_lines - 1] + [" ".join(raw_lines[max_lines - 1 :])]
    return "\n".join(raw_lines)


def _create_unicorn_tray_icon() -> QIcon:
    """Renders a crisp programmatic rainbow-horn unicorn badge for the Windows System Tray."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor(COLOR_SURFACE))
    p.setPen(QPen(QColor(COLOR_ACCENT), 3))
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#f8fafc"))
    p.drawEllipse(14, 24, 36, 30)
    horn_grad = QLinearGradient(32, 8, 32, 28)
    horn_grad.setColorAt(0.0, QColor("#ef4444"))
    horn_grad.setColorAt(0.35, QColor("#facc15"))
    horn_grad.setColorAt(0.7, QColor("#22c55e"))
    horn_grad.setColorAt(1.0, QColor("#0ea5e9"))
    p.setBrush(QBrush(horn_grad))
    p.drawPolygon(QPolygonF([QPointF(32, 8), QPointF(24, 27), QPointF(40, 27)]))
    p.setBrush(QColor("#149e96"))
    p.drawEllipse(22, 35, 6, 7)
    p.drawEllipse(36, 35, 6, 7)
    p.end()
    return QIcon(pix)


def _create_tree_tray_icon() -> QIcon:
    """Renders a crisp programmatic evergreen-hood & golden-star badge for '트리' (Tree)."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor(COLOR_SURFACE))
    p.setPen(QPen(QColor("#facc15"), 3))
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2c7c35"))
    p.drawPolygon(QPolygonF([QPointF(32, 13), QPointF(11, 50), QPointF(53, 50)]))
    p.setBrush(QColor("#e3a57c"))
    p.drawEllipse(19, 30, 26, 20)
    p.setBrush(QColor("#231714"))
    p.drawEllipse(24, 37, 5, 5)
    p.drawEllipse(35, 37, 5, 5)
    p.setBrush(QColor("#e5737d"))
    p.drawEllipse(20, 42, 5, 3)
    p.drawEllipse(39, 42, 5, 3)
    p.setBrush(QColor("#fde047"))
    p.drawEllipse(27, 7, 10, 10)
    p.end()
    return QIcon(pix)


class _HistoryBubbleToast(QWidget):
    """Lightweight click-through floating toast holding a displaced previous speech bubble above the active one."""

    def __init__(self, always_on_top: bool = True) -> None:
        super().__init__(None)
        self._text = ""
        self._fading_out = False
        self._apply_window_flags(always_on_top)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setWindowOpacity(0.0)

        self._label = QLabel("", self)
        self._label.setWordWrap(True)
        self._label.setTextFormat(Qt.TextFormat.RichText)
        self._label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        self._label.setStyleSheet(
            "color: #E2E8F0; background: transparent; border: none; padding: 2px 4px; letter-spacing: 0px;"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.addWidget(self._label)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(150)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.fade_out)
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

    def sync_always_on_top(self, enabled: bool) -> None:
        was_vis = self.isVisible()
        self._apply_window_flags(enabled)
        if was_vis:
            self.show()
        try:
            set_window_click_through(int(self.winId()), True)
        except Exception:
            pass

    def show_toast(
        self,
        html_text: str,
        plain_text: str,
        font: QFont,
        width: int,
        height: int,
        duration_ms: int,
        target_pos: QPoint,
    ) -> None:
        self._dismiss_timer.stop()
        self._fade_anim.stop()
        self._fading_out = False
        self._text = plain_text
        self._label.setFont(font)
        self._label.setText(html_text)
        self.setGeometry(target_pos.x(), target_pos.y(), max(160, int(width)), max(42, int(height)))
        self.setWindowOpacity(0.84)
        self.show()
        try:
            set_window_click_through(int(self.winId()), True)
        except Exception:
            pass
        self.update()
        if duration_ms > 0:
            self._dismiss_timer.start(int(duration_ms))

    def fade_out(self) -> None:
        if not self.isVisible() or self._fading_out:
            return
        self._fading_out = True
        self._fade_anim.stop()
        self._fade_anim.setStartValue(self.windowOpacity())
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.start()

    def dismiss_now(self) -> None:
        self._dismiss_timer.stop()
        self._fade_anim.stop()
        self._fading_out = False
        self.hide()

    def _on_fade_finished(self) -> None:
        if self._fading_out:
            self.hide()
            self._fading_out = False

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(3.0, 2.0, float(self.width()) - 6.0, float(self.height()) - 4.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(2, 6, 23, 70))
        painter.drawRoundedRect(rect.translated(0.0, 2.0), 14.0, 14.0)
        grad = QLinearGradient(0, rect.top(), 0, rect.bottom())
        grad.setColorAt(0.0, QColor(30, 41, 59, 230))
        grad.setColorAt(1.0, QColor(15, 23, 42, 236))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor(148, 163, 184, 90), 1.2))
        painter.drawRoundedRect(rect, 14.0, 14.0)
        painter.end()


class SpeechBubbleWidget(QWidget):
    """Independent top-level frameless Twilight speech bubble with upward history stack & non-overlapping layout."""

    reply_clicked = pyqtSignal(str, str)
    MAX_HISTORY_TOASTS = 2

    def __init__(self, host_pet: Optional[QWidget] = None) -> None:
        super().__init__(None)
        self._host_pet = host_pet
        self._tail_height = 10
        self._anchor_mode = "above"
        self._body_w = 240
        self._body_h = 56
        self._tail_x = 120.0
        self._tail_y = 28.0
        self._fading_out = False
        self._current_text = ""
        self._interactive = False
        self._pending_duration_ms = 3600
        self._chip_buttons: list[QPushButton] = []
        self._bg_grad_top = QColor(30, 41, 59, 246)   # #1E293B
        self._bg_grad_bot = QColor(15, 23, 42, 248)   # #0F172A
        self._ink_color = QColor("#F8FAFC")
        self._border_tint = QColor(148, 163, 184, 110)
        self._last_backdrop_sample_time = 0.0
        self._last_margins: Optional[tuple[int, int, int, int]] = None
        self._shown_ts: float = 0.0
        self._answering_reply: bool = False
        self._history_toasts: list[_HistoryBubbleToast] = []
        self._repositioning: bool = False

        self._apply_window_flags(getattr(host_pet, "_always_on_top", True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setMouseTracking(True)
        self.setWindowOpacity(0.0)

        self._label = QLabel("", self)
        self._label.setWordWrap(True)
        self._label.setTextFormat(Qt.TextFormat.RichText)
        self._label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        init_font = QFont(_rt.GAME_DISPLAY_FONT_FAMILY, 12)
        init_font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        self._label.setFont(init_font)
        self._label.setStyleSheet(
            "color: #F8FAFC; background: transparent; border: none; padding: 2px 4px; letter-spacing: 0px;"
        )

        self._chip_container = QWidget(self)
        self._chip_container.setStyleSheet("background: transparent; border: none;")
        self._chip_layout = QHBoxLayout(self._chip_container)
        self._chip_layout.setContentsMargins(6, 2, 2, 0)
        self._chip_layout.setSpacing(5)
        self._chip_container.hide()

        self._layout = QVBoxLayout(self)
        self._set_margins_cached(20, 12, 18, 12 + self._tail_height)
        self._layout.setSpacing(5)
        self._layout.addWidget(self._label)
        self._layout.addWidget(self._chip_container)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(160)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.fade_out)

        self.hide()

    def is_interactive(self) -> bool:
        return bool(self._interactive and self.isVisible())

    def _set_interactive_mode(self, enabled: bool) -> None:
        self._interactive = bool(enabled)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, not enabled)
        try:
            set_window_click_through(int(self.winId()), not self._interactive)
        except Exception:
            pass

    def enterEvent(self, event) -> None:
        if self._interactive:
            self._dismiss_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        if self._interactive and self._pending_duration_ms > 0 and self.isVisible() and not self._fading_out:
            self._dismiss_timer.start(max(2400, self._pending_duration_ms // 2))
        super().leaveEvent(event)

    @staticmethod
    def _clean_concise_text(raw_text: str) -> str:
        return format_readable_popup_text(raw_text, max_lines=2)

    @staticmethod
    def _format_twilight_html(plain_text: str) -> str:
        """Escapes text safely and highlights reward tokens in gold bold (#FBBF24) per REF 01."""
        import html as _html
        import re as _re

        escaped = _html.escape(plain_text)
        reward_pat = _re.compile(
            r"((?:✨|🪙|📜)?\s*\+\d[\d,]*(?:\s*(?:G|XP|개|돌))?|\d+돌\s*달성|별조각\s*\+\d+|설계도\s*\+\d+|\+\d+G)"
        )
        highlighted = reward_pat.sub(r"<b style='color:#FBBF24;'>\1</b>", escaped)
        return highlighted.replace("\n", "<br>")

    def _apply_window_flags(self, always_on_top: bool) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def sync_always_on_top(self, enabled: bool) -> None:
        was_vis = self.isVisible()
        self._apply_window_flags(enabled)
        if was_vis:
            self.show()
        self._set_interactive_mode(self._interactive)
        for toast in self._history_toasts:
            toast.sync_always_on_top(enabled)

    def active_history_toasts(self) -> list[_HistoryBubbleToast]:
        return [t for t in self._history_toasts if t.isVisible() and not t._fading_out]

    def clear_history_toasts(self) -> None:
        for toast in self._history_toasts:
            toast.dismiss_now()

    def hideEvent(self, event) -> None:
        self.clear_history_toasts()
        super().hideEvent(event)

    def _push_current_to_history(self) -> None:
        """Displaces the currently visible bubble upward as a click-through toast instead of erasing it."""
        rem = self._dismiss_timer.remainingTime()
        toast_dur = max(1500, min(2600, rem if rem > 0 else 2100))
        toast_w = max(172, self._body_w)
        toast_h = max(44, self._body_h - (40 if self._interactive else 0))

        # Reuse an inactive toast slot or evict oldest when pool reaches MAX_HISTORY_TOASTS
        active = [t for t in self._history_toasts if t.isVisible() and not t._fading_out]
        inactive = [t for t in self._history_toasts if t not in active]
        if inactive:
            toast = inactive.pop(0)
        elif len(active) >= self.MAX_HISTORY_TOASTS:
            toast = active.pop(-1)
            toast.dismiss_now()
        else:
            toast = _HistoryBubbleToast(always_on_top=getattr(self._host_pet, "_always_on_top", True))
        self._history_toasts = [toast] + active + inactive

        html_prev = self._format_twilight_html(self._current_text)
        init_pos = QPoint(self.x(), max(8, self.y() - toast_h - 8))
        toast.show_toast(html_prev, self._current_text, self._label.font(), toast_w, toast_h, toast_dur, init_pos)

    @staticmethod
    def _resolve_non_overlapping_pos(
        x: int,
        y: int,
        w: int,
        h: int,
        avail: QRect,
        blockers: list[QRect],
    ) -> tuple[int, int]:
        """Finds a screen-clamped (x, y) that never intersects any blocker rect, prioritizing upward stacking."""
        def _free(cx: int, cy: int) -> bool:
            cand = QRect(cx, cy, w, h)
            if (
                cand.left() < avail.left() + 6
                or cand.right() > avail.right() - 6
                or cand.top() < avail.top() + 6
                or cand.bottom() > avail.bottom() - 6
            ):
                return False
            return all(not cand.intersects(b.adjusted(-4, -4, 4, 4)) for b in blockers)

        if not blockers or _free(x, y):
            return (x, y)

        ref = blockers[0]
        min_x = avail.left() + 8
        max_x = max(min_x, avail.right() - w - 8)
        min_y = avail.top() + 8
        max_y = max(min_y, avail.bottom() - h - 8)
        cx_clamped = max(min_x, min(max_x, x))
        cy_clamped = max(min_y, min(max_y, y))

        candidates = [
            (cx_clamped, ref.top() - h - 8),               # 1. Float directly upward (natural chat stack)
            (ref.left() - w - 10, cy_clamped),             # 2. Shift left
            (ref.right() + 10, cy_clamped),                # 3. Shift right
            (cx_clamped, ref.bottom() + 8),                # 4. Below if pinned to top edge
            (ref.left() - w - 10, ref.top() - h - 8),      # 5. Diagonal upper-left
            (ref.right() + 10, ref.top() - h - 8),         # 6. Diagonal upper-right
            (ref.left() - w - 10, ref.bottom() + 8),       # 7. Diagonal lower-left
            (ref.right() + 10, ref.bottom() + 8),          # 8. Diagonal lower-right
        ]
        for bx in blockers[1:]:
            candidates.append((cx_clamped, bx.top() - h - 8))
            candidates.append((bx.left() - w - 10, cy_clamped))
            candidates.append((bx.right() + 10, cy_clamped))

        for cx, cy in candidates:
            if _free(cx, cy):
                return (cx, cy)
        # Last-resort clamped horizontal separation away from primary blocker center
        if ref.center().x() >= avail.center().x():
            return (max(min_x, ref.left() - w - 10), max(min_y, min(max_y, ref.top() - h - 8)))
        return (min(max_x, ref.right() + 10), max(min_y, min(max_y, ref.top() - h - 8)))

    def _layout_history_toasts(self) -> None:
        active = self.active_history_toasts()
        if not active:
            return
        avail = self._current_avail()
        blockers: list[QRect] = [self.geometry()]
        pet = self._host_pet
        coord = getattr(pet, "coordinator", None) if pet is not None else None
        if coord is not None:
            partner = coord.get_partner(pet)
            pb = getattr(partner, "speech_bubble", None) if partner is not None else None
            if pb is not None and pb.isVisible() and not getattr(pb, "_fading_out", False):
                blockers.append(pb.geometry())

        cursor_top = self.y()
        base_x = self.x()
        for toast in active:
            tw, th = toast.width(), toast.height()
            pref_x = max(avail.left() + 8, min(avail.right() - tw - 8, base_x))
            pref_y = cursor_top - th - 8
            nx, ny = self._resolve_non_overlapping_pos(pref_x, pref_y, tw, th, avail, blockers)
            if toast.x() != nx or toast.y() != ny:
                toast.move(nx, ny)
            blockers.insert(0, QRect(nx, ny, tw, th))
            cursor_top = ny

    def _set_margins_cached(self, left: int, top: int, right: int, bottom: int) -> None:
        margins = (left, top, right, bottom)
        if self._last_margins != margins:
            self._last_margins = margins
            self._layout.setContentsMargins(left, top, right, bottom)

    def _current_avail(self) -> QRect:
        pet = self._host_pet
        if pet is not None:
            if hasattr(pet, "_current_available_geometry"):
                return pet._current_available_geometry()
            center = pet.frameGeometry().center()
            screen = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()
        else:
            screen = QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _horn_screen_pos(self) -> tuple[int, int]:
        pet = self._host_pet
        if pet is None:
            return (400, 400)
        scale = float(getattr(pet, "_scale_factor", 0.20))
        live = getattr(pet, "_live_head_anchor", None)
        is_moving = getattr(pet, "_state", None) in LOCOMOTION_STATES
        if live is not None and not is_moving:
            lx, ly = live
            lx_c = max(20, min(pet.width() - 20, int(lx)))
            ly_c = max(-40, min(pet.height(), int(ly)))
            return (pet.x() + lx_c, pet.y() + ly_c)
        hx = pet.x() + pet.width() // 2
        hy = pet.y() + int(round(469.1 - 371.5 * scale))
        return (hx, hy)

    def reposition(self) -> None:
        if self._body_w <= 0 or self._host_pet is None:
            return
        pet = self._host_pet
        avail = self._current_avail()
        scale = float(getattr(pet, "_scale_factor", 0.20))
        tail = self._tail_height

        hx, hy = self._horn_screen_pos()
        win_w = min(self._body_w, avail.width() - 24)
        win_h = self._body_h + tail
        above_y = hy - 18 - win_h
        if above_y >= avail.top() + 8:
            self._anchor_mode = "above"
            self._set_margins_cached(22, 12, 18, 12 + tail)
            x = max(avail.left() + 8, min(avail.right() - win_w - 8, hx - win_w // 2))
            y = min(avail.bottom() - win_h - 8, above_y)
            self._tail_x = max(24.0, min(float(win_w - 24), float(hx - x)))
        else:
            offset_x = int(50 + 68 * scale)
            win_w = min(self._body_w + tail, avail.width() - 24)
            win_h = self._body_h
            right_x = hx + offset_x
            if right_x + win_w <= avail.right() - 8:
                self._anchor_mode = "right"
                self._set_margins_cached(22 + tail, 12, 18, 12)
                x = right_x
            else:
                self._anchor_mode = "left"
                self._set_margins_cached(22, 12, 18 + tail, 12)
                x = max(avail.left() + 8, hx - offset_x - win_w)
            y = max(avail.top() + 8, min(avail.bottom() - win_h - 8, hy + 8))
            self._tail_y = max(20.0, min(float(win_h - 20), float(hy + 20 - y)))

        if self._repositioning:
            return
        self._repositioning = True
        try:
            coord = getattr(pet, "coordinator", None)
            partner_bubble = None
            if coord is not None:
                partner = coord.get_partner(pet)
                pb = getattr(partner, "speech_bubble", None) if partner is not None else None
                if pb is not None and pb.isVisible() and not getattr(pb, "_fading_out", False):
                    partner_bubble = pb
                    # Older bubble yields upward/aside so the newest bubble never covers it!
                    if getattr(pb, "_shown_ts", 0.0) > self._shown_ts:
                        x, y = self._resolve_non_overlapping_pos(x, y, win_w, win_h, avail, [pb.geometry()])
                        if self._anchor_mode == "above":
                            self._tail_x = max(22.0, min(float(win_w - 22), float(hx - x)))

            visual_sig = (win_w, win_h, self._anchor_mode, int(round(self._tail_x)), int(round(self._tail_y)))
            geom_sig = (x, y, visual_sig)
            if getattr(self, "_last_geom_sig", None) != geom_sig:
                prev_vis_sig = getattr(self, "_last_visual_sig", None)
                self._last_geom_sig = geom_sig
                self._last_visual_sig = visual_sig
                if prev_vis_sig == visual_sig and self.width() == win_w and self.height() == win_h:
                    self.move(x, y)
                else:
                    self.setGeometry(x, y, win_w, win_h)
                    self.update()

            # If this bubble is newer and overlaps the older partner bubble, push the older partner bubble clear
            if partner_bubble is not None and getattr(partner_bubble, "_shown_ts", 0.0) <= self._shown_ts:
                if self.geometry().intersects(partner_bubble.geometry().adjusted(-4, -4, 4, 4)):
                    partner_bubble._last_geom_sig = None
                    partner_bubble.reposition()

            self._layout_history_toasts()
        finally:
            self._repositioning = False

    def show_message(
        self,
        text: str,
        duration_ms: Optional[int] = None,
        anchor_bottom_y: Optional[int] = None,
        scale_factor: Optional[float] = None,
        replies: Optional[list[tuple[str, str]]] = None,
    ) -> int:
        clean_text = self._clean_concise_text(text)
        pet = self._host_pet

        # Push previous unread consecutive bubble upward as a floating toast instead of covering/erasing it
        if (
            self.isVisible()
            and not self._fading_out
            and self._current_text
            and clean_text != self._current_text
            and not self._answering_reply
            and (self._dismiss_timer.isActive() or self._pending_duration_ms == 0)
        ):
            self._push_current_to_history()

        self._dismiss_timer.stop()
        self._fade_anim.stop()
        self._fading_out = False
        self._shown_ts = time.perf_counter()

        for btn in self._chip_buttons:
            self._chip_layout.removeWidget(btn)
            btn.deleteLater()
        self._chip_buttons.clear()

        chip_list = list(replies or [])[:3]
        has_chips = len(chip_list) > 0
        disp_font = _rt.GAME_DISPLAY_FONT_FAMILY
        for lbl_txt, intent_key in chip_list:
            btn = QPushButton(lbl_txt, self._chip_container)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setMinimumHeight(28)
            btn.setStyleSheet(
                f"QPushButton {{ background: #283548; color: #F8FAFC; "
                f"border: 1px solid #475569; border-bottom: 2px solid #0B1220; border-radius: 13px; "
                f"padding: 3px 11px; font-family: '{disp_font}', 'Pretendard', 'Malgun Gothic'; "
                f"font-size: 12px; font-weight: 700; }}"
                f"QPushButton:hover {{ background: #334155; color: #F8FAFC; border-color: #38BDF8; }}"
            )
            def _on_chip_clicked(_chk: bool = False, k: str = intent_key, l: str = lbl_txt) -> None:
                self._answering_reply = True
                try:
                    self.reply_clicked.emit(k, l)
                finally:
                    self._answering_reply = False

            btn.clicked.connect(_on_chip_clicked)
            self._chip_layout.addWidget(btn)
            self._chip_buttons.append(btn)

        if has_chips:
            self._chip_container.show()
            self._set_interactive_mode(True)
        else:
            self._chip_container.hide()
            self._set_interactive_mode(False)

        self._current_text = clean_text
        self._label.setText(self._format_twilight_html(clean_text))

        if scale_factor is None:
            scale_factor = float(getattr(pet, "_scale_factor", 0.20)) if pet is not None else 0.20

        avail = self._current_avail()
        max_w = min(280 if has_chips else 240, avail.width() - 24)

        font = QFont(disp_font)
        font.setPixelSize(12 if scale_factor < 0.35 else 13)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        self._label.setFont(font)

        fm = QFontMetrics(font)
        lines = clean_text.splitlines() or [clean_text]
        longest_line_px = max((fm.horizontalAdvance(ln) for ln in lines), default=150)
        chip_min_w = 0
        if has_chips:
            cfont = QFont(disp_font)
            cfont.setPixelSize(12)
            cfont.setWeight(QFont.Weight.Bold)
            cfm = QFontMetrics(cfont)
            chip_min_w = sum(cfm.horizontalAdvance(lbl) + 34 for lbl, _ in chip_list) + 48
        body_w = max(196, min(max_w, max(longest_line_px + 42, chip_min_w)))
        inner_w = max(120, body_w - 36)

        label_h = self._label.heightForWidth(inner_w)
        if label_h <= 0:
            text_rect = fm.boundingRect(
                QRect(0, 0, inner_w, 420),
                int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft),
                clean_text,
            )
            label_h = text_rect.height()
        extra_chip_h = 40 if has_chips else 0
        body_h = max(52 + extra_chip_h, min(236, label_h + 34 + extra_chip_h))

        self._body_w = body_w
        self._body_h = body_h
        self._last_geom_sig = None
        self.reposition()
        self._sample_backdrop_palette(force=True)

        self.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        if has_chips:
            self._set_interactive_mode(True)
        self.update()

        coord = getattr(pet, "coordinator", None) if pet is not None else None
        if coord is not None:
            partner = coord.get_partner(pet)
            if partner is not None and hasattr(partner, "speech_bubble") and partner.speech_bubble.isVisible():
                partner.speech_bubble._last_geom_sig = None
                partner.speech_bubble.reposition()
        self._layout_history_toasts()

        if duration_ms is None:
            duration_ms = max(6500 if has_chips else 2800, min(8500 if has_chips else 6500, len(clean_text) * 85))
        elif has_chips and duration_ms > 0:
            duration_ms = max(duration_ms, 6200)
        self._pending_duration_ms = int(duration_ms)
        if duration_ms > 0:
            self._dismiss_timer.start(duration_ms)
        return duration_ms

    def fade_out(self) -> None:
        if not self.isVisible():
            return
        self._fading_out = True
        self._fade_anim.stop()
        self._fade_anim.setStartValue(self.windowOpacity())
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.start()

    def _on_fade_finished(self) -> None:
        if self._fading_out:
            self._set_interactive_mode(False)
            self.hide()
            self._fading_out = False

    def _sample_backdrop_palette(self, force: bool = False) -> None:
        now = time.perf_counter()
        if not force and (now - self._last_backdrop_sample_time) < 0.25:
            return
        self._last_backdrop_sample_time = now
        self._bg_grad_top = QColor(30, 41, 59, 246)
        self._bg_grad_bot = QColor(15, 23, 42, 248)
        self._ink_color = QColor("#F8FAFC")
        self._border_tint = QColor(148, 163, 184, 115)
        if not getattr(self, "_label_styled_once", False):
            self._label_styled_once = True
            self._label.setStyleSheet(
                f"color: {self._ink_color.name()}; background: transparent; border: none; "
                "padding: 2px 4px; letter-spacing: 0px;"
            )

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        tail = float(self._tail_height)
        mode = self._anchor_mode

        if mode == "above":
            body_rect = QRectF(3.0, 2.5, w - 6.0, h - tail - 3.5)
            cx = max(26.0, min(w - 26.0, self._tail_x))
            by = body_rect.bottom()
            tail_poly = QPolygonF(
                [QPointF(cx - 6.5, by - 1.0), QPointF(cx + 6.5, by - 1.0), QPointF(cx, by + tail - 1.5)]
            )
        elif mode == "right":
            body_rect = QRectF(3.0 + tail, 2.5, w - tail - 6.0, h - 5.0)
            cy = max(20.0, min(h - 20.0, self._tail_y))
            lx = body_rect.left()
            tail_poly = QPolygonF(
                [QPointF(lx + 1.0, cy - 6.0), QPointF(lx + 1.0, cy + 6.0), QPointF(lx - tail + 1.5, cy)]
            )
        elif mode == "left":
            body_rect = QRectF(3.0, 2.5, w - tail - 6.0, h - 5.0)
            cy = max(20.0, min(h - 20.0, self._tail_y))
            rx = body_rect.right()
            tail_poly = QPolygonF(
                [QPointF(rx - 1.0, cy - 6.0), QPointF(rx - 1.0, cy + 6.0), QPointF(rx + tail - 1.5, cy)]
            )
        else:
            body_rect = QRectF(3.0, 2.5, w - 6.0, h - 5.0)
            tail_poly = None

        radius = 16.0
        path = QPainterPath()
        path.addRoundedRect(body_rect, radius, radius)
        if tail_poly is not None:
            tail_path = QPainterPath()
            tail_path.addPolygon(tail_poly)
            full_path = path.united(tail_path)
        else:
            full_path = path

        painter.setPen(Qt.PenStyle.NoPen)
        painter.save()
        painter.translate(0.0, 2.5)
        painter.setBrush(QColor(2, 6, 23, 95))
        painter.drawPath(full_path)
        painter.restore()

        grad = QLinearGradient(0, body_rect.top(), 0, body_rect.bottom())
        grad.setColorAt(0.0, self._bg_grad_top)
        grad.setColorAt(1.0, self._bg_grad_bot)
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(self._border_tint, 1.5))
        painter.drawPath(full_path)
        painter.end()


class LLMSettingsDialog(QDialog):
    """Dialog to inspect or update OpenAI-compatible Local/Raon LLM endpoint."""

    def __init__(self, config: LLMConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("⚙️ 뽕뽕이 — 크래프톤 Raon AI 연결 설정")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedWidth(700)
        self._config = config
        self.setStyleSheet(
            f"""
            QDialog {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0b1328, stop:1 #030712);
                color: {COLOR_TEXT_MAIN};
                border: 2px solid #fbbf24;
                border-radius: 16px;
            }}
            QLabel {{
                color: #f8fafc;
                font-family: 'Pretendard', 'Malgun Gothic', sans-serif;
                font-size: 19px;
                font-weight: 700;
            }}
            QLineEdit {{
                background-color: #0f172a;
                color: #f8fafc;
                border: 1.5px solid #334155;
                border-radius: 10px;
                padding: 11px 15px;
                font-family: 'Pretendard', 'Malgun Gothic', sans-serif;
                font-size: 18px;
            }}
            QLineEdit:focus {{
                border: 2px solid #38bdf8;
                background-color: #081022;
            }}
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a);
                color: #f8fafc;
                border: 1.5px solid #475569;
                border-radius: 10px;
                padding: 11px 24px;
                font-family: 'Pretendard', 'Malgun Gothic', sans-serif;
                font-size: 18px;
                font-weight: 800;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2563eb, stop:1 #1d4ed8);
                border-color: #fbbf24;
            }}
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 24)
        layout.setSpacing(18)

        title = QLabel("🧠 크래프톤 Raon AI 연결 설정", self)
        title.setStyleSheet("color: #fde047; font-size: 24px; font-weight: 900;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(14)

        self.url_edit = QLineEdit(config.api_url, self)
        self.url_edit.setPlaceholderText(RAON_DEFAULT_URL)
        self.model_edit = QLineEdit(config.model, self)
        self.model_edit.setPlaceholderText(RAON_DEFAULT_MODEL)
        self.key_edit = QLineEdit(config.api_key, self)
        self.key_edit.setEchoMode(QLineEdit.EchoMode.PasswordEchoOnEdit)
        self.key_edit.setPlaceholderText("gw_... (Raon API Key)")

        form.addRow("Endpoint URL:", self.url_edit)
        form.addRow("Model Name:", self.model_edit)
        form.addRow("API Key:", self.key_edit)
        layout.addLayout(form)

        hint = QLabel(
            "기본값: 크래프톤 Raon API (raon-1-mini). llama-server, Ollama, vLLM 등 OpenAI 호환 엔드포인트도 지원합니다."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #94a3b8; font-size: 16px; font-weight: 600;")
        layout.addWidget(hint)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        raon_btn = QPushButton("⚡ Raon 기본값", self)
        raon_btn.clicked.connect(self._apply_raon_defaults)
        btn_row.addWidget(raon_btn)
        btn_row.addStretch()
        cancel_btn = QPushButton("취소", self)
        save_btn = QPushButton("💾 저장 완료", self)
        save_btn.setStyleSheet(
            "QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #0284c7,stop:1 #0369a1); "
            "border: 1.5px solid #38bdf8; color: #ffffff; font-family: 'Pretendard', 'Malgun Gothic', sans-serif; font-size: 18px; font-weight: 800; padding: 11px 26px; border-radius: 10px; }"
            "QPushButton:hover { border-color: #fde047; }"
        )
        cancel_btn.clicked.connect(self.reject)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _apply_raon_defaults(self) -> None:
        self.url_edit.setText(RAON_DEFAULT_URL)
        self.model_edit.setText(RAON_DEFAULT_MODEL)
        self.key_edit.setText(RAON_DEFAULT_API_KEY)

    def _save(self) -> None:
        url = self.url_edit.text().strip()
        model = self.model_edit.text().strip()
        key = self.key_edit.text().strip()
        if url:
            self._config.api_url = url
        if model:
            self._config.model = model
        if key:
            self._config.api_key = key
        self.accept()


class ScreenHoleOverlay(QWidget):
    """Transparent Always-On-Top desktop overlay patch displaying a torn paper hole."""

    hole_clicked = pyqtSignal()

    def __init__(self, rect: QRect, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setGeometry(rect)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("🕳️ 도난당한 화면 조각 위치 (클릭하면 뽕뽕이에게 복구를 요청합니다)")

        w = float(rect.width())
        h = float(rect.height())
        self._torn_poly = self._generate_torn_perimeter(w, h, teeth=14)
        self._inner_void_poly = self._generate_torn_perimeter(w - 12.0, h - 12.0, teeth=12, offset=(6.0, 6.0))

    @staticmethod
    def _generate_torn_perimeter(w: float, h: float, teeth: int = 14, offset: tuple[float, float] = (0.0, 0.0)) -> QPolygonF:
        ox, oy = offset
        poly: list[QPointF] = []
        rnd = random.Random(42)
        for i in range(teeth + 1):
            poly.append(QPointF(ox + (w * i) / teeth, oy + (rnd.uniform(-3.5, 3.5) if 0 < i < teeth else 0.0)))
        for i in range(teeth + 1):
            poly.append(QPointF(ox + w + (rnd.uniform(-3.5, 3.5) if 0 < i < teeth else 0.0), oy + (h * i) / teeth))
        for i in range(teeth + 1):
            poly.append(QPointF(ox + w - (w * i) / teeth, oy + h + (rnd.uniform(-3.5, 3.5) if 0 < i < teeth else 0.0)))
        for i in range(teeth + 1):
            poly.append(QPointF(ox + (rnd.uniform(-3.5, 3.5) if 0 < i < teeth else 0.0), oy + h - (h * i) / teeth))
        return QPolygonF(poly)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.hole_clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.save()
        painter.translate(2.0, 3.0)
        painter.setBrush(QColor(0, 0, 0, 120))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(self._torn_poly)
        painter.restore()
        painter.setBrush(QColor(241, 245, 249, 230))
        painter.setPen(QPen(QColor(203, 213, 225, 200), 1.5))
        painter.drawPolygon(self._torn_poly)
        void_grad = QLinearGradient(0, 0, 0, self.height())
        void_grad.setColorAt(0.0, QColor("#020617"))
        void_grad.setColorAt(1.0, QColor("#0f172a"))
        painter.setBrush(QBrush(void_grad))
        painter.setPen(QPen(QColor(56, 189, 248, 70), 1.0, Qt.PenStyle.DashLine))
        painter.drawPolygon(self._inner_void_poly)

        cx = self.width() // 2
        cy = self.height() // 2
        badge_w = min(230, self.width() - 12)
        badge_h = min(58, self.height() - 12)
        badge_rect = QRect(cx - badge_w // 2, cy - badge_h // 2, badge_w, badge_h)
        painter.setBrush(QColor(2, 6, 23, 210))
        painter.setPen(QPen(QColor("#facc15"), 1.5))
        painter.drawRoundedRect(badge_rect, 10.0, 10.0)
        painter.setFont(QFont(_rt.APP_FONT_FAMILY, 11, QFont.Weight.Bold))
        painter.setPen(QColor("#facc15"))
        painter.drawText(QRect(badge_rect.left(), badge_rect.top() + 6, badge_w, 24), Qt.AlignmentFlag.AlignCenter, "⚠️ [화면 일부 도난당함!]")
        painter.setFont(QFont(_rt.APP_FONT_FAMILY, 10, QFont.Weight.Medium))
        painter.setPen(QColor("#cbd5e1"))
        painter.drawText(QRect(badge_rect.left(), badge_rect.top() + 30, badge_w, 20), Qt.AlignmentFlag.AlignCenter, "뽕뽕이를 클릭해 복구하세요")
        painter.end()


class StolenPieceWidget(QWidget):
    """Floating card widget mounted on DesktopPetWindow showing captured screen content."""

    clicked = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(140, 90)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("🪟 들고 가는 화면 조각! 클릭해서 되찾으세요!")
        self._pixmap: Optional[QPixmap] = None
        self._scaled_pixmap: Optional[QPixmap] = None
        self.hide()

    def set_content(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        self._scaled_pixmap = pixmap.scaled(134, 84, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        if self._scaled_pixmap is None or self._scaled_pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        wobble_deg = math.sin(time.perf_counter() * 11.0) * 3.2
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(wobble_deg)
        painter.translate(-cx, -cy)
        card_rect = QRectF(3.0, 3.0, self.width() - 6.0, self.height() - 6.0)
        painter.setBrush(QColor(15, 23, 42, 135))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(card_rect.translated(1.5, 2.5), 9.0, 9.0)
        clip_path = QPainterPath()
        clip_path.addRoundedRect(card_rect, 9.0, 9.0)
        painter.save()
        painter.setClipPath(clip_path)
        px = card_rect.left() + (card_rect.width() - self._scaled_pixmap.width()) / 2.0
        py = card_rect.top() + (card_rect.height() - self._scaled_pixmap.height()) / 2.0
        painter.drawPixmap(int(px), int(py), self._scaled_pixmap)
        painter.restore()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(56, 189, 248, 230), 2.2))
        painter.drawRoundedRect(card_rect, 9.0, 9.0)
        stamp_rect = QRectF(card_rect.right() - 78.0, card_rect.top() + 4.0, 74.0, 20.0)
        painter.setBrush(QColor(239, 68, 68, 225))
        painter.setPen(QPen(QColor("#ffffff"), 1.0))
        painter.drawRoundedRect(stamp_rect, 5.0, 5.0)
        painter.setFont(QFont(_rt.GAME_DISPLAY_FONT_FAMILY, 9))
        painter.setPen(QColor("#ffffff"))
        painter.drawText(stamp_rect, Qt.AlignmentFlag.AlignCenter, "화면조각 🪟")
        painter.restore()
        painter.end()


class SpiderWebOverlay(QWidget):
    """Full-Monitor Transparent Click-Through Spider Web Overlay."""

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._hand_pt: Optional[QPointF] = None
        self._anchor_pt: Optional[QPointF] = None
        self._char_id: str = "ppong"
        self._sag_px: float = 0.0
        self._last_paint_time: float = 0.0
        self.hide()

    def set_web_line(
        self,
        avail: QRect,
        hand_global: QPointF,
        anchor_global: QPointF,
        char_id: str = "ppong",
        sag_px: float = 0.0,
    ) -> None:
        geom_changed = self.geometry() != avail
        if geom_changed:
            self.setGeometry(avail)
        self._hand_pt = QPointF(hand_global.x() - avail.left(), hand_global.y() - avail.top())
        self._anchor_pt = QPointF(anchor_global.x() - avail.left(), anchor_global.y() - avail.top())
        self._char_id = char_id
        self._sag_px = float(sag_px)
        was_visible = self.isVisible()
        if not was_visible:
            self.show()
        now = time.perf_counter()
        if geom_changed or not was_visible or (now - self._last_paint_time) >= 0.014:
            self._last_paint_time = now
            self.update()

    def paintEvent(self, _event) -> None:
        if self._hand_pt is None or self._anchor_pt is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p1 = self._hand_pt
        p2 = self._anchor_pt
        path = QPainterPath(p1)
        if abs(self._sag_px) > 0.4:
            mid = QPointF((p1.x() + p2.x()) * 0.5, (p1.y() + p2.y()) * 0.5 + self._sag_px)
            path.quadTo(mid, p2)
        else:
            path.lineTo(p2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(15, 23, 42, 76), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)
        painter.setPen(QPen(QColor(45, 55, 72, 212), 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)
        painter.setPen(QPen(QColor(148, 163, 184, 92), 0.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)
        painter.setBrush(QColor(30, 41, 59, 205))
        painter.setPen(QPen(QColor(100, 116, 139, 135), 0.9))
        painter.drawEllipse(p2, 2.8, 2.8)
        painter.end()


class DustBunnyWidget(QWidget):
    """Cute desktop dust-puff snack spawned when PC cleanup frees memory."""

    clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._freed_mb = 12.0
        self._label_txt = "💨 12MB"
        self.setFixedSize(96, 86)
        self.hide()

    def spawn_at(self, global_x: int, global_y: int, freed_mb: float) -> None:
        self._freed_mb = max(1.0, float(freed_mb))
        self._label_txt = f"먼지 {self._freed_mb:.0f}MB"
        size_px = int(max(78, min(116, 76 + self._freed_mb * 0.35)))
        self.setFixedSize(size_px, size_px - 8)
        self.move(int(global_x), int(global_y))
        self.show()
        self.raise_()
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        cx, cy = w * 0.5, h * 0.44
        r = min(w, h) * 0.28

        # Fluffy dust-puff cloud
        painter.setPen(QPen(QColor("#64748B"), 1.6))
        painter.setBrush(QColor(226, 232, 240, 242))
        for dx, dy, sr in ((-0.55, 0.12, 0.72), (0.55, 0.12, 0.72), (0.0, -0.35, 0.78), (0.0, 0.1, 1.0)):
            painter.drawEllipse(QPointF(cx + dx * r, cy + dy * r), r * sr, r * sr * 0.88)

        # Cute soot-sprite eyes
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1E293B"))
        painter.drawEllipse(QPointF(cx - r * 0.32, cy - r * 0.05), 3.2, 3.8)
        painter.drawEllipse(QPointF(cx + r * 0.32, cy - r * 0.05), 3.2, 3.8)

        pill = QRectF(4.0, h - 24.0, w - 8.0, 20.0)
        painter.setBrush(QColor(255, 253, 249, 245))
        painter.setPen(QPen(QColor("#DFCBB5"), 1.2))
        painter.drawRoundedRect(pill, 9.0, 9.0)
        painter.setFont(QFont(_rt.APP_FONT_FAMILY, 9, QFont.Weight.Bold))
        painter.setPen(QColor("#C85A32"))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, self._label_txt)
        painter.end()


DEFAULT_MAX_PERSISTENT_OVERLAYS = 2
ASMR_LAYERS: tuple[str, ...] = ("none", "rain_soft", "fireplace", "forest_wind", "cafe_hum")
_ASMR_LAYER_LABELS: dict[str, str] = {
    "none": "ASMR 끔",
    "rain_soft": "🌧️ 빗소리",
    "fireplace": "🔥 모닥불",
    "forest_wind": "🌲 숲바람",
    "cafe_hum": "☕ 카페",
}


def _load_v25_hud_defaults() -> dict[str, Any]:
    defaults = {
        "seeds_per_bonus_capsule": 180,
        "daily_bonus_capsule_cap": 3,
        "default_sfx_volume": 0.65,
        "default_asmr_volume": 0.35,
    }
    try:
        cfg_path = Path(getattr(_rt, "BASE_DIR", ".")) / "assets" / "data" / "fun_balance_v25.json"
        if cfg_path.exists():
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            inp = data.get("input_loop", {}) if isinstance(data, dict) else {}
            aud = data.get("audio", {}) if isinstance(data, dict) else {}
            defaults["seeds_per_bonus_capsule"] = max(1, int(inp.get("seeds_per_bonus_capsule", 180)))
            defaults["daily_bonus_capsule_cap"] = max(1, int(inp.get("daily_bonus_capsule_cap", 3)))
            defaults["default_sfx_volume"] = max(0.0, min(1.0, float(aud.get("default_sfx_volume", 0.65))))
            defaults["default_asmr_volume"] = max(0.0, min(1.0, float(aud.get("default_asmr_volume", 0.35))))
    except Exception:
        pass
    return defaults


class CompactFunHudOverlay(QWidget):
    """3-second-glance compact HUD: single seed/bonus-capsule gauge + 1-click mute + SFX/ASMR mini sliders."""

    MAX_PERSISTENT_OVERLAYS = DEFAULT_MAX_PERSISTENT_OVERLAYS

    mute_changed = pyqtSignal(bool)
    sfx_volume_changed = pyqtSignal(float)
    asmr_changed = pyqtSignal(str, float, bool)

    def __init__(
        self,
        pet_window: Optional[Any] = None,
        *,
        run_js: Optional[Callable[[str], None]] = None,
        always_on_top: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._pet = pet_window
        self._run_js_cb = run_js
        self._defaults = _load_v25_hud_defaults()
        self._seeds: int = 0
        self._threshold: int = int(self._defaults["seeds_per_bonus_capsule"])
        self._daily_count: int = 0
        self._daily_cap: int = int(self._defaults["daily_bonus_capsule_cap"])
        self._muted: bool = False
        self._sfx_volume: float = float(self._defaults["default_sfx_volume"])
        self._asmr_volume: float = float(self._defaults["default_asmr_volume"])
        self._asmr_layer: str = "none"
        self._bus_unsubs: list[Callable[[], None]] = []

        self._apply_window_flags(always_on_top)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedWidth(252)

        card = QFrame(self)
        card.setObjectName("CompactFunHudCard")
        card.setStyleSheet(
            "QFrame#CompactFunHudCard { background: rgba(15, 23, 42, 238); "
            "border: 1.5px solid rgba(148, 163, 184, 85); border-radius: 14px; }"
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        # 1. Single unified progress gauge (work seeds / next bonus capsule)
        self._seed_label = QLabel("", card)
        self._seed_label.setStyleSheet("color: #F8FAFC; font-size: 11px; font-weight: 700; background: transparent;")
        lay.addWidget(self._seed_label)

        self._seed_bar = QProgressBar(card)
        self._seed_bar.setTextVisible(False)
        self._seed_bar.setFixedHeight(8)
        self._seed_bar.setStyleSheet(
            "QProgressBar { background: #1E293B; border: none; border-radius: 4px; }"
            "QProgressBar::chunk { background: #34D399; border-radius: 4px; }"
        )
        lay.addWidget(self._seed_bar)

        # 2. 1-click mute + ASMR layer chip + SFX/ASMR mini sliders
        ctrl_row = QHBoxLayout()
        ctrl_row.setContentsMargins(0, 0, 0, 0)
        ctrl_row.setSpacing(6)

        self.mute_btn = QPushButton("🔊", card)
        self.mute_btn.setFixedSize(28, 24)
        self.mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mute_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.mute_btn.setToolTip("1-클릭 음소거 토글")
        self.mute_btn.setStyleSheet(
            "QPushButton { background: #283548; color: #F8FAFC; border: 1px solid rgba(255,255,255,0.14); "
            "border-radius: 8px; font-size: 12px; }"
            "QPushButton:hover { background: #334155; border-color: #38BDF8; }"
        )
        self.mute_btn.clicked.connect(self.toggle_mute)
        ctrl_row.addWidget(self.mute_btn)

        self.asmr_layer_btn = QPushButton(_ASMR_LAYER_LABELS[self._asmr_layer], card)
        self.asmr_layer_btn.setFixedHeight(24)
        self.asmr_layer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.asmr_layer_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.asmr_layer_btn.setStyleSheet(
            "QPushButton { background: #1E293B; color: #CBD5E1; border: 1px solid rgba(255,255,255,0.10); "
            "border-radius: 8px; padding: 0 7px; font-size: 10.5px; font-weight: 700; }"
            "QPushButton:hover { border-color: #38BDF8; color: #F8FAFC; }"
        )
        self.asmr_layer_btn.clicked.connect(self.cycle_asmr_layer)
        ctrl_row.addWidget(self.asmr_layer_btn)

        sfx_lbl = QLabel("SFX", card)
        sfx_lbl.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: 700; background: transparent;")
        ctrl_row.addWidget(sfx_lbl)

        self.sfx_slider = QSlider(Qt.Orientation.Horizontal, card)
        self.sfx_slider.setRange(0, 100)
        self.sfx_slider.setValue(int(round(self._sfx_volume * 100)))
        self.sfx_slider.setFixedWidth(44)
        self.sfx_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sfx_slider.valueChanged.connect(self._on_sfx_slider_changed)
        ctrl_row.addWidget(self.sfx_slider)

        asmr_lbl = QLabel("BG", card)
        asmr_lbl.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: 700; background: transparent;")
        ctrl_row.addWidget(asmr_lbl)

        self.asmr_slider = QSlider(Qt.Orientation.Horizontal, card)
        self.asmr_slider.setRange(0, 100)
        self.asmr_slider.setValue(int(round(self._asmr_volume * 100)))
        self.asmr_slider.setFixedWidth(44)
        self.asmr_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.asmr_slider.valueChanged.connect(self._on_asmr_slider_changed)
        ctrl_row.addWidget(self.asmr_slider)

        lay.addLayout(ctrl_row)

        self.update_seed_progress(0, self._threshold, 0, self._daily_cap)
        self.adjustSize()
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

    def sync_always_on_top(self, enabled: bool) -> None:
        was_vis = self.isVisible()
        self._apply_window_flags(enabled)
        if was_vis:
            self.show()

    def _invoke_js_bridge(self, fn_name: str, *args: Any) -> str:
        args_js = ", ".join(json.dumps(a, ensure_ascii=False) for a in args)
        script = f"typeof window.{fn_name} === 'function' && window.{fn_name}({args_js});"
        cb = self._run_js_cb
        if callable(cb):
            try:
                cb(script)
            except Exception:
                pass
            return script
        if self._pet is not None:
            run_js = getattr(self._pet, "_run_js", None)
            if callable(run_js):
                try:
                    run_js(script)
                    return script
                except Exception:
                    pass
            wv = getattr(self._pet, "web_view", None)
            if wv is not None and hasattr(wv, "page"):
                try:
                    wv.page().runJavaScript(script)
                except Exception:
                    pass
        return script

    def attach_event_bus(self, event_bus: Any) -> None:
        self.detach_event_bus()
        if event_bus is None or not hasattr(event_bus, "subscribe"):
            return

        def _on_seed(payload: dict[str, Any]) -> None:
            total = int(payload.get("total_seeds", self._seeds) or 0)
            self.update_seed_progress(total % max(1, self._threshold), self._threshold, self._daily_count, self._daily_cap)

        def _on_capsule(payload: dict[str, Any]) -> None:
            dc = int(payload.get("daily_count", self._daily_count) or 0)
            cap = int(payload.get("daily_cap", self._daily_cap) or self._daily_cap)
            self.update_seed_progress(0, self._threshold, dc, cap)

        self._bus_unsubs.append(event_bus.subscribe("v25.work_seed_earned", _on_seed))
        self._bus_unsubs.append(event_bus.subscribe("v25.bonus_capsule_ready", _on_capsule))

    def detach_event_bus(self) -> None:
        for unsub in self._bus_unsubs:
            try:
                unsub()
            except Exception:
                pass
        self._bus_unsubs.clear()

    def update_seed_progress(
        self,
        seeds: int,
        threshold: Optional[int] = None,
        daily_count: int = 0,
        daily_cap: Optional[int] = None,
    ) -> None:
        if threshold is not None:
            self._threshold = max(1, int(threshold))
        if daily_cap is not None:
            self._daily_cap = max(1, int(daily_cap))
        self._seeds = max(0, int(seeds))
        self._daily_count = max(0, int(daily_count))
        self._seed_bar.setRange(0, self._threshold)
        self._seed_bar.setValue(min(self._seeds, self._threshold))
        self._seed_label.setText(
            f"🌱 씨앗 {self._seeds}/{self._threshold} · 보너스 캡슐 {self._daily_count}/{self._daily_cap}"
        )

    def _push_audio_config(self) -> str:
        return self._invoke_js_bridge(
            "setAudioConfig",
            {
                "muted": self._muted,
                "sfxVolume": round(self._sfx_volume, 3),
                "asmrVolume": round(self._asmr_volume, 3),
            },
        )

    def _push_asmr_state(self) -> str:
        eff_vol = 0.0 if self._muted else round(self._asmr_volume, 3)
        enabled = (not self._muted) and (self._asmr_layer != "none") and (eff_vol > 0.0)
        self.asmr_changed.emit(self._asmr_layer, eff_vol, enabled)
        return self._invoke_js_bridge("setAsmrLayer", self._asmr_layer, eff_vol, enabled)

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        self.mute_btn.setText("🔇" if self._muted else "🔊")
        self.mute_changed.emit(self._muted)
        self._push_audio_config()
        self._push_asmr_state()
        if not self._muted and self._sfx_volume > 0.0:
            self._invoke_js_bridge("playJuiceSfx", "pet_tap", round(self._sfx_volume, 3))

    def toggle_mute(self) -> None:
        self.set_muted(not self._muted)

    def set_asmr_layer(self, layer_id: str) -> None:
        if layer_id not in ASMR_LAYERS:
            layer_id = "none"
        self._asmr_layer = layer_id
        self.asmr_layer_btn.setText(_ASMR_LAYER_LABELS[self._asmr_layer])
        self._push_asmr_state()

    def cycle_asmr_layer(self) -> None:
        idx = ASMR_LAYERS.index(self._asmr_layer) if self._asmr_layer in ASMR_LAYERS else 0
        self.set_asmr_layer(ASMR_LAYERS[(idx + 1) % len(ASMR_LAYERS)])

    def _on_sfx_slider_changed(self, value: int) -> None:
        self._sfx_volume = max(0.0, min(1.0, float(value) / 100.0))
        self.sfx_volume_changed.emit(self._sfx_volume)
        self._push_audio_config()
        if not self._muted and self._sfx_volume > 0.0:
            self._invoke_js_bridge("playJuiceSfx", "pet_tap", round(self._sfx_volume, 3))

    def _on_asmr_slider_changed(self, value: int) -> None:
        self._asmr_volume = max(0.0, min(1.0, float(value) / 100.0))
        self._push_audio_config()
        self._push_asmr_state()

    def closeEvent(self, event) -> None:
        self.detach_event_bus()
        super().closeEvent(event)
