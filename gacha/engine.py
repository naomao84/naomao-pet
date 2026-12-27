"""2-stage 5-tier GachaEngine with 3 banners, 10-pull Rare+ guarantee, and catalog/recycle adapters."""

from __future__ import annotations

import inspect
import math
import random
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Protocol, Sequence, runtime_checkable

from core.state import (
    CAMP_PROP_CATALOG,
    PET_HAT_CATALOG,
    RARE_STONE_CATALOG,
    RARITY_META_V2,
    normalize_rarity_v2,
)
from gacha.pity import (
    CRAFT_MILEAGE_THRESHOLD,
    RARITY_ORDER,
    RARITY_RANK,
    STARTER_MAX_PULLS,
    DualPityState,
    add_craft_mileage,
    advance_pity,
    compute_tier_probabilities,
    is_pity_active,
    normalize_banner_bucket,
    roll_tier,
)

# Duplicate craft_mileage & pet_xp defaults (mirrors docs/gacha-upgrade/07-reward-duplicate-recycle.md)
_DUP_MILEAGE: dict[str, int] = {
    "Common": 1,
    "Uncommon": 1,
    "Rare": 2,
    "Epic": 3,
    "Legendary": 5,
}
_DUP_PET_XP: dict[str, int] = {
    "Common": 12,
    "Uncommon": 15,
    "Rare": 20,
    "Epic": 30,
    "Legendary": 50,
}


@dataclass(frozen=True)
class BannerSpec:
    """Static definition of a gacha banner."""

    banner_id: str
    name: str
    bucket: str  # "standard" | "pickup" | "starter"
    ticket_type: str  # "standard" | "pickup" | "starter"
    single_gold: int
    ten_gold: int
    single_ticket: int = 1
    ten_ticket: int = 9
    is_pickup: bool = False
    featured_kind: Optional[str] = None
    max_pulls: Optional[int] = None


BANNERS: dict[str, BannerSpec] = {
    "standard": BannerSpec(
        banner_id="standard",
        name="상시 별빛 캡슐",
        bucket="standard",
        ticket_type="standard",
        single_gold=150,
        ten_gold=1350,
        single_ticket=1,
        ten_ticket=9,
    ),
    "pickup": BannerSpec(
        banner_id="pickup",
        name="테마 픽업 캡슐",
        bucket="pickup",
        ticket_type="pickup",
        single_gold=150,
        ten_gold=1350,
        single_ticket=1,
        ten_ticket=9,
        is_pickup=True,
    ),
    "pickup_hat": BannerSpec(
        banner_id="pickup_hat",
        name="모자 테마 픽업",
        bucket="pickup",
        ticket_type="pickup",
        single_gold=150,
        ten_gold=1350,
        single_ticket=1,
        ten_ticket=9,
        is_pickup=True,
        featured_kind="hat",
    ),
    "pickup_diorama": BannerSpec(
        banner_id="pickup_diorama",
        name="디오라마 테마 픽업",
        bucket="pickup",
        ticket_type="pickup",
        single_gold=150,
        ten_gold=1350,
        single_ticket=1,
        ten_ticket=9,
        is_pickup=True,
        featured_kind="diorama",
    ),
    "pickup_stone": BannerSpec(
        banner_id="pickup_stone",
        name="원석 테마 픽업",
        bucket="pickup",
        ticket_type="pickup",
        single_gold=150,
        ten_gold=1350,
        single_ticket=1,
        ten_ticket=9,
        is_pickup=True,
        featured_kind="stone",
    ),
    "starter": BannerSpec(
        banner_id="starter",
        name="스타터 20회 확정 캡슐",
        bucket="starter",
        ticket_type="starter",
        single_gold=120,
        ten_gold=1080,
        single_ticket=1,
        ten_ticket=9,
        max_pulls=STARTER_MAX_PULLS,
    ),
}


def get_banner_spec(banner_id: str) -> BannerSpec:
    bid = str(banner_id or "standard").strip().lower()
    if bid in BANNERS:
        return BANNERS[bid]
    bucket = normalize_banner_bucket(bid)
    return BANNERS[bucket]


@runtime_checkable
class CatalogAdapter(Protocol):
    """Protocol decoupling GachaEngine from gacha.catalog."""

    def get_pool_by_rarity(self, rarity: str, banner_id: str = "standard") -> list[dict[str, Any]]:
        ...

    def get_item(self, item_uid: str) -> Optional[dict[str, Any]]:
        ...

    def roll_shiny_variant(self, banner_id: str = "standard", rng: Optional[random.Random] = None) -> Optional[str]:
        ...


@runtime_checkable
class RecycleAdapter(Protocol):
    """Protocol decoupling GachaEngine from gacha.recycle."""

    def process_duplicate(
        self,
        state: Any,
        item_uid: str,
        rarity: str,
        *,
        shiny_variant: Optional[str] = None,
    ) -> dict[str, Any]:
        ...


