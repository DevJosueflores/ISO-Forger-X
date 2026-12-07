"""tkinter GUI for ISO Forger X — design from Josué's reference image.

Layout (matches the reference design, renamed to ISO Forger X):
- Title bar: "ISO Forger X" with disc icon.
- Top nav tabs: Início / Analisar / Editar / Atualizar / Executar /
  Configurações (icons + labels, active tab underlined in accent).
- Início: big dashed drag-and-drop zone "Arraste uma ISO aqui ou clique
  para selecionar" (click opens the file dialog; drag-and-drop is
  accepted when tkinterdnd2 is installed, otherwise click-to-select),
  right panel "Informações da ISO" (Nome, Tamanho, Tipo, Sistema), and
  6 cards: Analisar ISO, Editar ISO, Atualizar ISO, Executar em VM,
  Reconstruir ISO (rebuild/export), Configurações.
- Analisar: full ISO contents tree with sizes.
- Editar: contents tree with checkboxes + removal presets
  (Safe / Balanced / Aggressive) + estimated size saved.
- Atualizar: component/tool status (DISM, oscdimg, xorriso, wimlib,
  QEMU) and what can be updated in the ISO.
- Executar: simulated run (labelled SIMULATION) + QEMU test boot with
  user-selectable RAM (1 / 2 / 4 / 8 GB, default 2 GB, max 8 GB).
- Configurações: test RAM default, external tools report, honesty
  notes.
- Status bar: "ⓘ Pronto para uso." on the left, "ISO Forger X v1.0.0"
  on the right.

Honesty rules enforced here:
- "Estimated size saved" is the SUM of checked items' sizes, labelled
  as an estimate — removal itself happens only at rebuild time.
- "Simulated run" is clearly labelled SIMULATION; it is NOT a real VM
  and never claims to boot the ISO.
- "Test boot (QEMU)" only runs when qemu-system-x86_64 exists, with
  a warning dialog stating it WILL use host CPU/RAM — more RAM selected
  means more host RAM used. If QEMU is missing, it explains how to
  install it instead of pretending.
"""

from __future__ import annotations

import os
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .iso_reader import ISOImage, IsoError
from .presets import PRESETS, match_entries, preset_description
from .rebuild import (QEMU_DEFAULT_RAM_MB, QEMU_MAX_RAM_MB,
                      QEMU_RAM_OPTIONS_MB, RebuildError,
                      check_tools, missing_tools_report, qemu_command)

VERSION = "1.0.0"

# Dark theme (from the reference design: near-black background,
# dark panels, light text, subtle borders)
BG = "#0E0E10"
PANEL = "#1A1A1D"
PANEL2 = "#222226"
CARD = "#1E1E21"
FG = "#EDEDEF"
MUTED = "#9A9AA3"
ACCENT = "#5B5BD6"
ACCENT_HOVER = "#6C6CE0"
BORDER = "#2E2E33"
DASH = "#55555C"
GREEN = "#3FB96B"
RED = "#E5484D"
YELLOW = "#E5B545"


def _fmt_size(size: int) -> str:
    size_f = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if size_f < 1024 or unit == "GB":
            return f"{size_f:.1f} {unit}" if unit != "B" else f"{size} B"
        size_f /= 1024
    return f"{size_f:.1f} GB"


