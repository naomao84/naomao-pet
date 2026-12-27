"""Zero-waste duplicate recycle, token synthesis, 1-5 star awakening passives, and direct-buy shop."""

from __future__ import annotations

import math
import random
from typing import Any, Optional

from gacha.catalog import (
    GACHA_CATALOG,
    RARITIES,
    RARITY_META_V2,
    get_item,
    get_pool_by_rarity,
    parse_item_uid,
    roll_shiny_variant,
    sync_legacy_catalogs,
)

DUPLICATE_SHARD_REFUND: dict[str, int] = {
    "Common": 1,
    "Uncommon": 2,
    "Rare": 4,
    "Epic": 10,
    "Legendary": 25,
}

# 1.5x rounded up when item is already at max awakening (★5)
OVERFLOW_SHARD_REFUND: dict[str, int] = {
    r: int(math.ceil(v * 1.5)) for r, v in DUPLICATE_SHARD_REFUND.items()
}

CRAFT_MILEAGE_BY_RARITY: dict[str, int] = {
    "Common": 1,
    "Uncommon": 1,
    "Rare": 2,
    "Epic": 3,
    "Legendary": 5,
}
CRAFT_MILEAGE_THRESHOLD: int = 100

DUPE_XP_BY_RARITY: dict[str, int] = {
    "Common": 12,
    "Uncommon": 15,
    "Rare": 20,
    "Epic": 30,
    "Legendary": 50,
}

DIRECT_EXCHANGE_COSTS: dict[str, int] = {
    "Common": 5,
    "Uncommon": 10,
    "Rare": 20,
    "Epic": 45,
    "Legendary": 100,
}

FUSION_RECIPES: dict[str, dict[str, Any]] = {
    "Common": {
        "from_rarity": "Common",
        "to_rarity": "Uncommon",
        "cost_tokens": 5,
        "fallback_shards": 4,
        "fallback_ticket_type": "standard",
        "fallback_tickets": 1,
    },
    "Uncommon": {
        "from_rarity": "Uncommon",
        "to_rarity": "Rare",
        "cost_tokens": 4,
        "fallback_shards": 8,
        "fallback_ticket_type": "standard",
        "fallback_tickets": 1,
    },
    "Rare": {
        "from_rarity": "Rare",
        "to_rarity": "Epic",
        "cost_tokens": 4,
        "fallback_shards": 20,
        "fallback_ticket_type": "pickup",
        "fallback_tickets": 1,
    },
    "Epic": {
        "from_rarity": "Epic",
        "to_rarity": "Legendary",
        "cost_tokens": 3,
        "fallback_shards": 50,
        "fallback_ticket_type": "pickup",
        "fallback_tickets": 2,
    },
}

AWAKENING_MAX_STAR: int = 5

# Duplicates needed for each star step (★1..★5)
AWAKENING_STEP_COSTS: dict[str, tuple[int, ...]] = {
    "Common": (1, 2, 3, 4, 5),      # cumulative: 1, 3, 6, 10, 15
    "Uncommon": (1, 2, 3, 4, 5),    # cumulative: 1, 3, 6, 10, 15
    "Rare": (1, 1, 2, 2, 3),        # cumulative: 1, 2, 4, 6, 9
    "Epic": (1, 1, 1, 2, 2),        # cumulative: 1, 2, 3, 5, 7
    "Legendary": (1, 1, 1, 1, 1),   # cumulative: 1, 2, 3, 4, 5
}

AWAKENING_CAPS: dict[str, float] = {
    "gold_pct": 0.25,
    "xp_pct": 0.25,
    "expedition_pct": 0.15,
    "focus_energy_pct": 0.15,
}


# ---------------------------------------------------------------------------
# Duck-typed state helpers (compatible with AmbientCompanionState & dicts)
# ---------------------------------------------------------------------------

def _get_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _set_attr(obj: Any, name: str, value: Any) -> None:
    if isinstance(obj, dict):
        obj[name] = value
    else:
        setattr(obj, name, value)


def _ensure_dict(obj: Any, primary: str, alias: Optional[str] = None) -> dict[str, Any]:
    val = _get_attr(obj, primary, None)
    if not isinstance(val, dict):
        alt = _get_attr(obj, alias, None) if alias else None
        val = dict(alt) if isinstance(alt, dict) else {}
        _set_attr(obj, primary, val)
    if alias:
        _set_attr(obj, alias, val)
    return val


