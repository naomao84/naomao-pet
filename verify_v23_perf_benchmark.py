"""Reproducible Resource & Performance Benchmark for Minipet (v23).

Measures real runtime CPU %, RSS/Commit memory (Python + all QtWebEngineProcess children),
WebGL actual rendered FPS, Chromium rAF wakeup Hz, canvas fill pixels, WebGL context flags,
Cairn/CampProps rebuild latency, and Python timer wakeup Hz across:
  1. Active state (locomotion / diorama / cairn burst)
  2. Idle / Ambient state (calm desktop standby)
  3. Ghost Mode (Alt+Shift+H)
  4. Fullscreen-Hidden / All-Suspended state

Uses pure Win32 ctypes (zero external dependencies) and cleans up all QtWebEngine child
processes cleanly on exit.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWidgets import QApplication

# Configure isolated benchmark profile BEFORE creating QtWebEngineProfile
_TMP_BASE = Path(tempfile.mkdtemp(prefix="minipet_v23_perf_"))
os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ["MINIPET_DISABLE_LIVE_OUTLOOK_COM"] = "1"
os.environ["MINIPET_WEB_PROFILE_DIR"] = str(_TMP_BASE / "chromium")

import main as app_main
from core.state import AmbientCompanionState

# ---------------------------------------------------------------------------
# Pure Win32 ctypes Process Tree Resource Sampler (Python + QtWebEngine)
# ---------------------------------------------------------------------------
TH32CS_SNAPPROCESS = 0x00000002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_VM_READ = 0x0010


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class _FILETIME(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", wintypes.DWORD),
        ("dwHighDateTime", wintypes.DWORD),
    ]


class _PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


_k32 = ctypes.windll.kernel32
_psapi = ctypes.windll.psapi

_k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
_k32.Process32FirstW.restype = wintypes.BOOL
_k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
_k32.Process32NextW.restype = wintypes.BOOL
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.CloseHandle.restype = wintypes.BOOL
_k32.GetProcessTimes.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(_FILETIME),
    ctypes.POINTER(_FILETIME),
    ctypes.POINTER(_FILETIME),
    ctypes.POINTER(_FILETIME),
]
_k32.GetProcessTimes.restype = wintypes.BOOL
_psapi.GetProcessMemoryInfo.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(_PROCESS_MEMORY_COUNTERS_EX),
    wintypes.DWORD,
]
_psapi.GetProcessMemoryInfo.restype = wintypes.BOOL


def _filetime_to_sec(ft: _FILETIME) -> float:
    return ((ft.dwHighDateTime << 32) | ft.dwLowDateTime) * 1e-7


def _collect_process_tree(root_pid: int) -> dict[int, str]:
    """Returns {pid: exe_name} for root_pid and all descendant processes."""
    snap = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == wintypes.HANDLE(-1).value:
        return {root_pid: "python.exe"}
    parent_map: dict[int, list[tuple[int, str]]] = {}
    exe_map: dict[int, str] = {}
    try:
        pe = _PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok = _k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            pid = int(pe.th32ProcessID)
            ppid = int(pe.th32ParentProcessID)
            name = str(pe.szExeFile)
            exe_map[pid] = name
            parent_map.setdefault(ppid, []).append((pid, name))
            ok = _k32.Process32NextW(snap, ctypes.byref(pe))
    finally:
        _k32.CloseHandle(snap)

    result: dict[int, str] = {root_pid: exe_map.get(root_pid, "python.exe")}
    queue = [root_pid]
    while queue:
        cur = queue.pop(0)
        for child_pid, child_name in parent_map.get(cur, ()):
            if child_pid not in result:
                result[child_pid] = child_name
                queue.append(child_pid)
    return result


def _sample_proc_metrics(root_pid: int) -> dict:
    tree = _collect_process_tree(root_pid)
    cpu_by_pid: dict[int, float] = {}
    py_rss = 0
    py_priv = 0
    web_rss = 0
    web_priv = 0
    web_count = 0

    for pid, name in tree.items():
        h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, False, pid)
        if not h:
            h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            continue
        try:
            ct, et, kt, ut = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
            if _k32.GetProcessTimes(h, ctypes.byref(ct), ctypes.byref(et), ctypes.byref(kt), ctypes.byref(ut)):
                cpu_by_pid[pid] = _filetime_to_sec(kt) + _filetime_to_sec(ut)
            pmc = _PROCESS_MEMORY_COUNTERS_EX()
            pmc.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS_EX)
            if _psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                if pid == root_pid:
                    py_rss += pmc.WorkingSetSize
                    py_priv += pmc.PrivateUsage
                else:
                    web_rss += pmc.WorkingSetSize
                    web_priv += pmc.PrivateUsage
                    if "qtwebengine" in name.lower():
                        web_count += 1
        finally:
            _k32.CloseHandle(h)

    return {
        "ts": time.perf_counter(),
        "cpu_by_pid": cpu_by_pid,
        "py_rss_mb": py_rss / (1024 * 1024),
        "py_priv_mb": py_priv / (1024 * 1024),
        "web_rss_mb": web_rss / (1024 * 1024),
        "web_priv_mb": web_priv / (1024 * 1024),
        "total_rss_mb": (py_rss + web_rss) / (1024 * 1024),
        "total_priv_mb": (py_priv + web_priv) / (1024 * 1024),
        "web_proc_count": web_count,
        "total_proc_count": len(tree),
    }


def _compute_cpu_pct(s0: dict, s1: dict) -> tuple[float, float, float]:
    """Returns (total_norm_pct, py_norm_pct, web_norm_pct) normalized to machine logical CPUs."""
    wall = max(0.001, s1["ts"] - s0["ts"])
    ncpu = max(1, os.cpu_count() or 1)
    root_pid = os.getpid()
    py_dt = max(0.0, s1["cpu_by_pid"].get(root_pid, 0.0) - s0["cpu_by_pid"].get(root_pid, 0.0))
    web_dt = 0.0
    for pid, t1 in s1["cpu_by_pid"].items():
        if pid == root_pid:
            continue
        t0 = s0["cpu_by_pid"].get(pid)
        if t0 is not None:
            web_dt += max(0.0, t1 - t0)
    py_pct = (py_dt / wall / ncpu) * 100.0
    web_pct = (web_dt / wall / ncpu) * 100.0
    return (py_pct + web_pct, py_pct, web_pct)


def _pump(ms: int) -> None:
    app = QApplication.instance()
    deadline = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < deadline:
        app.processEvents()
        time.sleep(0.010)


def _eval_js(page, js_expr: str, timeout_ms: int = 4500):
    if page is None:
        return None
    box = {"done": False, "val": None}
    loop = QEventLoop()

    def _cb(res) -> None:
        box["val"] = res
        box["done"] = True
        loop.quit()

    QTimer.singleShot(timeout_ms, loop.quit)
    page.runJavaScript(js_expr, _cb)
    if not box["done"]:
        loop.exec()
    return box["val"]


_INSTALL_RAF_HOOK_JS = """
(() => {
  if (!window.__benchRafHooked) {
    const origRaf = window.requestAnimationFrame.bind(window);
    window.__benchRafCalls = 0;
    window.requestAnimationFrame = (cb) => {
      window.__benchRafCalls += 1;
      return origRaf(cb);
    };
    window.__benchRafHooked = true;
  }
  const c = document.querySelector('canvas');
  let ctxAttrs = null;
  try {
    const gl = c ? (c.getContext('webgl2') || c.getContext('webgl')) : null;
    ctxAttrs = gl ? gl.getContextAttributes() : null;
  } catch (_e) {}
  return {
    hooked: true,
    dpr: window.devicePixelRatio || 1,
    canvasW: c ? c.width : 0,
    canvasH: c ? c.height : 0,
    clientW: c ? c.clientWidth : 0,
    clientH: c ? c.clientHeight : 0,
    preserveDrawingBuffer: ctxAttrs ? Boolean(ctxAttrs.preserveDrawingBuffer) : null,
    stencil: ctxAttrs ? Boolean(ctxAttrs.stencil) : null,
    antialias: ctxAttrs ? Boolean(ctxAttrs.antialias) : null,
  };
})();
"""

_READ_PAGE_SNAP_JS = """
(() => {
  const perf = typeof window.getPerformanceDiagnostics === 'function' ? window.getPerformanceDiagnostics() : null;
  const cairn = typeof window.getCairnDiagnostics === 'function' ? window.getCairnDiagnostics() : null;
  const diag = perf || cairn || {};
  const heapMb = (performance && performance.memory)
    ? Number((performance.memory.usedJSHeapSize / (1024 * 1024)).toFixed(2))
    : null;
  return {
    rafCalls: Number(window.__benchRafCalls || 0),
    renderedFrames: Number(diag.renderedFrames || 0),
    targetFps: Number(diag.targetFps ?? -1),
    powerTier: diag.powerTier || (diag.renderSuspended ? 'suspended' : 'cairn'),
    renderSuspended: Boolean(diag.renderSuspended),
    rafRunning: diag.rafRunning ?? null,
    heapMb,
  };
})();
"""


def _measure_window(
    name: str,
    duration_sec: float,
    ppong,
    tree,
    cairn_page,
    py_counters: dict[str, int],
) -> dict:
    root_pid = os.getpid()
    for k in py_counters:
        py_counters[k] = 0

    p0 = _eval_js(ppong.web_view.page(), _READ_PAGE_SNAP_JS) or {}
    t0 = _eval_js(tree.web_view.page(), _READ_PAGE_SNAP_JS) or {}
    c0 = _eval_js(cairn_page, _READ_PAGE_SNAP_JS) or {}
    m0 = _sample_proc_metrics(root_pid)
    t_start = time.perf_counter()

    _pump(int(duration_sec * 1000))

    elapsed = max(0.001, time.perf_counter() - t_start)
    m1 = _sample_proc_metrics(root_pid)
    p1 = _eval_js(ppong.web_view.page(), _READ_PAGE_SNAP_JS) or {}
    t1 = _eval_js(tree.web_view.page(), _READ_PAGE_SNAP_JS) or {}
    c1 = _eval_js(cairn_page, _READ_PAGE_SNAP_JS) or {}

    tot_cpu, py_cpu, web_cpu = _compute_cpu_pct(m0, m1)

    def _rates(a: dict, b: dict) -> dict:
        return {
            "rendered_fps": round(max(0, b.get("renderedFrames", 0) - a.get("renderedFrames", 0)) / elapsed, 1),
            "raf_hz": round(max(0, b.get("rafCalls", 0) - a.get("rafCalls", 0)) / elapsed, 1),
            "target_fps": b.get("targetFps", -1),
            "power_tier": b.get("powerTier"),
            "suspended": b.get("renderSuspended"),
            "raf_running": b.get("rafRunning"),
            "heap_mb": b.get("heapMb"),
        }

    py_hz = {k: round(v / elapsed, 1) for k, v in py_counters.items()}
    py_hz["total_hz"] = round(sum(py_counters.values()) / elapsed, 1)

    return {
        "state": name,
        "duration_sec": round(elapsed, 2),
        "cpu_total_pct": round(tot_cpu, 2),
        "cpu_py_pct": round(py_cpu, 2),
        "cpu_web_pct": round(web_cpu, 2),
        "rss_total_mb": round(m1["total_rss_mb"], 1),
        "rss_py_mb": round(m1["py_rss_mb"], 1),
        "rss_web_mb": round(m1["web_rss_mb"], 1),
        "private_total_mb": round(m1["total_priv_mb"], 1),
        "web_proc_count": m1["web_proc_count"],
        "ppong": _rates(p0, p1),
        "tree": _rates(t0, t1),
        "cairn": _rates(c0, c1),
        "py_wakeups": py_hz,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-assert", action="store_true", help="Skip post-optimization regression gates")
    parser.add_argument("--window-sec", type=float, default=2.0, help="Measurement window duration per state")
    args = parser.parse_args()

    app = QApplication(sys.argv)
    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()

    shared_state = AmbientCompanionState(_TMP_BASE)
    shared_chat = app_main.FloatingChatWindow(data_dir=_TMP_BASE)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_state, chat_window=shared_chat)
    ppong._prefs.save = lambda *_a, **_kw: None
    tree._prefs.save = lambda *_a, **_kw: None
    ppong._prefs.zen_mode = False
    tree._prefs.zen_mode = False

    js_errors: list[str] = []

    def _attach_console_spy(page, tag: str) -> None:
        if page is None:
            return
        orig = page.javaScriptConsoleMessage

        def _cap(level, message: str, line_id: int, source_id: str) -> None:
            if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
                js_errors.append(f"[{tag}] {source_id}:{line_id}: {message}")
            orig(level, message, line_id, source_id)

        page.javaScriptConsoleMessage = _cap

    _attach_console_spy(ppong._web_page, "ppong")
    _attach_console_spy(tree._web_page, "tree")

    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    cairn_w = coord.cairn_manager.widget
    if cairn_w is not None and getattr(cairn_w, "_web_page", None) is not None:
        _attach_console_spy(cairn_w._web_page, "cairn")

    # Hook Python timer wakeup counters non-invasively
    py_counters = {
        "master_tick_hz": 0,
        "hit_timer_hz": 0,
        "cursor_timer_hz": 0,
    }
    orig_master = coord._on_master_frame_tick

    def _wrap_master():
        py_counters["master_tick_hz"] += 1
        return orig_master()

    coord._on_master_frame_tick = _wrap_master

    for w in (ppong, tree):
        orig_hit = w._sync_dynamic_click_through_and_opacity
        orig_cur = w._sync_global_cursor_to_3d

        def _make_hit(fn):
            def _wrapped():
                py_counters["hit_timer_hz"] += 1
                return fn()
            return _wrapped

        def _make_cur(fn):
            def _wrapped():
                py_counters["cursor_timer_hz"] += 1
                return fn()
            return _wrapped

        w._sync_dynamic_click_through_and_opacity = _make_hit(orig_hit)
        w._sync_global_cursor_to_3d = _make_cur(orig_cur)
        # Reconnect signals to wrapped methods
        try:
            w._hit_timer.timeout.disconnect()
            w._hit_timer.timeout.connect(w._sync_dynamic_click_through_and_opacity)
            w._cursor_timer.timeout.disconnect()
            w._cursor_timer.timeout.connect(w._sync_global_cursor_to_3d)
        except Exception:
            pass

    try:
        coord._collision_timer.timeout.disconnect()
        coord._collision_timer.timeout.connect(coord._on_master_frame_tick)
    except Exception:
        pass

    ppong.show()
    tree.show()
    if cairn_w is not None:
        cairn_w.show()

    passed = False
    report: dict = {}
    try:
        wait_start = time.perf_counter()
        cairn_ready = False
        while (time.perf_counter() - wait_start) < 60.0:
            app.processEvents()
            if ppong._character_ready and tree._character_ready:
                if cairn_w is None or getattr(cairn_w, "_web_page", None) is None:
                    cairn_ready = True
                    break
                if _eval_js(cairn_w._web_page, "Boolean(window.__CAIRN_READY__)", timeout_ms=3000):
                    cairn_ready = True
                    break
            time.sleep(0.03)

        assert ppong._character_ready and tree._character_ready, "Pet WebGL stages did not become ready"
        assert cairn_ready, "Cairn 3D stage did not become ready"
        _pump(500)

        cairn_page = getattr(cairn_w, "_web_page", None)
        ctx_ppong = _eval_js(ppong.web_view.page(), _INSTALL_RAF_HOOK_JS)
        ctx_tree = _eval_js(tree.web_view.page(), _INSTALL_RAF_HOOK_JS)
        ctx_cairn = _eval_js(cairn_page, _INSTALL_RAF_HOOK_JS)

        # Prevent autonomous state changes from skewing Idle/Active measurements
        ppong._decision_timer.stop()
        tree._decision_timer.stop()
        coord._social_timer.stop()

        # 1. Active state (micro-toy active + Walk + Cairn feed burst)
        ppong.cancel_all_active_actions()
        tree.cancel_all_active_actions()
        _eval_js(ppong.web_view.page(), "window.setMicroToyActive && window.setMicroToyActive(true); true;")
        _eval_js(tree.web_view.page(), "window.setMicroToyActive && window.setMicroToyActive(true); true;")
        _eval_js(cairn_page, "window.feedAquariumFish && window.feedAquariumFish(); true;")
        _pump(350)
        res_active = _measure_window("active", args.window_sec, ppong, tree, cairn_page, py_counters)

        # 2. Idle / Ambient state
        _eval_js(ppong.web_view.page(), "window.setMicroToyActive && window.setMicroToyActive(false); true;")
        _eval_js(tree.web_view.page(), "window.setMicroToyActive && window.setMicroToyActive(false); true;")
        ppong.cancel_all_active_actions()
        tree.cancel_all_active_actions()
        # Let cairn feed burst expire (3s burst from feedAquariumFish)
        _pump(3200)
        res_idle = _measure_window("idle_ambient", args.window_sec, ppong, tree, cairn_page, py_counters)

        # 3. Ghost Mode (Alt+Shift+H)
        coord.set_ghost_mode(True)
        _pump(400)
        res_ghost = _measure_window("ghost_mode", args.window_sec, ppong, tree, cairn_page, py_counters)
        coord.set_ghost_mode(False)
        _pump(300)

        # 4. Session-Locked / Fullscreen-Hidden (All Suspended, including Cairn hidden + setRenderSuspended(true))
        coord.perch_controller.set_session_locked(True)
        _pump(450)
        res_hidden = _measure_window("fullscreen_hidden", args.window_sec, ppong, tree, cairn_page, py_counters)
        coord.perch_controller.set_session_locked(False)
        _pump(400)

        # 4b. Verify visible Cairn obeys setRenderSuspended(true) with 0 Hz rAF (prevents Ghost/Zen rAF spin)
        _eval_js(cairn_page, "window.setRenderSuspended && window.setRenderSuspended(true); true;")
        _pump(200)
        c_s0 = _eval_js(cairn_page, _READ_PAGE_SNAP_JS) or {}
        _pump(1000)
        c_s1 = _eval_js(cairn_page, _READ_PAGE_SNAP_JS) or {}
        cairn_vis_susp_raf = max(0, c_s1.get("rafCalls", 0) - c_s0.get("rafCalls", 0))
        cairn_vis_susp_fps = max(0, c_s1.get("renderedFrames", 0) - c_s0.get("renderedFrames", 0))
        _eval_js(cairn_page, "window.setRenderSuspended && window.setRenderSuspended(false); true;")
        _pump(200)

        # 5. Cairn rebuild stress (5x setCairnState with 7 layers) & CampProps rebuild stress (5x 8 props)
        cairn_stress = _eval_js(
            cairn_page,
            """(() => {
              const payload = {
                layers: [{},{},{},{},{},{},{}],
                stones_placed: 90,
                target_stones: 90,
                completed_today: true,
                enable_aquarium: true,
                animate_drop: false,
              };
              const t0 = performance.now();
              window.setCairnState(payload);
              const firstMs = performance.now() - t0;
              const t1 = performance.now();
              for (let i = 0; i < 4; i++) {
                window.setCairnState({ ...payload, animate_drop: true });
              }
              const repeatAvgMs = (performance.now() - t1) / 4;
              return { firstMs: Number(firstMs.toFixed(1)), repeatAvgMs: Number(repeatAvgMs.toFixed(1)) };
            })();""",
            timeout_ms=10000,
        )
        props_stress = _eval_js(
            ppong.web_view.page(),
            """(() => {
              const allProps = [
                'potted_plant','warm_teacup','snack_plate','camp_lantern',
                'mini_bonsai','music_box','star_telescope','golden_fountain'
              ];
              const t0 = performance.now();
              window.setCampProps(allProps, 'PONGPONG');
              const firstMs = performance.now() - t0;
              const t1 = performance.now();
              for (let i = 0; i < 4; i++) {
                window.setCampProps(allProps, 'PONGPONG');
              }
              const repeatAvgMs = (performance.now() - t1) / 4;
              return { firstMs: Number(firstMs.toFixed(1)), repeatAvgMs: Number(repeatAvgMs.toFixed(1)) };
            })();""",
            timeout_ms=10000,
        )

        report = {
            "logical_cpus": os.cpu_count() or 1,
            "contexts": {
                "ppong": ctx_ppong,
                "tree": ctx_tree,
                "cairn": ctx_cairn,
            },
            "states": {
                "active": res_active,
                "idle_ambient": res_idle,
                "ghost_mode": res_ghost,
                "fullscreen_hidden": res_hidden,
            },
            "rebuild_latency_ms": {
                "cairn_7stones": cairn_stress,
                "camp_props_8": props_stress,
            },
            "cairn_visible_suspended_1s": {
                "raf_calls": cairn_vis_susp_raf,
                "rendered_frames": cairn_vis_susp_fps,
            },
            "js_errors": js_errors,
        }

        print("=== MINIPET V23 PERFORMANCE BENCHMARK ===")
        for tag, st in report["states"].items():
            print(
                f"[{tag:17s}] CPU={st['cpu_total_pct']:5.2f}% (py={st['cpu_py_pct']:4.2f}%, web={st['cpu_web_pct']:4.2f}%) | "
                f"RSS={st['rss_total_mb']:6.1f}MB (py={st['rss_py_mb']:5.1f}, web={st['rss_web_mb']:5.1f}, procs={st['web_proc_count']}) | "
                f"FPS(p/t/c)={st['ppong']['rendered_fps']}/{st['tree']['rendered_fps']}/{st['cairn']['rendered_fps']} | "
                f"rAF_Hz(p/t/c)={st['ppong']['raf_hz']}/{st['tree']['raf_hz']}/{st['cairn']['raf_hz']} | "
                f"PyWake={st['py_wakeups']['total_hz']}Hz"
            )
        print(
            f"[contexts] ppong={ctx_ppong['canvasW']}x{ctx_ppong['canvasH']} (stencil={ctx_ppong['stencil']}), "
            f"cairn={ctx_cairn['canvasW']}x{ctx_cairn['canvasH']} "
            f"(preserveDB={ctx_cairn['preserveDrawingBuffer']}, stencil={ctx_cairn['stencil']})"
        )
        print(f"[rebuild ] cairn_7stones={cairn_stress} | camp_props_8={props_stress}")
        print(f"PERF_BENCHMARK_JSON:{json.dumps(report, ensure_ascii=False)}")

        assert not js_errors, f"JS console errors detected: {js_errors}"

        if not args.no_assert:
            # Post-optimization quantitative regression gates (JS/HTML owned fixes)
            assert ctx_cairn["preserveDrawingBuffer"] is False, f"cairn preserveDrawingBuffer must be False: {ctx_cairn}"
            assert ctx_cairn["stencil"] is False, f"cairn stencil must be False: {ctx_cairn}"
            assert ctx_ppong["stencil"] is False, f"ppong stencil must be False: {ctx_ppong}"
            assert ctx_ppong["canvasW"] <= 560 and ctx_ppong["canvasH"] <= 710, f"ppong DPR cap not applied: {ctx_ppong}"
            assert ctx_cairn["canvasW"] <= 260 and ctx_cairn["canvasH"] <= 265, f"cairn DPR cap not applied: {ctx_cairn}"
            assert cairn_vis_susp_raf == 0 and cairn_vis_susp_fps == 0, (
                f"Visible cairn leaked rAF/frames while suspended: raf={cairn_vis_susp_raf}, fps={cairn_vis_susp_fps}"
            )
            assert res_hidden["ppong"]["raf_hz"] <= 1.0, f"Hidden ppong rAF leak: {res_hidden['ppong']}"
            assert res_hidden["tree"]["raf_hz"] <= 1.0, f"Hidden tree rAF leak: {res_hidden['tree']}"
            assert res_hidden["cairn"]["raf_hz"] <= 1.0, f"Hidden cairn rAF leak: {res_hidden['cairn']}"
            assert res_hidden["cairn"]["rendered_fps"] <= 1.0, f"Hidden cairn still rendering: {res_hidden['cairn']}"
            assert res_idle["ppong"]["raf_hz"] <= 22.0, f"Idle ppong rAF still spinning high: {res_idle['ppong']}"
            assert res_idle["tree"]["raf_hz"] <= 22.0, f"Idle tree rAF still spinning high: {res_idle['tree']}"
            assert res_idle["cairn"]["raf_hz"] <= 16.0, f"Idle cairn rAF still spinning high: {res_idle['cairn']}"
            assert 15 <= int(res_idle["ppong"]["target_fps"]) <= 20, f"Idle ppong targetFps contract broken: {res_idle['ppong']}"
            assert res_active["ppong"]["target_fps"] == 60, f"Active ppong targetFps contract broken: {res_active['ppong']}"
            assert res_ghost["ppong"]["raf_hz"] <= 1.0, f"Ghost ppong rAF leak: {res_ghost['ppong']}"
            assert res_ghost["cairn"]["raf_hz"] <= 1.0 and res_ghost["cairn"]["rendered_fps"] <= 1.0, (
                f"Ghost cairn not suspended (S-P1): {res_ghost['cairn']}"
            )
            assert res_ghost["py_wakeups"]["total_hz"] <= 20.0, f"Ghost Python wakeups still high (S-P2/S-P4): {res_ghost['py_wakeups']}"
            assert res_hidden["py_wakeups"]["total_hz"] <= 20.0, f"Hidden Python wakeups still high (S-P2/S-P4): {res_hidden['py_wakeups']}"
            assert res_idle["py_wakeups"]["master_tick_hz"] <= 25.0, f"Idle VSync master tick not decimated (S-P2): {res_idle['py_wakeups']}"
            assert res_idle["web_proc_count"] <= 3, f"Chromium renderer process limit not consolidated (S-P3): {res_idle['web_proc_count']}"
            assert cairn_stress["repeatAvgMs"] < 50.0, f"Cairn repeat rebuild still slow: {cairn_stress}"
            assert props_stress["repeatAvgMs"] < 15.0, f"CampProps repeat no-op rebuild still slow: {props_stress}"
            print("ALL V23 PERF OPTIMIZATION GATES PASSED!")

        passed = True
    finally:
        try:
            coord.stop()
            coord.cairn_manager.cleanup()
            coord._sports_ball_widget.close()
            shared_chat.cleanup()
            for w in (ppong, tree):
                if getattr(w, "tray_icon", None) is not None:
                    w.tray_icon.hide()
                if getattr(w, "_web_page", None) is not None:
                    w._web_page.__dict__.pop("javaScriptConsoleMessage", None)
                w.close()
            if cairn_w is not None and getattr(cairn_w, "_web_page", None) is not None:
                cairn_w._web_page.__dict__.pop("javaScriptConsoleMessage", None)
        except Exception:
            pass
        asset_server.stop()
        shutil.rmtree(_TMP_BASE, ignore_errors=True)
        try:
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"Get-CimInstance Win32_Process -Filter \"ParentProcessId={os.getpid()} AND Name='QtWebEngineProcess.exe'\" | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}",
                ],
                capture_output=True,
                timeout=4,
            )
        except Exception:
            pass

    if passed:
        sys.stdout.flush()
        sys.stderr.flush()
        if os.name == "nt":
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k32.TerminateProcess(k32.GetCurrentProcess(), 0)
        os._exit(0)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
