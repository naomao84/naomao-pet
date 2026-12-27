"""On-demand 15~30 second micro-toys with 1-click tactile micro-agency & personal best records."""

from __future__ import annotations

import random
from typing import Any, Optional

from PyQt6.QtCore import QObject, QTimer

from core.state import AmbientCompanionState, PetState

MICRO_TOY_CATALOG: dict[str, dict[str, Any]] = {
    "toy_fetch_ball": {
        "title": "⚽ 공 던져 물어오기",
        "duration_ms": 15500,
        "speech": "🎮 [15초 공던지기] 바탕화면 아무 곳이나 클릭하거나 아래 버튼을 눌러 공을 던져주세요! (신기록 보상: +25G · ✨별조각+1)",
        "chip": "⚽ 공 멀리 던지기! (클릭 연타)",
    },
    "toy_paper_plane": {
        "title": "✈️ 종이비행기 날리기",
        "duration_ms": 15000,
        "speech": "🎮 [15초 종이비행기] 아래 [바람 불어주기] 버튼을 여러 번 눌러 비행기를 높이 날려보세요! (신기록 보상: +25G · ✨별조각+1)",
        "chip": "🌬️ 후우~ 바람 불어주기!",
    },
    "toy_craft_prop": {
        "title": "✨ 별조각 아이템 교환",
        "duration_ms": 15000,
        "speech": "✨ 별조각 3개로 아직 없는 가장 높은 등급의 모자·소품을 100% 만들어 드려요!",
        "chip": "",
    },
    "toy_dash_challenge": {
        "title": "🏃 15초 응원 달리기",
        "duration_ms": 16000,
        "speech": "🎮 [15초 응원 달리기] 아래 [응원 클릭] 버튼을 연타해 최고 속도 신기록에 도전해 보세요! (신기록 보상: +25G · ✨별조각+1)",
        "chip": "⚡ 전력 질주 응원 클릭!",
    },
}