def get_star_shards(state: Any, world_store: Any = None) -> int:
    vals: list[int] = []
    if world_store is not None:
        vals.append(max(0, int(_get_attr(world_store, "star_shards", 0) or 0)))
    direct = _get_attr(state, "star_shards", None)
    if direct is not None:
        vals.append(max(0, int(direct or 0)))
    treasures = _get_attr(state, "treasures", None)
    if isinstance(treasures, dict):
        vals.append(max(0, int(treasures.get("shiny_shard", 0) or 0)))
    return max(vals) if vals else 0


def set_star_shards(state: Any, amount: int, world_store: Any = None) -> int:
    amt = max(0, int(amount))
    if isinstance(state, dict):
        state["star_shards"] = amt
        if isinstance(state.get("treasures"), dict):
            state["treasures"]["shiny_shard"] = amt
    else:
        if hasattr(state, "star_shards") or not hasattr(state, "treasures"):
            setattr(state, "star_shards", amt)
        treasures = getattr(state, "treasures", None)
        if isinstance(treasures, dict):
            treasures["shiny_shard"] = amt
    if world_store is not None:
        _set_attr(world_store, "star_shards", amt)
    return amt


def add_star_shards(state: Any, delta: int, world_store: Any = None) -> int:
    cur = get_star_shards(state, world_store=world_store)
    return set_star_shards(state, cur + int(delta), world_store=world_store)


def add_gacha_ticket(state: Any, ticket_type: str, count: int = 1) -> int:
    """Adds standard/pickup/starter ticket to state.gacha_tickets dict."""
    t_key = str(ticket_type or "standard").replace("_ticket", "")
    tickets = _ensure_dict(state, "gacha_tickets")
    tickets.setdefault("standard", 0)
    tickets.setdefault("pickup", 0)
    tickets.setdefault("starter", 0)
    tickets[t_key] = max(0, int(tickets.get(t_key, 0) or 0) + int(count))
    return tickets[t_key]


def get_duplication_tokens(state: Any) -> dict[str, int]:
    toks = _ensure_dict(state, "duplication_tokens", alias="dupe_tokens")
    for r in RARITIES:
        toks.setdefault(r, 0)
    return toks


def get_total_duplication_tokens(state: Any) -> int:
    """Returns total duplicate recycle tokens across all rarity buckets."""
    toks = get_duplication_tokens(state)
    return sum(max(0, int(toks.get(r, 0) or 0)) for r in RARITIES)


def spend_duplication_tokens(state: Any, amount: int) -> bool:
    """Atomically spends duplicate tokens across rarity buckets (lowest rarity first)."""
    need = max(0, int(amount))
    if need == 0:
        return True
    toks = get_duplication_tokens(state)
    if get_total_duplication_tokens(state) < need:
        return False
    rem = need
    for r in RARITIES:
        if rem <= 0:
            break
        have = max(0, int(toks.get(r, 0) or 0))
        take = min(have, rem)
        if take > 0:
            toks[r] = have - take
            rem -= take
    return True


def spend_upgrade_currency(
    state: Any,
    currency: str,
    amount: int,
    world_store: Any = None,
) -> bool:
    """Spends star_shards or duplication_tokens for v25 functional upgrades."""
    need = max(0, int(amount))
    cur_key = str(currency or "").strip().lower()
    if need == 0:
        return True
    if cur_key in ("star_shards", "shiny_shard", "shards"):
        have = get_star_shards(state, world_store=world_store)
        if have < need:
            return False
        set_star_shards(state, have - need, world_store=world_store)
        return True
    if cur_key in ("duplication_tokens", "dupe_tokens", "tokens"):
        return spend_duplication_tokens(state, need)
    return False


def get_awakened_stars_map(state: Any) -> dict[str, int]:
    return _ensure_dict(state, "awakened_stars", alias="awakening_levels")


def get_awakening_dupes_map(state: Any) -> dict[str, int]:
    return _ensure_dict(state, "awakening_dupes")


