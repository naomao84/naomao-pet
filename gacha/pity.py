"""Dual pity state machine and 5-tier dynamic probability calculation for Minipet Gacha v2."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Mapping, Optional

RARITY_ORDER: tuple[str, ...] = ("Common", "Uncommon", "Rare", "Epic", "Legendary")
RARITY_RANK: dict[str, int] = {r: i for i, r in enumerate(RARITY_ORDER)}

STANDARD_BASE_RATES: dict[str, float] = {
    "Common": 0.55,
    "Uncommon": 0.26,
    "Rare": 0.13,
    "Epic": 0.05,
    "Legendary": 0.01,
}

STARTER_BASE_RATES: dict[str, float] = {
    "Common": 0.50,
    "Uncommon": 0.28,
    "Rare": 0.145,
    "Epic": 0.06,
    "Legendary": 0.015,
}

STARTER_MAX_PULLS: int = 20
STARTER_HARD_EPIC_SHARE: float = 0.85
STARTER_HARD_LEG_SHARE: float = 0.15
CRAFT_MILEAGE_THRESHOLD: int = 100


@dataclass(frozen=True)
class PitySpec:
    """Linear soft-pity ramp with guaranteed hard-pity cap."""

    base: float
    soft_start: int
    slope: float
    hard_cap: int

    def prob_at(self, pull_index: int) -> float:
        """Returns probability at 1-indexed pull_index (pity_counter + 1)."""
        idx = max(1, int(pull_index))
        if idx >= self.hard_cap:
            return 1.0
        if idx >= self.soft_start:
            return min(1.0, self.base + self.slope * (idx - self.soft_start + 1))
        return self.base


# Standard / Theme Pickup pity specs:
# - Epic+: soft at 11 (+15%/pull: 20%, 35%, 50%, 65%), hard at 15 (100%)
# - Legendary: soft at 40 (+4.5%/pull: 5.5%..91.0%), hard at 60 (100%), E[N_Leg] ~= 36.0795 (P_eff ~= 2.7717%)
STANDARD_EPIC_PITY = PitySpec(base=0.05, soft_start=11, slope=0.15, hard_cap=15)
STANDARD_LEG_PITY = PitySpec(base=0.01, soft_start=40, slope=0.045, hard_cap=60)

# Starter 20-pull limited banner pity specs:
# - Epic+: hard at 10 (100% Epic+)
# - Legendary: soft at 14 (+2.25%/pull up to 15%), hard at 20 (Epic 85% / Legendary 15% guaranteed)
STARTER_EPIC_PITY = PitySpec(base=0.06, soft_start=10, slope=0.0, hard_cap=10)
STARTER_LEG_PITY = PitySpec(base=0.015, soft_start=14, slope=0.0225, hard_cap=20)


@dataclass
class DualPityState:
    """Per-banner dual pity counters and 50/50 pickup carryover flags.

    Pity counters reset strictly by won rarity (never by duplicate status) and
    are completely decoupled from craft_mileage.
    """

    pity_epic: int = 0
    pity_leg: int = 0
    pickup_guaranteed: bool = False
    epic_pickup_guaranteed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "pity_epic": max(0, int(self.pity_epic)),
            "pity_leg": max(0, int(self.pity_leg)),
            "pickup_guaranteed": bool(self.pickup_guaranteed),
            "epic_pickup_guaranteed": bool(self.epic_pickup_guaranteed),
        }

    @classmethod
    def from_dict(cls, data: Optional[Mapping[str, Any]]) -> "DualPityState":
        if not isinstance(data, Mapping):
            return cls()
        p_epic = data.get("pity_epic", data.get("epic", 0))
        p_leg = data.get("pity_leg", data.get("legendary", 0))
        return cls(
            pity_epic=max(0, int(p_epic or 0)),
            pity_leg=max(0, int(p_leg or 0)),
            pickup_guaranteed=bool(data.get("pickup_guaranteed", False)),
            epic_pickup_guaranteed=bool(data.get("epic_pickup_guaranteed", False)),
        )


def normalize_banner_bucket(banner_id: str) -> str:
    """Maps banner IDs (including pickup rotations) to their shared pity bucket."""
    bid = str(banner_id or "standard").strip().lower()
    if bid == "starter" or bid.startswith("starter"):
        return "starter"
    if bid == "pickup" or bid.startswith("pickup"):
        return "pickup"
    return "standard"


def get_banner_pity_specs(banner_id: str) -> tuple[PitySpec, PitySpec, dict[str, float]]:
    """Returns (epic_spec, leg_spec, base_rates) for a banner."""
    bucket = normalize_banner_bucket(banner_id)
    if bucket == "starter":
        return STARTER_EPIC_PITY, STARTER_LEG_PITY, STARTER_BASE_RATES
    return STANDARD_EPIC_PITY, STANDARD_LEG_PITY, STANDARD_BASE_RATES


def is_pity_active(banner_id: str, pity: DualPityState) -> tuple[bool, bool]:
    """Returns (is_hard_pity, is_soft_pity) for the upcoming pull."""
    epic_spec, leg_spec, _ = get_banner_pity_specs(banner_id)
    n_epic = max(0, int(pity.pity_epic)) + 1
    n_leg = max(0, int(pity.pity_leg)) + 1
    is_hard = n_epic >= epic_spec.hard_cap or n_leg >= leg_spec.hard_cap
    is_soft = (
        (epic_spec.soft_start <= n_epic < epic_spec.hard_cap)
        or (leg_spec.soft_start <= n_leg < leg_spec.hard_cap)
    )
    return is_hard, is_soft


def compute_tier_probabilities(
    banner_id: str,
    pity: DualPityState,
    *,
    guarantee_rare_plus: bool = False,
) -> dict[str, float]:
    """Computes normalized 5-tier Stage-1 probabilities for the next pull."""
    bucket = normalize_banner_bucket(banner_id)
    epic_spec, leg_spec, base = get_banner_pity_specs(bucket)
    n_epic = max(0, int(pity.pity_epic)) + 1
    n_leg = max(0, int(pity.pity_leg)) + 1

    if bucket == "starter" and n_leg >= leg_spec.hard_cap:
        # Starter 20-pull hard cap guarantees Epic (85%) or Legendary (15%)
        return {
            "Common": 0.0,
            "Uncommon": 0.0,
            "Rare": 0.0,
            "Epic": STARTER_HARD_EPIC_SHARE,
            "Legendary": STARTER_HARD_LEG_SHARE,
        }

    if bucket == "starter":
        p_leg = min(STARTER_HARD_LEG_SHARE, leg_spec.prob_at(n_leg))
        p_epic = min(1.0 - p_leg, epic_spec.prob_at(n_epic))
    else:
        p_leg = leg_spec.prob_at(n_leg)
        p_epic = min(1.0 - p_leg, epic_spec.prob_at(n_epic))

    rem = max(0.0, 1.0 - p_leg - p_epic)
    if guarantee_rare_plus:
        p_common = 0.0
        p_uncommon = 0.0
        p_rare = rem
    else:
        low_sum = base["Common"] + base["Uncommon"] + base["Rare"]
        p_common = rem * (base["Common"] / low_sum) if low_sum > 0 else 0.0
        p_uncommon = rem * (base["Uncommon"] / low_sum) if low_sum > 0 else 0.0
        p_rare = max(0.0, rem - p_common - p_uncommon)

    return {
        "Common": p_common,
        "Uncommon": p_uncommon,
        "Rare": p_rare,
        "Epic": p_epic,
        "Legendary": p_leg,
    }


def roll_tier(
    banner_id: str,
    pity: DualPityState,
    *,
    guarantee_rare_plus: bool = False,
    rng: Optional[random.Random] = None,
) -> str:
    """Samples one rarity tier from the dynamic CDF."""
    probs = compute_tier_probabilities(banner_id, pity, guarantee_rare_plus=guarantee_rare_plus)
    r = (rng or random).random()
    acc = 0.0
    for tier in RARITY_ORDER:
        acc += probs[tier]
        if r < acc:
            return tier
    return "Legendary"


def advance_pity(
    pity: DualPityState,
    won_rarity: str,
    *,
    banner_id: str = "standard",
    won_featured: Optional[bool] = None,
) -> DualPityState:
    """Updates DualPityState in place based strictly on won rarity and pickup outcome."""
    rarity = str(won_rarity or "Common")
    if rarity == "Legendary":
        pity.pity_leg = 0
        pity.pity_epic = 0
    elif rarity == "Epic":
        pity.pity_epic = 0
        pity.pity_leg += 1
    else:
        pity.pity_epic += 1
        pity.pity_leg += 1

    # Keep Epic and Legendary 50/50 guarantees independent so an Epic never consumes Legendary guarantee.
    if normalize_banner_bucket(banner_id) == "pickup" and won_featured is not None:
        if rarity == "Legendary":
            pity.pickup_guaranteed = not bool(won_featured)
        elif rarity == "Epic":
            pity.epic_pickup_guaranteed = not bool(won_featured)

    return pity


def add_craft_mileage(current_mileage: int, delta: int) -> tuple[int, int]:
    """Adds duplicate craft mileage; every 100 grants +1 standard ticket (decoupled from pity)."""
    total = max(0, int(current_mileage)) + max(0, int(delta))
    bonus_tickets = total // CRAFT_MILEAGE_THRESHOLD
    remainder = total % CRAFT_MILEAGE_THRESHOLD
    return remainder, bonus_tickets


def analytical_expectation(spec: PitySpec) -> tuple[float, float]:
    """Discrete hazard first-passage expectation (E[N], P_eff) for a PitySpec."""
    survival = 1.0
    exp_pulls = 0.0
    for k in range(1, spec.hard_cap + 1):
        p = spec.prob_at(k)
        exp_pulls += k * survival * p
        survival *= (1.0 - p)
    eff_rate = (1.0 / exp_pulls) if exp_pulls > 0 else 0.0
    return exp_pulls, eff_rate