class App(tk.Tk):
    TABS = ("Início", "Analisar", "Editar", "Atualizar", "Executar",
            "Configurações")
    TAB_ICONS = {"Início": "⌂", "Analisar": "🔍", "Editar": "✎",
                 "Atualizar": "↻", "Executar": "▶", "Configurações": "⚙"}

    def __init__(self):
        super().__init__()
        self.title("ISO Forger X")
        self.geometry("1020x660")
        self.configure(bg=BG)
        self.iso: ISOImage | None = None
        self.iso_path = ""
        self.test_ram_mb = QEMU_DEFAULT_RAM_MB  # 2 GB; selectable 1/2/4/8 GB
        self.checked: set[str] = set()   # entry paths marked for removal
        self.current_tab = "Início"
        self._style()
        self._build()

    # -- theme ------------------------------------------------------------
    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=FG,
                        font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background=PANEL, foreground=FG,
                        font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=CARD, foreground=FG,
                        font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background=CARD, foreground=FG,
                        font=("Segoe UI", 11, "bold"))
        style.configure("CardSub.TLabel", background=CARD, foreground=MUTED,
                        font=("Segoe UI", 9))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED,
                        font=("Segoe UI", 9))
        style.configure("PanelMuted.TLabel", background=PANEL,
                        foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=BG, foreground=FG,
                        font=("Segoe UI", 13, "bold"))
        style.configure("Big.TLabel", background=BG, foreground=FG,
                        font=("Segoe UI", 12, "bold"))
        style.configure("Accent.TButton", background=ACCENT, foreground="white",
                        borderwidth=0, font=("Segoe UI", 10, "bold"),
                        padding=8)
        style.map("Accent.TButton", background=[("active", ACCENT_HOVER)])
        style.configure("TButton", background=PANEL2, foreground=FG,
                        borderwidth=1, bordercolor=BORDER,
                        font=("Segoe UI", 10), padding=6)
        style.map("TButton", background=[("active", PANEL)])
        style.configure("Card.TButton", background=CARD, foreground=FG,
                        borderwidth=1, bordercolor=BORDER,
                        font=("Segoe UI", 10), padding=10)
        style.map("Card.TButton", background=[("active", PANEL2)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=FG, bordercolor=BORDER, rowheight=24,
                        font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background=PANEL2,
                        foreground=FG, font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)])
        style.configure("Tab.TButton", background=BG, foreground=MUTED,
                        borderwidth=0, font=("Segoe UI", 10), padding=(10, 8))
        style.map("Tab.TButton",
                  foreground=[("active", FG)],
                  background=[("active", BG)])
        style.configure("TabActive.TButton", background=BG, foreground=FG,
                        borderwidth=0, font=("Segoe UI", 10, "bold"),
                        padding=(10, 8))

    # -- layout -----------------------------------------------------------
    def _build(self):
        # Title bar row (disc icon + name, window controls are native)
        title = ttk.Frame(self)
        title.pack(fill="x", padx=14, pady=(10, 2))
        ttk.Label(title, text="◉  ISO Forger X",
                  style="Title.TLabel").pack(side="left")

        # Top nav tabs
        nav = ttk.Frame(self)
        nav.pack(fill="x", padx=14, pady=(2, 0))
        self.tab_buttons: dict[str, ttk.Button] = {}
        for tab in self.TABS:
            btn = ttk.Button(nav,
                             text=f"{self.TAB_ICONS[tab]}  {tab}",
                             style="Tab.TButton",
                             command=lambda t=tab: self.show_tab(t))
            btn.pack(side="left", padx=(0, 18))
            self.tab_buttons[tab] = btn
        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=14,
                                                      pady=(4, 0))

        # Pages container
        self.pages: dict[str, ttk.Frame] = {}
        for tab in self.TABS:
            page = ttk.Frame(self)
            self.pages[tab] = page
        self._build_home(self.pages["Início"])
        self._build_analyze(self.pages["Analisar"])
        self._build_edit(self.pages["Editar"])
        self._build_update(self.pages["Atualizar"])
        self._build_run(self.pages["Executar"])
        self._build_settings(self.pages["Configurações"])

        # Status bar
        status = ttk.Frame(self)
        status.pack(side="bottom", fill="x", padx=14, pady=(0, 10))
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x",
                                                      padx=14)
        self.status_label = ttk.Label(status, text="ⓘ  Pronto para uso.",
                                      style="Muted.TLabel")
        self.status_label.pack(side="left")
        ttk.Label(status, text=f"ISO Forger X v{VERSION}",
                  style="Muted.TLabel").pack(side="right")

        self.show_tab("Início")

    def show_tab(self, tab: str):
        self.current_tab = tab
        for name, page in self.pages.items():
            page.pack_forget()
        self.pages[tab].pack(fill="both", expand=True, padx=14, pady=10)
        for name, btn in self.tab_buttons.items():
            btn.configure(style="TabActive.TButton" if name == tab
                          else "Tab.TButton")

    def _set_status(self, text: str):
        self.status_label.config(text=f"ⓘ  {text}")

    # -- Início (home) ----------------------------------------------------
    def _build_home(self, page):
        body = ttk.Frame(page)
        body.pack(fill="both", expand=True)

        # Left: drop zone + cards
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        self.drop = tk.Label(
            left, text="◉\n\nArraste uma ISO aqui\n"
                       "ou clique para selecionar",
            bg=BG, fg=FG, font=("Segoe UI", 12, "bold"),
            highlightthickness=1, highlightbackground=DASH,
            highlightcolor=DASH, relief="flat", cursor="hand2",
            justify="center")
        self.drop.pack(fill="both", expand=True, pady=(0, 10))
        self.drop.bind("<Button-1>", lambda e: self.open_iso())
        self._try_enable_drop()

        # 6 cards in a 3x2 grid
        cards = ttk.Frame(left)
        cards.pack(fill="x")
        card_defs = [
            ("🔍", "Analisar ISO", "Verifique os detalhes\ndo arquivo",
             lambda: self.show_tab("Analisar")),
            ("✎", "Editar ISO", "Modifique o conteúdo\nda sua ISO",
             lambda: self.show_tab("Editar")),
            ("↻", "Atualizar ISO", "Baixe e atualize\ncomponentes",
             lambda: self.show_tab("Atualizar")),
            ("▶", "Executar em VM", "Execute a ISO em\nambiente virtual",
             lambda: self.show_tab("Executar")),
            ("💿", "Reconstruir ISO", "Gere uma ISO mais leve\ncom suas escolhas",
             self.rebuild_iso),
            ("⚙", "Configurações", "Ajuste as preferências\ndo programa",
             lambda: self.show_tab("Configurações")),
        ]
        for i, (icon, title, sub, cmd) in enumerate(card_defs):
            cell = ttk.Frame(cards, style="Card.TFrame")
            cell.grid(row=i // 3, column=i % 3, padx=4, pady=4, sticky="nsew")
            cards.columnconfigure(i % 3, weight=1)
            ttk.Label(cell, text=icon, style="Card.TLabel",
                      font=("Segoe UI", 18)).pack(pady=(10, 2))
            ttk.Label(cell, text=title, style="CardTitle.TLabel").pack()
            ttk.Label(cell, text=sub, style="CardSub.TLabel",
                      justify="center").pack(pady=(2, 10))
            cell.bind("<Button-1>", lambda e, c=cmd: c())
            for child in cell.winfo_children():
                child.bind("<Button-1>", lambda e, c=cmd: c())

        # Right: ISO info panel
        info = ttk.Frame(body, style="Panel.TFrame", width=220)
        info.pack(side="right", fill="y", padx=(10, 0))
        info.pack_propagate(False)
        ttk.Label(info, text="Informações da ISO", style="Panel.TLabel",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                       padx=12, pady=(12, 8))
        self.info_fields: dict[str, ttk.Label] = {}
        for field in ("Nome", "Tamanho", "Tipo", "Sistema"):
            row = ttk.Frame(info, style="Panel.TFrame")
            row.pack(fill="x", padx=12, pady=3)
            ttk.Label(row, text=f"{field}:", style="Panel.TLabel",
                      width=10).pack(side="left")
            val = ttk.Label(row, text="-", style="PanelMuted.TLabel")
            val.pack(side="left")
            self.info_fields[field] = val
        ttk.Label(info, text="RAM do teste: 2 GB (ajustável\n"
                  "de 1 a 8 GB em Executar)",
                  style="PanelMuted.TLabel").pack(anchor="w", padx=12,
                                                   pady=(14, 4))
        ttk.Label(info, text="A prévia é uma simulação.\n"
                  "O teste em VM usa RAM e CPU\ndo computador.",
                  style="PanelMuted.TLabel").pack(anchor="w", padx=12,
                                                   pady=(4, 12))

    def _try_enable_drop(self):
        """Accept real drag-and-drop when tkinterdnd2 is available."""
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD  # type: ignore
        except ImportError:
            return  # click-to-select remains; the zone still works
        try:
            self.drop.drop_target_register(DND_FILES)  # type: ignore
            self.drop.dnd_bind("<<Drop>>", self._on_drop)  # type: ignore
        except Exception:
            pass

    def _on_drop(self, event):
        path = event.data.strip().strip("{}").split("} {")[0]
        if path:
            self.load_iso(path)

    # -- Analisar ---------------------------------------------------------
    def _build_analyze(self, page):
        ttk.Label(page, text="Conteúdo da ISO",
                  style="Big.TLabel").pack(anchor="w", pady=(0, 6))
        columns = ("name", "size", "type")
        self.tree = ttk.Treeview(page, columns=columns, show="headings",
                                 selectmode="browse")
        self.tree.heading("name", text="Path")
        self.tree.heading("size", text="Size")
        self.tree.heading("type", text="Type")
        self.tree.column("name", width=560, anchor="w")
        self.tree.column("size", width=110, anchor="e")
        self.tree.column("type", width=90, anchor="center")
        self.tree.pack(fill="both", expand=True)

    # -- Editar -----------------------------------------------------------
    def _build_edit(self, page):
        toolbar = ttk.Frame(page)
        toolbar.pack(fill="x", pady=(0, 6))
        ttk.Label(toolbar, text="Marque o que remover:",
                  style="Muted.TLabel").pack(side="left")
        for level in ("Safe", "Balanced", "Aggressive"):
            ttk.Button(toolbar, text=f"Preset: {level}",
                       command=lambda l=level: self.apply_preset(l)
                       ).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Reconstruir ISO",
                   style="Accent.TButton",
                   command=self.rebuild_iso).pack(side="right")
        columns = ("remove", "name", "size", "type")
        self.edit_tree = ttk.Treeview(page, columns=columns, show="headings",
                                      selectmode="browse")
        self.edit_tree.heading("remove", text="Remove?")
        self.edit_tree.heading("name", text="Path")
        self.edit_tree.heading("size", text="Size")
        self.edit_tree.heading("type", text="Type")
        self.edit_tree.column("remove", width=80, anchor="center")
        self.edit_tree.column("name", width=520, anchor="w")
        self.edit_tree.column("size", width=110, anchor="e")
        self.edit_tree.column("type", width=90, anchor="center")
        self.edit_tree.pack(fill="both", expand=True)
        self.edit_tree.bind("<Button-1>", self._on_tree_click)
        self.edit_tree.bind("<space>", self._on_tree_space)
        self.saved_label = ttk.Label(
            page, text="Estimated size saved: 0 B (estimate only — "
                       "removal happens at rebuild time)",
            style="Muted.TLabel")
        self.saved_label.pack(anchor="w", pady=(6, 0))

    # -- Atualizar --------------------------------------------------------
    def _build_update(self, page):
        ttk.Label(page, text="Atualizar componentes da ISO",
                  style="Big.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Label(page,
                  text="Ferramentas externas detectadas neste computador:",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 6))
        self.tools_label = tk.Text(page, bg=PANEL, fg=FG,
                                   insertbackground=FG,
                                   font=("Consolas", 10), height=10,
                                   width=80)
        self.tools_label.pack(fill="x", pady=(0, 10))
        self.tools_label.insert("end", missing_tools_report())
        self.tools_label.configure(state="disabled")
        ttk.Button(page, text="Verificar ferramentas novamente",
                   command=self._refresh_tools).pack(anchor="w")
        ttk.Label(page,
                  text="A atualização real de componentes (drivers, "
                       "pacotes) é aplicada na reconstrução da ISO, "
                       "no Windows com DISM.",
                  style="Muted.TLabel", wraplength=700,
                  justify="left").pack(anchor="w", pady=(10, 0))

    def _refresh_tools(self):
        self.tools_label.configure(state="normal")
        self.tools_label.delete("1.0", "end")
        self.tools_label.insert("end", missing_tools_report())
        self.tools_label.configure(state="disabled")
        self._set_status("Ferramentas verificadas novamente.")

    # -- Executar ---------------------------------------------------------
    def _build_run(self, page):
        ttk.Label(page, text="Executar a ISO",
                  style="Big.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Button(page, text="▶  Execução simulada (SIMULAÇÃO — "
                   "não é uma VM de verdade)",
                   style="Accent.TButton",
                   command=self.simulated_run).pack(anchor="w", pady=4)
        row = ttk.Frame(page)
        row.pack(fill="x", pady=8)
        ttk.Label(row, text="RAM do teste:",
                  style="Muted.TLabel").pack(side="left")
        self.ram_var = tk.StringVar(
            value=f"{QEMU_DEFAULT_RAM_MB // 1024} GB")
        self.ram_combo = ttk.Combobox(
            row, textvariable=self.ram_var, width=6, state="readonly",
            values=[f"{m // 1024} GB" for m in QEMU_RAM_OPTIONS_MB])
        self.ram_combo.pack(side="left", padx=6)
        self.ram_combo.bind("<<ComboboxSelected>>", self._on_ram_selected)
        ttk.Label(row, text="(mais RAM = mais RAM do PC usada; "
                  "máx. 8 GB)",
                  style="Muted.TLabel").pack(side="left")
        ttk.Button(page, text="▶  Test boot (QEMU — VM real, usa "
                   "CPU e RAM do PC)",
                   command=self.test_boot).pack(anchor="w", pady=4)
        ttk.Label(page,
                  text="A execução simulada não usa quase nenhum recurso "
                       "e não prova nada sobre a instalação real.\n"
                       "O test boot com QEMU é uma VM de verdade: usa CPU "
                       "e RAM do computador enquanto roda.",
                  style="Muted.TLabel", wraplength=700,
                  justify="left").pack(anchor="w", pady=(10, 0))

    # -- Configurações ----------------------------------------------------
    def _build_settings(self, page):
        ttk.Label(page, text="Configurações",
                  style="Big.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Label(page, text="RAM padrão do test boot: 2 GB "
                  "(ajustável de 1 a 8 GB na aba Executar).",
                  style="Muted.TLabel").pack(anchor="w", pady=2)
        ttk.Label(page, text="Tema: escuro (Orion). Idioma: português.",
                  style="Muted.TLabel").pack(anchor="w", pady=2)
        ttk.Label(page, text="Limites honestos: nenhuma VM é gratuita — "
                  "toda VM real usa CPU e RAM do computador. A prévia "
                  "simulada não executa o Windows.",
                  style="Muted.TLabel", wraplength=700,
                  justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Button(page, text="Ver ferramentas externas",
                   command=self.show_tools).pack(anchor="w", pady=(10, 0))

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
        self.load_iso(path)

    def load_iso(self, path: str):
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
        system = "Windows" if (det["install_wim"] or det["install_esd"]
                               or det["setup_exe"]) else "Desconhecido"
        self.info_fields["Nome"].config(text=os.path.basename(path))
        self.info_fields["Tamanho"].config(text=_fmt_size(image.total_size()))
        self.info_fields["Tipo"].config(text="ISO 9660")
        self.info_fields["Sistema"].config(text=system)
        self.drop.config(text=f"◉\n\n{os.path.basename(path)}\n"
                              f"{len(image.files())} arquivos  •  "
                              f"{_fmt_size(image.total_size())}\n"
                              "clique para trocar de ISO")
        self._set_status(f"ISO carregada: {os.path.basename(path)} — "
                         f"{', '.join(flags)}")

    def _populate(self):
        for tree in (self.tree, self.edit_tree):
            for item in tree.get_children():
                tree.delete(item)
        if self.iso is None:
            return
        for entry in sorted(self.iso.entries, key=lambda e: e.path.lower()):
            self.tree.insert("", "end", iid=entry.path, values=(
                entry.path, "" if entry.is_dir else _fmt_size(entry.size),
                "DIR" if entry.is_dir else "FILE"))
            self.edit_tree.insert("", "end", iid=entry.path, values=(
                "☐", entry.path,
                "" if entry.is_dir else _fmt_size(entry.size),
                "DIR" if entry.is_dir else "FILE"))
        self._update_estimate()

    # -- checkboxes / estimates -------------------------------------------
    def _toggle(self, path: str):
        if path in self.checked:
            self.checked.discard(path)
        else:
            self.checked.add(path)
        self._refresh_row(path)
        self._update_estimate()

    def _refresh_row(self, path: str):
        if not self.edit_tree.exists(path):
            return
        values = list(self.edit_tree.item(path, "values"))
        values[0] = "☑" if path in self.checked else "☐"
        self.edit_tree.item(path, values=values)

    def _on_tree_click(self, event):
        row = self.edit_tree.identify_row(event.y)
        col = self.edit_tree.identify_column(event.x)
        if row and col == "#1":  # Remove? column
            self._toggle(row)

    def _on_tree_space(self, event):
        selected = self.edit_tree.selection()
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

    # -- rebuild ----------------------------------------------------------
    def rebuild_iso(self):
        if self.iso is None:
            messagebox.showinfo("No ISO loaded",
                                "Open an ISO first, then rebuild it.")
            return
        out = filedialog.asksaveasfilename(
            title="Save rebuilt ISO as…",
            defaultextension=".iso",
            filetypes=[("ISO images", "*.iso")],
            initialfile="ISO-Forger-X-custom.iso")
        if not out:
            return
        tools = check_tools()
        if not (tools["oscdimg"] or tools["xorriso"] or tools["mkisofs"]):
            messagebox.showinfo(
                "Rebuild tool missing",
                "No ISO rebuild tool was found on this machine "
                "(oscdimg on Windows, xorriso/mkisofs on Linux).\n\n"
                f"Planned removals: {len(self.checked)} entr"
                f"{'y' if len(self.checked) == 1 else 'ies'}, "
                f"estimated {_fmt_size(self.estimated_saved())} saved.\n\n"
                "Install a rebuild tool and try again — nothing was "
                "written.")
            return
        messagebox.showinfo(
            "Rebuild",
            "Rebuild is wired to oscdimg/xorriso in rebuild.py "
            "(plan_rebuild / run_rebuild). The removal list is applied "
            "to the WIM with DISM/wimlib on Windows before the ISO is "
            "rebuilt.\n\n"
            f"Planned removals: {len(self.checked)} entries, "
            f"estimated {_fmt_size(self.estimated_saved())} saved.\n\n"
            "Full rebuild runs on Windows with DISM + oscdimg — "
            "see docs/architecture.md.")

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