def compute_star_for_dupes(rarity: str, dupe_count: int) -> int:
    steps = AWAKENING_STEP_COSTS.get(rarity, AWAKENING_STEP_COSTS["Common"])
    rem = max(0, int(dupe_count))
    star = 0
    for req in steps:
        if rem >= req:
            rem -= req
            star += 1
        else:
            break
    return min(AWAKENING_MAX_STAR, star)


def is_item_owned(state: Any, item_uid: str, diorama_store: Any = None) -> bool:
    kind, key = parse_item_uid(item_uid)
    if kind == "hat":
        return key in (_get_attr(state, "unlocked_hats", ()) or ())
    if kind == "prop":
        return key in (_get_attr(state, "unlocked_props", ()) or ())
    if kind == "stone":
        return key in (_get_attr(state, "unlocked_rare_stones", ()) or ())
    if kind == "diorama":
        if diorama_store is not None and hasattr(diorama_store, "is_unlocked"):
            return bool(diorama_store.is_unlocked(key))
        return key in (_get_attr(state, "unlocked_dioramas", ()) or ())
    if kind == "fish":
        fish_codex = _get_attr(state, "fish_codex", None)
        if isinstance(fish_codex, dict) and key in fish_codex:
            return True
        return key in (_get_attr(state, "aquarium_fish", ()) or ())
    return False


def unlock_item_on_state(
    state: Any,
    item_uid: str,
    diorama_store: Any = None,
    auto_activate_prop: bool = True,
) -> bool:
    """Unlocks an item on AmbientCompanionState / DioramaStateStore / dict. Returns True if newly unlocked."""
    kind, key = parse_item_uid(item_uid)
    if kind == "hat":
        if hasattr(state, "unlock_hat") and state.unlock_hat(key):
            return True
        hats = list(_get_attr(state, "unlocked_hats", []) or [])
        if key not in hats:
            hats.append(key)
            _set_attr(state, "unlocked_hats", hats)
            return True
        return False
    if kind == "prop":
        if hasattr(state, "unlock_prop") and state.unlock_prop(key, auto_activate=auto_activate_prop):
            return True
        props = list(_get_attr(state, "unlocked_props", []) or [])
        if key not in props:
            props.append(key)
            _set_attr(state, "unlocked_props", props)
            if auto_activate_prop:
                act = list(_get_attr(state, "active_props", []) or [])
                if key not in act:
                    act.append(key)
                    _set_attr(state, "active_props", act)
            return True
        return False
    if kind == "stone":
        if hasattr(state, "unlock_rare_stone") and state.unlock_rare_stone(key):
            return True
        stones = list(_get_attr(state, "unlocked_rare_stones", []) or [])
        if key not in stones:
            stones.append(key)
            _set_attr(state, "unlocked_rare_stones", stones)
            counts = _get_attr(state, "rare_stone_counts", None)
            if isinstance(counts, dict):
                counts[key] = int(counts.get(key, 0) or 0) + 1
            return True
        return False
    if kind == "diorama":
        if diorama_store is not None and hasattr(diorama_store, "unlocked_items"):
            if key not in diorama_store.unlocked_items:
                diorama_store.unlocked_items.append(key)
                if hasattr(diorama_store, "save"):
                    diorama_store.save()
                return True
            return False
        if hasattr(state, "unlock_diorama") and state.unlock_diorama(key):
            return True
        dios = list(_get_attr(state, "unlocked_dioramas", []) or [])
        if key not in dios:
            dios.append(key)
            _set_attr(state, "unlocked_dioramas", dios)
            return True
        return False
    return False


def try_unlock_shiny_variant(state: Any, item_uid: str, variant_id: Optional[str]) -> bool:
    """Records a newly rolled Shiny/Variant finish on state.shiny_variants (and unlocked_variants alias)."""
    if not variant_id or variant_id == "normal":
        return False
    variants = _ensure_dict(state, "shiny_variants", alias="unlocked_variants")
    cur = list(variants.get(item_uid, []) or [])
    if variant_id not in cur:
        cur.append(variant_id)
        variants[item_uid] = cur
        return True
    return False


