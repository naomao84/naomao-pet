"""naomao-pet v25 Fun & Retention Overhaul core loop controller, hot-reload balance loader & JS bridge adapter."""

from __future__ import annotations

import copy
import datetime
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Union

# 10 v25 Event Bus Topics (INTERFACE_CONTRACT.md Section 1)
TOPIC_INPUT_PULSE = "v25.input_pulse"
TOPIC_FOCUS_SESSION_COMPLETE = "v25.focus_session_complete"
TOPIC_WORK_SEED_EARNED = "v25.work_seed_earned"
TOPIC_BONUS_CAPSULE_READY = "v25.bonus_capsule_ready"
TOPIC_SYNERGY_ACTIVATED = "v25.synergy_activated"
TOPIC_RARE_VISITOR_SPAWNED = "v25.rare_visitor_spawned"
TOPIC_PET_JUICE_TRIGGER = "v25.pet_juice_trigger"
TOPIC_OUTLOOK_STORY_EVENT = "v25.outlook_story_event"
TOPIC_PROACTIVE_WHISPER = "v25.proactive_whisper"
TOPIC_DAILY_DIARY_READY = "v25.daily_diary_ready"

DEFAULT_BALANCE_PATH: Path = Path(__file__).resolve().parent.parent / "assets" / "data" / "fun_balance_v25.json"

_BUILTIN_FALLBACK_BALANCE: dict[str, Any] = {
    "schema_version": "v25.0",
    "input_loop": {
        "clicks_per_seed": 25,
        "keys_per_seed": 60,
        "seeds_per_drop": 10,
        "seeds_per_bonus_capsule": 180,
        "daily_bonus_capsule_cap": 3,
        "hook_max_latency_ms": 5,
    },
    "adaptive_fps": {
        "active_fps": 60,
        "idle_fps": 30,
        "deep_idle_fps": 15,
        "idle_timeout_sec": 60,
        "deep_idle_timeout_sec": 180,
        "gacha_fps": 22,
        "ultra_still_fps": 4,
        "ultra_still_timeout_sec": 4,
    },
    "audio": {
        "default_sfx_volume": 0.65,
        "default_asmr_volume": 0.35,
        "sfx_catalog": {},
    },
    "synergies": [],
    "upgrades": {
        "auto_harvester": {
            "id": "auto_harvester",
            "cost": {"currency": "star_shards", "amount": 15},
            "effect": {"type": "auto_seed_collect_per_hour", "value_per_level": 12},
            "max_level": 3,
        },
        "night_expedition_boost": {
            "id": "night_expedition_boost",
            "cost": {"currency": "star_shards", "amount": 20},
            "effect": {"type": "night_expedition_reward_multiplier", "value_per_level": 0.15},
            "max_level": 3,
        },
        "synergy_slot_plus": {
            "id": "synergy_slot_plus",
            "cost": {"currency": "duplication_tokens", "amount": 12},
            "effect": {"type": "extra_active_synergy_slots", "value_per_level": 1},
            "max_level": 1,
        },
        "rare_radar": {
            "id": "rare_radar",
            "cost": {"currency": "duplication_tokens", "amount": 10},
            "effect": {"type": "rare_visitor_spawn_bonus", "value_per_level": 0.1},
            "max_level": 3,
        },
        "auto_cairn_stacker": {
            "id": "auto_cairn_stacker",
            "cost": {"currency": "star_shards", "amount": 18},
            "effect": {"type": "auto_cairn_daily_stack", "value_per_level": 1},
            "max_level": 2,
        },
    },
    "evolution": {
        "milestone_days": [7, 30],
        "axes": {
            "focus": {"metric": "focus_minutes_total", "day_7_threshold": 300, "day_30_threshold": 1500},
            "night_owl": {"metric": "night_active_minutes_total", "day_7_threshold": 180, "day_30_threshold": 900},
            "social": {"metric": "visitor_interactions_total", "day_7_threshold": 15, "day_30_threshold": 75},
            "explorer": {"metric": "expeditions_completed_total", "day_7_threshold": 10, "day_30_threshold": 50},
        },
    },
    "proactive_ai": {
        "whisper_max_chars": 25,
        "whisper_duration_ms": 3000,
        "whisper_cooldown_sec": 600,
        "diary_hours": [12, 18],
    },
    "zero_demand": {
        "cairn_decay_enabled": False,
        "absence_gift_min_hours": 24,
    },
}

