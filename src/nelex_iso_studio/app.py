"""tkinter GUI for Nelex ISO Studio — Orion dark theme.

Layout: toolbar (Open ISO / presets / actions) + tree/list panel of the
ISO contents with sizes and checkboxes to mark items for removal +
status bar with the estimated size saved.

Honesty rules enforced here:
- "Estimated size saved" is the SUM of checked items' sizes, labelled
  as an estimate — removal itself happens only at rebuild time.
- "Simulated run" opens a window clearly labelled SIMULATION; it is
  NOT a real VM and never claims to boot the ISO.
- "Test boot (QEMU)" only runs when qemu-system-x86_64 exists, with
  user-selectable RAM (1 / 2 / 4 / 8 GB, default 2 GB, max 8 GB) and a
  warning dialog stating it WILL use host CPU/RAM — more RAM selected
  means more host RAM used. If QEMU is missing, it explains how to
  install it instead of pretending.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .iso_reader import ISOImage, IsoError
from .presets import PRESETS, match_entries, preset_description
from .rebuild import (QEMU_DEFAULT_RAM_MB, QEMU_MAX_RAM_MB,
                      QEMU_RAM_OPTIONS_MB, RebuildError,
                      check_tools, missing_tools_report, qemu_command)

# Orion dark theme
BG = "#0B1020"
PANEL = "#111832"
PANEL2 = "#151D3A"
FG = "#E6E8F0"
MUTED = "#8A90A6"
ACCENT = "#5B5BD6"
ACCENT_HOVER = "#6C6CE0"
BORDER = "#232B4D"
GREEN = "#3FB96B"
RED = "#E5484D"
YELLOW = "#E5B545"


def _fmt_size(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{size} B"
        size /= 1024
    return f"{size:.1f} GB"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Nelex ISO Studio")
        self.geometry("980x640")
        self.configure(bg=BG)
        self.iso: ISOImage | None = None
        self.iso_path = ""
        self.test_ram_mb = QEMU_DEFAULT_RAM_MB  # 2 GB; selectable 1/2/4/8 GB
        self.checked: set[str] = set()   # entry paths marked for removal
        self._style()
        self._build()

    # -- theme ------------------------------------------------------------
    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG,
                        font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED,
                        font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=BG, foreground=FG,
                        font=("Segoe UI", 14, "bold"))
        style.configure("Accent.TButton", background=ACCENT, foreground="white",
                        borderwidth=0, font=("Segoe UI", 10, "bold"),
                        padding=8)
        style.map("Accent.TButton", background=[("active", ACCENT_HOVER)])
        style.configure("TButton", background=PANEL2, foreground=FG,
                        borderwidth=1, bordercolor=BORDER,
                        font=("Segoe UI", 10), padding=6)
        style.map("TButton", background=[("active", PANEL)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=FG, bordercolor=BORDER, rowheight=24,
                        font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background=PANEL2,
                        foreground=FG, font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)])

    # -- layout -----------------------------------------------------------
    def _build(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=12, pady=(12, 4))
        ttk.Label(top, text="Nelex ISO Studio",
                  style="Title.TLabel").pack(side="left")
        ttk.Label(top, text="  Windows ISO manipulator  •  Orion theme",
                  style="Muted.TLabel").pack(side="left", pady=(6, 0))

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", padx=12, pady=6)
        ttk.Button(toolbar, text="Open ISO…", style="Accent.TButton",
                   command=self.open_iso).pack(side="left", padx=(0, 6))
        for level in ("Safe", "Balanced", "Aggressive"):
            ttk.Button(toolbar, text=f"Preset: {level}",
                       command=lambda l=level: self.apply_preset(l)
                       ).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Simulated run",
                   command=self.simulated_run).pack(side="left", padx=(12, 3))
        ttk.Button(toolbar, text="Test boot (QEMU)",
                   command=self.test_boot).pack(side="left", padx=3)
        ttk.Label(toolbar, text="RAM do teste:",
                  style="Muted.TLabel").pack(side="left", padx=(12, 2))
        self.ram_var = tk.StringVar(
            value=f"{QEMU_DEFAULT_RAM_MB // 1024} GB")
        self.ram_combo = ttk.Combobox(
            toolbar, textvariable=self.ram_var, width=6, state="readonly",
            values=[f"{m // 1024} GB" for m in QEMU_RAM_OPTIONS_MB])
        self.ram_combo.pack(side="left", padx=2)
        self.ram_combo.bind("<<ComboboxSelected>>", self._on_ram_selected)
        ttk.Label(toolbar, text="(mais RAM = mais RAM do PC usada)",
                  style="Muted.TLabel").pack(side="left", padx=2)

        self.info_label = ttk.Label(self, text="No ISO loaded.",
                                    style="Muted.TLabel")
        self.info_label.pack(fill="x", padx=12, pady=(0, 4))

        columns = ("remove", "name", "size", "type")
        self.tree = ttk.Treeview(self, columns=columns, show="headings",
                                 selectmode="browse")
        self.tree.heading("remove", text="Remove?")
        self.tree.heading("name", text="Path")
        self.tree.heading("size", text="Size")
        self.tree.heading("type", text="Type")
        self.tree.column("remove", width=80, anchor="center")
        self.tree.column("name", width=560, anchor="w")
        self.tree.column("size", width=110, anchor="e")
        self.tree.column("type", width=90, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=12, pady=4)
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<space>", self._on_tree_space)

        status = ttk.Frame(self)
        status.pack(fill="x", padx=12, pady=(4, 12))
        self.saved_label = ttk.Label(
            status, text="Estimated size saved: 0 B (estimate only — "
                         "removal happens at rebuild time)",
            style="Muted.TLabel")
        self.saved_label.pack(side="left")
        ttk.Label(status, text="Removal is planned here, applied via "
                  "DISM/wimlib at rebuild on Windows.",
                  style="Muted.TLabel").pack(side="right")

    def _on_ram_selected(self, event=None):
        """Keep self.test_ram_mb in sync with the RAM combobox."""
        try:
            gb = int(self.ram_var.get().split()[0])
        except (ValueError, IndexError):
            self.ram_var.set(f"{QEMU_DEFAULT_RAM_MB // 1024} GB")
            self.test_ram_mb = QEMU_DEFAULT_RAM_MB
            return
        mb = gb * 1024
        if mb in QEMU_RAM_OPTIONS_MB:
            self.test_ram_mb = mb
        else:
            self.ram_var.set(f"{QEMU_DEFAULT_RAM_MB // 1024} GB")
            self.test_ram_mb = QEMU_DEFAULT_RAM_MB

    # -- ISO loading ------------------------------------------------------
    def open_iso(self):
        path = filedialog.askopenfilename(
            title="Open Windows ISO",
            filetypes=[("ISO images", "*.iso"), ("All files", "*.*")])
        if not path:
            return
        try:
            image = ISOImage(path).open()
        except IsoError as exc:
            messagebox.showerror("Cannot open ISO", str(exc))
            return
        except OSError as exc:
            messagebox.showerror("Cannot open ISO", f"read error: {exc}")
            return
        if self.iso is not None:
            self.iso.close()
        self.iso = image
        self.iso_path = path
        self.checked.clear()
        self._populate()
        det = image.detect_windows()
        flags = []
        if det["install_wim"]:
            flags.append("install.wim found")
        if det["install_esd"]:
            flags.append("install.esd found")
        if det["setup_exe"]:
            flags.append("setup.exe found")
        flags.append("boot image: yes" if det["boot_image"]
                     else "boot image: no")
        self.info_label.config(
            text=f"{os.path.basename(path)}  •  Volume: "
                 f"{image.volume_id or '(unnamed)'}  •  "
                 f"{len(image.files())} files, {_fmt_size(image.total_size())}"
                 f"  •  {', '.join(flags)}")

    def _populate(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        if self.iso is None:
            return
        for entry in sorted(self.iso.entries, key=lambda e: e.path.lower()):
            box = "☐"
            self.tree.insert("", "end", iid=entry.path, values=(
                box, entry.path, "" if entry.is_dir else _fmt_size(entry.size),
                "DIR" if entry.is_dir else "FILE"))

    # -- checkboxes / estimates -------------------------------------------
    def _toggle(self, path: str):
        if path in self.checked:
            self.checked.discard(path)
        else:
            self.checked.add(path)
        self._refresh_row(path)
        self._update_estimate()

    def _refresh_row(self, path: str):
        if not self.tree.exists(path):
            return
        values = list(self.tree.item(path, "values"))
        values[0] = "☑" if path in self.checked else "☐"
        self.tree.item(path, values=values)

    def _on_tree_click(self, event):
        row = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if row and col == "#1":  # Remove? column
            self._toggle(row)

    def _on_tree_space(self, event):
        selected = self.tree.selection()
        if selected:
            self._toggle(selected[0])
        return "break"

    def _dir_size(self, entry) -> int:
        """Size of a directory = sum of all files under it."""
        prefix = entry.path + "/"
        return sum(e.size for e in self.iso.files()
                   if e.path.startswith(prefix))

    def estimated_saved(self) -> int:
        if self.iso is None:
            return 0
        total = 0
        for path in self.checked:
            entry = next((e for e in self.iso.entries if e.path == path), None)
            if entry is None:
                continue
            total += self._dir_size(entry) if entry.is_dir else entry.size
        return total

    def _update_estimate(self):
        self.saved_label.config(
            text=f"Estimated size saved: {_fmt_size(self.estimated_saved())}"
                 f" (estimate only — removal happens at rebuild time)")

    # -- presets ----------------------------------------------------------
    def apply_preset(self, level: str):
        if self.iso is None:
            messagebox.showinfo("No ISO loaded",
                                "Open an ISO first, then apply a preset.")
            return
        names = [e.path for e in self.iso.entries]
        matched = match_entries(level, names)
        for path in matched:
            self.checked.add(path)
            self._refresh_row(path)
        self._update_estimate()
        messagebox.showinfo(
            f"Preset: {level}",
            f"{preset_description(level)}\n\n"
            f"Matched {len(matched)} entr{'y' if len(matched) == 1 else 'ies'} "
            f"in this ISO listing and marked them for removal.\n\n"
            "Note: AppX packages live inside install.wim, so a preset "
            "usually matches nothing in the top-level ISO listing — the "
            "real removal list is applied to the WIM at rebuild time "
            "on Windows (DISM/wimlib), not here.")

    # -- simulated run ----------------------------------------------------
    def simulated_run(self):
        """Clearly-labelled simulation — NOT a real VM, NOT a real boot."""
        if self.iso is None:
            messagebox.showinfo("No ISO loaded",
                                "Open an ISO first to preview a simulated run.")
            return
        win = tk.Toplevel(self)
        win.title("Simulated run — SIMULATION ONLY")
        win.geometry("560x380")
        win.configure(bg=BG)
        ttk.Label(win, text="SIMULATION — not a real VM, not a real boot",
                  foreground=YELLOW, background=BG,
                  font=("Segoe UI", 11, "bold")).pack(pady=(14, 4))
        ttk.Label(win, text=f"Previewing: {os.path.basename(self.iso_path)}",
                  style="Muted.TLabel").pack(pady=(0, 10))
        log = tk.Text(win, bg=PANEL, fg=FG, insertbackground=FG,
                      font=("Consolas", 10), height=14, width=64)
        log.pack(padx=14, pady=4, fill="both", expand=True)
        steps = [
            "[SIM] Loading ISO image (simulated)…",
            "[SIM] BIOS/UEFI: boot device = CD-ROM (simulated)…",
            "[SIM] Windows Setup: language selection (simulated)…",
            "[SIM] Windows Setup: 'Install now' (simulated)…",
            "[SIM] Disk selection (simulated — nothing was written)…",
            "[SIM] Copying files… 12% (simulated)…",
            "[SIM] Copying files… 100% (simulated)…",
            "[SIM] First boot into desktop (simulated)…",
            "[SIM] Done. Nothing was actually booted or installed.",
        ]
        for i, step in enumerate(steps):
            log.after(i * 450, lambda s=step: (
                log.insert("end", s + "\n"), log.see("end")))
        ttk.Button(win, text="Close", command=win.destroy).pack(pady=10)

    # -- QEMU test boot ---------------------------------------------------
    def test_boot(self):
        if not self.iso_path:
            messagebox.showinfo("No ISO loaded",
                                "Open an ISO first, then test-boot it.")
            return
        tools = check_tools()
        if not tools["qemu"]:
            messagebox.showinfo(
                "QEMU is not installed",
                "QEMU was not found on this machine, so no virtual "
                "machine was started.\n\n"
                "To install it:\n"
                "  Ubuntu/Debian:  sudo apt install qemu-system-x86\n"
                "  Windows:        download QEMU from qemu.org and add "
                "it to PATH.\n\n"
                "After installing, this button will offer a "
                "test boot with selectable RAM (1 / 2 / 4 / 8 GB, "
                "default 2 GB).")
            return
        ram = self.test_ram_mb
        ok = messagebox.askyesno(
            "Test boot with QEMU?",
            "This will start a REAL virtual machine from the ISO.\n\n"
            f"It WILL use host CPU and RAM: {ram} MB selected "
            f"(max {QEMU_MAX_RAM_MB} MB). More RAM selected = more "
            "host RAM used while the test VM runs — there is no "
            "zero-cost VM.\n\n"
            "The ISO is opened read-only (-snapshot): nothing is "
            "written back to it.\n\n"
            "Start the test boot?")
        if not ok:
            return
        try:
            cmd = qemu_command(self.iso_path, ram_mb=ram)
        except RebuildError as exc:
            messagebox.showerror("Cannot start QEMU", str(exc))
            return
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError as exc:
            messagebox.showerror("Cannot start QEMU", f"failed to launch: {exc}")
            return
        messagebox.showinfo(
            "QEMU started",
            f"QEMU test boot started with {ram} MB RAM "
            f"({ram // 1024} GB).\n"
            "That RAM is host RAM in use while the VM runs.\n"
            "Close the QEMU window to stop it.")

    # -- tools report -----------------------------------------------------
    def show_tools(self):  # helper, wired from a future menu if needed
        messagebox.showinfo("External tools", missing_tools_report())


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
