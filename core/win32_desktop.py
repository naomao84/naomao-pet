"""Win32 desktop inspection, DWM VSync clock, and privacy-safe global typing & click tracker."""

from __future__ import annotations

import ctypes
import json
import os
import sys
import time
from collections import deque
from ctypes import wintypes
from typing import Any, Optional

from PyQt6.QtCore import QObject, QPoint, QRect, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication, QLineEdit, QWidget

from core.state import AmbientCompanionState

_WIN32_CTYPES_CONFIGURED = False


def _configure_win32_ctypes() -> None:
    """Configures 64-bit safe argtypes/restype for Win32 HWND/HANDLE APIs."""
    global _WIN32_CTYPES_CONFIGURED
    if _WIN32_CTYPES_CONFIGURED or sys.platform != "win32":
        return
    try:
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u32.GetWindowLongW.restype = wintypes.LONG
        u32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
        u32.SetWindowLongW.restype = wintypes.LONG
        u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u32.FindWindowW.restype = wintypes.HWND
        u32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
        u32.FindWindowExW.restype = wintypes.HWND
        u32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u32.SendMessageW.restype = ctypes.c_ssize_t
        u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u32.GetWindowThreadProcessId.restype = wintypes.DWORD
        u32.ClientToScreen.argtypes = [wintypes.HWND, wintypes.LPVOID]
        u32.ClientToScreen.restype = wintypes.BOOL
        u32.GetForegroundWindow.argtypes = []
        u32.GetForegroundWindow.restype = wintypes.HWND
        u32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        u32.MonitorFromWindow.restype = wintypes.HMONITOR
        u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, wintypes.LPVOID]
        u32.GetMonitorInfoW.restype = wintypes.BOOL
        dwm = ctypes.windll.dwmapi
        dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD]
        dwm.DwmGetWindowAttribute.restype = ctypes.c_long

        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.VirtualAllocEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
        k32.VirtualAllocEx.restype = ctypes.c_uint64
        k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPCVOID, wintypes.LPVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        k32.ReadProcessMemory.restype = wintypes.BOOL
        k32.WriteProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.LPCVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        k32.WriteProcessMemory.restype = wintypes.BOOL
        k32.VirtualFreeEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD]
        k32.VirtualFreeEx.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
        _WIN32_CTYPES_CONFIGURED = True
    except Exception:
        pass


_configure_win32_ctypes()


class _RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [
        ("usUsagePage", wintypes.USHORT),
        ("usUsage", wintypes.USHORT),
        ("dwFlags", wintypes.DWORD),
        ("hwndTarget", wintypes.HWND),
    ]


class _RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD),
        ("dwSize", wintypes.DWORD),
        ("hDevice", wintypes.HANDLE),
        ("wParam", wintypes.WPARAM),
    ]


class _RAWKEYBOARD(ctypes.Structure):
    _fields_ = [
        ("MakeCode", wintypes.USHORT),
        ("Flags", wintypes.USHORT),
        ("Reserved", wintypes.USHORT),
        ("VKey", wintypes.USHORT),
        ("Message", wintypes.UINT),
        ("ExtraInformation", wintypes.ULONG),
    ]


class _RAWMOUSE_BUTTONS(ctypes.Structure):
    _fields_ = [
        ("usButtonFlags", wintypes.USHORT),
        ("usButtonData", wintypes.USHORT),
    ]


class _RAWMOUSE_UNION(ctypes.Union):
    _fields_ = [
        ("ulButtons", wintypes.ULONG),
        ("s", _RAWMOUSE_BUTTONS),
    ]


class _RAWMOUSE(ctypes.Structure):
    _fields_ = [
        ("usFlags", wintypes.USHORT),
        ("u", _RAWMOUSE_UNION),
        ("ulRawButtons", wintypes.ULONG),
        ("lLastX", wintypes.LONG),
        ("lLastY", wintypes.LONG),
        ("ulExtraInformation", wintypes.ULONG),
    ]


class _RAWINPUT_KB(ctypes.Structure):
    _fields_ = [
        ("header", _RAWINPUTHEADER),
        ("keyboard", _RAWKEYBOARD),
    ]


