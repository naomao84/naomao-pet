"""Single-bus event hub and zero-punishment persistent world state store (`pet_world_state.json`)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

from PyQt6.QtCore import QObject, pyqtSignal

WORLD_STATE_FILENAME = "pet_world_state.json"
ENERGY_PER_CAIRN_STONE = 30
RETURN_GIFT_THRESHOLD_SEC = 4 * 3600  # 4 hours

PERSONALITY_AXES = ("archivist", "dreamer", "caffeine", "clockout_guardian")
PERSONALITY_EVOLUTION_THRESHOLD = 30
PERSONALITY_META: dict[str, dict[str, Any]] = {
    "balanced": {
        "label": "균형 잡힌 동반자",
        "en": "Balanced",
        "icon": "🌱",
        "idle_mult": 1.0,
        "prop": "none",
        "fav_hobbies": [],
        "fav_motions": ["Wave", "HappySpin"],
    },
    "archivist": {
        "label": "꼼꼼한 기록가",
        "en": "Archivist",
        "icon": "📚",
        "idle_mult": 0.94,
        "prop": "quill_notebook",
        "fav_hobbies": ["reading", "detective", "treasure"],
        "fav_motions": ["Curious", "Proud"],
    },
    "dreamer": {
        "label": "몽상가",
        "en": "Dreamer",
        "icon": "🌙",
        "idle_mult": 1.22,
        "prop": "star_orb",
        "fav_hobbies": ["telescope", "bubbles", "astronaut", "sleeping"],
        "fav_motions": ["Sleepy", "Love", "Stretch"],
    },
    "caffeine": {
        "label": "카페인 중독자",
        "en": "Caffeine",
        "icon": "☕",
        "idle_mult": 0.78,
        "prop": "espresso_cup",
        "fav_hobbies": ["barista", "party_dj", "fitness", "skateboard"],
        "fav_motions": ["Jump", "HappySpin", "Dance"],
    },
    "clockout_guardian": {
        "label": "칼퇴 수호자",
        "en": "Clock-Out Guardian",
        "icon": "⏰",
        "idle_mult": 0.98,
        "prop": "pocket_watch",
        "fav_hobbies": ["camping", "picnic", "paper_plane", "fishing"],
        "fav_motions": ["Stretch", "Wave", "Proud"],
    },
}


class GameEventBus(QObject):
    """Lightweight single-process pub/sub event bus decouples input, cairn, expeditions, and UI."""

    event_published = pyqtSignal(str, dict)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._subscribers: dict[str, list[Callable[[dict[str, Any]], None]]] = {}

    def subscribe(self, topic: str, callback: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        lst = self._subscribers.setdefault(topic, [])
        if callback not in lst:
            lst.append(callback)
        return lambda: self.unsubscribe(topic, callback)

    def unsubscribe(self, topic: str, callback: Callable[[dict[str, Any]], None]) -> None:
        lst = self._subscribers.get(topic)
        if not lst:
            return
        try:
            lst.remove(callback)
        except ValueError:
            pass
        if not lst:
            self._subscribers.pop(topic, None)

    def publish(self, topic: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        data = dict(payload or {})
        handlers = list(self._subscribers.get(topic, ())) + list(self._subscribers.get("*", ()))
        for cb in handlers:
            try:
                cb(data)
            except Exception as exc:
                sys.stderr.write(f"[GameEventBus] Handler error on '{topic}': {exc}\n")
        self.event_published.emit(topic, data)
        return data


class PetWorldStateStore:
    """Zero-punishment persistent store for Focus Energy, Cairn history, Return Gifts, and Expeditions."""

    def __init__(
        self,
        data_dir: Path,
        event_bus: Optional[GameEventBus] = None,
        ambient_state: Optional[Any] = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.save_path = self.data_dir / WORLD_STATE_FILENAME
        self.schema_version: int = 1
        self._event_bus: Optional[GameEventBus] = None
        self._ambient_state: Optional[Any] = ambient_state

        today_str = time.strftime("%Y-%m-%d")
        self.date: str = today_str
        self.last_active_ts: float = 0.0
        self.last_return_gift_ts: float = 0.0
        self.return_gifts_count: int = 0

        # Privacy-safe aggregate counters only (no characters, keycodes, or window titles)
        self.today_activity_ticks: int = 0
        self.today_focus_seconds: float = 0.0
        self.today_focus_energy: int = 0
        self.total_focus_energy: int = 0
        self.cairn_energy_buffer: int = 0

        self.star_shards: int = 0
        self.gold: int = 250
        self.blueprints: int = 0
        self.snacks_stash: int = 0
        self.mood_score: int = 85  # Clamped 80..100, never decreases on idle/exit
        self.traits_xp: dict[str, int] = {"calm": 0, "curious": 0, "cheerful": 0}
        self.personality_scores: dict[str, int] = {k: 0 for k in PERSONALITY_AXES}
        self.micro_event_history: list[dict[str, Any]] = []
        self._rhythm_tick_accum: int = 0
        self.cairn_history: list[dict[str, Any]] = []
        self.expedition: dict[str, Any] = {
            "date": today_str,
            "daily_count": 0,
            "active": None,
            "logs": [],
        }

        existed = self.save_path.exists()
        self.load()
        if self._ambient_state is not None:
            if not existed:
                self.star_shards = max(0, int(self._ambient_state.treasures.get("shiny_shard", 0)))
                self.gold = max(0, int(getattr(self._ambient_state, "gold", 250)))
            else:
                self.sync_with_ambient_state()
        if event_bus is not None:
            self.attach_event_bus(event_bus)

    def attach_event_bus(self, bus: GameEventBus) -> None:
        if self._event_bus is bus:
            return
        if self._event_bus is not None:
            self._event_bus.unsubscribe("activity.tick", self._on_activity_tick)
        self._event_bus = bus
        self._event_bus.subscribe("activity.tick", self._on_activity_tick)

    def sync_with_ambient_state(self) -> None:
        if self._ambient_state is None:
            return
        amb = self._ambient_state
        amb_shards = max(0, int(amb.treasures.get("shiny_shard", 0)))
        amb_gold = max(0, int(getattr(amb, "gold", 0)))
        self.star_shards = max(self.star_shards, amb_shards)
        self.gold = max(self.gold, amb_gold)
        if amb_shards != self.star_shards:
            amb.treasures["shiny_shard"] = self.star_shards
        if amb_gold != self.gold:
            amb.gold = self.gold

    def ensure_today(self, date_str: Optional[str] = None) -> bool:
        today = date_str or time.strftime("%Y-%m-%d")
        changed = False
        if self.date != today:
            # Zero-punishment rollover: reset only daily accumulators, keep all currencies & history
            self.date = today
            self.today_activity_ticks = 0
            self.today_focus_seconds = 0.0
            self.today_focus_energy = 0
            changed = True
        if str(self.expedition.get("date", "")) != today:
            self.expedition["date"] = today
            self.expedition["daily_count"] = 0
            changed = True
        return changed

    def _on_activity_tick(self, payload: dict[str, Any]) -> None:
        self.ingest_activity_tick(
            keys=int(payload.get("keys", 0) or 0),
            clicks=int(payload.get("clicks", 0) or 0),
            active_seconds=float(payload.get("active_seconds", 0.0) or 0.0),
            live_cpm=int(payload.get("live_cpm", 0) or 0),
        )

    def dominant_personality(self, threshold: int = PERSONALITY_EVOLUTION_THRESHOLD) -> str:
        best_axis = "balanced"
        best_score = int(threshold) - 1
        for axis in PERSONALITY_AXES:
            sc = int(self.personality_scores.get(axis, 0))
            if sc > best_score:
                best_score = sc
                best_axis = axis
        return best_axis

    def personality_profile(self) -> dict[str, Any]:
        dom = self.dominant_personality()
        meta = PERSONALITY_META.get(dom, PERSONALITY_META["balanced"])
        return {
            "key": dom,
            **meta,
            "scores": dict(self.personality_scores),
            "threshold": PERSONALITY_EVOLUTION_THRESHOLD,
        }

    def add_personality_points(self, deltas: dict[str, int], source: str = "") -> dict[str, Any]:
        prev = self.dominant_personality()
        for k, v in (deltas or {}).items():
            axis = str(k).strip()
            if axis in PERSONALITY_AXES:
                self.personality_scores[axis] = max(0, int(self.personality_scores.get(axis, 0)) + int(v))
        self.save()
        curr = self.dominant_personality()
        info = {
            "dominant": curr,
            "previous": prev,
            "evolved": curr != prev,
            "scores": dict(self.personality_scores),
            "source": str(source or ""),
        }
        if self._event_bus is not None:
            self._event_bus.publish("personality.updated", info)
            if curr != prev:
                self._event_bus.publish("personality.evolved", info)
        return info

    def spend_currency(self, blueprints: int = 0, star_shards: int = 0, gold: int = 0) -> bool:
        bp_req = max(0, int(blueprints))
        sh_req = max(0, int(star_shards))
        g_req = max(0, int(gold))
        if self._ambient_state is not None:
            self.sync_with_ambient_state()
        if self.blueprints < bp_req or self.star_shards < sh_req or self.gold < g_req:
            return False
        self.blueprints -= bp_req
        self.star_shards -= sh_req
        self.gold -= g_req
        if self._ambient_state is not None:
            self._ambient_state.treasures["shiny_shard"] = self.star_shards
            self._ambient_state.gold = self.gold
            if hasattr(self._ambient_state, "save"):
                self._ambient_state.save()
        self.save()
        return True

    def ingest_activity_tick(
        self,
        keys: int = 0,
        clicks: int = 0,
        active_seconds: float = 0.0,
        live_cpm: int = 0,
        now_ts: Optional[float] = None,
    ) -> dict[str, Any]:
        """Converts anonymous activity tick counts (no key/text logging) into Focus Energy."""
        self.ensure_today()
        ts = float(time.time() if now_ts is None else now_ts)
        ticks = max(0, int(keys)) + max(0, int(clicks))
        sec = max(0.0, float(active_seconds))
        energy_gain = ticks + int(round(sec * 0.5))

        self.last_active_ts = max(self.last_active_ts, ts)
        if energy_gain <= 0:
            return {
                "energy_gain": 0,
                "today_focus_energy": self.today_focus_energy,
                "stones_earned": 0,
            }

        self.today_activity_ticks += ticks
        self.today_focus_seconds += sec
        self.today_focus_energy += energy_gain
        self.total_focus_energy += energy_gain
        self.cairn_energy_buffer += energy_gain

        self._rhythm_tick_accum += ticks
        if self._rhythm_tick_accum >= 60:
            steps = self._rhythm_tick_accum // 60
            self._rhythm_tick_accum %= 60
            hour = time.localtime(ts).tm_hour
            cpm = max(0, int(live_cpm))
            rhythm_delta: dict[str, int] = {}
            if cpm >= 120:
                rhythm_delta["caffeine"] = 2 * steps
            elif cpm >= 45:
                rhythm_delta["archivist"] = 1 * steps
            else:
                rhythm_delta["dreamer"] = 1 * steps
            if hour >= 21 or hour < 6:
                rhythm_delta["dreamer"] = rhythm_delta.get("dreamer", 0) + steps
            elif 16 <= hour <= 18:
                rhythm_delta["clockout_guardian"] = rhythm_delta.get("clockout_guardian", 0) + steps
            for rk, rv in rhythm_delta.items():
                self.personality_scores[rk] = max(0, int(self.personality_scores.get(rk, 0)) + rv)

        stones_earned = self.cairn_energy_buffer // ENERGY_PER_CAIRN_STONE
        self.cairn_energy_buffer %= ENERGY_PER_CAIRN_STONE
        self.save()

        result = {
            "energy_gain": energy_gain,
            "today_focus_energy": self.today_focus_energy,
            "total_focus_energy": self.total_focus_energy,
            "stones_earned": stones_earned,
        }
        if self._event_bus is not None:
            self._event_bus.publish("focus.energy_gained", result)
            if stones_earned > 0:
                self._event_bus.publish(
                    "cairn.stone_ready",
                    {"count": stones_earned, "today_focus_energy": self.today_focus_energy},
                )
        return result

    def add_rewards(
        self,
        star_shards: int = 0,
        gold: int = 0,
        blueprints: int = 0,
        snacks: int = 0,
        mood_boost: int = 0,
        trait_xp: Optional[dict[str, int]] = None,
        pet_xp: int = 0,
    ) -> None:
        shards_add = max(0, int(star_shards))
        gold_add = max(0, int(gold))
        bp_add = max(0, int(blueprints))
        snack_add = max(0, int(snacks))
        mood_add = max(0, int(mood_boost))
        xp_add = max(0, int(pet_xp))

        self.blueprints += bp_add
        self.snacks_stash += snack_add
        self.mood_score = min(100, max(80, self.mood_score + mood_add))
        if isinstance(trait_xp, dict):
            for k, v in trait_xp.items():
                key = str(k).strip()
                if key:
                    self.traits_xp[key] = max(0, int(self.traits_xp.get(key, 0)) + max(0, int(v)))

        if self._ambient_state is not None:
            amb = self._ambient_state
            if shards_add > 0:
                amb.treasures["shiny_shard"] = int(amb.treasures.get("shiny_shard", 0)) + shards_add
            if gold_add > 0:
                amb.gold += gold_add
            if xp_add > 0 and hasattr(amb, "add_pet_xp"):
                amb.add_pet_xp(xp_add)
            if hasattr(amb, "save"):
                amb.save()
            self.star_shards = max(0, int(amb.treasures.get("shiny_shard", 0)))
            self.gold = max(0, int(getattr(amb, "gold", 0)))
        else:
            self.star_shards += shards_add
            self.gold += gold_add

        self.save()

    def check_return_gift(
        self,
        now_ts: Optional[float] = None,
        threshold_sec: float = RETURN_GIFT_THRESHOLD_SEC,
    ) -> Optional[dict[str, Any]]:
        """Grants a one-time welcome gift after >= threshold_sec absence with zero penalties."""
        ts = float(time.time() if now_ts is None else now_ts)
        self.ensure_today()
        self.mood_score = max(80, int(self.mood_score))

        if self.last_active_ts <= 0.0:
            self.last_active_ts = ts
            self.save()
            return None

        absence_sec = ts - self.last_active_ts
        since_last_gift = ts - self.last_return_gift_ts
        if absence_sec >= threshold_sec and since_last_gift >= threshold_sec:
            self.return_gifts_count += 1
            self.last_return_gift_ts = ts
            self.last_active_ts = ts
            self.add_rewards(star_shards=1, gold=60, mood_boost=5, pet_xp=20)
            hours = round(absence_sec / 3600.0, 1)
            gift = {
                "absence_hours": hours,
                "star_shards": 1,
                "gold": 60,
                "mood_boost": 5,
                "return_gifts_count": self.return_gifts_count,
                "message": (
                    f"🎁 {hours}시간 만에 반가워요! 기다리는 동안 별조각 +1개와 +60G 선물을 모아뒀어요! ✨"
                ),
            }
            if self._event_bus is not None:
                self._event_bus.publish("return_gift.granted", gift)
            return gift

        self.last_active_ts = max(self.last_active_ts, ts)
        self.save()
        return None

    def record_cairn_settlement(self, record: dict[str, Any]) -> None:
        rec = dict(record)
        rec_date = str(rec.get("date") or self.date)
        self.cairn_history = [h for h in self.cairn_history if str(h.get("date", "")) != rec_date]
        self.cairn_history.append(rec)
        if len(self.cairn_history) > 365:
            self.cairn_history = self.cairn_history[-365:]
        self.save()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "date": self.date,
            "last_active_ts": round(self.last_active_ts, 3),
            "last_return_gift_ts": round(self.last_return_gift_ts, 3),
            "return_gifts_count": self.return_gifts_count,
            "today_activity_ticks": self.today_activity_ticks,
            "today_focus_seconds": round(self.today_focus_seconds, 2),
            "today_focus_energy": self.today_focus_energy,
            "total_focus_energy": self.total_focus_energy,
            "cairn_energy_buffer": self.cairn_energy_buffer,
            "star_shards": self.star_shards,
            "gold": self.gold,
            "blueprints": self.blueprints,
            "snacks_stash": self.snacks_stash,
            "mood_score": self.mood_score,
            "traits_xp": dict(self.traits_xp),
            "personality_scores": dict(self.personality_scores),
            "micro_event_history": list(self.micro_event_history)[-50:],
            "cairn_history": list(self.cairn_history),
            "expedition": {
                "date": str(self.expedition.get("date", self.date)),
                "daily_count": max(0, int(self.expedition.get("daily_count", 0))),
                "active": self.expedition.get("active"),
                "logs": list(self.expedition.get("logs", []))[-30:],
            },
        }

    def save(self) -> None:
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.save_path.write_text(
                json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as exc:
            sys.stderr.write(f"[PetWorldState] Save error: {exc}\n")

    def load(self) -> None:
        if not self.save_path.exists():
            return
        try:
            raw = json.loads(self.save_path.read_text(encoding="utf-8"))
            self.date = str(raw.get("date", self.date))
            self.last_active_ts = max(0.0, float(raw.get("last_active_ts", 0.0)))
            self.last_return_gift_ts = max(0.0, float(raw.get("last_return_gift_ts", 0.0)))
            self.return_gifts_count = max(0, int(raw.get("return_gifts_count", 0)))
            self.today_activity_ticks = max(0, int(raw.get("today_activity_ticks", 0)))
            self.today_focus_seconds = max(0.0, float(raw.get("today_focus_seconds", 0.0)))
            self.today_focus_energy = max(0, int(raw.get("today_focus_energy", 0)))
            self.total_focus_energy = max(0, int(raw.get("total_focus_energy", 0)))
            self.cairn_energy_buffer = max(0, int(raw.get("cairn_energy_buffer", 0)))
            self.star_shards = max(0, int(raw.get("star_shards", 0)))
            self.gold = max(0, int(raw.get("gold", 250)))
            self.blueprints = max(0, int(raw.get("blueprints", 0)))
            self.snacks_stash = max(0, int(raw.get("snacks_stash", 0)))
            self.mood_score = min(100, max(80, int(raw.get("mood_score", 85))))
            if isinstance(raw.get("traits_xp"), dict):
                for k, v in raw["traits_xp"].items():
                    self.traits_xp[str(k)] = max(0, int(v))
            if isinstance(raw.get("personality_scores"), dict):
                for axis in PERSONALITY_AXES:
                    self.personality_scores[axis] = max(0, int(raw["personality_scores"].get(axis, 0)))
            if isinstance(raw.get("micro_event_history"), list):
                self.micro_event_history = [dict(x) for x in raw["micro_event_history"] if isinstance(x, dict)][-50:]
            if isinstance(raw.get("cairn_history"), list):
                self.cairn_history = [dict(it) for it in raw["cairn_history"] if isinstance(it, dict)]
            if isinstance(raw.get("expedition"), dict):
                exp = raw["expedition"]
                self.expedition = {
                    "date": str(exp.get("date", self.date)),
                    "daily_count": max(0, int(exp.get("daily_count", 0))),
                    "active": dict(exp["active"]) if isinstance(exp.get("active"), dict) else None,
                    "logs": [dict(x) for x in exp.get("logs", []) if isinstance(x, dict)][-30:],
                }
            self.ensure_today()
        except Exception as exc:
            sys.stderr.write(f"[PetWorldState] Load error: {exc}\n")
