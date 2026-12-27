#!/usr/bin/env python3
"""
Ppong-ppong-i: 3D Desktop AI Pet Application
============================================
Tech Stack:
  - Python 3.10+ & PyQt6 (Frameless Translucent Overlay + QWebEngineView)
  - Three.js + GLTFLoader (Skeletal AnimationMixer, crossFadeTo, Head/Neck Cursor Tracking)
  - Asynchronous QThread OpenAI-Compatible Local LLM Client (llama-server / Ollama)
"""

from __future__ import annotations

import os
import sys
import json
import time
import math
import random
import subprocess
from collections import deque
from pathlib import Path
from typing import Optional
import ctypes

from system_cleaner import clean_pc_environment
from alarm_service import AlarmManager
from alarm_dialog import Visual3DAlarmDialog
from alarm_manager_dialog import AlarmManagerDialog
from workday_cairn import CarriedStoneWidget, WorkdayCairnManager
from pet_interactive_ai import (
    COOP_HOBBY_CATALOG,
    DUAL_SPORTS_CATALOG,
    SNACK_CATALOG,
    CarriedFolderWidget,
    DesktopSnackWidget,
    PetContextualDialogueEngine,
    SportsBallOverlayWidget,
)

# Configure Chromium flags BEFORE importing QtWebEngineWidgets / creating QApplication
_CHROMIUM_FLAGS = (
    "--no-sandbox "
    "--default-background-color=00000000 "
    "--allow-file-access-from-files "
    "--autoplay-policy=no-user-gesture-required "
    "--disable-features=Translate "
    "--enable-gpu-rasterization "
    "--renderer-process-limit=1 "
    "--js-flags=--max-old-space-size=128 "
    "--disable-background-networking "
    "--disable-sync "
    "--disable-extensions"
)
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", _CHROMIUM_FLAGS)

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QCursor,
    QFont,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QSystemTrayIcon,
    QWidget,
)

from outlook_service import OutlookAIAssistantService, OutlookEmailItem
from outlook_hud import OutlookHUDDrawer
from chat_window import FloatingChatWindow, launch_gemini_app_window
from radial_menu import RadialFloatingMenu

from core import runtime as _rt
from core.runtime import (
    APP_DIR,
    BUNDLE_DIR,
    CONFIG_FILE_PATH,
    DATA_DIR,
    LocalAssetServer,
    get_windows_startup_command,
    is_windows_startup_enabled,
    load_app_fonts,
    set_windows_startup_enabled,
)
from core.state import (
    LOCOMOTION_STATES,
    SOLO_ACTIONS_INFO,
    WORLDVIEW_INFO,
    AmbientCompanionState,
    PetPreferences,
    PetState,
    RPGWorldState,
)
from core.win32_desktop import (
    DwmVSyncClock,
    GlobalTypingTracker,
    read_win32_desktop_listview_positions,
    set_window_click_through,
)
from services.llm_client import (
    ALL_3D_ACTIONS,
    CANONICAL_EMOTIONS,
    RAON_DEFAULT_API_KEY,
    RAON_DEFAULT_MODEL,
    RAON_DEFAULT_URL,
    SYSTEM_PROMPT,
    TREE_SYSTEM_PROMPT,
    VALID_ACTIONS,
    LLMConfig,
    LLMWorker,
    _normalize_action,
    _normalize_emotion,
    parse_structured_llm_output_with_emotion,
)
from ui.ambient_hub_drawer import AmbientSanctuaryDrawer
from services.pet_memory import PetMemoryStore
from ui.overlays import (
    COLOR_ACCENT,
    COLOR_SURFACE,
    COLOR_TEXT_MAIN,
    DustBunnyWidget,
    LLMSettingsDialog,
    ScreenHoleOverlay,
    SpeechBubbleWidget,
    SpiderWebOverlay,
    StolenPieceWidget,
    _create_tree_tray_icon,
    _create_unicorn_tray_icon,
)
from ambient.coordinator import MultiPetCoordinator
from ambient.playful_actions import DesktopPlayfulActionsMixin

APP_FONT_FAMILY = _rt.APP_FONT_FAMILY
GAME_DISPLAY_FONT_FAMILY = _rt.GAME_DISPLAY_FONT_FAMILY


def load_app_fonts(bundle_dir: Path) -> str:
    global APP_FONT_FAMILY, GAME_DISPLAY_FONT_FAMILY
    fam = _rt.load_app_fonts(bundle_dir)
    APP_FONT_FAMILY = _rt.APP_FONT_FAMILY
    GAME_DISPLAY_FONT_FAMILY = _rt.GAME_DISPLAY_FONT_FAMILY
    return fam

_SHARED_WEB_PROFILE: Optional[QWebEngineProfile] = None


def get_shared_web_profile(parent: Optional[QObject] = None) -> QWebEngineProfile:
    """Returns a process-wide singleton QWebEngineProfile so multiple DesktopPetWindow instances
    share the persistent Chromium disk cache and IndexedDB ('ppong_mesh_cache_v2') without LevelDB lock conflict."""
    global _SHARED_WEB_PROFILE
    if _SHARED_WEB_PROFILE is None:
        env_prof = os.environ.get("MINIPET_WEB_PROFILE_DIR", "").strip()
        prof_root = Path(env_prof) if env_prof else DATA_DIR
        profile_dir = prof_root / "web_profile"
        cache_dir = prof_root / "web_cache"
        profile_dir.mkdir(parents=True, exist_ok=True)
        cache_dir.mkdir(parents=True, exist_ok=True)
        prof_parent = QApplication.instance() or parent
        _SHARED_WEB_PROFILE = QWebEngineProfile("MinipetProfile", prof_parent)
        _SHARED_WEB_PROFILE.setPersistentStoragePath(str(profile_dir))
        _SHARED_WEB_PROFILE.setCachePath(str(cache_dir))
        _SHARED_WEB_PROFILE.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
        _SHARED_WEB_PROFILE.setHttpCacheMaximumSize(8 * 1024 * 1024)
    return _SHARED_WEB_PROFILE


class SilentWebEnginePage(QWebEnginePage):
    """Forwards critical JS console errors to stderr and routes __PPONG_SYNC__ bridge events to Python."""

    bridge_event = pyqtSignal(dict)

    def javaScriptConsoleMessage(self, level, message: str, line_id: int, source_id: str) -> None:
        if message and message.startswith("__PPONG_SYNC__:"):
            try:
                raw_json = message[len("__PPONG_SYNC__:") :]
                payload = json.loads(raw_json)
                if isinstance(payload, dict):
                    self.bridge_event.emit(payload)
            except Exception:
                pass
            return
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            sys.stderr.write(f"[WebGL JS Error] {message} (line {line_id})\n")


_HANDLED_EVENT_TYPES = frozenset(
    {
        QEvent.Type.ShortcutOverride,
        QEvent.Type.KeyPress,
        QEvent.Type.ContextMenu,
        QEvent.Type.Wheel,
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseButtonRelease,
        QEvent.Type.MouseButtonDblClick,
        QEvent.Type.MouseMove,
    }
)