class MicroToyDirector(QObject):
    """Launches lightweight 15~30s rest toys strictly on user demand with interactive micro-agency."""

    def __init__(self, state: AmbientCompanionState, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._state = state
        self._active_pet: Optional[Any] = None
        self._active_toy_key: str = ""
        self._session_score: int = 0
        self._finish_timer = QTimer(self)
        self._finish_timer.setSingleShot(True)
        self._finish_timer.timeout.connect(self._on_toy_finished)

    @property
    def active_toy_key(self) -> str:
        return self._active_toy_key

    @property
    def session_score(self) -> int:
        return self._session_score

    def _is_suppressed(self, pet: Optional[Any]) -> bool:
        if pet is None or not pet.isVisible():
            return True
        coord = getattr(pet, "coordinator", None)
        if coord is not None:
            if getattr(coord, "ghost_mode_active", False):
                return True
            pc = getattr(coord, "perch_controller", None)
            if pc is not None and pc.is_fullscreen_hidden():
                return True
        if getattr(self._state, "zen_mode", False):
            return True
        if getattr(getattr(pet, "rpg_state", None), "zen_mode", False):
            return True
        if getattr(getattr(pet, "_prefs", None), "zen_mode", False):
            return True
        return False

    def start_micro_toy(self, pet: Any, toy_key: str) -> bool:
        if toy_key not in MICRO_TOY_CATALOG or self._is_suppressed(pet):
            return False
        if self._finish_timer.isActive() or self._active_toy_key:
            self.stop_active_toy(cancelled=True)

        spec = MICRO_TOY_CATALOG[toy_key]
        duration_ms = int(spec["duration_ms"])
        coord = getattr(pet, "coordinator", None)
        if coord is not None and coord.is_minigame_active():
            coord._stop_minigame()

        pet.cancel_all_active_actions()
        pet._decision_timer.stop()
        pet._state = PetState.MICRO_TOY
        self._active_pet = pet
        self._active_toy_key = toy_key
        self._session_score = 1

        if getattr(pet, "_web_ready", False):
            pet._run_js("typeof window.setMicroToyActive === 'function' && window.setMicroToyActive(true);")

        if toy_key == "toy_paper_plane":
            pet._run_js("typeof window.playSoloAction === 'function' && window.playSoloAction('paper_plane');")
        elif toy_key == "toy_craft_prop":
            ok, msg = self._state.craft_random_unlock(shard_cost=3)
            if ok:
                pet._run_js("typeof window.playSoloAction === 'function' && window.playSoloAction('craft_prop');")
                if hasattr(pet, "sync_appearance_to_js"):
                    pet.sync_appearance_to_js()
                duration_ms = 4500
            else:
                pet.trigger_3d_action("Shy", emotion="sad")
                duration_ms = 1800
            pet.speech_bubble.show_message(msg, duration_ms=4200 if ok else 2600)
            if hasattr(pet, "ambient_hub") and pet.ambient_hub.isVisible():
                pet.ambient_hub.set_feedback(msg)
                pet.ambient_hub.refresh_ui()
        elif toy_key == "toy_fetch_ball":
            if coord is not None and hasattr(coord, "_sports_ball_widget"):
                ball = coord._sports_ball_widget
                ball.start_sport("soccer", always_on_top=pet._always_on_top)
                gx = pet._pos_x + pet.WINDOW_W * 0.5 + random.choice((-140.0, 140.0))
                gy = pet._pos_y + 380.0
                ball.move_ball(gx, gy - 55.0, gy + 28.0, 45.0, 0)
            pet.trigger_3d_action("Run", emotion="excited")
        elif toy_key == "toy_dash_challenge":
            pet.trigger_3d_action("Run", emotion="excited")

        if toy_key != "toy_craft_prop":
            chip_lbl = str(spec.get("chip", ""))
            replies = [(chip_lbl, "reply_toy_boost")] if chip_lbl else None
            pet.speech_bubble.show_message(str(spec["speech"]), duration_ms=5200, replies=replies)

        self._finish_timer.start(duration_ms)
        return True

    def interact_active_toy(self, global_pos: Optional[Any] = None) -> int:
        """Applies user 1-click tactile agency (ball re-throw, dash boost, wind gust) to the active toy."""
        pet = self._active_pet
        toy_key = self._active_toy_key
        if (
            pet is None
            or not toy_key
            or toy_key == "toy_craft_prop"
            or pet._state != PetState.MICRO_TOY
            or self._is_suppressed(pet)
        ):
            return 0

        self._session_score += 1
        score = self._session_score
        avail = pet._current_available_geometry()
        min_x = float(avail.left() + 20)
        max_x = float(max(avail.left() + 30, avail.right() - pet.WINDOW_W - 20))
        coord = getattr(pet, "coordinator", None)

        if toy_key == "toy_fetch_ball":
            if global_pos is not None and hasattr(global_pos, "x"):
                bx = float(max(avail.left() + 40, min(avail.right() - 40, global_pos.x())))
                by = float(max(avail.top() + 80, min(avail.bottom() - 40, global_pos.y())))
            else:
                bx = float(random.uniform(min_x + 80.0, max_x))
                by = float(pet._pos_y + 380.0)
            if coord is not None and hasattr(coord, "_sports_ball_widget"):
                coord._sports_ball_widget.move_ball(bx, by - 65.0, by + 24.0, score * 65.0, score)
            target_px = max(min_x, min(max_x, bx - pet.WINDOW_W * 0.5))
            pet._pos_x = pet._pos_x + (target_px - pet._pos_x) * 0.65
            pet._update_window_pos()
            pet.trigger_3d_action("Jump", emotion="excited")
            pet.speech_bubble.show_message(
                f"⚽ 나이스 캐치!! ({score}연속 물어오기 성공!) 💨",
                duration_ms=4000,
                replies=[("⚽ 한 번 더 멀리 던지기!", "reply_toy_boost")],
            )
        elif toy_key == "toy_dash_challenge":
            step = random.choice((-135.0, 135.0))
            next_x = pet._pos_x + step
            if next_x < min_x or next_x > max_x:
                next_x = max(min_x, min(max_x, pet._pos_x - step))
            pet._pos_x = next_x
            pet._update_window_pos()
            pet.trigger_3d_action("HappySpin" if score % 3 == 0 else "Run", emotion="excited")
            pet.speech_bubble.show_message(
                f"⚡ 응원 스퍼트 발동!! ({score}단 가속 질주!) 🏃💨",
                duration_ms=3800,
                replies=[("⚡ 스퍼트 응원 클릭!", "reply_toy_boost")],
            )
        elif toy_key == "toy_paper_plane":
            rem = self._finish_timer.remainingTime()
            if 0 < rem < 22000:
                self._finish_timer.start(min(24000, rem + 1500))
            pet.trigger_3d_action("WaveJump", emotion="happy")
            pet.speech_bubble.show_message(
                f"🌬️ 상승 기류 성공!! ({score}회 바람 부스트!) ✈️✨",
                duration_ms=4000,
                replies=[("🌬️ 후우~ 바람 불어주기!", "reply_toy_boost")],
            )

        return score

    def stop_active_toy(self, cancelled: bool = False) -> None:
        if self._finish_timer.isActive() or self._active_toy_key:
            self._finish_timer.stop()
            self._on_toy_finished(cancelled=cancelled)

    def _on_toy_finished(self, cancelled: bool = False) -> None:
        pet = self._active_pet
        toy_key = self._active_toy_key
        final_score = self._session_score
        self._active_pet = None
        self._active_toy_key = ""
        self._session_score = 0
        if pet is None:
            return
        coord = getattr(pet, "coordinator", None)
        if coord is not None and hasattr(coord, "_sports_ball_widget"):
            coord._sports_ball_widget.hide_ball()
        if getattr(pet, "_web_ready", False):
            pet._run_js(
                "typeof window.setMicroToyActive === 'function' && window.setMicroToyActive(false); "
                "typeof window.stopSoloAction === 'function' && window.stopSoloAction();"
            )
        suppressed = self._is_suppressed(pet)
        if pet._state == PetState.MICRO_TOY:
            pet._state = PetState.IDLE
            pet.trigger_3d_action("Idle")
            if not cancelled and not suppressed:
                pet._schedule_next_decision()
        if not cancelled and not suppressed and toy_key and toy_key != "toy_craft_prop":
            is_best, best_val = self._state.record_toy_score(toy_key, final_score)
            self._state.gold += 15
            self._state.add_pet_xp(12)
            self._state.save()
            if is_best and final_score >= 2:
                msg = f"🏆 미니게임 신기록 달성! ({best_val}회 성공! 보너스 +40G & ✨ 별조각 +1개 획득!)"
            else:
                msg = f"🎮 15초 미니게임 완료! (이번 기록 {final_score}회 / 내 최고 기록 {best_val}회 · 참가상 +15G)"
            pet.speech_bubble.show_message(msg, duration_ms=3400)
            if hasattr(pet, "ambient_hub") and pet.ambient_hub.isVisible():
                pet.ambient_hub.refresh_ui()
