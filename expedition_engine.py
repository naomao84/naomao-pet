"""Zero-friction 30-second expedition dispatcher & lightweight popup UI (`expedition_engine.py`)."""

from __future__ import annotations

import os
import random
import time
from typing import Any, Optional

from PyQt6.QtCore import QObject, QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QGuiApplication, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.state import CAMP_PROP_CATALOG
from game_event_bus import GameEventBus, PetWorldStateStore
from ui.components.popup_shell import UnifiedPopupShell

MAX_DAILY_EXPEDITIONS = 3

PERSONA_EXPEDITION_LOG_TEMPLATES: dict[str, str] = {
    "balanced": "{base}",
    "archivist": "[탐사 보고] {zone} 구역 정밀 채집 완료 — {base} (도감 색인 등재 📚)",
    "dreamer": "구름빛 산책길 너머 {zone}에서 {base} 달빛 여운을 품고 돌아왔어요 🌙",
    "caffeine": "초고속 풀악셀 탐험!! {zone} 돌파 완료 — {base} ☕⚡",
    "clockout_guardian": "[칼퇴 보급 작전] 정시 퇴근 사수용으로 {zone}에서 {base} 안전 확보! ⏰",
}


def format_expedition_log_for_persona(
    zone_name: str,
    base_line: str,
    persona_key: str,
    synergy_tag: str = "",
    hint_line: str = "",
) -> str:
    tmpl = PERSONA_EXPEDITION_LOG_TEMPLATES.get(persona_key, "{base}")
    out = tmpl.format(zone=zone_name, base=base_line)
    if synergy_tag:
        out = f"{out} {synergy_tag}"
    if hint_line:
        out = f"{out} (힌트: {hint_line})"
    return out

EXPEDITION_ZONES: dict[str, dict[str, Any]] = {
    "misty_pantry": {
        "name": "안개 낀 탕비실",
        "tag": "[간식/기분↑]",
        "icon": "☕",
        "duration_sec": 900,
        "rewards": {
            "snacks": 1,
            "mood_boost": 8,
            "gold": 45,
            "star_shards": 1,
            "trait_xp": {"cheerful": 15},
            "personality_delta": {"caffeine": 12, "clockout_guardian": 3},
            "pet_xp": 20,
        },
        "logs": [
            "안개 낀 탕비실 찬장에서 따끈한 별쿠키와 허브티 티백을 챙겨 돌아왔어요!",
            "탕비실 에스프레소 머신 옆에서 달콤한 마카롱 한 상자를 발견했어요!",
            "보온병 김이 피어오르는 탕비실에서 기분 전환 간식을 한아름 안고 왔어요!",
            "조용한 탕비실 다과 바구니에서 반짝이는 설탕 별사탕을 나눠 받았어요!",
        ],
    },
    "ancient_archive": {
        "name": "고대 도면 서고",
        "tag": "[디오라마 설계도↑]",
        "icon": "📜",
        "duration_sec": 1200,
        "rewards": {
            "blueprints": 1,
            "star_shards": 1,
            "gold": 50,
            "trait_xp": {"curious": 18},
            "personality_delta": {"archivist": 12, "dreamer": 4},
            "pet_xp": 25,
        },
        "logs": [
            "고대 도면 서고 책갈피 사이에서 정원 디오라마 설계도와 별조각을 발견했어요!",
            "먼지 쌓인 제도판 아래서 아기자기한 쉼터 소품 설계도를 찾아냈어요!",
            "서고 사서 부엉이의 안내로 희귀한 미니어처 건축 스케치를 복사해 왔어요!",
            "오래된 양피지 도면 통 속에서 반짝이는 설계 조각 한 장을 건졌어요!",
        ],
    },
    "clockout_forest": {
        "name": "칼퇴의 숲",
        "tag": "[성격 특성 경험치↑]",
        "icon": "🌲",
        "duration_sec": 1500,
        "rewards": {
            "trait_xp": {"calm": 22, "cheerful": 12},
            "personality_delta": {"clockout_guardian": 12, "dreamer": 4},
            "pet_xp": 40,
            "gold": 55,
            "star_shards": 1,
        },
        "logs": [
            "칼퇴의 숲 오솔길을 산책하며 맑은 솔향기와 차분한 성격 경험치를 채워왔어요!",
            "해질녘 칼퇴의 숲 그루터기에서 명상하며 마음의 여유를 얻어왔어요!",
            "산바람이 부는 숲속 쉼터에서 다람쥐와 인사하며 특유의 다정함이 자랐어요!",
            "노을 진 칼퇴의 숲 계곡물 소리를 들으며 기분 좋은 성장을 이루었어요!",
        ],
    },
}


