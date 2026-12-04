#!/usr/bin/env python3
"""GVC App Store - instalador visual (apt/Flatpak) e verificador de atualizações do GVC OS."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C
import updater

APP = "gvc-app-store"


def human(value):
    value = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


# (nome exibido, descrição, categoria, fonte, id do pacote)
CATALOG = [
    ("Firefox ESR", "Navegador web", "Internet", "apt", "firefox-esr"),
    ("Chromium", "Navegador web", "Internet", "apt", "chromium"),
    ("Thunderbird", "Cliente de e-mail", "Internet", "apt", "thunderbird"),
    ("Transmission", "Cliente BitTorrent leve", "Internet", "apt", "transmission-gtk"),
    ("LibreOffice Writer", "Editor de texto", "Escritório", "apt", "libreoffice-writer"),
    ("LibreOffice Calc", "Planilhas", "Escritório", "apt", "libreoffice-calc"),
    ("LibreOffice Impress", "Apresentações", "Escritório", "apt", "libreoffice-impress"),
    ("Evince", "Leitor de PDF", "Escritório", "apt", "evince"),
    ("VLC", "Reprodutor multimídia", "Multimídia", "apt", "vlc"),
    ("mpv", "Reprodutor de vídeo minimalista", "Multimídia", "apt", "mpv"),
    ("Audacity", "Editor de áudio", "Multimídia", "apt", "audacity"),
    ("Kdenlive", "Editor de vídeo", "Multimídia", "apt", "kdenlive"),
    ("OBS Studio", "Gravação e transmissão", "Multimídia", "apt", "obs-studio"),
    ("GIMP", "Editor de imagens", "Gráficos", "apt", "gimp"),
    ("Inkscape", "Editor vetorial", "Gráficos", "apt", "inkscape"),
    ("Krita", "Pintura digital", "Gráficos", "apt", "krita"),
    ("Git", "Controle de versão", "Desenvolvimento", "apt", "git"),
    ("Geany", "Editor de código leve", "Desenvolvimento", "apt", "geany"),
    ("Python 3 pip", "Gerenciador de pacotes Python", "Desenvolvimento", "apt", "python3-pip"),
    ("htop", "Monitor de processos no terminal", "Sistema", "apt", "htop"),
    ("GParted", "Particionador de discos", "Sistema", "apt", "gparted"),
    ("p7zip", "Suporte a .7z", "Sistema", "apt", "p7zip-full"),
    ("unrar", "Suporte a .rar", "Sistema", "apt", "unrar-free"),
    ("Compatibilidade de aplicativos", "Abre alguns programas adicionais; a compatibilidade varia por aplicativo.", "Compatibilidade", "apt", "wine"),
    ("UFW", "Firewall simples", "Sistema", "apt", "ufw"),
    ("Spotify", "Música em streaming", "Multimídia", "flatpak", "com.spotify.Client"),
    ("Discord", "Chat de voz e texto", "Internet", "flatpak", "com.discordapp.Discord"),
    ("Telegram", "Mensageiro", "Internet", "flatpak", "org.telegram.desktop"),
    ("Visual Studio Code", "Editor de código", "Desenvolvimento", "flatpak", "com.visualstudio.code"),
    ("Steam", "Plataforma de jogos", "Jogos", "flatpak", "com.valvesoftware.Steam"),
    ("Bitwarden", "Gerenciador de senhas", "Internet", "flatpak", "com.bitwarden.desktop"),
]
UPDATE_URL_DEFAULT = ""


def run_cmd(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""


class Store:
    def __init__(self):
        self.root = T.setup("GVC App Store", 960, 660, (760, 480))
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {
            "update_url": UPDATE_URL_DEFAULT,
            "check_automatically": True,
            "download_automatically": False,
            "install_automatically": False,
            "notify": True,
        })
        for key, value in (("check_automatically", True), ("download_automatically", False),
                           ("install_automatically", False), ("notify", True)):
            self.cfg.setdefault(key, value)
        self.installed = set()
        self.package_info_cache = {}
        self.icon_cache = {}
        self.selected_index = None
        self.busy = False
        self.pending = []
        self._build()
        self.fill()
        self.refresh_installed()
        self.root.after(3500, self.auto_check_if_configured)
        self.root.after(6 * 60 * 60 * 1000, self.periodic_check)

    def _build(self):
        r = self.root
        T.header(r, "App Store", "Instale e atualize aplicativos").pack(anchor="w", padx=20, pady=(16, 8))
        external = ttk.Frame(r)
        external.pack(fill="x", padx=16, pady=(0, 8))
        T.Button(external, "Instalar aplicativo", self.open_package_installer, "primary").pack(side="left")
        ttk.Label(
            external,
            text="Pacotes, arquivos de instalação e aplicativos adicionais.",
            style="Muted.TLabel",
        ).pack(side="left", padx=12)
        nb = ttk.Notebook(r)
        self.notebook = nb
        nb.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        store = ttk.Frame(nb)
        installed = ttk.Frame(nb)
        upd = ttk.Frame(nb)
        nb.add(store, text="  Aplicativos  ")
        nb.add(installed, text="  Instalados  ")
        nb.add(upd, text="  Atualizações do GVC OS  ")

        bar = ttk.Frame(store)
        bar.pack(fill="x", padx=6, pady=8)
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.fill())
        e = ttk.Entry(bar, textvariable=self.q, width=30)
        e.pack(side="left")
        self.cat = ttk.Combobox(bar, state="readonly", width=18,
                                values=["Todas"] + sorted({c[2] for c in CATALOG}))
        self.cat.set("Todas")
        self.cat.bind("<<ComboboxSelected>>", lambda e: self.fill())
        self.cat.pack(side="left", padx=8)
        T.Button(bar, "Atualizar lista", self.refresh_installed).pack(side="right")

        cols = ("desc", "cat", "src", "state")
        self.tree = ttk.Treeview(store, columns=cols, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Aplicativo")
        self.tree.column("#0", width=190)
        for c, t, w in zip(cols, ("Descrição", "Categoria", "Origem", "Estado"), (290, 130, 80, 110)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True, padx=6)
        self.tree.bind("<<TreeviewSelect>>", self.show_details)
        self.tree.tag_configure("inst", foreground=C["ok"])
        self.tree.pack_forget()

        catalog_body = ttk.Frame(store)
        catalog_body.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        catalog_panel = ttk.Frame(catalog_body)
        catalog_panel.pack(side="left", fill="both", expand=True)
        self.catalog_canvas = tk.Canvas(catalog_panel, bg=C["bg"], highlightthickness=0, bd=0)
        self.catalog_scroll = ttk.Scrollbar(catalog_panel, orient="vertical", command=self.catalog_canvas.yview)
        self.catalog_canvas.configure(yscrollcommand=self.catalog_scroll.set)
        self.catalog_scroll.pack(side="right", fill="y")
        self.catalog_canvas.pack(side="left", fill="both", expand=True)
        self.card_grid = ttk.Frame(self.catalog_canvas)
        self.catalog_window = self.catalog_canvas.create_window((0, 0), window=self.card_grid, anchor="nw")
        self.card_grid.bind("<Configure>", lambda _e: self.catalog_canvas.configure(
            scrollregion=self.catalog_canvas.bbox("all")))
        self.catalog_canvas.bind("<Configure>", lambda event: self.catalog_canvas.itemconfigure(
            self.catalog_window, width=event.width))
        self.catalog_canvas.bind_all("<MouseWheel>", self.on_catalog_scroll)
        self.catalog_canvas.bind_all("<Button-4>", lambda _event: self.scroll_catalog(-1))
        self.catalog_canvas.bind_all("<Button-5>", lambda _event: self.scroll_catalog(1))

        self.details = ttk.Frame(catalog_body, style="Card.TFrame", padding=14, width=285)
        self.details.pack(side="right", fill="y", padx=(10, 0))
        self.details.pack_propagate(False)
        self.details_icon = tk.Label(self.details, text="✦", font=("Inter", 28, "bold"),
                                     bg=C["surface"], fg=C["accent"], width=3, height=2)
        self.details_icon.pack(anchor="w")
        self.details_name = ttk.Label(self.details, text="Escolha um aplicativo", style="H.TLabel",
                                      wraplength=250)
        self.details_name.pack(anchor="w", pady=(8, 4))
        self.details_stars = ttk.Label(self.details, text="☆☆☆☆☆  Sem avaliações", style="Muted.TLabel")
        self.details_stars.pack(anchor="w", pady=(0, 8))
        self.details_text = ttk.Label(self.details, text="Descrição, categoria, origem e estado aparecem aqui.",
                                      style="Muted.TLabel", justify="left", wraplength=255)
        self.details_text.pack(anchor="w", pady=(0, 12))
        self.detail_actions = ttk.Frame(self.details, style="Card.TFrame")
        self.detail_actions.pack(anchor="w", fill="x")
        self.prog = ttk.Progressbar(self.details, mode="indeterminate", length=210)
        self.prog.pack(side="bottom", fill="x", pady=(12, 0))

        self.log = tk.Text(store, height=3, bg=C["input"], fg=C["muted"], relief="flat", font=T.MONO,
                           highlightthickness=1, highlightbackground=C["border"])
        self.log.pack(fill="x", padx=6, pady=(0, 6))

        installed_bar = ttk.Frame(installed)
        installed_bar.pack(fill="x", padx=6, pady=8)
        ttk.Label(installed_bar, text="Aplicativos do catálogo encontrados neste computador.",
                  style="Muted.TLabel").pack(side="left")
        T.Button(installed_bar, "Atualizar lista", self.refresh_installed).pack(side="right")
        self.installed_tree = ttk.Treeview(installed, columns=("name", "category", "source", "state"),
                                           show="headings", selectmode="browse")
        for column, label, width in (("name", "Aplicativo", 250), ("category", "Categoria", 180),
                                     ("source", "Origem", 110), ("state", "Estado", 130)):
            self.installed_tree.heading(column, text=label)
            self.installed_tree.column(column, width=width)
        self.installed_tree.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        T.Button(installed, "Remover selecionado", lambda: self.act("remove", installed=True),
                 "danger").pack(anchor="w", padx=6, pady=(0, 8))

        # --- atualizações ---
        self.upd_lbl = ttk.Label(upd, text="", font=T.FONT_B)
        self.upd_lbl.pack(anchor="w", padx=16, pady=(18, 4))
        self.upd_info = ttk.Label(upd, text="", style="Muted.TLabel", justify="left")
        self.upd_info.pack(anchor="w", padx=16)
        ttk.Label(upd, text="URL do manifesto de atualização (JSON com {\"version\": ...}):",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(18, 2))
        self.url = ttk.Entry(upd)
        self.url.insert(0, self.cfg.get("update_url", ""))
        self.url.pack(fill="x", padx=16)
        row = ttk.Frame(upd)
        row.pack(anchor="w", padx=16, pady=12)
        T.Button(row, "Verificar atualização", self.check_update, "primary").pack(side="left")
        T.Button(row, "Atualizar pacotes do sistema", self.apt_upgrade).pack(side="left", padx=8)
        self.update_prog = ttk.Progressbar(upd, mode="indeterminate")
        self.update_prog.pack(fill="x", padx=16, pady=(0, 6))
        self.update_progress_label = ttk.Label(upd, text="", style="Muted.TLabel")
        self.update_progress_label.pack(anchor="w", padx=16, pady=(0, 8))
        prefs = ttk.LabelFrame(upd, text="Preferências", padding=10)
        prefs.pack(fill="x", padx=16, pady=(0, 10))
        self.auto_check = tk.BooleanVar(value=self.cfg["check_automatically"])
        self.auto_download = tk.BooleanVar(value=self.cfg["download_automatically"])
        self.auto_install = tk.BooleanVar(value=self.cfg["install_automatically"])
        self.auto_notify = tk.BooleanVar(value=self.cfg["notify"])
        for label, variable in (
            ("Verificar atualizações automaticamente quando houver conexão", self.auto_check),
            ("Baixar automaticamente atualizações assinadas", self.auto_download),
            ("Instalar automaticamente pacotes assinados autorizados", self.auto_install),
            ("Mostrar notificações de atualização", self.auto_notify),
        ):
            ttk.Checkbutton(prefs, text=label, variable=variable,
                            command=self.save_update_preferences).pack(anchor="w", pady=2)
        ttk.Label(upd, text="O atualizador só aceita HTTPS, assinatura Ed25519 e hash SHA-256. "
                  "A publicação e a chave oficial ainda precisam ser conectadas.",
                  style="Muted.TLabel", wraplength=760).pack(anchor="w", padx=16, pady=(0, 12))
        self.local_version()

    def open_package_installer(self):
        try:
            subprocess.Popen(["gvc-package-install"], start_new_session=True)
        except OSError as exc:
            self.say(f"Não foi possível abrir o instalador: {exc}\n")

    # ---------- catálogo ----------
    def refresh_installed(self):
        def work():
            inst = set()
            if shutil.which("dpkg-query"):
                for l in run_cmd(["dpkg-query", "-W", "-f=${Package} ${Status}\n"]).splitlines():
                    p = l.split()
                    if len(p) >= 4 and p[-1] == "installed":
                        inst.add(p[0])
            if shutil.which("flatpak"):
                inst |= set(run_cmd(["flatpak", "list", "--app", "--columns=application"]).split())
            self.installed = inst
            self.icon_cache.clear()
            self.root.after(0, self.fill)
        threading.Thread(target=work, daemon=True).start()

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        for child in self.card_grid.winfo_children():
            child.destroy()
        q, cat = self.q.get().lower(), self.cat.get()
        visible = []
        for col in range(2):
            self.card_grid.columnconfigure(col, weight=1, uniform="catalog")
        for i, (n, d, c, s, p) in enumerate(CATALOG):
            if (cat != "Todas" and c != cat) or (q and q not in (n + d + c).lower()):
                continue
            ok = p in self.installed
            icon = self.package_icon(n, p)
            self.tree.insert("", "end", iid=str(i), text=n, image=icon,
                             values=(d, c, "Flatpak" if s == "flatpak" else "Pacote Linux", "✓ Instalado" if ok else "Disponível"),
                             tags=("inst",) if ok else ())
            visible.append(i)
            self.add_catalog_card(i, n, d, c, s, p, icon, row=(len(visible) - 1) // 2,
                                  column=(len(visible) - 1) % 2)
        if not visible:
            ttk.Label(self.card_grid, text="Nenhum aplicativo corresponde à busca.",
                      style="Muted.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=20)
        if hasattr(self, "installed_tree"):
            self.installed_tree.delete(*self.installed_tree.get_children())
            for i, (name, _description, category, source, package) in enumerate(CATALOG):
                if package in self.installed:
                    self.installed_tree.insert("", "end", iid=str(i),
                                               values=(name, category, "Flatpak" if source == "flatpak" else "Pacote Linux", "Instalado"))
        if self.selected_index not in visible:
            self.selected_index = visible[0] if visible else None
        if self.selected_index is not None:
            self.tree.selection_set(str(self.selected_index))
        self.show_details()

    def category_mark(self, category, name=None):
        app_marks = {
            "Firefox ESR": ("◉", "#ef7438"), "Chromium": ("◉", "#4285f4"), "Thunderbird": ("✉", "#4f83e4"),
            "Transmission": ("⇩", "#e27439"), "LibreOffice Writer": ("W", "#2674bd"),
            "LibreOffice Calc": ("Σ", "#2d9953"), "LibreOffice Impress": ("P", "#d45a43"),
            "Evince": ("▣", "#d04e5c"), "VLC": ("▶", "#e07e27"), "mpv": ("▶", "#637ed4"),
            "Audacity": ("≋", "#3285bd"), "Kdenlive": ("K", "#7957c9"), "OBS Studio": ("◉", "#273345"),
            "GIMP": ("G", "#9d7443"), "Inkscape": ("✦", "#6d70bb"), "Krita": ("K", "#b95090"),
            "Git": ("◆", "#de573f"), "Geany": (">_", "#447dbb"), "Python 3 pip": ("Py", "#397ab5"),
            "htop": ("▮", "#3caa76"), "GParted": ("▦", "#458bb4"), "UFW": ("⛨", "#478d75"),
            "Spotify": ("◉", "#25a36b"), "Discord": ("◌", "#5865d9"), "Telegram": ("➤", "#3486be"),
            "Visual Studio Code": ("<>" , "#348acb"), "Steam": ("S", "#334d72"), "Bitwarden": ("▣", "#4c68c9"),
        }
        if name in app_marks:
            return app_marks[name]
        marks = {"Internet": ("◎", "#3478d4"), "Escritório": ("▤", "#5a7bd8"),
                 "Multimídia": ("♫", "#b14fd0"), "Gráficos": ("✎", "#dc6a83"),
                 "Desenvolvimento": ("⌘", "#4e9b83"), "Sistema": ("⚙", "#4e85aa"),
                 "Jogos": ("✦", "#d08036"), "Compatibilidade": ("◇", "#7a70ba")}
        return marks.get(category, ("✦", C["accent"]))

    def add_catalog_card(self, index, name, description, category, source, package, image, row, column):
        card = ttk.Frame(self.card_grid, style="Card.TFrame", padding=10)
        card.grid(row=row, column=column, sticky="nsew", padx=5, pady=5)
        card.columnconfigure(1, weight=1)
        mark, color = self.category_mark(category, name)
        if image:
            icon = tk.Label(card, image=image, bg=C["surface"], width=54, height=54)
        else:
            icon = tk.Canvas(card, width=54, height=54, bg=C["surface"], highlightthickness=0)
            T.rounded_rect(icon, 2, 2, 52, 52, 13, fill=color, outline=color)
            icon.create_text(27, 27, text=mark, fill="#ffffff", font=("Inter", 23, "bold"))
        icon.grid(row=0, column=0, rowspan=3, sticky="nw", padx=(0, 10))
        title = ttk.Label(card, text=name, style="Card.TLabel", font=T.FONT_B, wraplength=190)
        title.grid(row=0, column=1, sticky="w")
        ttk.Label(card, text=description, style="Muted.TLabel", wraplength=195).grid(
            row=1, column=1, sticky="w", pady=(3, 2))
        state = "✓ Instalado" if package in self.installed else "Disponível"
        ttk.Label(card, text=f"{category}  ·  {state}", style="Muted.TLabel").grid(
            row=2, column=1, sticky="w")
        ttk.Label(card, text="☆☆☆☆☆  Sem avaliações", style="Muted.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(8, 4))
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.grid(row=4, column=0, columnspan=2, sticky="w")
        if package in self.installed:
            T.Button(actions, "Abrir", lambda i=index: self.open_selected(i), "primary", width=76).pack(side="left")
            T.Button(actions, "Remover", lambda i=index: self.act_for_index(i, "remove"), "danger", width=82).pack(side="left", padx=(6, 0))
        else:
            T.Button(actions, "Instalar", lambda i=index: self.act_for_index(i, "install"), "primary", width=92).pack(side="left")
        for widget in (card, icon, title):
            widget.bind("<Button-1>", lambda _event, i=index: self.select_app(i), add="+")

    def on_catalog_scroll(self, event):
        self.scroll_catalog(int(-event.delta / 120))

    def scroll_catalog(self, amount):
        if self.catalog_canvas.winfo_ismapped() and self.notebook.index(self.notebook.select()) == 0:
            self.catalog_canvas.yview_scroll(amount, "units")

    def select_app(self, index):
        self.selected_index = index
        if self.tree.exists(str(index)):
            self.tree.selection_set(str(index))
            self.tree.focus(str(index))
        self.show_details()

    def act_for_index(self, index, action):
        self.select_app(index)
        self.act(action)

    def open_selected(self, index=None):
        if index is not None:
            self.select_app(index)
        if self.selected_index is None:
            return
        _name, _description, _category, _source, package = CATALOG[self.selected_index]
        if package not in self.installed:
            self.say("Instale o aplicativo antes de abri-lo.\n")
            return
        roots = ("/usr/share/applications", "/var/lib/flatpak/exports/share/applications",
                 os.path.expanduser("~/.local/share/applications"),
                 os.path.expanduser("~/.local/share/flatpak/exports/share/applications"))
        desktop = None
        for root in roots:
            try:
                matches = [os.path.join(root, entry) for entry in os.listdir(root)
                           if entry.endswith(".desktop") and package.casefold() in entry.casefold()]
            except OSError:
                matches = []
            if matches:
                desktop = matches[0]
                break
        try:
            if desktop:
                subprocess.Popen(["gio", "launch", desktop], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            elif shutil.which(package):
                subprocess.Popen([package], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
            else:
                self.say("Não encontrei um atalho de janela para abrir este pacote.\n")
        except OSError as exc:
            self.say(f"Não foi possível abrir: {exc}\n")

    def package_icon(self, name, package):
        if package in self.icon_cache:
            return self.icon_cache[package]
        if package not in self.installed:
            self.icon_cache[package] = ""
            return ""
        icon_name = ""
        for root in ("/usr/share/applications", "/var/lib/flatpak/exports/share/applications",
                     os.path.expanduser("~/.local/share/applications"),
                     os.path.expanduser("~/.local/share/flatpak/exports/share/applications")):
            if not os.path.isdir(root):
                continue
            candidates = [os.path.join(root, f) for f in os.listdir(root) if f.endswith(".desktop")]
            for desktop in candidates:
                if package.casefold() not in os.path.basename(desktop).casefold() and package.casefold() not in desktop.casefold():
                    continue
                try:
                    for line in open(desktop, encoding="utf-8", errors="replace"):
                        if line.startswith("Icon="):
                            icon_name = line.split("=", 1)[1].strip()
                            break
                except OSError:
                    pass
                if icon_name:
                    break
            if icon_name:
                break
        if not icon_name:
            self.icon_cache[package] = ""
            return ""
        candidates = []
        if os.path.isabs(icon_name):
            candidates.append(icon_name)
        else:
            candidates.extend(os.path.join(base, icon_name + suffix) for base in
                              ("/usr/share/pixmaps", "/usr/share/icons/hicolor/64x64/apps",
                               "/usr/share/icons/hicolor/48x48/apps", "/usr/share/icons/Adwaita/48x48/apps")
                              for suffix in (".png", ".gif"))
        for path in candidates:
            if os.path.isfile(path):
                try:
                    image = tk.PhotoImage(file=path)
                    factor = max(1, max(image.width(), image.height()) // 32)
                    if factor > 1:
                        image = image.subsample(factor, factor)
                    self.icon_cache[package] = image
                    return image
                except tk.TclError:
                    continue
        self.icon_cache[package] = ""
        return ""

    def show_details(self, *_):
        selection = self.tree.selection() if hasattr(self, "tree") else ()
        index = int(selection[0]) if selection else self.selected_index
        if index is None:
            if hasattr(self, "details_name"):
                self.details_name.config(text="Nenhum aplicativo encontrado")
                self.details_text.config(text="Ajuste a busca ou escolha outra categoria.")
                self.details_stars.config(text="☆☆☆☆☆  Sem avaliações")
                for child in self.detail_actions.winfo_children():
                    child.destroy()
            return
        self.selected_index = index
        name, description, category, source, package = CATALOG[index]
        installed = package in self.installed
        size = self.package_size(package, source)
        compatibility = "Compatibilidade parcial; alguns programas podem não funcionar." if package == "wine" else "Pacote do catálogo; requisitos e permissões dependem da origem."
        state = "Instalado" if installed else "Disponível para instalar"
        self.details_name.config(text=name)
        self.details_stars.config(text="☆☆☆☆☆  Sem avaliações")
        mark, color = self.category_mark(category, name)
        icon = self.package_icon(name, package)
        if icon:
            self.details_icon.configure(image=icon, text="", fg=color)
            self.detail_icon_ref = icon
        else:
            self.details_icon.configure(image="", text=mark, fg=color)
            self.detail_icon_ref = None
        self.details_text.config(
            text=f"{description}\n\nCategoria: {category}\nOrigem: {'Flatpak' if source == 'flatpak' else 'Pacote Linux'}"
                 f"\nEstado: {state}\n\n{size}\n\n{compatibility}"
        )
        for child in self.detail_actions.winfo_children():
            child.destroy()
        if installed:
            T.Button(self.detail_actions, "Abrir", lambda i=index: self.open_selected(i), "primary", width=82).pack(side="left")
            T.Button(self.detail_actions, "Remover", lambda i=index: self.act_for_index(i, "remove"), "danger", width=88).pack(side="left", padx=(7, 0))
        else:
            T.Button(self.detail_actions, "Instalar", lambda i=index: self.act_for_index(i, "install"), "primary", width=96).pack(side="left")

    def package_size(self, package, source):
        if package in self.package_info_cache:
            return self.package_info_cache[package]
        result_text = "Tamanho do download: não informado pela fonte."
        if source == "apt" and shutil.which("apt-cache"):
            try:
                result = subprocess.run(["apt-cache", "show", package], capture_output=True, text=True, timeout=3)
                for paragraph in result.stdout.split("\n\n"):
                    fields = dict(line.split(": ", 1) for line in paragraph.splitlines() if ": " in line)
                    size = int(fields.get("Size", "0"))
                    if size:
                        result_text = f"Download: {size / (1024 * 1024):.1f} MB · Instalado: {int(fields.get('Installed-Size', '0')) / 1024:.1f} MB"
                        break
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
        self.package_info_cache[package] = result_text
        return result_text

    def say(self, s):
        self.log.insert("end", s)
        self.log.see("end")

    def act(self, what, installed=False):
        tree = self.installed_tree if installed else self.tree
        sel = tree.selection()
        if not sel:
            return
        n, d, c, src, pkg = CATALOG[int(sel[0])]
        if src == "apt":
            if not shutil.which("apt-get"):
                return self.say("apt-get não encontrado.\n")
            base = ["apt-get", "-y", what, pkg]
            cmd = ["pkexec"] + base if shutil.which("pkexec") else ["sudo"] + base
        else:
            if not shutil.which("flatpak"):
                return self.say("Flatpak não instalado. Instale com: sudo apt install flatpak\n")
            cmd = ["flatpak", what, "-y"] + (["flathub", pkg] if what == "install" else [pkg])
            remotes = run_cmd(["flatpak", "remotes", "--columns=name"]).split()
            if what == "install" and "flathub" not in remotes:
                remote = ["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                          "https://dl.flathub.org/repo/flathub.flatpakrepo"]
                label = f"{'Instalando' if what == 'install' else 'Removendo'} {n}..."
                return self.enqueue_job(remote, "Preparando a fonte segura de aplicativos…",
                                        after=lambda status: self.enqueue_job(cmd, label) if status == 0 else None)
        self.enqueue_job(cmd, f"{'Instalando' if what == 'install' else 'Removendo'} {n}...")

    def enqueue_job(self, cmd, label, after=None):
        if self.busy:
            self.pending.append((cmd, label, after))
            self.say(f"\nNa fila: {label}\n")
            return
        self.run_bg(cmd, label, after)

    def run_bg(self, cmd, label, after=None):
        self.busy = True
        self.prog.start(12)
        self.say(f"\n{label}\n")

        def work():
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                output = []
                for line in p.stdout:
                    if line.strip():
                        output.append(line.rstrip())
                        output = output[-30:]
                p.wait()
                status = p.returncode
                message = "Concluído.\n" if status == 0 else "A operação falhou. Confira a conexão, a origem do pacote e as permissões.\n" + "\n".join(output) + "\n"
                self.root.after(0, self.say, message)
            except Exception as ex:
                status = 1
                self.root.after(0, self.say, f"Não foi possível concluir: {ex}\n")
            self.root.after(0, self.done, after, status)
        threading.Thread(target=work, daemon=True).start()

    def done(self, after, status):
        self.busy = False
        self.prog.stop()
        self.refresh_installed()
        if after:
            after(status)
        if not self.busy and self.pending:
            cmd, label, next_after = self.pending.pop(0)
            self.root.after(0, self.run_bg, cmd, label, next_after)

    # ---------- atualizações do SO ----------
    def local_version(self):
        self.local = updater.installed_version()
        self.upd_lbl.config(text=f"GVC OS versão instalada: {self.local}")

    def save_update_preferences(self):
        self.cfg.update(
            check_automatically=self.auto_check.get(),
            download_automatically=self.auto_download.get(),
            install_automatically=self.auto_install.get(),
            notify=self.auto_notify.get(),
            update_url=self.url.get().strip(),
        )
        T.save_json(self.cfg_path, self.cfg)

    def auto_check_if_configured(self):
        if self.cfg.get("check_automatically") and self.cfg.get("update_url"):
            self.check_update(silent=True)

    def periodic_check(self):
        if self.auto_check.get() and self.url.get().strip():
            self.check_update(silent=True)
        self.root.after(6 * 60 * 60 * 1000, self.periodic_check)

    def check_update(self, *_args, silent=False):
        url = self.url.get().strip()
        self.cfg["update_url"] = url
        T.save_json(self.cfg_path, self.cfg)
        if not url:
            self.upd_info.config(text="A origem segura da publicação será conectada na etapa externa.")
            return
        self.upd_info.config(text="Verificando a assinatura e a versão…")
        auto_download = self.auto_download.get()
        notifications = self.auto_notify.get()

        def work():
            try:
                d = updater.fetch_manifest(url)
                version = str(d["version"])
                new = updater.version_key(version) > updater.version_key(self.local)
                artifact = d.get("artifact") or {}
                size = artifact.get("size")
                size_text = f"Tamanho: {int(size) / (1024 * 1024):.1f} MB" if isinstance(size, int) else "Tamanho: não informado pela publicação."
                if new:
                    msg = f"Nova versão assinada disponível: {version}\n{d.get('notes', '')}\n{size_text}"
                    if notifications:
                        updater.notify("Atualização do GVC OS", f"A versão {version} está disponível.")
                    if auto_download:
                        self.root.after(0, self.download_update, d)
                else:
                    msg = f"GVC OS está atualizado. Última versão assinada: {version}."
            except Exception as ex:
                msg = f"Falha ao verificar: {ex}"
            self.root.after(0, self.upd_info.config, "text", msg)
        threading.Thread(target=work, daemon=True).start()

    def download_update(self, manifest):
        if self.busy:
            return
        self.busy = True
        self.update_prog.config(mode="indeterminate")
        self.update_prog.start(12)
        self.update_started = time.monotonic()
        self.upd_info.config(text=f"Baixando a versão {manifest.get('version', '')}…")
        auto_install = self.auto_install.get()
        notifications = self.auto_notify.get()

        def work():
            try:
                def progress(done, total):
                    self.root.after(0, self.update_download_progress, done, total)
                path = updater.download_artifact(manifest, progress)
                artifact = manifest.get("artifact") or {}
                if auto_install and artifact.get("type") == "deb" and manifest.get("allow_auto_install") is True:
                    result = updater.install_deb(path)
                    if result.returncode != 0:
                        raise RuntimeError((result.stderr or result.stdout).strip() or "A instalação não foi concluída.")
                    msg = f"Versão {manifest['version']} instalada. Reinicie apenas se o sistema solicitar."
                    if notifications:
                        updater.notify("GVC OS atualizado", f"A versão {manifest['version']} foi instalada.")
                elif auto_install:
                    msg = f"Pacote verificado e baixado para {path}. A publicação não autorizou a instalação automática."
                else:
                    msg = f"Pacote verificado e baixado para {path}."
            except Exception as exc:
                msg = f"Não foi possível concluir a atualização: {exc}"
            self.root.after(0, self.finish_update, msg)
        threading.Thread(target=work, daemon=True).start()

    def update_download_progress(self, done, total):
        self.update_prog.stop()
        speed = done / max(time.monotonic() - self.update_started, 0.1)
        if total:
            self.update_prog.config(mode="determinate", maximum=total, value=done)
            percent = min(100, int(done / total * 100))
            self.update_progress_label.config(text=f"{percent}% · {human(done)} de {human(total)} · {human(speed)}/s")
        else:
            self.update_prog.config(mode="indeterminate")
            self.update_prog.start(12)
            self.update_progress_label.config(text=f"Baixado: {human(done)} · {human(speed)}/s")

    def finish_update(self, message):
        self.update_prog.stop()
        self.update_prog.config(mode="indeterminate")
        self.busy = False
        self.upd_info.config(text=message)
        self.say(message + "\n")
        self.local_version()

    def apt_upgrade(self):
        if self.busy:
            return
        sh = "apt-get update && apt-get -y upgrade"
        cmd = (["pkexec"] if shutil.which("pkexec") else ["sudo"]) + ["sh", "-c", sh]
        self.run_bg(cmd, "Atualizando pacotes (seus arquivos em /home não são tocados)...")


def update_monitor():
    """Verifica periodicamente sem abrir janela nem bloquear a inicialização da sessão."""
    defaults = {"check_automatically": True, "download_automatically": False,
                "install_automatically": False, "notify": True, "update_url": ""}
    log_path = os.path.expanduser("~/.cache/gvc-update-check.log")
    while True:
        cfg = T.load_json(str(updater.CONFIG_FILE), defaults)
        for key, value in defaults.items():
            cfg.setdefault(key, value)
        # Sem URL ou com a checagem desativada, não acorde o processo a cada
        # poucos minutos. Quando configurada, falhas têm uma nova tentativa curta.
        delay = 6 * 60 * 60
        if cfg.get("check_automatically") and cfg.get("update_url"):
            try:
                manifest = updater.fetch_manifest(cfg["update_url"])
                version = str(manifest["version"])
                if updater.version_key(version) > updater.version_key(updater.installed_version()):
                    if cfg.get("notify") and cfg.get("notified_version") != version:
                        updater.notify("Atualização do GVC OS", f"A versão {version} está disponível.")
                        cfg["notified_version"] = version
                    if cfg.get("download_automatically") and cfg.get("downloaded_version") != version:
                        path = updater.download_artifact(manifest)
                        cfg["downloaded_version"] = version
                        if (cfg.get("install_automatically") and manifest.get("allow_auto_install") is True
                                and (manifest.get("artifact") or {}).get("type") == "deb"):
                            result = updater.install_deb(path)
                            if result.returncode != 0:
                                raise RuntimeError((result.stderr or result.stdout).strip() or "A instalação automática falhou.")
                            cfg["installed_version"] = version
                            if cfg.get("notify"):
                                updater.notify("GVC OS atualizado", f"A versão {version} foi instalada.")
                T.save_json(str(updater.CONFIG_FILE), cfg)
                delay = 6 * 60 * 60
            except Exception as exc:
                delay = 15 * 60
                os.makedirs(os.path.dirname(log_path), exist_ok=True)
                try:
                    with open(log_path, "a", encoding="utf-8") as log:
                        log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {exc}\n")
                except OSError:
                    pass
        time.sleep(delay)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--updates-only":
        update_monitor()
    else:
        Store().root.mainloop()
