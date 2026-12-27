"""Interactive 3D Corner Diorama state store, autonomous controller & workshop UI (`diorama_controller.py`)."""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Optional, Union

from PyQt6.QtCore import QObject, QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QGuiApplication, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core import runtime as _rt
from game_event_bus import GameEventBus, PetWorldStateStore
from ui.components.popup_shell import UnifiedPopupShell, WalletSnapshot

DIORAMA_STATE_FILENAME = "diorama_state.json"
MAX_PLACED_DIORAMA_ITEMS = 4
POSTERS_DIR = Path(__file__).resolve().parent / "assets" / "posters"
MAX_POSTER_BYTES = 10 * 1024 * 1024  # 10 MB
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPG_MAGIC = b"\xff\xd8\xff"


def _validate_poster_image(image_path: Union[str, Path]) -> tuple[bytes, str]:
    """Validates local PNG/JPG poster image by magic bytes and size (REQ-09.1, NFR-02)."""
    raw_str = str(image_path or "").strip()
    if not raw_str or raw_str.lower().startswith(("http://", "https://", "ftp://", "data:")):
        raise ValueError("외부 URL 포스터는 허용되지 않아요. 로컬 PNG/JPG 파일만 선택해 주세요.")
    src = Path(raw_str)
    if not src.exists() or not src.is_file():
        raise ValueError(f"포스터 이미지 파일을 찾을 수 없어요: {src}")
    size = src.stat().st_size
    if size <= 0:
        raise ValueError("빈 이미지 파일은 포스터로 적용할 수 없어요.")
    if size > MAX_POSTER_BYTES:
        raise ValueError(f"포스터 파일 크기가 너무 커요 ({size} bytes > {MAX_POSTER_BYTES} bytes).")
    data = src.read_bytes()
    if data.startswith(_PNG_MAGIC):
        return data, "png"
    if data.startswith(_JPG_MAGIC):
        return data, "jpg"
    raise ValueError("PNG 또는 JPG 형식의 로컬 이미지만 포스터로 적용할 수 있어요.")

DIORAMA_CATALOG: dict[str, dict[str, Any]] = {
    "plush_cushion": {
        "name": "푹신한 구름 방석",
        "icon": "🛋️",
        "desc": "펫이 올라앉아 동글동글 휴식을 취하는 포근한 코너 방석",
        "cost_blueprints": 0,
        "cost_shards": 1,
        "fav_persona": "balanced",
        "speech": "폭신폭신 구름 방석 위에 쏙 앉으니 천국 같아요~ 🛋️💕",
    },
    "cozy_hammock": {
        "name": "구름 해먹",
        "icon": "🛏️",
        "desc": "살랑살랑 흔들리며 달콤한 낮잠을 자는 코너 해먹",
        "cost_blueprints": 1,
        "cost_shards": 1,
        "fav_persona": "dreamer",
        "speech": "해먹이 살랑살랑 흔들려서 구름 위에서 낮잠 자는 기분이에요 💤☁️",
    },
    "espresso_station": {
        "name": "미니 커피머신",
        "icon": "☕",
        "desc": "모락모락 김이 피어오르며 에스프레소를 추출하는 바리스타 코너",
        "cost_blueprints": 1,
        "cost_shards": 1,
        "fav_persona": "caffeine",
        "speech": "치이익~ 황금빛 크레마 에스프레소 한 잔 대령이요!! ☕⚡",
    },
    "corner_telescope": {
        "name": "작은 별 망원경",
        "icon": "🔭",
        "desc": "경통을 돌리며 밤하늘과 별자리를 관측하는 황동 망원경",
        "cost_blueprints": 1,
        "cost_shards": 1,
        "fav_persona": "dreamer",
        "speech": "망원경 너머로 반짝이는 별똥별 하나를 발견했어요! 🔭🌠",
    },
    "watering_planter": {
        "name": "미니 화분 정원",
        "icon": "🪴",
        "desc": "물뿌리개로 물을 주면 분홍 꽃봉오리가 활짝 피어나는 화분",
        "cost_blueprints": 1,
        "cost_shards": 1,
        "fav_persona": "clockout_guardian",
        "speech": "물 한 모금 주니까 꽃봉오리가 퐁! 하고 활짝 피어났어요 🌷💧",
    },
    "starlight_lamp": {
        "name": "야광 별 램프",
        "icon": "🌟",
        "desc": "빙글빙글 도는 별빛 고리로 책상 구석을 은은하게 비추는 램프",
        "cost_blueprints": 2,
        "cost_shards": 1,
        "fav_persona": "dreamer",
        "speech": "은은한 야광 별빛 아래 있으니 마음이 차분히 안정돼요 🌟✨",
    },
    "mini_study_desk": {
        "name": "작은 서재 책상",
        "icon": "📚",
        "desc": "황동 스탠드를 켜고 탐험 일지와 도감을 정리하는 미니 책상",
        "cost_blueprints": 2,
        "cost_shards": 1,
        "fav_persona": "archivist",
        "speech": "서재 스탠드를 켜고 오늘의 관찰 기록을 깔끔히 정리했어요! 📚🖋️",
    },
    "fishing_pond": {
        "name": "미니 낚시 연못",
        "icon": "🐟",
        "desc": "주황빛 잉어가 폴짝 뛰어오르는 고요한 돌테두리 연못",
        "cost_blueprints": 2,
        "cost_shards": 2,
        "fav_persona": "clockout_guardian",
        "speech": "첨벙! 연못 속에서 행운의 주황 잉어가 폴짝 인사했어요! 🐟✨",
    },
}