class ExpeditionEngine(QObject):
    """Manages 1~3 daily background expeditions with zero-CPU idle overhead."""

    state_changed = pyqtSignal()
    expedition_completed = pyqtSignal(dict)

    def __init__(
        self,
        world_store: PetWorldStateStore,
        event_bus: Optional[GameEventBus] = None,
        ppong_win: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.world_store = world_store
        self.event_bus = event_bus
        self.ppong_win = ppong_win

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)

        self.ensure_today()
        if self.is_active():
            if not self.check_completion():
                self._tick_timer.start()

    def ensure_today(self) -> None:
        if self.world_store.ensure_today():
            self.world_store.save()

    def daily_count(self) -> int:
        self.ensure_today()
        return max(0, int(self.world_store.expedition.get("daily_count", 0)))

    def remaining_today(self) -> int:
        return max(0, MAX_DAILY_EXPEDITIONS - self.daily_count())

    def active_expedition(self) -> Optional[dict[str, Any]]:
        act = self.world_store.expedition.get("active")
        return dict(act) if isinstance(act, dict) else None

    def is_active(self) -> bool:
        return self.active_expedition() is not None

    def remaining_sec(self, now_ts: Optional[float] = None) -> float:
        act = self.active_expedition()
        if not act:
            return 0.0
        ts = float(time.time() if now_ts is None else now_ts)
        return max(0.0, float(act.get("ends_at", 0.0)) - ts)

    def recent_logs(self) -> list[dict[str, Any]]:
        logs = self.world_store.expedition.get("logs", [])
        return [dict(x) for x in logs if isinstance(x, dict)]

    def start_expedition(
        self,
        zone_id: str,
        duration_override_sec: Optional[float] = None,
        now_ts: Optional[float] = None,
    ) -> tuple[bool, dict[str, Any]]:
        self.ensure_today()
        if zone_id not in EXPEDITION_ZONES:
            return False, {"message": "알 수 없는 탐험지예요."}
        if self.is_active():
            rem = int(round(self.remaining_sec(now_ts)))
            return False, {"message": f"이미 탐험이 진행 중이에요! ({rem}초 남음)"}
        if self.remaining_today() <= 0:
            return False, {"message": f"오늘 탐험 {MAX_DAILY_EXPEDITIONS}회를 모두 완료했어요! 내일 다시 출발해요."}

        zone = EXPEDITION_ZONES[zone_id]
        env_fast = os.environ.get("MINIPET_FAST_EXPEDITION_SEC", "").strip()
        if duration_override_sec is not None and float(duration_override_sec) > 0:
            dur = float(duration_override_sec)
        elif env_fast:
            try:
                dur = max(0.05, float(env_fast))
            except ValueError:
                dur = float(zone["duration_sec"])
        else:
            dur = float(zone["duration_sec"])
            speed_pct = self._resolve_expedition_speed_pct()
            if speed_pct > 0.0:
                from gacha.functional import apply_expedition_duration_cap
                dur = apply_expedition_duration_cap(dur, speed_pct)

        ts = float(time.time() if now_ts is None else now_ts)
        active_rec = {
            "zone_id": zone_id,
            "zone_name": zone["name"],
            "zone_icon": zone["icon"],
            "started_at": ts,
            "duration_sec": dur,
            "ends_at": ts + dur,
        }
        self.world_store.expedition["daily_count"] = self.daily_count() + 1
        self.world_store.expedition["active"] = active_rec
        self.world_store.save()

        if not self._tick_timer.isActive():
            self._tick_timer.start()

        if self.event_bus is not None:
            self.event_bus.publish("expedition.started", active_rec)
        self.state_changed.emit()

        if self.ppong_win is not None and self.ppong_win.isVisible() and not self._is_zen():
            self.ppong_win.speech_bubble.show_message(
                f"{zone['icon']} [{zone['name']}] 탐험 출발! 조용히 다녀올게요~ ({self._fmt_dur(dur)})",
                duration_ms=3000,
            )
        return True, active_rec

    def _on_tick(self) -> None:
        if not self.is_active():
            self._tick_timer.stop()
            return
        if not self.check_completion():
            self.state_changed.emit()

    def check_completion(self, now_ts: Optional[float] = None) -> Optional[dict[str, Any]]:
        act = self.active_expedition()
        if not act:
            return None
        ts = float(time.time() if now_ts is None else now_ts)
        if ts >= float(act.get("ends_at", 0.0)):
            return self._complete_active_expedition(ts)
        return None

    def _resolve_expedition_speed_pct(self) -> float:
        amb = getattr(self.world_store, "_ambient_state", None)
        override = getattr(self.world_store, "buff_expedition_speed_pct", None)
        if override is None and amb is not None:
            override = getattr(amb, "buff_expedition_speed_pct", None)
        if override is not None:
            return max(0.0, float(override))
        if amb is None:
            return 0.0
        try:
            from gacha.functional import compute_qol_passives
            qol = compute_qol_passives(amb, world_store=self.world_store)
            return float(qol.get("expedition_speed_pct", 0.0))
        except Exception:
            return 0.0

    def _complete_active_expedition(self, now_ts: float) -> dict[str, Any]:
        self._tick_timer.stop()
        act = self.active_expedition() or {}
        zone_id = str(act.get("zone_id", "misty_pantry"))
        zone = EXPEDITION_ZONES.get(zone_id, EXPEDITION_ZONES["misty_pantry"])
        rew = dict(zone.get("rewards", {}))

        amb = getattr(self.world_store, "_ambient_state", None)
        diorama_store = getattr(getattr(self.ppong_win, "diorama_controller", None), "store", None) if self.ppong_win is not None else None
        active_synergies: list[dict[str, Any]] = []
        codex_pct = 0.0
        synergy_tag = ""
        codex_hint_text = ""

        if amb is not None:
            try:
                from gacha.codex import CollectionCodexService
                from gacha.functional import compute_qol_passives
                from gacha.recycle import get_awakening_bonuses
                from gacha.synergy import (
                    evaluate_from_state,
                    format_synergy_expedition_tag,
                    get_synergy_expedition_bonus,
                )

                codex_svc = CollectionCodexService()
                codex_summary = codex_svc.get_summary(amb, diorama_store=diorama_store, world_store=self.world_store)
                codex_pct = float(codex_summary.get("pct", 0.0))
                codex_buffs = codex_summary.get("active_buffs") or {}
                awake_bonuses = get_awakening_bonuses(amb)
                qol_passives = compute_qol_passives(amb, world_store=self.world_store, diorama_store=diorama_store)
                active_synergies = evaluate_from_state(amb, diorama_store=diorama_store)
                syn_bonus = get_synergy_expedition_bonus(active_synergies, zone_id)

                # Apply capped gold & expedition multipliers
                gold_mult = 1.0 + float(codex_buffs.get("gold_bonus_pct", 0.0)) + float(awake_bonuses.get("expedition_pct", 0.0))
                if rew.get("gold"):
                    rew["gold"] = int(round(int(rew["gold"]) * gold_mult))

                # Bonus star_shards roll (capped at 30% + synergy/codex)
                shard_prob = min(
                    0.55,
                    float(qol_passives.get("expedition_shard_bonus_prob", 0.0))
                    + float(codex_buffs.get("expedition_shard_bonus_pct", 0.0))
                    + float(syn_bonus.get("extra_shard_prob", 0.0)),
                )
                if shard_prob > 0.0 and random.random() < shard_prob:
                    rew["star_shards"] = int(rew.get("star_shards", 0)) + 1

                # Archivist set synergy blueprint bonus on ancient_archive
                bp_prob = float(syn_bonus.get("extra_blueprint_prob", 0.0))
                if bp_prob > 0.0 and random.random() < bp_prob:
                    rew["blueprints"] = int(rew.get("blueprints", 0)) + 1

                synergy_tag = format_synergy_expedition_tag(active_synergies, zone_id, codex_pct=codex_pct)
                if random.random() < 0.40:
                    hint_obj = codex_svc.pick_unowned_hint(amb, diorama_store=diorama_store, zone_id=zone_id)
                    if hint_obj:
                        codex_hint_text = str(hint_obj.get("hint", ""))
            except Exception:
                pass

        self.world_store.expedition["active"] = None
        self.world_store.add_rewards(
            star_shards=int(rew.get("star_shards", 0)),
            gold=int(rew.get("gold", 0)),
            blueprints=int(rew.get("blueprints", 0)),
            snacks=int(rew.get("snacks", 0)),
            mood_boost=int(rew.get("mood_boost", 0)),
            trait_xp=rew.get("trait_xp"),
            pet_xp=int(rew.get("pet_xp", 0)),
        )
        p_delta = rew.get("personality_delta")
        if isinstance(p_delta, dict) and hasattr(self.world_store, "add_personality_points"):
            self.world_store.add_personality_points(p_delta, source=f"expedition:{zone_id}")

        persona_key = (
            self.world_store.dominant_personality()
            if hasattr(self.world_store, "dominant_personality")
            else "balanced"
        )

        unlocked_prop_name = ""
        if zone_id == "ancient_archive" and amb is not None and (self.world_store.blueprints % 2 == 0):
            locked_props = [pk for pk in CAMP_PROP_CATALOG if pk not in getattr(amb, "unlocked_props", [])]
            if locked_props:
                pick_prop = random.choice(locked_props)
                if amb.unlock_prop(pick_prop, auto_activate=True):
                    amb.save()
                    unlocked_prop_name = CAMP_PROP_CATALOG[pick_prop]["name"]

        base_line = random.choice(zone["logs"])
        one_line = format_expedition_log_for_persona(
            zone["name"],
            base_line,
            persona_key,
            synergy_tag=synergy_tag,
            hint_line=codex_hint_text,
        )
        parts: list[str] = []
        if rew.get("snacks"):
            parts.append(f"간식 +{rew['snacks']}")
        if rew.get("mood_boost"):
            parts.append(f"기분 +{rew['mood_boost']}")
        if rew.get("blueprints"):
            parts.append(f"설계도 +{rew['blueprints']}")
        if unlocked_prop_name:
            parts.append(f"소품 [{unlocked_prop_name}] 해금!")
        if rew.get("trait_xp"):
            txp = sum(int(v) for v in rew["trait_xp"].values())
            parts.append(f"특성XP +{txp}")
        if rew.get("star_shards"):
            parts.append(f"별조각 +{rew['star_shards']}")
        if rew.get("gold"):
            parts.append(f"+{rew['gold']}G")
        rewards_summary = " · ".join(parts)

        entry = {
            "date": self.world_store.date,
            "time": time.strftime("%H:%M", time.localtime(now_ts)),
            "zone_id": zone_id,
            "zone_name": zone["name"],
            "zone_icon": zone["icon"],
            "persona": persona_key,
            "one_line_log": one_line,
            "rewards_summary": rewards_summary,
            "unlocked_prop": unlocked_prop_name,
            "active_synergies": [s["id"] for s in active_synergies],
            "codex_hint": codex_hint_text,
        }
        logs = list(self.world_store.expedition.get("logs", []))
        logs.append(entry)
        self.world_store.expedition["logs"] = logs[-30:]
        self.world_store.save()

        if self.event_bus is not None:
            self.event_bus.publish("expedition.completed", entry)
        self.expedition_completed.emit(entry)
        self.state_changed.emit()

        if self.ppong_win is not None:
            if hasattr(self.ppong_win, "_sync_rpg_to_js"):
                self.ppong_win._sync_rpg_to_js()
            if hasattr(self.ppong_win, "rpg_hub") and self.ppong_win.rpg_hub.isVisible():
                self.ppong_win.rpg_hub.refresh_ui()
            if self.ppong_win.isVisible() and not self._is_zen():
                self.ppong_win.speech_bubble.show_message(
                    f"{zone['icon']} [{zone['name']} 탐험 완료!]\n{one_line}\n🎁 {rewards_summary}",
                    duration_ms=4800,
                )
        return entry

    def _is_zen(self) -> bool:
        if self.ppong_win is None:
            return False
        coord = getattr(self.ppong_win, "coordinator", None)
        if coord is not None and hasattr(coord, "is_focus_active") and coord.is_focus_active():
            return True
        return bool(
            getattr(getattr(self.ppong_win, "rpg_state", None), "zen_mode", False)
            or getattr(getattr(self.ppong_win, "_prefs", None), "zen_mode", False)
        )

    @staticmethod
    def _fmt_dur(sec: float) -> str:
        s = max(0, int(round(sec)))
        mm, ss = divmod(s, 60)
        if mm > 0:
            return f"{mm}분 {ss:02d}초" if ss else f"{mm}분"
        return f"{ss}초"

    def stop(self) -> None:
        self._tick_timer.stop()


