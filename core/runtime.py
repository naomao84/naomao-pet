"""Runtime path resolution, font loading, Windows startup registration, and local HTTP asset server."""

from __future__ import annotations

import mimetypes
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

try:
    import winreg
except ImportError:
    winreg = None

from PyQt6.QtGui import QFontDatabase

# Ensure standard 3D asset & font MIME types are registered on Windows
mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("model/gltf+json", ".gltf")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("font/otf", ".otf")
mimetypes.add_type("application/wasm", ".wasm")

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BUNDLE_DIR = Path(sys._MEIPASS).resolve()
    DATA_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent.parent
    DATA_DIR = BUNDLE_DIR

APP_DIR = BUNDLE_DIR
CONFIG_FILE_PATH = DATA_DIR / "pet_config.json"

APP_FONT_FAMILY = "Pretendard"
GAME_DISPLAY_FONT_FAMILY = "Jua"

_STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_REG_VALUE_NAME = "Minipet3D"


def load_app_fonts(bundle_dir: Path) -> str:
    """Loads bundled Pretendard & 3D Game (Jua / Black Han Sans) fonts into QFontDatabase."""
    global APP_FONT_FAMILY, GAME_DISPLAY_FONT_FAMILY
    font_dir = bundle_dir / "assets" / "fonts"
    loaded_pretendard = False
    loaded_jua = False
    for fname in (
        "Jua-Regular.ttf",
        "BlackHanSans-Regular.ttf",
        "Pretendard-Regular.ttf",
        "Pretendard-Medium.ttf",
        "Pretendard-SemiBold.ttf",
        "Pretendard-Bold.ttf",
        "Pretendard-ExtraBold.ttf",
    ):
        fpath = font_dir / fname
        if fpath.exists():
            try:
                fid = QFontDatabase.addApplicationFont(str(fpath))
                if fid != -1:
                    fams = QFontDatabase.applicationFontFamilies(fid)
                    if "Pretendard" in fams:
                        loaded_pretendard = True
                    if "Jua" in fams:
                        loaded_jua = True
            except Exception:
                pass
    APP_FONT_FAMILY = "Pretendard" if loaded_pretendard else "Malgun Gothic"
    GAME_DISPLAY_FONT_FAMILY = "Jua" if loaded_jua else APP_FONT_FAMILY
    return APP_FONT_FAMILY


def get_windows_startup_command() -> str:
    """Returns the command line registered under HKCU Run for automatic Windows login launch."""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    py_exe = Path(sys.executable).resolve()
    pyw = py_exe.with_name("pythonw.exe")
    exe_str = str(pyw if pyw.exists() else py_exe)
    script_path = (BUNDLE_DIR / "main.py").resolve()
    return f'"{exe_str}" "{script_path}"'


def is_windows_startup_enabled() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, _STARTUP_REG_VALUE_NAME)
            return bool(str(val or "").strip())
    except FileNotFoundError:
        return False
    except Exception:
        return False


def set_windows_startup_enabled(enabled: bool) -> bool:
    """Registers or unregisters Minipet3D in HKCU Windows CurrentVersion Run (current user, no UAC)."""
    if winreg is None:
        return False
    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            _STARTUP_REG_PATH,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(key, _STARTUP_REG_VALUE_NAME, 0, winreg.REG_SZ, get_windows_startup_command())
            else:
                try:
                    winreg.DeleteValue(key, _STARTUP_REG_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception as e:
        sys.stderr.write(f"[StartupReg] Failed to update startup entry: {e}\n")
        return False


class _QuietAssetHandler(SimpleHTTPRequestHandler):
    """Serves allowlisted static web assets over 127.0.0.1 with strict path & CORS guards."""

    _ALLOW_EXACT = {
        "/",
        "/index.html",
        "/cairn_3d.html",
        "/alarm_3d.html",
        "/camp_props_manager.js",
        "/diorama_manager.js",
        "/cairn_3d_manager.js",
        "/solo_play.js",
    }
    _ALLOW_PREFIXES = ("/vendor/", "/assets/")

    def _is_allowed_path(self) -> bool:
        req_path = (getattr(self, "path", "") or "").split("?", 1)[0]
        if ".." in req_path or "\\" in req_path:
            return False
        low = req_path.lower()
        if low in self._ALLOW_EXACT:
            return True
        if any(low.startswith(p) for p in self._ALLOW_PREFIXES):
            return not low.endswith("/")
        return False

    def do_GET(self) -> None:  # noqa: N802
        if not self._is_allowed_path():
            self.send_error(403, "Forbidden")
            return
        super().do_GET()

    def do_HEAD(self) -> None:  # noqa: N802
        if not self._is_allowed_path():
            self.send_error(403, "Forbidden")
            return
        super().do_HEAD()

    def end_headers(self) -> None:
        req_path = (getattr(self, "path", "") or "").split("?", 1)[0].lower()
        if req_path.startswith("/vendor/") or req_path.startswith("/assets/"):
            self.send_header("Cache-Control", "public, max-age=86400")
        else:
            self.send_header("Cache-Control", "no-store, must-revalidate")
        port = getattr(getattr(self, "server", None), "server_address", (None, 0))[1]
        origin = f"http://127.0.0.1:{port}" if port else "http://127.0.0.1"
        self.send_header("Access-Control-Allow-Origin", origin)
        super().end_headers()

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


class _ExclusiveThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = False


class LocalAssetServer:
    """Loopback HTTP server using deterministic origin ports for IndexedDB mesh cache persistence."""

    PREFERRED_PORTS = range(18765, 18776)

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        handler = partial(_QuietAssetHandler, directory=str(root_dir))
        httpd: Optional[ThreadingHTTPServer] = None
        for cand_port in self.PREFERRED_PORTS:
            try:
                httpd = _ExclusiveThreadingHTTPServer(("127.0.0.1", cand_port), handler)
                break
            except OSError:
                continue
        if httpd is None:
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._httpd = httpd
        self._httpd.daemon_threads = True
        self.port: int = self._httpd.server_address[1]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="PpongAssetServer",
            daemon=True,
        )

    @property
    def index_url(self) -> str:
        return self.get_index_url("ppong")

    def get_index_url(self, char_id: str = "ppong") -> str:
        cid = (char_id or "ppong").strip().lower()
        has_glb = cid == "ppong" and any(
            (self.root_dir / rel).exists()
            for rel in ("ppong.glb", "assets/ppong.glb", "models/ppong.glb")
        )
        params = [f"char={cid}"]
        if has_glb:
            params.append("glb=1")
        return f"http://127.0.0.1:{self.port}/index.html?{'&'.join(params)}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        try:
            self._httpd.shutdown()
            self._httpd.server_close()
        except Exception:
            pass