class _RAWINPUT_MOUSE(ctypes.Structure):
    _fields_ = [
        ("header", _RAWINPUTHEADER),
        ("mouse", _RAWMOUSE),
    ]


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def set_window_click_through(hwnd: int, enable: bool) -> bool:
    """Applies or clears Win32 WS_EX_TRANSPARENT so empty/ghost pixels pass clicks cleanly."""
    try:
        _configure_win32_ctypes()
        u32 = ctypes.windll.user32
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        cur_style = u32.GetWindowLongW(int(hwnd), GWL_EXSTYLE)
        new_style = (cur_style | WS_EX_LAYERED | WS_EX_TRANSPARENT) if enable else (cur_style & ~WS_EX_TRANSPARENT)
        u32.SetWindowLongW(int(hwnd), GWL_EXSTYLE, new_style)
        return True
    except Exception:
        return False


def parse_hotkey_spec(spec: str) -> tuple[int, int]:
    """Parses hotkey strings like 'Alt+Shift+H' into Win32 RegisterHotKey (fsModifiers, vk)."""
    mod_map = {"ALT": 0x0001, "CTRL": 0x0002, "CONTROL": 0x0002, "SHIFT": 0x0004, "WIN": 0x0008}
    special_vk = {
        "SPACE": 0x20, "ESC": 0x1B, "TAB": 0x09, "ENTER": 0x0D,
        "H": ord("H"), "G": ord("G"), "Z": ord("Z"),
    }
    mods = 0x4000  # MOD_NOREPEAT
    vk = 0
    for raw_tok in str(spec or "").replace(" ", "").split("+"):
        tok = raw_tok.upper()
        if not tok:
            continue
        if tok in mod_map:
            mods |= mod_map[tok]
        elif len(tok) == 1 and ("A" <= tok <= "Z" or "0" <= tok <= "9"):
            vk = ord(tok)
        elif tok.startswith("F") and tok[1:].isdigit():
            f_num = int(tok[1:])
            if 1 <= f_num <= 12:
                vk = 0x6F + f_num
        elif tok in special_vk:
            vk = special_vk[tok]
    if vk == 0 or mods == 0x4000:
        return (0x0001 | 0x0004 | 0x4000, ord("H"))
    return (mods, vk)


def _get_window_class_name(hwnd: int) -> str:
    try:
        buf = ctypes.create_unicode_buffer(128)
        ctypes.windll.user32.GetClassNameW(wintypes.HWND(hwnd), buf, 128)
        return buf.value
    except Exception:
        return ""


def _get_window_pid(hwnd: int) -> int:
    try:
        pid = wintypes.DWORD(0)
        ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0


def get_window_frame_rect(hwnd: int) -> Optional[tuple[QRect, bool, bool]]:
    """Returns (frame_QRect, is_minimized, is_maximized) for a Win32 HWND, or None if invalid/hidden."""
    try:
        u32 = ctypes.windll.user32
        h = wintypes.HWND(hwnd)
        if not u32.IsWindow(h) or not u32.IsWindowVisible(h):
            return None
        is_iconic = bool(u32.IsIconic(h))
        is_zoomed = bool(u32.IsZoomed(h))
        rect = wintypes.RECT()
        ok = False
        try:
            dwm = ctypes.windll.dwmapi
            # DWMWA_EXTENDED_FRAME_BOUNDS = 9
            hr = int(dwm.DwmGetWindowAttribute(h, 9, ctypes.byref(rect), ctypes.sizeof(rect)))
            ok = hr == 0
        except Exception:
            ok = False
        if not ok:
            ok = bool(u32.GetWindowRect(h, ctypes.byref(rect)))
        if not ok:
            return None
        qrect = QRect(rect.left, rect.top, max(0, rect.right - rect.left), max(0, rect.bottom - rect.top))
        return (qrect, is_iconic, is_zoomed)
    except Exception:
        return None