def _normalize_item_dict(raw: Any, fallback_rarity: str = "Common") -> dict[str, Any]:
    """Converts GachaItem dataclass or dict into a normalized item dictionary."""
    if isinstance(raw, Mapping):
        d = dict(raw)
    else:
        d = {
            "uid": getattr(raw, "uid", None) or getattr(raw, "item_uid", None),
            "kind": getattr(raw, "kind", None) or getattr(raw, "category", "hat"),
            "key": getattr(raw, "key", None) or getattr(raw, "item_id", None) or getattr(raw, "id", ""),
            "name": getattr(raw, "name", ""),
            "icon": getattr(raw, "icon", "🎁"),
            "rarity": getattr(raw, "rarity", fallback_rarity),
            "featured": bool(getattr(raw, "featured", False)),
        }
    kind = str(d.get("kind") or d.get("category") or "hat").strip().lower()
    key = str(d.get("key") or d.get("item_id") or d.get("id") or "").strip()
    uid = str(d.get("uid") or d.get("item_uid") or f"{kind}:{key}")
    if ":" in uid and not key:
        kind, key = uid.split(":", 1)
    rarity = normalize_rarity_v2(str(d.get("rarity") or fallback_rarity))
    return {
        "uid": uid,
        "kind": kind,
        "key": key,
        "name": str(d.get("name") or key),
        "icon": str(d.get("icon") or "🎁"),
        "rarity": rarity,
        "featured": bool(d.get("featured", False)),
    }