def add_craft_mileage(state: Any, delta: int) -> dict[str, int]:
    """Increments craft_mileage and converts each 100 into +1 standard_ticket (decoupled from banner pity)."""
    cur = max(0, int(_get_attr(state, "craft_mileage", 0) or 0))
    cur += max(0, int(delta))
    granted = 0
    while cur >= CRAFT_MILEAGE_THRESHOLD:
        cur -= CRAFT_MILEAGE_THRESHOLD
        add_gacha_ticket(state, "standard", 1)
        granted += 1
    _set_attr(state, "craft_mileage", cur)
    return {"craft_mileage": cur, "tickets_granted": granted}


class RecycleEngine:
    """Handles duplicate refund, awakening passives, token synthesis, and deterministic direct-buy shop."""

    def __init__(self) -> None:
        self._cached_sig: Optional[tuple[tuple[str, int], ...]] = None
        self._cached_bonuses: Optional[dict[str, float]] = None

    def process_duplicate(
        self,
        state: Any,
        item_uid: str,
        rarity: Optional[str] = None,
        *,
        shiny_variant: Optional[str] = None,
        world_store: Any = None,
        codex_bonus_shard: int = 0,
        event_bus: Any = None,
    ) -> dict[str, Any]:
        """Converts a duplicate gacha item into star_shards, craft_mileage, dupe_token, XP, and awakening progress."""
        spec = get_item(item_uid)
        if rarity is None:
            rarity = spec["rarity"] if spec else "Common"
        if rarity not in RARITY_META_V2:
            rarity = "Common"
        norm_uid = spec["uid"] if spec else item_uid

        stars_map = get_awakened_stars_map(state)
        dupes_map = get_awakening_dupes_map(state)

        prev_star = max(0, min(AWAKENING_MAX_STAR, int(stars_map.get(norm_uid, 0) or 0)))
        is_overflow = prev_star >= AWAKENING_MAX_STAR

        base_shards = OVERFLOW_SHARD_REFUND[rarity] if is_overflow else DUPLICATE_SHARD_REFUND[rarity]
        total_shards = base_shards + max(0, int(codex_bonus_shard))
        new_shard_balance = add_star_shards(state, total_shards, world_store=world_store)

        # Awakening progression
        prev_dupes = max(0, int(dupes_map.get(norm_uid, 0) or 0))
        if prev_dupes == 0 and prev_star > 0:
            # Respect pre-existing star level set directly in state
            steps = AWAKENING_STEP_COSTS.get(rarity, AWAKENING_STEP_COSTS["Common"])
            prev_dupes = sum(steps[:prev_star])
        new_dupes = prev_dupes + 1
        dupes_map[norm_uid] = new_dupes
        new_star = max(prev_star, compute_star_for_dupes(rarity, new_dupes))
        stars_map[norm_uid] = new_star
        awakened_up = new_star > prev_star

        # Duplication tokens (per rarity)
        tokens = get_duplication_tokens(state)
        tokens[rarity] = int(tokens.get(rarity, 0) or 0) + 1

        # Craft mileage (decoupled from banner pity!)
        mileage_gain = CRAFT_MILEAGE_BY_RARITY[rarity]
        mileage_res = add_craft_mileage(state, mileage_gain)

        # Pet XP
        xp_gain = DUPE_XP_BY_RARITY[rarity]
        if hasattr(state, "add_pet_xp"):
            state.add_pet_xp(xp_gain)

        # Optional Shiny/Variant unlock on duplicate roll
        variant_unlocked = try_unlock_shiny_variant(state, norm_uid, shiny_variant) if shiny_variant else False

        # Invalidate passive cache
        self._cached_sig = None

        result = {
            "item_uid": norm_uid,
            "rarity": rarity,
            "shard_gain": total_shards,
            "star_shards_gained": total_shards,
            "star_shards_total": new_shard_balance,
            "is_overflow": is_overflow,
            "token_rarity": rarity,
            "token_count": tokens[rarity],
            "mileage_gain": mileage_gain,
            "craft_mileage_gained": mileage_gain,
            "craft_mileage": mileage_res["craft_mileage"],
            "bonus_standard_tickets": mileage_res["tickets_granted"],
            "mileage_tickets_granted": mileage_res["tickets_granted"],
            "pet_xp_gain": xp_gain,
            "pet_xp_gained": xp_gain,
            "prev_star": prev_star,
            "awakened_star": new_star,
            "awakened_up": awakened_up,
            "shiny_variant_unlocked": variant_unlocked,
        }
        if event_bus is not None and hasattr(event_bus, "publish"):
            event_bus.publish("gacha.duplicate_recycled", result)
            if awakened_up:
                event_bus.publish("gacha.awakened", {"item_uid": norm_uid, "rarity": rarity, "star": new_star})
        return result

    def direct_exchange(
        self,
        state: Any,
        item_uid: str,
        *,
        world_store: Any = None,
        diorama_store: Any = None,
        event_bus: Any = None,
        rng: Optional[random.Random] = None,
    ) -> tuple[bool, dict[str, Any]]:
        """Atomically exchanges star_shards (5/10/20/45/100) for a specific unowned item."""
        spec = get_item(item_uid)
        if spec is None:
            return False, {"reason": "unknown_item", "message": "알 수 없는 아이템이에요."}
        norm_uid = spec["uid"]
        if is_item_owned(state, norm_uid, diorama_store=diorama_store):
            return False, {"reason": "already_owned", "message": "이미 보유 중인 아이템이에요."}

        rarity = spec["rarity"]
        cost = DIRECT_EXCHANGE_COSTS[rarity]
        cur_shards = get_star_shards(state, world_store=world_store)
        if cur_shards < cost:
            return False, {
                "reason": "insufficient_shards",
                "required": cost,
                "current": cur_shards,
                "message": f"별조각이 부족해요! ({cur_shards}/{cost})",
            }

        new_balance = set_star_shards(state, cur_shards - cost, world_store=world_store)
        unlock_item_on_state(state, norm_uid, diorama_store=diorama_store, auto_activate_prop=True)
        variant = roll_shiny_variant(banner_id="craft", rng=rng, item_kind=spec["kind"])
        if variant:
            try_unlock_shiny_variant(state, norm_uid, variant)

        result = {
            "item_uid": norm_uid,
            "item": dict(spec),
            "rarity": rarity,
            "cost_shards": cost,
            "star_shards_remaining": new_balance,
            "shiny_variant": variant,
        }
        if event_bus is not None and hasattr(event_bus, "publish"):
            event_bus.publish("gacha.item_exchanged", result)
        return True, result

    def fuse_duplicates(
        self,
        state: Any,
        from_rarity: str,
        *,
        world_store: Any = None,
        diorama_store: Any = None,
        event_bus: Any = None,
        rng: Optional[random.Random] = None,
    ) -> tuple[bool, dict[str, Any]]:
        """Synthesizes lower-tier duplication_tokens into a guaranteed higher-tier item (unowned-first)."""
        recipe = FUSION_RECIPES.get(from_rarity)
        if recipe is None:
            return False, {"reason": "invalid_recipe", "message": "승급 합성할 수 없는 등급이에요."}

        tokens = get_duplication_tokens(state)
        cost = int(recipe["cost_tokens"])
        cur_tokens = int(tokens.get(from_rarity, 0) or 0)
        if cur_tokens < cost:
            return False, {
                "reason": "insufficient_tokens",
                "required": cost,
                "current": cur_tokens,
                "message": f"{from_rarity} 합성 토큰이 부족해요! ({cur_tokens}/{cost})",
            }

        tokens[from_rarity] = cur_tokens - cost
        to_rarity = str(recipe["to_rarity"])
        target_pool = get_pool_by_rarity(to_rarity)
        unowned = [it for it in target_pool if not is_item_owned(state, it["uid"], diorama_store=diorama_store)]

        r = rng if rng is not None else random
        if unowned:
            picked = r.choice(unowned)
            unlock_item_on_state(state, picked["uid"], diorama_store=diorama_store, auto_activate_prop=True)
            variant = roll_shiny_variant(banner_id="craft", rng=r, item_kind=picked["kind"])
            if variant:
                try_unlock_shiny_variant(state, picked["uid"], variant)
            result = {
                "from_rarity": from_rarity,
                "to_rarity": to_rarity,
                "cost_tokens": cost,
                "tokens_remaining": tokens[from_rarity],
                "fallback": False,
                "item_uid": picked["uid"],
                "item": dict(picked),
                "shiny_variant": variant,
            }
        else:
            fb_shards = int(recipe["fallback_shards"])
            fb_t_type = str(recipe["fallback_ticket_type"])
            fb_t_cnt = int(recipe["fallback_tickets"])
            new_shards = add_star_shards(state, fb_shards, world_store=world_store)
            new_tickets = add_gacha_ticket(state, fb_t_type, fb_t_cnt)
            result = {
                "from_rarity": from_rarity,
                "to_rarity": to_rarity,
                "cost_tokens": cost,
                "tokens_remaining": tokens[from_rarity],
                "fallback": True,
                "fallback_shards": fb_shards,
                "star_shards_total": new_shards,
                "fallback_ticket_type": fb_t_type,
                "fallback_tickets": fb_t_cnt,
                "tickets_total": new_tickets,
            }

        if event_bus is not None and hasattr(event_bus, "publish"):
            event_bus.publish("gacha.fusion_completed", result)
        return True, result

    def get_awakening_bonuses(self, state: Any) -> dict[str, float]:
        """Computes cached global awakening passive bonuses with hard caps (Gold/XP +25%, Exp/Focus +15%)."""
        stars_map = get_awakened_stars_map(state)
        sig = tuple(sorted((str(k), int(v or 0)) for k, v in stars_map.items() if int(v or 0) > 0))
        if self._cached_sig == sig and self._cached_bonuses is not None:
            return dict(self._cached_bonuses)

        gold_pct = 0.0
        xp_pct = 0.0
        exp_pct = 0.0
        focus_pct = 0.0

        for uid, raw_star in sig:
            star = min(AWAKENING_MAX_STAR, max(0, raw_star))
            if star <= 0:
                continue
            spec = get_item(uid)
            rar = spec["rarity"] if spec else "Common"
            if star >= 1:
                if rar == "Legendary":
                    gold_pct += 0.010
                elif rar == "Epic":
                    gold_pct += 0.005
                else:
                    gold_pct += 0.002
            if star >= 2:
                if rar == "Legendary":
                    xp_pct += 0.012
                elif rar == "Epic":
                    xp_pct += 0.006
                else:
                    xp_pct += 0.003
            if star >= 3:
                exp_pct += 0.005
            if star >= 4:
                focus_pct += 0.005
            if star >= 5:
                gold_pct += 0.010
                xp_pct += 0.010

        gold_pct = round(min(AWAKENING_CAPS["gold_pct"], gold_pct), 6)
        xp_pct = round(min(AWAKENING_CAPS["xp_pct"], xp_pct), 6)
        exp_pct = round(min(AWAKENING_CAPS["expedition_pct"], exp_pct), 6)
        focus_pct = round(min(AWAKENING_CAPS["focus_energy_pct"], focus_pct), 6)

        out = {
            "gold_pct": gold_pct,
            "xp_pct": xp_pct,
            "expedition_pct": exp_pct,
            "focus_energy_pct": focus_pct,
            "gold_mult": round(1.0 + gold_pct, 6),
            "xp_mult": round(1.0 + xp_pct, 6),
            "expedition_mult": round(1.0 + exp_pct, 6),
            "focus_energy_mult": round(1.0 + focus_pct, 6),
        }
        self._cached_sig = sig
        self._cached_bonuses = dict(out)
        return out


_DEFAULT_RECYCLE_ENGINE = RecycleEngine()


def process_duplicate(
    state: Any,
    item_uid: str,
    rarity: Optional[str] = None,
    *,
    shiny_variant: Optional[str] = None,
    **kwargs: Any,
) -> dict[str, Any]:
    return _DEFAULT_RECYCLE_ENGINE.process_duplicate(
        state,
        item_uid,
        rarity=rarity,
        shiny_variant=shiny_variant,
        **kwargs,
    )


def direct_exchange(state: Any, item_uid: str, **kwargs: Any) -> tuple[bool, dict[str, Any]]:
    return _DEFAULT_RECYCLE_ENGINE.direct_exchange(state, item_uid, **kwargs)


def fuse_duplicates(state: Any, from_rarity: str, **kwargs: Any) -> tuple[bool, dict[str, Any]]:
    return _DEFAULT_RECYCLE_ENGINE.fuse_duplicates(state, from_rarity, **kwargs)


def get_awakening_bonuses(state: Any) -> dict[str, float]:
    return _DEFAULT_RECYCLE_ENGINE.get_awakening_bonuses(state)