class DioramaStateStore:
    """Persistent unlock/placement state (`diorama_state.json`) for 8 corner diorama items."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.save_path = self.data_dir / DIORAMA_STATE_FILENAME
        self.schema_version: int = 1
        self.unlocked_items: list[str] = ["plush_cushion"]
        self.placed_items: list[str] = ["plush_cushion"]
        self.interaction_counts: dict[str, int] = {}
        self.poster_asset_url: Optional[str] = None
        self.poster_hash: str = ""
        self.load()

    def is_unlocked(self, item_id: str) -> bool:
        return item_id in self.unlocked_items

    def is_placed(self, item_id: str) -> bool:
        return item_id in self.placed_items

    def unlock_item(
        self,
        item_id: str,
        currency: str = "blueprints",
        world_store: Optional[PetWorldStateStore] = None,
        free: bool = False,
    ) -> tuple[bool, str]:
        if item_id not in DIORAMA_CATALOG:
            return False, "존재하지 않는 디오라마 가구예요."
        spec = DIORAMA_CATALOG[item_id]
        if item_id in self.unlocked_items:
            return False, f"[{spec['name']}]은(는) 이미 보유 중이에요!"

        if not free and world_store is not None:
            bp_cost = max(0, int(spec.get("cost_blueprints", 1)))
            sh_cost = max(0, int(spec.get("cost_shards", 1)))
            if currency == "star_shards":
                if not world_store.spend_currency(star_shards=sh_cost):
                    return False, f"✨ 별조각이 {sh_cost}개 필요해요! (현재 {world_store.star_shards}개)"
            else:
                if bp_cost > 0 and world_store.spend_currency(blueprints=bp_cost):
                    pass
                elif bp_cost == 0 and world_store.spend_currency(star_shards=sh_cost):
                    pass
                else:
                    return False, f"📜 설계도 {bp_cost}개 또는 ✨ 별조각 {sh_cost}개가 필요해요!"

        self.unlocked_items.append(item_id)
        if len(self.placed_items) < MAX_PLACED_DIORAMA_ITEMS and item_id not in self.placed_items:
            self.placed_items.append(item_id)
        self.save()
        return True, f"🎉 [{spec['name']}] 제작 해금 완료!"

    def place_item(self, item_id: str) -> tuple[bool, str]:
        if item_id not in DIORAMA_CATALOG:
            return False, "존재하지 않는 가구예요."
        if item_id not in self.unlocked_items:
            return False, "먼저 설계도나 별조각으로 해금해 주세요."
        if item_id in self.placed_items:
            return False, "이미 코너 공간에 배치되어 있어요."
        if len(self.placed_items) >= MAX_PLACED_DIORAMA_ITEMS:
            return False, f"코너 슬롯(최대 {MAX_PLACED_DIORAMA_ITEMS}개)이 가득 찼어요! 기존 가구를 먼저 회수해 주세요."
        self.placed_items.append(item_id)
        self.save()
        return True, f"🛋️ [{DIORAMA_CATALOG[item_id]['name']}] 코너 배치 완료!"

    def recall_item(self, item_id: str) -> tuple[bool, str]:
        if item_id not in self.placed_items:
            return False, "배치되어 있지 않은 가구예요."
        self.placed_items = [x for x in self.placed_items if x != item_id]
        self.save()
        return True, f"📦 [{DIORAMA_CATALOG[item_id]['name']}] 보관함으로 회수했어요."

    def record_interaction(self, item_id: str) -> None:
        if item_id in DIORAMA_CATALOG:
            self.interaction_counts[item_id] = int(self.interaction_counts.get(item_id, 0)) + 1
            self.save()

    def apply_custom_poster(
        self,
        image_path: Union[str, Path],
        posters_dir: Optional[Path] = None,
    ) -> str:
        """Validates local PNG/JPG, caches by SHA-256 under assets/posters/, and persists URL."""
        data, ext = _validate_poster_image(image_path)
        sha256_hex = hashlib.sha256(data).hexdigest()
        target_dir = Path(posters_dir) if posters_dir is not None else POSTERS_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"poster_{sha256_hex[:16]}.{ext}"
        dest = target_dir / filename
        if not dest.exists() or dest.stat().st_size != len(data):
            dest.write_bytes(data)
        self.poster_hash = sha256_hex
        self.poster_asset_url = f"/assets/posters/{filename}"
        self.save()
        return self.poster_asset_url

    def get_poster_asset_url(self) -> Optional[str]:
        return self.poster_asset_url

    def clear_custom_poster(self) -> None:
        self.poster_asset_url = None
        self.poster_hash = ""
        self.save()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "unlocked_items": list(self.unlocked_items),
            "placed_items": list(self.placed_items),
            "interaction_counts": dict(self.interaction_counts),
            "poster_asset_url": self.poster_asset_url,
            "poster_hash": self.poster_hash,
        }

    def save(self) -> None:
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            tmp_path = self.save_path.with_suffix(".json.tmp")
            tmp_path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_path, self.save_path)
        except Exception as exc:
            sys.stderr.write(f"[DioramaState] Save error: {exc}\n")

    def load(self) -> None:
        if not self.save_path.exists():
            return
        try:
            raw = json.loads(self.save_path.read_text(encoding="utf-8"))
            if isinstance(raw.get("unlocked_items"), list):
                items = [str(k) for k in raw["unlocked_items"] if k in DIORAMA_CATALOG]
                self.unlocked_items = list(dict.fromkeys(["plush_cushion", *items]))
            if isinstance(raw.get("placed_items"), list):
                self.placed_items = [str(k) for k in raw["placed_items"] if k in self.unlocked_items][:MAX_PLACED_DIORAMA_ITEMS]
            if isinstance(raw.get("interaction_counts"), dict):
                self.interaction_counts = {str(k): max(0, int(v)) for k, v in raw["interaction_counts"].items() if k in DIORAMA_CATALOG}
            raw_poster = raw.get("poster_asset_url")
            if isinstance(raw_poster, str) and raw_poster.startswith("/assets/posters/") and ".." not in raw_poster:
                self.poster_asset_url = raw_poster
                self.poster_hash = str(raw.get("poster_hash") or "")
            else:
                self.poster_asset_url = None
                self.poster_hash = ""
        except Exception as exc:
            sys.stderr.write(f"[DioramaState] Load error: {exc}\n")


class DioramaController(QObject):
    """Bridges diorama_state.json, Three.js diorama_manager.js, and autonomous pet interactions."""

    state_changed = pyqtSignal()

    def __init__(
        self,
        store: DioramaStateStore,
        world_store: PetWorldStateStore,
        event_bus: Optional[GameEventBus] = None,
        ppong_win: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.world_store = world_store
        self.event_bus = event_bus
        self.ppong_win = ppong_win

        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.timeout.connect(self._on_auto_interact_tick)
        self._schedule_next_auto()

        QTimer.singleShot(1400, self.sync_to_js)

    def _schedule_next_auto(self) -> None:
        self._auto_timer.start(random.randint(95, 150) * 1000)

    def _on_auto_interact_tick(self) -> None:
        self._schedule_next_auto()
        p = self.ppong_win
        if p is None or not p.isVisible() or not getattr(p, "_web_ready", False):
            return
        if getattr(getattr(p, "rpg_state", None), "zen_mode", False):
            return
        if getattr(getattr(p, "_state", None), "name", "") != "IDLE":
            return
        if hasattr(p, "is_action_busy") and p.is_action_busy(include_locomotion=True):
            return
        self.trigger_interaction(item_id=None, manual=False)

    def sync_to_js(self) -> None:
        p = self.ppong_win
        if p is None or not getattr(p, "_web_ready", False):
            return
        persona = self.world_store.dominant_personality()
        payload = json.dumps(
            {
                "placed_items": list(self.store.placed_items),
                "personality": persona,
            },
            ensure_ascii=False,
        )
        p._run_js(
            f"if (typeof window.syncDioramaState === 'function') window.syncDioramaState({payload}); "
            f"if (typeof window.setPersonalityVisual === 'function') window.setPersonalityVisual({json.dumps(persona)});"
        )
        if self.store.poster_asset_url:
            poster_js = json.dumps(self.store.poster_asset_url, ensure_ascii=False)
            p._run_js(
                f"if (typeof window.setPosterImage === 'function') window.setPosterImage({poster_js}, true);"
            )

    def apply_custom_poster(
        self,
        image_path: Union[str, Path],
        posters_dir: Optional[Path] = None,
    ) -> str:
        """Applies and persists a local custom poster image on the 3D corner frame."""
        url = self.store.apply_custom_poster(image_path, posters_dir=posters_dir)
        self.sync_to_js()
        self.state_changed.emit()
        return url

    def get_poster_asset_url(self) -> Optional[str]:
        return self.store.get_poster_asset_url()

    def clear_custom_poster(self) -> None:
        self.store.clear_custom_poster()
        p = self.ppong_win
        if p is not None and getattr(p, "_web_ready", False):
            p._run_js("if (typeof window.setPosterImage === 'function') window.setPosterImage('', false);")
        self.state_changed.emit()

    def unlock_item(self, item_id: str, currency: str = "blueprints") -> tuple[bool, str]:
        ok, msg = self.store.unlock_item(item_id, currency=currency, world_store=self.world_store)
        if ok:
            self.sync_to_js()
            if self.event_bus is not None:
                self.event_bus.publish("diorama.unlocked", {"item_id": item_id})
            self.state_changed.emit()
        return ok, msg

    def toggle_place(self, item_id: str) -> tuple[bool, str]:
        if self.store.is_placed(item_id):
            ok, msg = self.store.recall_item(item_id)
        else:
            ok, msg = self.store.place_item(item_id)
        if ok:
            self.sync_to_js()
            if self.event_bus is not None:
                self.event_bus.publish("diorama.placed_changed", {"placed": list(self.store.placed_items)})
            self.state_changed.emit()
        return ok, msg

    def trigger_interaction(
        self,
        item_id: Optional[str] = None,
        manual: bool = False,
        duration_sec: Optional[float] = None,
    ) -> tuple[bool, str]:
        if not self.store.placed_items:
            return False, "먼저 코너에 디오라마 가구를 배치해 주세요!"
        if item_id and item_id not in self.store.placed_items:
            return False, "배치된 가구만 상호작용할 수 있어요."
        chosen = item_id or random.choice(self.store.placed_items)
        spec = DIORAMA_CATALOG.get(chosen, {})
        self.store.record_interaction(chosen)
        self.sync_to_js()

        p = self.ppong_win
        if p is not None and getattr(p, "_web_ready", False):
            dur_arg = f", {float(duration_sec)}" if duration_sec else ""
            p._run_js(
                f"if (typeof window.interactWithDiorama === 'function') "
                f"window.interactWithDiorama({json.dumps(chosen)}{dur_arg});"
            )
            is_zen = bool(getattr(getattr(p, "rpg_state", None), "zen_mode", False))
            if (manual or random.random() < 0.55) and not is_zen and p.isVisible():
                p.speech_bubble.show_message(str(spec.get("speech", f"{spec.get('name', chosen)} 이용 중!")), duration_ms=3600)

        if self.event_bus is not None:
            self.event_bus.publish("diorama.interacted", {"item_id": chosen, "manual": manual})
        self.state_changed.emit()
        return True, f"{spec.get('icon', '🛋️')} [{spec.get('name', chosen)}] 상호작용 시작!"

    def stop(self) -> None:
        self._auto_timer.stop()


class DioramaWorkshopPopup(UnifiedPopupShell):
    """Cozy Tactile Twilight 3D Corner Diorama Workshop (AGENT_4 — REF 03)."""

    def __init__(
        self,
        controller: DioramaController,
        font_family: str = "Pretendard",
        always_on_top: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(
            title="3D 코너 디오라마 공방",
            icon_text="🛋️",
            show_currency=True,
            show_shield=False,
            accept_focus=False,
            always_on_top=always_on_top,
            font_family=font_family,
            parent=parent,
        )
        self._ctrl = controller
        self._slot_pills: list[QLabel] = []
        self.setFixedSize(468, 524)

        self._build_ui()
        self._ctrl.state_changed.connect(self.refresh_ui)
        self.refresh_ui()
        self.hide()

    def _build_ui(self) -> None:
        # Top 4-Corner Slot Occupancy Bar (REF 03)
        slot_bar = QFrame(self._shell_card)
        slot_bar.setProperty("surface", "card")
        slot_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        slay = QHBoxLayout(slot_bar)
        slay.setContentsMargins(10, 8, 10, 8)
        slay.setSpacing(6)

        self._wallet_lbl = QLabel("배치 0/4", slot_bar)
        self._wallet_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px; font-weight: 800; background: transparent;")
        slay.addWidget(self._wallet_lbl)

        for _ in range(MAX_PLACED_DIORAMA_ITEMS):
            pill = QLabel("빈 슬롯", slot_bar)
            pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pill.setMinimumHeight(26)
            self._slot_pills.append(pill)
            slay.addWidget(pill, 1)
        self.body_layout.addWidget(slot_bar)

        # Scrollable 2-Column Furniture Card Grid (3 visual states: Placed Gold / Owned Sky / Locked Slate)
        scroll = QScrollArea(self._shell_card)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list_host = QWidget()
        self._list_host.setObjectName("DioramaListHost")
        self._list_host.setStyleSheet("QWidget#DioramaListHost { background: transparent; }")
        self._grid_lay = QGridLayout(self._list_host)
        self._grid_lay.setContentsMargins(0, 0, 4, 0)
        self._grid_lay.setSpacing(8)
        scroll.setWidget(self._list_host)
        self.body_layout.addWidget(scroll, 1)

        self._feedback_lbl = QLabel("코너 슬롯 최대 4개에 배치하면 펫이 직접 다가가서 상호작용해요.", self._shell_card)
        self._feedback_lbl.setWordWrap(True)
        self._feedback_lbl.setStyleSheet(
            "background: #1E293B; color: #CBD5E1; border: 1px solid rgba(255,255,255,0.08); "
            "border-radius: 10px; padding: 7px 10px; font-size: 12px; font-weight: 600;"
        )
        self.body_layout.addWidget(self._feedback_lbl)

    def _set_feedback(self, msg: str) -> None:
        self._feedback_lbl.setText(msg)

    def refresh_ui(self) -> None:
        ws = self._ctrl.world_store
        st = self._ctrl.store
        self.currency_bar.update_wallet(
            WalletSnapshot(gold=int(getattr(ws, "gold", 0)), star_shards=int(ws.star_shards), blueprints=int(ws.blueprints))
        )
        self._wallet_lbl.setText(f"슬롯 {len(st.placed_items)}/{MAX_PLACED_DIORAMA_ITEMS}")

        short_slot_names = {
            "plush_cushion": "방석",
            "cozy_hammock": "해먹",
            "espresso_station": "커피머신",
            "corner_telescope": "망원경",
            "watering_planter": "화분",
            "starlight_lamp": "별램프",
            "mini_study_desk": "책상",
            "fishing_pond": "연못",
        }
        # Update 4-slot occupancy bar pills
        for i, pill in enumerate(self._slot_pills):
            if i < len(st.placed_items):
                iid = st.placed_items[i]
                spec = DIORAMA_CATALOG.get(iid, {})
                short_name = short_slot_names.get(iid, str(spec.get("name", iid)).split()[-1][:5])
                pill.setText(f"{spec.get('icon', '🛋️')} {short_name}")
                pill.setStyleSheet(
                    "background: #2E2A1E; color: #FEF08A; border: 1px solid #FBBF24; "
                    "border-radius: 8px; padding: 3px 6px; font-size: 11.5px; font-weight: 800;"
                )
            else:
                pill.setText("빈 슬롯")
                pill.setStyleSheet(
                    "background: #283548; color: #94A3B8; border: 1px dashed #475569; "
                    "border-radius: 8px; padding: 3px 6px; font-size: 11.5px; font-weight: 600;"
                )

        while self._grid_lay.count():
            item = self._grid_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        for idx, (item_id, spec) in enumerate(DIORAMA_CATALOG.items()):
            unlocked = st.is_unlocked(item_id)
            placed = st.is_placed(item_id)

            card = QFrame(self._list_host)
            card.setObjectName("DioramaCard")
            card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            card.setMinimumHeight(168)
            if placed:
                card.setStyleSheet("QFrame#DioramaCard { background: #2E2A1E; border: 2px solid #FBBF24; border-radius: 13px; }")
            elif unlocked:
                card.setStyleSheet("QFrame#DioramaCard { background: #1E293B; border: 2px solid #38BDF8; border-radius: 13px; }")
            else:
                card.setStyleSheet("QFrame#DioramaCard { background: #1E293B; border: 1px solid rgba(255,255,255,0.10); border-radius: 13px; }")

            lay = QVBoxLayout(card)
            lay.setContentsMargins(10, 10, 10, 10)
            lay.setSpacing(6)

            hdr = QHBoxLayout()
            hdr.setSpacing(6)
            ico = QLabel(str(spec["icon"]), card)
            ico.setFixedSize(34, 34)
            ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ico.setStyleSheet("background: #283548; border-radius: 9px; font-size: 18px; border: none;")
            hdr.addWidget(ico)

            name_lbl = QLabel(str(spec["name"]), card)
            name_lbl.setWordWrap(True)
            name_lbl.setStyleSheet("color: #F8FAFC; font-size: 12.5px; font-weight: 800; background: transparent; border: none;")
            hdr.addWidget(name_lbl, 1)
            lay.addLayout(hdr)

            desc_lbl = QLabel(str(spec["desc"]), card)
            desc_lbl.setWordWrap(True)
            desc_lbl.setMinimumHeight(48)
            desc_lbl.setStyleSheet("color: #CBD5E1; font-size: 11.5px; background: transparent; border: none;")
            lay.addWidget(desc_lbl)

            act_row = QHBoxLayout()
            act_row.setSpacing(6)
            if not unlocked:
                bp_c = int(spec.get("cost_blueprints", 1))
                sh_c = int(spec.get("cost_shards", 1))
                if bp_c > 0:
                    b1 = QPushButton(f"📜 {bp_c} 해금", card)
                    b1.setProperty("variant", "secondary")
                    b1.setMinimumHeight(42)
                    b1.setCursor(Qt.CursorShape.PointingHandCursor)
                    b1.clicked.connect(lambda _c=False, iid=item_id: self._on_unlock(iid, "blueprints"))
                    act_row.addWidget(b1, 1)
                b2 = QPushButton(f"✨ {sh_c} 해금", card)
                b2.setProperty("variant", "secondary")
                b2.setMinimumHeight(42)
                b2.setCursor(Qt.CursorShape.PointingHandCursor)
                b2.clicked.connect(lambda _c=False, iid=item_id: self._on_unlock(iid, "star_shards"))
                act_row.addWidget(b2, 1)
            elif placed:
                b_use = QPushButton("▶ 사용", card)
                b_use.setProperty("variant", "amber")
                b_use.setMinimumHeight(42)
                b_use.setCursor(Qt.CursorShape.PointingHandCursor)
                b_use.clicked.connect(lambda _c=False, iid=item_id: self._on_use(iid))
                act_row.addWidget(b_use, 2)

                b_recall = QPushButton("회수", card)
                b_recall.setProperty("variant", "secondary")
                b_recall.setMinimumHeight(42)
                b_recall.setCursor(Qt.CursorShape.PointingHandCursor)
                b_recall.clicked.connect(lambda _c=False, iid=item_id: self._on_toggle_place(iid))
                act_row.addWidget(b_recall, 1)
            else:
                b_place = QPushButton("배치", card)
                b_place.setProperty("variant", "sky")
                b_place.setMinimumHeight(42)
                b_place.setCursor(Qt.CursorShape.PointingHandCursor)
                b_place.clicked.connect(lambda _c=False, iid=item_id: self._on_toggle_place(iid))
                act_row.addWidget(b_place, 1)

            lay.addLayout(act_row)
            self._grid_lay.addWidget(card, idx // 2, idx % 2)

    def _on_unlock(self, item_id: str, currency: str) -> None:
        _ok, msg = self._ctrl.unlock_item(item_id, currency=currency)
        self._set_feedback(msg)
        self.refresh_ui()

    def _on_toggle_place(self, item_id: str) -> None:
        _ok, msg = self._ctrl.toggle_place(item_id)
        self._set_feedback(msg)
        self.refresh_ui()

    def _on_use(self, item_id: str) -> None:
        _ok, msg = self._ctrl.trigger_interaction(item_id, manual=True)
        self._set_feedback(msg)

    def show_near_pet(self, pet_geom: QRect) -> None:
        self.refresh_ui()
        screen = QGuiApplication.screenAt(pet_geom.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        x = pet_geom.right() + 10
        if x + self.width() > avail.right() - 8:
            x = max(avail.left() + 8, pet_geom.left() - self.width() - 10)
        y = max(avail.top() + 8, min(avail.bottom() - self.height() - 8, pet_geom.center().y() - self.height() // 2))
        self.move(QPoint(x, y))
        self.show()
        self.raise_()
