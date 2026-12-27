"""Offline Social Snapshot PNG Export & Visit Seed Codec (`services/social_snapshot.py`).

Implements REQ-09.2 and REQ-09.3 per `docs/v25-fun-overhaul/INTERFACE_CONTRACT.md` Section 4:
- Zero external network calls (NFR-02).
- `VisitSeedError(ValueError)` with machine-readable `code` and `reason`.
- Strict `v25.<b64url(zlib(canonical_json))>.<sha256_8>` codec (`<= 2048 B`, inflate cap `<= 8192 B`).
- Validates against all 52 real catalog IDs (+ `none`) and 14 visitor GLB IDs.
- Local PNG snapshot export with headless QImage / pure-Python PNG fallback.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import re
import struct
import time
import zlib
from pathlib import Path
from typing import Any, Mapping, Optional, Union

SEED_VERSION = "v25"
MAX_SEED_BYTES = 2048
MAX_INFLATED_BYTES = 8192

VALID_HAT_IDS: frozenset[str] = frozenset(
    {
        "astronaut_visor",
        "aurora_halo",
        "autumn_beret",
        "bunny_hood",
        "camping_cap",
        "cat_ears",
        "celestial_orrery",
        "chef_toque",
        "cozy_beret",
        "cyber_headset",
        "dragon_horns",
        "flower_wreath",
        "golden_crown",
        "knit_beanie",
        "leaf_sprout",
        "none",
        "paper_crown",
        "sakura_hairpin",
        "snowflake_tiara",
        "star_antenna",
        "wizard_hat",
    }
)

VALID_PROP_IDS: frozenset[str] = frozenset(
    {
        "aurora_prism_tree",
        "camp_lantern",
        "cherry_blossom_lamp",
        "golden_fountain",
        "mini_bonsai",
        "music_box",
        "potted_plant",
        "snack_plate",
        "snowglobe_shrine",
        "star_telescope",
        "warm_teacup",
        "wooden_windchime",
    }
)

VALID_STONE_IDS: frozenset[str] = frozenset(
    {
        "amber_fossil",
        "aurora_fluorite",
        "celestial_meteorite",
        "crystal_quartz",
        "golden_pebble",
        "moss_agate",
        "rose_riverstone",
        "starlight_opal",
    }
)

VALID_DIORAMA_IDS: frozenset[str] = frozenset(
    {
        "corner_telescope",
        "cozy_hammock",
        "espresso_station",
        "fishing_pond",
        "kotatsu_table",
        "mini_study_desk",
        "moonlight_gazebo",
        "plush_cushion",
        "record_player",
        "starlight_lamp",
        "terrarium_dome",
        "watering_planter",
    }
)

VALID_VISITOR_FILES: frozenset[str] = frozenset(
    {
        "Fox.glb",
        "Duck.glb",
        "Flamingo.glb",
        "Parrot.glb",
        "Stork.glb",
        "Horse.glb",
        "RobotExpressive.glb",
        "CesiumMan.glb",
        "RiggedFigure.glb",
        "Soldier.glb",
        "Michelle.glb",
        "Xbot.glb",
        "BrainStem.glb",
        "DamagedHelmet.glb",
    }
)

VALID_SYNERGY_IDS: frozenset[str] = frozenset(
    {
        "camping_set",
        "stargazer_set",
        "archivist_set",
        "barista_set",
        "garden_fisher_set",
        "royal_melody_set",
    }
)

VALID_EVOLUTION_AXES: frozenset[str] = frozenset({"focus", "night_owl", "social", "explorer"})

_REQUIRED_KEYS: frozenset[str] = frozenset(
    {
        "v",
        "nickname",
        "hat_id",
        "props",
        "stones",
        "dioramas",
        "visitor_file",
        "active_synergies",
        "evolution_axis",
        "day_streak",
        "created_day",
    }
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CHK8_RE = re.compile(r"^[0-9a-f]{8}$")
_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")


class VisitSeedError(ValueError):
    """Structured validation error for offline visit seed codes (subclass of ValueError)."""

    def __init__(self, code: str, reason: str) -> None:
        self.code = str(code)
        self.reason = str(reason)
        super().__init__(f"[{self.code}] {self.reason}")


def validate_visit_seed_payload(payload: Any) -> dict[str, Any]:
    """Strictly validates decoded/input visit seed payload against INTERFACE_CONTRACT.md Section 4.2."""
    if not isinstance(payload, dict):
        raise VisitSeedError("SCHEMA_INVALID", "Payload must be a JSON object")

    keys = set(payload.keys())
    if keys != _REQUIRED_KEYS:
        missing = sorted(_REQUIRED_KEYS - keys)
        extra = sorted(keys - _REQUIRED_KEYS)
        raise VisitSeedError("SCHEMA_INVALID", f"Invalid keys (missing={missing}, extra={extra})")

    if payload.get("v") != SEED_VERSION:
        raise VisitSeedError("VERSION_MISMATCH", f"Unsupported payload version: {payload.get('v')!r}")

    nickname = payload.get("nickname")
    if not isinstance(nickname, str) or not (1 <= len(nickname) <= 24) or _CONTROL_CHAR_RE.search(nickname):
        raise VisitSeedError("SCHEMA_INVALID", "nickname must be 1..24 printable chars without control characters")

    hat_id = payload.get("hat_id")
    if not isinstance(hat_id, str) or hat_id not in VALID_HAT_IDS:
        raise VisitSeedError("UNKNOWN_CATALOG_ID", f"Unknown hat_id: {hat_id!r}")

    def _check_unique_list(field: str, allowed: frozenset[str], max_items: int) -> list[str]:
        val = payload.get(field)
        if not isinstance(val, list) or len(val) > max_items:
            raise VisitSeedError("SCHEMA_INVALID", f"{field} must be a list with at most {max_items} items")
        seen: set[str] = set()
        out: list[str] = []
        for item in val:
            if not isinstance(item, str) or item not in allowed:
                raise VisitSeedError("UNKNOWN_CATALOG_ID", f"Unknown {field} item: {item!r}")
            if item in seen:
                raise VisitSeedError("SCHEMA_INVALID", f"Duplicate item in {field}: {item!r}")
            seen.add(item)
            out.append(item)
        return out

    props = _check_unique_list("props", VALID_PROP_IDS, 12)
    stones = _check_unique_list("stones", VALID_STONE_IDS, 8)
    dioramas = _check_unique_list("dioramas", VALID_DIORAMA_IDS, 4)
    active_synergies = _check_unique_list("active_synergies", VALID_SYNERGY_IDS, 3)

    visitor_file = payload.get("visitor_file")
    if not isinstance(visitor_file, str) or visitor_file not in VALID_VISITOR_FILES:
        raise VisitSeedError("UNKNOWN_CATALOG_ID", f"Unknown visitor_file: {visitor_file!r}")

    evolution_axis = payload.get("evolution_axis")
    if not isinstance(evolution_axis, str) or evolution_axis not in VALID_EVOLUTION_AXES:
        raise VisitSeedError("SCHEMA_INVALID", f"Invalid evolution_axis: {evolution_axis!r}")

    day_streak = payload.get("day_streak")
    if isinstance(day_streak, bool) or not isinstance(day_streak, int) or not (0 <= day_streak <= 9999):
        raise VisitSeedError("SCHEMA_INVALID", f"day_streak must be integer 0..9999, got {day_streak!r}")

    created_day = payload.get("created_day")
    if not isinstance(created_day, str) or not _DATE_RE.fullmatch(created_day):
        raise VisitSeedError("SCHEMA_INVALID", f"created_day must match YYYY-MM-DD, got {created_day!r}")

    return {
        "v": SEED_VERSION,
        "nickname": nickname,
        "hat_id": hat_id,
        "props": props,
        "stones": stones,
        "dioramas": dioramas,
        "visitor_file": visitor_file,
        "active_synergies": active_synergies,
        "evolution_axis": evolution_axis,
        "day_streak": day_streak,
        "created_day": created_day,
    }


def encode_visit_seed(payload: Mapping[str, Any]) -> str:
    """Encodes a validated snapshot payload into `v25.<b64url(zlib(json))>.<sha256_8>` (<= 2048 B)."""
    validated = validate_visit_seed_payload(dict(payload))
    raw = json.dumps(validated, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    compressed = zlib.compress(raw, level=9)
    b64 = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
    body = f"{SEED_VERSION}.{b64}"
    chk = hashlib.sha256(body.encode("ascii")).hexdigest()[:8]
    code = f"{body}.{chk}"
    if len(code.encode("ascii")) > MAX_SEED_BYTES:
        raise VisitSeedError("OVERSIZE", f"Encoded seed exceeds {MAX_SEED_BYTES} bytes")
    return code


def decode_visit_seed(seed_code: str) -> dict[str, Any]:
    """Decodes and strictly validates an offline visit seed code."""
    if not isinstance(seed_code, str):
        raise VisitSeedError("MALFORMED", "Seed code must be a string")
    s = seed_code.strip()
    if not s:
        raise VisitSeedError("MALFORMED", "Seed code is empty")
    try:
        raw_bytes = s.encode("ascii")
    except UnicodeEncodeError as exc:
        raise VisitSeedError("MALFORMED", "Seed code must be pure ASCII") from exc
    if len(raw_bytes) > MAX_SEED_BYTES:
        raise VisitSeedError("OVERSIZE", f"Seed exceeds {MAX_SEED_BYTES} bytes")

    parts = s.split(".")
    if len(parts) != 3:
        raise VisitSeedError("MALFORMED", "Expected v25.<b64url>.<chk8>")
    prefix, b64, chk = parts
    if prefix != SEED_VERSION:
        raise VisitSeedError("VERSION_MISMATCH", f"Unsupported prefix: {prefix}")
    if not b64 or not _B64URL_RE.fullmatch(b64):
        raise VisitSeedError("MALFORMED", "Invalid Base64URL payload segment")
    if not _CHK8_RE.fullmatch(chk):
        raise VisitSeedError("BAD_CHECKSUM_FORMAT", "Checksum must be 8 lowercase hex chars")

    expected = hashlib.sha256(f"{prefix}.{b64}".encode("ascii")).hexdigest()[:8]
    if not hmac.compare_digest(chk, expected):
        raise VisitSeedError("CHECKSUM_MISMATCH", "SHA-256 checksum mismatch")

    try:
        pad = "=" * (-len(b64) % 4)
        compressed = base64.urlsafe_b64decode((b64 + pad).encode("ascii"))
    except Exception as exc:
        raise VisitSeedError("MALFORMED", f"Base64 decode failed: {exc}") from exc

    try:
        decomp = zlib.decompressobj()
        inflated = decomp.decompress(compressed, MAX_INFLATED_BYTES + 1)
        if len(inflated) > MAX_INFLATED_BYTES or not decomp.eof:
            raise VisitSeedError("DECOMPRESS_BOMB", f"Inflated payload exceeds {MAX_INFLATED_BYTES} bytes")
        obj = json.loads(inflated.decode("utf-8"))
    except VisitSeedError:
        raise
    except Exception as exc:
        raise VisitSeedError("MALFORMED", f"Zlib/JSON decode failed: {exc}") from exc

    return validate_visit_seed_payload(obj)


def _extract_attr(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def build_snapshot_from_state(
    state: Any,
    diorama_store: Optional[Any] = None,
    cairn_state: Optional[Any] = None,
    *,
    world_store: Optional[Any] = None,
    active_synergies: Optional[list[str]] = None,
    nickname: str = "",
) -> dict[str, Any]:
    """Builds a schema-compliant v25 visit seed snapshot dict from runtime state objects."""
    raw_nick = (
        str(nickname or "").strip()
        or str(_extract_attr(state, "nickname", "") or "").strip()
        or str(_extract_attr(state, "pet_name", "") or "").strip()
        or "뽕뽕이"
    )
    clean_nick = _CONTROL_CHAR_RE.sub("", raw_nick)[:24] or "뽕뽕이"

    raw_hat = str(_extract_attr(state, "equipped_hat", "none") or "none").strip()
    hat_id = raw_hat if raw_hat in VALID_HAT_IDS else "none"

    raw_props = _extract_attr(state, "placed_props", None) or _extract_attr(state, "unlocked_props", None) or []
    props = list(dict.fromkeys(str(p) for p in raw_props if str(p) in VALID_PROP_IDS))[:12]

    raw_stones = _extract_attr(state, "rare_stones", None) or _extract_attr(cairn_state, "rare_stones", None) or []
    stones = list(dict.fromkeys(str(s) for s in raw_stones if str(s) in VALID_STONE_IDS))[:8]

    raw_dioramas = (
        _extract_attr(diorama_store, "placed_items", None)
        or _extract_attr(state, "placed_dioramas", None)
        or []
    )
    dioramas = list(dict.fromkeys(str(d) for d in raw_dioramas if str(d) in VALID_DIORAMA_IDS))[:4]

    raw_visitor = str(_extract_attr(state, "favorite_visitor_file", "") or _extract_attr(state, "last_visitor_file", "") or "Fox.glb")
    visitor_file = raw_visitor if raw_visitor in VALID_VISITOR_FILES else "Fox.glb"

    raw_syns = active_synergies if active_synergies is not None else (_extract_attr(state, "active_synergies", None) or [])
    syns: list[str] = []
    for item in raw_syns:
        sid = item.get("id") if isinstance(item, Mapping) else str(item)
        if sid in VALID_SYNERGY_IDS and sid not in syns:
            syns.append(str(sid))
    syns = syns[:3]

    evo_axis = str(_extract_attr(state, "dominant_evolution_axis", "") or _extract_attr(state, "evolution_axis", "") or "").strip()
    if evo_axis not in VALID_EVOLUTION_AXES:
        axes = _extract_attr(state, "evolution_axes", None)
        if isinstance(axes, Mapping) and axes:
            best = max(
                ((k, float(v or 0.0)) for k, v in axes.items() if k in VALID_EVOLUTION_AXES),
                key=lambda kv: kv[1],
                default=("focus", 0.0),
            )[0]
            evo_axis = best
        else:
            evo_axis = "focus"

    streak_val = _extract_attr(cairn_state, "streak_days", None)
    if streak_val is None:
        streak_val = _extract_attr(world_store, "day_streak", None)
    if streak_val is None:
        streak_val = _extract_attr(state, "day_streak", 0)
    day_streak = max(0, min(9999, int(streak_val or 0)))

    created_day = datetime.date.today().strftime("%Y-%m-%d")

    return validate_visit_seed_payload(
        {
            "v": SEED_VERSION,
            "nickname": clean_nick,
            "hat_id": hat_id,
            "props": props,
            "stones": stones,
            "dioramas": dioramas,
            "visitor_file": visitor_file,
            "active_synergies": syns,
            "evolution_axis": evo_axis,
            "day_streak": day_streak,
            "created_day": created_day,
        }
    )


def to_guest_pet_payload(decoded: Mapping[str, Any], duration_sec: int = 180) -> dict[str, Any]:
    """Converts a validated visit seed payload into the `window.spawnGuestPet` JS bridge payload."""
    validated = validate_visit_seed_payload(dict(decoded))
    return {
        "nickname": validated["nickname"],
        "hat_id": validated["hat_id"],
        "visitor_file": validated["visitor_file"],
        "evolution_axis": validated["evolution_axis"],
        "duration_sec": max(10, min(3600, int(duration_sec))),
    }


def import_visit_seed(
    seed_code: str,
    state: Optional[Any] = None,
    event_bus: Optional[Any] = None,
    js_bridge: Optional[Any] = None,
    duration_sec: int = 180,
) -> dict[str, Any]:
    """Validates an offline visit seed, spawns a guest pet via JS bridge, and emits `v25.rare_visitor_spawned`."""
    decoded = decode_visit_seed(seed_code)
    guest_payload = to_guest_pet_payload(decoded, duration_sec=duration_sec)
    now_ts = time.time()

    if js_bridge is not None:
        if hasattr(js_bridge, "spawn_guest_pet") and callable(js_bridge.spawn_guest_pet):
            js_bridge.spawn_guest_pet(guest_payload)
        elif callable(js_bridge):
            payload_json = json.dumps(guest_payload, ensure_ascii=False)
            js_bridge(f"typeof window.spawnGuestPet === 'function' && window.spawnGuestPet({payload_json});")

    if event_bus is not None and hasattr(event_bus, "publish"):
        event_bus.publish(
            "v25.rare_visitor_spawned",
            {
                "visitor_file": decoded["visitor_file"],
                "rarity": "Rare",
                "source": "offline_visit_seed",
                "boosted_by_radar": False,
                "guest_nickname": decoded["nickname"],
                "ts": now_ts,
            },
        )

    if state is not None and hasattr(state, "record_evolution_activity"):
        try:
            state.record_evolution_activity("social", 1, now_ts=now_ts)
        except Exception:
            pass

    return {
        "decoded": decoded,
        "guest_payload": guest_payload,
        "spawned": True,
    }


def _write_minimal_png(out: Path, width: int = 64, height: int = 64, rgb: tuple[int, int, int] = (248, 244, 236)) -> None:
    """Pure-Python minimal valid PNG fallback when Qt GUI/QImage is unavailable."""
    w = max(1, min(1024, int(width)))
    h = max(1, min(1024, int(height)))
    r, g, b = rgb

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    row = b"\x00" + bytes([r, g, b]) * w
    raw_img = row * h
    ihdr = struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_img, level=6))
        + _chunk(b"IEND", b"")
    )
    out.write_bytes(png_bytes)


def export_snapshot_png(
    widget_or_pixmap_or_state: Any,
    out_path: Union[str, Path],
    width: int = 480,
    height: int = 320,
) -> Path:
    """Exports a local PNG snapshot from a QWidget, QPixmap/QImage, or state dict with headless QImage fallback."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    # 1. Direct QPixmap / QImage save
    if hasattr(widget_or_pixmap_or_state, "save") and hasattr(widget_or_pixmap_or_state, "isNull"):
        try:
            if not widget_or_pixmap_or_state.isNull() and widget_or_pixmap_or_state.save(str(out), "PNG"):
                if out.exists() and out.stat().st_size > 8:
                    return out
        except Exception:
            pass

    # 2. QWidget.grab()
    if hasattr(widget_or_pixmap_or_state, "grab") and callable(widget_or_pixmap_or_state.grab):
        try:
            pix = widget_or_pixmap_or_state.grab()
            if pix is not None and not pix.isNull() and pix.save(str(out), "PNG"):
                if out.exists() and out.stat().st_size > 8:
                    return out
        except Exception:
            pass

    # 3. Headless QImage card render fallback
    try:
        from PyQt6.QtCore import QRect, Qt
        from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen

        img = QImage(max(64, int(width)), max(64, int(height)), QImage.Format.Format_ARGB32)
        img.fill(QColor("#FBF8F4"))
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("#DECBB6"), 3))
        painter.drawRoundedRect(QRect(8, 8, img.width() - 16, img.height() - 16), 16, 16)

        title = "naomao-pet v25 Snapshot"
        nick = str(_extract_attr(widget_or_pixmap_or_state, "nickname", "") or _extract_attr(widget_or_pixmap_or_state, "pet_name", "") or "뽕뽕이")
        hat = str(_extract_attr(widget_or_pixmap_or_state, "hat_id", "") or _extract_attr(widget_or_pixmap_or_state, "equipped_hat", "none"))
        streak = int(_extract_attr(widget_or_pixmap_or_state, "day_streak", 0) or 0)

        painter.setPen(QColor("#2E221D"))
        painter.setFont(QFont("Pretendard", 15, QFont.Weight.Bold))
        painter.drawText(QRect(24, 28, img.width() - 48, 36), Qt.AlignmentFlag.AlignLeft, title)
        painter.setFont(QFont("Pretendard", 12))
        painter.setPen(QColor("#5C4B42"))
        painter.drawText(
            QRect(24, 80, img.width() - 48, img.height() - 104),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            f"Pet: {nick}\nHat: {hat}\nStreak: {streak}d\nDate: {datetime.date.today().isoformat()}",
        )
        painter.end()
        if img.save(str(out), "PNG") and out.exists() and out.stat().st_size > 8:
            return out
    except Exception:
        pass

    # 4. Pure-Python minimal valid PNG fallback
    _write_minimal_png(out, width=min(128, width), height=min(128, height))
    return out