_LOCAL_ASSET_RE = re.compile(r"^/assets/[A-Za-z0-9_./-]+\.(png|jpg|jpeg|webp)$")


class BalanceConfigLoader:
    """mtime-watching JSON balance loader with safe fallback to last valid config on malformed JSON (REQ-10.1)."""

    def __init__(self, path: Optional[Union[str, Path]] = None) -> None:
        self.path: Path = Path(path) if path is not None else DEFAULT_BALANCE_PATH
        self._last_valid: dict[str, Any] = copy.deepcopy(_BUILTIN_FALLBACK_BALANCE)
        self._last_mtime_ns: int = -1
        self._last_size: int = -1
        self.last_error: Optional[str] = None
        self.load()

    @property
    def config(self) -> dict[str, Any]:
        return self._last_valid

    def _validate(self, data: Any) -> bool:
        if not isinstance(data, dict):
            return False
        if not isinstance(data.get("input_loop"), dict):
            return False
        return True

    def load(self) -> dict[str, Any]:
        """Loads balance JSON from disk; safely falls back to last valid dict on any parse/IO error."""
        try:
            st = os.stat(self.path)
            raw_text = self.path.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
            if not self._validate(parsed):
                raise ValueError("Invalid fun_balance_v25 schema: missing input_loop dict")
            self._last_valid = parsed
            self._last_mtime_ns = int(st.st_mtime_ns)
            self._last_size = int(st.st_size)
            self.last_error = None
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            try:
                st = os.stat(self.path)
                self._last_mtime_ns = int(st.st_mtime_ns)
                self._last_size = int(st.st_size)
            except Exception:
                pass
        return self._last_valid

    def reload_if_changed(self) -> bool:
        """Reloads config if file mtime or size changed. Returns True only when a new valid config is loaded."""
        try:
            st = os.stat(self.path)
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            return False
        mtime_ns = int(st.st_mtime_ns)
        size = int(st.st_size)
        if mtime_ns == self._last_mtime_ns and size == self._last_size:
            return False
        prev_ref = self._last_valid
        self.load()
        return self._last_valid is not prev_ref and self.last_error is None

    def get(self, section: str, key: Optional[str] = None, default: Any = None) -> Any:
        sec = self._last_valid.get(section)
        if key is None:
            return sec if sec is not None else default
        if isinstance(sec, dict):
            return sec.get(key, default)
        return default


def load_balance_v25(path: Optional[Union[str, Path]] = None) -> dict[str, Any]:
    """Convenience helper matching INTERFACE_CONTRACT.md."""
    return BalanceConfigLoader(path).config


class FunBridgeAdapter:
    """json.dumps-safe Python -> JS bridge adapter for all 7 v25 window.* functions (REQ-10.3)."""

    def __init__(self, run_js: Callable[[str], None]) -> None:
        self._run_js = run_js

    def _call(self, fn_name: str, *args: Any) -> None:
        args_json = ", ".join(json.dumps(a, ensure_ascii=False) for a in args)
        self._run_js(f"typeof window.{fn_name} === 'function' && window.{fn_name}({args_json});")

    def play_juice_sfx(self, sfx_key: str, volume_override: Optional[float] = None) -> None:
        self._call("playJuiceSfx", str(sfx_key), volume_override)

    def set_asmr_layer(self, layer_id: str, volume: float, enabled: bool) -> None:
        self._call("setAsmrLayer", str(layer_id), max(0.0, min(1.0, float(volume))), bool(enabled))

    def trigger_squash(self, intensity: float, duration_ms: int) -> None:
        self._call(
            "triggerSquash",
            max(0.0, min(1.0, float(intensity))),
            max(80, min(1500, int(duration_ms))),
        )

    def apply_synergy_aura(self, synergy_id: str, aura_hex: str, active: bool) -> None:
        self._call("applySynergyAura", str(synergy_id), str(aura_hex), bool(active))

    def set_adaptive_fps_mode(self, mode: str, config: Optional[dict[str, Any]] = None) -> None:
        self._call("setAdaptiveFpsMode", str(mode), config)

    def set_poster_image(self, local_asset_path: str, enabled: bool) -> bool:
        path_s = str(local_asset_path or "")
        if ".." in path_s or not _LOCAL_ASSET_RE.match(path_s):
            return False
        self._call("setPosterImage", path_s, bool(enabled))
        return True

    def spawn_guest_pet(self, guest_payload: dict[str, Any]) -> None:
        self._call("spawnGuestPet", dict(guest_payload))


