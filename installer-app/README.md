# ISO Forger X — installer app

Builds the Windows program + installer from this folder.

## What it is

- `ISOForgerX.py` — PyInstaller entry point: bundles
  `src/iso_forger_x` into a single `ISOForgerX.exe` (no console,
  admin manifest). Run on Windows from the repo root:
  `pyinstaller installer-app/ISOForgerX.spec`
- `ISOForgerX.spec` — the PyInstaller recipe used above.
- `ISOForgerX.iss` — Inno Setup 6 script. Standard clean installer
  in Portuguese, no ads, no bundled software: Welcome → License
  (MIT) → Install folder → Shortcuts → Install → Finish (option to
  launch). Uninstaller in Control Panel > Programs. Requires admin.
  Build on Windows with Inno Setup installed:
  `ISCC.exe ISOForgerX.iss`
- `icon.ico`, `wizard-image.bmp`, `wizard-small-image.bmp` —
  ISO Forger X branding for the installer wizard (dark, ISO disc).

## GitHub Actions

`.github/workflows/build-installer.yml` (add at repo root) builds the
`.exe` and the installer on `windows-latest` and publishes the
`ISOForgerX-Setup` artifact. It is not in this repo yet — upload it
via the GitHub web UI (the API integration cannot push
`.github/workflows/` files).
