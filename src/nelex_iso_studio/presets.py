"""Removal presets for Nelex ISO Studio.

IMPORTANT — honest scope note: these presets only *list* Windows
AppX packages / components by name and mark matching entries in the
editor. Nothing is removed inside this editor. Actual removal happens
at rebuild time, on Windows, via DISM / wimlib against install.wim —
see ``rebuild.py``. On this Linux VM there is no DISM, so removal is
planned, not performed.

Preset levels:
- Safe:       preinstalled consumer apps only; Windows itself untouched.
- Balanced:   Safe + Xbox / gaming and cloud-consumer apps.
- Aggressive: Balanced + Cortana, Edge WebView leftovers, OneDrive,
              and other components some users remove. Higher risk:
              can break search, widgets, or Store updates. Use only if
              you know what each item does.
"""

from __future__ import annotations

# Each item: (package family / display name, honest note)
SAFE = [
    ("Microsoft.BingWeather", "Weather app — safe to remove."),
    ("Microsoft.GetHelp", "Get Help app — safe to remove."),
    ("Microsoft.Microsoft3DViewer", "3D Viewer — safe to remove."),
    ("Microsoft.MicrosoftSolitaireCollection", "Solitaire — safe to remove."),
    ("Microsoft.MixedReality.Portal", "Mixed Reality Portal — safe to remove."),
    ("Microsoft.WindowsMaps", "Maps app — safe to remove."),
    ("Microsoft.ZuneMusic", "Groove Music / Media Player legacy — safe to remove."),
    ("Microsoft.ZuneVideo", "Movies & TV — safe to remove."),
    ("Microsoft.BingNews", "News app — safe to remove."),
    ("Microsoft.MicrosoftOfficeHub", "Office hub — safe to remove."),
    ("Microsoft.SkypeApp", "Skype — safe to remove."),
    ("Microsoft.People", "People app — safe to remove."),
]

BALANCED_EXTRA = [
    ("Microsoft.XboxApp", "Xbox app — removes Xbox console companion."),
    ("Microsoft.XboxGameOverlay", "Game Bar overlay — removes Win+G bar."),
    ("Microsoft.XboxGamingOverlay", "Gaming overlay — removes Game Bar."),
    ("Microsoft.XboxIdentityProvider", "Xbox identity — needed by some Xbox games."),
    ("Microsoft.XboxSpeechToTextOverlay", "Xbox speech overlay."),
    ("Microsoft.OneDrive", "OneDrive client — cloud sync stops working."),
    ("Microsoft.WindowsFeedbackHub", "Feedback Hub — safe to remove."),
    ("Microsoft.YourPhone", "Phone Link — breaks phone pairing."),
    ("Microsoft.Todos", "Microsoft To Do — safe to remove."),
    ("Microsoft.PowerAutomateDesktop", "Power Automate — safe to remove."),
]

AGGRESSIVE_EXTRA = [
    ("Microsoft.549981C3F5F10", "Cortana — breaks voice assistant and some search hooks."),
    ("Microsoft.Windows.Cortana", "Cortana (older builds) — same risk as above."),
    ("Microsoft.MicrosoftEdge", "Edge browser — removing it can break WebView2 apps and widgets."),
    ("Microsoft.MicrosoftEdge.Stable", "Edge stable channel — same risk as above."),
    ("Microsoft.WindowsStore", "Microsoft Store — WITHOUT it you cannot reinstall AppX apps."),
    ("Microsoft.StorePurchaseApp", "Store purchase helper — goes with the Store."),
    ("Microsoft.WindowsCalculator", "Calculator — trivial, but some users keep it."),
    ("Microsoft.WindowsCamera", "Camera app — breaks the built-in camera app."),
    ("Microsoft.WindowsSoundRecorder", "Sound Recorder — safe, but trivial saving."),
    ("Microsoft.Windows.Photos", "Photos app — breaks default image viewer."),
]

PRESETS = {
    "Safe": {
        "description": "Consumer apps only. Windows itself untouched.",
        "items": SAFE,
    },
    "Balanced": {
        "description": "Safe + Xbox/gaming and cloud-consumer apps.",
        "items": SAFE + BALANCED_EXTRA,
    },
    "Aggressive": {
        "description": ("Balanced + Cortana, Edge, Store and system apps. "
                        "Higher risk — can break search, widgets or updates."),
        "items": SAFE + BALANCED_EXTRA + AGGRESSIVE_EXTRA,
    },
}


def preset_names() -> list[str]:
    return list(PRESETS)


def preset_items(level: str) -> list[tuple[str, str]]:
    """Return [(package_name, note)] for a preset level (case-insensitive)."""
    for name, data in PRESETS.items():
        if name.lower() == level.lower():
            return list(data["items"])
    raise ValueError(f"unknown preset: {level!r} "
                     f"(available: {', '.join(preset_names())})")


def preset_description(level: str) -> str:
    for name, data in PRESETS.items():
        if name.lower() == level.lower():
            return data["description"]
    raise ValueError(f"unknown preset: {level!r}")


def match_entries(level: str, entry_names: list[str]) -> list[str]:
    """Given ISO entry names, return the ones a preset would target.

    Matching is case-insensitive substring matching, because ISO9660
    names are upper-case and AppX packages live inside install.wim
    (not as top-level ISO files) — a match here means "this name was
    found in the image listing", not "this package was removed".
    """
    targets = [name.lower() for name, _ in preset_items(level)]
    matched = []
    for entry in entry_names:
        low = entry.lower()
        if any(t in low for t in targets):
            matched.append(entry)
    return matched
