"""Rebuild logic for ISO Forger X.

Honest contract: this module NEVER claims a rebuild succeeded unless
the external tool actually ran and exited 0. It only *plans* the
command line and checks tool availability.

- On Windows: DISM (to service install.wim) + oscdimg (to rebuild a
  bootable ISO). Both ship with the Windows ADK / are part of Windows.
- On Linux: xorriso (preferred) or mkisofs/genisoimage. These can
  rebuild a bootable ISO from an extracted tree, but they cannot
  service a Windows WIM — AppX removal on Linux is NOT supported here.
- If the needed tool is missing, the caller gets a clear message
  explaining exactly what is missing and how to install it.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess


class RebuildError(Exception):
    """Raised when a rebuild cannot run (missing tool, bad input, ...)."""


# ---------------------------------------------------------------- tools
def check_tools() -> dict:
    """Check availability of every external tool we may need.

    Returns e.g. {"dism": False, "oscdimg": False, "xorriso": False,
    "mkisofs": False, "wimlib": False, "qemu": False} plus "os".
    """
    return {
        "os": platform.system(),
        "dism": shutil.which("dism") is not None,
        "oscdimg": shutil.which("oscdimg") is not None,
        "xorriso": shutil.which("xorriso") is not None,
        "mkisofs": shutil.which("mkisofs") is not None,
        "genisoimage": shutil.which("genisoimage") is not None,
        "wimlib": shutil.which("wimlib-imagex") is not None,
        "qemu": shutil.which("qemu-system-x86_64") is not None,
    }


def missing_tools_report(tools: dict | None = None) -> str:
    """Human-readable report of what is missing on this machine."""
    tools = tools or check_tools()
    lines = [f"Operating system: {tools['os']}"]
    if tools["os"] == "Windows":
        for tool, hint in (
            ("dism", "ships with Windows (C:\\Windows\\System32\\dism.exe)"),
            ("oscdimg", "install the Windows ADK — Deployment Tools"),
        ):
            status = "found" if tools[tool] else f"MISSING ({hint})"
            lines.append(f"  {tool}: {status}")
    else:
        for tool, hint in (
            ("xorriso", "install with: sudo apt install xorriso"),
            ("mkisofs", "install with: sudo apt install genisoimage"),
            ("wimlib", "install with: sudo apt install wimtools "
                       "(WIM servicing is Windows-only in practice)"),
            ("qemu", "install with: sudo apt install qemu-system-x86"),
        ):
            status = "found" if tools[tool] else f"MISSING ({hint})"
            lines.append(f"  {tool}: {status}")
    return "\n".join(lines)


# ------------------------------------------------------- command planning
def plan_rebuild(source_dir: str, output_iso: str,
                 boot_image: str | None = None,
                 volume_label: str = "ISO_FORGER_X",
                 tools: dict | None = None) -> list[str]:
    """Build the rebuild command for this OS. Does NOT run anything.

    Raises RebuildError with a clear explanation when no suitable tool
    exists on this machine.
    """
    tools = tools or check_tools()
    if not os.path.isdir(source_dir):
        raise RebuildError(f"source directory does not exist: {source_dir}")
    if tools["os"] == "Windows":
        if not tools["oscdimg"]:
            raise RebuildError(
                "oscdimg is not available. Install the Windows ADK "
                "(Deployment Tools) and retry — no ISO was created.")
        cmd = ["oscdimg", "-m", "-o", "-u2", "-udfver102"]
        if boot_image:
            cmd += ["-b" + boot_image]
        cmd += [f"-l{volume_label}", source_dir, output_iso]
        return cmd
    # Linux / other
    if tools["xorriso"]:
        cmd = ["xorriso", "-as", "mkisofs", "-V", volume_label,
               "-J", "-R"]
        if boot_image:
            cmd += ["-b", boot_image, "-no-emul-boot", "-boot-load-size", "4"]
        cmd += ["-o", output_iso, source_dir]
        return cmd
    if tools["mkisofs"] or tools["genisoimage"]:
        tool = "mkisofs" if tools["mkisofs"] else "genisoimage"
        cmd = [tool, "-V", volume_label, "-J", "-R"]
        if boot_image:
            cmd += ["-b", boot_image, "-no-emul-boot", "-boot-load-size", "4"]
        cmd += ["-o", output_iso, source_dir]
        return cmd
    raise RebuildError(
        "No ISO creation tool found on this machine.\n"
        "Install xorriso (sudo apt install xorriso) or mkisofs "
        "(sudo apt install genisoimage) and retry — no ISO was created.")


def run_rebuild(source_dir: str, output_iso: str,
                boot_image: str | None = None,
                volume_label: str = "ISO_FORGER_X") -> subprocess.CompletedProcess:
    """Plan and RUN the rebuild. Returns the CompletedProcess on success.

    Raises RebuildError if the tool is missing or exits non-zero.
    Success is reported only when the tool exits 0 AND the output
    file exists afterwards.
    """
    cmd = plan_rebuild(source_dir, output_iso, boot_image, volume_label)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if result.returncode != 0:
        raise RebuildError(
            f"rebuild tool failed (exit {result.returncode}):\n"
            f"{result.stderr.strip() or result.stdout.strip()}")
    if not os.path.isfile(output_iso):
        raise RebuildError("rebuild tool exited 0 but no output ISO was "
                           f"created at {output_iso}")
    return result


# ------------------------------------------------------------- QEMU check
# Test-boot RAM is user-selectable: 1 / 2 / 4 / 8 GB.
# Default 2 GB, hard maximum 8 GB (Josué's correction, 2026-12-07:
# the test VM must be able to stretch, not be stuck at 1 GB).
# More RAM = more host RAM used while the test VM runs — there is
# still no zero-cost VM; the cap is a ceiling, not a free lunch.
QEMU_DEFAULT_RAM_MB = 2048
QEMU_MAX_RAM_MB = 8192
QEMU_RAM_OPTIONS_MB = (1024, 2048, 4096, 8192)


def qemu_command(iso_path: str, ram_mb: int = QEMU_DEFAULT_RAM_MB) -> list[str]:
    """Build a QEMU test-boot command with user-selected RAM.

    RAM must be one of QEMU_RAM_OPTIONS_MB (1/2/4/8 GB). Raises
    RebuildError if QEMU is missing or the RAM request is invalid
    or exceeds the 8 GB hard cap."""
    # Validate RAM first, so a bad request is rejected even on a
    # machine without QEMU installed.
    if ram_mb not in QEMU_RAM_OPTIONS_MB:
        raise RebuildError(
            f"RAM request {ram_mb} MB is not a supported option. "
            f"Choose one of {', '.join(str(m) for m in QEMU_RAM_OPTIONS_MB)} MB "
            f"(1 / 2 / 4 / 8 GB), max {QEMU_MAX_RAM_MB} MB.")
    if ram_mb > QEMU_MAX_RAM_MB:
        raise RebuildError(
            f"RAM request {ram_mb} MB exceeds the hard cap of "
            f"{QEMU_MAX_RAM_MB} MB. Lower it and retry.")
    if shutil.which("qemu-system-x86_64") is None:
        raise RebuildError(
            "QEMU is not installed on this machine.\n"
            "Install it with: sudo apt install qemu-system-x86\n"
            "No virtual machine was started.")
    if not os.path.isfile(iso_path):
        raise RebuildError(f"ISO not found: {iso_path}")
    return ["qemu-system-x86_64",
            "-m", str(ram_mb),
            "-cdrom", iso_path,
            "-boot", "order=d",
            "-snapshot",          # never write back to the ISO
            "-display", "default"]
