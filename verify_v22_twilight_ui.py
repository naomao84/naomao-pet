"""AGENT_5 Audit Round 1: Quantitative Cozy Tactile Twilight UI, WCAG 4.5:1+, Target Size & Spec Verification."""

from __future__ import annotations

import os
import py_compile
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtWidgets import QApplication, QPushButton

from core.state import AmbientCompanionState
from diorama_controller import DioramaController, DioramaStateStore, DioramaWorkshopPopup
from expedition_engine import ExpeditionEngine, ExpeditionPopupWidget
from game_event_bus import GameEventBus, PetWorldStateStore
from micro_event_director import MicroEventChoiceDialog, load_micro_events_catalog
from radial_menu import RadialFloatingMenu
from ui.ambient_hub_drawer import AmbientSanctuaryDrawer
from ui.components.popup_shell import (
    CircularProgressRing,
    DualPityGaugeBar,
    RarityItemCard,
    UnifiedPopupShell,
    WalletBridge,
)
import services.llm_client  # noqa: F401
from ui.overlays import SpeechBubbleWidget
from ui.theme_tokens import contrast_ratio, get_wcag_audit_pairs, load_twilight_stylesheet
from workday_cairn import WorkdayCairnState, WorkdayStatusCardPopup

ROOT = Path(__file__).resolve().parent


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v22_audit_"))

    try:
        # ------------------------------------------------------------------
        # R1-1: Syntax, Offline QSS, Zero 1px Flat Dividers, main.py < 250KB
        # ------------------------------------------------------------------
        py_targets = [
            "ui/theme_tokens.py",
            "ui/components/__init__.py",
            "ui/components/popup_shell.py",
            "radial_menu.py",
            "ui/overlays.py",
            "ui/ambient_hub_drawer.py",
            "workday_cairn.py",
            "expedition_engine.py",
            "micro_event_director.py",
            "diorama_controller.py",
            "ambient/coordinator.py",
        ]
        for rel in py_targets:
            py_compile.compile(str(ROOT / rel), doraise=True)

        ui_no_1px_targets = [
            "ui/ambient_hub_drawer.py",
            "workday_cairn.py",
            "expedition_engine.py",
            "micro_event_director.py",
            "diorama_controller.py",
            "radial_menu.py",
            "ui/overlays.py",
        ]
        for rel in ui_no_1px_targets:
            src = (ROOT / rel).read_text(encoding="utf-8")
            assert "setFixedHeight(1)" not in src, f"Flat 1px divider still present in {rel}!"
        w_src = (ROOT / "workday_cairn.py").read_text(encoding="utf-8")
        assert "div_y = card.bottom()" not in w_src, "WorkdayStatusCardPopup still draws 1px flat divider line!"

        qss = load_twilight_stylesheet()
        assert "#PopupShellCard" in qss and "padding-top: 10px;" in qss and "border-bottom: 3px" in qss, "Twilight QSS bevel rules missing!"
        assert "http://" not in qss and "https://" not in qss, "External URL found in QSS!"
        main_bytes = (ROOT / "main.py").stat().st_size
        assert main_bytes < 250_000, f"main.py exceeded 250KB budget: {main_bytes}"
        spec_txt = (ROOT / "Minipet.spec").read_text(encoding="utf-8")
        bat_txt = (ROOT / "build_exe.bat").read_text(encoding="utf-8")
        assert "ui/styles" in spec_txt and "ui/styles" in bat_txt, "ui/styles missing from PyInstaller packaging!"
        print(f"[R1-1 PASS] 11 py_compile OK, zero 1px dividers, QSS bevel rules OK, main.py={main_bytes}B (<250KB)")

        # ------------------------------------------------------------------
        # R1-2: Quantitative WCAG 4.5:1+ Contrast Audit
        # ------------------------------------------------------------------
        min_ratio = 99.0
        for name, fg, bg in get_wcag_audit_pairs():
            ratio = contrast_ratio(fg, bg)
            min_ratio = min(min_ratio, ratio)
            assert ratio >= 4.5, f"WCAG FAIL ({ratio:.2f}:1 < 4.5): {name} ({fg} on {bg})"
        print(f"[R1-2 PASS] All {len(get_wcag_audit_pairs())} WCAG pairs >= 4.5:1 (min={min_ratio:.2f}:1)")

        # ------------------------------------------------------------------
        # R1-3 & R1-4 & R1-5: Live Widget Geometry, Non-Focus Flags, Feature Parity
        # ------------------------------------------------------------------
        amb = AmbientCompanionState(tmp_dir)
        amb.gold = 420
        amb.treasures["shiny_shard"] = 12
        amb.capsules_available = 2
        amb.pity_counter = 19
        amb.unlocked_hats = ["none", "leaf_sprout", "cozy_beret", "cat_ears", "wizard_hat", "golden_crown"]
        amb.equipped_hat = "golden_crown"
        amb.unlocked_props = ["potted_plant", "warm_teacup", "camp_lantern", "golden_fountain"]
        amb.active_props = ["potted_plant", "warm_teacup", "golden_fountain"]
        amb.aquarium_fish = [{"id": "goldfish"}] * 5
        amb.fish_codex = {"goldfish": 2, "koi": 1, "clownfish": 1}

        bus = GameEventBus()
        ws = PetWorldStateStore(tmp_dir, event_bus=bus, ambient_state=amb)
        ws.blueprints = 5
        ws.star_shards = 12

        dummy_pet = SimpleNamespace(
            rpg_state=amb,
            _prefs=SimpleNamespace(avoid_mouse_cursor=True, zen_mode=False),
            _always_on_top=True,
            _scale_factor=0.20,
            char_id="ppong",
            coordinator=SimpleNamespace(
                world_store=ws,
                ghost_mode_active=False,
                expedition_engine=None,
                get_partner=lambda _p: None,
                visitor_manager=SimpleNamespace(current_visitor=None, _greeted_current_visitor=False),
            ),
            x=lambda: 500,
            y=lambda: 500,
            width=lambda: 440,
            height=lambda: 520,
            frameGeometry=lambda: QRect(500, 500, 440, 520),
            on_pet_activated=lambda: None,
            toggle_rpg_hub=lambda: None,
            open_expedition_popup=lambda: None,
            open_diorama_popup=lambda: None,
            run_pc_cleanup=lambda show_bubble=True: None,
            toggle_ghost_mode=lambda: None,
            set_zen_mode=lambda en, show_bubble=True: None,
        )

        bridge = WalletBridge(amb, ws, dummy_pet)
        snap = bridge.snapshot()
        assert (snap.gold, snap.star_shards, snap.blueprints) == (420, 12, 5), f"WalletSnapshot mismatch: {snap}"

        # 1. Sanctuary 4-Tab Hub Drawer
        hub = AmbientSanctuaryDrawer(amb)
        hub.attach_host_pet(dummy_pet)
        hub.attach_wallet_bridge(bridge)
        hub.refresh_ui()
        assert isinstance(hub, UnifiedPopupShell)
        assert bool(hub.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus), "AmbientSanctuaryDrawer must not steal focus!"
        assert bool(hub.shield_popover.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus), "FocusShieldPopover must not steal focus!"
        assert hub._btn_open_cap.minimumHeight() >= 44 and hub._btn_buy_cap.minimumHeight() >= 44
        assert hub._btn_greet_vis.minimumHeight() >= 44 and hub._btn_treat.minimumHeight() >= 44
        assert hub._craft_btn.minimumHeight() >= 44
        assert all(b.minimumHeight() >= 42 for b in hub._tab_btns)
        assert hub._hat_grid.count() == 6
        for r, c in ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)):
            assert hub._hat_grid.itemAtPosition(r, c) is not None, f"3-col wardrobe hole at ({r},{c})"
        assert not hub._hat_btns["leaf_sprout"].icon().isNull()

        # Verify all 4 FocusShieldPopover toggles emit through AmbientSanctuaryDrawer
        emitted = []
        hub.work_safe_toggled.connect(lambda v: emitted.append(("ws", v)))
        hub.zen_mode_toggled.connect(lambda v: emitted.append(("zen", v)))
        hub.fullscreen_hide_toggled.connect(lambda v: emitted.append(("fs", v)))
        hub.cursor_avoid_toggled.connect(lambda v: emitted.append(("cur", v)))
        hub.shield_popover._rows["work_safe"].click()
        hub.shield_popover._rows["zen"].click()
        hub.shield_popover._rows["fullscreen"].click()
        hub.shield_popover._rows["cursor"].click()
        assert len(emitted) == 4, f"FocusShieldPopover missing signal emissions: {emitted}"

        # 2. WorkdayStatusCardPopup
        cairn_state = WorkdayCairnState(tmp_dir)
        cairn_state.stones_placed = 65
        cairn_state.target_stones = 90
        cairn_popup = WorkdayStatusCardPopup(cairn_state, rpg_state=amb)
        assert bool(cairn_popup.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        cairn_popup.grab()  # triggers paintEvent to populate hit rects
        assert cairn_popup._mine_btn_rect.height() == 44.0
        assert cairn_popup._feed_btn_rect.height() == 44.0
        assert cairn_popup._settle_btn_rect.height() == 44.0

        # 3. ExpeditionPopupWidget
        exp_eng = ExpeditionEngine(ws, event_bus=bus)
        exp_popup = ExpeditionPopupWidget(exp_eng)
        exp_popup.attach_wallet_bridge(bridge)
        assert isinstance(exp_popup, UnifiedPopupShell)
        assert bool(exp_popup.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        assert len(exp_popup._zone_buttons) == 3
        assert all(b.minimumHeight() >= 42 for b in exp_popup._zone_buttons.values())

        # 4. MicroEventChoiceDialog
        ev_dlg = MicroEventChoiceDialog()
        catalog = load_micro_events_catalog()
        assert len(catalog) >= 15
        ev_dlg.show_event(catalog[0])
        assert isinstance(ev_dlg, UnifiedPopupShell)
        assert bool(ev_dlg.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        assert len(ev_dlg._choice_buttons) >= 2
        assert all(b.minimumHeight() >= 44 for b in ev_dlg._choice_buttons)
        ev_dlg.hide()

        # 5. DioramaWorkshopPopup
        d_store = DioramaStateStore(tmp_dir)
        d_store.unlocked_items = ["plush_cushion", "cozy_hammock", "mini_coffee"]
        d_store.placed_items = ["cozy_hammock", "mini_coffee"]
        d_ctrl = DioramaController(d_store, ws, event_bus=bus)
        d_popup = DioramaWorkshopPopup(d_ctrl)
        d_popup.attach_wallet_bridge(bridge)
        d_popup.refresh_ui()
        assert isinstance(d_popup, UnifiedPopupShell)
        assert bool(d_popup.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        assert len(d_popup._slot_pills) == 4
        assert d_popup._grid_lay.count() == 8
        for btn in d_popup._list_host.findChildren(QPushButton):
            assert btn.minimumHeight() >= 42, f"Diorama action button < 42px: {btn.text()}"

        # 6. RadialFloatingMenu (7 nodes, 3 clusters, 6px pulse dot, 0-FPS zen pause, _exp_pill_rect > 50)
        radial = RadialFloatingMenu(dummy_pet)
        assert bool(radial.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        assert len(radial.BUTTON_SPECS) == 7
        assert set(k for k, *_ in radial.BUTTON_SPECS) == {"wardrobe", "chat", "cleaner", "ghost", "zen", "diorama", "world"}
        assert radial._has_unclaimed_reward() is True
        radial.open_around_pet()
        radial._progress = 1.0
        radial.grab()
        assert radial._exp_pill_rect.width() > 50, f"_exp_pill_rect too narrow: {radial._exp_pill_rect}"
        assert radial._pulse_timer.isActive(), "Pulse timer should run when unclaimed rewards exist in active mode"
        amb.zen_mode = True
        radial._on_pulse_tick()
        assert not radial._pulse_timer.isActive(), "Pulse timer MUST stop during Zen/Focus 0-FPS mode!"
        radial.close_all()

        # 7. SpeechBubbleWidget (max-width 240, gold bold highlight, non-focus, consecutive stack & partner non-overlap)
        bubble = SpeechBubbleWidget(dummy_pet)
        assert bool(bubble.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        html_out = bubble._format_twilight_html("오늘 72돌 달성! ✨+1 획득")
        assert "#FBBF24" in html_out and "72돌 달성" in html_out and "✨+1" in html_out, f"Gold highlight missing: {html_out}"
        bubble.show_message("첫 번째 연속 말풍선 테스트!", duration_ms=3000)
        bubble.show_message("오늘 72돌 달성! ✨+1 획득", duration_ms=3000)
        assert bubble._body_w <= 240, f"Plain bubble exceeded 240px width: {bubble._body_w}"
        toasts = bubble.active_history_toasts()
        assert len(toasts) == 1, f"Expected 1 upward history toast on consecutive speech, got {len(toasts)}"
        assert not toasts[0].geometry().intersects(bubble.geometry()), f"History toast overlaps active bubble: {toasts[0].geometry()} vs {bubble.geometry()}"
        assert toasts[0].geometry().bottom() < bubble.geometry().top(), f"History toast not above active bubble: {toasts[0].geometry()} vs {bubble.geometry()}"
        assert bool(toasts[0].windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        bubble.hide()
        assert len(bubble.active_history_toasts()) == 0, "hide() must immediately clear all history toasts"

        # Partner consecutive bubbles near top-right corner must never overlap
        p_box = SimpleNamespace(
            _always_on_top=True, _scale_factor=0.20, char_id="ppong",
            x=lambda: 1520, y=lambda: 40, width=lambda: 440, height=lambda: 520,
            frameGeometry=lambda: QRect(1520, 40, 440, 520), coordinator=None,
        )
        t_box = SimpleNamespace(
            _always_on_top=True, _scale_factor=0.20, char_id="tree",
            x=lambda: 1460, y=lambda: 40, width=lambda: 440, height=lambda: 520,
            frameGeometry=lambda: QRect(1460, 40, 440, 520), coordinator=None,
        )
        pair_coord = SimpleNamespace(get_partner=lambda w: t_box if w is p_box else p_box)
        p_box.coordinator = pair_coord
        t_box.coordinator = pair_coord
        p_box.speech_bubble = SpeechBubbleWidget(p_box)
        t_box.speech_bubble = SpeechBubbleWidget(t_box)
        p_box.speech_bubble.show_message("뽕뽕이 첫 번째 말풍선!", duration_ms=3000)
        t_box.speech_bubble.show_message("트리 연속 두 번째 말풍선!", duration_ms=3000)
        assert not p_box.speech_bubble.geometry().intersects(t_box.speech_bubble.geometry()), (
            f"Partner consecutive bubbles overlapped: {p_box.speech_bubble.geometry()} vs {t_box.speech_bubble.geometry()}"
        )
        p_box.speech_bubble.hide()
        t_box.speech_bubble.hide()

        print("[R1-3 PASS] Target sizes (>=42~44px) & 3-col compact wardrobe grid verified across all 5 popups")
        print("[R1-4 PASS] WindowDoesNotAcceptFocus + 0-FPS pulse stop verified across all 7 UI modules")
        print("[R1-5 PASS] WalletBridge, FocusShieldPopover, 7-node 3-cluster radial, gold bubble & 4 meta popups verified")
        print("AUDIT ROUND 1 (verify_v22_twilight_ui.py): ALL PASSED!")
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
