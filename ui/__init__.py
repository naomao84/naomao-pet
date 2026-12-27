"""UI overlays, speech bubbles, tray icon helpers, and the Ambient Sanctuary drawer."""

from __future__ import annotations

__all__ = [
    "AmbientSanctuaryDrawer",
    "DustBunnyWidget",
    "LLMSettingsDialog",
    "ScreenHoleOverlay",
    "SpeechBubbleWidget",
    "SpiderWebOverlay",
    "StolenPieceWidget",
    "_create_tree_tray_icon",
    "_create_unicorn_tray_icon",
]


def __getattr__(name: str):
    if name == "AmbientSanctuaryDrawer":
        from ui.ambient_hub_drawer import AmbientSanctuaryDrawer
        return AmbientSanctuaryDrawer
    if name in __all__:
        from ui import overlays
        return getattr(overlays, name)
    raise AttributeError(f"module 'ui' has no attribute {name!r}")