def is_foreground_fullscreen(exclude_pids: Optional[set[int]] = None) -> bool:
    """Detects whether a non-shell, non-self foreground window covers an entire monitor."""
    try:
        u32 = ctypes.windll.user32
        hwnd = int(u32.GetForegroundWindow() or 0)
        if not hwnd:
            return False
        pid = _get_window_pid(hwnd)
        if exclude_pids and pid in exclude_pids:
            return False
        if pid == os.getpid():
            return False
        cls_name = _get_window_class_name(hwnd)
        if cls_name in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"}:
            return False
        info = get_window_frame_rect(hwnd)
        if info is None:
            return False
        wrect, is_iconic, _ = info
        if is_iconic or wrect.width() < 320 or wrect.height() < 240:
            return False
        hmon = u32.MonitorFromWindow(wintypes.HWND(hwnd), 2)
        if not hmon:
            return False
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if not u32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return False
        mr = mi.rcMonitor
        mon_w = mr.right - mr.left
        mon_h = mr.bottom - mr.top
        return (
            wrect.left() <= mr.left + 2
            and wrect.top() <= mr.top + 2
            and wrect.width() >= mon_w - 4
            and wrect.height() >= mon_h - 4
        )
    except Exception:
        return False


def get_perchable_foreground_window(
    avail_rect: QRect,
    exclude_pids: Optional[set[int]] = None,
) -> Optional[tuple[int, QRect]]:
    """Returns (hwnd, QRect) if foreground window has a visible non-maximized top edge suitable for perching."""
    try:
        u32 = ctypes.windll.user32
        hwnd = int(u32.GetForegroundWindow() or 0)
        if not hwnd:
            return None
        pid = _get_window_pid(hwnd)
        if pid == os.getpid() or (exclude_pids and pid in exclude_pids):
            return None
        cls_name = _get_window_class_name(hwnd)
        if cls_name in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}:
            return None
        info = get_window_frame_rect(hwnd)
        if info is None:
            return None
        wrect, is_iconic, is_zoomed = info
        if is_iconic or is_zoomed:
            return None
        if wrect.width() < 300 or wrect.height() < 160:
            return None
        if wrect.top() < avail_rect.top() + 80 or wrect.top() > avail_rect.bottom() - 150:
            return None
        return (hwnd, wrect)
    except Exception:
        return None


def get_active_typing_caret_point() -> Optional[QPoint]:
    """Returns the screen coordinate of the active OS text caret if available."""
    try:
        u32 = ctypes.windll.user32
        gti = _GUITHREADINFO()
        gti.cbSize = ctypes.sizeof(_GUITHREADINFO)
        if not u32.GetGUIThreadInfo(0, ctypes.byref(gti)):
            return None
        hwnd_caret = gti.hwndCaret or gti.hwndFocus
        if not hwnd_caret:
            return None
        if gti.hwndCaret:
            pt = wintypes.POINT(gti.rcCaret.left, gti.rcCaret.top)
            if u32.ClientToScreen(gti.hwndCaret, ctypes.byref(pt)):
                return QPoint(pt.x, pt.y)
        return None
    except Exception:
        return None


class DwmVSyncClock(QThread):
    """Hardware DWM VSync frame clock via dwmapi.DwmFlush with QTimer fallback."""

    vsync_tick = pyqtSignal()
    fallback_needed = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._stop_requested = False
        self._tick_pending = False
        self._tick_pending_since = 0.0

    def mark_tick_handled(self) -> None:
        self._tick_pending = False

    def stop_clock(self) -> None:
        self._stop_requested = True
        self.quit()
        if not self.wait(1000):
            self.setParent(None)

    def run(self) -> None:
        try:
            dwmflush = ctypes.windll.dwmapi.DwmFlush
        except Exception:
            self.fallback_needed.emit()
            return

        prev_t = time.perf_counter()
        bad_streak = 0
        while not self._stop_requested:
            try:
                hr = int(dwmflush())
            except Exception:
                hr = -1
            if self._stop_requested:
                break
            now = time.perf_counter()
            elapsed = now - prev_t
            prev_t = now
            if hr != 0 or elapsed < 0.003:
                bad_streak += 1
                if bad_streak >= 5:
                    self.fallback_needed.emit()
                    return
                self.msleep(16)
                continue
            bad_streak = 0
            if self._tick_pending and (now - self._tick_pending_since) > 0.5:
                self._tick_pending = False
            if not self._tick_pending:
                self._tick_pending = True
                self._tick_pending_since = now
                self.vsync_tick.emit()


