"""78-item unified Collection Codex: silhouettes, acquisition hints, 25/50/75/100% milestones & personality loop."""

from __future__ import annotations

import math
import random
import time
from typing import Any, Optional

from gacha.catalog import (
    DIORAMAS_V2,
    HATS_V2,
    PROPS_V2,
    STONES_V2,
    get_all_codex_items,
    item_uid,
)
from gacha.recycle import add_gacha_ticket, add_star_shards, get_awakened_stars_map

CODEX_CATEGORIES: tuple[str, ...] = ("hats", "props", "diorama", "stones", "fish", "visitors")

CODEX_CATEGORY_LABELS: dict[str, str] = {
    "hats": "모자",
    "props": "쉼터 소품",
    "diorama": "코너 디오라마",
    "stones": "희귀 원석",
    "fish": "어항 물고기",
    "visitors": "동물 손님",
}

CODEX_MILESTONES: tuple[dict[str, Any], ...] = (
    {
        "tier": 25,
        "ratio": 0.25,
        "label": "도감 25% 달성",
        "rewards": {"gold": 300, "standard_ticket": 2, "star_shards": 2},
        "buffs": {"gold_bonus_pct": 0.10},
        "buff_desc": "모든 활동·탐험 골드 획득 +10%",
    },
    {
        "tier": 50,
        "ratio": 0.50,
        "label": "도감 50% 달성",
        "rewards": {"gold": 600, "pickup_ticket": 2, "blueprints": 2},
        "buffs": {"visitor_interval_pct": 0.10, "expedition_shard_bonus_pct": 0.10},
        "buff_desc": "손님 방문 주기 -10% · 탐험 별조각 추가 드롭 +10%",
    },
    {
        "tier": 75,
        "ratio": 0.75,
        "label": "도감 75% 달성",
        "rewards": {"gold": 1200, "pickup_ticket": 3, "star_shards": 5},
        "buffs": {"dupe_shard_bonus": 1, "synergy_personality_mult": 1.5},
        "buff_desc": "중복 환급 별조각 +1 추가 · 세트 시너지 성격 보너스 1.5배",
    },
    {
        "tier": 100,
        "ratio": 1.00,
        "label": "도감 100% 마스터",
        "rewards": {"gold": 3000, "pickup_ticket": 5, "title": "🌌 마스터 콜렉터"},
        "buffs": {"legendary_encounter_pct": 0.25, "golden_aura_unlocked": True},
        "buff_desc": "전설 손님/물고기 조우 +25% · 전용 황금 오라 해금",
    },
)

CODEX_UNLOCK_PERSONALITY_POINTS: int = 4

_ZONE_HINT_CATEGORIES: dict[str, tuple[str, ...]] = {
    "misty_pantry": ("props", "hats"),
    "ancient_archive": ("diorama", "stones"),
    "clockout_forest": ("fish", "visitors", "stones"),
}


