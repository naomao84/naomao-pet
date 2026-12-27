"""Spontaneous low-friction micro-event director & dark-blue choice UI (`micro_event_director.py`)."""

from __future__ import annotations

import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Any, Optional

from PyQt6.QtCore import QObject, QPoint, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core import runtime as _rt
from core.state import CAMP_PROP_CATALOG, RARE_STONE_CATALOG
from game_event_bus import GameEventBus, PetWorldStateStore
from ui.components.popup_shell import UnifiedPopupShell


def load_micro_events_catalog(bundle_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    base = Path(bundle_dir or _rt.BUNDLE_DIR)
    path = base / "assets" / "data" / "micro_events.json"
    if not path.exists():
        path = Path(_rt.APP_DIR) / "assets" / "data" / "micro_events.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [dict(item) for item in raw if isinstance(item, dict) and item.get("id") and item.get("choices")]
    except Exception as exc:
        sys.stderr.write(f"[MicroEvents] Load error: {exc}\n")
    return []


class MicroEventBeaconWidget(QWidget):
    """Non-focus-stealing dark-blue glowing corner beacon for spontaneous micro-events."""

    beacon_clicked = pyqtSignal()

    def __init__(self, font_family: str = "Pretendard", always_on_top: bool = True, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._font_family = font_family or "Pretendard"
        self._icon = "📦"
        self._pulse = 0.0
        self._hover = False

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(52, 52)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(80)
        self._anim_timer.timeout.connect(self._on_anim_tick)
        self._auto_expire_timer = QTimer(self)
        self._auto_expire_timer.setSingleShot(True)
        self._auto_expire_timer.timeout.connect(self.hide_beacon)
        self.hide()

    def _on_anim_tick(self) -> None:
        self._pulse = (self._pulse + 0.14) % 6.28318
        self.update()

    def show_event_beacon(self, icon: str = "📦", anchor_geom: Optional[QRect] = None, expire_ms: int = 90000) -> None:
        self._icon = str(icon or "📦")
        screen = (
            QGuiApplication.screenAt(anchor_geom.center()) if anchor_geom is not None else None
        ) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        x = avail.right() - self.width() - 22
        y = avail.bottom() - self.height() - 186
        self.move(QPoint(x, y))
        self.show()
        self.raise_()
        self._anim_timer.start()
        if expire_ms > 0:
            self._auto_expire_timer.start(expire_ms)

    def hide_beacon(self) -> None:
        self._anim_timer.stop()
        self._auto_expire_timer.stop()
        self.hide()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.beacon_clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        import math

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        glow_r = 21.0 + 2.2 * math.sin(self._pulse)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(200, 90, 50, 62 if self._hover else 34))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(glow_r + 3), int(glow_r + 3))

        grad = QLinearGradient(0, 4, 0, self.height() - 4)
        grad.setColorAt(0.0, QColor("#FFFDF9"))
        grad.setColorAt(1.0, QColor("#FBE9E0"))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor("#C85A32" if self._hover else "#DECBB5"), 2.0))
        painter.drawEllipse(QRectF(cx - 19, cy - 19, 38, 38))

        ico_font = QFont(self._font_family)
        ico_font.setPixelSize(18)
        painter.setFont(ico_font)
        painter.setPen(QColor("#2B201B"))
        painter.drawText(QRectF(cx - 18, cy - 18, 36, 36), Qt.AlignmentFlag.AlignCenter, self._icon)

        # Tiny warm amber exclamation badge
        painter.setBrush(QColor("#F59E0B"))
        painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
        painter.drawEllipse(QRectF(cx + 9, cy - 19, 13, 13))
        b_font = QFont(self._font_family)
        b_font.setPixelSize(10)
        b_font.setWeight(QFont.Weight.Bold)
        painter.setFont(b_font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(QRectF(cx + 9, cy - 19, 13, 13), Qt.AlignmentFlag.AlignCenter, "!")
        painter.end()


class MicroEventChoiceDialog(UnifiedPopupShell):
    """Cozy Tactile Twilight 10-second trade-off choice card (AGENT_4 — REF 03)."""

    choice_selected = pyqtSignal(str, str)
    dismissed = pyqtSignal()

    def __init__(self, font_family: str = "Pretendard", always_on_top: bool = True, parent: Optional[QWidget] = None) -> None:
        super().__init__(
            title="돌발 마이크로 이벤트",
            icon_text="⚡",
            show_currency=False,
            show_shield=False,
            accept_focus=False,
            always_on_top=always_on_top,
            font_family=font_family,
            parent=parent,
        )
        self._event_id = ""
        self._choice_buttons: list[QPushButton] = []
        self.setFixedWidth(404)
        self.close_requested.connect(self.dismissed.emit)

        self._build_ui()
        self.hide()

    def _build_ui(self) -> None:
        # Top Story Card with Character Mini Portrait (REF 03)
        story = QFrame(self._shell_card)
        story.setProperty("surface", "card")
        story.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        slay = QHBoxLayout(story)
        slay.setContentsMargins(12, 10, 12, 10)
        slay.setSpacing(10)

        self._portrait_lbl = QLabel("🎄", story)
        self._portrait_lbl.setFixedSize(48, 48)
        self._portrait_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._portrait_lbl.setStyleSheet(
            "background: #283548; border: 1.5px solid #34D399; border-radius: 12px; font-size: 24px;"
        )
        slay.addWidget(self._portrait_lbl)

        self._prompt_lbl = QLabel("", story)
        self._prompt_lbl.setWordWrap(True)
        self._prompt_lbl.setStyleSheet(
            "color: #F8FAFC; font-size: 13px; font-weight: 700; background: transparent; border: none;"
        )
        slay.addWidget(self._prompt_lbl, 1)
        self.body_layout.addWidget(story)

        self._choices_layout = QVBoxLayout()
        self._choices_layout.setSpacing(8)
        self.body_layout.addLayout(self._choices_layout)

    def _on_dismiss(self) -> None:
        self.hide()
        self.dismissed.emit()

    def show_event(self, event_spec: dict[str, Any], anchor_geom: Optional[QRect] = None) -> None:
        self._event_id = str(event_spec.get("id", ""))
        icon_ch = str(event_spec.get("icon", "⚡"))
        self.set_shell_title(f"{icon_ch} {event_spec.get('title', '돌발 마이크로 이벤트')}")
        self._portrait_lbl.setText(icon_ch)
        self._prompt_lbl.setText(str(event_spec.get("prompt", "")))

        while self._choices_layout.count():
            item = self._choices_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._choice_buttons.clear()

        for ch in event_spec.get("choices", []):
            cid = str(ch.get("id", ""))
            lbl = str(ch.get("label", ""))
            hint = str(ch.get("hint", ""))
            btn = QPushButton("", self._shell_card)
            btn.setProperty("variant", "choice")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(52)
            row = QHBoxLayout(btn)
            row.setContentsMargins(10, 6, 10, 6)
            row.setSpacing(8)

            t_lbl = QLabel(lbl, btn)
            t_lbl.setWordWrap(True)
            t_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            t_lbl.setStyleSheet("color: #F8FAFC; font-size: 12.5px; font-weight: 800; background: transparent; border: none;")
            row.addWidget(t_lbl, 1)

            if hint:
                h_lbl = QLabel(hint, btn)
                h_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
                h_lbl.setStyleSheet(
                    "background: #1E293B; color: #FBBF24; border: 1px solid rgba(251,191,36,0.35); "
                    "border-radius: 8px; padding: 3px 8px; font-size: 11.5px; font-weight: 800;"
                )
                row.addWidget(h_lbl)

            btn.clicked.connect(lambda _chk=False, eid=self._event_id, ch_id=cid: self.choice_selected.emit(eid, ch_id))
            self._choice_buttons.append(btn)
            self._choices_layout.addWidget(btn)

        self.adjustSize()
        screen = (
            QGuiApplication.screenAt(anchor_geom.center()) if anchor_geom is not None else None
        ) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        x = avail.right() - self.width() - 20
        y = max(avail.top() + 12, avail.bottom() - self.height() - 180)
        if anchor_geom is not None:
            cand_x = anchor_geom.right() + 12
            if cand_x + self.width() <= avail.right() - 10:
                x = cand_x
            elif anchor_geom.left() - self.width() - 12 >= avail.left() + 10:
                x = anchor_geom.left() - self.width() - 12
            y = max(avail.top() + 10, min(avail.bottom() - self.height() - 10, anchor_geom.center().y() - self.height() // 2))
        self.move(QPoint(x, y))
        self.show()
        self.raise_()


class MicroEventDirector(QObject):
    """Low-frequency spontaneous trade-off micro-event scheduler with Focus Mode deferral."""

    event_spawned = pyqtSignal(dict)
    event_resolved = pyqtSignal(dict)

    def __init__(
        self,
        world_store: PetWorldStateStore,
        event_bus: Optional[GameEventBus] = None,
        ppong_win: Optional[Any] = None,
        diorama_controller: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.world_store = world_store
        self.event_bus = event_bus
        self.ppong_win = ppong_win
        self.diorama_controller = diorama_controller
        self.catalog = load_micro_events_catalog()
        self._recent_ids: list[str] = []
        self._pending_event: Optional[dict[str, Any]] = None
        self._deferred_pending: bool = False

        on_top = bool(getattr(ppong_win, "_always_on_top", True))
        self.beacon = MicroEventBeaconWidget(font_family=_rt.APP_FONT_FAMILY, always_on_top=on_top)
        self.dialog = MicroEventChoiceDialog(font_family=_rt.APP_FONT_FAMILY, always_on_top=on_top)
        self.beacon.beacon_clicked.connect(self.open_pending_dialog)
        self.dialog.choice_selected.connect(self.resolve_choice)

        self._spawn_timer = QTimer(self)
        self._spawn_timer.setSingleShot(True)
        self._spawn_timer.timeout.connect(self._on_spawn_timer_fired)

        self._defer_timer = QTimer(self)
        self._defer_timer.setInterval(30_000)
        self._defer_timer.timeout.connect(self._on_defer_poll)

        self._schedule_next_spawn()

    def _resolve_micro_event_freq_pct(self) -> float:
        override = getattr(self, "buff_micro_event_freq_pct", None)
        if override is None:
            override = getattr(self.world_store, "buff_micro_event_freq_pct", None)
        amb = getattr(self.world_store, "_ambient_state", None)
        if override is None and amb is not None:
            override = getattr(amb, "buff_micro_event_freq_pct", None)
        if override is not None:
            return max(0.0, float(override))
        if amb is None:
            return 0.0
        try:
            from gacha.functional import compute_qol_passives
            qol = compute_qol_passives(amb, world_store=self.world_store)
            return float(qol.get("micro_event_freq_pct", 0.0))
        except Exception:
            return 0.0

    def _roll_spawn_delay_ms(self) -> int:
        fast = os.environ.get("MINIPET_FAST_MICRO_EVENT_SEC", "").strip()
        if fast:
            try:
                return max(50, int(round(float(fast) * 1000.0)))
            except ValueError:
                pass
        base_sec = float(random.randint(7200, 10800))
        freq_pct = self._resolve_micro_event_freq_pct()
        if freq_pct > 0.0:
            from gacha.functional import apply_micro_event_delay_cap
            base_sec = apply_micro_event_delay_cap(base_sec, freq_pct)
        return int(round(base_sec * 1000.0))

    def _schedule_next_spawn(self) -> None:
        self._spawn_timer.start(self._roll_spawn_delay_ms())

    def is_focus_busy(self) -> bool:
        p = self.ppong_win
        if p is None:
            return False
        coord = getattr(p, "coordinator", None)
        if coord is not None and hasattr(coord, "is_focus_active") and coord.is_focus_active():
            return True
        rpg = getattr(p, "rpg_state", None)
        prefs = getattr(p, "_prefs", None)
        if bool(getattr(rpg, "zen_mode", False) or getattr(prefs, "zen_mode", False)):
            return True
        if bool(getattr(rpg, "work_safe_mode", False)):
            return True
        if int(getattr(rpg, "live_cpm", 0) or 0) >= 150:
            return True
        return False

    def _pick_event(self, event_id: Optional[str] = None) -> Optional[dict[str, Any]]:
        if not self.catalog:
            return None
        if event_id:
            for ev in self.catalog:
                if ev.get("id") == event_id:
                    return dict(ev)
            return None
        fresh = [ev for ev in self.catalog if ev.get("id") not in self._recent_ids[-6:]]
        chosen = random.choice(fresh or self.catalog)
        self._recent_ids.append(str(chosen.get("id", "")))
        return dict(chosen)

    def _on_spawn_timer_fired(self) -> None:
        if self.is_focus_busy():
            self._deferred_pending = True
            if not self._defer_timer.isActive():
                self._defer_timer.start()
            return
        self.trigger_event_now(bypass_focus_guard=False, open_card_immediately=False)

    def _on_defer_poll(self) -> None:
        if not self._deferred_pending:
            self._defer_timer.stop()
            return
        if not self.is_focus_busy():
            self._deferred_pending = False
            self._defer_timer.stop()
            self.trigger_event_now(bypass_focus_guard=False, open_card_immediately=False)

    def trigger_event_now(
        self,
        event_id: Optional[str] = None,
        bypass_focus_guard: bool = True,
        open_card_immediately: bool = False,
    ) -> tuple[bool, Optional[dict[str, Any]]]:
        if not bypass_focus_guard and self.is_focus_busy():
            self._deferred_pending = True
            if not self._defer_timer.isActive():
                self._defer_timer.start()
            return False, None

        ev = self._pick_event(event_id=event_id)
        if ev is None:
            return False, None
        self._pending_event = ev
        self._deferred_pending = False
        self._defer_timer.stop()

        anchor = self.ppong_win.frameGeometry() if self.ppong_win is not None else None
        if open_card_immediately:
            self.beacon.hide_beacon()
            self.dialog.show_event(ev, anchor_geom=anchor)
        else:
            self.beacon.show_event_beacon(icon=str(ev.get("icon", "📦")), anchor_geom=anchor)

        if self.event_bus is not None:
            self.event_bus.publish("micro_event.spawned", {"id": ev["id"], "title": ev["title"]})
        self.event_spawned.emit(ev)
        self._schedule_next_spawn()
        return True, ev

    def open_pending_dialog(self) -> None:
        if self._pending_event is None:
            return
        self.beacon.hide_beacon()
        anchor = self.ppong_win.frameGeometry() if self.ppong_win is not None else None
        self.dialog.show_event(self._pending_event, anchor_geom=anchor)

    def resolve_choice(self, event_id: str, choice_id: str) -> tuple[bool, dict[str, Any]]:
        ev = self._pending_event if (self._pending_event and self._pending_event.get("id") == event_id) else self._pick_event(event_id)
        if ev is None:
            return False, {"message": "이벤트를 찾을 수 없어요."}

        choice = next((c for c in ev.get("choices", []) if c.get("id") == choice_id), None)
        if choice is None:
            return False, {"message": "선택지를 찾을 수 없어요."}

        self.beacon.hide_beacon()
        self.dialog.hide()
        self._pending_event = None

        deltas = dict(choice.get("personality_delta") or {})
        pers_info = self.world_store.add_personality_points(deltas, source=f"micro_event:{event_id}")

        rew = dict(choice.get("rewards") or {})
        self.world_store.add_rewards(
            star_shards=int(rew.get("star_shards", 0)),
            gold=int(rew.get("gold", 0)),
            blueprints=int(rew.get("blueprints", 0)),
            snacks=int(rew.get("snacks", 0)),
            mood_boost=int(rew.get("mood_boost", 0)),
            pet_xp=20,
        )

        unlocked_extras: list[str] = []
        amb = getattr(self.world_store, "_ambient_state", None)
        prop_k = str(choice.get("unlock_prop") or "").strip()
        if prop_k and prop_k in CAMP_PROP_CATALOG and amb is not None:
            if amb.unlock_prop(prop_k, auto_activate=True):
                amb.save()
                unlocked_extras.append(CAMP_PROP_CATALOG[prop_k]["name"])

        stone_k = str(choice.get("rare_stone") or "").strip()
        if stone_k and stone_k in RARE_STONE_CATALOG and amb is not None:
            amb.unlock_rare_stone(stone_k)
            amb.save()
            unlocked_extras.append(RARE_STONE_CATALOG[stone_k]["name"])

        diorama_k = str(choice.get("unlock_diorama") or "").strip()
        if diorama_k and self.diorama_controller is not None:
            ok_d, _ = self.diorama_controller.store.unlock_item(diorama_k, free=True)
            if ok_d:
                self.diorama_controller.sync_to_js()
                unlocked_extras.append(f"디오라마[{diorama_k}]")

        record = {
            "event_id": event_id,
            "choice_id": choice_id,
            "title": ev.get("title", ""),
            "personality_delta": deltas,
            "dominant_after": pers_info["dominant"],
            "rewards": rew,
            "unlocked_extras": unlocked_extras,
            "resolved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.world_store.micro_event_history.append(record)
        self.world_store.micro_event_history = self.world_store.micro_event_history[-50:]
        self.world_store.save()

        if self.event_bus is not None:
            self.event_bus.publish("micro_event.resolved", record)
        self.event_resolved.emit(record)

        reaction = dict(choice.get("reaction") or {})
        p = self.ppong_win
        if p is not None:
            if hasattr(p, "_sync_rpg_to_js"):
                p._sync_rpg_to_js()
            if hasattr(p, "rpg_hub") and p.rpg_hub.isVisible():
                p.rpg_hub.refresh_ui()
            is_zen = bool(
                getattr(getattr(p, "rpg_state", None), "zen_mode", False)
                or getattr(getattr(p, "_prefs", None), "zen_mode", False)
            )
            if not is_zen and p.isVisible():
                act_name = str(reaction.get("action") or "HappySpin")
                emo_name = str(reaction.get("emotion") or "happy")
                speech = str(reaction.get("speech") or f"{ev.get('title', '')} 선택 완료!")
                if unlocked_extras:
                    speech = f"{speech}\n🎁 특별 해금: {', '.join(unlocked_extras)}"
                p.trigger_3d_action(act_name, emotion=emo_name)
                p.speech_bubble.show_message(speech, duration_ms=4400)
        return True, record

    def stop(self) -> None:
        self._spawn_timer.stop()
        self._defer_timer.stop()
        self.beacon.hide_beacon()
        self.dialog.hide()
