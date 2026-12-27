"""Zero-friction, zero-punishment core-loop reward bridge and daily economy caps."""

from __future__ import annotations

import math
import random
import time
from typing import Any, Callable, Mapping, Optional

# Daily caps tuned to weekday 8h target:
# 450-520G, 2-3 std tickets, 0.5-1 pickup ticket, ~8-9 star_shards, ~1.3 blueprints.
DAILY_ACTIVITY_GOLD_CAP: int = 150
DAILY_ACTIVITY_TICKET_CAP: int = 1
ACTIVITY_TICKET_THRESHOLD_SEC: float = 1800.0
DAILY_TOTAL_STANDARD_TICKET_CAP: int = 3
DAILY_TOTAL_PICKUP_TICKET_CAP: int = 1

DAILY_UTILITY_GOLD_CAP: int = 80
DAILY_UTILITY_TICKET_CAP: int = 1
DAILY_EXPEDITION_CAP: int = 3
DAILY_EXPEDITION_TICKET_CAP: int = 1
DAILY_MICRO_EVENT_CAP: int = 3
DAILY_OUTLOOK_CAP: int = 2
DAILY_ALARM_CAP: int = 1
DAILY_CLEANER_CAP: int = 1
DAILY_FISHING_CAP: int = 1

# AFK reward caps (24h cap, <= 15G/h, <= 160G, zero punishment)
AFK_MAX_HOURS: float = 24.0
AFK_GOLD_PER_HOUR: float = 5.0
AFK_ENERGY_PER_HOUR: float = 15.0
AFK_RETURN_BONUS_HOURS: float = 4.0
AFK_RETURN_BONUS_GOLD: int = 40
AFK_TICKET_BONUS_HOURS: float = 12.0
AFK_MAX_GOLD: int = 160
AFK_MAX_ENERGY: int = 360

# Focus milestone specs (cumulative focus_seconds_today, zero-penalty carryover on pause)
FOCUS_MILESTONES: tuple[tuple[str, float, int, dict[str, Any]], ...] = (
    ("25m", 1500.0, 20, {"standard_ticket": 1}),
    ("50m", 3000.0, 35, {"pickup_chance": 0.30, "fallback_shards": 1}),
    ("120m", 7200.0, 45, {"pickup_chance": 0.50, "fallback_shards": 1}),
)

# Cumulative pull milestones (10 / 30 / 50 / 100, then +50 loop)
CUMULATIVE_PULL_MILESTONES: dict[int, dict[str, Any]] = {
    10: {"gold": 150, "standard_ticket": 1},
    30: {"star_shards": 3, "blueprints": 1, "standard_ticket": 2},
    50: {"pickup_ticket": 2, "guaranteed_capsule": "Epic"},
    100: {"pickup_ticket": 3, "gold": 500, "guaranteed_capsule": "Legendary"},
}

ALLOWED_ACTIVITY_KEYS: frozenset[str] = frozenset({"keys", "clicks", "active_seconds", "live_cpm"})