class FunLoopController:
    """Core v25 input -> work_seed -> drop -> bonus_capsule & passive progression controller."""

    def __init__(
        self,
        state: Any,
        world_store: Optional[Any] = None,
        event_bus: Optional[Any] = None,
        balance_loader: Optional[BalanceConfigLoader] = None,
        balance_path: Optional[Union[str, Path]] = None,
        diorama_store: Optional[Any] = None,
        cairn_state: Optional[Any] = None,
    ) -> None:
        self.state = state
        self.world_store = world_store
        self.event_bus = event_bus
        self.diorama_store = diorama_store
        self.cairn_state = cairn_state
        self.balance_loader: BalanceConfigLoader = balance_loader or BalanceConfigLoader(balance_path)

        self._unsubscribers: list[Callable[[], None]] = []
        self._attached: bool = False
        self._click_rem: int = 0
        self._key_rem: int = 0
        self._drop_seed_accum: int = 0
        self._capsule_seed_accum: int = 0
        self._daily_date: str = time.strftime("%Y-%m-%d")
        self.daily_bonus_capsules: int = 0
        self.total_drops: int = 0

        if self.event_bus is not None:
            self.attach(self.event_bus)

    def attach(self, event_bus: Optional[Any] = None) -> "FunLoopController":
        if event_bus is not None:
            self.event_bus = event_bus
        if self._attached or self.event_bus is None:
            return self
        for topic, handler in (
            (TOPIC_INPUT_PULSE, self.on_input_pulse),
            (TOPIC_FOCUS_SESSION_COMPLETE, self.on_focus_session_complete),
            ("diorama.placed_changed", self._on_layout_or_equip_changed),
            ("diorama.equip_changed", self._on_layout_or_equip_changed),
        ):
            unsub = self.event_bus.subscribe(topic, handler)
            if callable(unsub):
                self._unsubscribers.append(unsub)
        self._attached = True
        return self

    def _on_layout_or_equip_changed(self, _payload: Mapping[str, Any]) -> list[dict[str, Any]]:
        """Auto-evaluates synergies and publishes `v25.synergy_activated` on layout/equip changes."""
        return self.evaluate_synergies()

    def detach(self) -> None:
        for unsub in self._unsubscribers:
            try:
                unsub()
            except Exception:
                pass
        self._unsubscribers.clear()
        self._attached = False

    def _ensure_today(self) -> None:
        today = time.strftime("%Y-%m-%d")
        if self._daily_date != today:
            self._daily_date = today
            self.daily_bonus_capsules = 0

    def _get_work_seeds(self) -> int:
        if isinstance(self.state, dict):
            return max(0, int(self.state.get("work_seeds", 0) or 0))
        return max(0, int(getattr(self.state, "work_seeds", 0) or 0))

    def _set_work_seeds(self, value: int) -> int:
        v = max(0, int(value))
        if isinstance(self.state, dict):
            self.state["work_seeds"] = v
        elif self.state is not None:
            setattr(self.state, "work_seeds", v)
        return v

    def _credit_work_drop(self, count: int) -> dict[str, int]:
        """Auto-drops work fruit/stone (gold + crops/stone) at seeds_per_drop."""
        if count <= 0:
            return {"drops": 0, "gold": 0, "crops": 0}
        from gacha.synergy import compute_synergy_multipliers, evaluate_from_state

        active_syns = evaluate_from_state(self.state, diorama_store=self.diorama_store)
        mults = compute_synergy_multipliers(active_syns)
        gold_mult = float(mults.get("typing_gold_bonus", 1.0))

        gold_gain = int(round(count * 10 * gold_mult))
        crops_gain = count
        if isinstance(self.state, dict):
            self.state["gold"] = int(self.state.get("gold", 0) or 0) + gold_gain
            inv = self.state.setdefault("inventory", {})
            inv["crops"] = int(inv.get("crops", 0) or 0) + crops_gain
        elif self.state is not None:
            if hasattr(self.state, "gold"):
                self.state.gold = int(self.state.gold) + gold_gain
            inv = getattr(self.state, "inventory", None)
            if isinstance(inv, dict):
                inv["crops"] = int(inv.get("crops", 0) or 0) + crops_gain
        if self.world_store is not None and hasattr(self.world_store, "gold"):
            self.world_store.gold = max(
                int(getattr(self.state, "gold", 0) or 0),
                int(getattr(self.world_store, "gold", 0) or 0) + gold_gain,
            )
        self.total_drops += count
        return {"drops": count, "gold": gold_gain, "crops": crops_gain}

    def _award_seeds(self, delta_seeds: int, source: str, now_ts: float) -> dict[str, Any]:
        self._ensure_today()
        delta = max(0, int(delta_seeds))
        if delta <= 0:
            return {
                "delta_seeds": 0,
                "total_seeds": self._get_work_seeds(),
                "drop_triggered": False,
                "drops": 0,
                "bonus_capsules_triggered": 0,
            }

        input_cfg = self.balance_loader.get("input_loop", default={}) or {}
        seeds_per_drop = max(1, int(input_cfg.get("seeds_per_drop", 10)))
        seeds_per_capsule = max(1, int(input_cfg.get("seeds_per_bonus_capsule", 180)))
        daily_cap = max(1, min(10, int(input_cfg.get("daily_bonus_capsule_cap", 3))))

        total_seeds = self._set_work_seeds(self._get_work_seeds() + delta)
        self._drop_seed_accum += delta
        self._capsule_seed_accum += delta

        drops = 0
        if self._drop_seed_accum >= seeds_per_drop:
            drops = self._drop_seed_accum // seeds_per_drop
            self._drop_seed_accum %= seeds_per_drop
            self._credit_work_drop(drops)

        drop_triggered = drops > 0
        if self.event_bus is not None and hasattr(self.event_bus, "publish"):
            self.event_bus.publish(
                TOPIC_WORK_SEED_EARNED,
                {
                    "delta_seeds": min(500, delta),
                    "total_seeds": total_seeds,
                    "source": source,
                    "drop_triggered": drop_triggered,
                    "ts": now_ts,
                },
            )
            if drop_triggered:
                self.event_bus.publish(
                    TOPIC_PET_JUICE_TRIGGER,
                    {
                        "sfx_key": "seed_pop",
                        "squash_intensity": 0.65,
                        "squash_duration_ms": 280,
                        "ts": now_ts,
                    },
                )

        bonus_triggered = 0
        while self._capsule_seed_accum >= seeds_per_capsule and self.daily_bonus_capsules < daily_cap:
            self._capsule_seed_accum -= seeds_per_capsule
            self.daily_bonus_capsules += 1
            bonus_triggered += 1
            if self.event_bus is not None and hasattr(self.event_bus, "publish"):
                self.event_bus.publish(
                    TOPIC_BONUS_CAPSULE_READY,
                    {
                        "seeds_spent": seeds_per_capsule,
                        "daily_count": self.daily_bonus_capsules,
                        "daily_cap": daily_cap,
                        "capsule_tier": "bonus_v25",
                        "ts": now_ts,
                    },
                )
                self.event_bus.publish(
                    TOPIC_PET_JUICE_TRIGGER,
                    {
                        "sfx_key": "bonus_capsule_chime",
                        "squash_intensity": 0.9,
                        "squash_duration_ms": 420,
                        "ts": now_ts,
                    },
                )

        return {
            "delta_seeds": delta,
            "total_seeds": total_seeds,
            "drop_triggered": drop_triggered,
            "drops": drops,
            "bonus_capsules_triggered": bonus_triggered,
        }

    def on_input_pulse(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Handles `v25.input_pulse`: converts clicks & keys into work_seed, drops, and bonus capsules."""
        self.balance_loader.reload_if_changed()
        data = dict(payload or {})
        clicks = max(0, int(data.get("clicks", 0) or 0))
        keys = max(0, int(data.get("keys", 0) or 0))
        now_ts = float(data.get("ts") or time.time())

        input_cfg = self.balance_loader.get("input_loop", default={}) or {}
        clicks_per_seed = max(1, int(input_cfg.get("clicks_per_seed", 25)))
        keys_per_seed = max(1, int(input_cfg.get("keys_per_seed", 60)))

        self._click_rem += clicks
        self._key_rem += keys

        seeds_from_clicks = self._click_rem // clicks_per_seed
        self._click_rem %= clicks_per_seed

        seeds_from_keys = self._key_rem // keys_per_seed
        self._key_rem %= keys_per_seed

        return self._award_seeds(seeds_from_clicks + seeds_from_keys, source="input_pulse", now_ts=now_ts)

    def ingest_input_pulse(
        self,
        clicks: int,
        keys: int,
        window_sec: float = 1.0,
        ts: Optional[float] = None,
    ) -> dict[str, Any]:
        """Publishes `v25.input_pulse` (or invokes handler directly if detached) and returns seed result."""
        now_ts = float(time.time() if ts is None else ts)
        payload = {
            "clicks": max(0, min(5000, int(clicks))),
            "keys": max(0, min(5000, int(keys))),
            "window_sec": max(0.1, min(60.0, float(window_sec))),
            "ts": now_ts,
        }
        if self._attached and self.event_bus is not None:
            self.event_bus.publish(TOPIC_INPUT_PULSE, payload)
            return {
                "total_seeds": self._get_work_seeds(),
                "daily_bonus_capsules": self.daily_bonus_capsules,
                "total_drops": self.total_drops,
            }
        return self.on_input_pulse(payload)

    def on_focus_session_complete(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Handles `v25.focus_session_complete`: awards seeds and records evolution axis progress."""
        self.balance_loader.reload_if_changed()
        data = dict(payload or {})
        duration_sec = max(0, int(data.get("duration_sec", 0) or 0))
        seeds_awarded = max(0, int(data.get("seeds_awarded", 0) or 0))
        if seeds_awarded <= 0 and duration_sec > 0:
            seeds_awarded = max(1, duration_sec // 60)
        now_ts = float(data.get("ts") or time.time())

        axis_delta = data.get("axis_delta")
        if isinstance(axis_delta, dict) and hasattr(self.state, "record_evolution_activity"):
            for ax, val in axis_delta.items():
                if ax in ("focus", "night_owl", "social", "explorer") and float(val or 0) > 0:
                    self.state.record_evolution_activity(ax, float(val), now_ts=now_ts)
        elif duration_sec > 0 and hasattr(self.state, "record_evolution_activity"):
            mins = duration_sec / 60.0
            self.state.record_evolution_activity("focus", mins, now_ts=now_ts)
            hr = datetime.datetime.fromtimestamp(now_ts).hour
            if hr >= 20 or hr < 5:
                self.state.record_evolution_activity("night_owl", mins, now_ts=now_ts)

        from gacha.synergy import compute_synergy_multipliers, evaluate_from_state

        syn_mults = compute_synergy_multipliers(evaluate_from_state(self.state, diorama_store=self.diorama_store))
        focus_mult = float(syn_mults.get("focus_energy_efficiency", 1.0))
        focus_energy = max(0, int(data.get("focus_energy", 0) or 0))
        if focus_energy > 0 and not bool(data.get("_synergy_applied", False)) and not bool(getattr(self, "_focus_already_boosted", False)):
            focus_energy = min(1000, int(round(focus_energy * focus_mult)))
        if focus_energy > 0 and self.world_store is not None:
            if hasattr(self.world_store, "today_focus_energy"):
                self.world_store.today_focus_energy = int(self.world_store.today_focus_energy) + focus_energy
            if hasattr(self.world_store, "total_focus_energy"):
                self.world_store.total_focus_energy = int(self.world_store.total_focus_energy) + focus_energy

        res = self._award_seeds(seeds_awarded, source="focus_session", now_ts=now_ts)
        res["focus_energy"] = focus_energy
        res["focus_energy_multiplier"] = focus_mult
        return res

    def complete_focus_session(
        self,
        duration_sec: int,
        now_ts: Optional[float] = None,
    ) -> dict[str, Any]:
        """Completes a focus session, publishes `v25.focus_session_complete`, and updates evolution/seeds."""
        from gacha.synergy import compute_synergy_multipliers, evaluate_from_state

        ts = float(time.time() if now_ts is None else now_ts)
        dur = max(60, min(28800, int(duration_sec)))
        mins = dur // 60
        hr = datetime.datetime.fromtimestamp(ts).hour
        axis_delta: dict[str, int] = {"focus": max(1, mins)}
        if hr >= 20 or hr < 5:
            axis_delta["night_owl"] = max(1, mins)

        syn_mults = compute_synergy_multipliers(evaluate_from_state(self.state, diorama_store=self.diorama_store))
        focus_mult = float(syn_mults.get("focus_energy_efficiency", 1.0))
        boosted_fe = min(1000, int(round((mins * 2) * focus_mult)))

        payload = {
            "duration_sec": dur,
            "seeds_awarded": max(1, min(500, mins)),
            "focus_energy": boosted_fe,
            "axis_delta": axis_delta,
            "ts": ts,
        }
        if self._attached and self.event_bus is not None:
            # Mark applied internally only during handler credit; keep published payload schema-strict
            self._focus_already_boosted = True
            try:
                self.event_bus.publish(TOPIC_FOCUS_SESSION_COMPLETE, payload)
            finally:
                self._focus_already_boosted = False
            return {"published": True, "payload": payload, "focus_energy": boosted_fe, "total_seeds": self._get_work_seeds()}
        return self.on_focus_session_complete({**payload, "_synergy_applied": True})

    def evaluate_synergies(self, diorama_store: Any = None) -> list[dict[str, Any]]:
        """Evaluates active corner diorama synergies respecting `synergy_slot_plus` and emits `v25.synergy_activated`."""
        from gacha.synergy import evaluate_and_publish_synergies

        self.balance_loader.reload_if_changed()
        return evaluate_and_publish_synergies(
            self.state,
            diorama_store=diorama_store if diorama_store is not None else self.diorama_store,
            event_bus=self.event_bus,
            balance_config=self.balance_loader.config,
        )

    def purchase_upgrade(self, upgrade_id: str) -> dict[str, Any]:
        """Purchases one of the 5 v25 functional upgrades using recycle shards/tokens."""
        from gacha.functional import purchase_functional_upgrade

        self.balance_loader.reload_if_changed()
        return purchase_functional_upgrade(
            self.state,
            upgrade_id,
            world_store=self.world_store,
            balance_config=self.balance_loader.config,
            event_bus=self.event_bus,
        )

    def tick_passive(
        self,
        now_ts: Optional[float] = None,
        elapsed_sec: float = 3600.0,
    ) -> dict[str, Any]:
        """Runs passive `auto_harvester`, `auto_cairn_stacker`, and zero-demand absence gift checks."""
        from gacha.functional import get_auto_cairn_daily_stack, get_auto_harvester_seeds_per_hour

        self.balance_loader.reload_if_changed()
        ts = float(time.time() if now_ts is None else now_ts)
        cfg = self.balance_loader.config

        # 1. auto_harvester passive seeds
        seeds_per_hour = get_auto_harvester_seeds_per_hour(self.state, balance_config=cfg)
        harvested = int(round(seeds_per_hour * (max(0.0, float(elapsed_sec)) / 3600.0)))
        harvest_res = self._award_seeds(harvested, source="auto_harvester", now_ts=ts) if harvested > 0 else {
            "delta_seeds": 0,
            "total_seeds": self._get_work_seeds(),
        }

        # 2. auto_cairn_stacker idle stones
        cairn_added = 0
        stack_n = get_auto_cairn_daily_stack(self.state, balance_config=cfg)
        if stack_n > 0 and self.cairn_state is not None and hasattr(self.cairn_state, "apply_auto_cairn_stack"):
            cairn_added = int(self.cairn_state.apply_auto_cairn_stack(stack_n))
            if cairn_added > 0 and self.event_bus is not None and hasattr(self.event_bus, "publish"):
                self.event_bus.publish(
                    TOPIC_PET_JUICE_TRIGGER,
                    {
                        "sfx_key": "cairn_stack",
                        "squash_intensity": 0.45,
                        "squash_duration_ms": 220,
                        "ts": ts,
                    },
                )

        # 3. Zero-demand absence rest gift (>= 24h)
        rest_gift: dict[str, Any] = {"granted": False}
        zd_cfg = cfg.get("zero_demand") or {}
        min_hours = float(zd_cfg.get("absence_gift_min_hours", 24))
        if hasattr(self.state, "claim_absence_rest_gift"):
            rest_gift = self.state.claim_absence_rest_gift(now_ts=ts, min_hours=min_hours, event_bus=self.event_bus)

        return {
            "harvested_seeds": harvested,
            "harvest_result": harvest_res,
            "cairn_stones_stacked": cairn_added,
            "rest_gift": rest_gift,
        }