class ExpeditionPopupWidget(UnifiedPopupShell):
    """Cozy Tactile Twilight 30-second expedition dispatcher popup (AGENT_4 — REF 03)."""

    def __init__(
        self,
        engine: ExpeditionEngine,
        font_family: str = "Pretendard",
        always_on_top: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(
            title="30초 탐험 파견",
            icon_text="🧭",
            show_currency=False,
            show_shield=False,
            accept_focus=False,
            always_on_top=always_on_top,
            font_family=font_family,
            parent=parent,
        )
        self._engine = engine
        self._zone_buttons: dict[str, QPushButton] = {}
        self.setFixedWidth(404)

        self._build_ui()
        self._engine.state_changed.connect(self.refresh_ui)
        self.refresh_ui()
        self.hide()

    def _build_ui(self) -> None:
        # Top Dot Quota Row (오늘 파견 ●●○ 2/3)
        quota_row = QHBoxLayout()
        quota_row.setContentsMargins(2, 0, 2, 0)
        quota_row.setSpacing(8)
        self._quota_lbl = QLabel("오늘 파견 ●●● 3/3", self._shell_card)
        self._quota_lbl.setStyleSheet("color: #CBD5E1; font-size: 12.5px; font-weight: 800; background: transparent;")
        quota_row.addWidget(self._quota_lbl, 1)

        self._status_lbl = QLabel("", self._shell_card)
        self._status_lbl.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: 700; background: transparent;")
        quota_row.addWidget(self._status_lbl)
        self.body_layout.addLayout(quota_row)

        # 3 Horizontal Mission Cards (Level 1/2 Elevated Slots + 42px Emerald 출발 Bevel Button)
        zone_accents = {
            "misty_pantry": ("☕ 카페인 · 간식", "#FBBF24"),
            "blueprint_archive": ("📜 설계도↑ · 기록가", "#38BDF8"),
            "clockout_forest": ("✨ 성격XP↑ · 칼퇴", "#34D399"),
        }
        for zid, zinfo in EXPEDITION_ZONES.items():
            mins = max(1, int(round(float(zinfo["duration_sec"]) / 60.0)))
            card = QFrame(self._shell_card)
            card.setProperty("surface", "card")
            card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            card.setMinimumHeight(64)
            clay = QHBoxLayout(card)
            clay.setContentsMargins(12, 10, 12, 10)
            clay.setSpacing(10)

            ico = QLabel(str(zinfo["icon"]), card)
            ico.setFixedSize(40, 40)
            ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ico.setStyleSheet(
                "background: #283548; border: 1px solid rgba(255,255,255,0.10); border-radius: 10px; font-size: 20px;"
            )
            clay.addWidget(ico)

            tag_txt, tag_col = zone_accents.get(zid, (str(zinfo["tag"]), "#CBD5E1"))
            info = QLabel(
                f"<b>{zinfo['name']}</b><br>"
                f"<span style='color:#CBD5E1;font-size:12px;'>{mins}분 · </span>"
                f"<span style='color:{tag_col};font-size:12px;font-weight:700;'>{tag_txt}</span>",
                card,
            )
            info.setStyleSheet("color: #F8FAFC; font-size: 13px; background: transparent;")
            clay.addWidget(info, 1)

            btn = QPushButton("출발", card)
            btn.setProperty("variant", "emerald")
            btn.setMinimumHeight(42)
            btn.setMinimumWidth(78)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _chk=False, z=zid: self._on_zone_clicked(z))
            self._zone_buttons[zid] = btn
            clay.addWidget(btn)
            self.body_layout.addWidget(card)

        self._log_lbl = QLabel("📝 완료된 탐험이 1줄 기록으로 차곡차곡 쌓여요.", self._shell_card)
        self._log_lbl.setWordWrap(True)
        self._log_lbl.setStyleSheet(
            "background: #1E293B; color: #CBD5E1; border: 1px solid rgba(255,255,255,0.08); "
            "border-radius: 10px; padding: 8px 10px; font-size: 12px; font-weight: 600;"
        )
        self.body_layout.addWidget(self._log_lbl)

    def _on_zone_clicked(self, zone_id: str) -> None:
        ok, _ = self._engine.start_expedition(zone_id)
        self.refresh_ui()
        if ok:
            QTimer.singleShot(900, self.hide)

    def refresh_ui(self) -> None:
        rem_cnt = self._engine.remaining_today()
        filled = "<span style='color:#34D399;'>●</span>" * max(0, rem_cnt)
        empty = "<span style='color:#475569;'>●</span>" * max(0, MAX_DAILY_EXPEDITIONS - rem_cnt)
        self._quota_lbl.setText(f"오늘 파견  {filled}{empty}  <b style='color:#F8FAFC;'>{rem_cnt}/{MAX_DAILY_EXPEDITIONS}</b>")
        act = self._engine.active_expedition()
        can_send = (act is None) and (rem_cnt > 0)

        if act is not None:
            rem_s = int(round(self._engine.remaining_sec()))
            mm, ss = divmod(max(0, rem_s), 60)
            self._status_lbl.setText(f"⏳ {act.get('zone_name', '')} {mm:02d}:{ss:02d}")
        elif rem_cnt <= 0:
            self._status_lbl.setText("🌙 오늘 파견 완료")
        else:
            self._status_lbl.setText("백그라운드 자동 진행")

        for btn in self._zone_buttons.values():
            btn.setEnabled(can_send)

        logs = self._engine.recent_logs()
        if logs:
            last = logs[-1]
            self._log_lbl.setText(
                f"📝 최근 ({last.get('time', '')}): {last.get('one_line_log', '')}\n"
                f"🎁 {last.get('rewards_summary', '')}"
            )
        else:
            self._log_lbl.setText("📝 완료된 탐험이 1줄 기록으로 차곡차곡 쌓여요.")
        self.adjustSize()

    def show_near_pet(self, pet_geom: QRect) -> None:
        self.refresh_ui()
        screen = QGuiApplication.screenAt(pet_geom.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)
        w = max(404, self.width())
        h = max(260, self.height())
        x = pet_geom.right() + 10
        if x + w > avail.right() - 8:
            x = max(avail.left() + 8, pet_geom.left() - w - 10)
        y = max(avail.top() + 8, min(avail.bottom() - h - 8, pet_geom.center().y() - h // 2))
        self.move(QPoint(x, y))
        self.show()
        self.raise_()