def _get_attr(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _ensure_codex_meta(world_store: Any = None, ambient_state: Any = None) -> dict[str, Any]:
    target = world_store if world_store is not None else ambient_state
    if target is None:
        return {"claimed_milestones": [], "unlocked_dates": {}}
    meta = _get_attr(target, "codex_meta", None)
    if not isinstance(meta, dict):
        meta = {"claimed_milestones": [], "unlocked_dates": {}}
        if isinstance(target, dict):
            target["codex_meta"] = meta
        else:
            setattr(target, "codex_meta", meta)
    meta.setdefault("claimed_milestones", [])
    meta.setdefault("unlocked_dates", {})
    return meta


def get_codex_personality_delta(category: str, key: str) -> dict[str, int]:
    """Maps a newly unlocked codex item to +4 points on its corresponding 4-axis personality."""
    cat = str(category or "").strip().lower()
    k = str(key or "").strip()
    if cat in ("hats", "hat", "stones", "stone"):
        return {"archivist": CODEX_UNLOCK_PERSONALITY_POINTS}
    if cat == "fish":
        return {"clockout_guardian": CODEX_UNLOCK_PERSONALITY_POINTS}
    if cat == "diorama":
        spec = DIORAMAS_V2.get(k, {})
        fav = str(spec.get("fav_persona", "dreamer"))
        if fav in ("archivist", "dreamer", "caffeine", "clockout_guardian"):
            return {fav: CODEX_UNLOCK_PERSONALITY_POINTS}
        return {"dreamer": CODEX_UNLOCK_PERSONALITY_POINTS}
    if cat in ("props", "prop"):
        if k in ("warm_teacup", "snack_plate"):
            return {"caffeine": CODEX_UNLOCK_PERSONALITY_POINTS}
        if k in ("star_telescope", "music_box", "aurora_prism_tree", "snowglobe_shrine"):
            return {"dreamer": CODEX_UNLOCK_PERSONALITY_POINTS}
        return {"clockout_guardian": CODEX_UNLOCK_PERSONALITY_POINTS}
    if cat in ("visitors", "visitor"):
        if k in ("RobotExpressive.glb", "BrainStem.glb", "DamagedHelmet.glb", "Xbot.glb"):
            return {"archivist": CODEX_UNLOCK_PERSONALITY_POINTS}
        return {"clockout_guardian": CODEX_UNLOCK_PERSONALITY_POINTS}
    return {"archivist": CODEX_UNLOCK_PERSONALITY_POINTS}


class CollectionCodexService:
    """Computes unified 78-item codex progress, silhouettes, milestones, and expedition hints."""

    def __init__(self) -> None:
        self._catalog = get_all_codex_items()

    @property
    def total_count(self) -> int:
        return len(self._catalog)

    def get_owned_counts(
        self,
        ambient_state: Any,
        diorama_store: Any = None,
    ) -> dict[str, int]:
        """Returns {uid: count} for every unlocked item across all 6 categories."""
        owned: dict[str, int] = {}

        # Hats (excluding "none")
        for hk in (_get_attr(ambient_state, "unlocked_hats", ()) or ()):
            if hk == "none" or hk not in HATS_V2:
                continue
            owned[item_uid("hat", hk)] = 1

        # Props
        for pk in (_get_attr(ambient_state, "unlocked_props", ()) or ()):
            if pk in PROPS_V2:
                owned[item_uid("prop", pk)] = 1

        # Diorama (from DioramaStateStore or state.unlocked_dioramas; default plush_cushion if store exists)
        d_items = list(_get_attr(diorama_store, "unlocked_items", ()) or ())
        if not d_items:
            d_items = list(_get_attr(ambient_state, "unlocked_dioramas", ()) or ())
            if not d_items and diorama_store is None:
                d_items = ["plush_cushion"]
        for dk in d_items:
            if dk in DIORAMAS_V2:
                owned[item_uid("diorama", dk)] = 1

        # Rare stones
        stone_counts = _get_attr(ambient_state, "rare_stone_counts", {}) or {}
        for sk in (_get_attr(ambient_state, "unlocked_rare_stones", ()) or ()):
            if sk in STONES_V2:
                owned[item_uid("stone", sk)] = max(1, int(stone_counts.get(sk, 1) or 1))

        # Fish
        fish_codex = _get_attr(ambient_state, "fish_codex", {}) or {}
        if isinstance(fish_codex, dict):
            for fk, cnt in fish_codex.items():
                uid = item_uid("fish", fk)
                if uid in self._catalog and int(cnt or 0) > 0:
                    owned[uid] = int(cnt)
        for fk in (_get_attr(ambient_state, "aquarium_fish", ()) or ()):
            uid = item_uid("fish", fk)
            if uid in self._catalog:
                owned[uid] = max(owned.get(uid, 0), 1)

        # Visitors
        v_codex = _get_attr(ambient_state, "visitor_codex", {}) or {}
        if isinstance(v_codex, dict):
            for vf, info in v_codex.items():
                uid = item_uid("visitor", vf)
                if uid not in self._catalog:
                    continue
                cnt = int(info.get("visits", 1) or 1) if isinstance(info, dict) else int(info or 1)
                if cnt > 0:
                    owned[uid] = cnt

        return owned

    def build_codex_entries(
        self,
        ambient_state: Any,
        diorama_store: Any = None,
        world_store: Any = None,
        category: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Builds UI-ready codex entries with silhouette masking ('???') and acquisition hints."""
        owned = self.get_owned_counts(ambient_state, diorama_store=diorama_store)
        meta = _ensure_codex_meta(world_store=world_store, ambient_state=ambient_state)
        unlocked_dates = meta.get("unlocked_dates", {}) or {}
        stars = get_awakened_stars_map(ambient_state) if ambient_state is not None else {}
        variants_map = (
            _get_attr(ambient_state, "shiny_variants", None)
            or _get_attr(ambient_state, "unlocked_variants", {})
            or {}
        )

        entries: list[dict[str, Any]] = []
        for uid, spec in self._catalog.items():
            if category and spec["category"] != category:
                continue
            cnt = owned.get(uid, 0)
            locked = cnt <= 0
            entries.append({
                "uid": uid,
                "kind": spec["kind"],
                "category": spec["category"],
                "key": spec["key"],
                "name": spec["name"],
                "display_name": "???" if locked else spec["name"],
                "icon": "?" if locked else spec["icon"],
                "rarity": spec["rarity"],
                "rarity_symbol": spec["rarity_symbol"],
                "rarity_color": spec["rarity_color"],
                "locked": locked,
                "silhouette": locked,
                "hint": spec["hint"],
                "desc": "" if locked else spec["desc"],
                "count": cnt,
                "unlocked_at": str(unlocked_dates.get(uid, "")),
                "awakened_stars": int(stars.get(uid, 0) or 0),
                "variants": list(variants_map.get(uid, []) or []),
            })
        return entries

    def get_summary(
        self,
        ambient_state: Any,
        diorama_store: Any = None,
        world_store: Any = None,
    ) -> dict[str, Any]:
        """Returns aggregate codex progress (out of 78), per-category counts, milestones, and active buffs."""
        owned = self.get_owned_counts(ambient_state, diorama_store=diorama_store)
        total = self.total_count
        unlocked = len(owned)
        pct = round((unlocked / total) * 100.0, 2) if total > 0 else 0.0

        by_category: dict[str, dict[str, int]] = {}
        for cat in CODEX_CATEGORIES:
            cat_uids = [u for u, sp in self._catalog.items() if sp["category"] == cat]
            cat_owned = sum(1 for u in cat_uids if u in owned)
            by_category[cat] = {"unlocked": cat_owned, "total": len(cat_uids)}

        meta = _ensure_codex_meta(world_store=world_store, ambient_state=ambient_state)
        state_claimed = _get_attr(ambient_state, "codex_milestones_claimed", ()) or ()
        claimed = {int(x) for x in (meta.get("claimed_milestones") or [])} | {int(x) for x in state_claimed}

        milestones: list[dict[str, Any]] = []
        active_buffs: dict[str, Any] = {
            "gold_bonus_pct": 0.0,
            "visitor_interval_pct": 0.0,
            "expedition_shard_bonus_pct": 0.0,
            "dupe_shard_bonus": 0,
            "synergy_personality_mult": 1.0,
            "legendary_encounter_pct": 0.0,
            "golden_aura_unlocked": False,
        }

        for ms in CODEX_MILESTONES:
            req = int(math.ceil(total * float(ms["ratio"])))
            reached = unlocked >= req
            is_claimed = ms["tier"] in claimed
            milestones.append({
                "tier": ms["tier"],
                "required": req,
                "label": ms["label"],
                "reached": reached,
                "claimed": is_claimed,
                "rewards": dict(ms["rewards"]),
                "buff_desc": ms["buff_desc"],
            })
            if reached:
                for bk, bv in ms["buffs"].items():
                    if isinstance(bv, bool):
                        active_buffs[bk] = active_buffs[bk] or bv
                    elif bk == "synergy_personality_mult":
                        active_buffs[bk] = max(float(active_buffs[bk]), float(bv))
                    elif isinstance(bv, int):
                        active_buffs[bk] = int(active_buffs[bk]) + bv
                    else:
                        active_buffs[bk] = round(float(active_buffs[bk]) + float(bv), 6)

        return {
            "unlocked": unlocked,
            "total": total,
            "pct": pct,
            "by_category": by_category,
            "milestones": milestones,
            "active_buffs": active_buffs,
        }

    def get_milestone_buffs(
        self,
        ambient_state: Any,
        diorama_store: Any = None,
        world_store: Any = None,
    ) -> dict[str, Any]:
        return self.get_summary(
            ambient_state,
            diorama_store=diorama_store,
            world_store=world_store,
        )["active_buffs"]

    def claim_available_milestones(
        self,
        ambient_state: Any,
        world_store: Any = None,
        diorama_store: Any = None,
        event_bus: Any = None,
    ) -> list[dict[str, Any]]:
        """Grants rewards for newly reached 25/50/75/100% milestones exactly once."""
        summary = self.get_summary(ambient_state, diorama_store=diorama_store, world_store=world_store)
        meta = _ensure_codex_meta(world_store=world_store, ambient_state=ambient_state)
        state_claimed = _get_attr(ambient_state, "codex_milestones_claimed", ()) or ()
        claimed_list: list[int] = sorted(
            {int(x) for x in (meta.get("claimed_milestones") or [])} | {int(x) for x in state_claimed}
        )

        newly_claimed: list[dict[str, Any]] = []
        for ms in summary["milestones"]:
            tier = int(ms["tier"])
            if not ms["reached"] or tier in claimed_list:
                continue
            claimed_list.append(tier)
            rew = dict(ms["rewards"])
            gold = int(rew.get("gold", 0))
            shards = int(rew.get("star_shards", 0))
            bps = int(rew.get("blueprints", 0))
            std_t = int(rew.get("standard_ticket", 0))
            pick_t = int(rew.get("pickup_ticket", 0))

            if gold > 0:
                if world_store is not None and hasattr(world_store, "add_rewards"):
                    world_store.add_rewards(gold=gold, blueprints=bps)
                elif ambient_state is not None:
                    cur_g = int(_get_attr(ambient_state, "gold", 0) or 0)
                    if isinstance(ambient_state, dict):
                        ambient_state["gold"] = cur_g + gold
                    else:
                        ambient_state.gold = cur_g + gold
            elif bps > 0 and world_store is not None and hasattr(world_store, "add_rewards"):
                world_store.add_rewards(blueprints=bps)

            if shards > 0 and (ambient_state is not None or world_store is not None):
                add_star_shards(ambient_state if ambient_state is not None else world_store, shards, world_store=world_store)
            if std_t > 0 and ambient_state is not None:
                add_gacha_ticket(ambient_state, "standard", std_t)
            if pick_t > 0 and ambient_state is not None:
                add_gacha_ticket(ambient_state, "pickup", pick_t)
            if rew.get("title"):
                titles = list(meta.get("unlocked_titles") or [])
                if rew["title"] not in titles:
                    titles.append(rew["title"])
                meta["unlocked_titles"] = titles

            entry = {"tier": tier, "label": ms["label"], "rewards": rew, "buff_desc": ms["buff_desc"]}
            newly_claimed.append(entry)
            if event_bus is not None and hasattr(event_bus, "publish"):
                event_bus.publish("codex.milestone_claimed", entry)

        if newly_claimed:
            merged_claimed = sorted(set(claimed_list))
            meta["claimed_milestones"] = merged_claimed
            if ambient_state is not None:
                if isinstance(ambient_state, dict):
                    ambient_state["codex_milestones_claimed"] = list(merged_claimed)
                elif hasattr(ambient_state, "codex_milestones_claimed"):
                    ambient_state.codex_milestones_claimed = list(merged_claimed)
            if world_store is not None and hasattr(world_store, "save"):
                world_store.save()
        return newly_claimed

    def record_unlock(
        self,
        category: str,
        key: str,
        *,
        ambient_state: Any = None,
        world_store: Any = None,
        event_bus: Any = None,
    ) -> dict[str, Any]:
        """Records unlock date, applies +4 4-axis personality points, and publishes codex.unlocked."""
        uid = item_uid(category, key)
        meta = _ensure_codex_meta(world_store=world_store, ambient_state=ambient_state)
        dates = meta.setdefault("unlocked_dates", {})
        today = time.strftime("%Y-%m-%d")
        is_first = uid not in dates
        if is_first:
            dates[uid] = today

        deltas = get_codex_personality_delta(category, key)
        if world_store is not None and hasattr(world_store, "add_personality_points"):
            world_store.add_personality_points(deltas, source="codex_unlock")

        payload = {"uid": uid, "category": category, "key": key, "unlocked_at": dates[uid], "personality_delta": deltas}
        if event_bus is not None and hasattr(event_bus, "publish"):
            event_bus.publish("codex.unlocked", payload)
        return payload

    def pick_unowned_hint(
        self,
        ambient_state: Any,
        diorama_store: Any = None,
        zone_id: Optional[str] = None,
        rng: Optional[random.Random] = None,
    ) -> Optional[dict[str, Any]]:
        """Picks an unowned codex item hint for expedition log guidance."""
        owned = self.get_owned_counts(ambient_state, diorama_store=diorama_store)
        preferred_cats = _ZONE_HINT_CATEGORIES.get(str(zone_id or ""), ())
        unowned = [sp for u, sp in self._catalog.items() if u not in owned]
        if not unowned:
            return None
        if preferred_cats:
            matching = [sp for sp in unowned if sp["category"] in preferred_cats]
            if matching:
                unowned = matching
        r = rng if rng is not None else random
        picked = r.choice(unowned)
        return {
            "uid": picked["uid"],
            "category": picked["category"],
            "rarity": picked["rarity"],
            "hint": picked["hint"],
        }

    def get_rare_visitor_codex(self, ambient_state: Any) -> list[dict[str, Any]]:
        """Returns codex entries for the 6+ v25 rare/hybrid visitor variants persisted on state."""
        from ambient.visitor_ecosystem import RARE_VISITOR_VARIANTS

        unlocked = _get_attr(ambient_state, "unlocked_rare_visitors", {}) or {}
        if not isinstance(unlocked, dict):
            unlocked = {}
        entries: list[dict[str, Any]] = []
        for vid, spec in RARE_VISITOR_VARIANTS.items():
            rec = unlocked.get(vid) if isinstance(unlocked.get(vid), dict) else None
            is_unlocked = rec is not None and int(rec.get("count", 0) or 0) > 0
            entries.append({
                "id": vid,
                "name": spec["name"],
                "display_name": spec["name"] if is_unlocked else "???",
                "icon": spec["icon"] if is_unlocked else "?",
                "visitor_file": spec["visitor_file"],
                "rarity": spec["rarity"],
                "required_hat": spec["required_hat"],
                "required_prop": spec["required_prop"],
                "locked": not is_unlocked,
                "count": int(rec.get("count", 0)) if is_unlocked else 0,
                "first_seen": str(rec.get("first_seen", "")) if is_unlocked else "",
            })
        return entries

    def record_rare_visitor_unlock(
        self,
        ambient_state: Any,
        variant_id: str,
        variant_meta: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Persists a discovered rare/hybrid visitor variant in ambient_state.unlocked_rare_visitors."""
        from ambient.visitor_ecosystem import RARE_VISITOR_VARIANTS

        vid = str(variant_id or "").strip()
        spec = RARE_VISITOR_VARIANTS.get(vid) or (variant_meta or {})
        unlocked = _get_attr(ambient_state, "unlocked_rare_visitors", None)
        if not isinstance(unlocked, dict):
            unlocked = {}
            if isinstance(ambient_state, dict):
                ambient_state["unlocked_rare_visitors"] = unlocked
            elif ambient_state is not None:
                setattr(ambient_state, "unlocked_rare_visitors", unlocked)
        prev = unlocked.get(vid)
        cnt = int(prev.get("count", 0)) + 1 if isinstance(prev, dict) else 1
        first_seen = (
            str(prev.get("first_seen", ""))
            if isinstance(prev, dict) and prev.get("first_seen")
            else time.strftime("%Y-%m-%d")
        )
        entry = {
            "id": vid,
            "name": str(spec.get("name", vid)),
            "icon": str(spec.get("icon", "✨")),
            "visitor_file": str(spec.get("visitor_file", "")),
            "rarity": str(spec.get("rarity", "Rare")),
            "count": cnt,
            "first_seen": first_seen,
        }
        unlocked[vid] = entry
        if hasattr(ambient_state, "save"):
            ambient_state.save()
        return entry


_DEFAULT_CODEX_SERVICE = CollectionCodexService()


def get_codex_summary(ambient_state: Any, diorama_store: Any = None, world_store: Any = None) -> dict[str, Any]:
    return _DEFAULT_CODEX_SERVICE.get_summary(ambient_state, diorama_store=diorama_store, world_store=world_store)


def claim_codex_milestones(
    ambient_state: Any,
    world_store: Any = None,
    diorama_store: Any = None,
    event_bus: Any = None,
) -> list[dict[str, Any]]:
    return _DEFAULT_CODEX_SERVICE.claim_available_milestones(
        ambient_state,
        world_store=world_store,
        diorama_store=diorama_store,
        event_bus=event_bus,
    )