class AnonymousInputCounter:
    """Privacy-safe 1-second bucket input counter (NFR-01 / REQ-01.1 / REQ-10.2).

    NEVER reads, accepts, logs, or stores key characters, virtual-key strings, or window text.
    Only aggregates (key_count, click_count, avg_interval_ms) per 1s bucket with < 0.5ms overhead
    and publishes `v25.input_pulse` on an attached GameEventBus.
    """

    __slots__ = (
        "_bucket_sec",
        "_event_bus",
        "_bucket_start",
        "_key_count",
        "_click_count",
        "_last_event_ts",
        "_interval_sum_ms",
        "_interval_samples",
    )

    def __init__(self, bucket_sec: float = 1.0, event_bus: Optional[Any] = None) -> None:
        self._bucket_sec: float = max(0.1, min(60.0, float(bucket_sec)))
        self._event_bus: Optional[Any] = event_bus
        self._bucket_start: float = 0.0
        self._key_count: int = 0
        self._click_count: int = 0
        self._last_event_ts: float = 0.0
        self._interval_sum_ms: float = 0.0
        self._interval_samples: int = 0

    def attach_event_bus(self, event_bus: Optional[Any]) -> None:
        self._event_bus = event_bus

    def _record_event_ts(self, ts: float) -> None:
        if self._bucket_start <= 0.0:
            self._bucket_start = ts
        if self._last_event_ts > 0.0:
            dt_ms = (ts - self._last_event_ts) * 1000.0
            if 0.0 <= dt_ms <= 60_000.0:
                self._interval_sum_ms += dt_ms
                self._interval_samples += 1
        self._last_event_ts = ts

    def record_key(self, ts: Optional[float] = None) -> None:
        """Records a single anonymous keystroke rising edge (no key identity accepted)."""
        now = time.perf_counter() if ts is None else float(ts)
        self._record_event_ts(now)
        self._key_count += 1

    def record_click(self, ts: Optional[float] = None) -> None:
        """Records a single anonymous mouse-click rising edge (no coordinates accepted)."""
        now = time.perf_counter() if ts is None else float(ts)
        self._record_event_ts(now)
        self._click_count += 1

    def flush_bucket(self, now_ts: Optional[float] = None, force: bool = False) -> Optional[dict[str, Any]]:
        """Flushes the current 1s bucket and emits `v25.input_pulse` if non-empty."""
        now = time.perf_counter() if now_ts is None else float(now_ts)
        kc = self._key_count
        cc = self._click_count
        if not force and kc <= 0 and cc <= 0:
            return None
        if not force and self._bucket_start > 0.0 and (now - self._bucket_start) < self._bucket_sec:
            return None

        window_sec = self._bucket_sec
        if self._bucket_start > 0.0 and now > self._bucket_start:
            window_sec = max(0.1, min(60.0, now - self._bucket_start))
        avg_ms = round(self._interval_sum_ms / self._interval_samples, 3) if self._interval_samples > 0 else 0.0

        self._key_count = 0
        self._click_count = 0
        self._interval_sum_ms = 0.0
        self._interval_samples = 0
        self._bucket_start = now

        wall_ts = float(time.time())
        bucket = {
            "key_count": kc,
            "click_count": cc,
            "avg_interval_ms": avg_ms,
            "window_sec": round(window_sec, 3),
            "ts": wall_ts,
        }
        if self._event_bus is not None and (kc > 0 or cc > 0) and hasattr(self._event_bus, "publish"):
            self._event_bus.publish(
                "v25.input_pulse",
                {
                    "clicks": min(5000, cc),
                    "keys": min(5000, kc),
                    "window_sec": round(window_sec, 3),
                    "ts": wall_ts,
                },
            )
        return bucket


