# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for ISO Forger X — single-file .exe, no console,
admin manifest (the app asks for elevation itself when needed).

Build on Windows:
    pip install pyinstaller
    pyinstaller installer-app/ISOForgerX.spec
Output: dist/ISOForgerX.exe
"""
import os

block_cipher = None

a = Analysis(
    [os.path.join("src", "iso_forger_x", "__main__.py")],
    pathex=[os.path.join("src")],
    binaries=[],
    datas=[],
    hiddenimports=["iso_forger_x"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ISOForgerX",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon="installer-app/icon.ico",
    uac_admin=True,
)
