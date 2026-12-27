"""
Visual 3D Alarm Dialog for Ppong-ppong-i Desktop Pet:
- Opens a frameless, high-fidelity 3D metallic alarm clock in the exact center of the screen.
- Features vibrating bells, sonic shockwave rings, stardust confetti, and audio chimes.
- Seamlessly communicates click actions via navigation interception ('alarm://dismiss', 'alarm://snooze').
- Provides instant text display via URL parameters and keyboard shortcuts (Esc/Enter/Space).
"""

from __future__ import annotations
import os
import sys
from urllib.parse import quote
from typing import Any, Optional
from PyQt6.QtCore import QEventLoop, QObject, QPoint, QRect, Qt, QTimer, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QKeyEvent, QPainter
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QDialog, QGraphicsDropShadowEffect, QPushButton, QWidget


class AlarmWebEnginePage(QWebEnginePage):
    """Intercepts custom 'alarm://' navigation requests for 100% reliable click feedback."""

    def __init__(self, dialog: "Visual3DAlarmDialog", parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._dialog = dialog

    def acceptNavigationRequest(
        self, url: QUrl, nav_type: QWebEnginePage.NavigationType, is_main_frame: bool
    ) -> bool:
        if url.scheme() == "alarm":
            action = url.host() or url.path().lstrip("/")
            if "dismiss" in action or "ok" in action:
                self._dialog.dismiss()
            elif "snooze" in action:
                self._dialog.snooze()
            elif "focus50" in action:
                self._dialog.trigger_focus_preset(50)
            elif "focus25" in action or "focus" in action:
                self._dialog.trigger_focus_preset(25)
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)


class Visual3DAlarmDialog(QDialog):
    snooze_clicked = pyqtSignal(str)  # label
    acknowledged = pyqtSignal(str, str)  # alarm_id, label
    focus_preset_selected = pyqtSignal(int)  # preset_min (25 or 50)

    def __init__(
        self,
        asset_server_port: int,
        label: str = "알람 시간이에요!",
        time_str: str = "",
        parent: Optional[QWidget] = None,
        alarm_id: str = "",
        alarm_manager: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self.alarm_id = str(alarm_id or "")
        self.label = label
        self.time_str = time_str
        self.asset_server_port = asset_server_port
        self._alarm_manager = alarm_manager
        self._acknowledged_emitted = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        self.setFixedSize(540, 480)

        # Center on primary desktop screen
        screen = QGuiApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            cx = avail.left() + (avail.width() - self.width()) // 2
            cy = avail.top() + (avail.height() - self.height()) // 2
            self.move(cx, cy)

        # WebEngine setup with dedicated AlarmWebEnginePage
        self.web_view = QWebEngineView(self)
        self.web_view.setGeometry(0, 0, self.width(), self.height())
        self.web_view.setStyleSheet("background: transparent;")

        page = AlarmWebEnginePage(self, self.web_view)
        page.setBackgroundColor(QColor(0, 0, 0, 0))
        settings = page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        self.web_view.setPage(page)

        self.web_view.page().loadFinished.connect(self._on_loaded)

        # Pass label and time directly in URL query params for instantaneous zero-latency display
        encoded_label = quote(self.label)
        encoded_time = quote(self.time_str)
        url = f"http://127.0.0.1:{self.asset_server_port}/alarm_3d.html?label={encoded_label}&time={encoded_time}"
        self.web_view.setUrl(QUrl(url))

        # Sleek Native Fallback Close Button in top-right corner
        self.close_btn = QPushButton("✕", self)
        self.close_btn.setGeometry(self.width() - 48, 22, 28, 28)
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(239, 68, 68, 0.75);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.25);
                border-radius: 14px;
                font-family: 'Pretendard', 'Malgun Gothic', sans-serif;
                font-size: 15px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 1.0);
                transform: scale(1.08);
            }
        """)
        self.close_btn.clicked.connect(self.dismiss)
        self.close_btn.raise_()

        # Body-Doubling Focus Session quick preset buttons (25m / 50m)
        preset_style = """
            QPushButton {
                background: rgba(15, 23, 42, 0.84);
                color: #e2e8f0;
                border: 1px solid rgba(56, 189, 248, 0.45);
                border-radius: 13px;
                font-family: 'Pretendard', 'Malgun Gothic', sans-serif;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: rgba(37, 99, 235, 0.92);
                color: #ffffff;
                border-color: #7dd3fc;
            }
        """
        self.btn_focus_25 = QPushButton("🎯 25분 집중", self)
        self.btn_focus_25.setGeometry(148, self.height() - 42, 114, 28)
        self.btn_focus_25.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_focus_25.setStyleSheet(preset_style)
        self.btn_focus_25.clicked.connect(lambda: self.trigger_focus_preset(25))
        self.btn_focus_25.raise_()

        self.btn_focus_50 = QPushButton("🔥 50분 집중", self)
        self.btn_focus_50.setGeometry(278, self.height() - 42, 114, 28)
        self.btn_focus_50.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_focus_50.setStyleSheet(preset_style)
        self.btn_focus_50.clicked.connect(lambda: self.trigger_focus_preset(50))
        self.btn_focus_50.raise_()

    def set_alarm_manager(self, alarm_manager: Any) -> None:
        self._alarm_manager = alarm_manager

    def trigger_focus_preset(self, preset_min: int = 25) -> int:
        preset = 50 if int(preset_min) >= 50 else 25
        self.focus_preset_selected.emit(preset)
        if self._alarm_manager is not None and hasattr(self._alarm_manager, "start_focus_session"):
            self._alarm_manager.start_focus_session(preset_min=preset)
        self.dismiss()
        return preset

    def _on_loaded(self, ok: bool) -> None:
        # Also run secondary JavaScript update in case page was cached
        safe_label = self.label.replace('"', '\\"').replace("'", "\\'").replace("\n", " ")
        safe_time = self.time_str.replace('"', '\\"').replace("'", "\\'")
        js = f"window.setAlarmDetails && window.setAlarmDetails('{safe_label}', '{safe_time}');"
        self.web_view.page().runJavaScript(js)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.dismiss()
        else:
            super().keyPressEvent(event)

    def dismiss(self) -> None:
        if not self._acknowledged_emitted:
            self._acknowledged_emitted = True
            self.acknowledged.emit(self.alarm_id, self.label)
        self.close()

    def snooze(self) -> None:
        self.snooze_clicked.emit(self.label)
        self.close()