class DesktopPetWindow(DesktopPlayfulActionsMixin, QMainWindow):
    """
    Main Frameless Always-On-Top Transparent Overlay hosting:
      1. Transparent QWebEngineView rendering Three.js Ppong-ppong-i
      2. Independent Top-Level Non-Overlapping SpeechBubbleWidget + RadialFloatingMenu
      3. FloatingChatWindow Drawer & Autonomous Roaming FSM
    """

    WINDOW_W = 440
    WINDOW_H = 560
    VIEWPORT_RECT = QRect(0, 0, 440, 560)

    def __init__(
        self,
        asset_server: LocalAssetServer,
        char_id: str = "ppong",
        coordinator: Optional[object] = None,
        rpg_state: Optional[RPGWorldState] = None,
        chat_window: Optional[FloatingChatWindow] = None,
    ) -> None:
        super().__init__()
        self._asset_server = asset_server
        self.char_id = (char_id or "ppong").strip().lower()
        self.char_display_name = "트리" if self.char_id == "tree" else "뽕뽕이"
        self.coordinator = coordinator
        self._shared_rpg_state = rpg_state
        self._shared_chat_window = chat_window
        self._prefs = PetPreferences.load(self.char_id)
        self._llm_config = LLMConfig(
            api_url=self._prefs.llm_url,
            model=self._prefs.llm_model,
            api_key=self._prefs.llm_api_key,
        )
        sys_prompt = TREE_SYSTEM_PROMPT if self.char_id == "tree" else SYSTEM_PROMPT
        self._conversation: list[dict[str, str]] = [
            {"role": "system", "content": sys_prompt}
        ]
        self._active_worker: Optional[LLMWorker] = None
        self._web_ready = False
        self._character_ready = False
        self._greeting_shown = False
        self._live_head_anchor: Optional[tuple[int, int]] = None
        self._live_body_rect: Optional[QRect] = None
        self._click_through_active: Optional[bool] = None
        self._stillness_start_time: float = time.perf_counter()
        self._render_suspended: bool = False
        self._current_opacity: float = 1.0
        self._last_loco_vel_sent: tuple[float, float] = (0.0, 0.0)
        self._last_loco_vel_time: float = 0.0
        self._last_spider_ipc_time: float = 0.0
        self._last_doodle_ipc_time: float = 0.0
        self._last_superman_ipc_time: float = 0.0

        # Dragging, Throw Velocity & Tactile Click/Pet/Gravity Tracking
        self._left_pressed = False
        self._is_dragging = False
        self._drag_start_global = QPoint()
        self._drag_last_global = QPoint()
        self._drag_last_time = 0.0
        self._drag_vel_px = (0.0, 0.0)
        self._window_start_pos = QPoint()
        self._greet_toggle_flip = False
        self._nudged_for_chat = 0

        # Single-click 3-zone tactile poke tracking (cancelled on double-click)
        self._pending_poke_rel = (0.5, 0.5)
        self._last_poke_bubble_time = 0.0

        # Hover petting stroke detector & proximity curiosity state
        self._stroke_last_x: Optional[int] = None
        self._stroke_dir = 0
        self._stroke_reversals: list[float] = []
        self._pet_release_deadline = 0.0
        self._curiosity_enter_time: Optional[float] = None
        self._last_curiosity_time = 0.0

        # Always on Top & Taskbar gravity & elastic landing state
        self._always_on_top = self._prefs.always_on_top
        self._taskbar_gravity_enabled = self._prefs.taskbar_gravity
        self._fall_vx = 0.0
        self._fall_vy = 0.0
        self._fall_bounced = False

        # Active "Bout-and-Pause" Autonomous FSM Variables (Zero-Slip Velocity Matched!)
        self._state = PetState.IDLE
        self._pos_x = 0.0
        self._pos_y = 0.0
        self._walk_target_x = 0.0
        self._walk_speed = 114.0   # Calm, natural desktop Walk speed
        self._run_speed = 210.0    # Smooth, comfortable desktop Run speed
        self._choreo_active: bool = False
        self._choreo_type: str = ""
        self._choreo_t: float = 0.0
        self._choreo_dur: float = 0.0
        self._choreo_origin_x: float = 0.0
        self._choreo_origin_y: float = 0.0
        self._sit_stand_pending = False
        self._last_tick_time = time.perf_counter()
        self._last_cursor_norm = (0.0, 0.0)

        # 1. Omnidirectional 2D RPG Roaming State (6.0 ~ 25.0s multi-waypoint pathing + smooth math.atan2 yaw)
        self._roam_waypoints: list[tuple[float, float]] = []
        self._roam_start_time = 0.0
        self._roam_duration = 0.0
        self._roam_mode = "walk"
        self._roam_manual = False
        self._current_stage_yaw = 0.0
        self._last_sent_yaw: Optional[float] = None
        self._last_sent_speed: float = 0.0
        self._last_yaw_ipc_time: float = 0.0
        self._vel_x: float = 0.0
        self._vel_y: float = 0.0
        self._phys_vx: float = 0.0
        self._phys_vy: float = 0.0
        self._last_facing_dir: Optional[int] = None
        self._last_loco_batch_time: float = 0.0
        self._last_loco_batch_sig: Optional[tuple] = None
        self._cached_avail_geom: Optional[QRect] = None
        self._cached_avail_time: float = 0.0

        # Character scaling factor (0.30x ~ 1.80x, grounded on taskbar)
        self._scale_factor = self._prefs.scale_factor

        # Intermittent natural gaze tracking state
        self._intermittent_gaze_enabled = self._prefs.intermittent_gaze
        self._gaze_mode = "watch"        # "watch" vs "wander"
        self._gaze_timer = 3.8           # seconds remaining in current gaze mode
        self._last_cursor_global = QPoint()
        self._last_cursor_time = time.perf_counter()
        self._cursor_speed_px = 0.0

        # Meadow grass strip & footprints toggle
        self._meadow_trail_enabled = self._prefs.meadow_trail

        # Inactivity nap / sleepy detector (triggers sleepy nap after 150s idle)
        self._last_user_activity_time = time.perf_counter()
        self._is_napping = False

        # Special Active Actions Tracking State (Spider-Man, Peek, Heist, Doodle, Superman, Evasion)
        self._spider_t = 0.0
        self._spider_dir = 1.0
        self._spider_start_x = 0.0
        self._spider_target_x = 0.0
        self._spider_floor_y = 0.0
        self._spider_overlay: Optional[SpiderWebOverlay] = None
        self._spider_anchor_global = QPointF(0.0, 0.0)
        self._peek_depth = 0.0
        self._peek_revealed = False
        self._peek_normal_y = 0.0
        self._peek_start_time = 0.0
        self._peek_max_duration = 9.0
        self._heist_progress = 0.0
        self._heist_dir = 1.0
        self._live_hand_anchor: Optional[tuple[int, int]] = None
        self._doodle_shape = "heart"
        self._doodle_progress = 0.0
        self._doodle_timer = 0.0
        self._doodle_proud_triggered = False

        # 2. Extended Superhero Flight State (8.0 ~ 25.0s multi-wave swoops)
        self._superman_progress = 0.0
        self._superman_start_x = 0.0
        self._superman_target_x = 0.0
        self._superman_start_y = 0.0
        self._superman_floor_y = 0.0
        self._superman_duration = 0.0
        self._superman_start_time = 0.0
        self._superman_waves = 3
        self._superman_mode = 0
        self._superman_cursor_released = False
        self._stolen_cursor_pos = QPoint(0, 0)
        self._last_enforced_cursor_pos: Optional[QPoint] = None
        self._cursor_escape_ticks = 0
        self._cursor_grabbed = False
        self._last_gaze_weight = -1.0

        # 3. 3-Mode Mouse Evasion AI State (Velocity escape, Distance escape, Taunt fleeing)
        self._evasion_mode = "velocity"
        self._evasion_start_time = 0.0
        self._evasion_duration = 0.0
        self._evasion_target_x = 0.0
        self._evasion_target_y = 0.0
        self._last_taunt_time = 0.0
        self._last_evasion_trigger_time = 0.0

        # 4. Screen Content & Desktop Folder Heist 2.0 State
        self._screen_hole_overlay: Optional[ScreenHoleOverlay] = None
        self._heist_waypoints: list[tuple[float, float]] = []
        self._heist_start_time = 0.0
        self._heist_duration = 0.0
        self._heist_kind = "screen"  # "screen" | "folder"
        self._heist_phase = "idle"   # "run_to_folder" | "flee_with_folder"
        self._heist_folder_label = "📁 바탕화면 폴더"
        self._heist_target_pos: Optional[tuple[float, float]] = None

        # 4.5 Interactive Context Dialogue, Mouse Meeting & Desktop Snack Offering State
        self.dialogue_engine = PetContextualDialogueEngine()
        self._last_context_bubble_time = 0.0
        self._bubble_cooldown_sec = random.uniform(160.0, 300.0)
        self._last_cursor_meet_time = 0.0
        self._cursor_meet_cooldown_sec = random.uniform(180.0, 360.0)
        self._curiosity_cooldown_sec = random.uniform(180.0, 360.0)
        self._evasion_cooldown_sec = random.uniform(150.0, 320.0)
        self._nap_idle_threshold_sec = random.uniform(360.0, 600.0)
        self._cursor_was_far = True
        self._snack_chase_target: Optional[tuple[float, float]] = None
        self._snack_chase_key: Optional[str] = None
        self._snack_chase_start: float = 0.0
        self._last_smart_user_text: str = ""

        # 5. Non-Repeating Shuffle Decks, Randomized Cooldown Gate & Workday Cairn State
        self._solo_deck: list[str] = []
        self._last_solo_key: str = ""
        self._recent_special_actions: deque[str] = deque(maxlen=6)
        self._recent_playful_motions: deque[str] = deque(maxlen=3)
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = random.uniform(180.0, 380.0)
        self._cairn_phase = "idle"
        self._cairn_mine_pos: Optional[tuple[float, float]] = None
        self._cairn_drop_pos: Optional[tuple[float, float]] = None
        self._cairn_mine_end_time = 0.0
        self._cairn_stone_index = 1
        self._cairn_target_stones = 10
        self._cairn_delivered_cb: Optional[object] = None

        self._init_window_flags()
        self._init_widgets()
        self._init_timers()
        self._init_tray_icon()
        self._place_on_taskbar()

        # Intercept mouse events across QWebEngineView & its internal Chromium delegate child widgets
        QApplication.instance().installEventFilter(self)

    def _init_window_flags(self) -> None:
        self.setWindowTitle("Tree (트리)" if self.char_id == "tree" else "Ppong-ppong-i (뽕뽕이)")
        self.setFixedSize(self.WINDOW_W, self.WINDOW_H)
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setStyleSheet("background: transparent; border: none;")

    def _init_widgets(self) -> None:
        central = QWidget(self)
        central.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        central.setStyleSheet("background: transparent;")
        self.setCentralWidget(central)

        # 1. Transparent QWebEngineView (Fixed geometry prevents any 3D viewport layout jump)
        self.web_view = QWebEngineView(central)
        self.web_view.setGeometry(self.VIEWPORT_RECT)
        self.web_view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.web_view.setStyleSheet("background: transparent; border: none;")
        self.web_view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

        # Shared persistent profile so IndexedDB mesh cache (ppong_mesh_cache_v2) & HTTP cache work across both pets
        self._web_profile = get_shared_web_profile(self)

        self._web_page = SilentWebEnginePage(self._web_profile, self.web_view)
        self._web_page.setBackgroundColor(Qt.GlobalColor.transparent)
        self._web_page.bridge_event.connect(self._on_js_bridge_event)
        settings = self._web_page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        self.web_view.setPage(self._web_page)

        self.web_view.loadFinished.connect(self._on_web_loaded)
        self.web_view.setUrl(QUrl(self._asset_server.get_index_url(self.char_id)))

        # 2. Independent Top-Level Non-Overlapping Speech Bubble & Radial Floating Ring Menu
        self.speech_bubble = SpeechBubbleWidget(host_pet=self)
        self.speech_bubble.reply_clicked.connect(self._on_bubble_reply_clicked)
        self.radial_menu = RadialFloatingMenu(self)
        self.radial_menu.set_font_family(APP_FONT_FAMILY)
        self.radial_menu.menu_closed.connect(self._on_radial_menu_closed)

        # 2.5 Screen Content Heist 2.0 Stolen Piece Card, Folder Prank, Snack & Workday Cairn Stone
        self.stolen_piece_widget = StolenPieceWidget(central)
        self._reposition_stolen_piece_widget()
        self.stolen_piece_widget.clicked.connect(lambda: self.restore_screen_heist(caught_by_user=True))
        self.carried_folder_widget = CarriedFolderWidget(central)
        self._reposition_carried_folder_widget()
        self.carried_folder_widget.clicked.connect(lambda: self.restore_screen_heist(caught_by_user=True))
        self.desktop_snack_widget = DesktopSnackWidget()
        self.desktop_snack_widget.clicked.connect(self._eat_dropped_snack_now)
        self.carried_stone_widget = CarriedStoneWidget(central)
        self.carried_stone_widget.set_scale_factor(self._scale_factor)
        self._reposition_carried_stone_widget()

        # 3. Top-Level Executive AI Chat & History Drawer (Shared across both pets, floats on top)
        self.chat_window = (
            self._shared_chat_window
            if self._shared_chat_window is not None
            else FloatingChatWindow(data_dir=DATA_DIR)
        )
        if getattr(self.chat_window, "owner_pet", None) is None and hasattr(self.chat_window, "set_owner_pet"):
            self.chat_window.set_owner_pet(self)
        self.chat_bar = self.chat_window  # Backward-compatible alias for visibility/busy checks

        def _is_chat_owner() -> bool:
            owner = getattr(self.chat_window, "owner_pet", None)
            return owner is None or owner is self

        self.chat_window.message_submitted.connect(
            lambda txt: self._on_user_chat_submitted(txt) if _is_chat_owner() else None
        )
        self.chat_window.settings_requested.connect(
            lambda: self._open_llm_settings() if _is_chat_owner() else None
        )
        self.chat_window.mail_requested.connect(
            lambda: self.toggle_outlook_hud() if _is_chat_owner() else None
        )
        self.chat_window.alarm_requested.connect(
            lambda: self.open_alarm_manager() if _is_chat_owner() else None
        )
        self.chat_window.cleanup_requested.connect(
            lambda: self.run_pc_cleanup(True) if _is_chat_owner() else None
        )
        self.chat_window.rpg_hub_requested.connect(
            lambda: self.toggle_rpg_hub() if _is_chat_owner() else None
        )
        self.chat_window.bag_requested.connect(
            lambda: self.show_rpg_bag_hub() if _is_chat_owner() else None
        )

        # Outlook AI Service & HUD Drawer
        self.outlook_service = OutlookAIAssistantService(self)
        self.outlook_hud = OutlookHUDDrawer(self.outlook_service)
        self.outlook_service.new_urgent_mail_received.connect(self._on_urgent_mail_received)

        # 3D Ambient Sanctuary Hub (Shared Master State across both pets)
        self.rpg_state = (
            self._shared_rpg_state
            if self._shared_rpg_state is not None
            else RPGWorldState(DATA_DIR)
        )
        self.memory_store = PetMemoryStore(self.rpg_state.save_path.parent)
        self.ambient_hub = AmbientSanctuaryDrawer(self.rpg_state)
        if hasattr(self.ambient_hub, "attach_host_pet"):
            self.ambient_hub.attach_host_pet(self)
        self.rpg_hub = self.ambient_hub
        self.ambient_hub.work_safe_toggled.connect(lambda chk: self.set_work_safe_mode(chk, show_bubble=True))
        self.ambient_hub.zen_mode_toggled.connect(lambda chk: self.set_zen_mode(chk, show_bubble=True))
        self.ambient_hub.fullscreen_hide_toggled.connect(self.set_fullscreen_auto_hide)
        self.ambient_hub.cursor_avoid_toggled.connect(self.set_cursor_avoid_mode)
        self.ambient_hub.hat_selected.connect(lambda _hk: self.sync_appearance_to_js())
        self.ambient_hub.props_changed.connect(self.sync_appearance_to_js)
        self.ambient_hub.invite_visitor_requested.connect(self.invite_random_visitor)
        self.ambient_hub.greet_visitor_requested.connect(self.greet_visitor_action)
        self.ambient_hub.open_capsule_requested.connect(self.open_focus_capsule_action)
        self.ambient_hub.buy_capsule_requested.connect(self.buy_focus_capsule_action)
        self.ambient_hub.morning_parcel_requested.connect(self.claim_morning_parcel_action)
        self.ambient_hub.micro_toy_requested.connect(self.start_micro_toy)
        self.ambient_hub.worldview_changed.connect(self.set_worldview_theme)
        self._excavating_target: Optional[tuple[float, float]] = None

        # Smart 3D Visual Alarm Manager
        self.alarm_manager = AlarmManager(self)
        self.alarm_manager.alarm_triggered.connect(self._on_alarm_triggered)
        self.alarm_manager.upcoming_alarm_warning.connect(self._on_upcoming_alarm_warning)
        self._alarm_manager_dialog: Optional[AlarmManagerDialog] = None

        # Periodic PC Environment Health & Optimizer Timer (randomized 55~85 minutes)
        self._pc_clean_timer = QTimer(self)
        self._pc_clean_timer.setInterval(random.randint(55, 85) * 60 * 1000)
        self._pc_clean_timer.timeout.connect(
            lambda: (self._pc_clean_timer.setInterval(random.randint(55, 85) * 60 * 1000), self.run_pc_cleanup(show_bubble=True))
        )
        if self._prefs.enable_pc_clean:
            self._pc_clean_timer.start()

        # Register application-wide QShortcuts on the primary pet controller
        self._shortcuts: list[QShortcut] = []
        if self.char_id == "ppong":
            shortcut_specs = [
                ("Ctrl+Q", ord("Q"), True, False),
                ("Ctrl+M", ord("M"), True, False),
                ("Ctrl+R", ord("R"), True, False),
                ("Ctrl+I", ord("I"), True, False),
                ("Ctrl+G", ord("G"), True, False),
                ("Ctrl+T", ord("T"), True, False),
                ("Ctrl+Shift+W", ord("W"), True, True),
                ("Ctrl+Shift+Z", ord("Z"), True, True),
                ("Ctrl+=", 0xBB, True, False),
                ("Ctrl++", 0xBB, True, False),
                ("Ctrl+-", 0xBD, True, False),
                ("Ctrl+0", ord("0"), True, False),
                ("Ctrl+1", ord("1"), True, False),
                ("Ctrl+2", ord("2"), True, False),
                ("Ctrl+3", ord("3"), True, False),
                ("Ctrl+4", ord("4"), True, False),
                ("Ctrl+5", ord("5"), True, False),
                ("Ctrl+6", ord("6"), True, False),
                ("Ctrl+7", ord("7"), True, False),
                ("Ctrl+8", ord("8"), True, False),
                ("Ctrl+9", ord("9"), True, False),
                ("F", ord("F"), False, False),
            ]
            for seq_str, vk_code, c_flag, s_flag in shortcut_specs:
                sc = QShortcut(QKeySequence(seq_str), self)
                sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
                sc.activated.connect(
                    lambda v=vk_code, c=c_flag, s=s_flag: self._resolve_shortcut_pet().dispatch_pet_hotkey(
                        v, ctrl=c, shift=s, is_text_input=isinstance(QApplication.focusWidget(), QLineEdit)
                    )
                )
                self._shortcuts.append(sc)

    def _init_timers(self) -> None:
        # Refresh-rate matched physics & locomotion tick (16ms on 60Hz instead of 17ms to eliminate 2Hz beat judder!)
        screen = QGuiApplication.primaryScreen()
        refresh_hz = float(screen.refreshRate() or 60.0) if screen else 60.0
        tick_ms = max(8, min(16, int(math.floor(1000.0 / max(60.0, refresh_hz)))))
        self._roam_tick_timer = QTimer(self)
        self._roam_tick_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._roam_tick_timer.setInterval(tick_ms)
        self._roam_tick_timer.timeout.connect(self._on_roam_tick)
        self._roam_tick_timer.start()

        # Failsafe timer in case Frame-2 character_ready signal is delayed
        self._startup_fallback_timer = QTimer(self)
        self._startup_fallback_timer.setSingleShot(True)
        self._startup_fallback_timer.setInterval(6000)
        self._startup_fallback_timer.timeout.connect(self._on_character_ready)

        # Screen Heist 2.0 Dual Restoration Timers (10~15s auto + 25s failsafe)
        self._heist_restore_timer = QTimer(self)
        self._heist_restore_timer.setSingleShot(True)
        self._heist_restore_timer.timeout.connect(lambda: self.restore_screen_heist(caught_by_user=False))

        self._heist_max_timeout_timer = QTimer(self)
        self._heist_max_timeout_timer.setSingleShot(True)
        self._heist_max_timeout_timer.timeout.connect(lambda: self.restore_screen_heist(caught_by_user=False))

        # Autonomous FSM decision timer (armed once character_ready fires)
        self._decision_timer = QTimer(self)
        self._decision_timer.setSingleShot(True)
        self._decision_timer.timeout.connect(self._decide_next_autonomous_state)

        # Solo Play completion timer (cancelled on any new action to enforce strict mutex)
        self._solo_complete_timer = QTimer(self)
        self._solo_complete_timer.setSingleShot(True)
        self._solo_complete_timer.timeout.connect(self._on_solo_action_completed)

        # Disambiguates single-left-click tactile poke from double-click chat toggle
        self._single_click_timer = QTimer(self)
        self._single_click_timer.setSingleShot(True)
        self._single_click_timer.setInterval(190)
        self._single_click_timer.timeout.connect(self._on_single_click_poke)

        # ~7 Hz global Windows cursor tracker (minimizes Chromium IPC overhead)
        self._cursor_timer = QTimer(self)
        self._cursor_timer.setInterval(140)
        self._cursor_timer.timeout.connect(self._sync_global_cursor_to_3d)
        self._cursor_timer.start()

        # Farm Crop Growth Sync Timer (every 15 seconds)
        self._farm_sync_timer = QTimer(self)
        self._farm_sync_timer.setInterval(15 * 1000)
        self._farm_sync_timer.timeout.connect(self._on_farm_growth_tick)
        self._farm_sync_timer.start()

        # ~18 Hz Tight Hitbox Click-Through + Stillness/Camouflage Opacity Synchronizer
        self._hit_timer = QTimer(self)
        self._hit_timer.setInterval(55)
        self._hit_timer.timeout.connect(self._sync_dynamic_click_through_and_opacity)
        self._hit_timer.start()

    def _init_tray_icon(self) -> None:
        self.tray_icon: Optional[QSystemTrayIcon] = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        icon = _create_tree_tray_icon() if self.char_id == "tree" else _create_unicorn_tray_icon()
        self.setWindowIcon(icon)
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip(f"{self.char_display_name} — 3D 데스크탑 미니펫")

        menu = QMenu()
        menu.setStyleSheet(
            f"""
            QMenu {{
                background: #0f172a;
                color: #f8fafc;
                border: 1.5px solid #334155;
                border-radius: 12px;
                padding: 8px 6px;
                font-family: '{APP_FONT_FAMILY}', 'Malgun Gothic', sans-serif;
                font-size: 14px;
                font-weight: 600;
                min-width: 240px;
            }}
            QMenu::item {{
                padding: 9px 18px;
                margin: 2px 4px;
                border-radius: 8px;
                color: #f1f5f9;
            }}
            QMenu::item:selected {{
                background: #C85A32;
                color: #ffffff;
            }}
            QMenu::separator {{
                height: 1px;
                background: rgba(148, 163, 184, 0.25);
                margin: 6px 12px;
            }}
            """
        )

        act_radial = QAction("방사형 메뉴 열기", self)
        act_radial.triggered.connect(lambda: (self.show_pet_from_tray(), self.toggle_radial_menu()))

        act_chat = QAction("🤖 Raon AI 대화 창 열기 (Ctrl+G / 더블클릭)", self)
        act_chat.triggered.connect(lambda: (self.show_pet_from_tray(), self.toggle_ai_chat()))

        act_gemini_ext = QAction("🌐 Gemini 크롬/엣지 앱창", self)
        act_gemini_ext.triggered.connect(lambda: launch_gemini_app_window())

        act_rpg_hub = QAction("🌿 데스크탑 힐링 쉼터 (Ctrl+R)", self)
        act_rpg_hub.triggered.connect(self.toggle_rpg_hub)

        act_mail = QAction("메일함 (Ctrl+M)", self)
        act_mail.triggered.connect(self.toggle_outlook_hud)

        act_alarm_mgr = QAction("알람 관리 (Ctrl+7)", self)
        act_alarm_mgr.triggered.connect(self.open_alarm_manager)

        self.act_work_safe = QAction("클릭 관통 모드 (Ctrl+Shift+W)", self)
        self.act_work_safe.setCheckable(True)
        self.act_work_safe.setChecked(self.rpg_state.work_safe_mode)
        self.act_work_safe.toggled.connect(lambda chk: self.set_work_safe_mode(chk, show_bubble=True))

        self.act_zen_mode = QAction("🧘 집중(Zen) 모드 (Ctrl+Shift+Z)", self)
        self.act_zen_mode.setCheckable(True)
        self.act_zen_mode.setChecked(bool(self._prefs.zen_mode))
        self.act_zen_mode.toggled.connect(lambda chk: self.set_zen_mode(chk, show_bubble=True))

        self.act_ghost_mode = QAction("👻 유령 모드 25% (Alt+Shift+H)", self)
        self.act_ghost_mode.setCheckable(True)
        self.act_ghost_mode.setChecked(False)
        self.act_ghost_mode.toggled.connect(lambda chk: self.set_ghost_mode(chk))

        self.act_toggle_visibility = QAction("숨기기", self)
        self.act_toggle_visibility.triggered.connect(self._toggle_pet_visibility_from_tray)

        act_partner_greet = QAction("뽕뽕이 & 트리 서로 인사", self)
        act_partner_greet.triggered.connect(lambda: getattr(self, "coordinator", None) and self.coordinator.greet_each_other())

        act_partner_dance = QAction("뽕뽕이 & 트리 듀엣 댄스", self)
        act_partner_dance.triggered.connect(lambda: getattr(self, "coordinator", None) and self.coordinator.duet_dance())

        act_partner_roam = QAction("뽕뽕이 & 트리 함께 산책", self)
        act_partner_roam.triggered.connect(lambda: getattr(self, "coordinator", None) and self.coordinator.roam_together())

        act_quit = QAction("끝내기 (Ctrl+Q)", self)
        act_quit.triggered.connect(QApplication.instance().quit)

        menu.addAction(act_radial)
        menu.addAction(act_chat)
        menu.addAction(act_gemini_ext)
        menu.addSeparator()
        menu.addAction(act_partner_greet)
        menu.addAction(act_partner_dance)
        menu.addAction(act_partner_roam)
        menu.addSeparator()
        menu.addAction(act_rpg_hub)
        menu.addAction(act_mail)
        menu.addAction(act_alarm_mgr)
        menu.addSeparator()
        menu.addAction(self.act_work_safe)
        menu.addAction(self.act_zen_mode)
        menu.addAction(self.act_ghost_mode)
        menu.addAction(self.act_toggle_visibility)
        menu.addAction(act_quit)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _set_taskbar_gravity_enabled(self, enabled: bool) -> None:
        self._taskbar_gravity_enabled = bool(enabled)
        self._prefs.taskbar_gravity = self._taskbar_gravity_enabled
        self._prefs.save(self.char_id)

    def _toggle_pet_visibility_from_tray(self) -> None:
        if self.isVisible():
            self.hide_to_tray()
        else:
            self.show_pet_from_tray()

    def hide_to_tray(self) -> None:
        if hasattr(self, "radial_menu"): self.radial_menu.close_all()
        if hasattr(self, "speech_bubble"): self.speech_bubble.hide()
        self.cancel_all_active_actions()
        self.set_render_suspended(True)
        self.hide()
        if hasattr(self, "act_toggle_visibility"): self.act_toggle_visibility.setText("보이기")

    def show_pet_from_tray(self) -> None:
        if not self.isVisible(): self.show()
        self.raise_()
        c = getattr(self, "coordinator", None)
        if not (getattr(c, "ghost_mode_active", False) or getattr(self.rpg_state, "zen_mode", False)):
            self.set_render_suspended(False)
            if self._state == PetState.IDLE and not self._decision_timer.isActive(): self._schedule_next_decision(2200, 3800)
        if hasattr(self, "act_toggle_visibility"): self.act_toggle_visibility.setText("숨기기")

    def _toggle_radial_from_right_click(self, min_gap: float = 0.45) -> None:
        t = time.perf_counter()
        if (t - getattr(self, "_last_right_toggle_ts", 0.0)) < min_gap: return
        self._last_right_toggle_ts, self._ignore_right_release_until = t, t + 0.90
        self.toggle_radial_menu()
        if hasattr(self, "radial_menu") and self.radial_menu.isVisible(): self.radial_menu.raise_()

    def is_popup_menu_open(self) -> bool:
        """Returns True whenever the right-click radial popup menu is visible on screen."""
        return bool(hasattr(self, "radial_menu") and self.radial_menu.isVisible())

    def _freeze_for_popup_menu(self) -> None:
        """Immediately freezes all locomotion, recoil, and autonomous decisions while the popup menu is open."""
        self._single_click_timer.stop()
        self._decision_timer.stop()
        self._choreo_active = False
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._phys_vx = 0.0
        self._phys_vy = 0.0
        coord = getattr(self, "coordinator", None)
        if coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        if self._state == PetState.PETTING:
            self._set_3d_petting_state(False)
            self._state = PetState.IDLE
        if self._state in {PetState.WALK, PetState.RUN, PetState.SITTING, PetState.EVADING}:
            self._sit_stand_pending = False
            self._roam_manual = False
            self._snack_chase_target = None
            self._snack_chase_key = None
            if hasattr(self, "desktop_snack_widget"):
                self.desktop_snack_widget.hide_snack()
            self._state = PetState.IDLE
            self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
            self.trigger_3d_action("Idle")
        elif self._state in {PetState.EXCAVATING, PetState.CAIRN_WORK, PetState.WINDOW_HEIST}:
            # Pause walking/running stride in place while menu is open; resumes seamlessly on menu close!
            self._send_locomotion_batch(self._current_stage_yaw, 0.0, 0.0, 0, force=True)
            if not (self._state == PetState.CAIRN_WORK and getattr(self, "_cairn_phase", "") == "mining"):
                self._run_js("typeof window.playAnimation === 'function' && window.playAnimation('Idle', {fadeDuration: 0.16});")

    def _on_radial_menu_closed(self) -> None:
        """Resumes locomotion animation or schedules next autonomous decision once the popup menu closes."""
        self._last_tick_time = time.perf_counter()
        if not self.isVisible():
            return
        if self._state in {PetState.EXCAVATING, PetState.WINDOW_HEIST}:
            self.trigger_3d_action("Run", emotion="excited")
        elif self._state == PetState.CAIRN_WORK and getattr(self, "_cairn_phase", "") in {"go_mine", "carry_to_cairn"}:
            self.trigger_3d_action("Run", emotion="happy")
        elif self._state == PetState.IDLE and not self._decision_timer.isActive():
            self._schedule_next_decision(2200, 3800)

    def toggle_radial_menu(self) -> None:
        if (
            self._is_dragging
            or (hasattr(self, "rpg_state") and self.rpg_state.work_safe_mode)
        ):
            return
        if not hasattr(self, "radial_menu"):
            return
        if self.radial_menu.isVisible():
            self.radial_menu.close_all()
        else:
            self._freeze_for_popup_menu()
            self.radial_menu.open_around_pet()

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        if hasattr(self, "speech_bubble") and self.speech_bubble.isVisible():
            self.speech_bubble.reposition()
        if hasattr(self, "radial_menu") and self.radial_menu.isVisible():
            if self._is_dragging:
                self.radial_menu.close_all()
            else:
                self.radial_menu.reposition_around_pet()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if not self.isVisible():
                self.show_pet_from_tray()
            else:
                self.toggle_radial_menu()

    def _current_available_geometry(self) -> QRect:
        now = time.perf_counter()
        if not self._is_dragging and self._cached_avail_geom is not None and (now - self._cached_avail_time) < 0.45:
            return self._cached_avail_geom
        center = self.frameGeometry().center()
        screen = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()
        rect = screen.availableGeometry()
        self._cached_avail_geom = rect
        self._cached_avail_time = now
        return rect

    def _taskbar_floor_y(self, avail: Optional[QRect] = None) -> float:
        rect = avail or self._current_available_geometry()
        foot_bottom_in_win = self.VIEWPORT_RECT.bottom() - 8
        return float(rect.bottom() - foot_bottom_in_win)

    def _update_window_pos(self) -> None:
        """Moves window only when integer coordinates change, preventing DWM composition flicker."""
        tx = int(round(self._pos_x))
        ty = int(round(self._pos_y))
        if (tx, ty) != (self.x(), self.y()):
            self.move(tx, ty)

    def _place_on_taskbar(self) -> None:
        avail = QGuiApplication.primaryScreen().availableGeometry()
        if self.char_id == "tree":
            start_x = max(avail.left() + 20, avail.right() - self.WINDOW_W * 2 - 20)
        else:
            start_x = avail.right() - self.WINDOW_W - 60
        start_y = self._taskbar_floor_y(avail)
        self._pos_x = float(start_x)
        self._pos_y = float(start_y)
        self._nudged_for_chat = 0
        self._update_window_pos()

    # -------------------------------------------------------------------------
    # JS Bridge Helpers (Python -> Three.js via page().runJavaScript)
    # -------------------------------------------------------------------------
    def _run_js(self, js_code: str) -> None:
        if self._web_ready:
            self.web_view.page().runJavaScript(js_code)

    def _start_action_desktop_choreography(self, action_name: str) -> None:
        """Applies a subtle vertical-only hop ONLY for explicit Jump actions.
        Stationary actions (mining, fishing, camping, cooking, gardening, dance, etc.) stay firmly grounded with zero side-to-side hopping!"""
        if (
            getattr(self, "_is_dragging", False)
            or getattr(self, "_left_pressed", False)
            or self._state not in {PetState.IDLE, PetState.SITTING}
        ):
            return
        name = str(action_name or "")
        if name in {"Jump", "WaveJump"}:
            c_type, dur = "jump_arc", 0.78
        else:
            return
        if not self._choreo_active:
            self._choreo_origin_x = self._pos_x
            self._choreo_origin_y = self._pos_y
        self._choreo_active = True
        self._choreo_type = c_type
        self._choreo_t = 0.0
        self._choreo_dur = dur

    def trigger_3d_action(
        self,
        action_name: str,
        duration_ms: int = 0,
        emotion: Optional[str] = None,
        speech_ms: int = 0,
    ) -> None:
        safe_action = _normalize_action(action_name, allow_all_3d=True)
        opts_dict: dict[str, object] = {}
        if duration_ms > 0:
            opts_dict["durationMs"] = duration_ms
        if speech_ms > 0:
            opts_dict["speechMs"] = speech_ms
        if emotion:
            norm_em = _normalize_emotion(emotion) or emotion
            opts_dict["emotion"] = norm_em
        opts = json.dumps(opts_dict) if opts_dict else "{}"
        self._run_js(
            f"typeof window.playAnimation === 'function' && "
            f"window.playAnimation({json.dumps(safe_action)}, {opts});"
        )
        if emotion:
            norm_em = _normalize_emotion(emotion) or emotion
            self._run_js(
                f"typeof window.triggerEmotionEmote === 'function' && "
                f"window.triggerEmotionEmote({json.dumps(norm_em)});"
            )
        self._start_action_desktop_choreography(safe_action)

    def set_always_on_top(self, enabled: bool) -> None:
        self._always_on_top = bool(enabled)
        self._prefs.always_on_top = self._always_on_top
        self._prefs.save(self.char_id)
        if hasattr(self, "act_always_on_top") and self.act_always_on_top.isChecked() != self._always_on_top:
            self.act_always_on_top.setChecked(self._always_on_top)
        was_vis = self.isVisible()
        prev_ct = bool(getattr(self, "_click_through_active", False))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._always_on_top)
        if was_vis:
            self.show()
        self._click_through_active = None
        if prev_ct:
            self._set_win32_click_through(True)
        if hasattr(self, "speech_bubble") and self.speech_bubble is not None:
            self.speech_bubble.sync_always_on_top(self._always_on_top)
        if hasattr(self, "radial_menu") and self.radial_menu is not None:
            self.radial_menu.sync_always_on_top(self._always_on_top)
        if hasattr(self, "outlook_hud") and self.outlook_hud is not None:
            self.outlook_hud.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._always_on_top)
            if self.outlook_hud.isVisible():
                self.outlook_hud.show()
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "cairn_manager") and coord.cairn_manager is not None:
            coord.cairn_manager.widget.set_always_on_top(self._always_on_top)
            if hasattr(coord.cairn_manager, "status_popup") and coord.cairn_manager.status_popup is not None:
                coord.cairn_manager.status_popup.set_always_on_top(self._always_on_top)
        msg = "항상 위에 표시 켜짐 📌" if self._always_on_top else "일반 창 모드로 전환 🪟"
        if not self.chat_bar.isVisible():
            self.speech_bubble.show_message(msg, duration_ms=1800)

    def set_action_frequency(self, freq: str) -> None:
        self._prefs.action_frequency = freq
        self._prefs.save(self.char_id)
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "_roll_social_cooldown"):
            coord._social_cooldown_sec = coord._roll_social_cooldown()
        label_kr = {
            "frequent": "자주 (약 1~2분 랜덤 간격)",
            "normal": "보통 (여유로운 2~5분 랜덤 간격)",
            "rare": "가끔 (느긋한 5~10분 랜덤 간격)",
            "off": "자율 액션 끄기",
        }.get(freq, freq)
        self.speech_bubble.show_message(f"액션 빈도 설정: {label_kr} ⚙️", duration_ms=2200)

    def toggle_action_feature(self, feat_name: str, enabled: bool) -> None:
        setattr(self._prefs, feat_name, bool(enabled))
        self._prefs.save(self.char_id)
        if feat_name == "enable_pc_clean":
            if enabled:
                self._pc_clean_timer.start()
            else:
                self._pc_clean_timer.stop()

    def run_pc_cleanup(self, show_bubble: bool = True) -> None:
        """Trims working sets, collects garbage, and spawns a DustBunny snack event."""
        res = clean_pc_environment()
        freed = float(res["freed_mb"])
        load = int(res["current_load_pct"])
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "office_theater"):
            coord.office_theater.on_pc_cleaned(freed, load, show_bubble=show_bubble)
        elif show_bubble:
            self.trigger_3d_action("HappySpin", emotion="proud")
            self.speech_bubble.show_message(
                f"🧹 [PC 쾌적화 완료] 불필요한 메모리 {freed}MB 확보! (사용률 {load}%) ✨",
                duration_ms=4200,
            )

    def _on_upcoming_alarm_warning(self, _alarm_id: str, label: str, minutes_left: int) -> None:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "office_theater"):
            coord.office_theater.on_upcoming_meeting(label, minutes_left)
        else:
            self.trigger_3d_action("Wave", emotion="happy")
            self.speech_bubble.show_message(f"🚩 {minutes_left}분 뒤 일정: {label[:24]}", duration_ms=4500)

    def _on_alarm_triggered(self, alarm_id: str, label: str, time_str: str) -> None:
        """Opens the 3D Visual Alarm Dialog fixed right in the center of the screen."""
        if not self._is_blocked_by_arena_or_hidden() and not self.is_action_busy(include_locomotion=False):
            self.trigger_3d_action("Jump", emotion="excited")
        self.speech_bubble.show_message(
            f"⏰ [알람] {label}",
            duration_ms=5200,
            replies=[("⚽ 15초 휴식 공놀이!", "reply_micro_toy"), ("✈️ 종이비행기 날리기", "reply_paper_plane")],
        )
        self._alarm_dialog = Visual3DAlarmDialog(
            asset_server_port=self._asset_server.port,
            label=label,
            time_str=time_str,
            parent=None,
            alarm_id=alarm_id,
            alarm_manager=self.alarm_manager,
        )
        self._alarm_dialog.snooze_clicked.connect(lambda lbl: self.alarm_manager.snooze_alarm(lbl, 5))
        self._alarm_dialog.acknowledged.connect(self.alarm_manager.acknowledge_alarm)
        self._alarm_dialog.show()

    def open_alarm_manager(self) -> None:
        """Opens the full-featured Alarm & Timer Management Dialog."""
        if not hasattr(self, "_alarm_manager_dialog") or self._alarm_manager_dialog is None:
            self._alarm_manager_dialog = AlarmManagerDialog(self.alarm_manager, self)
        self._alarm_manager_dialog.show()
        self._alarm_manager_dialog.raise_()
        self._alarm_manager_dialog.activateWindow()
        self.trigger_3d_action("Curious", emotion="curious")
        self.speech_bubble.show_message("알람 및 타이머 관리자를 열어드렸어요! ⏰✨", duration_ms=2800)

    def _is_blocked_by_arena_or_hidden(self) -> bool:
        coord = getattr(self, "coordinator", None)
        pc = getattr(coord, "perch_controller", None) if coord is not None else None
        if pc is not None and pc.is_fullscreen_hidden():
            return True
        return not self.isVisible()

    def play_solo_action(
        self,
        action_key: str,
        custom_speech: Optional[str] = None,
        manual: bool = True,
        allow_coop: bool = True,
    ) -> None:
        """Plays one of the 30 interactive Solo Play activities, intermittently promoting shared
        hobbies (camping, build_house, fishing, cooking, gardening, music_guitar) into dual-pet coop!"""
        if action_key not in SOLO_ACTIONS_INFO or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        # Intermittently perform camping / house building / fishing / cooking together with partner!
        if allow_coop and action_key in COOP_HOBBY_CATALOG and coord is not None and not coord.is_minigame_active():
            partner = coord.get_partner(self)
            coop_chance = 0.80 if action_key == "fishing" else (0.68 if not manual else 0.52)
            if (
                partner is not None
                and partner.isVisible()
                and getattr(partner, "_character_ready", False)
                and partner._state in {PetState.IDLE, PetState.WALK, PetState.SITTING}
                and not partner.is_action_busy(include_locomotion=False)
                and random.random() < coop_chance
            ):
                coord.start_coop_hobby(action_key)
                return
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._state = PetState.SOLO_PLAY
        self._last_solo_action_key = action_key
        self._set_3d_facing(0)
        info = SOLO_ACTIONS_INFO[action_key]
        self._run_js(f"typeof window.playSoloAction === 'function' && window.playSoloAction('{action_key}');")
        self._start_action_desktop_choreography(action_key)
        msg = custom_speech or info["speech"]
        self.speech_bubble.show_message(msg, duration_ms=4500)
        if hasattr(self, "chat_window"):
            self.chat_window.add_message("pet", f"[{info['title']}] {msg}", action_key)
        if hasattr(self, "_solo_complete_timer"):
            self._solo_complete_timer.start(11500)

    def _on_solo_action_completed(self) -> None:
        if hasattr(self, "_solo_complete_timer"):
            self._solo_complete_timer.stop()
        if self._state == PetState.SOLO_PLAY:
            self._state = PetState.IDLE
            if getattr(self, "_last_solo_action_key", "") == "fishing":
                coord = getattr(self, "coordinator", None)
                if coord is not None and hasattr(coord, "on_fishing_completed"):
                    coord.on_fishing_completed(self, source="solo_fishing")
            self._schedule_next_decision()

    # -------------------------------------------------------------------------
    # Outlook AI Productivity Hub Helpers
    # -------------------------------------------------------------------------
    def toggle_outlook_hud(self) -> None:
        """Toggles the visibility of the Outlook AI Mail Hub drawer."""
        if hasattr(self, "outlook_hud") and self.outlook_hud.isVisible():
            self.outlook_hud.hide_drawer()
        else:
            self.show_outlook_hud()

    def show_outlook_hud(self) -> None:
        """Opens and docks the Outlook AI Mail Hub beside the pet window."""
        if hasattr(self, "outlook_hud"):
            self.outlook_hud.show_beside_pet(self.frameGeometry())
            self.trigger_3d_action("Curious", emotion="curious")

    def check_mail_now(self) -> None:
        """Manual trigger to refresh inbox and popup briefing."""
        self.speech_bubble.show_message("새 메일과 일정을 확인 중입니다... ✉️✨", duration_ms=2500)
        self.trigger_3d_action("Curious")
        self.outlook_service.refresh_inbox()
        self.show_outlook_hud()

    def _on_urgent_mail_received(self, item: OutlookEmailItem) -> None:
        """Proactive 3D acting when an urgent or unread high-priority mail arrives."""
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "office_theater"):
            coord.office_theater.on_urgent_mail(item.sender_name, item.subject)
            return
        msg = f"📬 [{item.sender_name}]님의 긴급 메일 도착!\n'{item.subject[:22]}...'"
        self.speech_bubble.show_message(msg, duration_ms=8500)
        if not self._is_blocked_by_arena_or_hidden() and not self.is_action_busy(include_locomotion=False):
            self.trigger_3d_action("Wave", emotion="excited")

    def set_scale_factor(self, scale: float, show_bubble: bool = True) -> None:
        self._scale_factor = round(max(0.10, min(1.80, float(scale))), 2)
        self._live_head_anchor = None
        self._live_hand_anchor = None
        self._prefs.scale_factor = self._scale_factor
        self._prefs.scale_user_set = True
        self._prefs.save(self.char_id)
        self._run_js(
            f"typeof window.setScaleFactor === 'function' && "
            f"window.setScaleFactor({self._scale_factor:.2f});"
        )
        self._reposition_stolen_piece_widget()
        if hasattr(self, "carried_stone_widget"):
            self.carried_stone_widget.set_scale_factor(self._scale_factor)
            self._reposition_carried_stone_widget()
        if hasattr(self, "speech_bubble") and self.speech_bubble.isVisible():
            self.speech_bubble.reposition()
        if show_bubble and not self.chat_bar.isVisible():
            self.speech_bubble.show_message(
                f"크기 조절: {int(self._scale_factor * 100)}% 🔍",
                duration_ms=1600,
            )

    def _reposition_stolen_piece_widget(self) -> None:
        """Anchors StolenPieceWidget directly onto the character's raised hands with zero white gap."""
        if not hasattr(self, "stolen_piece_widget") or self.stolen_piece_widget is None:
            return
        hand_anchor = getattr(self, "_live_hand_anchor", None)
        head_anchor = getattr(self, "_live_head_anchor", None)
        if hand_anchor is not None:
            hx, hy = hand_anchor
        elif head_anchor is not None:
            hx, hy = head_anchor[0], head_anchor[1] + int(22 * max(0.10, self._scale_factor))
        else:
            s = max(0.10, min(1.80, float(self._scale_factor)))
            hx = self.WINDOW_W // 2
            hy = int(469.1 - 155.0 * s)
        card_w = self.stolen_piece_widget.width()
        card_h = self.stolen_piece_widget.height()
        tx = max(4, min(self.WINDOW_W - card_w - 4, int(hx - card_w // 2)))
        ty = max(4, min(self.WINDOW_H - card_h - 4, int(hy - card_h + 10)))
        if (tx, ty) != (self.stolen_piece_widget.x(), self.stolen_piece_widget.y()):
            self.stolen_piece_widget.move(tx, ty)

    def _reposition_carried_stone_widget(self) -> None:
        """Anchors CarriedStoneWidget directly onto the pet's hands while transporting a stone to the cairn."""
        if not hasattr(self, "carried_stone_widget") or self.carried_stone_widget is None:
            return
        hand_anchor = getattr(self, "_live_hand_anchor", None)
        head_anchor = getattr(self, "_live_head_anchor", None)
        if hand_anchor is not None:
            hx, hy = hand_anchor
        elif head_anchor is not None:
            hx, hy = head_anchor[0], head_anchor[1] + int(20 * max(0.10, self._scale_factor))
        else:
            s = max(0.10, min(1.80, float(self._scale_factor)))
            hx = self.WINDOW_W // 2
            hy = int(469.1 - 150.0 * s)
        cw = self.carried_stone_widget.width()
        ch = self.carried_stone_widget.height()
        tx = max(4, min(self.WINDOW_W - cw - 4, int(hx - cw // 2)))
        ty = max(4, min(self.WINDOW_H - ch - 4, int(hy - ch + 8)))
        if (tx, ty) != (self.carried_stone_widget.x(), self.carried_stone_widget.y()):
            self.carried_stone_widget.move(tx, ty)

    def _reposition_carried_folder_widget(self) -> None:
        """Anchors CarriedFolderWidget onto the pet's raised hands during folder heist or dual-pet pass game."""
        if not hasattr(self, "carried_folder_widget") or self.carried_folder_widget is None:
            return
        hand_anchor = getattr(self, "_live_hand_anchor", None)
        head_anchor = getattr(self, "_live_head_anchor", None)
        if hand_anchor is not None:
            hx, hy = hand_anchor
        elif head_anchor is not None:
            hx, hy = head_anchor[0], head_anchor[1] + int(18 * max(0.10, self._scale_factor))
        else:
            s = max(0.10, min(1.80, float(self._scale_factor)))
            hx = self.WINDOW_W // 2
            hy = int(469.1 - 152.0 * s)
        fw = self.carried_folder_widget.width()
        fh = self.carried_folder_widget.height()
        tx = max(4, min(self.WINDOW_W - fw - 4, int(hx - fw // 2)))
        ty = max(4, min(self.WINDOW_H - fh - 4, int(hy - fh + 10)))
        if (tx, ty) != (self.carried_folder_widget.x(), self.carried_folder_widget.y()):
            self.carried_folder_widget.move(tx, ty)

    def set_intermittent_gaze_enabled(self, enabled: bool) -> None:
        self._intermittent_gaze_enabled = bool(enabled)
        self._prefs.intermittent_gaze = self._intermittent_gaze_enabled
        self._prefs.save(self.char_id)
        if not self._intermittent_gaze_enabled:
            self._run_js(
                "typeof window.setGazeAttentionWeight === 'function' && "
                "window.setGazeAttentionWeight(1.0);"
            )

    def set_meadow_trail_enabled(self, enabled: bool) -> None:
        self._meadow_trail_enabled = bool(enabled)
        self._prefs.meadow_trail = self._meadow_trail_enabled
        self._prefs.save(self.char_id)
        self._run_js(
            f"typeof window.setMeadowTrailEnabled === 'function' && "
            f"window.setMeadowTrailEnabled({'true' if self._meadow_trail_enabled else 'false'});"
        )

    def feed_snack(self, snack_key: Optional[str] = None, drop_on_desktop: bool = True) -> None:
        if self._is_blocked_by_arena_or_hidden():
            return
        coord = getattr(self, "coordinator", None)
        if coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self._last_user_activity_time = time.perf_counter()
        self._is_napping = False
        self.cancel_all_active_actions()
        self._decision_timer.stop()

        if not snack_key or snack_key not in SNACK_CATALOG:
            snack_key = random.choice(list(SNACK_CATALOG.keys()))
        info = SNACK_CATALOG[snack_key]

        if drop_on_desktop and hasattr(self, "desktop_snack_widget"):
            avail = self._current_available_geometry()
            floor_y = self._taskbar_floor_y(avail)
            min_x = float(avail.left() + 30)
            max_x = float(max(avail.left() + 60, avail.right() - self.WINDOW_W - 30))
            offset = random.uniform(160.0, 260.0) * (1.0 if self._pos_x < (min_x + max_x) * 0.5 else -1.0)
            target_win_x = max(min_x, min(max_x, self._pos_x + offset))
            target_win_y = max(float(avail.top() + 40), min(floor_y, self._pos_y + random.uniform(-45.0, 25.0)))
            foot_gx = int(round(target_win_x + self.WINDOW_W // 2))
            foot_gy = int(round(target_win_y + self.VIEWPORT_RECT.bottom() - 18))

            self.desktop_snack_widget.set_snack(snack_key)
            self.desktop_snack_widget.show_at(foot_gx, foot_gy, always_on_top=self._always_on_top)
            self._snack_chase_target = (target_win_x, target_win_y)
            self._snack_chase_key = snack_key
            self._snack_chase_start = time.perf_counter()
            self._state = PetState.RUN
            dx, dy = target_win_x - self._pos_x, target_win_y - self._pos_y
            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            self._prime_locomotion_launch(dx, dy, (self._run_speed * 1.15) * scale_mult)
            self.trigger_3d_action("Run", emotion="excited")
            self.speech_bubble.show_message(
                f"우와!! {info['icon']} [{info['name']}] 발견! 달려가서 먹을래요~! 🏃💨",
                duration_ms=2800,
            )
            return

        self._snack_chase_key = snack_key
        self._eat_dropped_snack_now()

    def _eat_dropped_snack_now(self) -> None:
        snack_key = self._snack_chase_key or "cotton_candy"
        info = SNACK_CATALOG.get(snack_key, SNACK_CATALOG["cotton_candy"])
        self._snack_chase_target = None
        self._snack_chase_key = None
        if hasattr(self, "desktop_snack_widget"):
            self.desktop_snack_widget.hide_snack()
        if self._state in {PetState.RUN, PetState.WALK}:
            self._state = PetState.IDLE
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
        self._current_stage_yaw = 0.0
        self._set_3d_facing(0)
        self.trigger_3d_action("Snack", duration_ms=3600, emotion="loving", speech_ms=3600)

        gold_gain = int(info.get("gold", 25))
        xp_gain = int(info.get("xp", 15))
        if hasattr(self, "rpg_state"):
            self.rpg_state.gold += gold_gain
            self.rpg_state.add_pet_xp(xp_gain)
            self.rpg_state.save()
            self._sync_rpg_to_js()
            if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
                self.rpg_hub.refresh_ui()

        base_msg = str(info["msg_t"] if self.char_id == "tree" else info["msg_p"])
        self.speech_bubble.show_message(
            f"{base_msg}\n(+{gold_gain}G · +{xp_gain}XP 행복 버프!)",
            duration_ms=6500,
            replies=[
                ("🍓 다른 간식도 줄게!", "reply_snack"),
                ("🥰 기분 최고지?", "reply_chat_happy"),
                ("💃 신나게 춤추자!", "reply_dance"),
            ],
        )
        self._schedule_next_decision(4200, 6000)

    def trigger_emotion(self, emotion_name: str) -> None:
        if self._is_blocked_by_arena_or_hidden():
            return
        coord = getattr(self, "coordinator", None)
        if coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        canonical = _normalize_emotion(emotion_name) or "happy"
        self._last_user_activity_time = time.perf_counter()
        self._is_napping = False
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._set_3d_facing(0)

        emotion_map: dict[str, tuple[str, str]] = {
            "happy": ("Wave", "헤헤! 오늘 너무너무 기분 좋은 날이야! 😊🌈"),
            "excited": ("HappySpin", "와아~! 너무 신나서 심장이 두근두근해! 😆✨"),
            "curious": ("Curious", "응? 그건 무슨 뜻이야? 더 자세히 알려줘! 🦄🔍"),
            "sleepy": ("Sleepy", "하아암... 졸려... 몽실몽실 구름 이불 덮을래... 😴💤"),
            "shy": ("Shy", "으앗... 그렇게 칭찬해주면 부끄럽잖아... 볼 빨개졌어... 😳💕"),
            "surprised": ("Jump", "우와 깜짝이야! 눈이 휘둥그레졌어! 😲⚡"),
            "pouty": ("Pout", "흥칫뿡! 나 삐졌어... 그래도 솜사탕 주면 풀릴지도! 😤🍬"),
            "loving": ("Love", "너와 함께 있어서 정말 행복해! 언제나 사랑해! 🥰💖"),
            "sad": ("Sad", "훌쩍... 시무룩해졌어... 따뜻하게 안아줄래...? 🥺💧"),
            "proud": ("Proud", "짜잔! 내가 해냈어! 역시 난 천재 유니콘이야! 🌟😎"),
        }
        action, bubble_text = emotion_map.get(canonical, ("Wave", "헤헤! 🌈"))
        self.trigger_3d_action(action, duration_ms=3400, emotion=canonical, speech_ms=3400)
        self.speech_bubble.show_message(bubble_text, duration_ms=3500)
        self._schedule_next_decision(3500, 5000)

    def _set_3d_facing(self, direction: int) -> None:
        d = int(direction)
        if self._last_facing_dir == d:
            return
        self._last_facing_dir = d
        self._run_js(
            f"typeof window.setFacingDirection === 'function' && "
            f"window.setFacingDirection({d});"
        )

    def _set_stage_yaw_override(self, yaw: Optional[float]) -> None:
        if yaw is None:
            if self._last_sent_yaw is None:
                return
            self._last_sent_yaw = None
            self._last_yaw_ipc_time = time.perf_counter()
            self._run_js("typeof window.setStageYawOverride === 'function' && window.setStageYawOverride(null);")
            return
        now = time.perf_counter()
        if self._last_sent_yaw is not None:
            ang_diff = abs((yaw - self._last_sent_yaw + math.pi) % (2.0 * math.pi) - math.pi)
            if ang_diff < 0.025:
                return
            if (now - self._last_yaw_ipc_time) < 0.033:
                return
        self._last_sent_yaw = yaw
        self._last_yaw_ipc_time = now
        self._run_js(
            f"typeof window.setStageYawOverride === 'function' && "
            f"window.setStageYawOverride({yaw:.3f});"
        )

    def _set_locomotion_velocity(self, vx: float, vy: float) -> None:
        now = time.perf_counter()
        prev_vx, prev_vy = self._last_loco_vel_sent
        dv = math.hypot(vx - prev_vx, vy - prev_vy)
        is_stop = (vx == 0.0 and vy == 0.0)
        if not is_stop:
            if dv < 12.0 or (now - self._last_loco_vel_time) < 0.033:
                return
        elif prev_vx == 0.0 and prev_vy == 0.0:
            return
        self._last_loco_vel_sent = (vx, vy)
        self._last_loco_vel_time = now
        self._run_js(
            f"typeof window.setLocomotionVelocity === 'function' && "
            f"window.setLocomotionVelocity({vx:.1f}, {vy:.1f});"
        )

    def _send_locomotion_batch(
        self,
        yaw: Optional[float],
        vx: float,
        vy: float,
        facing: int,
        force: bool = False,
        snap: bool = False,
    ) -> None:
        """Combines yaw, locomotion speed, and facing into a low-overhead Chromium IPC call (0Hz on steady straight segments)."""
        now = time.perf_counter()
        cur_speed = math.hypot(vx, vy)
        ang_jump = (
            abs((yaw - self._last_sent_yaw + math.pi) % (2.0 * math.pi) - math.pi)
            if (yaw is not None and self._last_sent_yaw is not None)
            else (9.9 if yaw != self._last_sent_yaw else 0.0)
        )
        speed_diff = abs(cur_speed - getattr(self, "_last_sent_speed", 0.0))
        facing_changed = (int(facing) != self._last_facing_dir)
        if not force and not snap:
            if ang_jump < 0.018 and speed_diff < 8.0 and not facing_changed:
                return
            if (now - self._last_loco_batch_time) < 0.024:
                return
        self._last_loco_batch_sig = (round(yaw, 3) if yaw is not None else None, round(cur_speed / 4.0), int(facing))
        self._last_loco_batch_time = now
        self._last_sent_yaw = yaw
        self._last_sent_speed = cur_speed
        self._last_loco_vel_sent = (vx, vy)
        self._last_facing_dir = int(facing)
        yaw_arg = "null" if yaw is None else f"{yaw:.3f}"
        snap_arg = "true" if snap else "false"
        self._run_js(
            f"typeof window.setLocomotionBatch === 'function' && "
            f"window.setLocomotionBatch({yaw_arg}, {vx:.1f}, {vy:.1f}, {int(facing)}, {snap_arg});"
        )

    def _prime_locomotion_launch(self, dx: float, dy: float, speed: float) -> None:
        """Primes stage yaw, damped initial velocity, and locomotion IPC without raw pixel displacement."""
        dist = math.hypot(dx, dy)
        if dist <= 2.0:
            return
        iyaw = math.atan2(dx, dy * 0.82 if abs(dx) > 6.0 else dy)
        self._current_stage_yaw = iyaw
        ux, uy = dx / dist, dy / dist
        init_vx, init_vy = ux * speed, uy * speed
        self._vel_x, self._vel_y = init_vx * 0.85, init_vy * 0.85
        self._send_locomotion_batch(iyaw, init_vx, init_vy, 1 if ux >= 0 else -1, force=True, snap=True)

    def _sync_movement_facing(
        self,
        prev_x: float,
        prev_y: float,
        dt: float,
        fallback_dx: float = 0.0,
        fallback_dy: float = 0.0,
        snap: bool = False,
    ) -> None:
        """Computes smoothly filtered 3D stage yaw from actual screen displacement (post-clamp & post-recoil)."""
        safe_dt = max(0.008, dt)
        act_vx = (self._pos_x - prev_x) / safe_dt + getattr(self, "_phys_vx", 0.0)
        act_vy = (self._pos_y - prev_y) / safe_dt + getattr(self, "_phys_vy", 0.0)
        act_mag = math.hypot(act_vx, act_vy)
        if act_mag > 3.5:
            vx_use, vy_use = act_vx, act_vy
        elif math.hypot(fallback_dx, fallback_dy) > 1.0:
            vx_use, vy_use = fallback_dx, fallback_dy
        else:
            return
        # Slight 0.82 foreshortening on screen-Y keeps diagonal/upward walks visually crisp in 2.5D perspective
        target_yaw = math.atan2(vx_use, vy_use * 0.82 if abs(vx_use) > 6.0 else vy_use)
        prev_yaw = self._current_stage_yaw
        diff = (target_yaw - prev_yaw + math.pi) % (2.0 * math.pi) - math.pi
        ang_diff = abs(diff)
        hard_snap = bool(snap or ang_diff > 1.35)
        yaw_blend = 1.0 if hard_snap else (1.0 - math.exp(-14.0 * safe_dt))
        smoothed_yaw = math.atan2(
            math.sin(prev_yaw + diff * yaw_blend),
            math.cos(prev_yaw + diff * yaw_blend),
        )
        self._current_stage_yaw = smoothed_yaw
        if abs(vx_use) > 3.0:
            facing_dir = 1 if vx_use >= 0.0 else -1
        elif abs(fallback_dx) > 3.0:
            facing_dir = 1 if fallback_dx >= 0.0 else -1
        else:
            facing_dir = self._last_facing_dir or 0
        self._send_locomotion_batch(
            smoothed_yaw,
            act_vx if act_mag > 3.5 else vx_use,
            act_vy if act_mag > 3.5 else vy_use,
            facing_dir,
            snap=hard_snap,
        )

    def _set_3d_drag_state(self, active: bool, vx: float = 0.0, vy: float = 0.0) -> None:
        now = time.perf_counter()
        if active:
            if (now - getattr(self, "_last_drag_ipc_time", 0.0)) < 0.033:
                return
            self._last_drag_ipc_time = now
        else:
            self._last_drag_ipc_time = 0.0
        self._run_js(
            f"typeof window.setDragState === 'function' && "
            f"window.setDragState({'true' if active else 'false'}, {vx:.3f}, {vy:.3f});"
        )

    def _set_3d_falling_state(self, active: bool, vy: float = 0.0) -> None:
        now = time.perf_counter()
        if active:
            if (now - getattr(self, "_last_fall_ipc_time", 0.0)) < 0.033:
                return
            self._last_fall_ipc_time = now
        else:
            self._last_fall_ipc_time = 0.0
        self._run_js(
            f"typeof window.setFallingState === 'function' && "
            f"window.setFallingState({'true' if active else 'false'}, {vy:.3f});"
        )

    def _set_3d_petting_state(self, active: bool) -> None:
        self._run_js(
            f"typeof window.setPettingState === 'function' && "
            f"window.setPettingState({'true' if active else 'false'});"
        )

    def _trigger_3d_poke(self, zone: str) -> None:
        self._run_js(
            f"typeof window.triggerPokeReaction === 'function' && "
            f"window.triggerPokeReaction({json.dumps(zone)});"
        )

    def _on_web_loaded(self, ok: bool) -> None:
        self._web_ready = ok
        if ok:
            # Sync initial scale factor, meadow trail, and RPG state immediately;
            # defer greeting bubble & autonomous timer until Frame-2 'character_ready' signal!
            self._run_js(
                f"typeof window.setScaleFactor === 'function' && "
                f"window.setScaleFactor({self._scale_factor:.2f});"
            )
            self._run_js(
                f"typeof window.setMeadowTrailEnabled === 'function' && "
                f"window.setMeadowTrailEnabled({'true' if self._meadow_trail_enabled else 'false'});"
            )
            self._sync_rpg_to_js()
            if self.rpg_state.work_safe_mode:
                self.rpg_state.work_safe_mode = False
                self.rpg_state.save()
                self.set_work_safe_mode(False, show_bubble=False)
            if not self._greeting_shown and hasattr(self, "_startup_fallback_timer"):
                self._startup_fallback_timer.start()

    def _on_character_ready(self) -> None:
        """Triggered on WebGL Frame-2 character_ready signal (or 6s failsafe): shows greeting AFTER 3D model is visible."""
        if hasattr(self, "_startup_fallback_timer"):
            self._startup_fallback_timer.stop()
        self._character_ready = True
        if self._greeting_shown:
            return
        self._greeting_shown = True
        self._sync_rpg_to_js()
        self.trigger_3d_action("Wave", speech_ms=4200, emotion="happy")
        greeting_msg = (
            "안녕! 나는 숲속 요정 트리야! 🎄🌟\n오늘도 곁에서 조용히 응원할게!"
            if self.char_id == "tree"
            else "안녕! 나는 뽕뽕이야! 🦄🌈\n오늘도 바탕화면 힐링 동반자 준비 완료!"
        )
        greet_replies = (
            [("🌅 오늘 출석 선물 상자 열기! (무료)", "reply_morning_parcel")]
            if (self.char_id == "ppong" and self.rpg_state.can_claim_morning_parcel())
            else None
        )
        self.speech_bubble.show_message(
            greeting_msg,
            duration_ms=5200,
            replies=greet_replies,
        )
        if getattr(self.rpg_state, "zen_mode", False):
            self.set_zen_mode(True, show_bubble=False)
        if self.char_id == "tree":
            self._schedule_next_decision(58000, 96000, use_freq=False)
        else:
            self._schedule_next_decision(28000, 52000, use_freq=False)

    # -------------------------------------------------------------------------
    # Ambient Sanctuary · Desktop Folder Scan · State Sync
    # -------------------------------------------------------------------------
    def _read_win32_desktop_listview_positions(self) -> dict[str, tuple[float, float]]:
        return read_win32_desktop_listview_positions(self._current_available_geometry())

    def _scan_real_desktop_icons(self, force: bool = False) -> list[dict]:
        """Scans real Windows Desktop folders & files for ambient desktop folder play."""
        now = time.perf_counter()
        cached = getattr(self, "_cached_desktop_icons", None)
        last_scan = getattr(self, "_last_desktop_scan_ts", 0.0)
        if not force and cached is not None and (now - last_scan) < 2.5:
            return cached
        self._last_desktop_scan_ts = now

        lv_positions = self._read_win32_desktop_listview_positions()
        items: list[dict] = []
        try:
            home = Path.home()
            candidate_dirs = [
                home / "Desktop",
                home / "OneDrive" / "바탕 화면",
                home / "OneDrive" / "Desktop",
                Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop",
            ]
            seen_stems: set[str] = set()
            raw_entries: list[tuple[Path, bool, str, str, str, int]] = []

            for d in candidate_dirs:
                if not d.exists() or not d.is_dir():
                    continue
                for entry in sorted(d.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                    name = entry.name
                    if name.startswith(".") or name.lower() == "desktop.ini":
                        continue
                    ext = entry.suffix.lower()
                    short_name = entry.stem if ext in {".lnk", ".url"} else name
                    short_clean = short_name.replace(" - 바로 가기", "").strip()
                    key_lower = short_clean.lower()
                    if not short_clean or key_lower in seen_stems:
                        continue
                    seen_stems.add(key_lower)

                    if entry.is_dir():
                        kind, icon_ch, aura, max_hp = "folder", "📁", "range", 7
                    elif ext in {".xls", ".xlsx", ".csv"}:
                        kind, icon_ch, aura, max_hp = "xlsx", "📊", "slow", 6
                    elif ext in {".pdf", ".ppt", ".pptx"}:
                        kind, icon_ch, aura, max_hp = "pdf", "📑", "wall", 6
                    elif ext in {".doc", ".docx", ".txt", ".md", ".hwp"}:
                        kind, icon_ch, aura, max_hp = "docx", "📄", "wall", 5
                    else:
                        kind, icon_ch, aura, max_hp = "docx", "🗂️", "wall", 5
                    raw_entries.append((entry, entry.is_dir(), kind, f"{icon_ch} {short_clean[:14]}", aura, max_hp))
                    if len(raw_entries) >= 16:
                        break
                if len(raw_entries) >= 16:
                    break

            # Also include any SysListView32 desktop icons (e.g. 휴지통 / 내 PC) not in filesystem folders
            for lv_name, (lv_nx, lv_ny) in lv_positions.items():
                if lv_name not in seen_stems and len(raw_entries) < 16:
                    seen_stems.add(lv_name)
                    if "휴지통" in lv_name or "recycle" in lv_name:
                        raw_entries.append((Path(lv_name), False, "trash", "🗑️ 휴지통", "gold", 8))
                    elif "pc" in lv_name or "컴퓨터" in lv_name:
                        raw_entries.append((Path(lv_name), False, "pc", "💻 내 PC", "atk", 8))
                    else:
                        raw_entries.append((Path(lv_name), False, "folder", f"📁 {lv_name[:14]}", "range", 7))

            placed_coords: list[tuple[float, float]] = []
            for idx, (entry_path, _is_dir, kind, label_str, aura, max_hp) in enumerate(raw_entries):
                stem_key = entry_path.stem.replace(" - 바로 가기", "").strip().lower()
                full_key = entry_path.name.lower()
                pos = lv_positions.get(stem_key) or lv_positions.get(full_key)

                # If SysListView32 gave a valid battlefield coordinate (outside bottom-left Sanctuary), use it directly!
                if pos is not None and not (pos[0] < 0.18 and pos[1] < 0.25):
                    nx, ny = pos[0], pos[1]
                    nx = max(0.18, min(0.86, nx))
                    ny = max(0.18, min(0.84, ny))
                else:
                    # Derive a natural scattered desktop layout across the battlefield from the real file's identity & mtime
                    try:
                        st_val = int(entry_path.stat().st_mtime)
                    except Exception:
                        st_val = 0
                    h_seed = sum((i + 1) * ord(ch) for i, ch in enumerate(full_key)) + st_val % 997 + idx * 137
                    col_bands = [0.74, 0.58, 0.42, 0.27]
                    band_x = col_bands[idx % len(col_bands)]
                    jitter_x = (((h_seed >> 2) % 11) - 5) * 0.011
                    nx = max(0.20, min(0.84, band_x + jitter_x))
                    # Spread vertically across the corridor so icons form natural obstacles & choke points
                    row_slot = (idx // len(col_bands))
                    base_y = 0.23 + ((row_slot * 0.21 + (idx % 3) * 0.19 + ((h_seed % 17) * 0.012)) % 0.60)
                    ny = max(0.19, min(0.83, base_y))

                # Push apart slightly if two icons overlap too closely
                for _attempt in range(8):
                    conflict = False
                    for px, py in placed_coords:
                        if math.hypot(nx - px, ny - py) < 0.115:
                            conflict = True
                            ny = 0.19 + ((ny - 0.19 + 0.135) % 0.64)
                            nx = max(0.20, min(0.84, nx + (0.04 if idx % 2 == 0 else -0.04)))
                            break
                    if not conflict:
                        break

                placed_coords.append((nx, ny))
                items.append({
                    "id": f"real_ico_{idx}",
                    "fileKey": stem_key,
                    "kind": kind,
                    "label": label_str,
                    "aura": aura,
                    "nx": round(nx, 4),
                    "ny": round(ny, 4),
                    "maxHp": max_hp,
                })
        except Exception:
            pass
        self._cached_desktop_icons = items
        return items

    def _sync_rpg_to_js(self) -> None:
        if not self._web_ready or not hasattr(self, "rpg_state"):
            return
        self.rpg_state.tick_farm_growth()
        payload_dict = self.rpg_state.to_js_payload()
        real_icons = self._scan_real_desktop_icons()
        if real_icons:
            payload_dict["desktopIcons"] = real_icons
        payload_json = json.dumps(payload_dict, ensure_ascii=False)
        xp_json = json.dumps(self.rpg_state.skill_xp, ensure_ascii=False)
        self._run_js(
            f"if (typeof window.syncRPGStateFromPython === 'function') window.syncRPGStateFromPython({payload_json}); "
            f"if (typeof window.setSoloSkillXP === 'function') window.setSoloSkillXP({xp_json});"
        )

    def _on_farm_growth_tick(self) -> None:
        if not hasattr(self, "rpg_state"):
            return
        prev_stage = self.rpg_state.farm_stage
        newly_ready = self.rpg_state.tick_farm_growth()
        new_stage = self.rpg_state.farm_stage
        if newly_ready or new_stage != prev_stage:
            self._sync_rpg_to_js()
            if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
                self.rpg_hub.refresh_ui()
            coord = getattr(self, "coordinator", None)
            if newly_ready and self.isVisible() and not self.chat_bar.isVisible() and not getattr(self.rpg_state, "zen_mode", False) and not getattr(coord, "ghost_mode_active", False):
                self.speech_bubble.show_message(
                    "🌾 [3D 미니 텃밭] 황금 작물이 다 자랐어요! 힐링 쉼터(Ctrl+R)에서 수확해보세요! ✨",
                    duration_ms=3800,
                )

    def toggle_rpg_hub(self) -> None:
        coord = getattr(self, "coordinator", None)
        if self.char_id == "tree" and coord is not None and getattr(coord, "ppong_win", None) is not None and coord.ppong_win is not self:
            if coord.ppong_win.rpg_hub.isVisible():
                coord.ppong_win.rpg_hub.hide()
            else:
                coord.ppong_win._sync_rpg_to_js()
                coord.ppong_win.rpg_hub.show_beside_pet(self.frameGeometry())
                self.trigger_3d_action("Curious", emotion="curious")
            return
        if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
            self.rpg_hub.hide()
        else:
            self.show_rpg_hub()

    def show_rpg_hub(self) -> None:
        coord = getattr(self, "coordinator", None)
        if self.char_id == "tree" and coord is not None and getattr(coord, "ppong_win", None) is not None and coord.ppong_win is not self:
            coord.ppong_win._sync_rpg_to_js()
            coord.ppong_win.rpg_hub.show_beside_pet(self.frameGeometry())
            self.trigger_3d_action("Curious", emotion="curious")
            return
        if hasattr(self, "rpg_hub"):
            self._sync_rpg_to_js()
            self.rpg_hub.show_beside_pet(self.frameGeometry())
            self.trigger_3d_action("Curious", emotion="curious")

    toggle_ambient_hub = toggle_rpg_hub

    def open_expedition_popup(self) -> None:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "open_expedition_popup"):
            coord.open_expedition_popup(self)

    def open_diorama_popup(self) -> None:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "open_diorama_popup"):
            coord.open_diorama_popup(self)

    def trigger_micro_event_now(self) -> None:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "trigger_micro_event_now"):
            coord.trigger_micro_event_now(open_card=True)

    trigger_debug_micro_event = trigger_micro_event_now

    def show_rpg_bag_hub(self) -> None:
        coord = getattr(self, "coordinator", None)
        if self.char_id == "tree" and coord is not None and getattr(coord, "ppong_win", None) is not None and coord.ppong_win is not self:
            coord.ppong_win._sync_rpg_to_js()
            coord.ppong_win.rpg_hub.open_bag_tab(self.frameGeometry())
            self.trigger_3d_action("Curious", emotion="happy")
            return
        if hasattr(self, "rpg_hub"):
            self._sync_rpg_to_js()
            self.rpg_hub.open_bag_tab(self.frameGeometry())
            self.trigger_3d_action("Curious", emotion="happy")

    def _activate_and_focus_pet(self) -> None:
        """Marks this pet as selected for global shortcuts without stealing Z-order above open popup menus."""
        self._last_selected_time = time.perf_counter()
        coord = getattr(self, "coordinator", None)
        if coord is not None:
            coord.selected_pet = self
        if self.is_popup_menu_open():
            return
        try:
            if not self.web_view.hasFocus():
                self.web_view.setFocus(Qt.FocusReason.MouseFocusReason)
        except Exception:
            pass

    def _resolve_shortcut_pet(self) -> DesktopPetWindow:
        """Returns the pet that should receive global shortcuts (hovered pet or last selected pet)."""
        coord = getattr(self, "coordinator", None)
        if coord is not None:
            cursor = QCursor.pos()
            for w in (coord.ppong_win, coord.tree_win):
                if w.isVisible():
                    lp = w.mapFromGlobal(cursor)
                    if 0 <= lp.x() < w.width() and 0 <= lp.y() < w.height() and w._is_point_on_character(lp.x(), lp.y(), pad=18):
                        return w
            sel = getattr(coord, "selected_pet", None)
            if sel is not None and sel.isVisible():
                return sel
        return self

    def dispatch_pet_hotkey(self, key_code: int, ctrl: bool = False, shift: bool = False, is_text_input: bool = False) -> bool:
        """Unified debounced hotkey dispatcher supporting Qt KeyPress, QShortcut, and Win32 RawInput."""
        token = ""
        if key_code in (int(Qt.Key.Key_Escape), 0x1B):
            token = "ESC"
        elif key_code in (int(Qt.Key.Key_Equal), int(Qt.Key.Key_Plus), 0xBB, 0x6B, ord("="), ord("+")):
            token = "+"
        elif key_code in (int(Qt.Key.Key_Minus), int(Qt.Key.Key_Underscore), 0xBD, 0x6D, ord("-"), ord("_")):
            token = "-"
        elif ord("0") <= key_code <= ord("9"):
            token = chr(key_code)
        elif 0x60 <= key_code <= 0x69:
            token = str(key_code - 0x60)
        elif ord("A") <= key_code <= ord("Z"):
            token = chr(key_code)
        elif ord("a") <= key_code <= ord("z"):
            token = chr(key_code).upper()
        else:
            return False

        is_valid = False
        if ctrl and shift and token in {"W", "Z", "D", "E"}:
            is_valid = True
        elif ctrl and not shift and token in {"R", "G", "M", "I", "T", "Q", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "+", "-"}:
            is_valid = True
        elif not ctrl and not shift and not is_text_input:
            if token == "F":
                is_valid = True
            elif token == "ESC" and self.is_popup_menu_open():
                is_valid = True

        if not is_valid:
            return False

        now = time.perf_counter()
        sig = f"{int(ctrl)}:{int(shift)}:{token}"
        cls = DesktopPetWindow
        if getattr(cls, "_last_hotkey_sig", "") == sig and (now - getattr(cls, "_last_hotkey_ts", 0.0)) < 0.24:
            return True
        cls._last_hotkey_sig = sig
        cls._last_hotkey_ts = now

        if ctrl and shift and token == "W":
            self.set_work_safe_mode(not self.rpg_state.work_safe_mode, show_bubble=True)
            return True
        if ctrl and shift and token == "Z":
            self.set_zen_mode(not getattr(self.rpg_state, "zen_mode", False), show_bubble=True)
            return True
        if ctrl and shift and token == "D":
            self.open_diorama_popup()
            return True
        if ctrl and shift and token == "E":
            self.trigger_micro_event_now()
            return True

        if ctrl and not shift:
            if token == "R":
                self.toggle_rpg_hub()
            elif token == "G":
                self.toggle_ai_chat()
            elif token == "M":
                self.toggle_outlook_hud()
            elif token == "I":
                self.show_rpg_bag_hub()
            elif token == "T":
                self.set_always_on_top(not self._always_on_top)
            elif token == "Q":
                QApplication.instance().quit()
            elif token == "1":
                self.start_spider_swing()
            elif token == "2":
                self.start_hide_and_seek()
            elif token == "3":
                self.start_screen_content_heist()
            elif token == "4":
                self.start_magic_doodle()
            elif token == "5":
                self.start_superman_fly()
            elif token == "6":
                self.run_pc_cleanup(show_bubble=True)
            elif token == "7":
                self.open_alarm_manager()
            elif token == "8":
                self.start_mouse_evasion(mode="velocity", manual=True)
            elif token == "9":
                self.start_omnidirectional_roam(mode="walk", manual=True)
            elif token == "0":
                self.set_scale_factor(0.20)
            elif token == "+":
                self.set_scale_factor(self._scale_factor + 0.10)
            elif token == "-":
                self.set_scale_factor(self._scale_factor - 0.10)
            return True

        if token == "F":
            self.feed_snack()
            return True
        if token == "ESC" and self.is_popup_menu_open():
            self.radial_menu.close_all()
            return True
        return False

    def _is_point_on_character(self, lx: float, ly: float, pad: int = 10) -> bool:
        """Returns True when (lx, ly) inside the overlay lies on the rendered 3D character."""
        sc = max(0.10, float(getattr(self, "_scale_factor", 0.20)))
        est_w = int(max(136, min(380, 420 * sc + 64)))
        est_h = int(max(156, min(460, 460 * sc + 72)))
        cx = self.WINDOW_W // 2
        bottom_y = int(round(508.0))
        rect = QRect(cx - est_w // 2, bottom_y - est_h, est_w, est_h)
        if self._live_body_rect is not None and self._live_body_rect.width() > 4:
            rect = rect.united(self._live_body_rect)
        return rect.adjusted(-pad, -pad, pad, pad).contains(int(round(lx)), int(round(ly)))

    def _is_point_over_any_popup_window(self, global_pt: QPoint) -> bool:
        """Returns True if global_pt lies inside any visible popup window (radial menu, sub-panel, RPG hub, chat, outlook, alarm)."""
        pets = [self]
        coord = getattr(self, "coordinator", None)
        if coord is not None:
            for w in (getattr(coord, "ppong_win", None), getattr(coord, "tree_win", None)):
                if w is not None and w not in pets:
                    pets.append(w)
        for p in pets:
            rm = getattr(p, "radial_menu", None)
            if rm is not None and rm.isVisible():
                if rm.frameGeometry().contains(global_pt):
                    return True
                sub = getattr(rm, "_sub_panel", None)
                if sub is not None and sub.isVisible() and sub.frameGeometry().contains(global_pt):
                    return True
            for attr in ("rpg_hub", "chat_window", "outlook_hud", "_alarm_manager_dialog", "desktop_snack_widget"):
                pop = getattr(p, attr, None)
                if pop is not None and pop.isVisible() and pop.frameGeometry().contains(global_pt):
                    return True
            sb = getattr(p, "speech_bubble", None)
            if sb is not None and sb.isVisible() and sb.is_interactive() and sb.frameGeometry().contains(global_pt):
                return True
        coord = getattr(self, "coordinator", None)
        if coord is not None:
            for pop in (
                getattr(coord, "_expedition_popup", None),
                getattr(coord, "_diorama_popup", None),
                getattr(getattr(coord, "micro_event_director", None), "beacon", None),
                getattr(getattr(coord, "micro_event_director", None), "dialog", None),
            ):
                if pop is not None and pop.isVisible() and pop.frameGeometry().contains(global_pt):
                    return True
        return False

    def is_click_through_active(self) -> bool:
        return bool(self._click_through_active)

    def set_ghost_mode(self, enabled: bool) -> None:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "set_ghost_mode"):
            coord.set_ghost_mode(bool(enabled))

    def toggle_ghost_mode(self) -> None:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "toggle_ghost_mode"):
            coord.toggle_ghost_mode()

    def _set_win32_click_through(self, enable: bool) -> None:
        """Caches and toggles Win32 WS_EX_TRANSPARENT via core.win32_desktop."""
        enable = bool(enable)
        if self._click_through_active is enable:
            return
        self._click_through_active = enable
        set_window_click_through(int(self.winId()), enable)

    def _sync_dynamic_click_through_and_opacity(self) -> None:
        """Synchronizes tight-hitbox Win32 click-through AND Ghost / Focus / Stillness opacity."""
        if not self.isVisible():
            return
        coord = getattr(self, "coordinator", None)
        if coord is not None and getattr(coord, "ghost_mode_active", False):
            self._set_win32_click_through(True)
            g_op = float(getattr(self._prefs, "ghost_mode_opacity", 0.25))
            if abs(self.windowOpacity() - g_op) > 0.015:
                self._current_opacity = g_op
                self.setWindowOpacity(g_op)
            return
        now = time.perf_counter()
        cursor = QCursor.pos()
        local_pt = self.mapFromGlobal(cursor)
        in_widget = 0 <= local_pt.x() < self.width() and 0 <= local_pt.y() < self.height()
        hit_pad = 22 if not self._click_through_active else 8
        on_char = in_widget and self._is_point_on_character(local_pt.x(), local_pt.y(), pad=hit_pad)
        if on_char or self._state not in {PetState.IDLE, PetState.SITTING}:
            if on_char or self._is_dragging or self.speech_bubble.isVisible() or self.chat_bar.isVisible():
                self._stillness_start_time = now
            elif self._state not in {PetState.IDLE, PetState.SITTING}:
                self._stillness_start_time = now

        # 1. Dynamic Click-Through Check (Always pass clicks through to open Qt popup windows!)
        if self._is_point_over_any_popup_window(cursor):
            want_transparent = True
        elif self._is_dragging or self._left_pressed:
            want_transparent = False
        elif self.rpg_state.work_safe_mode or getattr(self.rpg_state, "zen_mode", False):
            want_transparent = True
        elif on_char:
            want_transparent = False
        else:
            want_transparent = True
        self._set_win32_click_through(want_transparent)

        # 2. Translucent Stillness & Hide-and-Seek Camouflage Check
        if getattr(self.rpg_state, "zen_mode", False):
            target_op = 0.72
        elif self.rpg_state.work_safe_mode:
            target_op = 0.78
        elif (
            self._is_dragging
            or self._left_pressed
            or self.chat_bar.isVisible()
            or self.speech_bubble.isVisible()
            or (hasattr(self, "radial_menu") and self.radial_menu.isVisible())
        ):
            target_op = 1.0
        elif self._state == PetState.HIDE_AND_SEEK and not self._peek_revealed:
            target_op = 0.38
        else:
            target_op = 1.0

        if target_op == 1.0 and self._current_opacity == 1.0:
            return

        self._current_opacity += (target_op - self._current_opacity) * 0.22
        if abs(self._current_opacity - target_op) < 0.012:
            self._current_opacity = target_op
        if abs(self._current_opacity - self.windowOpacity()) > 0.015:
            self.setWindowOpacity(self._current_opacity)

    def set_auto_start_windows(self, enabled: bool) -> bool:
        """Toggles HKCU Windows Startup registration and syncs across preferences."""
        enabled = bool(enabled)
        ok = set_windows_startup_enabled(enabled)
        self._prefs.auto_start_windows = enabled
        self._prefs.save(self.char_id)
        coord = getattr(self, "coordinator", None)
        if coord is not None:
            partner = coord.get_partner(self)
            if partner is not None:
                partner._prefs.auto_start_windows = enabled
                partner._prefs.save(partner.char_id)
        return ok

    def set_work_safe_mode(self, enabled: bool, show_bubble: bool = True, _sync_partner: bool = True) -> None:
        """Applies Win32 WS_EX_TRANSPARENT click-through & semi-opacity so work is never interrupted."""
        enabled = bool(enabled)
        if enabled and hasattr(self, "radial_menu"):
            self.radial_menu.close_all()
        self.rpg_state.work_safe_mode = enabled
        self.rpg_state.save()
        if hasattr(self, "act_work_safe") and self.act_work_safe.isChecked() != enabled:
            self.act_work_safe.blockSignals(True)
            self.act_work_safe.setChecked(enabled)
            self.act_work_safe.blockSignals(False)
        if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
            self.rpg_hub.refresh_ui()

        c = getattr(self, "coordinator", None)
        gh = bool(getattr(c, "ghost_mode_active", False))
        if not gh:
            zn = bool(getattr(self.rpg_state, "zen_mode", False))
            self._set_win32_click_through(enabled or zn)
            self._run_js(f"typeof window.setFocusCalmMode === 'function' && window.setFocusCalmMode({'true' if (enabled or zn) else 'false'});")
            self._current_opacity = 0.72 if zn else (0.78 if enabled else 1.0)
            self.setWindowOpacity(self._current_opacity)
        if _sync_partner:
            p = c.get_partner(self) if c is not None else None
            if p is not None: p.set_work_safe_mode(enabled, show_bubble=False, _sync_partner=False)
        if show_bubble and not gh:
            self.speech_bubble.show_message("💼 [업무 집중 모드 ON] 마우스 클릭이 뽕뽕이를 관통합니다! (해제: Ctrl+Shift+W 또는 쉼터)" if enabled else "🦄 [업무 집중 모드 OFF] 다시 뽕뽕이와 직접 교감할 수 있어요!", duration_ms=3500)

    def sync_appearance_to_js(self) -> None:
        self._sync_rpg_to_js()
        c = getattr(self, "coordinator", None)
        p = c.get_partner(self) if c is not None else None
        if p is not None and getattr(p, "_web_ready", False): p._sync_rpg_to_js()

    def set_render_suspended(self, suspended: bool) -> None:
        self._render_suspended = bool(suspended)
        self._run_js(f"typeof window.setRenderSuspended === 'function' && window.setRenderSuspended({'true' if self._render_suspended else 'false'});")
        if hasattr(self, "_cursor_timer"):
            self._cursor_timer.stop() if self._render_suspended else self._cursor_timer.start(140)
        if hasattr(self, "_hit_timer"):
            self._hit_timer.setInterval(400 if self._render_suspended else 55)

    def set_zen_mode(self, enabled: bool, show_bubble: bool = True, _sync_partner: bool = True) -> None:
        enabled = bool(enabled)
        self.rpg_state.zen_mode = enabled; self.rpg_state.save()
        self._prefs.zen_mode = enabled; self._prefs.save(self.char_id)
        if hasattr(self, "act_zen_mode") and self.act_zen_mode.isChecked() != enabled:
            self.act_zen_mode.blockSignals(True); self.act_zen_mode.setChecked(enabled); self.act_zen_mode.blockSignals(False)
        if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible(): self.rpg_hub.refresh_ui()
        c = getattr(self, "coordinator", None)
        gh = bool(getattr(c, "ghost_mode_active", False))
        if enabled:
            if hasattr(self, "radial_menu"): self.radial_menu.close_all()
            if c is not None and c.is_minigame_active(): c._stop_minigame()
            self.cancel_all_active_actions()
            av = self._current_available_geometry()
            self._pos_x = float(max(av.left() + 16, av.right() - self.WINDOW_W - (220 if self.char_id == "tree" else 56)))
            self._pos_y = self._taskbar_floor_y(av); self._update_window_pos()
            self._set_win32_click_through(True)
            self._run_js("typeof window.setFocusCalmMode === 'function' && window.setFocusCalmMode(true);")
            if not gh: self._current_opacity = 0.72; self.setWindowOpacity(0.72)
            self.set_render_suspended(True)
        elif not gh:
            fs_h = bool(c is not None and c.perch_controller.is_fullscreen_hidden())
            if not fs_h: self.set_render_suspended(False)
            self._run_js(f"typeof window.setFocusCalmMode === 'function' && window.setFocusCalmMode({'true' if self.rpg_state.work_safe_mode else 'false'});")
            self._set_win32_click_through(bool(self.rpg_state.work_safe_mode))
            self._current_opacity = 0.78 if self.rpg_state.work_safe_mode else 1.0
            self.setWindowOpacity(self._current_opacity)
            if not fs_h: self._schedule_next_decision(2200, 3800)
        if _sync_partner:
            p = c.get_partner(self) if c is not None else None
            if p is not None: p.set_zen_mode(enabled, show_bubble=False, _sync_partner=False)
            cw = getattr(getattr(c, "cairn_manager", None), "widget", None) if c is not None else None
            if cw is not None and hasattr(cw, "_set_3d_suspended") and not gh: cw._set_3d_suspended(enabled)
        if show_bubble and not gh:
            self.speech_bubble.show_message("🧘 [집중(Zen) 모드 ON] 조용히 반투명 대기하며 GPU 0 FPS 절전 중입니다. (Ctrl+Shift+Z)" if enabled else "🌸 [집중(Zen) 모드 OFF] 다시 활기찬 바탕화면 동반자로 돌아왔어요!", duration_ms=3200)

    def set_fullscreen_auto_hide(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.rpg_state.auto_hide_fullscreen = enabled
        self.rpg_state.save()
        self._prefs.auto_hide_fullscreen = enabled
        self._prefs.save(self.char_id)
        if not enabled:
            coord = getattr(self, "coordinator", None)
            pc = getattr(coord, "perch_controller", None) if coord is not None else None
            if pc is not None and pc.is_fullscreen_hidden():
                pc._apply_fullscreen_state(False)
        if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
            self.rpg_hub.refresh_ui()

    def set_cursor_avoid_mode(self, enabled: bool) -> None:
        en = bool(enabled)
        coord = getattr(self, "coordinator", None)
        peers = (coord.ppong_win, coord.tree_win) if coord is not None else (self,)
        for w in peers:
            w._prefs.avoid_mouse_cursor = en
            w._prefs.save(w.char_id)
        if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
            self.rpg_hub.refresh_ui()
        self.speech_bubble.show_message("🏃 커서 회피 ON!\n작업할 때 살짝 비켜줄게요~" if en else "🐾 커서 회피 OFF!\n가까이 있어도 도망가지 않을게요~", duration_ms=2200)

    def start_idle_dig(self, manual: bool = True) -> None:
        """Executes an idle treasure excavation via AmbientVisitorManager (or solo fallback)."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "visitor_manager"):
            coord.visitor_manager.trigger_idle_dig(manual=manual, pet=self)
            return
        self.play_solo_action("idle_dig", custom_speech="🔎 반짝이는 보물이 있을까? 흙을 살짝 파볼게요!", manual=manual)

    def start_window_perch(self, manual: bool = True) -> bool:
        """Perches the pet onto the top border of the active desktop window."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return False
        if getattr(getattr(self, "rpg_state", None), "zen_mode", False) or getattr(getattr(self, "_prefs", None), "zen_mode", False):
            return False
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "perch_controller"):
            return coord.perch_controller.try_perch_on_active_window(self, manual=manual)
        return False

    def place_visitor_treat(self, cost: int = 80) -> bool:
        """Spends Gold (`gold -= cost`) to place gourmet snack bait and attract a prop-matched GLB visitor."""
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "visitor_manager"):
            ok, _msg = coord.visitor_manager.place_visitor_treat(cost=cost)
            return ok
        return False

    def invite_random_visitor(self) -> bool:
        return self.place_visitor_treat(cost=80)

    def greet_visitor_action(self) -> bool:
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "visitor_manager"):
            ok, msg = coord.visitor_manager.greet_current_visitor()
            if not ok and self.isVisible():
                self.speech_bubble.show_message(msg, duration_ms=3000)
            return ok
        return False

    def open_focus_capsule_action(self) -> bool:
        ok, res = self.rpg_state.open_focus_capsule()
        msg = str(res.get("message", ""))
        if ok:
            self.sync_appearance_to_js()
            self.trigger_3d_action("HappySpin", emotion="excited")
        if self.isVisible() and msg:
            self.speech_bubble.show_message(msg, duration_ms=4400)
        if hasattr(self, "ambient_hub") and self.ambient_hub.isVisible():
            self.ambient_hub.set_feedback(msg)
            self.ambient_hub.refresh_ui()
        return ok

    def buy_focus_capsule_action(self) -> bool:
        ok, res = self.rpg_state.buy_and_open_capsule(cost=150)
        msg = str(res.get("message", ""))
        if ok:
            self.sync_appearance_to_js()
            self.trigger_3d_action("HappySpin", emotion="excited")
        if self.isVisible() and msg:
            self.speech_bubble.show_message(msg, duration_ms=4400)
        if hasattr(self, "ambient_hub") and self.ambient_hub.isVisible():
            self.ambient_hub.set_feedback(msg)
            self.ambient_hub.refresh_ui()
        return ok

    def claim_morning_parcel_action(self) -> bool:
        hint = self.memory_store.build_morning_greeting_hint() if hasattr(self, "memory_store") else ""
        ok, res = self.rpg_state.claim_morning_parcel(memory_hint=hint)
        msg = str(res.get("message", ""))
        if ok:
            self.trigger_3d_action("Jump", emotion="loving")
        if self.isVisible() and msg:
            self.speech_bubble.show_message(
                msg,
                duration_ms=5200,
                replies=[("🎁 집중 캡슐도 열어볼래!", "reply_open_capsule")] if self.rpg_state.capsules_available > 0 else None,
            )
        if hasattr(self, "ambient_hub") and self.ambient_hub.isVisible():
            self.ambient_hub.set_feedback(msg)
            self.ambient_hub.refresh_ui()
        return ok

    def start_micro_toy(self, toy_key: str) -> bool:
        """User-triggered 15~30s micro-toy (never auto-triggered)."""
        coord = getattr(self, "coordinator", None)
        if coord is not None and hasattr(coord, "micro_toys"):
            return coord.micro_toys.start_micro_toy(self, toy_key)
        return False

    def set_worldview_theme(self, theme_key: str) -> None:
        if theme_key not in WORLDVIEW_INFO:
            return
        self.rpg_state.worldview = theme_key
        self.rpg_state.save()
        self._sync_rpg_to_js()
        self._run_js(
            f"typeof window.applyWorldviewTheme === 'function' && "
            f"window.applyWorldviewTheme({json.dumps(theme_key)});"
        )
        if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
            self.rpg_hub.refresh_ui()
        meta = WORLDVIEW_INFO[theme_key]
        self.trigger_3d_action("HappySpin", emotion="excited")
        self.speech_bubble.show_message(
            f"🌌 세계관 전환 완료: [{meta['label']}]\n{meta['desc']} ✨",
            duration_ms=3600,
        )

    def start_roaming_excavation(self, manual: bool = True) -> None:
        """Roams across the desktop to locate a rich ore vein, then excavates with a 3D pickaxe."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return
        coord = getattr(self, "coordinator", None)
        if manual and coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        self.cancel_all_active_actions()
        self._decision_timer.stop()
        self._last_special_action_time = time.perf_counter()
        self._next_special_cooldown_sec = self._roll_next_special_cooldown()
        self._sync_rpg_to_js()

        pts = self._generate_2d_desktop_waypoints(1)
        self._excavating_target = pts[0] if pts else (self._pos_x, self._pos_y)
        self._state = PetState.EXCAVATING
        tx0, ty0 = self._excavating_target
        init_dx, init_dy = tx0 - self._pos_x, ty0 - self._pos_y
        scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
        self._prime_locomotion_launch(init_dx, init_dy, (self._run_speed * 1.0) * scale_mult)
        self.trigger_3d_action("Run", emotion="excited")
        self.speech_bubble.show_message(
            "⛏️ 바탕화면 광맥 탐지 완료! 채굴 포인트로 출동합니다~! 💎",
            duration_ms=3000,
        )

    def _on_js_bridge_event(self, payload: dict) -> None:
        """Handles real-time events emitted by index.html and solo_play.js via __PPONG_SYNC__."""
        if not isinstance(payload, dict) or not hasattr(self, "rpg_state"):
            return
        etype = payload.get("type", "")

        if etype == "character_ready":
            self._on_character_ready()
            return

        if etype == "subsystems_ready":
            self._sync_rpg_to_js()
            return

        if etype == "head_anchor":
            try:
                hx = int(payload.get("x", 220))
                hy = int(payload.get("y", 340))
                self._live_head_anchor = (hx, hy)
                hand_x = int(payload.get("hx", hx))
                hand_y = int(payload.get("hy", hy + 18))
                self._live_hand_anchor = (hand_x, hand_y)
                pw = int(payload.get("w", self.WINDOW_W))
                ph = int(payload.get("h", self.WINDOW_H))
                if (
                    "bx0" in payload
                    and "bx1" in payload
                    and abs(pw - self.WINDOW_W) <= 16
                    and abs(ph - self.WINDOW_H) <= 16
                ):
                    bx0 = int(payload.get("bx0", 0))
                    by0 = int(payload.get("by0", 0))
                    bx1 = int(payload.get("bx1", 0))
                    by1 = int(payload.get("by1", 0))
                    if bx1 > bx0 + 8 and by1 > by0 + 8:
                        self._live_body_rect = QRect(bx0, by0, bx1 - bx0, by1 - by0)
                if hasattr(self, "stolen_piece_widget") and self.stolen_piece_widget.isVisible():
                    self._reposition_stolen_piece_widget()
                if hasattr(self, "speech_bubble") and self.speech_bubble.isVisible() and self._state not in LOCOMOTION_STATES:
                    self.speech_bubble.reposition()
            except Exception:
                pass
            return

        if etype == "js_right_click":
            now_r = time.perf_counter()
            if time.perf_counter() >= getattr(self, "_ignore_right_release_until", 0.0):
                self._toggle_radial_from_right_click(0.45)
            return

        if etype == "solo_reward":
            prev_lv = self.rpg_state.pet_level
            summary_str = self.rpg_state.process_solo_reward(payload)
            self._sync_rpg_to_js()
            if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
                self.rpg_hub.refresh_ui()
            if self.rpg_state.pet_level > prev_lv:
                self.speech_bubble.show_message(
                    f"🎉 [레벨 업! Lv.{self.rpg_state.pet_level}] {summary_str} ✨",
                    duration_ms=4200,
                )

        elif etype == "solo_completed":
            act_k = payload.get("action") if isinstance(payload, dict) else None
            if not act_k or not getattr(self, "_current_solo_action", None) or act_k == self._current_solo_action:
                self._on_solo_action_completed()

        elif etype == "visitor_ready":
            if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
                self.rpg_hub.refresh_ui()

    def _sync_global_cursor_to_3d(self) -> None:
        if not self._web_ready or self._render_suspended or self._is_blocked_by_arena_or_hidden():
            return
        coord = getattr(self, "coordinator", None)
        if coord is not None and getattr(coord, "ghost_mode_active", False):
            return
        now = time.perf_counter()
        cursor = QCursor.pos()
        dt = max(0.001, now - self._last_cursor_time)

        # Track cursor velocity for fast reaction
        dx_cursor = cursor.x() - self._last_cursor_global.x()
        dy_cursor = cursor.y() - self._last_cursor_global.y()
        cursor_dist = (dx_cursor * dx_cursor + dy_cursor * dy_cursor) ** 0.5
        self._cursor_speed_px = cursor_dist / dt
        self._last_cursor_global = cursor
        self._last_cursor_time = now

        # User activity detection
        if cursor_dist > 4.0:
            self._last_user_activity_time = now
            if self._is_napping:
                self._is_napping = False
                self.trigger_3d_action("Stretch", emotion="happy")
                self.speech_bubble.show_message("번쩍! 일어났다~! 반가워요! ☀️✨", duration_ms=2400)
                self._schedule_next_decision(2200, 3600)

        # 1. Natural Intermittent Gaze Scheduling
        is_direct_interaction = (
            self._is_dragging
            or self._left_pressed
            or self._state == PetState.PETTING
            or self._state == PetState.INTERACTING
            or self.chat_bar.isVisible()
        )

        if not self._intermittent_gaze_enabled or is_direct_interaction:
            # Direct engagement forces 100% focused attention
            attention_weight = 1.0
            self._gaze_mode = "watch"
            self._gaze_timer = random.uniform(3.0, 5.0)
        else:
            # If mouse suddenly moves quickly (> 420 px/s), pet notices and snaps to watch mode!
            if self._cursor_speed_px > 420.0 and self._gaze_mode != "watch":
                self._gaze_mode = "watch"
                self._gaze_timer = random.uniform(2.8, 5.2)

            self._gaze_timer -= dt
            if self._gaze_timer <= 0.0:
                if self._gaze_mode == "watch":
                    # Finished watching mouse, wander/look forward or around room
                    self._gaze_mode = "wander"
                    self._gaze_timer = random.uniform(1.8, 3.6)
                else:
                    # Glance back at the user's cursor
                    self._gaze_mode = "watch"
                    self._gaze_timer = random.uniform(2.8, 5.8)

            attention_weight = 1.0 if self._gaze_mode == "watch" else 0.12

        if abs(attention_weight - getattr(self, "_last_gaze_weight", -1.0)) > 0.02:
            self._last_gaze_weight = attention_weight
            self._run_js(
                f"typeof window.setGazeAttentionWeight === 'function' && "
                f"window.setGazeAttentionWeight({attention_weight:.2f});"
            )

        # Inactivity nap check (relaxed 6~10 min random threshold)
        if (
            not self._is_napping
            and self._state == PetState.IDLE
            and not self.chat_bar.isVisible()
            and (self._active_worker is None or not self._active_worker.isRunning())
            and now - self._last_user_activity_time >= self._nap_idle_threshold_sec
        ):
            self._is_napping = True
            self._nap_idle_threshold_sec = random.uniform(360.0, 600.0)
            self.trigger_3d_action("Sleepy", duration_ms=7500, emotion="sleepy")
            self.speech_bubble.show_message("Zzz... 포근해서 잠깐 낮잠 자는 중이에요... 💤", duration_ms=4500)

        # 2. Global head/eye cursor gaze tracking (zero IPC during locomotion or distant/micro moves)
        head_screen_x = self.x() + self.VIEWPORT_RECT.center().x()
        head_screen_y = self.y() + self.VIEWPORT_RECT.top() + 125
        dx_head = cursor.x() - head_screen_x
        dy_head = cursor.y() - head_screen_y
        dist_head = math.hypot(dx_head, dy_head)

        nx = max(-1.0, min(1.0, dx_head / 520.0))
        ny = max(-1.0, min(1.0, -dy_head / 420.0))

        prev_x, prev_y = self._last_cursor_norm
        locomoting = self._state in {
            PetState.WALK,
            PetState.RUN,
            PetState.EVADING,
            PetState.EXCAVATING,
            PetState.WINDOW_HEIST,
            PetState.CAIRN_WORK,
            PetState.SPIDER_SWING,
            PetState.SUPERMAN_FLY,
            PetState.MINIGAME,
        }
        thresh = 0.08 if dist_head > 650.0 else 0.035
        if not locomoting and (abs(nx - prev_x) >= thresh or abs(ny - prev_y) >= thresh):
            self._last_cursor_norm = (nx, ny)
            self._run_js(
                f"typeof window.updateCursorTarget === 'function' && "
                f"window.updateCursorTarget({nx:.3f}, {ny:.3f});"
            )

        # 2.5 Mouse Meeting Greeting (notices cursor arriving close after being away!)
        if (
            self._state == PetState.IDLE
            and not self.chat_bar.isVisible()
            and not self.is_action_busy(include_locomotion=True)
            and not getattr(self.speech_bubble, "_interactive", False)
        ):
            if dist_head > 360.0:
                self._cursor_was_far = True
            elif (
                dist_head <= 165.0
                and self._cursor_was_far
                and (now - getattr(self, "_last_cursor_meet_time", 0.0)) >= self._cursor_meet_cooldown_sec
                and not self.speech_bubble.isVisible()
            ):
                self._cursor_was_far = False
                self._last_cursor_meet_time = now
                self._cursor_meet_cooldown_sec = random.uniform(180.0, 360.0)
                self._trigger_contextual_bubble("cursor_meet")

        # Mode 1: Fast Velocity Escape Trigger ONLY while strictly IDLE (never hijack running/cairn/minigame!)
        if (
            self._state == PetState.IDLE
            and not self.is_action_busy(include_locomotion=True)
            and not self.chat_bar.isVisible()
            and (now - getattr(self, "_last_evasion_trigger_time", 0.0)) > self._evasion_cooldown_sec
        ):
            pet_c = self.frameGeometry().center()
            to_pet_x = float(pet_c.x() - cursor.x())
            to_pet_y = float(pet_c.y() - cursor.y())
            dist_to_pet = math.hypot(to_pet_x, to_pet_y)
            step_x = float(dx_cursor)
            step_y = float(dy_cursor)
            approach_dot = step_x * to_pet_x + step_y * to_pet_y

            if self._cursor_speed_px > 680.0 and dist_to_pet < 340.0 and approach_dot > 0:
                self._evasion_cooldown_sec = random.uniform(150.0, 320.0)
                self.start_mouse_evasion(mode="velocity")
                return
            if self._cursor_speed_px > 920.0 and (now - self._last_context_bubble_time) >= self._evasion_cooldown_sec:
                self._evasion_cooldown_sec = random.uniform(150.0, 320.0)
                self._trigger_contextual_bubble("cursor_fast")

        # Skip tactile hover detectors while dragging, falling, or awaiting LLM
        llm_busy = self._active_worker is not None and self._active_worker.isRunning()
        if (
            self._is_dragging
            or self._left_pressed
            or self._state not in {PetState.IDLE, PetState.PETTING}
            or llm_busy
        ):
            if self._state == PetState.PETTING and (self._is_dragging or llm_busy):
                self._state = PetState.IDLE
                self._set_3d_petting_state(False)
            self._stroke_last_x = None
            self._curiosity_enter_time = None
            return

        # 2. Hover Head-Petting Stroke Detector (works seamlessly even while unfocused!)
        vp_top = self.y() + self.VIEWPORT_RECT.top()
        in_head_zone = (abs(dx_head) <= 84) and (vp_top + 28 <= cursor.y() <= vp_top + 198)

        if in_head_zone:
            if self._stroke_last_x is None:
                self._stroke_last_x = cursor.x()
                self._stroke_dir = 0
            else:
                step_x = cursor.x() - self._stroke_last_x
                if abs(step_x) >= 16:
                    new_dir = 1 if step_x > 0 else -1
                    if self._stroke_dir != 0 and new_dir != self._stroke_dir:
                        self._stroke_reversals = [t for t in self._stroke_reversals if now - t <= 1.25]
                        self._stroke_reversals.append(now)
                        if len(self._stroke_reversals) >= 3:
                            self._pet_release_deadline = now + 0.85
                            if self._state != PetState.PETTING:
                                self._pause_autonomous_walk(play_idle=False)
                                self._state = PetState.PETTING
                                self._set_3d_facing(0)
                                self._set_3d_petting_state(True)
                                if not self.chat_bar.isVisible() and now - self._last_poke_bubble_time > 3.5:
                                    self._last_poke_bubble_time = now
                                    self.speech_bubble.show_message("기분 최고야~ 계속 쓰다듬어 줘요! 🥰✨", duration_ms=2800)
                    elif self._state == PetState.PETTING:
                        self._pet_release_deadline = now + 0.85
                    self._stroke_dir = new_dir
                    self._stroke_last_x = cursor.x()
        else:
            self._stroke_last_x = None
            self._stroke_dir = 0

        if self._state == PetState.PETTING and (not in_head_zone or now > self._pet_release_deadline):
            self._state = PetState.IDLE
            self._set_3d_petting_state(False)
            self._stroke_reversals.clear()
            self._schedule_next_decision(1900, 3400)

        # 3. Cursor Proximity Curiosity (relaxed 3~6m random cooldown)
        dist_head = (dx_head * dx_head + dy_head * dy_head) ** 0.5
        if (
            self._state == PetState.IDLE
            and not self.chat_bar.isVisible()
            and 95.0 <= dist_head <= 255.0
            and now - self._last_curiosity_time >= self._curiosity_cooldown_sec
        ):
            if self._curiosity_enter_time is None:
                self._curiosity_enter_time = now
            elif now - self._curiosity_enter_time >= 1.85:
                self._last_curiosity_time = now
                self._curiosity_cooldown_sec = random.uniform(180.0, 360.0)
                self._curiosity_enter_time = None
                self._trigger_contextual_bubble("cursor_hover")
                self._schedule_next_decision()
        else:
            self._curiosity_enter_time = None

    def _trigger_contextual_bubble(self, situation: Optional[str] = None) -> dict[str, object]:
        """Generates a context-aware AI dialogue package and displays an interactive bubble."""
        self._last_context_bubble_time = time.perf_counter()
        pkg = self.dialogue_engine.get_interactive_package(self, situation=situation)
        if not self._is_blocked_by_arena_or_hidden() and self._state == PetState.IDLE:
            self.trigger_3d_action(str(pkg["action"]), emotion=str(pkg["emotion"]), speech_ms=4200)
        self.speech_bubble.show_message(
            str(pkg["text"]),
            duration_ms=7200,
            replies=list(pkg["replies"]),
        )
        return pkg

    def _on_bubble_reply_clicked(self, intent_key: str, label_text: str) -> None:
        """Handles user clicks on interactive SpeechBubbleWidget quick-reply chips for two-way communication."""
        self._last_user_activity_time = time.perf_counter()
        coord = getattr(self, "coordinator", None)

        if intent_key == "reply_pet":
            self.cancel_all_active_actions()
            self._set_3d_facing(0)
            self.trigger_3d_action("HappySpin", duration_ms=2600, emotion="loving", speech_ms=2600)
            self.speech_bubble.show_message(
                "헤헤~ 다정한 손길 고마워요! 🥰 사랑 에너지 100% 충전 완료! 💖",
                duration_ms=6400,
                replies=[("🍓 간식도 줄게!", "reply_snack"), ("💬 더 수다 떨자", "reply_chat_more"), ("🎉 기분 최고 댄스", "reply_dance")],
            )
        elif intent_key == "reply_snack":
            self.feed_snack(drop_on_desktop=True)
        elif intent_key == "reply_snack_candy":
            self.feed_snack("cotton_candy", drop_on_desktop=True)
        elif intent_key == "reply_snack_cake":
            self.feed_snack("strawberry_cake", drop_on_desktop=True)
        elif intent_key == "reply_snack_chicken":
            self.feed_snack("chicken_bento", drop_on_desktop=True)
        elif intent_key == "reply_snack_pizza":
            self.feed_snack("cheese_pizza", drop_on_desktop=True)
        elif intent_key == "reply_snack_boba":
            self.feed_snack("bubble_tea", drop_on_desktop=True)
        elif intent_key == "reply_snack_coffee":
            self.feed_snack("espresso", drop_on_desktop=True)
        elif intent_key == "reply_steal_cursor":
            self.start_cursor_steal_prank(manual=True)
        elif intent_key == "reply_steal_folder":
            self.start_folder_heist_prank(manual=True)
        elif intent_key == "reply_evade":
            self.start_mouse_evasion(mode="taunt", manual=True)
        elif intent_key == "reply_roam":
            self.start_omnidirectional_roam(mode="walk", manual=True)
        elif intent_key == "reply_fireworks":
            self.start_magic_doodle("fireworks", manual=True)
        elif intent_key == "reply_cleanup":
            self.run_pc_cleanup(show_bubble=True)
        elif intent_key == "reply_chomp_dust" and coord is not None and hasattr(coord, "office_theater"):
            coord.office_theater.chomp_dust_bunny_now()
        elif intent_key == "reply_dance":
            self.cancel_all_active_actions()
            self._set_3d_facing(0)
            self.trigger_3d_action("Dance", duration_ms=3400, emotion="excited", speech_ms=3400)
            self.speech_bubble.show_message("신나는 힐링 댄스 타임~! 💃✨ 스트레스 날려버려요!", duration_ms=3600)
            self._schedule_next_decision(3600, 5000)
        elif intent_key == "reply_play":
            self._trigger_contextual_bubble("play_invite")
        elif intent_key == "reply_cheer":
            self.trigger_3d_action("Proud", duration_ms=2600, emotion="proud", speech_ms=2600)
            self.speech_bubble.show_message(
                "아자아자 파이팅!! 💪✨ 오늘 네가 하는 일 전부 멋지게 대성공할 거야! 🏆",
                duration_ms=6200,
                replies=[("🍪 고마워! 쿠키 주기", "reply_snack"), ("💬 오늘 운세/수다", "reply_chat_more"), ("⚽ 15초 공놀이!", "reply_micro_toy")],
            )
        elif intent_key == "reply_micro_toy":
            self.start_micro_toy("toy_fetch_ball")
        elif intent_key == "reply_paper_plane":
            self.start_micro_toy("toy_paper_plane")
        elif intent_key == "reply_toy_boost" and coord is not None and hasattr(coord, "micro_toys"):
            coord.micro_toys.interact_active_toy()
        elif intent_key == "reply_open_capsule":
            self.open_focus_capsule_action()
        elif intent_key == "reply_morning_parcel":
            self.claim_morning_parcel_action()
        elif intent_key == "reply_greet_visitor":
            self.greet_visitor_action()
        elif intent_key == "reply_dual_play" and coord is not None:
            random.choice([coord.start_peekaboo_prank, coord.start_folder_pass_game, coord.start_wake_up_poke, coord.start_chatter_banter])()
        elif intent_key == "reply_dual_peekaboo" and coord is not None:
            coord.start_peekaboo_prank()
        elif intent_key == "reply_dual_pass" and coord is not None:
            coord.start_folder_pass_game()
        elif intent_key == "reply_dual_dance" and coord is not None:
            coord.duet_dance()
        elif intent_key == "reply_dual_chatter" and coord is not None:
            coord.start_chatter_banter()
        elif intent_key == "reply_chat_happy":
            self.trigger_3d_action("Jump", duration_ms=2400, emotion="loving", speech_ms=2400)
            self.speech_bubble.show_message(
                "기분 완전 하늘 끝까지 날아갈 것 같아요!! 🥰🌈 너랑 있으니까 세상 행복해!",
                duration_ms=6200,
                replies=[("🖱️ 마우스 잡아볼래?", "reply_steal_cursor"), ("📁 폴더 장난!", "reply_steal_folder"), ("👯 트리랑 놀기!", "reply_dual_play")],
            )
        else:
            self._trigger_contextual_bubble()

    # -------------------------------------------------------------------------
    # Active "Bout-and-Pause" Autonomous Desktop Roaming FSM
    # -------------------------------------------------------------------------
    def _roll_next_special_cooldown(self) -> float:
        freq = getattr(getattr(self, "_prefs", None), "action_frequency", "normal")
        if freq == "frequent":
            return random.uniform(105.0, 220.0)
        if freq == "rare":
            return random.uniform(450.0, 900.0)
        return random.uniform(210.0, 480.0)

    def _schedule_next_decision(
        self,
        min_ms: Optional[int] = None,
        max_ms: Optional[int] = None,
        *,
        use_freq: bool = True,
    ) -> None:
        if self._state not in {PetState.IDLE, PetState.SITTING}:
            return
        coord = getattr(self, "coordinator", None)
        if coord is not None and coord.is_minigame_active():
            return
        if self._is_blocked_by_arena_or_hidden():
            return
        if not use_freq and min_ms is not None and max_ms is not None:
            delay = random.randint(int(min_ms), max(int(min_ms), int(max_ms)))
        else:
            freq = getattr(getattr(self, "_prefs", None), "action_frequency", "normal")
            if freq == "frequent":
                delay = random.randint(7000, 16000)
            elif freq == "rare":
                delay = random.randint(45000, 90000)
            elif freq == "off":
                delay = random.randint(90000, 150000)
            else:
                delay = random.randint(12000, 28000)
            ws = getattr(coord, "world_store", None) if coord is not None else None
            if ws is not None and hasattr(ws, "personality_profile"):
                prof = ws.personality_profile()
                if prof.get("key") != "balanced":
                    delay = max(18000, int(round(delay * float(prof.get("idle_mult", 1.0)))))
        self._decision_timer.start(delay)

    def _pause_autonomous_walk(self, play_idle: bool = True) -> None:
        self._sit_stand_pending = False
        if self._state in {PetState.WALK, PetState.RUN, PetState.SITTING}:
            self._state = PetState.IDLE
            self._roam_manual = False
            self._snack_chase_target = None
            self._snack_chase_key = None
            if hasattr(self, "desktop_snack_widget"):
                self.desktop_snack_widget.hide_snack()
            self._vel_x = 0.0
            self._vel_y = 0.0
            self._set_locomotion_velocity(0.0, 0.0)
            self._set_stage_yaw_override(None)
            self._current_stage_yaw = 0.0
            self._set_3d_facing(0)
            if play_idle:
                self.trigger_3d_action("Idle")
        if not self._decision_timer.isActive():
            self._schedule_next_decision(2200, 3800)

    def cancel_all_active_actions(self) -> None:
        """Cleanly stops and resets any currently running active action or solo activity, ensuring strict mutex."""
        prev_state = self._state
        if hasattr(self, "_decision_timer"):
            self._decision_timer.stop()
        if hasattr(self, "_solo_complete_timer"):
            self._solo_complete_timer.stop()
        if hasattr(self, "_heist_restore_timer"):
            self._heist_restore_timer.stop()
        if hasattr(self, "_heist_max_timeout_timer"):
            self._heist_max_timeout_timer.stop()
        self._cancel_icon_climb_timers()
        if getattr(self, "_screen_hole_overlay", None) is not None:
            try:
                self._screen_hole_overlay.close()
            except Exception:
                pass
            self._screen_hole_overlay = None
        if getattr(self, "_spider_overlay", None) is not None:
            try:
                self._spider_overlay.close()
            except Exception:
                pass
            self._spider_overlay = None
        if hasattr(self, "stolen_piece_widget"):
            self.stolen_piece_widget.hide()
        if hasattr(self, "carried_folder_widget"):
            self.carried_folder_widget.hide()
        if hasattr(self, "desktop_snack_widget"):
            self.desktop_snack_widget.hide_snack()
        if hasattr(self, "carried_stone_widget"):
            self.carried_stone_widget.hide()

        coord = getattr(self, "coordinator", None)
        if prev_state == PetState.PERCHING and coord is not None and hasattr(coord, "perch_controller"):
            coord.perch_controller.clear_perch_for_pet(self)
        if prev_state == PetState.MICRO_TOY and coord is not None and hasattr(coord, "micro_toys"):
            if coord.micro_toys.active_toy_key:
                coord.micro_toys.stop_active_toy(cancelled=True)

        self._run_js(
            "if (typeof window.setSpiderSwingState === 'function') window.setSpiderSwingState(false); "
            "if (typeof window.setWindowHeistState === 'function') window.setWindowHeistState(false); "
            "if (typeof window.setPeekState === 'function') window.setPeekState(false); "
            "if (typeof window.setMagicDoodleState === 'function') window.setMagicDoodleState(false); "
            "if (typeof window.setSupermanFlyState === 'function') window.setSupermanFlyState(false); "
            "if (typeof window.stopSoloAction === 'function') window.stopSoloAction(); "
            "if (typeof window.stopDioramaInteraction === 'function') window.stopDioramaInteraction(); "
            "if (typeof window.setMicroToyActive === 'function') window.setMicroToyActive(false);"
        )
        self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
        self._current_stage_yaw = 0.0
        self._vel_x = 0.0
        self._vel_y = 0.0
        self._phys_vx = 0.0
        self._phys_vy = 0.0
        self._doodle_proud_triggered = False
        self._choreo_active = False
        self._spider_current_swing = 1
        self._roam_waypoints.clear()
        self._roam_duration = 0.0
        self._roam_manual = False
        self._heist_waypoints.clear()
        self._heist_kind = "screen"
        self._heist_phase = "idle"
        self._heist_target_pos = None
        self._snack_chase_target = None
        self._snack_chase_key = None
        self._superman_cursor_released = True
        self._last_enforced_cursor_pos = None
        self._cursor_escape_ticks = 0
        self._cursor_grabbed = False
        self._excavating_target = None
        self._cairn_phase = "idle"
        self._cairn_mine_pos = None
        self._cairn_drop_pos = None
        self._cairn_delivered_cb = None
        if self._active_worker is not None and self._active_worker.isRunning():
            w = self._active_worker
            for sig in ("response_ready", "error_occurred", "finished"):
                try:
                    getattr(w, sig).disconnect()
                except Exception:
                    pass
            w.finished.connect(w.deleteLater)
            self._active_worker = None
        self._state = PetState.IDLE
        if prev_state in {PetState.SPIDER_SWING, PetState.SUPERMAN_FLY, PetState.HIDE_AND_SEEK, PetState.FALLING}:
            avail = self._current_available_geometry()
            self._pos_y = self._taskbar_floor_y(avail)
            self._update_window_pos()
        self._set_3d_facing(0)
        self.trigger_3d_action("Idle")

    def is_action_busy(self, include_locomotion: bool = True) -> bool:
        """Returns True if the pet is executing an active action, interaction, or (when include_locomotion=True) locomotion."""
        coord = getattr(self, "coordinator", None)
        busy_states = {
            PetState.SPIDER_SWING,
            PetState.HIDE_AND_SEEK,
            PetState.WINDOW_HEIST,
            PetState.MAGIC_DOODLE,
            PetState.SUPERMAN_FLY,
            PetState.SOLO_PLAY,
            PetState.EXCAVATING,
            PetState.PERCHING,
            PetState.MICRO_TOY,
            PetState.FALLING,
            PetState.DRAGGING,
            PetState.PETTING,
            PetState.INTERACTING,
            PetState.EVADING,
            PetState.MINIGAME,
            PetState.CAIRN_WORK,
        }
        if include_locomotion:
            busy_states |= {PetState.WALK, PetState.RUN, PetState.SITTING}
        return (
            self._is_dragging
            or self._left_pressed
            or self.is_popup_menu_open()
            or self._state in busy_states
            or (coord is not None and coord.is_minigame_active())
            or (hasattr(self, "chat_window") and self.chat_window.isVisible())
            or (self._active_worker is not None and self._active_worker.isRunning())
        )

    def _pop_next_solo_action(self) -> str:
        """Pops the next 3D solo hobby from a shuffled bag of all 32 autonomous hobbies without repeats."""
        if not self._solo_deck:
            pool = [k for k in SOLO_ACTIONS_INFO.keys() if k not in {"meeting_flag", "craft_prop"}]
            random.shuffle(pool)
            if len(pool) > 1 and pool[0] == self._last_solo_key:
                swap_i = random.randint(1, len(pool) - 1)
                pool[0], pool[swap_i] = pool[swap_i], pool[0]
            self._solo_deck = pool
        key = self._solo_deck.pop(0)
        self._last_solo_key = key
        return key

    def _pop_next_special_action(self, tagged_candidates: list[tuple[str, object]]) -> Optional[object]:
        """Chooses a special desktop action excluding the most recently performed ones."""
        if not tagged_candidates:
            return None
        fresh = [(k, fn) for k, fn in tagged_candidates if k not in self._recent_special_actions]
        pool = fresh if fresh else tagged_candidates
        chosen_k, chosen_fn = random.choice(pool)
        self._recent_special_actions.append(chosen_k)
        return chosen_fn

    def _decide_next_autonomous_state(self) -> None:
        if self._is_blocked_by_arena_or_hidden():
            return
        if getattr(self.rpg_state, "zen_mode", False) or getattr(self.rpg_state, "work_safe_mode", False):
            self._schedule_next_decision()
            return
        if self._prefs.action_frequency == "off":
            if self._state == PetState.SITTING:
                self._sit_stand_pending = False
                self._state = PetState.IDLE
                self._set_3d_facing(0)
                self.trigger_3d_action("Idle")
            self._schedule_next_decision()
            return

        # Stand up cleanly from cozy taskbar Sit if pending
        if self._state == PetState.SITTING and self._sit_stand_pending and not self.is_action_busy(include_locomotion=False):
            self._sit_stand_pending = False
            self._state = PetState.IDLE
            self._set_3d_facing(0)
            self.trigger_3d_action("Stretch")
            self._schedule_next_decision()
            return

        # Strict Action Mutex: NEVER start or overlap a new autonomous action while busy/walking/running/minigame
        if self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True):
            return

        avail = self._current_available_geometry()
        min_x = float(avail.left() + 16)
        max_x = float(max(avail.left() + 20, avail.right() - self.WINDOW_W - 16))
        roam_span = max_x - min_x
        now = time.perf_counter()

        # 0. Non-Repeating Special Desktop Actions (independent roll; never auto-triggers combat or user micro-toys)
        special_ready = (now - self._last_special_action_time) >= self._next_special_cooldown_sec
        if special_ready and self._prefs.action_frequency != "off":
            freq_mult = {"frequent": 1.35, "normal": 1.0, "rare": 0.55}.get(self._prefs.action_frequency, 1.0)
            if random.random() < (0.30 * freq_mult):
                tagged: list[tuple[str, object]] = [
                    ("idle_dig", lambda: self.start_idle_dig(manual=False)),
                    ("window_perch", lambda: self.start_window_perch(manual=False)),
                    ("icon_climb", lambda: self.start_desktop_icon_climb(manual=False)),
                ]
                if roam_span > 220:
                    tagged.append(("roam_excavate", lambda: self.start_roaming_excavation(manual=False)))
                if self._prefs.enable_spider and roam_span > 260:
                    tagged.append(("spider_swing", lambda: self.start_spider_swing(manual=False)))
                if self._prefs.enable_peek:
                    tagged.append(("hide_and_seek", lambda: self.start_hide_and_seek(manual=False)))
                if self._prefs.enable_doodle:
                    tagged.append(("magic_doodle", lambda: self.start_magic_doodle(manual=False)))
                if self._prefs.enable_superman and roam_span > 260:
                    tagged.append(("superman_fly", lambda: self.start_superman_fly(manual=False)))

                chosen_fn = self._pop_next_special_action(tagged)
                if callable(chosen_fn):
                    self._last_special_action_time = now
                    self._next_special_cooldown_sec = self._roll_next_special_cooldown()
                    chosen_fn()
                    if self._state == PetState.IDLE and not self._decision_timer.isActive():
                        self._schedule_next_decision()
                    return

        # Independent main distribution across all 32 solo hobbies, strolls, expressions, quiet dialogue, and rest
        roll = random.random()
        if roll < 0.30:
            # 1. Diverse 32-Hobby Solo Play Deck (every hobby appears evenly in random order!)
            self.play_solo_action(self._pop_next_solo_action(), manual=False)
            return

        if roll < 0.56 and roam_span > 140:
            # 2. Casual Desktop Stroll (Walk or scamper Run)
            mode = "run" if (roam_span > 240 and random.random() < 0.32) else "walk"
            self.start_omnidirectional_roam(mode=mode, manual=False)
            return

        if roll < 0.76:
            # 3. Non-Repeating Playful 3D Expression (or Corner Diorama Interaction)
            coord = getattr(self, "coordinator", None)
            diorama_ctrl = getattr(coord, "diorama_controller", None) if coord is not None else None
            if self.char_id == "ppong" and diorama_ctrl is not None and diorama_ctrl.store.placed_items and random.random() < 0.22:
                diorama_ctrl.trigger_interaction(manual=False)
                self._schedule_next_decision()
                return
            self._state = PetState.IDLE
            self._set_3d_facing(0)
            all_motions = ["Curious", "Dance", "HappySpin", "Wave", "Stretch", "Jump", "Proud"]
            ws = getattr(coord, "world_store", None) if coord is not None else None
            fav_motions = ws.personality_profile().get("fav_motions", []) if ws is not None else []
            fresh_m = [m for m in all_motions if m not in self._recent_playful_motions] or all_motions
            biased = [m for m in fresh_m if m in fav_motions]
            playful = random.choice(biased) if (biased and random.random() < 0.55) else random.choice(fresh_m)
            self._recent_playful_motions.append(playful)
            dur_ms = 3040 if playful == "Dance" else 0
            self.trigger_3d_action(playful, duration_ms=dur_ms)
            self._schedule_next_decision()
            return

        if (
            roll < 0.88
            and not self.chat_bar.isVisible()
            and not self.speech_bubble.isVisible()
            and (now - self._last_context_bubble_time) >= self._bubble_cooldown_sec
        ):
            # 4. Restrained Context-Aware Greeting / Office Wit (respects long random bubble cooldown)
            self._bubble_cooldown_sec = random.uniform(160.0, 320.0)
            coord = getattr(self, "coordinator", None)
            if coord is not None and hasattr(coord, "office_theater") and random.random() < 0.45:
                if coord.office_theater.check_contextual_wit():
                    self._schedule_next_decision()
                    return
            self._trigger_contextual_bubble()
            self._schedule_next_decision()
            return

        # 5. Brief Cozy Taskbar Rest (Sit -> auto-stand Stretch without long freezes)
        self._state = PetState.SITTING
        self._sit_stand_pending = True
        self._set_3d_facing(0)
        self.trigger_3d_action("Sit")
        self._schedule_next_decision(min_ms=6500, max_ms=11500, use_freq=False)

    # -------------------------------------------------------------------------
    # Special High-Energy Interactive Actions
    # -------------------------------------------------------------------------
    def start_cairn_mining_trip(
        self,
        mine_pos: tuple[float, float],
        drop_pos: tuple[float, float],
        stone_index: int,
        target_stones: int,
        on_delivered: Optional[object] = None,
        manual: bool = False,
    ) -> bool:
        """Sends the pet to mine a stone at `mine_pos` and carry it to the bottom-right cairn `drop_pos`."""
        if self._is_dragging or self._left_pressed or self._is_blocked_by_arena_or_hidden():
            return False
        if getattr(getattr(self, "rpg_state", None), "zen_mode", False) or getattr(getattr(self, "_prefs", None), "zen_mode", False):
            return False
        if not manual and (self._state != PetState.IDLE or self.is_action_busy(include_locomotion=True)):
            return False
        self.cancel_all_active_actions()
        self._decision_timer.stop()

        self._cairn_mine_pos = (float(mine_pos[0]), float(mine_pos[1]))
        self._cairn_drop_pos = (float(drop_pos[0]), float(drop_pos[1]))
        self._cairn_stone_index = int(stone_index)
        self._cairn_target_stones = int(target_stones)
        self._cairn_delivered_cb = on_delivered
        self._cairn_phase = "go_mine"
        self._state = PetState.CAIRN_WORK
        mdx, mdy = self._cairn_mine_pos[0] - self._pos_x, self._cairn_mine_pos[1] - self._pos_y
        scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
        self._prime_locomotion_launch(mdx, mdy, (self._run_speed * 0.98) * scale_mult)
        self.trigger_3d_action("Run", emotion="excited")
        if manual or self._cairn_stone_index == 1:
            self.speech_bubble.show_message(
                f"⛏️ 퇴근 돌탑 {self._cairn_stone_index}/{self._cairn_target_stones}번째 돌 캐러 다녀올게요~! 🪨",
                duration_ms=2600,
            )
        return True

    def _on_roam_tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.032, max(0.004, now - self._last_tick_time))
        self._last_tick_time = now

        if not self.isVisible():
            self._choreo_active = False
            if getattr(self, "_spider_overlay", None) is not None:
                self._spider_overlay.hide()
            return

        if self._state in {PetState.MINIGAME, PetState.PERCHING, PetState.MICRO_TOY}:
            return

        if self._state != PetState.SPIDER_SWING and getattr(self, "_spider_overlay", None) is not None:
            if self._spider_overlay.isVisible():
                self._spider_overlay.hide()

        if self._is_dragging:
            self._choreo_active = False
            self._phys_vx = 0.0
            self._phys_vy = 0.0
            return

        # Freeze all movement & advance active timers seamlessly while the right-click popup menu is open!
        if self.is_popup_menu_open():
            self._choreo_active = False
            self._vel_x = 0.0
            self._vel_y = 0.0
            self._phys_vx = 0.0
            self._phys_vy = 0.0
            if self._state in {PetState.WALK, PetState.RUN}:
                self._roam_start_time += dt
            elif self._state == PetState.EVADING:
                self._evasion_start_time += dt
            elif self._state == PetState.SUPERMAN_FLY:
                self._superman_start_time += dt
            elif self._state == PetState.CAIRN_WORK and getattr(self, "_cairn_phase", "") == "mining":
                self._cairn_mine_end_time += dt
            return

        # 0. Desktop-Scale Jump Arc (vertical-only, zero side-to-side bouncing on solo/mining actions)
        if getattr(self, "_choreo_active", False):
            if self._state not in {PetState.IDLE, PetState.SITTING}:
                self._choreo_active = False
            else:
                self._choreo_t += dt
                avail = self._current_available_geometry()
                min_x = float(avail.left() + 8)
                max_x = float(max(avail.left() + 20, avail.right() - self.WINDOW_W - 8))
                min_y = float(avail.top() + 8)
                max_y = float(self._taskbar_floor_y(avail))
                if self._choreo_t >= self._choreo_dur:
                    self._choreo_active = False
                    self._pos_x = max(min_x, min(max_x, self._choreo_origin_x))
                    self._pos_y = max(min_y, min(max_y, self._choreo_origin_y))
                    self._update_window_pos()
                else:
                    u = self._choreo_t / max(0.1, self._choreo_dur)
                    dx = 0.0
                    dy = -math.sin(u * math.pi) * 44.0
                    self._pos_x = max(min_x, min(max_x, self._choreo_origin_x + dx))
                    self._pos_y = max(min_y, min(max_y, self._choreo_origin_y + dy))
                    self._update_window_pos()
                    return

        # 1. Taskbar Gravity Free-Fall & Cushioned Elastic Bounce
        if self._state == PetState.FALLING:
            avail = self._current_available_geometry()
            floor_y = self._taskbar_floor_y(avail)
            min_x = float(avail.left() - 24)
            max_x = float(avail.right() - self.WINDOW_W + 24)

            self._fall_vy += 2500.0 * dt
            self._pos_y = max(float(avail.top() - 120), self._pos_y + self._fall_vy * dt)
            self._pos_x = max(min_x, min(max_x, self._pos_x + self._fall_vx * dt))

            if self._pos_y >= floor_y:
                self._pos_y = floor_y
                if not self._fall_bounced and self._fall_vy > 340.0:
                    self._fall_vy = -self._fall_vy * 0.24
                    self._fall_vx *= 0.55
                    self._fall_bounced = True
                    self._update_window_pos()
                    return

                self._update_window_pos()
                self._set_3d_falling_state(False, 0.0)
                self._state = PetState.IDLE
                self.trigger_3d_action("DropLand")
                self._schedule_next_decision(1900, 3400)
                return

            self._update_window_pos()
            norm_vy = max(-2.2, min(2.2, -self._fall_vy / 900.0))
            self._set_3d_falling_state(True, norm_vy)
            return

        # 1.8 Desktop Roaming Mining (EXCAVATING: runs to ore vein waypoint, then mines)
        if self._state == PetState.EXCAVATING:
            if not self._excavating_target:
                if self._is_blocked_by_arena_or_hidden():
                    self._state = PetState.IDLE
                    return
                self.play_solo_action("mining")
                return
            tx, ty = self._excavating_target
            dx = tx - self._pos_x
            dy = ty - self._pos_y
            dist = math.hypot(dx, dy)
            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            step_speed = (self._run_speed * 1.0) * scale_mult
            step = step_speed * dt
            if dist <= max(step, 10.0):
                self._pos_x = tx
                self._pos_y = ty
                self._vel_x = 0.0
                self._vel_y = 0.0
                self._update_window_pos()
                self._excavating_target = None
                self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                self._current_stage_yaw = 0.0
                self.play_solo_action(
                    "mining",
                    custom_speech="💎 여기서 반짝이는 광맥 소리가 나요! 바탕화면 채굴 시작! ⛏️✨",
                )
            else:
                prev_x, prev_y = self._pos_x, self._pos_y
                desired_vx = (dx / dist) * step_speed
                desired_vy = (dy / dist) * step_speed
                blend = 1.0 - math.exp(-12.0 * dt)
                self._vel_x += (desired_vx - self._vel_x) * blend
                self._vel_y += (desired_vy - self._vel_y) * blend
                self._pos_x += self._vel_x * dt
                self._pos_y += self._vel_y * dt
                self._update_window_pos()
                self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
            return

        # 1.9 Workday Stone Cairn Mining & Transport (CAIRN_WORK: run -> mine -> carry_to_cairn -> stack)
        if self._state == PetState.CAIRN_WORK:
            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            step_speed = (self._run_speed * 0.98) * scale_mult
            if self._cairn_phase == "go_mine":
                if not self._cairn_mine_pos:
                    self._state = PetState.IDLE
                    self._schedule_next_decision()
                    return
                mx, my = self._cairn_mine_pos
                dx, dy = mx - self._pos_x, my - self._pos_y
                dist = math.hypot(dx, dy)
                step = step_speed * dt
                if dist <= max(step, 14.0):
                    self._pos_x, self._pos_y = mx, my
                    self._vel_x = 0.0
                    self._vel_y = 0.0
                    self._update_window_pos()
                    self._current_stage_yaw = 0.0
                    self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                    self._cairn_phase = "mining"
                    self._cairn_mine_end_time = now + 4.7
                    self._run_js("typeof window.playSoloAction === 'function' && window.playSoloAction('mining');")
                    self.speech_bubble.show_message("⛏️ 뚝딱뚝딱! 반짝이는 돌 채굴 중~! 🪨", duration_ms=3200)
                else:
                    prev_x, prev_y = self._pos_x, self._pos_y
                    desired_vx = (dx / dist) * step_speed
                    desired_vy = (dy / dist) * step_speed
                    blend = 1.0 - math.exp(-12.0 * dt)
                    self._vel_x += (desired_vx - self._vel_x) * blend
                    self._vel_y += (desired_vy - self._vel_y) * blend
                    self._pos_x += self._vel_x * dt
                    self._pos_y += self._vel_y * dt
                    self._update_window_pos()
                    self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
                return

            if self._cairn_phase == "mining":
                if now >= self._cairn_mine_end_time:
                    self._run_js("typeof window.stopSoloAction === 'function' && window.stopSoloAction();")
                    if hasattr(self, "carried_stone_widget"):
                        is_cap = self._cairn_stone_index >= self._cairn_target_stones
                        self.carried_stone_widget.set_stone_palette(self._cairn_stone_index - 1, is_capstone=is_cap)
                        self._reposition_carried_stone_widget()
                        self.carried_stone_widget.show()
                        self.carried_stone_widget.raise_()
                    self._cairn_phase = "carry_to_cairn"
                    if self._cairn_drop_pos:
                        cdx, cdy = self._cairn_drop_pos[0] - self._pos_x, self._cairn_drop_pos[1] - self._pos_y
                        self._prime_locomotion_launch(cdx, cdy, step_speed)
                    self.trigger_3d_action("Run", emotion="happy")
                    self.speech_bubble.show_message("🪨 돌 획득! 오른쪽 아래 돌탑으로 운반 중~! 🐾", duration_ms=2600)
                return

            if self._cairn_phase == "carry_to_cairn":
                if hasattr(self, "carried_stone_widget") and self.carried_stone_widget.isVisible():
                    self._reposition_carried_stone_widget()
                if not self._cairn_drop_pos:
                    self._state = PetState.IDLE
                    self._schedule_next_decision()
                    return
                tx, ty = self._cairn_drop_pos
                dx, dy = tx - self._pos_x, ty - self._pos_y
                dist = math.hypot(dx, dy)
                step = step_speed * dt
                if dist <= max(step, 18.0):
                    self._pos_x, self._pos_y = tx, ty
                    self._vel_x = 0.0
                    self._vel_y = 0.0
                    self._update_window_pos()
                    if hasattr(self, "carried_stone_widget"):
                        self.carried_stone_widget.hide()
                    self._current_stage_yaw = 0.0
                    self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                    cb = self._cairn_delivered_cb
                    self._cairn_phase = "idle"
                    self._cairn_mine_pos = None
                    self._cairn_drop_pos = None
                    self._cairn_delivered_cb = None
                    self._state = PetState.IDLE
                    self.trigger_3d_action("DropLand", emotion="proud")
                    if callable(cb):
                        cb()
                    self._schedule_next_decision()
                else:
                    prev_x, prev_y = self._pos_x, self._pos_y
                    desired_vx = (dx / dist) * step_speed
                    desired_vy = (dy / dist) * step_speed
                    blend = 1.0 - math.exp(-12.0 * dt)
                    self._vel_x += (desired_vx - self._vel_x) * blend
                    self._vel_y += (desired_vy - self._vel_y) * blend
                    self._pos_x += self._vel_x * dt
                    self._pos_y += self._vel_y * dt
                    self._update_window_pos()
                    self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
                return

        # 2. Omnidirectional 2D Desktop RPG Roam + Dropped Desktop Snack Chase
        if self._state in {PetState.WALK, PetState.RUN} and self._snack_chase_target is not None:
            tx, ty = self._snack_chase_target
            dx = tx - self._pos_x
            dy = ty - self._pos_y
            dist = math.hypot(dx, dy)
            step_speed = (self._run_speed * 1.15) * max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            if dist <= max(36.0, step_speed * dt) or (now - self._snack_chase_start) >= 4.0:
                self._pos_x, self._pos_y = tx, ty
                self._update_window_pos()
                self._eat_dropped_snack_now()
            else:
                prev_x, prev_y = self._pos_x, self._pos_y
                blend = 1.0 - math.exp(-12.0 * dt)
                self._vel_x += ((dx / dist) * step_speed - self._vel_x) * blend
                self._vel_y += ((dy / dist) * step_speed - self._vel_y) * blend
                self._pos_x += self._vel_x * dt
                self._pos_y += self._vel_y * dt
                self._update_window_pos()
                self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
            return

        if self._state in {PetState.WALK, PetState.RUN}:
            if not self._roam_manual and self.chat_bar.isVisible():
                self._pause_autonomous_walk(play_idle=True)
                return
            if self._roam_duration > 0 and (now - self._roam_start_time >= self._roam_duration):
                self._finish_omnidirectional_roam()
                return

            if not self._roam_waypoints:
                if self._roam_duration > 0 and (now - self._roam_start_time < self._roam_duration):
                    self._roam_waypoints = self._generate_2d_desktop_waypoints(random.randint(2, 4))
                else:
                    self._finish_omnidirectional_roam()
                    return

            target_x, target_y = self._roam_waypoints[0]
            dx = target_x - self._pos_x
            dy = target_y - self._pos_y
            dist = math.hypot(dx, dy)

            # Lookahead corner blending when more waypoints follow (smooth arcs with zero abrupt velocity snap)
            advance_r = 38.0 if len(self._roam_waypoints) > 1 else 22.0
            if dist <= advance_r:
                self._roam_waypoints.pop(0)
                if not self._roam_waypoints:
                    if self._roam_duration > 0 and (now - self._roam_start_time >= self._roam_duration):
                        self._finish_omnidirectional_roam()
                        return
                    self._roam_waypoints = self._generate_2d_desktop_waypoints(random.randint(2, 4))
                target_x, target_y = self._roam_waypoints[0]
                dx = target_x - self._pos_x
                dy = target_y - self._pos_y
                dist = math.hypot(dx, dy)

            base_speed = self._run_speed if self._state == PetState.RUN else self._walk_speed
            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            speed = base_speed * scale_mult

            if dist > 1e-3:
                dir_x = dx / dist
                dir_y = dy / dist
                if len(self._roam_waypoints) > 1 and dist < 90.0:
                    nx_wp, ny_wp = self._roam_waypoints[1]
                    dx2 = nx_wp - self._pos_x
                    dy2 = ny_wp - self._pos_y
                    dist2 = math.hypot(dx2, dy2)
                    if dist2 > 1e-3:
                        turn_w = max(0.0, min(0.65, (90.0 - dist) / 90.0 * 0.65))
                        steer_x = dir_x * (1.0 - turn_w) + (dx2 / dist2) * turn_w
                        steer_y = dir_y * (1.0 - turn_w) + (dy2 / dist2) * turn_w
                        steer_mag = math.hypot(steer_x, steer_y)
                        if steer_mag > 1e-3:
                            dir_x = steer_x / steer_mag
                            dir_y = steer_y / steer_mag
                desired_vx = dir_x * speed
                desired_vy = dir_y * speed
            else:
                desired_vx = 0.0
                desired_vy = 0.0

            prev_x, prev_y = self._pos_x, self._pos_y
            blend = 1.0 - math.exp(-12.0 * dt)
            self._vel_x += (desired_vx - self._vel_x) * blend
            self._vel_y += (desired_vy - self._vel_y) * blend
            avail = self._current_available_geometry()
            min_x = float(avail.left() + 16)
            max_x = float(max(avail.left() + 26, avail.right() - self.WINDOW_W - 16))
            min_y = float(avail.top() + 20)
            max_y = float(self._taskbar_floor_y(avail))
            self._pos_x = max(min_x, min(max_x, self._pos_x + self._vel_x * dt))
            self._pos_y = max(min_y, min(max_y, self._pos_y + self._vel_y * dt))
            self._update_window_pos()
            self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
            return

        # 2.5 3-Mode Mouse Evasion AI
        if self._state == PetState.EVADING:
            elapsed = now - self._evasion_start_time

            if elapsed >= self._evasion_duration:
                self._finish_mouse_evasion(caught=False)
                return

            cursor = QCursor.pos()
            pet_c = self.frameGeometry().center()
            dx_c = pet_c.x() - cursor.x()
            dy_c = pet_c.y() - cursor.y()
            dist_c = math.hypot(dx_c, dy_c)

            # Proximity catch condition (< 65px)
            if dist_c < 65.0:
                self._finish_mouse_evasion(caught=True)
                return

            avail = self._current_available_geometry()
            min_x = float(avail.left() + 20)
            max_x = float(avail.right() - self.WINDOW_W - 20)
            min_y = float(avail.top() + 30)
            max_y = float(self._taskbar_floor_y(avail))

            # Mode 2: Distance escape retreat if cursor closes within 160px (without corner-pinning)
            if dist_c < 160.0:
                cur_td = math.hypot(self._evasion_target_x - self._pos_x, self._evasion_target_y - self._pos_y)
                if cur_td < 120.0:
                    self._evasion_target_x, self._evasion_target_y = self._pick_evasion_escape_target(
                        min_x, max_x, min_y, max_y, float(cursor.x()), float(cursor.y()), 280.0
                    )

            # Mode 3: Fleeing with periodic taunts
            if now - self._last_taunt_time >= random.uniform(2.6, 3.6):
                self._last_taunt_time = now
                taunts = [
                    "잡아봐라~ 💨",
                    "메롱! 날렵한 뽕뽕이를 따라올 수 있을까? 😝",
                    "히히 못 잡겠지~? 🏃‍♂️✨",
                    "슉! 바람처럼 도망치기! ⚡",
                    "여기 있지롱~ 까꿍! 🦄💨",
                ]
                self.speech_bubble.show_message(random.choice(taunts), duration_ms=2000)
                self._run_js("typeof window.triggerEmotionEmote === 'function' && window.triggerEmotionEmote('excited');")

            # Sprint smoothly towards evasion target at scale-aware speed
            dx = self._evasion_target_x - self._pos_x
            dy = self._evasion_target_y - self._pos_y
            dist = math.hypot(dx, dy)
            scale_mult = max(0.55, min(1.22, 0.50 + self._scale_factor * 0.72))
            speed = (self._run_speed * 1.12) * scale_mult

            if dist <= 28.0:
                self._evasion_target_x = random.uniform(min_x, max_x)
                self._evasion_target_y = random.uniform(min_y, max_y)
                dx = self._evasion_target_x - self._pos_x
                dy = self._evasion_target_y - self._pos_y
                dist = math.hypot(dx, dy)

            if dist > 1e-3:
                prev_x, prev_y = self._pos_x, self._pos_y
                desired_vx = (dx / dist) * speed
                desired_vy = (dy / dist) * speed
                blend = 1.0 - math.exp(-12.0 * dt)
                self._vel_x += (desired_vx - self._vel_x) * blend
                self._vel_y += (desired_vy - self._vel_y) * blend
                self._pos_x = max(min_x, min(max_x, self._pos_x + self._vel_x * dt))
                self._pos_y = max(min_y, min(max_y, self._pos_y + self._vel_y * dt))
                self._update_window_pos()
                self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
            return

        # 3. Spider-Man Circular Pendulum Arc Swings + Smooth Parabolic Landing!
        if self._state == PetState.SPIDER_SWING:
            avail = self._current_available_geometry()
            floor_y = self._spider_floor_y
            min_win_x = float(avail.left() + 20)
            max_win_x = float(max(avail.left() + 60, avail.right() - self.WINDOW_W - 20))
            hx, hy = getattr(self, "_spider_hand_offset", (float(self.WINDOW_W // 2), 454.0))
            live_hand = getattr(self, "_live_hand_anchor", None)
            draw_hx = float(live_hand[0]) if live_hand is not None else hx
            draw_hy = float(live_hand[1]) if live_hand is not None else hy

            prev_x, prev_y = self._pos_x, self._pos_y
            phase = getattr(self, "_spider_phase", "swing")

            if phase == "swing":
                seg_dur = max(0.6, float(getattr(self, "_spider_seg_dur", 1.28)))
                self._spider_t += dt / seg_dur
                u = min(1.0, self._spider_t)

                anchor_pt = self._spider_anchor_global
                ax, ay = anchor_pt.x(), anchor_pt.y()
                l0 = float(getattr(self, "_spider_l_start", 380.0))
                l_arc = float(getattr(self, "_spider_l_arc", 340.0))
                th0 = float(getattr(self, "_spider_theta_start", -0.5))
                th1 = float(getattr(self, "_spider_theta_end", 0.68))

                if u < 0.08:
                    # Brief silk shoot-out & tensioning
                    shoot_u = u / 0.08
                    w_swing = 0.0
                    theta = th0
                    rope_l = l0
                    sag_px = (1.0 - shoot_u) * 8.5
                else:
                    w_swing = (u - 0.08) / 0.92
                    # Gravity-accelerated pendulum velocity profile: fastest at bottom of arc (w=0.5), gentle hang-time at ends!
                    s_arc = w_swing - 0.115 * math.sin(2.0 * math.pi * w_swing)
                    reel = min(1.0, w_swing / 0.36)
                    reel_s = reel * reel * (3.0 - 2.0 * reel)
                    rope_l = l0 + (l_arc - l0) * reel_s
                    theta = th0 + (th1 - th0) * s_arc
                    sag_px = 0.0

                hand_x = ax + rope_l * math.sin(theta)
                hand_y = ay + rope_l * math.cos(theta)
                self._pos_x = max(min_win_x, min(max_win_x, hand_x - hx))
                self._pos_y = max(float(avail.top() + 8), min(floor_y, hand_y - hy))
                self._update_window_pos()

                # Keep character facing swing travel vector while banking centripetally along rope angle `theta`
                swing_yaw = 1.22 * self._spider_dir
                self._current_stage_yaw = swing_yaw
                vx_est = (self._pos_x - prev_x) / max(0.008, dt)
                vy_est = (self._pos_y - prev_y) / max(0.008, dt)
                self._send_locomotion_batch(swing_yaw, vx_est, vy_est, int(self._spider_dir))

                hand_global = QPointF(self._pos_x + draw_hx, self._pos_y + draw_hy)
                if self._spider_overlay is None:
                    self._spider_overlay = SpiderWebOverlay()
                if u < 0.08:
                    # Extend silk progressively from hand toward ceiling anchor during shoot-out
                    su = max(0.15, u / 0.08)
                    tip_pt = QPointF(
                        hand_global.x() + (ax - hand_global.x()) * su,
                        hand_global.y() + (ay - hand_global.y()) * su,
                    )
                    self._spider_overlay.set_web_line(avail, hand_global, tip_pt, self.char_id, sag_px=sag_px)
                else:
                    self._spider_overlay.set_web_line(avail, hand_global, anchor_pt, self.char_id, sag_px=0.0)

                if u >= 1.0 or (now - self._last_spider_ipc_time) >= 0.018:
                    self._last_spider_ipc_time = now
                    self._run_js(
                        f"typeof window.setSpiderSwingState === 'function' && "
                        f"window.setSpiderSwingState(true, {w_swing:.3f}, {self._spider_dir:.1f}, {theta:.3f}, 'swing');"
                    )

                if u >= 1.0:
                    if self._spider_current_swing < self._spider_total_swings:
                        # Release high at apex and immediately fire the next forward ceiling web!
                        self._spider_current_swing += 1
                        self._setup_spider_swing_segment()
                    else:
                        # Final apex release: detach web and glide smoothly onto taskbar floor!
                        if self._spider_overlay is not None:
                            self._spider_overlay.hide()
                        self._spider_phase = "release"
                        self._spider_t = 0.0
                        self._spider_rel_x = self._pos_x
                        self._spider_rel_y = self._pos_y
                        self._spider_land_x = max(
                            min_win_x,
                            min(max_win_x, self._pos_x + self._spider_dir * 95.0),
                        )
                        self.trigger_3d_action("HappySpin")
                return

            # Ballistic parabolic landing glide after detaching final web
            self._spider_t += dt / 0.56
            rv = min(1.0, self._spider_t)
            rx0 = float(getattr(self, "_spider_rel_x", self._pos_x))
            ry0 = float(getattr(self, "_spider_rel_y", self._pos_y))
            lx1 = float(getattr(self, "_spider_land_x", rx0))
            self._pos_x = rx0 + (lx1 - rx0) * rv
            self._pos_y = ry0 + (floor_y - ry0) * (rv * rv) - math.sin(rv * math.pi) * 24.0
            self._update_window_pos()

            if rv >= 1.0 or (now - self._last_spider_ipc_time) >= 0.022:
                self._last_spider_ipc_time = now
                self._run_js(
                    f"typeof window.setSpiderSwingState === 'function' && "
                    f"window.setSpiderSwingState(true, {rv:.3f}, {self._spider_dir:.1f}, 0.0, 'release');"
                )

            if rv >= 1.0:
                if self._spider_overlay is not None:
                    self._spider_overlay.hide()
                self._state = PetState.IDLE
                self._pos_y = floor_y
                self._update_window_pos()
                self._run_js("typeof window.setSpiderSwingState === 'function' && window.setSpiderSwingState(false);")
                self._send_locomotion_batch(None, 0.0, 0.0, 0, force=True)
                self._current_stage_yaw = 0.0
                self.trigger_3d_action("DropLand")
                self.speech_bubble.show_message(
                    f"🕸️ {self._spider_total_swings}연속 원호 스윙 착지 완료!",
                    duration_ms=2200,
                )
                self._schedule_next_decision(2200, 3800)
            return

        # 4. Hide-and-Seek / Translucent Peeking Spot-and-Catch
        if self._state == PetState.HIDE_AND_SEEK:
            if not self._peek_revealed:
                if self._peek_depth < 1.0:
                    self._peek_depth = min(1.0, self._peek_depth + dt * 1.4)
                    # Gentle subtle sink (22px max) so 10% pet stays visible & spottable while camouflaged!
                    self._pos_y = self._peek_normal_y + self._peek_depth * 22.0
                    self._update_window_pos()
                    if self._peek_depth >= 1.0 or (now - getattr(self, "_last_peek_ipc_time", 0.0)) >= 0.033:
                        self._last_peek_ipc_time = now
                        self._run_js(f"typeof window.setPeekState === 'function' && window.setPeekState(true, {self._peek_depth * 0.35:.3f});")

                cursor = QCursor.pos()
                local_c = self.mapFromGlobal(cursor)
                on_pet_cursor = self._is_point_on_character(local_c.x(), local_c.y(), pad=14)
                timed_out = (now - getattr(self, "_peek_start_time", now)) >= getattr(self, "_peek_max_duration", 9.0)
                if on_pet_cursor or timed_out:
                    self._finish_hide_and_seek(caught=on_pet_cursor and not timed_out)
            return

        # 5. Screen Content & Desktop Folder Heist 2.0 (Running in 2D with Stolen Piece or Real Folder on hands)
        if self._state == PetState.WINDOW_HEIST:
            is_folder_heist = (getattr(self, "_heist_kind", "screen") == "folder")
            if is_folder_heist and self._heist_phase == "run_to_folder" and self._heist_target_pos is not None:
                ftx, fty = self._heist_target_pos
                fdx, fdy = ftx - self._pos_x, fty - self._pos_y
                fdist = math.hypot(fdx, fdy)
                step_spd = (self._run_speed * 1.05) * max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
                if fdist <= max(42.0, step_spd * dt) or (now - self._heist_start_time) >= 3.2:
                    self._heist_phase = "flee_with_folder"
                    if hasattr(self, "carried_folder_widget"):
                        self.carried_folder_widget.set_folder(self._heist_folder_label)
                        self._reposition_carried_folder_widget()
                        self.carried_folder_widget.show()
                        self.carried_folder_widget.raise_()
                    self.speech_bubble.show_message(
                        f"잡았다~! [{self._heist_folder_label}] 내가 들고 도망간다!! 📁💨 클릭해봐!",
                        duration_ms=3400,
                    )
                else:
                    prev_x, prev_y = self._pos_x, self._pos_y
                    blend = 1.0 - math.exp(-12.0 * dt)
                    self._vel_x += ((fdx / fdist) * step_spd - self._vel_x) * blend
                    self._vel_y += ((fdy / fdist) * step_spd - self._vel_y) * blend
                    self._pos_x += self._vel_x * dt
                    self._pos_y += self._vel_y * dt
                    self._update_window_pos()
                    self._sync_movement_facing(prev_x, prev_y, dt, fdx, fdy)
                return

            if is_folder_heist and hasattr(self, "carried_folder_widget") and self.carried_folder_widget.isVisible():
                self._reposition_carried_folder_widget()
            elif hasattr(self, "stolen_piece_widget") and self.stolen_piece_widget.isVisible():
                self._reposition_stolen_piece_widget()

            # Proximity catch check (< 72px)
            cursor = QCursor.pos()
            pet_c = self.frameGeometry().center()
            dist_cursor = (cursor - pet_c).manhattanLength()
            if dist_cursor < 72:
                self.restore_screen_heist(caught_by_user=True)
                return

            if is_folder_heist and dist_cursor < 210:
                avail = self._current_available_geometry()
                min_x = float(avail.left() + 16)
                max_x = float(max(avail.left() + 26, avail.right() - self.WINDOW_W - 16))
                min_y = float(avail.top() + 20)
                max_y = float(self._taskbar_floor_y(avail))
                esc_dx = float(pet_c.x() - cursor.x())
                esc_dy = float(pet_c.y() - cursor.y())
                esc_d = max(1.0, math.hypot(esc_dx, esc_dy))
                self._heist_waypoints = [(
                    max(min_x, min(max_x, self._pos_x + (esc_dx / esc_d) * 260.0)),
                    max(min_y, min(max_y, self._pos_y + (esc_dy / esc_d) * 180.0)),
                )] + self._heist_waypoints[1:]

            if not self._heist_waypoints:
                self._heist_waypoints = self._generate_2d_desktop_waypoints(random.randint(3, 5))

            target_x, target_y = self._heist_waypoints[0]
            dx = target_x - self._pos_x
            dy = target_y - self._pos_y
            dist = math.hypot(dx, dy)
            advance_r = 38.0 if len(self._heist_waypoints) > 1 else 24.0
            if dist <= advance_r:
                self._heist_waypoints.pop(0)
                if not self._heist_waypoints:
                    self._heist_waypoints = self._generate_2d_desktop_waypoints(random.randint(3, 5))
                target_x, target_y = self._heist_waypoints[0]
                dx = target_x - self._pos_x
                dy = target_y - self._pos_y
                dist = math.hypot(dx, dy)

            scale_mult = max(0.72, min(1.22, 0.64 + self._scale_factor * 0.65))
            step_speed = (self._run_speed * 1.0) * scale_mult
            if dist > 1e-3:
                prev_x, prev_y = self._pos_x, self._pos_y
                desired_vx = (dx / dist) * step_speed
                desired_vy = (dy / dist) * step_speed
                blend = 1.0 - math.exp(-12.0 * dt)
                self._vel_x += (desired_vx - self._vel_x) * blend
                self._vel_y += (desired_vy - self._vel_y) * blend
                avail = self._current_available_geometry()
                min_x = float(avail.left() + 16)
                max_x = float(max(avail.left() + 26, avail.right() - self.WINDOW_W - 16))
                min_y = float(avail.top() + 20)
                max_y = float(self._taskbar_floor_y(avail))
                self._pos_x = max(min_x, min(max_x, self._pos_x + self._vel_x * dt))
                self._pos_y = max(min_y, min(max_y, self._pos_y + self._vel_y * dt))
                self._update_window_pos()
                self._sync_movement_facing(prev_x, prev_y, dt, dx, dy)
            return

        # 6. Magic Rainbow Graffiti / Fireworks Festival
        if self._state == PetState.MAGIC_DOODLE:
            prev_dp = self._doodle_progress
            self._doodle_progress = min(1.0, self._doodle_progress + dt / 2.0)
            if (prev_dp < 1.0 and self._doodle_progress >= 1.0) or (self._doodle_progress < 1.0 and (now - self._last_doodle_ipc_time) >= 0.033):
                self._last_doodle_ipc_time = now
                self._run_js(f"typeof window.setMagicDoodleState === 'function' && window.setMagicDoodleState(true, '{self._doodle_shape}', {self._doodle_progress:.3f});")
            if self._doodle_progress >= 1.0:
                self._doodle_timer += dt
                if self._doodle_timer > 0.05 and not getattr(self, "_doodle_proud_triggered", False):
                    self._doodle_proud_triggered = True
                    self.trigger_3d_action("Proud", emotion="proud")
                    shape_kr = {"heart": "하트 💖", "star": "별 🌟", "fireworks": "불꽃 축제 🎆"}.get(self._doodle_shape, self._doodle_shape)
                    self.speech_bubble.show_message(f"짜잔! 🎆 바탕화면에 터뜨린 화려한 마법 [{shape_kr}] 완성! 멋지죠? ✨", duration_ms=4000)
                if self._doodle_timer >= 4.0:
                    self._state = PetState.IDLE
                    self._run_js("typeof window.setMagicDoodleState === 'function' && window.setMagicDoodleState(false);")
                    self._schedule_next_decision(2200, 3800)
            return

        # 7. Superhero Multi-Wave Flight (Extended 8.0 ~ 25.0s with multi-wave swoops & real OS mouse stealing)
        if self._state == PetState.SUPERMAN_FLY:
            elapsed = now - self._superman_start_time
            p = min(1.0, elapsed / max(0.1, self._superman_duration))
            self._superman_progress = p
            avail = self._current_available_geometry()
            min_x = float(avail.left() + 40)
            max_x = float(avail.right() - self.WINDOW_W - 40)
            sky_y = float(avail.top() + 60)
            floor_y = self._superman_floor_y

            prev_x = self._pos_x
            prev_y = self._pos_y

            mid_y = sky_y + (floor_y - sky_y) * 0.40
            amp_y = (floor_y - sky_y) * 0.35
            cruise_start_x = min_x
            cruise_start_y = mid_y
            end_osc = (math.sin(math.pi * self._superman_waves - math.pi / 2.0) + 1.0) / 2.0
            cruise_end_x = min_x + (max_x - min_x) * end_osc
            cruise_end_y = mid_y + math.sin(math.pi * self._superman_waves * 2.0) * amp_y

            hand_anchor = getattr(self, "_live_hand_anchor", None)
            if hand_anchor is not None:
                hx, hy = hand_anchor
            else:
                hx = self.WINDOW_W // 2
                hy = int(469.1 - 140.0 * max(0.10, self._scale_factor))

            # Phase 1: Swoop directly to live mouse cursor when stealing mouse (mode == 1) before carrying it!
            if p < 0.16:
                u = p / 0.16
                s = u * u * (3.0 - 2.0 * u)
                if self._superman_mode == 1 and not self._cursor_grabbed:
                    live_cur = QCursor.pos()
                    grab_target_x = max(float(avail.left() + 8), min(float(avail.right() - self.WINDOW_W - 8), float(live_cur.x() - hx)))
                    grab_target_y = max(float(avail.top() + 8), min(floor_y, float(live_cur.y() - hy)))
                    self._pos_x = self._superman_start_x + (grab_target_x - self._superman_start_x) * s
                    self._pos_y = self._superman_start_y + (grab_target_y - self._superman_start_y) * s
                    if u >= 0.85 or math.hypot(self._pos_x - grab_target_x, self._pos_y - grab_target_y) < 38.0:
                        self._cursor_grabbed = True
                        self._last_enforced_cursor_pos = live_cur
                        self._stolen_cursor_pos = live_cur
                        self.speech_bubble.show_message("잡았다!! 내 손에 꽉 쥐고 하늘로 날아간다~! 🖱️🚀", duration_ms=2600)
                else:
                    self._pos_x = self._superman_start_x + (cruise_start_x - self._superman_start_x) * s
                    self._pos_y = (
                        self._superman_start_y
                        + (cruise_start_y - self._superman_start_y) * s
                        - math.sin(u * math.pi) * 65.0
                    )
            # Phase 2: Multi-wave Swoop Cruise (0.16 <= p < 0.88)
            elif p < 0.88:
                if self._superman_mode == 1 and not self._cursor_grabbed:
                    self._cursor_grabbed = True
                    self._last_enforced_cursor_pos = QCursor.pos()
                cruise_p = (p - 0.16) / 0.72
                x_osc = (math.sin(cruise_p * math.pi * self._superman_waves - math.pi / 2.0) + 1.0) / 2.0
                self._pos_x = min_x + (max_x - min_x) * x_osc
                self._pos_y = mid_y + math.sin(cruise_p * math.pi * self._superman_waves * 2.0) * amp_y

            # Phase 3: C0-Continuous Glide Landing (0.88 <= p <= 1.0)
            else:
                land_p = (p - 0.88) / 0.12
                s = land_p * land_p * (3.0 - 2.0 * land_p)
                self._pos_x = cruise_end_x
                self._pos_y = cruise_end_y + (floor_y - cruise_end_y) * s

            self._update_window_pos()

            # Mode 1: Physically carry the Windows OS cursor along with the character's hands once grabbed!
            if self._superman_mode == 1 and self._cursor_grabbed and not getattr(self, "_superman_cursor_released", False):
                cur_mouse = QCursor.pos()
                last_enf = self._last_enforced_cursor_pos
                if last_enf is not None and (cur_mouse - last_enf).manhattanLength() > 240:
                    self._cursor_escape_ticks += 1
                    if self._cursor_escape_ticks >= 3:
                        # User intentionally shook mouse sharply to reclaim control
                        self._superman_cursor_released = True
                        self.speech_bubble.show_message("앗 놓쳤다! 힘 세시네요~ 🖱️💦", duration_ms=2200)
                else:
                    self._cursor_escape_ticks = 0
                if not self._superman_cursor_released:
                    tx = int(round(self._pos_x + hx))
                    ty = int(round(self._pos_y + hy))
                    target_cursor = QPoint(tx, ty)
                    try:
                        ctypes.windll.user32.SetCursorPos(tx, ty)
                    except Exception:
                        pass
                    QCursor.setPos(target_cursor)
                    actual_pos = QCursor.pos()
                    self._last_enforced_cursor_pos = actual_pos
                    self._stolen_cursor_pos = actual_pos
                    self._last_cursor_global = actual_pos

            # Dynamic velocity, banking and batched yaw facing
            vx = self._pos_x - prev_x
            vy = self._pos_y - prev_y
            safe_dt = max(dt, 0.016)
            vel_x = vx / safe_dt
            vel_y = vy / safe_dt
            facing_dir = (1 if vx >= 0 else -1) if abs(vx) > 0.5 else (self._last_facing_dir or 0)
            flight_yaw = math.atan2(vx, vy) if math.hypot(vx, vy) > 0.8 else self._current_stage_yaw
            self._current_stage_yaw = flight_yaw
            self._send_locomotion_batch(flight_yaw, vel_x, vel_y, facing_dir)

            if p >= 1.0 or (now - self._last_superman_ipc_time) >= 0.033:
                self._last_superman_ipc_time = now
                self._run_js(
                    f"typeof window.setSupermanFlyState === 'function' && "
                    f"window.setSupermanFlyState(true, {p:.3f}, {self._superman_mode});"
                )

            if p >= 1.0:
                self._state = PetState.IDLE
                self._pos_y = floor_y
                self._update_window_pos()
                self._run_js("typeof window.setSupermanFlyState === 'function' && window.setSupermanFlyState(false);")
                self._set_stage_yaw_override(None)
                self._current_stage_yaw = 0.0
                self._set_3d_facing(0)
                self.trigger_3d_action("DropLand")
                if self._superman_mode == 1:
                    self.speech_bubble.show_message("히히! 낚아챈 마우스 포인터 안전하게 착륙 완료! 🖱️💖", duration_ms=3200)
                elif self._superman_mode == 2:
                    self.speech_bubble.show_message("서류 파일 안전 배송 완료! 📁 우주 여행 즐거웠어요~!", duration_ms=3200)
                else:
                    self.speech_bubble.show_message(
                        f"초음속 {int(self._superman_duration)}초 다방향 비행 완료! 🚀 상쾌해요!",
                        duration_ms=3200,
                    )
                self._schedule_next_decision(2200, 3800)
            return

    # -------------------------------------------------------------------------
    # Tactile Mouse Interactions (3-Zone Poke, Drag + Gravity, Dbl/Right Chat)
    # -------------------------------------------------------------------------
    def _finish_hide_and_seek(self, caught: bool = True) -> None:
        if self._peek_revealed:
            return
        self._peek_revealed = True
        self._peek_depth = 0.0
        self._pos_y = self._peek_normal_y
        self._update_window_pos()
        self._stillness_start_time = time.perf_counter()
        self._current_opacity = 1.0
        self.setWindowOpacity(1.0)
        self._run_js("typeof window.setPeekState === 'function' && window.setPeekState(false);")
        self.trigger_3d_action("Jump", emotion="excited")
        if caught and hasattr(self, "rpg_state"):
            self.rpg_state.gold += 45
            self.rpg_state.save()
            self._sync_rpg_to_js()
            if hasattr(self, "rpg_hub") and self.rpg_hub.isVisible():
                self.rpg_hub.refresh_ui()
            self.speech_bubble.show_message("까꿍! 🙈🎉 들켰다! 숨바꼭질 보너스 +45G!", duration_ms=3200)
        else:
            self.speech_bubble.show_message("까꿍! 🙈 먼저 짠 하고 나왔지롱~!", duration_ms=3200)
        self._state = PetState.IDLE
        self._schedule_next_decision(1600, 2800)

    def _on_single_click_poke(self) -> None:
        if (
            self._is_dragging
            or self._left_pressed
            or self._is_blocked_by_arena_or_hidden()
            or self.is_action_busy(include_locomotion=False)
        ):
            return
        rel_x, rel_y = self._pending_poke_rel
        vp_x = rel_x * max(1, self.VIEWPORT_RECT.width())
        vp_y = rel_y * max(1, self.VIEWPORT_RECT.height())
        if not self._is_point_on_character(vp_x, vp_y, pad=12):
            return

        self._stillness_start_time = time.perf_counter()
        self._pause_autonomous_walk(play_idle=False)
        self._set_3d_facing(0)

        now = time.perf_counter()
        show_bubble = (not self.chat_bar.isVisible()) and (now - self._last_poke_bubble_time >= 2.6)

        if rel_y < 0.30:
            self._trigger_3d_poke("horn")
            if show_bubble:
                self._last_poke_bubble_time = now
                horn_msg = (
                    "반짝! 🌟 황금 별 에너지 충전 완료~! 🎄✨"
                    if self.char_id == "tree"
                    else "뿅! 무지개 뿔 마법 충전 완료~! 🌈✨"
                )
                self.speech_bubble.show_message(horn_msg, duration_ms=2600)
        elif rel_y < 0.58:
            self._trigger_3d_poke("face")
            if show_bubble:
                self._last_poke_bubble_time = now
                face_msg = (
                    "헤헤, 말랑한 아기곰 볼 콕 찔렀지?! 🐻💕"
                    if self.char_id == "tree"
                    else "헤헤, 말랑한 모찌 볼 콕 찔렀지?! 😆💕"
                )
                self.speech_bubble.show_message(face_msg, duration_ms=2600)
        else:
            if random.random() < 0.45:
                self.trigger_3d_action("Dance", duration_ms=2600, emotion="excited")
            else:
                self._trigger_3d_poke("belly")
            if show_bubble:
                self._last_poke_bubble_time = now
                belly_msg = (
                    "까르르! 폭신한 코코아 배 간지러워요~! 🎄🎵"
                    if self.char_id == "tree"
                    else "까르르! 배 간지러워요~! 🦄🎵"
                )
                self.speech_bubble.show_message(belly_msg, duration_ms=2600)

        self._schedule_next_decision(2200, 3800)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        etype = event.type()
        if etype not in _HANDLED_EVENT_TYPES:
            return False

        # Application-wide ShortcutOverride & KeyPress interception (handled by primary controller to prevent Chromium Ctrl+R reload!)
        if self.char_id == "ppong" and etype in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            try:
                mods = event.modifiers()
                ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
                shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
                alt = bool(mods & Qt.KeyboardModifier.AltModifier)
                if not alt:
                    focus_w = QApplication.focusWidget()
                    is_text = isinstance(focus_w, QLineEdit) or (
                        isinstance(watched, QWidget)
                        and hasattr(self, "chat_window")
                        and self.chat_window.isVisible()
                        and self.chat_window.isAncestorOf(watched)
                        and not ctrl
                    )
                    key_int = int(event.key())
                    target_pet = self._resolve_shortcut_pet()
                    if etype == QEvent.Type.ShortcutOverride:
                        if ctrl or (not is_text and key_int == int(Qt.Key.Key_F)):
                            event.accept()
                            return True
                    elif etype == QEvent.Type.KeyPress and not event.isAutoRepeat():
                        if target_pet.dispatch_pet_hotkey(key_int, ctrl=ctrl, shift=shift, is_text_input=is_text):
                            event.accept()
                            return True
            except Exception:
                pass

        if isinstance(watched, QWidget) and (
            watched is self or watched is self.web_view or self.web_view.isAncestorOf(watched)
        ):
            if etype == QEvent.Type.ContextMenu:
                if time.perf_counter() >= getattr(self, "_ignore_right_release_until", 0.0):
                    vp_pt = self.web_view.mapFromGlobal(QCursor.pos())
                    if self._is_point_on_character(vp_pt.x(), vp_pt.y(), pad=28):
                        self._toggle_radial_from_right_click(0.45)
                return True

            if etype == QEvent.Type.Wheel:
                vp_pt = self.web_view.mapFromGlobal(QCursor.pos())
                if not self._is_point_on_character(vp_pt.x(), vp_pt.y(), pad=14):
                    return True
                # Character scaling with mouse wheel strictly over pet
                self._last_user_activity_time = time.perf_counter()
                self._stillness_start_time = self._last_user_activity_time
                delta_y = event.angleDelta().y()
                if delta_y != 0:
                    step = 0.05 if delta_y > 0 else -0.05
                    self.set_scale_factor(self._scale_factor + step)
                    return True

            if etype == QEvent.Type.MouseButtonPress:
                self._last_user_activity_time = time.perf_counter()
                self._stillness_start_time = self._last_user_activity_time
                if self._is_napping:
                    self._is_napping = False
                    self.trigger_3d_action("Stretch", emotion="happy")
                btn = event.button()
                if btn == Qt.MouseButton.LeftButton:
                    # Immediate catch during Hide-and-Seek, Screen Content Heist or Mouse Evasion
                    if self._state == PetState.MICRO_TOY:
                        coord = getattr(self, "coordinator", None)
                        if coord is not None and hasattr(coord, "micro_toys"):
                            coord.micro_toys.interact_active_toy(event.globalPosition().toPoint())
                            return True
                    if self._state == PetState.HIDE_AND_SEEK:
                        self._activate_and_focus_pet()
                        self._finish_hide_and_seek(caught=True)
                        return True
                    if self._state == PetState.WINDOW_HEIST:
                        self._activate_and_focus_pet()
                        self.restore_screen_heist(caught_by_user=True)
                        return True
                    if self._state == PetState.EVADING:
                        self._activate_and_focus_pet()
                        self._finish_mouse_evasion(caught=True)
                        return True

                    vp_pt = self.web_view.mapFromGlobal(event.globalPosition().toPoint())
                    if not self._is_point_on_character(vp_pt.x(), vp_pt.y(), pad=16):
                        return True

                    if self._state == PetState.PERCHING:
                        coord = getattr(self, "coordinator", None)
                        if coord is not None and hasattr(coord, "perch_controller"):
                            coord.perch_controller.clear_perch_for_pet(self)
                        self._state = PetState.IDLE
                        self._schedule_next_decision(2000, 3600)

                    self._activate_and_focus_pet()
                    self._left_pressed = True
                    self._is_dragging = False
                    self._drag_vel_px = (0.0, 0.0)
                    self._drag_start_global = event.globalPosition().toPoint()
                    self._drag_last_global = self._drag_start_global
                    self._drag_last_time = time.perf_counter()
                    self._window_start_pos = self.frameGeometry().topLeft()

                    rx = max(0.0, min(1.0, vp_pt.x() / max(1, self.VIEWPORT_RECT.width())))
                    ry = max(0.0, min(1.0, vp_pt.y() / max(1, self.VIEWPORT_RECT.height())))
                    self._pending_poke_rel = (rx, ry)
                    return False
                if btn == Qt.MouseButton.RightButton:
                    vp_pt = self.web_view.mapFromGlobal(event.globalPosition().toPoint())
                    if not self._is_point_on_character(vp_pt.x(), vp_pt.y(), pad=28):
                        self._right_press_on_char = False
                        return True
                    self._right_press_on_char = True
                    self._single_click_timer.stop()
                    self._toggle_radial_from_right_click(0.25)
                    return True

            elif etype == QEvent.Type.MouseMove:
                if self._left_pressed and not (event.buttons() & Qt.MouseButton.LeftButton):
                    self._left_pressed = False
                    if self._is_dragging or self._state == PetState.DRAGGING:
                        self._is_dragging = False
                        self._set_3d_drag_state(False, 0.0, 0.0)
                        self._state = PetState.IDLE
                        self._schedule_next_decision(1800, 3200)
                elif self._left_pressed:
                    cur_global = event.globalPosition().toPoint()
                    delta = cur_global - self._drag_start_global
                    if not self._is_dragging and delta.manhattanLength() > 6:
                        self._is_dragging = True
                        self._single_click_timer.stop()
                        if hasattr(self, "radial_menu"):
                            self.radial_menu.close_all()
                        coord = getattr(self, "coordinator", None)
                        if coord is not None and coord.is_minigame_active():
                            coord._stop_minigame()
                        if self.is_action_busy(include_locomotion=False):
                            self.cancel_all_active_actions()
                        elif self._state == PetState.PETTING:
                            self._set_3d_petting_state(False)
                        self._pause_autonomous_walk(play_idle=True)
                        self._state = PetState.DRAGGING

                    if self._is_dragging:
                        now = time.perf_counter()
                        dt = max(0.008, now - self._drag_last_time)
                        step_dx = cur_global.x() - self._drag_last_global.x()
                        step_dy = cur_global.y() - self._drag_last_global.y()
                        raw_vx = step_dx / dt
                        raw_vy = step_dy / dt
                        self._drag_vel_px = (raw_vx, raw_vy)
                        vx = max(-1.5, min(1.5, raw_vx / 900.0))
                        vy = max(-1.5, min(1.5, -raw_vy / 900.0))
                        self._drag_last_global = cur_global
                        self._drag_last_time = now

                        new_pos = self._window_start_pos + delta
                        self._pos_x = float(new_pos.x())
                        self._pos_y = float(new_pos.y())
                        self._nudged_for_chat = 0
                        self.move(new_pos)
                        self._set_3d_drag_state(True, vx, vy)
                        return True

            elif etype == QEvent.Type.MouseButtonRelease:
                btn = event.button()
                if btn == Qt.MouseButton.LeftButton:
                    was_dragging = self._is_dragging
                    self._left_pressed = False
                    self._is_dragging = False
                    if was_dragging:
                        self._set_3d_drag_state(False, 0.0, 0.0)
                        avail = self._current_available_geometry()
                        floor_y = self._taskbar_floor_y(avail)
                        if (
                            self._taskbar_gravity_enabled
                            and not self.chat_bar.isVisible()
                            and self._pos_y < floor_y - 8.0
                        ):
                            raw_vx, raw_vy = self._drag_vel_px
                            self._fall_vx = max(-420.0, min(420.0, raw_vx * 0.42))
                            self._fall_vy = max(-320.0, min(220.0, raw_vy * 0.32))
                            self._fall_bounced = False
                            self._last_tick_time = time.perf_counter()
                            self._state = PetState.FALLING
                            self._set_3d_falling_state(True, -0.5)
                        else:
                            self._pos_x = max(float(avail.left() - 24), min(float(avail.right() - self.WINDOW_W + 24), self._pos_x))
                            self._pos_y = max(float(avail.top() - 120), min(floor_y, self._pos_y))
                            self.move(int(round(self._pos_x)), int(round(self._pos_y)))
                            self._state = PetState.IDLE
                            self._schedule_next_decision(2000, 3600)
                        return True
                    else:
                        vp_pt = self.web_view.mapFromGlobal(event.globalPosition().toPoint())
                        if not self._is_point_on_character(vp_pt.x(), vp_pt.y(), pad=16):
                            return True
                        self._single_click_timer.start()
                        return False
                elif btn == Qt.MouseButton.RightButton:
                    self._single_click_timer.stop()
                    was_right_on_char = getattr(self, "_right_press_on_char", False)
                    self._right_press_on_char = False
                    now_r = time.perf_counter()
                    if now_r < getattr(self, "_ignore_right_release_until", 0.0) or (now_r - getattr(self, "_last_right_toggle_ts", 0.0)) < 0.65:
                        return True
                    vp_pt = self.web_view.mapFromGlobal(event.globalPosition().toPoint())
                    if not was_right_on_char and not self._is_point_on_character(vp_pt.x(), vp_pt.y(), pad=28):
                        return True
                    self._toggle_radial_from_right_click(0.45)
                    return True

            elif etype == QEvent.Type.MouseButtonDblClick:
                if event.button() == Qt.MouseButton.LeftButton:
                    self._single_click_timer.stop()
                    self._left_pressed = False
                    if self._is_dragging or self._state == PetState.DRAGGING:
                        self._is_dragging = False
                        self._set_3d_drag_state(False, 0.0, 0.0)
                        self._state = PetState.IDLE
                    self.on_pet_activated()
                    return True

        return super().eventFilter(watched, event)

    def on_pet_activated(self) -> None:
        """Triggered on double-left-click or radial '대화' item: plays Wave/Jump & toggles chat window."""
        self._single_click_timer.stop()
        if hasattr(self, "radial_menu"):
            self.radial_menu.close_all()
        coord = getattr(self, "coordinator", None)
        if coord is not None and coord.is_minigame_active():
            coord._stop_minigame()
        if self.is_action_busy(include_locomotion=False):
            self.cancel_all_active_actions()
        elif self._state == PetState.PETTING:
            self._set_3d_petting_state(False)
        self._pause_autonomous_walk(play_idle=False)
        self._set_3d_facing(0)

        anim = "Jump" if self._greet_toggle_flip else "Wave"
        self._greet_toggle_flip = not self._greet_toggle_flip
        self.trigger_3d_action(anim)

        if self.chat_bar.isVisible():
            self._hide_chat_bar()
        else:
            self._show_chat_bar()

    def _show_chat_bar(self) -> None:
        self.chat_window.show_beside_pet(self.frameGeometry(), owner_pet=self)

    def toggle_ai_chat(self) -> None:
        if self.chat_window.isVisible() and getattr(self.chat_window, "owner_pet", None) is self:
            self._hide_chat_bar()
        else:
            self._show_chat_bar()

    def toggle_gemini_chat(self) -> None:
        if self.chat_window.isVisible() and getattr(self.chat_window, "owner_pet", None) is self:
            self._hide_chat_bar()
        else:
            self.chat_window.open_gemini_web(self.frameGeometry(), owner_pet=self)

    def _hide_chat_bar(self) -> None:
        self.chat_window.hide()
        self._schedule_next_decision(2000, 3600)

    # -------------------------------------------------------------------------
    # LLM Conversation Flow & Decoupled Lip-Sync / Emotion-Motion Sync
    # -------------------------------------------------------------------------
    def _open_llm_settings(self) -> None:
        dlg = LLMSettingsDialog(self._llm_config, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._prefs.llm_url = self._llm_config.api_url
            self._prefs.llm_model = self._llm_config.model
            self._prefs.llm_api_key = self._llm_config.api_key
            self._prefs.save(self.char_id)
            coord = getattr(self, "coordinator", None)
            if coord is not None:
                partner = coord.get_partner(self)
                if partner is not None:
                    partner._llm_config.api_url = self._llm_config.api_url
                    partner._llm_config.model = self._llm_config.model
                    partner._llm_config.api_key = self._llm_config.api_key
                    partner._prefs.llm_url = self._llm_config.api_url
                    partner._prefs.llm_model = self._llm_config.model
                    partner._prefs.llm_api_key = self._llm_config.api_key
                    partner._prefs.save(partner.char_id)

    def _on_user_chat_submitted(self, user_text: str) -> None:
        if getattr(self.chat_window, "owner_pet", None) not in (None, self):
            return
        if self._active_worker is not None and self._active_worker.isRunning():
            return
        if self.is_action_busy(include_locomotion=False):
            self.cancel_all_active_actions()
        self._pause_autonomous_walk(play_idle=False)
        self._set_3d_facing(0)

        text_clean = str(user_text or "").lower().strip()
        if hasattr(self, "memory_store"):
            learned = self.memory_store.observe_user_message(user_text)
            base_sys = TREE_SYSTEM_PROMPT if self.char_id == "tree" else SYSTEM_PROMPT
            self._conversation[0]["content"] = (
                base_sys
                + self.memory_store.build_prompt_context()
                + self.dialogue_engine.build_persona_system_prompt(self)
            )
            if learned:
                if hasattr(self, "ambient_hub") and self.ambient_hub.isVisible():
                    self.ambient_hub.refresh_ui()
                if hasattr(self, "chat_window"):
                    self.chat_window.add_message("pet", f"💭 기억 수첩에 꼭 적어뒀어요! ({' · '.join(learned)})", "memory_saved")

        # 0.0. Partner (Ppong-ppong-i & Tree) Dual-Pet Interaction Commands
        coord = getattr(self, "coordinator", None)
        if coord is not None:
            if any(w in text_clean for w in ["달리기 시합", "달리기 게임", "누가 이기나", "경주", "레이스", "같이 달리기"]):
                self.chat_bar.set_busy(False)
                coord.start_running_race()
                self.chat_window.add_message("pet", "뽕뽕이와 트리의 흥미진진한 바탕화면 달리기 시합 시작! 🏁🏃💨", "partner_race")
                return
            if any(w in text_clean for w in ["둘이 술래잡기", "서로 술래잡기", "친구랑 술래잡기", "트리랑 술래잡기", "뽕뽕이랑 술래잡기"]):
                self.chat_bar.set_busy(False)
                coord.start_mutual_tag()
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 서로 쫓고 쫓기는 술래잡기를 시작해요! 👹🏃💨", "partner_tag")
                return
            if any(w in text_clean for w in ["박치기", "1:1 대결", "둘이 대결", "서로 대결", "트리랑 대결", "뽕뽕이랑 대결", "부딪혀"]):
                self.chat_bar.set_busy(False)
                coord.start_friendly_duel()
                self.chat_window.add_message("pet", "뽕뽕이와 트리의 1:1 박치기 파워 대결! ⚔️💥", "partner_duel")
                return
            if any(w in text_clean for w in ["둘이 인사", "서로 인사", "친구와 인사", "트리랑 인사", "뽕뽕이랑 인사"]):
                self.chat_bar.set_busy(False)
                coord.greet_each_other()
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 서로 반갑게 인사해요! 🦄🤝🎄", "partner_greet")
                return
            if any(w in text_clean for w in ["같이 춤", "함께 춤", "둘이 춤", "듀엣 댄스", "합동 댄스"]):
                self.chat_bar.set_busy(False)
                coord.duet_dance()
                self.chat_window.add_message("pet", "뽕뽕이와 트리의 신나는 합동 듀엣 댄스 타임! 💃🕺✨", "partner_dance")
                return
            if any(w in text_clean for w in ["간식 파티", "같이 간식", "함께 간식", "둘이 간식"]):
                self.chat_bar.set_busy(False)
                coord.share_snack()
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 맛있는 간식을 사이좋게 나눠 먹어요! 🍬🍪💖", "partner_snack")
                return
            if any(w in text_clean for w in ["같이 산책", "함께 산책", "둘이 산책"]):
                self.chat_bar.set_busy(False)
                coord.roam_together()
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 나란히 바탕화면 동반 산책을 떠납니다! 🗺️🌈🎄", "partner_roam")
                return
            if any(w in text_clean for w in ["까꿍 놀이", "둘이 까꿍", "놀래켜", "서로 숨바꼭질"]):
                self.chat_bar.set_busy(False)
                coord.start_peekaboo_prank()
                self.chat_window.add_message("pet", "뽕뽕이와 트리의 깜짝 까꿍 놀래키기 장난 시작! 👻✨", "partner_peekaboo")
                return
            if any(w in text_clean for w in ["폴더 패스", "폴더 놀이", "둘이 패스", "주고받기"]):
                self.chat_bar.set_busy(False)
                coord.start_folder_pass_game()
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 바탕화면 폴더 패스 놀이를 시작했어요! 📁⚡", "partner_pass")
                return
            if any(w in text_clean for w in ["낮잠 깨", "깨우기", "자고 있", "콕콕"]):
                self.chat_bar.set_busy(False)
                coord.start_wake_up_poke()
                self.chat_window.add_message("pet", "살금살금~ 친구 낮잠 콕콕 깨우기 장난을 시작해요! 👉💤", "partner_poke")
                return
            if any(w in text_clean for w in ["둘이 수다", "수다 떨", "꽁냥", "대화해"]):
                self.chat_bar.set_busy(False)
                coord.start_chatter_banter()
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 마주 보고 꽁냥꽁냥 수다 타임을 열었어요! 💬💕", "partner_chatter")
                return
            if any(w in text_clean for w in ["축구", "농구", "배드민턴", "배트민터", "테니스", "배구", "스포츠", "공놀이", "경기"]):
                self.chat_bar.set_busy(False)
                s_key = None
                if "축구" in text_clean:
                    s_key = "soccer"
                elif "농구" in text_clean:
                    s_key = "basketball"
                elif "배드민턴" in text_clean or "배트민터" in text_clean:
                    s_key = "badminton"
                elif "테니스" in text_clean:
                    s_key = "tennis"
                elif "배구" in text_clean:
                    s_key = "volleyball"
                coord.start_sports_match(s_key)
                self.chat_window.add_message("pet", "뽕뽕이와 트리의 신나는 바탕화면 스포츠 매치 시작! ⚽🏀🏸🎾", "partner_sports")
                return
            if any(w in text_clean for w in ["같이 캠핑", "둘이 캠핑", "함께 캠핑", "같이 집", "둘이 집", "함께 집", "같이 낚시", "둘이 낚시", "함께 낚시", "같이 요리", "같이 정원", "같이 기타", "협동 놀이"]):
                self.chat_bar.set_busy(False)
                h_key = None
                if "캠핑" in text_clean:
                    h_key = "camping"
                elif "집" in text_clean:
                    h_key = "build_house"
                elif "낚시" in text_clean:
                    h_key = "fishing"
                elif "요리" in text_clean:
                    h_key = "cooking"
                elif "정원" in text_clean:
                    h_key = "gardening"
                elif "기타" in text_clean:
                    h_key = "music_guitar"
                coord.start_coop_hobby(h_key)
                self.chat_window.add_message("pet", "뽕뽕이와 트리가 사이좋게 협동 취미 활동을 시작해요! 🏕️🏠🎣✨", "partner_coop")
                return
            if any(w in text_clean for w in ["트리 불러", "트리 소환", "뽕뽕이 불러", "뽕뽕이 소환", "친구 불러"]):
                self.chat_bar.set_busy(False)
                partner = coord.get_partner(self)
                if partner is not None and not partner.isVisible():
                    partner.show_pet_from_tray()
                coord.greet_each_other()
                self.chat_window.add_message("pet", "친구를 불러서 함께 인사했어요! 🌟", "partner_summon")
                return

        # 0. Smart 3D Visual Alarm Natural Language Parsing & Management
        if any(w in text_clean for w in ["알람 목록", "알람 관리", "알람 매니저", "알람창", "타이머 목록", "타이머 관리", "알람 보여줘"]):
            self.chat_bar.set_busy(False)
            self.open_alarm_manager()
            return

        alarm_parsed = self.alarm_manager.try_parse_chat_alarm(user_text)
        if alarm_parsed:
            item, confirm_msg = alarm_parsed
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", confirm_msg, "alarm")
            self.trigger_3d_action("Proud", emotion="proud")
            self.speech_bubble.show_message(confirm_msg, duration_ms=5500)
            return

        # 0.1. Ambient Sanctuary · Window Perch · Treasure Dig · Visitors · Focus Commands
        if any(w in text_clean for w in ["채굴", "광석", "곡괭이", "땅 파", "광산", "mining"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "⛏️ 바탕화면 광맥을 찾아 채굴 출동합니다! 희귀 광석을 캐올게요! 💎✨", "mining")
            self.start_roaming_excavation()
            return
        if any(w in text_clean for w in ["보물", "발굴", "유물"]):
            self.chat_bar.set_busy(False)
            self.start_idle_dig(manual=True)
            self.chat_window.add_message("pet", "🔎 반짝이는 유휴 보물을 조용히 발굴해볼게요! ✨", "idle_dig")
            return
        if any(w in text_clean for w in ["창 위", "퍼치", "창문 위", "perch"]):
            self.chat_bar.set_busy(False)
            self.start_window_perch(manual=True)
            self.chat_window.add_message("pet", "🪟 작업 중인 창 테두리 위에 사뿐히 올라가 앉았어요!", "perch")
            return
        if any(w in text_clean for w in ["손님", "방문", "도감", "동물 친구"]):
            self.chat_bar.set_busy(False)
            self.invite_random_visitor()
            self.chat_window.add_message("pet", "🦊 숲속의 동물 친구를 데스크탑 쉼터로 초대했어요!", "visitor")
            return
        if any(w in text_clean for w in ["사이버펑크", "네온", "cyberpunk"]):
            self.chat_bar.set_busy(False)
            self.set_worldview_theme("cyberpunk")
            self.chat_window.add_message("pet", "⚡ 네온 사이버펑크 넷러너 세계관으로 전환 완료!", "worldview")
            return
        if any(w in text_clean for w in ["우주 개척", "우주 기지", "scifi", "sci-fi"]):
            self.chat_bar.set_busy(False)
            self.set_worldview_theme("scifi")
            self.chat_window.add_message("pet", "🚀 성간 우주 개척단 세계관으로 전환 완료!", "worldview")
            return
        if any(w in text_clean for w in ["힐링 아일랜드", "코지", "cozy", "동물의 숲"]):
            self.chat_bar.set_busy(False)
            self.set_worldview_theme("cozy")
            self.chat_window.add_message("pet", "🏝️ 코지 힐링 아일랜드 세계관으로 전환 완료!", "worldview")
            return
        if any(w in text_clean for w in ["판타지 왕국", "판타지 세계", "fantasy"]):
            self.chat_bar.set_busy(False)
            self.set_worldview_theme("fantasy")
            self.chat_window.add_message("pet", "🏰 판타지 수호단 세계관으로 전환 완료!", "worldview")
            return
        if any(w in text_clean for w in ["젠 모드", "zen mode", "조용히", "절전"]):
            self.chat_bar.set_busy(False)
            new_zen = not getattr(self.rpg_state, "zen_mode", False)
            self.set_zen_mode(new_zen, show_bubble=True)
            self.chat_window.add_message("pet", f"🧘 집중(Zen) 모드를 {'켰어요' if new_zen else '껐어요'}!", "zen_mode")
            return
        if any(w in text_clean for w in ["업무 모드", "집중 모드", "클릭 관통", "방해 금지"]):
            self.chat_bar.set_busy(False)
            new_mode = not self.rpg_state.work_safe_mode
            self.set_work_safe_mode(new_mode, show_bubble=True)
            self.chat_window.add_message("pet", f"💼 업무 집중 클릭 관통 모드를 {'켰어요' if new_mode else '껐어요'}!", "work_safe")
            return
        if any(w in text_clean for w in ["가방", "인벤토리", "아이템", "도감", "모자", "소품", "bag", "inventory"]):
            self.chat_bar.set_busy(False)
            self.show_rpg_bag_hub()
            self.chat_window.add_message(
                "pet",
                "🦊 [방문자 도감 · 힐링 수집함 (Ctrl+I)]를 열어드렸어요! 동물 손님과 희귀 돌·소품을 확인해 보세요! ✨",
                "rpg_bag",
            )
            return
        if any(w in text_clean for w in ["쉼터", "사령부", "월드 허브", "상태창", "꾸미기", "상점"]):
            self.chat_bar.set_busy(False)
            self.show_rpg_hub()
            self.chat_window.add_message("pet", "🌿 [데스크탑 힐링 쉼터 (Ctrl+R)]를 열어드렸어요! 모자·소품·돌탑·마이크로 놀이를 즐겨보세요!", "rpg_hub")
            return

        # 0.2. 30 Spectacular Solo Play Activities Natural Language Parsing
        solo_keyword_map = [
            ("build_house", ["집 지어", "집짓기", "블록", "망치"]),
            ("fishing", ["낚시", "물고기", "월척"]),
            ("hunting", ["사냥", "곤충", "채집", "나비 잡"]),
            ("explorer", ["탐험", "쌍안경", "나침반", "대륙"]),
            ("camping", ["캠핑", "모닥불", "마시멜로", "불멍"]),
            ("drinking", ["건배", "맥주", "술", "음료", "짠해", "치어스"]),
            ("cooking", ["요리", "팬케이크", "뒤집기", "쉐프"]),
            ("gardening", ["정원", "물 줘", "꽃 심", "원예", "농사", "텃밭"]),
            ("music_guitar", ["기타", "우쿨렐레"]),
            ("painting", ["그림", "화가", "이젤", "캔버스"]),
            ("reading", ["책 읽", "독서", "마법서"]),
            ("snowman", ["눈사람", "눈 굴려"]),
            ("wizard", ["마법사", "마법 걸", "주문", "지팡이"]),
            ("astronaut", ["우주", "비행사", "문워크", "무중력"]),
            ("gamer", ["게임", "게이머", "콘솔", "패드"]),
            ("ninja", ["닌자", "은신", "분신"]),
            ("detective", ["탐정", "추리", "돋보기", "수사"]),
            ("barista", ["커피", "바리스타", "드립"]),
            ("fitness", ["헬스", "바벨", "역기", "근육", "운동해"]),
            ("bubbles", ["비눗방울", "방울"]),
            ("skateboard", ["스케이트", "보드", "킥플립"]),
            ("kite", ["연 날려", "연날리기"]),
            ("telescope", ["망원경", "별 관측", "천체"]),
            ("treasure", ["보물", "삽질", "금괴"]),
            ("picnic", ["피크닉", "도넛", "간식"]),
            ("sleeping", ["잠 자", "낮잠", "자자", "잘래", "쿨쿨"]),
            ("timemachine", ["타임머신", "시간 여행", "과거", "미래"]),
            ("surfing", ["서핑", "파도"]),
            ("paper_plane", ["종이비행기", "비행기 접"]),
            ("party_dj", ["디제이", "dj", "클럽", "파티", "비트"]),
        ]
        for solo_key, kws in solo_keyword_map:
            if any(kw in text_clean for kw in kws):
                self.chat_bar.set_busy(False)
                self.play_solo_action(solo_key)
                return

        # 0.5. PC Health & Clean-up Natural Language Parsing
        if any(w in text_clean for w in ["청소", "최적화", "메모리 정리", "쾌적", "pc 정리", "컴퓨터 청소"]):
            self.chat_bar.set_busy(False)
            res = self.run_pc_cleanup(show_bubble=True)
            self.chat_window.add_message("pet", "컴퓨터 환경을 쾌적하게 청소 및 최적화 완료했어요! 🧹✨", "cleanup")
            return

        # Outlook Natural Language Intent Detection
        mail_keywords = ["메일", "아웃룩", "outlook", "mail", "email", "편지", "받은편지함"]
        if any(kw in text_clean for kw in mail_keywords):
            self.trigger_3d_action("Curious", emotion="curious")
            items = self.outlook_service.cached_items
            unread_cnt = sum(1 for it in items if it.is_unread)
            urgent_cnt = sum(1 for it in items if it.urgency_level == "urgent")
            reply_msg = (
                f"네! 📬 Outlook 메일함을 확인했어요.\n"
                f"총 {len(items)}건 중 안 읽은 메일 {unread_cnt}건(긴급 {urgent_cnt}건)이 있어요!\n"
                f"AI 요약 허브 창을 열어드릴게요. ✨"
            )
            self.speech_bubble.show_message(reply_msg, duration_ms=6500)
            self.chat_window.add_message("pet", reply_msg, "outlook")
            self.show_outlook_hud()
            self.chat_bar.set_busy(False)
            return

        # Natural Language Active Action Commands (Spider-Man, Peek, Heist 2.0, Doodle, Superman, Evasion, Roam)
        if any(w in text_clean for w in ["술래잡기", "도망쳐", "도망가", "잡아봐", "도망", "회피", "evasion"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "술래잡기 시작! 3초 안에 도망간다~ 잡아봐라! 🏃‍♂️💨", "evasion")
            self.start_mouse_evasion(mode="velocity", manual=True)
            return
        elif any(w in text_clean for w in ["산책", "모험", "돌아다녀", "roam", "rpg"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "바탕화면 전방위 모험을 떠납니다! 🗺️✨", "roam")
            self.start_omnidirectional_roam(mode="walk", manual=True)
            return
        elif any(w in text_clean for w in ["스파이더", "거미줄", "스윙", "spider"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "쓩~! 🕸️ 스파이더 뽕뽕이 출동! 벽을 타고 비행합니다!", "spider")
            self.start_spider_swing()
            return
        elif any(w in text_clean for w in ["숨바꼭질", "숨어", "빼꼼", "까꿍", "hide"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "나 찾아봐라~ 3초 센다! 1, 2, 3... 쏙! 🙈", "hide")
            self.start_hide_and_seek()
            return
        elif any(w in text_clean for w in ["폴더 훔쳐", "폴더 들고", "폴더 숨겨", "폴더 도망", "folder"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "헤헤! 바탕화면 폴더 하나 살짝 들고 도망간다~! 📁💨 잡아봐라!", "folder_heist")
            self.start_folder_heist_prank(manual=True)
            return
        elif any(w in text_clean for w in ["마우스 훔쳐", "마우스 뺏어", "커서 훔쳐", "커서 뺏어", "마우스 가져가"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "쓩~! 🚀 마우스 커서 낚아채서 날아간다~!! 🖱️💨", "cursor_steal")
            self.start_cursor_steal_prank(manual=True)
            return
        elif any(w in text_clean for w in ["솜사탕", "별쿠키", "쿠키", "케이크", "치킨", "피자", "버블티", "에스프레소", "먹이", "음식 줘", "간식 줘", "간식 먹"]):
            self.chat_bar.set_busy(False)
            picked_snack = None
            if "솜사탕" in text_clean:
                picked_snack = "cotton_candy"
            elif "쿠키" in text_clean:
                picked_snack = "star_cookie"
            elif "케이크" in text_clean:
                picked_snack = "strawberry_cake"
            elif "치킨" in text_clean:
                picked_snack = "chicken_bento"
            elif "피자" in text_clean:
                picked_snack = "cheese_pizza"
            elif "버블티" in text_clean:
                picked_snack = "bubble_tea"
            elif "에스프레소" in text_clean or "아아" in text_clean:
                picked_snack = "espresso"
            self.feed_snack(picked_snack, drop_on_desktop=True)
            self.chat_window.add_message("pet", "우와!! 맛있는 간식이다~! 달려가서 냠냠할게요! 🍓🍬", "snack")
            return
        elif any(w in text_clean for w in ["창 훔쳐", "창 들고", "화면 훔쳐", "화면 조각", "heist"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "헤헤! 바탕화면 한 조각 접수 완료! 잡아봐라~!! 🪟💨", "heist")
            self.start_screen_content_heist()
            return
        elif any(w in text_clean for w in ["불꽃", "불꽃놀이", "불꽃 축제", "불꽃축제", "낙서", "그림", "하트", "별", "doodle", "fireworks"]):
            self.chat_bar.set_busy(False)
            shape = "heart" if "하트" in text_clean else ("star" if "별" in text_clean else "fireworks")
            shape_kr = {"heart": "하트 💖", "star": "별 🌟", "fireworks": "불꽃 축제 🎆"}.get(shape, shape)
            self.chat_window.add_message("pet", f"바탕화면에 화려한 마법 [{shape_kr}] 펼치는 중... 🎆✨", "doodle")
            self.start_magic_doodle(shape)
            return
        elif any(w in text_clean for w in ["슈퍼맨", "하늘", "날아", "비행", "fly", "rocket"]):
            self.chat_bar.set_busy(False)
            self.chat_window.add_message("pet", "슈퍼맨 뽕뽕이 출동! 🚀 성층권으로 비행합니다!", "superman")
            self.start_superman_fly()
            return

        self._state = PetState.INTERACTING
        self.trigger_3d_action("Curious")

        self._last_smart_user_text = user_text
        self._conversation.append({"role": "user", "content": user_text})
        if len(self._conversation) > 13:
            self._conversation = [self._conversation[0]] + self._conversation[-12:]

        self.chat_bar.set_busy(True)
        self.speech_bubble.show_message("생각 반짝이는 중... ✨", duration_ms=0)

        worker = LLMWorker(self._conversation, self._llm_config, self)
        worker.response_ready.connect(self._on_llm_response)
        worker.error_occurred.connect(self._on_llm_error)
        worker.finished.connect(self._on_worker_finished)
        self._active_worker = worker
        worker.start()

    def _on_llm_response(self, reply: str, action: str, emotion: str = "") -> None:
        assistant_json: dict[str, str] = {"reply": reply, "action": action}
        if emotion:
            assistant_json["emotion"] = emotion
        self._conversation.append(
            {"role": "assistant", "content": json.dumps(assistant_json, ensure_ascii=False)}
        )
        self.chat_window.add_message("pet", reply, action)
        display_ms = self.speech_bubble.show_message(reply)
        loop_ms = min(display_ms, 6500) if action in {"Talk", "Dance", "Sit"} else 0
        self.trigger_3d_action(
            action,
            duration_ms=loop_ms,
            emotion=emotion or None,
            speech_ms=display_ms,
        )

    def _on_llm_error(self, err_detail: str) -> None:
        if len(self._conversation) > 1 and self._conversation[-1]["role"] == "user":
            self._conversation.pop()

        if sys.stderr is not None:
            sys.stderr.write(f"[LLMWorker] Fallback to smart local dialogue: {err_detail}\n")
        pkg = self.dialogue_engine.generate_smart_chat_reply(self, getattr(self, "_last_smart_user_text", ""))
        reply = str(pkg["text"])
        action = str(pkg["action"])
        emotion = str(pkg["emotion"])
        replies = list(pkg["replies"])
        self._conversation.append(
            {"role": "assistant", "content": json.dumps({"reply": reply, "action": action, "emotion": emotion}, ensure_ascii=False)}
        )
        self.chat_window.add_message("pet", reply, action)
        disp_ms = self.speech_bubble.show_message(reply, duration_ms=7500, replies=replies)
        self.trigger_3d_action(action, emotion=emotion, speech_ms=min(disp_ms, 4200))

    def _on_worker_finished(self) -> None:
        self.chat_bar.set_busy(False)
        if self.chat_bar.isVisible():
            self.chat_bar.focus_input()
        self._state = PetState.IDLE
        self._active_worker = None
        self._schedule_next_decision(2400, 4200)

    def closeEvent(self, event) -> None:
        self._roam_tick_timer.stop()
        self._decision_timer.stop()
        self._single_click_timer.stop()
        self._cursor_timer.stop()
        for tn in ("_startup_fallback_timer", "_farm_sync_timer", "_hit_timer", "_pc_clean_timer", "_solo_complete_timer"):
            tm = getattr(self, tn, None)
            if tm is not None:
                tm.stop()
        if hasattr(self, "rpg_state"):
            self.rpg_state.save()
        if hasattr(self, "rpg_hub"):
            self.rpg_hub.close()
        if hasattr(self, "radial_menu"):
            self.radial_menu.close_all()
        if hasattr(self, "speech_bubble"):
            self.speech_bubble.close()
        if hasattr(self, "desktop_snack_widget"):
            self.desktop_snack_widget.hide_snack()
            self.desktop_snack_widget.close()
        if hasattr(self, "_heist_restore_timer"):
            self._heist_restore_timer.stop()
        if hasattr(self, "_heist_max_timeout_timer"):
            self._heist_max_timeout_timer.stop()
        self._cancel_icon_climb_timers()
        if getattr(self, "_screen_hole_overlay", None) is not None:
            try:
                self._screen_hole_overlay.close()
            except Exception:
                pass
            self._screen_hole_overlay = None
        if getattr(self, "_spider_overlay", None) is not None:
            try:
                self._spider_overlay.close()
            except Exception:
                pass
            self._spider_overlay = None
        if hasattr(self, "chat_window"):
            self.chat_window.close()
        if hasattr(self, "outlook_hud"):
            self.outlook_hud.close()
        if self.tray_icon is not None:
            self.tray_icon.hide()
        if self._active_worker is not None and self._active_worker.isRunning():
            self._active_worker.wait(1500)
        if hasattr(self, "web_view") and hasattr(self, "_web_page") and self._web_page is not None:
            try:
                self.web_view.setPage(None)
                self._web_page.deleteLater()
                self._web_page = None
            except Exception:
                pass
        super().closeEvent(event)


def _handle_unhandled_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    import traceback
    err_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    try:
        log_path = DATA_DIR / "crash_error.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Unhandled Exception:\n")
            f.write(err_msg)
    except Exception:
        pass
    if sys.stderr is not None:
        try:
            print("Unhandled Exception:", err_msg, file=sys.stderr)
        except Exception:
            pass
    sys.__excepthook__(exc_type, exc_value, exc_traceback)


sys.excepthook = _handle_unhandled_exception


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Ppong-ppong-i & Tree Desktop Minipet")
    app.setQuitOnLastWindowClosed(False)
    loaded_family = load_app_fonts(BUNDLE_DIR)
    app.setFont(QFont(loaded_family, 10))

    asset_server = LocalAssetServer(APP_DIR)
    asset_server.start()

    shared_rpg = RPGWorldState(DATA_DIR)
    shared_chat = FloatingChatWindow(data_dir=DATA_DIR)
    ppong_window = DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_rpg, chat_window=shared_chat)
    tree_window = DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_rpg, chat_window=shared_chat)
    shared_chat.set_owner_pet(ppong_window)
    coordinator = MultiPetCoordinator(ppong_window, tree_window, app)
    typing_tracker = GlobalTypingTracker(shared_rpg, [ppong_window, tree_window])
    typing_tracker.activity_flushed.connect(coordinator.ambient_bridge.on_activity_flushed)
    typing_tracker.ghost_hotkey_pressed.connect(coordinator.toggle_ghost_mode)
    typing_tracker.session_lock_changed.connect(coordinator.perch_controller.set_session_locked)
    typing_tracker.register_ghost_hotkey(ppong_window._prefs.ghost_mode_hotkey)
    coordinator.perch_controller.set_typing_tracker(typing_tracker)
    coordinator.attach_v25_runtime(typing_tracker)

    if os.environ.get("MINIPET_SKIP_STARTUP_REG") != "1":
        set_windows_startup_enabled(bool(ppong_window._prefs.auto_start_windows))

    ppong_window.show()
    tree_window.show()

    def _cleanup() -> None:
        typing_tracker.stop()
        coordinator.stop()
        if hasattr(coordinator, "cairn_manager"):
            coordinator.cairn_manager.cleanup()
        if hasattr(coordinator, "_sports_ball_widget"):
            coordinator._sports_ball_widget.hide_ball()
            coordinator._sports_ball_widget.close()
        try:
            shared_chat.cleanup()
        except Exception:
            pass
        for w in (ppong_window, tree_window):
            try:
                w.close()
            except Exception:
                pass
            if w.tray_icon is not None:
                w.tray_icon.hide()
        asset_server.stop()

    app.aboutToQuit.connect(_cleanup)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