def sanitize_activity_payload(payload: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """Extracts strictly numeric activity counts (zero keylogging / zero window titles)."""
    src = payload or {}
    return {
        "keys": max(0, int(src.get("keys", 0) or 0)),
        "clicks": max(0, int(src.get("clicks", 0) or 0)),
        "active_seconds": max(0.0, float(src.get("active_seconds", 0.0) or 0.0)),
        "live_cpm": max(0, int(src.get("live_cpm", 0) or 0)),
    }


def compute_afk_reward(elapsed_sec: float) -> dict[str, Any]:
    """Pure formula for AFK/offline return rewards (24h cap, <= 15G/h, <= 160G, zero penalty)."""
    elapsed_h = min(AFK_MAX_HOURS, max(0.0, float(elapsed_sec) / 3600.0))
    base_gold = int(math.floor(elapsed_h * AFK_GOLD_PER_HOUR))
    focus_energy = min(AFK_MAX_ENERGY, int(math.floor(elapsed_h * AFK_ENERGY_PER_HOUR)))
    star_shards = 0
    standard_tickets = 0

    if elapsed_h >= AFK_RETURN_BONUS_HOURS:
        gold = min(AFK_MAX_GOLD, base_gold + AFK_RETURN_BONUS_GOLD)
        star_shards = 1
    else:
        gold = min(AFK_MAX_GOLD, base_gold)

    if elapsed_h >= AFK_TICKET_BONUS_HOURS:
        standard_tickets = 1

    return {
        "elapsed_hours": round(elapsed_h, 2),
        "gold": gold,
        "focus_energy": focus_energy,
        "star_shards": star_shards,
        "standard_tickets": standard_tickets,
        "mood_floor": 80,
    }


class CoreLoopRewardBridge:
    """Event-driven core-loop reward bridge subscribing to GameEventBus topics."""

    def __init__(
        self,
        state: Any,
        world_store: Optional[Any] = None,
        event_bus: Optional[Any] = None,
        wallet_bridge: Optional[Any] = None,
        *,
        notification_callback: Optional[Callable[[str, dict[str, Any]], None]] = None,
        notification_suppressor: Optional[Callable[[], bool]] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.state = state
        self.world_store = world_store
        self.event_bus = event_bus
        self.wallet_bridge = wallet_bridge
        self._notify_cb = notification_callback
        self._suppressor_cb = notification_suppressor
        self._rng = rng or random

        self._attached: bool = False
        self._unsubscribers: list[Callable[[], None]] = []
        self._ghost_mode: bool = False
        self._focus_mode: bool = False
        self._pending_notifications: list[dict[str, Any]] = []
        self._activity_sec_accum: float = 0.0
        self._high_cpm_min_accum: int = 0
        self._last_save_ts: float = 0.0
        self._ensure_daily_bucket()

    def attach(self, event_bus: Optional[Any] = None) -> "CoreLoopRewardBridge":
        if event_bus is not None:
            self.event_bus = event_bus
        if self._attached or self.event_bus is None:
            return self
        topics: list[tuple[str, Callable[[dict[str, Any]], None]]] = [
            ("activity.tick", self.on_activity_tick),
            ("expedition.completed", self.on_expedition_completed),
            ("cairn.daily_settled", self.on_cairn_daily_settled),
            ("micro_event.resolved", self.on_micro_event_resolved),
            ("outlook.meeting_finished", self.on_outlook_meeting_finished),
            ("alarm.acknowledged", self.on_alarm_acknowledged),
            ("cleaner.completed", self.on_cleaner_completed),
            ("fishing.fish_caught", self.on_fishing_fish_caught),
            ("gacha.pull_completed", self.on_gacha_pull_completed),
            ("v25.bonus_capsule_ready", self.on_bonus_capsule_ready),
            ("ux.ghost_mode_changed", self._on_ghost_mode_changed),
            ("ux.focus_mode_changed", self._on_focus_mode_changed),
        ]
        for topic, handler in topics:
            unsub = self.event_bus.subscribe(topic, handler)
            if callable(unsub):
                self._unsubscribers.append(unsub)
        self._attached = True
        return self

    def detach(self) -> None:
        for unsub in self._unsubscribers:
            try:
                unsub()
            except Exception:
                pass
        self._unsubscribers.clear()
        self._attached = False

    def _today_str(self) -> str:
        return time.strftime("%Y-%m-%d")

    def _ensure_daily_bucket(self, date_str: Optional[str] = None) -> dict[str, Any]:
        today = date_str or self._today_str()
        bucket = getattr(self.state, "daily_economy_state", None)
        if not isinstance(bucket, dict):
            bucket = {}
            if hasattr(self.state, "daily_economy_state"):
                self.state.daily_economy_state = bucket
        if str(bucket.get("date", "")) != today:
            # Zero-punishment daily reset: only clears daily earning caps.
            bucket.clear()
            bucket.update({
                "date": today,
                "activity_gold": 0,
                "activity_tickets": 0,
                "activity_ticket_gauge_sec": 0.0,
                "focus_seconds_today": 0.0,
                "focus_milestones": [],
                "expedition_count": 0,
                "expedition_tickets": 0,
                "expedition_blueprints": 0,
                "cairn_settled": False,
                "utility_gold": 0,
                "utility_tickets": 0,
                "micro_event_count": 0,
                "outlook_count": 0,
                "alarm_count": 0,
                "cleaner_count": 0,
                "fishing_count": 0,
                "total_gold_earned": 0,
                "total_standard_tickets": 0,
                "total_pickup_tickets": 0,
                "total_star_shards": 0,
                "total_blueprints": 0,
                "bonus_capsules_today": 0,
            })
        return bucket

    def is_notification_suppressed(self) -> bool:
        if self._ghost_mode or self._focus_mode:
            return True
        if callable(self._suppressor_cb):
            try:
                if bool(self._suppressor_cb()):
                    return True
            except Exception:
                pass
        return bool(
            getattr(self.state, "zen_mode", False)
            or getattr(self.state, "work_safe_mode", False)
        )

    def _emit_notification(self, source: str, reward: dict[str, Any]) -> None:
        if not any(
            int(reward.get(k, 0)) > 0
            for k in ("gold", "standard_tickets", "pickup_tickets", "star_shards", "blueprints")
        ):
            return
        entry = {"source": source, **reward}
        if self.is_notification_suppressed():
            self._pending_notifications.append(entry)
            return
        if callable(self._notify_cb):
            try:
                self._notify_cb(source, entry)
            except Exception:
                pass

    def flush_suppressed_notifications(self) -> list[dict[str, Any]]:
        pending = list(self._pending_notifications)
        self._pending_notifications.clear()
        return pending

    def _on_ghost_mode_changed(self, payload: dict[str, Any]) -> None:
        self._ghost_mode = bool((payload or {}).get("enabled", False))
        if not self._ghost_mode and not self.is_notification_suppressed() and self._pending_notifications:
            pending = self.flush_suppressed_notifications()
            if callable(self._notify_cb):
                self._notify_cb("summary", {"items": pending, "count": len(pending)})

    def _on_focus_mode_changed(self, payload: dict[str, Any]) -> None:
        self._focus_mode = bool((payload or {}).get("enabled", False))
        if not self._focus_mode and not self.is_notification_suppressed() and self._pending_notifications:
            pending = self.flush_suppressed_notifications()
            if callable(self._notify_cb):
                self._notify_cb("summary", {"items": pending, "count": len(pending)})

    def _credit(
        self,
        *,
        gold: int = 0,
        standard_tickets: int = 0,
        pickup_tickets: int = 0,
        starter_tickets: int = 0,
        star_shards: int = 0,
        blueprints: int = 0,
        focus_energy: int = 0,
        save_now: bool = True,
        bypass_daily_ticket_cap: bool = False,
    ) -> dict[str, int]:
        g = max(0, int(gold))
        st = max(0, int(standard_tickets))
        pt = max(0, int(pickup_tickets))
        sk = max(0, int(starter_tickets))
        sh = max(0, int(star_shards))
        bp = max(0, int(blueprints))
        fe = max(0, int(focus_energy))

        bucket = self._ensure_daily_bucket()
        if not bypass_daily_ticket_cap:
            if st > 0:
                rem_st = max(0, DAILY_TOTAL_STANDARD_TICKET_CAP - int(bucket.get("total_standard_tickets", 0)))
                st = min(st, rem_st)
            if pt > 0:
                rem_pt = max(0, DAILY_TOTAL_PICKUP_TICKET_CAP - int(bucket.get("total_pickup_tickets", 0)))
                pt = min(pt, rem_pt)
        bucket["total_gold_earned"] = int(bucket.get("total_gold_earned", 0)) + g
        bucket["total_standard_tickets"] = int(bucket.get("total_standard_tickets", 0)) + st
        bucket["total_pickup_tickets"] = int(bucket.get("total_pickup_tickets", 0)) + pt
        bucket["total_star_shards"] = int(bucket.get("total_star_shards", 0)) + sh
        bucket["total_blueprints"] = int(bucket.get("total_blueprints", 0)) + bp

        if g > 0 and hasattr(self.state, "gold"):
            self.state.gold = int(self.state.gold) + g
        if sh > 0:
            if hasattr(self.state, "star_shards"):
                self.state.star_shards = int(self.state.star_shards) + sh
            elif hasattr(self.state, "treasures"):
                self.state.treasures["shiny_shard"] = int(self.state.treasures.get("shiny_shard", 0)) + sh

        tickets = getattr(self.state, "gacha_tickets", None)
        if isinstance(tickets, dict):
            if st > 0:
                tickets["standard"] = int(tickets.get("standard", 0)) + st
            if pt > 0:
                tickets["pickup"] = int(tickets.get("pickup", 0)) + pt
            if sk > 0:
                tickets["starter"] = int(tickets.get("starter", 0)) + sk

        if self.world_store is not None:
            if hasattr(self.state, "gold"):
                self.world_store.gold = max(0, int(self.state.gold))
            else:
                self.world_store.gold = int(getattr(self.world_store, "gold", 0)) + g
            if hasattr(self.state, "star_shards"):
                self.world_store.star_shards = max(0, int(self.state.star_shards))
            else:
                self.world_store.star_shards = int(getattr(self.world_store, "star_shards", 0)) + sh
            if bp > 0:
                self.world_store.blueprints = int(getattr(self.world_store, "blueprints", 0)) + bp
            if fe > 0:
                self.world_store.today_focus_energy = int(getattr(self.world_store, "today_focus_energy", 0)) + fe
                self.world_store.total_focus_energy = int(getattr(self.world_store, "total_focus_energy", 0)) + fe
            self.world_store.mood_score = max(80, int(getattr(self.world_store, "mood_score", 85)))

        now = time.time()
        should_save = save_now or (now - self._last_save_ts >= 10.0)
        if should_save:
            self._last_save_ts = now
            if hasattr(self.state, "save"):
                self.state.save()
            if self.world_store is not None and hasattr(self.world_store, "save"):
                self.world_store.save()

        if self.wallet_bridge is not None and hasattr(self.wallet_bridge, "notify_sync"):
            try:
                self.wallet_bridge.notify_sync()
            except Exception:
                pass

        return {
            "gold": g,
            "standard_tickets": st,
            "pickup_tickets": pt,
            "star_shards": sh,
            "blueprints": bp,
            "focus_energy": fe,
        }

    def on_activity_tick(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Processes privacy-safe numeric activity ticks with 60s gold batching and daily caps."""
        clean = sanitize_activity_payload(payload)
        keys = clean["keys"]
        clicks = clean["clicks"]
        sec = clean["active_seconds"]
        cpm = clean["live_cpm"]
        ticks = keys + clicks

        bucket = self._ensure_daily_bucket()
        gold_gain = 0
        std_ticket_gain = 0

        # Active minute gold accrual (1G per active minute, +1G bonus every 2 high-CPM mins; cap 150G/day)
        if sec >= 15.0 or ticks >= 20:
            self._activity_sec_accum += max(sec, 60.0 if ticks >= 20 and sec == 0.0 else 0.0)
            whole_mins = int(self._activity_sec_accum // 60.0)
            if whole_mins > 0:
                self._activity_sec_accum -= whole_mins * 60.0
                bonus_mins = 0
                if cpm >= 120:
                    self._high_cpm_min_accum += whole_mins
                    bonus_mins = self._high_cpm_min_accum // 2
                    self._high_cpm_min_accum %= 2
                raw_gold = whole_mins + bonus_mins
                remaining_cap = max(0, DAILY_ACTIVITY_GOLD_CAP - int(bucket["activity_gold"]))
                gold_gain = min(raw_gold, remaining_cap)
                bucket["activity_gold"] = int(bucket["activity_gold"]) + gold_gain

        # Activity standard ticket gauge (1,800s weighted progress -> +1 standard ticket, cap 1/day)
        gauge_gain = sec + keys * 1.2 + clicks * 0.8
        if gauge_gain > 0 and int(bucket["activity_tickets"]) < DAILY_ACTIVITY_TICKET_CAP:
            bucket["activity_ticket_gauge_sec"] = float(bucket.get("activity_ticket_gauge_sec", 0.0)) + gauge_gain
            while (
                bucket["activity_ticket_gauge_sec"] >= ACTIVITY_TICKET_THRESHOLD_SEC
                and int(bucket["activity_tickets"]) < DAILY_ACTIVITY_TICKET_CAP
            ):
                bucket["activity_ticket_gauge_sec"] -= ACTIVITY_TICKET_THRESHOLD_SEC
                bucket["activity_tickets"] = int(bucket["activity_tickets"]) + 1
                std_ticket_gain += 1

        credited = self._credit(
            gold=gold_gain,
            standard_tickets=std_ticket_gain,
            save_now=(std_ticket_gain > 0),
        )

        # Also advance cumulative focus milestones (zero-penalty carryover across pauses)
        focus_res = self.record_focus_seconds(sec) if sec > 0 else {"milestones": [], "gold": 0}
        if std_ticket_gain > 0:
            self._emit_notification("activity.tick", credited)

        return {
            **credited,
            "sanitized_keys": tuple(sorted(clean.keys())),
            "focus_milestones": focus_res.get("milestones", []),
        }

    def record_focus_seconds(self, delta_seconds: float) -> dict[str, Any]:
        """Accumulates focus seconds without resetting on pause; awards 25m / 50m / 120m milestones."""
        sec = max(0.0, float(delta_seconds))
        bucket = self._ensure_daily_bucket()
        bucket["focus_seconds_today"] = float(bucket.get("focus_seconds_today", 0.0)) + sec
        claimed = list(bucket.get("focus_milestones", []))
        total_sec = bucket["focus_seconds_today"]

        gold_sum = 0
        std_sum = 0
        pickup_sum = 0
        shard_sum = 0
        newly_claimed: list[str] = []

        for key, req_sec, g_reward, spec in FOCUS_MILESTONES:
            if total_sec >= req_sec and key not in claimed:
                claimed.append(key)
                newly_claimed.append(key)
                gold_sum += g_reward
                std_sum += int(spec.get("standard_ticket", 0))
                p_chance = float(spec.get("pickup_chance", 0.0))
                if p_chance > 0.0:
                    if self._rng.random() < p_chance:
                        pickup_sum += 1
                    else:
                        shard_sum += int(spec.get("fallback_shards", 1))

        bucket["focus_milestones"] = claimed
        if not newly_claimed:
            return {"milestones": [], "gold": 0, "standard_tickets": 0, "pickup_tickets": 0, "star_shards": 0}

        credited = self._credit(
            gold=gold_sum,
            standard_tickets=std_sum,
            pickup_tickets=pickup_sum,
            star_shards=shard_sum,
            save_now=True,
        )
        self._emit_notification("focus.milestone", credited)
        return {"milestones": newly_claimed, **credited}

    def evaluate_afk_reward(self, elapsed_sec: float) -> dict[str, Any]:
        return compute_afk_reward(elapsed_sec)

    def claim_afk_reward(self, elapsed_sec: float) -> dict[str, Any]:
        """Credits AFK return reward (24h cap, <=15G/h, <=160G) while keeping mood_score >= 80."""
        calc = compute_afk_reward(elapsed_sec)
        credited = self._credit(
            gold=calc["gold"],
            standard_tickets=calc["standard_tickets"],
            star_shards=calc["star_shards"],
            focus_energy=calc["focus_energy"],
            save_now=True,
            bypass_daily_ticket_cap=True,
        )
        if self.world_store is not None:
            self.world_store.mood_score = max(80, int(getattr(self.world_store, "mood_score", 85)))
        self._emit_notification("afk.return", credited)
        return {**calc, **credited}

    def on_expedition_completed(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        """30s expedition hook (max 3/day): 28G + 1 shard + 1 std ticket (25% / guaranteed on 3rd) + 1 bp on 3rd."""
        bucket = self._ensure_daily_bucket()
        cnt = int(bucket.get("expedition_count", 0))
        if cnt >= DAILY_EXPEDITION_CAP:
            return {"capped": True, "gold": 0, "standard_tickets": 0, "star_shards": 0, "blueprints": 0}

        cnt += 1
        bucket["expedition_count"] = cnt
        data = dict(payload or {})
        zone_id = str(data.get("zone_id", ""))
        from gacha.functional import get_night_expedition_multiplier
        from gacha.synergy import compute_synergy_multipliers, evaluate_from_state

        hour_arg = data.get("hour")
        night_mult = get_night_expedition_multiplier(
            self.state,
            hour=(int(hour_arg) if hour_arg is not None else None),
        )
        gold_gain = int(round(28 * night_mult))
        shard_gain = 1
        bp_gain = 0

        syn_mults = compute_synergy_multipliers(evaluate_from_state(self.state))
        shard_bonus_prob = max(0.0, float(syn_mults.get("expedition_shard_chance", 1.0)) - 1.0)
        if shard_bonus_prob > 0.0 and self._rng.random() < shard_bonus_prob:
            shard_gain += 1

        if int(bucket.get("expedition_blueprints", 0)) == 0 and (
            cnt == DAILY_EXPEDITION_CAP or zone_id == "archive"
        ):
            bp_gain = 1
            bucket["expedition_blueprints"] = 1
        elif bp_gain == 0 and zone_id in ("archive", "ancient_archive"):
            bp_bonus_prob = max(0.0, float(syn_mults.get("archive_blueprint_chance", 1.0)) - 1.0)
            if bp_bonus_prob > 0.0 and self._rng.random() < bp_bonus_prob:
                bp_gain = 1
                bucket["expedition_blueprints"] = int(bucket.get("expedition_blueprints", 0)) + 1

        std_ticket = 0
        if int(bucket.get("expedition_tickets", 0)) < DAILY_EXPEDITION_TICKET_CAP:
            # 25% per run, guaranteed on 3rd run if none dropped yet
            if cnt >= DAILY_EXPEDITION_CAP or self._rng.random() < 0.25:
                std_ticket = 1
                bucket["expedition_tickets"] = int(bucket["expedition_tickets"]) + 1

        credited = self._credit(
            gold=gold_gain,
            standard_tickets=std_ticket,
            star_shards=shard_gain,
            blueprints=bp_gain,
            save_now=True,
        )
        self._emit_notification("expedition.completed", credited)
        return {"capped": False, "run_number": cnt, **credited}

    def on_cairn_daily_settled(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        """Workday cairn daily settlement hook (max 1/day): 30+ stones (3F) / 90 stones (9F)."""
        bucket = self._ensure_daily_bucket()
        if bool(bucket.get("cairn_settled", False)):
            return {"capped": True, "gold": 0, "standard_tickets": 0, "pickup_tickets": 0, "star_shards": 0}

        data = payload or {}
        stones = int(data.get("stones_placed", data.get("stones", 0)) or 0)
        if stones < 30:
            return {"capped": False, "gold": 0, "standard_tickets": 0, "pickup_tickets": 0, "star_shards": 0}

        bucket["cairn_settled"] = True
        std_ticket = 0
        pickup_ticket = 0
        bp_gain = 0
        if stones >= 90:
            gold_gain = 90
            shard_gain = 3
            if self._rng.random() < 0.40:
                pickup_ticket = 1
            else:
                std_ticket = 1
            if self._rng.random() < 0.30:
                bp_gain = 1
        else:
            gold_gain = 45
            shard_gain = 2
            if self._rng.random() < 0.50:
                std_ticket = 1

        credited = self._credit(
            gold=gold_gain,
            standard_tickets=std_ticket,
            pickup_tickets=pickup_ticket,
            star_shards=shard_gain,
            blueprints=bp_gain,
            save_now=True,
        )
        self._emit_notification("cairn.daily_settled", credited)
        return {"capped": False, "stones": stones, **credited}

    def _apply_utility_reward(
        self,
        *,
        source: str,
        count_key: str,
        source_cap: int,
        gold_amount: int,
        ticket_chance: float,
        star_shards: int = 0,
        focus_energy: int = 0,
    ) -> dict[str, Any]:
        bucket = self._ensure_daily_bucket()
        cnt = int(bucket.get(count_key, 0))
        if cnt >= source_cap:
            return {"capped": True, "gold": 0, "standard_tickets": 0, "star_shards": 0}
        bucket[count_key] = cnt + 1

        rem_gold = max(0, DAILY_UTILITY_GOLD_CAP - int(bucket.get("utility_gold", 0)))
        gold_gain = min(gold_amount, rem_gold)
        bucket["utility_gold"] = int(bucket.get("utility_gold", 0)) + gold_gain

        std_ticket = 0
        if int(bucket.get("utility_tickets", 0)) < DAILY_UTILITY_TICKET_CAP:
            if self._rng.random() < ticket_chance:
                std_ticket = 1
                bucket["utility_tickets"] = int(bucket.get("utility_tickets", 0)) + 1

        credited = self._credit(
            gold=gold_gain,
            standard_tickets=std_ticket,
            star_shards=star_shards,
            focus_energy=focus_energy,
            save_now=True,
        )
        self._emit_notification(source, credited)
        return {"capped": False, **credited}

    def on_micro_event_resolved(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        return self._apply_utility_reward(
            source="micro_event.resolved",
            count_key="micro_event_count",
            source_cap=DAILY_MICRO_EVENT_CAP,
            gold_amount=15,
            ticket_chance=0.15,
        )

    def on_outlook_meeting_finished(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        return self._apply_utility_reward(
            source="outlook.meeting_finished",
            count_key="outlook_count",
            source_cap=DAILY_OUTLOOK_CAP,
            gold_amount=20,
            ticket_chance=0.20,
            focus_energy=45,
        )

    def on_alarm_acknowledged(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        return self._apply_utility_reward(
            source="alarm.acknowledged",
            count_key="alarm_count",
            source_cap=DAILY_ALARM_CAP,
            gold_amount=15,
            ticket_chance=0.15,
            star_shards=1,
            focus_energy=15,
        )

    def on_cleaner_completed(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        return self._apply_utility_reward(
            source="cleaner.completed",
            count_key="cleaner_count",
            source_cap=DAILY_CLEANER_CAP,
            gold_amount=20,
            ticket_chance=0.15,
            star_shards=1,
            focus_energy=25,
        )

    def on_fishing_fish_caught(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        rarity = str((payload or {}).get("rarity", "Common"))
        if rarity not in {"Epic", "Legendary"}:
            return {"capped": False, "gold": 0, "standard_tickets": 0, "star_shards": 0}
        return self._apply_utility_reward(
            source="fishing.fish_caught",
            count_key="fishing_count",
            source_cap=DAILY_FISHING_CAP,
            gold_amount=15,
            ticket_chance=0.30,
        )

    def on_gacha_pull_completed(self, payload: Optional[Mapping[str, Any]] = None) -> list[dict[str, Any]]:
        """Checks cumulative pull milestones and syncs WalletBridge after pulls."""
        unlocked = self.check_pull_milestones()
        if self.wallet_bridge is not None and hasattr(self.wallet_bridge, "notify_sync"):
            try:
                self.wallet_bridge.notify_sync()
            except Exception:
                pass
        return unlocked

    def on_bonus_capsule_ready(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        """Credits an earned work/expedition bonus capsule (standard ticket) within daily cap (REQ-04.1)."""
        data = dict(payload or {})
        bucket = self._ensure_daily_bucket()
        daily_cap = max(1, min(10, int(data.get("daily_cap", DAILY_TOTAL_STANDARD_TICKET_CAP) or DAILY_TOTAL_STANDARD_TICKET_CAP)))
        used = int(bucket.get("bonus_capsules_today", 0) or 0)
        if used >= daily_cap:
            return {
                "credited": False,
                "capped": True,
                "daily_count": used,
                "daily_cap": daily_cap,
                "standard_tickets": 0,
            }

        bucket["bonus_capsules_today"] = used + 1
        credited = self._credit(
            standard_tickets=1,
            save_now=True,
            bypass_daily_ticket_cap=False,
        )
        # If daily standard ticket cap was already hit via other sources, still record bonus capsule credit
        if credited["standard_tickets"] <= 0:
            credited = self._credit(
                standard_tickets=1,
                save_now=True,
                bypass_daily_ticket_cap=True,
            )
        self._emit_notification("v25.bonus_capsule_ready", credited)
        return {
            "credited": True,
            "capped": False,
            "daily_count": bucket["bonus_capsules_today"],
            "daily_cap": daily_cap,
            "capsule_tier": str(data.get("capsule_tier", "bonus_v25")),
            **credited,
        }

    def check_pull_milestones(self) -> list[dict[str, Any]]:
        """Grants cumulative pull milestones (10, 30, 50, 100, and every +50 thereafter) once each."""
        total_pulls = int(getattr(self.state, "total_pulls", 0))
        claimed_list = getattr(self.state, "pull_milestones_claimed", None)
        if not isinstance(claimed_list, list):
            return []

        unlocked: list[dict[str, Any]] = []
        thresholds = sorted(CUMULATIVE_PULL_MILESTONES.keys())
        extra = 150
        while extra <= total_pulls:
            thresholds.append(extra)
            extra += 50

        for th in thresholds:
            if total_pulls >= th and th not in claimed_list:
                claimed_list.append(th)
                spec = CUMULATIVE_PULL_MILESTONES.get(
                    th,
                    {"pickup_ticket": 1, "standard_ticket": 2, "star_shards": 3},
                )
                credited = self._credit(
                    gold=int(spec.get("gold", 0)),
                    standard_tickets=int(spec.get("standard_ticket", 0)),
                    pickup_tickets=int(spec.get("pickup_ticket", 0)),
                    star_shards=int(spec.get("star_shards", 0)),
                    blueprints=int(spec.get("blueprints", 0)),
                    save_now=True,
                    bypass_daily_ticket_cap=True,
                )
                entry = {
                    "threshold": th,
                    "guaranteed_capsule": spec.get("guaranteed_capsule", ""),
                    **credited,
                }
                unlocked.append(entry)
                if self.event_bus is not None and hasattr(self.event_bus, "publish"):
                    self.event_bus.publish("milestone.unlocked", entry)
        return unlocked

    def get_daily_summary(self) -> dict[str, Any]:
        bucket = self._ensure_daily_bucket()
        return dict(bucket)