class GlobalTypingTracker(QWidget):
    """Privacy-safe global OS keystroke & mouse-click counter.
    NEVER stores, logs, or transmits any key identity, character, or click coordinate —
    counts rising edges only to drive ambient rhythm & focus milestones."""

    activity_flushed = pyqtSignal(dict)
    ghost_hotkey_pressed = pyqtSignal()
    session_lock_changed = pyqtSignal(bool)

    _GHOST_HOTKEY_ID = 0x7701

    def __init__(
        self,
        state: AmbientCompanionState,
        pets: Optional[list] = None,
        parent: Optional[QWidget] = None,
        event_bus: Optional[Any] = None,
    ) -> None:
        super().__init__(parent if isinstance(parent, QWidget) else None)
        self._state = state
        self._pets: list = list(pets or [])
        self.anon_counter = AnonymousInputCounter(bucket_sec=1.0, event_bus=event_bus)
        self._pending_keys = 0
        self._pending_clicks = 0
        self._sec_bucket = int(time.perf_counter())
        self._sec_count = 0
        self._recent_ts: deque[float] = deque()
        self._last_input_ts: float = 0.0
        self._last_flush_ts: float = time.perf_counter()
        self._raw_input_ok = False
        self._prev_vk_down: set[int] = set()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setFixedSize(1, 1)
        self.move(-32000, -32000)
        self.setWindowOpacity(0.0)
        try:
            u32 = ctypes.windll.user32
            u32.RegisterRawInputDevices.argtypes = [ctypes.c_void_p, wintypes.UINT, wintypes.UINT]
            u32.RegisterRawInputDevices.restype = wintypes.BOOL
            u32.GetRawInputData.argtypes = [
                wintypes.HANDLE,
                wintypes.UINT,
                wintypes.LPVOID,
                ctypes.POINTER(wintypes.UINT),
                wintypes.UINT,
            ]
            u32.GetRawInputData.restype = wintypes.UINT
            hwnd = int(self.winId())
            devs = (_RAWINPUTDEVICE * 2)(
                _RAWINPUTDEVICE(0x01, 0x06, 0x00000100, wintypes.HWND(hwnd)),  # Keyboard
                _RAWINPUTDEVICE(0x01, 0x02, 0x00000100, wintypes.HWND(hwnd)),  # Mouse
            )
            self._raw_input_ok = bool(u32.RegisterRawInputDevices(ctypes.byref(devs), 2, ctypes.sizeof(_RAWINPUTDEVICE)))
        except Exception:
            self._raw_input_ok = False

        self._poll_timer = None
        if not self._raw_input_ok:
            self._poll_timer = QTimer(self)
            self._poll_timer.setInterval(30)
            self._poll_timer.timeout.connect(self._poll_async_key_fallback)
            self._poll_timer.start()

        self._flush_timer = QTimer(self)
        self._flush_timer.setInterval(2000)
        self._flush_timer.timeout.connect(self.flush_now)
        self._flush_timer.start()

        self._ghost_hotkey_registered = False
        self._session_notif_registered = False
        try:
            hwnd_s = int(self.winId())
            if ctypes.windll.wtsapi32.WTSRegisterSessionNotification(wintypes.HWND(hwnd_s), 0):
                self._session_notif_registered = True
        except Exception:
            self._session_notif_registered = False

    def register_ghost_hotkey(self, spec: str = "Alt+Shift+H") -> bool:
        self.unregister_ghost_hotkey()
        mods, vk = parse_hotkey_spec(spec)
        try:
            hwnd = int(self.winId())
            ok = bool(ctypes.windll.user32.RegisterHotKey(wintypes.HWND(hwnd), self._GHOST_HOTKEY_ID, mods, vk))
            self._ghost_hotkey_registered = ok
            return ok
        except Exception:
            self._ghost_hotkey_registered = False
            return False

    def unregister_ghost_hotkey(self) -> None:
        if not self._ghost_hotkey_registered:
            return
        try:
            ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(int(self.winId())), self._GHOST_HOTKEY_ID)
        except Exception:
            pass
        self._ghost_hotkey_registered = False

    def attach_event_bus(self, event_bus: Optional[Any]) -> None:
        self.anon_counter.attach_event_bus(event_bus)

    @property
    def last_input_time(self) -> float:
        return self._last_input_ts

    def _increment_key_edge(self) -> None:
        now = time.perf_counter()
        self._last_input_ts = now
        self.anon_counter.record_key(now)
        sec = int(now)
        if sec != self._sec_bucket:
            self._sec_bucket = sec
            self._sec_count = 0
        if self._sec_count >= 22:
            return
        self._sec_count += 1
        self._pending_keys += 1
        self._recent_ts.append(now)

    def _increment_click_edge(self) -> None:
        now = time.perf_counter()
        self._last_input_ts = now
        self.anon_counter.record_click(now)
        self._pending_clicks += 1
        self._recent_ts.append(now)

    def _try_dispatch_raw_hotkey(self, vk: int) -> None:
        """Dispatches pet hotkeys when radial menu is open, pet is hovered, or recently selected."""
        if vk in (0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):
            return
        try:
            u32 = ctypes.windll.user32
            ctrl_down = bool(u32.GetAsyncKeyState(0x11) & 0x8000)
            shift_down = bool(u32.GetAsyncKeyState(0x10) & 0x8000)
            alt_down = bool(u32.GetAsyncKeyState(0x12) & 0x8000)
            if alt_down:
                return

            focus_w = QApplication.focusWidget()
            is_text_input = isinstance(focus_w, QLineEdit)

            target_pet = None
            menu_open = False
            cursor_global = QCursor.pos()
            hovered_pet = None
            for p in self._pets:
                if hasattr(p, "is_popup_menu_open") and p.is_popup_menu_open():
                    target_pet = p
                    menu_open = True
                if p.isVisible():
                    lp = p.mapFromGlobal(cursor_global)
                    if 0 <= lp.x() < p.width() and 0 <= lp.y() < p.height() and p._is_point_on_character(lp.x(), lp.y(), pad=18):
                        hovered_pet = p

            app_active = QApplication.activeWindow() is not None
            # Never hijack keys when another OS app owns focus unless menu is open or pet is hovered
            if not (menu_open or hovered_pet is not None or app_active):
                return

            if target_pet is None:
                if hovered_pet is not None:
                    target_pet = hovered_pet
                elif app_active and self._pets:
                    coord = getattr(self._pets[0], "coordinator", None)
                    sel = getattr(coord, "selected_pet", None) if coord is not None else None
                    if sel in self._pets and sel.isVisible():
                        target_pet = sel
                    else:
                        target_pet = self._pets[0]

            if target_pet is None:
                return

            if hasattr(target_pet, "dispatch_pet_hotkey"):
                target_pet.dispatch_pet_hotkey(vk, ctrl=ctrl_down, shift=shift_down, is_text_input=is_text_input)
        except Exception:
            pass

    def _poll_async_key_fallback(self) -> None:
        try:
            u32 = ctypes.windll.user32
            for vk in (0x01, 0x02, 0x08, 0x0D, 0x1B, 0x20, *range(0x30, 0x3A), *range(0x41, 0x5B), *range(0xBA, 0xC1), 0xBB, 0xBD):
                down = bool(u32.GetAsyncKeyState(vk) & 0x8000)
                if down and vk not in self._prev_vk_down:
                    self._prev_vk_down.add(vk)
                    if vk in (0x01, 0x02):
                        self._increment_click_edge()
                    else:
                        self._increment_key_edge()
                        self._try_dispatch_raw_hotkey(vk)
                elif not down and vk in self._prev_vk_down:
                    self._prev_vk_down.discard(vk)
        except Exception:
            pass

    def nativeEvent(self, eventType, message):
        try:
            if bytes(eventType) == b"windows_generic_MSG":
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312 and int(msg.wParam) == self._GHOST_HOTKEY_ID:  # WM_HOTKEY
                    self.ghost_hotkey_pressed.emit()
                    return (True, 0)
                if msg.message == 0x02B1:  # WM_WTSSESSION_CHANGE
                    if int(msg.wParam) == 7:  # WTS_SESSION_LOCK
                        self.session_lock_changed.emit(True)
                    elif int(msg.wParam) == 8:  # WTS_SESSION_UNLOCK
                        self.session_lock_changed.emit(False)
                if self._raw_input_ok and msg.message == 0x00FF:  # WM_INPUT
                    hdr = _RAWINPUTHEADER()
                    sz = wintypes.UINT(ctypes.sizeof(_RAWINPUT_KB))
                    raw_kb = _RAWINPUT_KB()
                    res = ctypes.windll.user32.GetRawInputData(
                        wintypes.HANDLE(msg.lParam),
                        0x10000003,
                        ctypes.byref(raw_kb),
                        ctypes.byref(sz),
                        ctypes.sizeof(_RAWINPUTHEADER),
                    )
                    if res != 0xFFFFFFFF:
                        if raw_kb.header.dwType == 1:  # RIM_TYPEKEYBOARD
                            if (raw_kb.keyboard.Flags & 0x01) == 0:
                                self._increment_key_edge()
                                self._try_dispatch_raw_hotkey(int(raw_kb.keyboard.VKey))
                        elif raw_kb.header.dwType == 0:  # RIM_TYPEMOUSE
                            sz_m = wintypes.UINT(ctypes.sizeof(_RAWINPUT_MOUSE))
                            raw_m = _RAWINPUT_MOUSE()
                            res_m = ctypes.windll.user32.GetRawInputData(
                                wintypes.HANDLE(msg.lParam),
                                0x10000003,
                                ctypes.byref(raw_m),
                                ctypes.byref(sz_m),
                                ctypes.sizeof(_RAWINPUTHEADER),
                            )
                            if res_m != 0xFFFFFFFF:
                                bf = int(raw_m.mouse.u.s.usButtonFlags)
                                # RI_MOUSE_LEFT_BUTTON_DOWN = 0x0001, RI_MOUSE_RIGHT_BUTTON_DOWN = 0x0004
                                if bf & (0x0001 | 0x0004):
                                    self._increment_click_edge()
        except Exception:
            pass
        return (False, 0)

    def flush_now(self) -> Optional[dict]:
        now = time.perf_counter()
        self.anon_counter.flush_bucket(now, force=True)
        dt_flush = max(0.0, min(10.0, now - self._last_flush_ts))
        self._last_flush_ts = now
        while self._recent_ts and (now - self._recent_ts[0]) > 60.0:
            self._recent_ts.popleft()
        live_cpm = len(self._recent_ts)
        dk = self._pending_keys
        dc = self._pending_clicks
        self._pending_keys = 0
        self._pending_clicks = 0

        active_sec = dt_flush if (self._last_input_ts > 0 and (now - self._last_input_ts) <= 45.0) else 0.0
        if dk <= 0 and dc <= 0 and active_sec <= 0.0:
            prev_cpm = getattr(self, "_last_synced_cpm", -1)
            self._state.live_cpm = live_cpm
            if live_cpm != prev_cpm:
                self._last_synced_cpm = live_cpm
                typing_payload = json.dumps(self._state.typing_bonuses(), ensure_ascii=False)
                for p in self._pets:
                    if getattr(p, "_web_ready", False):
                        p._run_js(f"typeof window.syncTypingHudPulse === 'function' && window.syncTypingHudPulse({typing_payload});")
                    hub = getattr(p, "ambient_hub", None) or getattr(p, "rpg_hub", None)
                    if hub is not None and hub.isVisible():
                        hub.refresh_ui()
            return None

        self._last_synced_cpm = live_cpm
        res = self._state.record_activity(keystrokes=dk, clicks=dc, active_seconds=active_sec, live_cpm=live_cpm)
        now_t = time.perf_counter()
        if res.get("leveled_up") or res.get("unlocks") or (now_t - getattr(self, "_last_disk_save_t", 0.0)) >= 30.0:
            self._last_disk_save_t = now_t
            self._state.save()
        typing_payload = json.dumps(self._state.typing_bonuses(), ensure_ascii=False)
        for p in self._pets:
            if getattr(p, "_web_ready", False):
                p._run_js(f"typeof window.syncTypingHudPulse === 'function' && window.syncTypingHudPulse({typing_payload});")
            hub = getattr(p, "ambient_hub", None) or getattr(p, "rpg_hub", None)
            if hub is not None and hub.isVisible():
                hub.refresh_ui()

        if res.get("leveled_up"):
            banner = f"⌨️ 타이핑 리듬 Lv.{res['new_level']} [{res['rank_title']}] 달성!! ✨"
            for p in self._pets[:1]:
                if hasattr(p, "speech_bubble"):
                    p.speech_bubble.show_message(banner, duration_ms=5000)
        elif res.get("unlocks"):
            u_txt = res["unlocks"][-1]
            for p in self._pets[:1]:
                if hasattr(p, "speech_bubble"):
                    p.speech_bubble.show_message(f"🎯 {u_txt}", duration_ms=4800)
                if hasattr(p, "sync_appearance_to_js"):
                    p.sync_appearance_to_js()

        self.activity_flushed.emit({"keys": dk, "clicks": dc, "live_cpm": live_cpm, "res": res})
        return res

    def stop(self) -> None:
        self.unregister_ghost_hotkey()
        if self._session_notif_registered:
            try:
                ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(wintypes.HWND(int(self.winId())))
            except Exception:
                pass
            self._session_notif_registered = False
        if self._poll_timer is not None:
            self._poll_timer.stop()
        self._flush_timer.stop()
        self.flush_now()