class DefaultCatalogAdapter:
    """Delegates to gacha.catalog when available; falls back to core.state catalogs."""

    _SHINY_POOL: tuple[tuple[str, float], ...] = (
        ("pastel_prism", 0.50),
        ("midnight_neon", 0.30),
        ("champagne_gold", 0.20),
    )

    def _load_catalog_module(self) -> Optional[Any]:
        try:
            from gacha import catalog as _cat  # type: ignore

            return _cat
        except Exception:
            return None

    def _fallback_pool(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for hk, spec in PET_HAT_CATALOG.items():
            if hk == "none":
                continue
            items.append({
                "uid": f"hat:{hk}",
                "kind": "hat",
                "key": hk,
                "name": spec["name"],
                "icon": spec["icon"],
                "rarity": normalize_rarity_v2(spec.get("rarity", "Common")),
                "featured": False,
            })
        for pk, spec in CAMP_PROP_CATALOG.items():
            items.append({
                "uid": f"prop:{pk}",
                "kind": "prop",
                "key": pk,
                "name": spec["name"],
                "icon": spec["icon"],
                "rarity": normalize_rarity_v2(spec.get("rarity", "Common")),
                "featured": False,
            })
        for sk, spec in RARE_STONE_CATALOG.items():
            items.append({
                "uid": f"stone:{sk}",
                "kind": "stone",
                "key": sk,
                "name": spec["name"],
                "icon": spec["icon"],
                "rarity": "Uncommon",
                "featured": False,
            })
        return items

    def get_pool_by_rarity(self, rarity: str, banner_id: str = "standard") -> list[dict[str, Any]]:
        target = normalize_rarity_v2(rarity)
        mod = self._load_catalog_module()
        if mod is not None and hasattr(mod, "get_pool_by_rarity"):
            try:
                raw_list = mod.get_pool_by_rarity(target, banner_id=banner_id)
                normalized = [_normalize_item_dict(it, target) for it in (raw_list or [])]
                if normalized:
                    return normalized
            except TypeError:
                raw_list = mod.get_pool_by_rarity(target)
                normalized = [_normalize_item_dict(it, target) for it in (raw_list or [])]
                if normalized:
                    return normalized
            except Exception:
                pass

        pool = self._fallback_pool()
        exact = [it for it in pool if it["rarity"] == target]
        if exact:
            return exact
        # If a tier has no item in minimal fallback (e.g. Uncommon), fall back to nearest tier.
        return [it for it in pool if it["rarity"] == "Common"] or pool

    def get_item(self, item_uid: str) -> Optional[dict[str, Any]]:
        mod = self._load_catalog_module()
        if mod is not None and hasattr(mod, "get_item"):
            try:
                res = mod.get_item(item_uid)
                if res is not None:
                    return _normalize_item_dict(res)
            except Exception:
                pass
        for it in self._fallback_pool():
            if it["uid"] == item_uid:
                return it
        return None

    def roll_shiny_variant(
        self,
        banner_id: str = "standard",
        rng: Optional[random.Random] = None,
    ) -> Optional[str]:
        mod = self._load_catalog_module()
        if mod is not None and hasattr(mod, "roll_shiny_variant"):
            try:
                return mod.roll_shiny_variant(banner_id=banner_id, rng=rng)
            except TypeError:
                return mod.roll_shiny_variant(banner_id)
            except Exception:
                pass
        r = rng or random
        rate = 0.05 if normalize_banner_bucket(banner_id) == "pickup" else 0.035
        if r.random() >= rate:
            return None
        pick = r.random()
        acc = 0.0
        for variant_id, weight in self._SHINY_POOL:
            acc += weight
            if pick < acc:
                return variant_id
        return self._SHINY_POOL[0][0]


class DefaultRecycleAdapter:
    """Delegates to gacha.recycle.process_duplicate when available; otherwise applies v2 refund spec."""

    def _load_recycle_module(self) -> Optional[Any]:
        try:
            from gacha import recycle as _rec  # type: ignore

            return _rec
        except Exception:
            return None

    def process_duplicate(
        self,
        state: Any,
        item_uid: str,
        rarity: str,
        *,
        shiny_variant: Optional[str] = None,
    ) -> dict[str, Any]:
        tier = normalize_rarity_v2(rarity)
        mod = self._load_recycle_module()
        if mod is not None and hasattr(mod, "process_duplicate"):
            try:
                fn = mod.process_duplicate
                sig = inspect.signature(fn)
                kwargs: dict[str, Any] = {}
                if "shiny_variant" in sig.parameters:
                    kwargs["shiny_variant"] = shiny_variant
                res = fn(state, item_uid, tier, **kwargs)
                if isinstance(res, Mapping):
                    return {
                        "shard_gain": int(
                            res.get("shard_gain", res.get("shards_gained", res.get("star_shards", 0)))
                        ),
                        "mileage_gain": int(res.get("mileage_gain", res.get("craft_mileage_gain", 0))),
                        "bonus_standard_tickets": int(
                            res.get("bonus_standard_tickets", res.get("tickets_granted", 0))
                        ),
                        "awakened_star": int(res.get("awakened_star", res.get("star_level", 0))),
                        "pet_xp_gain": int(res.get("pet_xp_gain", _DUP_PET_XP.get(tier, 12))),
                    }
            except Exception:
                pass

        # Built-in v2 duplicate fallback matching 07-reward-duplicate-recycle.md
        base_shards = int(RARITY_META_V2.get(tier, RARITY_META_V2["Common"])["shard_refund"])
        stars_map = getattr(state, "awakened_stars", None)
        cur_star = int(stars_map.get(item_uid, 0)) if isinstance(stars_map, dict) else 0
        if cur_star >= 5:
            shard_gain = int(math.ceil(base_shards * 1.5))
            new_star = 5
        else:
            shard_gain = base_shards
            new_star = min(5, cur_star + 1)
            if isinstance(stars_map, dict):
                stars_map[item_uid] = new_star

        if hasattr(state, "star_shards"):
            state.star_shards = int(state.star_shards) + shard_gain
        elif hasattr(state, "treasures"):
            state.treasures["shiny_shard"] = int(state.treasures.get("shiny_shard", 0)) + shard_gain

        tokens = getattr(state, "duplication_tokens", None)
        if isinstance(tokens, dict):
            tokens[tier] = int(tokens.get(tier, 0)) + 1

        mileage_gain = int(_DUP_MILEAGE.get(tier, 1))
        cur_mileage = int(getattr(state, "craft_mileage", 0))
        new_mileage, bonus_tickets = add_craft_mileage(cur_mileage, mileage_gain)
        if hasattr(state, "craft_mileage"):
            state.craft_mileage = new_mileage
        if bonus_tickets > 0 and hasattr(state, "gacha_tickets") and isinstance(state.gacha_tickets, dict):
            state.gacha_tickets["standard"] = int(state.gacha_tickets.get("standard", 0)) + bonus_tickets

        xp_gain = int(_DUP_PET_XP.get(tier, 12))
        if hasattr(state, "add_pet_xp"):
            state.add_pet_xp(xp_gain)

        return {
            "shard_gain": shard_gain,
            "mileage_gain": mileage_gain,
            "bonus_standard_tickets": bonus_tickets,
            "awakened_star": new_star,
            "pet_xp_gain": xp_gain,
        }


@dataclass
class PullItemResult:
    """Single item outcome from a 2-stage gacha roll."""

    item_uid: str
    kind: str
    key: str
    name: str
    icon: str
    rarity: str
    badge: str
    color: str
    symbol: str
    is_duplicate: bool
    is_featured: bool = False
    pity_triggered: bool = False
    guarantee_triggered: bool = False
    shiny_variant: Optional[str] = None
    shard_gain: int = 0
    mileage_gain: int = 0
    bonus_standard_tickets: int = 0
    awakened_star: int = 0
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_uid": self.item_uid,
            "item": {
                "uid": self.item_uid,
                "kind": self.kind,
                "key": self.key,
                "name": self.name,
                "icon": self.icon,
                "rarity": self.rarity,
                "owned": self.is_duplicate,
                "shiny_variant": self.shiny_variant,
            },
            "kind": self.kind,
            "key": self.key,
            "name": self.name,
            "icon": self.icon,
            "rarity": self.rarity,
            "badge": self.badge,
            "color": self.color,
            "symbol": self.symbol,
            "is_duplicate": self.is_duplicate,
            "is_featured": self.is_featured,
            "pity_triggered": self.pity_triggered,
            "guarantee_triggered": self.guarantee_triggered,
            "shiny_variant": self.shiny_variant,
            "shard_gain": self.shard_gain,
            "mileage_gain": self.mileage_gain,
            "bonus_standard_tickets": self.bonus_standard_tickets,
            "awakened_star": self.awakened_star,
            "message": self.message,
        }


