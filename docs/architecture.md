# Nelex ISO Studio — Architecture

## Overview

Nelex ISO Studio is a desktop application for inspecting, customizing and rebuilding Windows installation ISOs. It has three operating modes (see `limits.md` for the honest resource cost of each):

1. **Inspect / edit** — read an ISO, list its contents, remove components, rebuild.
2. **Simulated preview** — a mock desktop showing the intended result (not a VM).
3. **QEMU test-boot with adjustable RAM** — optionally boot the rebuilt ISO in a real VM with RAM you pick: 1 / 2 / 4 / 8 GB (2 GB default, 8 GB max). More RAM = more host RAM used.

```
┌─────────────────────────────────────────────────────────────────┐
│                        Nelex ISO Studio                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │ ISO9660  │  │ Presets  │  │ Rebuild  │  │ Preview / QEMU   │  │
│  │ Reader   │  │ Engine   │  │ Engine   │  │ (sim + capped)   │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────────┬─────────┘  │
│       │             │             │                  │            │
│  ┌────▼─────────────────────────────────────────────────────┐   │
│  │                     Working directory                     │   │
│  │   extracted ISO tree  ·  mounted/parsed install.wim      │   │
│  │   preset manifest     ·  rebuilt ISO output               │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Components

### 1. ISO9660 reader (`src/nelex_iso_studio/iso_reader.py`)

- Parses the ISO9660 filesystem (primary volume descriptor, path table, directory records) without mounting the image, so it works on Windows, Linux and macOS. Pure Python, stdlib only.
- Lists files/directories with sizes and detects Windows install artefacts (`sources/install.wim` / `install.esd`, `sources/setup.exe`, El Torito boot image).
- Honest limitation: reads the plain ISO9660 filesystem only. Joliet and Rock Ridge extensions are not decoded (names appear as stored, usually upper-case), and multi-extent files are not supported (rare for Windows ISOs).

### 2. Presets engine (`src/nelex_iso_studio/presets.py`)

- Presets are defined in code as the `PRESETS` dict (e.g. Minimal, Gaming, Privacy), each mapping to a list of removable items (AppX packages, features, etc.).
- `match_entries()` matches a preset's items against the actual entries found in the opened ISO: an entry that does not exist in this image is skipped and reported, never silently assumed.
- Custom user selections (checkboxes in the UI) are merged on top of the preset; the preset never overrides an explicit user choice without showing it.

### 3. Rebuild engine (`src/nelex_iso_studio/rebuild.py`)

Pipeline:

```
ISO ──► extract tree ──► apply preset + user removals ──► service WIM ──► rebuild ISO
                                          │                      │
                                   DISM (Windows)         oscdimg (Windows ADK)
                                   wimlib (Linux)         xorriso (Linux)
```

- `check_tools()` / `missing_tools_report()` detect which external tools are available and report what's missing instead of pretending.
- **WIM servicing:** on Windows the engine mounts the WIM with DISM, removes provisioned AppX packages and disables features, then commits. On Linux it uses `wimlib-imagex` for the equivalent operations. If neither tool is present, AppX removal is disabled in the UI with an explanation (see `limits.md`).
- **Bootable rebuild:** the boot image (`boot/etfsboot.com` for BIOS, `efi/microsoft/boot/efisys.bin` for UEFI) is preserved from the original ISO. The new ISO is produced with `oscdimg` on Windows, or `xorriso` on Linux. `plan_rebuild()` computes the plan (including the estimated size saved, labelled as an estimate — removal itself happens only at rebuild time); `run_rebuild()` executes it.
- **Safety checks before rebuild:** 64-bit payloads are rejected for 32-bit images; the boot catalog is verified; free disk space is checked (rebuild needs roughly 2× the ISO size).

### 4. Simulator (window in `src/nelex_iso_studio/app.py`)

- The "Simulated run" action opens a tkinter window rendering a mock Windows desktop (taskbar, Start menu, desktop icons, Settings window) from the *resulting* component list: removed apps simply do not appear.
- Pure UI code — no virtualization, no guest OS, no emulation. It reads the same manifest the rebuild engine produces, so the preview and the ISO always agree.
- Every simulator surface carries a visible **SIMULATION** badge; screenshots of it are watermarked as simulated.

### 5. QEMU capped test-boot (`qemu_command()` in `src/nelex_iso_studio/rebuild.py`, launched from `app.py`)

- Optional, launched only from the explicit "Test-boot (QEMU)" action, and only when `qemu-system-x86_64` exists — otherwise the app explains how to install it instead of pretending.
- Command built with hard limits, e.g.:
  `qemu-system-x86_64 -m 1024 -smp 2 -cdrom output.iso -boot d`
- RAM: **selectable 1024 / 2048 / 4096 / 8192 MB** (`QEMU_RAM_OPTIONS_MB`), **2048 MB default, 8192 MB maximum** (`QEMU_DEFAULT_RAM_MB` / `QEMU_MAX_RAM_MB`); `qemu_command()` raises if asked for anything else. A warning dialog states the test-boot **will** use host CPU/RAM — and that more RAM selected means more host RAM used.
- The VM is a throwaway test: no shared folders, no network by default, snapshot mode (`-snapshot`) so the test never writes back into the ISO.

## Project layout

```
nelex-iso-studio/
├── README.md
├── LICENSE
├── .gitignore
├── docs/
│   ├── limits.md          # honest limits (read first)
│   ├── architecture.md    # this file
│   └── presentation.html  # standalone demo presentation
├── src/
│   └── nelex_iso_studio/  # Python package (stdlib only, tkinter GUI)
│       ├── __init__.py
│       ├── __main__.py    # entry point: python -m nelex_iso_studio
│       ├── app.py         # GUI (Orion theme) + simulated-run window
│       ├── iso_reader.py  # pure-Python ISO9660 reader
│       ├── presets.py     # PRESETS dict + matching
│       └── rebuild.py     # rebuild planning/execution + QEMU (capped)
└── tests/
    └── test_iso_reader.py
```

## Requirements

- Python 3.10+
- Windows: DISM (built into Windows) + `oscdimg` (Windows ADK) for full rebuild; QEMU optional.
- Linux: `wimlib-imagex`, `xorriso`, QEMU optional.
- No Windows files are shipped with this project.

## Data flow

1. User opens an `.iso` → ISO9660 reader lists contents, detects edition.
2. User checks items to remove and/or picks a preset → preset engine produces a removal manifest.
3. User clicks Rebuild → rebuilder extracts, services the WIM, rebuilds a bootable ISO.
4. User clicks Simulated Run → simulator renders the mock desktop from the manifest.
5. User clicks Test-boot (optional) → QEMU boots the rebuilt ISO with the RAM they picked (1 / 2 / 4 / 8 GB, default 2 GB).