def read_win32_desktop_listview_positions(avail: QRect) -> dict[str, tuple[float, float]]:
    """Reads real icon screen positions (nx, ny) from Windows Explorer's Desktop SysListView32."""
    positions: dict[str, tuple[float, float]] = {}
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        progman = user32.FindWindowW("Progman", None)
        defview = user32.FindWindowExW(progman, 0, "SHELLDLL_DefView", None) if progman else 0
        if not defview:
            w = 0
            while True:
                w = user32.FindWindowExW(0, w, "WorkerW", None)
                if not w:
                    break
                dv = user32.FindWindowExW(w, 0, "SHELLDLL_DefView", None)
                if dv:
                    defview = dv
                    break
        hwnd_lv = user32.FindWindowExW(defview, 0, "SysListView32", None) if defview else 0
        if not hwnd_lv:
            return positions

        count = int(user32.SendMessageW(hwnd_lv, 0x1004, 0, 0))
        if count <= 0 or count > 250:
            return positions

        _configure_win32_ctypes()
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd_lv, ctypes.byref(pid))
        if not pid.value:
            return positions

        h_proc = kernel32.OpenProcess(0x0008 | 0x0010 | 0x0020, False, pid.value)
        if not h_proc:
            return positions

        class _POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class _LVITEMW64(ctypes.Structure):
            _fields_ = [
                ("mask", ctypes.c_uint),
                ("iItem", ctypes.c_int),
                ("iSubItem", ctypes.c_int),
                ("state", ctypes.c_uint),
                ("stateMask", ctypes.c_uint),
                ("_pad0", ctypes.c_uint),
                ("pszText", ctypes.c_uint64),
                ("cchTextMax", ctypes.c_int),
                ("iImage", ctypes.c_int),
            ]

        remote_mem = kernel32.VirtualAllocEx(h_proc, None, 2048, 0x1000 | 0x2000, 0x04)
        if not remote_mem:
            kernel32.CloseHandle(h_proc)
            return positions

        sw = max(800.0, float(avail.width()))
        sh = max(600.0, float(avail.height()))
        try:
            pt_local = _POINT()
            text_buf = ctypes.create_unicode_buffer(260)
            bytes_read = ctypes.c_size_t(0)
            remote_text_ptr = remote_mem + 256
            for i in range(min(count, 60)):
                if not user32.SendMessageW(hwnd_lv, 0x1010, i, int(remote_mem)):
                    continue
                kernel32.ReadProcessMemory(h_proc, ctypes.c_void_p(remote_mem), ctypes.byref(pt_local), ctypes.sizeof(pt_local), ctypes.byref(bytes_read))
                user32.ClientToScreen(hwnd_lv, ctypes.byref(pt_local))
                lvi = _LVITEMW64(mask=0x0001, iItem=i, iSubItem=0, pszText=remote_text_ptr, cchTextMax=250)
                kernel32.WriteProcessMemory(h_proc, ctypes.c_void_p(remote_mem), ctypes.byref(lvi), ctypes.sizeof(lvi), ctypes.byref(bytes_read))
                if int(user32.SendMessageW(hwnd_lv, 0x1073, i, int(remote_mem))) <= 0:
                    continue
                kernel32.ReadProcessMemory(h_proc, ctypes.c_void_p(remote_text_ptr), text_buf, 500, ctypes.byref(bytes_read))
                raw_label = text_buf.value.strip()
                if not raw_label:
                    continue
                nx = (float(pt_local.x + 38 - avail.left()) / sw)
                ny = 1.0 - (float(pt_local.y + 38 - avail.top()) / sh)
                if 0.02 <= nx <= 0.96 and 0.04 <= ny <= 0.96:
                    positions[raw_label.lower()] = (round(nx, 4), round(ny, 4))
        finally:
            kernel32.VirtualFreeEx(h_proc, ctypes.c_void_p(remote_mem), 0, 0x8000)
            kernel32.CloseHandle(h_proc)
    except Exception:
        pass
    return positions