@dataclass
class PullBatchResult:
    """Batch outcome for a 1-pull or 10-pull gacha transaction."""

    ok: bool
    banner_id: str
    count: int
    results: list[PullItemResult] = field(default_factory=list)
    gold_spent: int = 0
    tickets_spent: int = 0
    ticket_type: str = ""
    total_shard_gain: int = 0
    bonus_standard_tickets: int = 0
    highest_rarity: str = "Common"
    pity_after: dict[str, Any] = field(default_factory=dict)
    starter_pulls_used: int = 0
    starter_archived: bool = False
    error: str = ""
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "banner_id": self.banner_id,
            "count": self.count,
            "results": [r.to_dict() for r in self.results],
            "gold_spent": self.gold_spent,
            "tickets_spent": self.tickets_spent,
            "ticket_type": self.ticket_type,
            "total_shard_gain": self.total_shard_gain,
            "bonus_standard_tickets": self.bonus_standard_tickets,
            "highest_rarity": self.highest_rarity,
            "pity_after": dict(self.pity_after),
            "starter_pulls_used": self.starter_pulls_used,
            "starter_archived": self.starter_archived,
            "error": self.error,
            "message": self.message,
        }


class GachaEngine:
    """Stateless-friendly 2-stage F2P gacha roller bound to AmbientCompanionState."""

    def __init__(
        self,
        state: Any,
        *,
        world_store: Optional[Any] = None,
        event_bus: Optional[Any] = None,
        catalog_adapter: Optional[CatalogAdapter] = None,
        recycle_adapter: Optional[RecycleAdapter] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.state = state
        self.world_store = world_store
        self.event_bus = event_bus
        self.catalog: CatalogAdapter = catalog_adapter or DefaultCatalogAdapter()
        self.recycle: RecycleAdapter = recycle_adapter or DefaultRecycleAdapter()
        self._rng = rng
        self._bonus_capsule_unsub: Optional[Any] = None
        self.bonus_capsules_ready: int = 0

    def attach_event_bus(self, event_bus: Any) -> "GachaEngine":
        """Subscribes GachaEngine to `v25.bonus_capsule_ready` so earned work/expedition capsules are tracked."""
        if self._bonus_capsule_unsub is not None:
            try:
                self._bonus_capsule_unsub()
            except Exception:
                pass
            self._bonus_capsule_unsub = None
        self.event_bus = event_bus
        if self.event_bus is not None and hasattr(self.event_bus, "subscribe"):
            self._bonus_capsule_unsub = self.event_bus.subscribe(
                "v25.bonus_capsule_ready", self.on_bonus_capsule_ready
            )
        return self

    def on_bonus_capsule_ready(self, payload: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        """Records an earned v25 bonus capsule; credits +1 standard ticket if not already credited by Economy."""
        data = dict(payload or {})
        self.bonus_capsules_ready += 1
        # Only credit ticket here if CoreLoopRewardBridge isn't already tracking bonus_capsules_today
        bucket = getattr(self.state, "daily_economy_state", None)
        credited_by_bridge = isinstance(bucket, dict) and int(bucket.get("bonus_capsules_today", 0) or 0) >= int(
            data.get("daily_count", 1) or 1
        )
        ticket_added = 0
        if not credited_by_bridge:
            tickets = getattr(self.state, "gacha_tickets", None)
            if isinstance(tickets, dict):
                tickets["standard"] = int(tickets.get("standard", 0) or 0) + 1
                ticket_added = 1
        return {
            "bonus_capsules_ready": self.bonus_capsules_ready,
            "ticket_added": ticket_added,
            "capsule_tier": str(data.get("capsule_tier", "bonus_v25")),
        }

    def open_bonus_capsule(
        self,
        banner_id: str = "standard",
        *,
        rng: Optional[random.Random] = None,
        auto_save: bool = True,
    ) -> PullBatchResult:
        """Opens one earned work/expedition bonus capsule using standard ticket (or free if ready)."""
        use_free = False
        tickets = getattr(self.state, "gacha_tickets", None)
        avail_std = int(tickets.get("standard", 0) or 0) if isinstance(tickets, dict) else 0
        if avail_std <= 0 and self.bonus_capsules_ready > 0:
            use_free = True
        if self.bonus_capsules_ready > 0:
            self.bonus_capsules_ready -= 1
        return self.pull(
            banner_id,
            count=1,
            use_ticket=True,
            spend_currency=not use_free,
            rng=rng,
            auto_save=auto_save,
        )

    def get_cost(self, banner_id: str, count: int = 1) -> tuple[int, int, str]:
        """Returns (gold_cost, ticket_cost, ticket_type) for count in (1, 10)."""
        spec = get_banner_spec(banner_id)
        if count == 10:
            return spec.ten_gold, spec.ten_ticket, spec.ticket_type
        return spec.single_gold * count, spec.single_ticket * count, spec.ticket_type

    def _get_pity(self, bucket: str) -> DualPityState:
        pity_map = getattr(self.state, "pity_states", None)
        if isinstance(pity_map, dict):
            return DualPityState.from_dict(pity_map.get(bucket))
        return DualPityState()

    def _save_pity(self, bucket: str, pity: DualPityState) -> None:
        pity_map = getattr(self.state, "pity_states", None)
        if isinstance(pity_map, dict):
            pity_map[bucket] = pity.to_dict()
        if bucket == "standard" and hasattr(self.state, "pity_counter"):
            self.state.pity_counter = int(pity.pity_leg)

    def _is_owned(self, kind: str, key: str) -> bool:
        if kind == "hat":
            return key in getattr(self.state, "unlocked_hats", ())
        if kind == "prop":
            return key in getattr(self.state, "unlocked_props", ())
        if kind == "diorama":
            return key in getattr(self.state, "unlocked_dioramas", ())
        if kind == "stone":
            return key in getattr(self.state, "unlocked_rare_stones", ())
        return False

    def _grant_new_item(self, item: dict[str, Any], *, auto_equip: bool = True) -> None:
        kind = item["kind"]
        key = item["key"]
        if kind == "hat":
            if hasattr(self.state, "unlock_hat"):
                self.state.unlock_hat(key)
            elif hasattr(self.state, "unlocked_hats") and key not in self.state.unlocked_hats:
                self.state.unlocked_hats.append(key)
            if auto_equip and hasattr(self.state, "equipped_hat"):
                self.state.equipped_hat = key
        elif kind == "prop":
            if hasattr(self.state, "unlock_prop"):
                self.state.unlock_prop(key, auto_activate=auto_equip)
            elif hasattr(self.state, "unlocked_props") and key not in self.state.unlocked_props:
                self.state.unlocked_props.append(key)
        elif kind == "diorama":
            if hasattr(self.state, "unlock_diorama"):
                self.state.unlock_diorama(key)
            elif hasattr(self.state, "unlocked_dioramas") and key not in self.state.unlocked_dioramas:
                self.state.unlocked_dioramas.append(key)
        elif kind == "stone":
            if hasattr(self.state, "unlock_rare_stone"):
                self.state.unlock_rare_stone(key)
            elif hasattr(self.state, "unlocked_rare_stones") and key not in self.state.unlocked_rare_stones:
                self.state.unlocked_rare_stones.append(key)

        tag_key = item["uid"]
        newly = getattr(self.state, "newly_unlocked_keys", None)
        if isinstance(newly, list) and tag_key not in newly:
            newly.append(tag_key)

        if hasattr(self.state, "add_pet_xp"):
            self.state.add_pet_xp(28)

    def _record_shiny_variant(self, item_uid: str, variant_id: Optional[str]) -> None:
        if not variant_id:
            return
        variants = getattr(self.state, "shiny_variants", None)
        if isinstance(variants, dict):
            cur = variants.setdefault(item_uid, [])
            if variant_id not in cur:
                cur.append(variant_id)

    def _pick_stage2_item(
        self,
        spec: BannerSpec,
        rarity: str,
        pity: DualPityState,
        rng: Any,
    ) -> tuple[dict[str, Any], Optional[bool]]:
        """Stage 2: selects an item within the rolled rarity tier (with 50/50 pickup rule)."""
        pool = self.catalog.get_pool_by_rarity(rarity, banner_id=spec.banner_id)
        if not pool:
            pool = DefaultCatalogAdapter().get_pool_by_rarity(rarity, banner_id=spec.banner_id)

        if spec.is_pickup and rarity in {"Epic", "Legendary"}:
            featured = [it for it in pool if it.get("featured")]
            if not featured and spec.featured_kind:
                featured = [it for it in pool if it.get("kind") == spec.featured_kind]
            if not featured and len(pool) >= 2:
                # Deterministic featured partition when banner pool has no explicit featured flag
                ordered = sorted(pool, key=lambda x: x["uid"])
                featured = ordered[: max(1, len(ordered) // 2)]
            featured_uids = {it["uid"] for it in featured}
            non_featured = [it for it in pool if it["uid"] not in featured_uids]

            if featured and non_featured:
                guaranteed = pity.pickup_guaranteed if rarity == "Legendary" else pity.epic_pickup_guaranteed
                if guaranteed or rng.random() < 0.5:
                    return dict(rng.choice(featured)), True
                return dict(rng.choice(non_featured)), False
            if featured:
                return dict(rng.choice(featured)), True

        # Starter banner gives unowned items 2.0x preference within the rolled tier
        if spec.bucket == "starter" and len(pool) > 1:
            weights = [1.0 if self._is_owned(it["kind"], it["key"]) else 2.0 for it in pool]
            return dict(rng.choices(pool, weights=weights, k=1)[0]), None

        return dict(rng.choice(pool)), None

    def _sync_world_store(self) -> None:
        if self.world_store is None:
            return
        if hasattr(self.state, "gold"):
            self.world_store.gold = max(0, int(self.state.gold))
        if hasattr(self.state, "star_shards"):
            self.world_store.star_shards = max(0, int(self.state.star_shards))
        if hasattr(self.world_store, "save"):
            self.world_store.save()

    def roll_single(
        self,
        banner_id: str = "standard",
        *,
        use_ticket: bool = True,
        spend_currency: bool = True,
        auto_save: bool = True,
        rng: Optional[random.Random] = None,
    ) -> PullBatchResult:
        return self.pull(
            banner_id=banner_id,
            count=1,
            use_ticket=use_ticket,
            spend_currency=spend_currency,
            auto_save=auto_save,
            rng=rng,
        )

    def roll_ten(
        self,
        banner_id: str = "standard",
        *,
        use_ticket: bool = True,
        spend_currency: bool = True,
        auto_save: bool = True,
        rng: Optional[random.Random] = None,
    ) -> PullBatchResult:
        return self.pull(
            banner_id=banner_id,
            count=10,
            use_ticket=use_ticket,
            spend_currency=spend_currency,
            auto_save=auto_save,
            rng=rng,
        )

    def pull(
        self,
        banner_id: str = "standard",
        count: int = 1,
        *,
        use_ticket: bool = True,
        spend_currency: bool = True,
        auto_save: bool = True,
        rng: Optional[random.Random] = None,
    ) -> PullBatchResult:
        """Executes a 1-pull or 10-pull transaction with atomic cost deduction and 2-stage rolls."""
        if count not in (1, 10):
            return PullBatchResult(
                ok=False,
                banner_id=str(banner_id),
                count=int(count),
                error="invalid_count",
                message="뽑기 횟수는 1회 또는 10연차만 지원해요.",
            )

        spec = get_banner_spec(banner_id)
        bucket = spec.bucket
        pity = self._get_pity(bucket)
        used_starter = int(getattr(self.state, "starter_pulls_used", 0))
        starter_archived = bool(getattr(self.state, "starter_archived", False)) or (
            used_starter >= STARTER_MAX_PULLS
        )

        # Starter 20-pull hard cap & archive check
        if bucket == "starter":
            if starter_archived or used_starter >= STARTER_MAX_PULLS:
                if hasattr(self.state, "starter_archived"):
                    self.state.starter_archived = True
                return PullBatchResult(
                    ok=False,
                    banner_id=spec.banner_id,
                    count=count,
                    pity_after=pity.to_dict(),
                    starter_pulls_used=used_starter,
                    starter_archived=True,
                    error="starter_archived",
                    message="스타터 20회 한정 배너를 모두 완료했어요! 상시/픽업 배너를 이용해 주세요.",
                )
            if used_starter + count > STARTER_MAX_PULLS:
                remaining = STARTER_MAX_PULLS - used_starter
                return PullBatchResult(
                    ok=False,
                    banner_id=spec.banner_id,
                    count=count,
                    pity_after=pity.to_dict(),
                    starter_pulls_used=used_starter,
                    starter_archived=False,
                    error="starter_limit_exceeded",
                    message=f"스타터 배너 잔여 횟수가 {remaining}회뿐이에요. 단차로 뽑아 주세요.",
                )

        # Atomic payment validation & deduction
        gold_spent = 0
        tickets_spent = 0
        ticket_type = spec.ticket_type
        if spend_currency:
            gold_cost, ticket_cost, ticket_type = self.get_cost(spec.banner_id, count)
            tickets_dict = getattr(self.state, "gacha_tickets", None)
            avail_tickets = int(tickets_dict.get(ticket_type, 0)) if isinstance(tickets_dict, dict) else 0
            avail_gold = int(getattr(self.state, "gold", 0))

            if use_ticket and avail_tickets >= ticket_cost and isinstance(tickets_dict, dict):
                tickets_dict[ticket_type] = avail_tickets - ticket_cost
                tickets_spent = ticket_cost
            elif avail_gold >= gold_cost:
                self.state.gold = avail_gold - gold_cost
                gold_spent = gold_cost
            else:
                return PullBatchResult(
                    ok=False,
                    banner_id=spec.banner_id,
                    count=count,
                    pity_after=pity.to_dict(),
                    starter_pulls_used=used_starter,
                    starter_archived=starter_archived,
                    error="insufficient_funds",
                    message=(
                        f"재화가 부족해요! ({avail_gold:,}G / 필요 {gold_cost:,}G"
                        f" 또는 {ticket_type} 티켓 {ticket_cost}장)"
                    ),
                )

        r = rng or self._rng or random
        results: list[PullItemResult] = []
        rare_plus_hit = False
        total_shard_gain = 0
        total_bonus_tickets = 0
        highest_rank = 0
        highest_rarity = "Common"
        had_starter_epic_before = bool(getattr(self.state, "starter_epic_obtained", False))

        for idx in range(count):
            guarantee_rare_plus = (count == 10 and idx == 9 and not rare_plus_hit)
            hard_pity, _soft_pity = is_pity_active(spec.banner_id, pity)
            rolled_tier = roll_tier(
                spec.banner_id,
                pity,
                guarantee_rare_plus=guarantee_rare_plus,
                rng=r,
            )
            if RARITY_RANK[rolled_tier] >= RARITY_RANK["Rare"]:
                rare_plus_hit = True
            if RARITY_RANK[rolled_tier] > highest_rank:
                highest_rank = RARITY_RANK[rolled_tier]
                highest_rarity = rolled_tier

            item, won_featured = self._pick_stage2_item(spec, rolled_tier, pity, r)
            shiny = self.catalog.roll_shiny_variant(spec.banner_id, rng=r)

            # Advance pity strictly by won rarity (never by duplicate status)
            advance_pity(pity, rolled_tier, banner_id=spec.banner_id, won_featured=won_featured)

            is_dup = self._is_owned(item["kind"], item["key"])
            rmeta = RARITY_META_V2.get(rolled_tier, RARITY_META_V2["Common"])
            shard_gain = 0
            mileage_gain = 0
            bonus_tickets = 0
            awakened_star = 0

            if is_dup:
                dup_info = self.recycle.process_duplicate(
                    self.state,
                    item["uid"],
                    rolled_tier,
                    shiny_variant=shiny,
                )
                shard_gain = int(dup_info.get("shard_gain", 0))
                mileage_gain = int(dup_info.get("mileage_gain", 0))
                bonus_tickets = int(dup_info.get("bonus_standard_tickets", 0))
                awakened_star = int(dup_info.get("awakened_star", 0))
                total_shard_gain += shard_gain
                total_bonus_tickets += bonus_tickets
                self._record_shiny_variant(item["uid"], shiny)
                msg = (
                    f"🎁 뽑기 결과: [{rmeta['badge']}] {item['icon']} {item['name']} (중복)\n"
                    f"➔ ✨ 별조각 +{shard_gain}개 환급! (각성 ★{awakened_star})"
                )
            else:
                self._grant_new_item(item, auto_equip=(count == 1 or idx == 0))
                self._record_shiny_variant(item["uid"], shiny)
                pity_tag = " 🍀[천장 당첨!]" if hard_pity else ""
                shiny_tag = f" ✨[{shiny}]" if shiny else ""
                msg = f"🎉 새 아이템 당첨!{pity_tag}{shiny_tag}\n[{rmeta['badge']}] {item['icon']} [{item['name']}]"

            if hasattr(self.state, "total_capsules_opened"):
                self.state.total_capsules_opened = int(self.state.total_capsules_opened) + 1
            if hasattr(self.state, "total_pulls"):
                self.state.total_pulls = int(self.state.total_pulls) + 1

            if bucket == "starter":
                used_starter += 1
                if rolled_tier in {"Epic", "Legendary"} and hasattr(self.state, "starter_epic_obtained"):
                    self.state.starter_epic_obtained = True

            results.append(
                PullItemResult(
                    item_uid=item["uid"],
                    kind=item["kind"],
                    key=item["key"],
                    name=item["name"],
                    icon=item["icon"],
                    rarity=rolled_tier,
                    badge=str(rmeta["badge"]),
                    color=str(rmeta["color"]),
                    symbol=str(rmeta["symbol"]),
                    is_duplicate=is_dup,
                    is_featured=bool(won_featured),
                    pity_triggered=bool(hard_pity),
                    guarantee_triggered=bool(guarantee_rare_plus),
                    shiny_variant=shiny,
                    shard_gain=shard_gain,
                    mileage_gain=mileage_gain,
                    bonus_standard_tickets=bonus_tickets,
                    awakened_star=awakened_star,
                    message=msg,
                )
            )

        # Persist starter completion & early-winner graduation bonus
        if bucket == "starter":
            if hasattr(self.state, "starter_pulls_used"):
                self.state.starter_pulls_used = used_starter
            if used_starter >= STARTER_MAX_PULLS:
                starter_archived = True
                if hasattr(self.state, "starter_archived"):
                    self.state.starter_archived = True
                if had_starter_epic_before:
                    # Early Epic+ winner graduation bonus (10-reward-retention-milestones.md)
                    if hasattr(self.state, "star_shards"):
                        self.state.star_shards = int(self.state.star_shards) + 3
                    if self.world_store is not None:
                        self.world_store.blueprints = int(getattr(self.world_store, "blueprints", 0)) + 1

        self._save_pity(bucket, pity)

        if results and hasattr(self.state, "last_gacha_result"):
            best = max(results, key=lambda x: RARITY_RANK[x.rarity])
            self.state.last_gacha_result = best.to_dict()

        if auto_save and hasattr(self.state, "save"):
            self.state.save()
        if auto_save:
            self._sync_world_store()

        summary_msg = (
            results[0].message
            if count == 1
            else f"🎁 {spec.name} 10연차 완료! 최고 등급: {RARITY_META_V2[highest_rarity]['badge']}"
        )
        batch = PullBatchResult(
            ok=True,
            banner_id=spec.banner_id,
            count=count,
            results=results,
            gold_spent=gold_spent,
            tickets_spent=tickets_spent,
            ticket_type=ticket_type if tickets_spent > 0 else "",
            total_shard_gain=total_shard_gain,
            bonus_standard_tickets=total_bonus_tickets,
            highest_rarity=highest_rarity,
            pity_after=pity.to_dict(),
            starter_pulls_used=used_starter,
            starter_archived=starter_archived,
            message=summary_msg,
        )

        if self.event_bus is not None and hasattr(self.event_bus, "publish"):
            self.event_bus.publish("gacha.pull_completed", batch.to_dict())

        return batch


def simulate_pulls(
    banner_id: str = "standard",
    total_pulls: int = 100_000,
    *,
    seed: int = 42,
    ten_pull_mode: bool = False,
) -> dict[str, Any]:
    """Fast pure-Python Monte-Carlo simulator over the exact Stage-1 pity engine."""
    rng = random.Random(seed)
    pity = DualPityState()
    counts: dict[str, int] = {r: 0 for r in RARITY_ORDER}
    max_pity_leg_seen = 0
    max_pity_epic_seen = 0
    ten_pull_rare_plus_failures = 0

    if ten_pull_mode:
        batches = max(1, total_pulls // 10)
        actual_pulls = batches * 10
        for _ in range(batches):
            rare_plus_hit = False
            for idx in range(10):
                guarantee = (idx == 9 and not rare_plus_hit)
                tier = roll_tier(banner_id, pity, guarantee_rare_plus=guarantee, rng=rng)
                counts[tier] += 1
                if RARITY_RANK[tier] >= RARITY_RANK["Rare"]:
                    rare_plus_hit = True
                advance_pity(pity, tier, banner_id=banner_id)
                if pity.pity_leg > max_pity_leg_seen:
                    max_pity_leg_seen = pity.pity_leg
                if pity.pity_epic > max_pity_epic_seen:
                    max_pity_epic_seen = pity.pity_epic
            if not rare_plus_hit:
                ten_pull_rare_plus_failures += 1
    else:
        actual_pulls = max(1, int(total_pulls))
        for _ in range(actual_pulls):
            tier = roll_tier(banner_id, pity, guarantee_rare_plus=False, rng=rng)
            counts[tier] += 1
            advance_pity(pity, tier, banner_id=banner_id)
            if pity.pity_leg > max_pity_leg_seen:
                max_pity_leg_seen = pity.pity_leg
            if pity.pity_epic > max_pity_epic_seen:
                max_pity_epic_seen = pity.pity_epic

    leg_hits = counts["Legendary"]
    epic_plus_hits = counts["Epic"] + counts["Legendary"]
    return {
        "banner_id": banner_id,
        "total_pulls": actual_pulls,
        "counts": counts,
        "rates": {r: counts[r] / actual_pulls for r in RARITY_ORDER},
        "eff_leg_rate": leg_hits / actual_pulls,
        "expected_pulls_per_leg": (actual_pulls / leg_hits) if leg_hits else float("inf"),
        "eff_epic_plus_rate": epic_plus_hits / actual_pulls,
        "max_pity_leg_seen": max_pity_leg_seen,
        "max_pity_epic_seen": max_pity_epic_seen,
        "ten_pull_rare_plus_failures": ten_pull_rare_plus_failures,
    }
