#!/usr/bin/env python3
"""GVC App Store - instalador visual (apt/Flatpak) e verificador de atualizações do GVC OS."""
import json
import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-app-store"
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
    ("UFW", "Firewall simples", "Sistema", "apt", "ufw"),
    ("Spotify", "Música em streaming", "Multimídia", "flatpak", "com.spotify.Client"),
    ("Discord", "Chat de voz e texto", "Internet", "flatpak", "com.discordapp.Discord"),
    ("Telegram", "Mensageiro", "Internet", "flatpak", "org.telegram.desktop"),
    ("Visual Studio Code", "Editor de código", "Desenvolvimento", "flatpak", "com.visualstudio.code"),
    ("Steam", "Plataforma de jogos", "Jogos", "flatpak", "com.valvesoftware.Steam"),
    ("Bitwarden", "Gerenciador de senhas", "Internet", "flatpak", "com.bitwarden.desktop"),
]
VERSION_FILES = ["/opt/gvc/version.json", "/usr/share/gvc/version.json",
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "version.json")]
UPDATE_URL_DEFAULT = ""  # ex.: https://seu-servidor/gvc-os/latest.json  ({"version": "1.2.0", "notes": "..."})


def run_cmd(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""


class Store:
    def __init__(self):
        self.root = T.setup("GVC App Store", 960, 660, (760, 480))
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"update_url": UPDATE_URL_DEFAULT})
        self.installed = set()
        self.busy = False
        self._build()
        self.refresh_installed()

    def _build(self):
        r = self.root
        T.header(r, "App Store", "Instale e atualize aplicativos").pack(anchor="w", padx=20, pady=(16, 8))
        external = ttk.Frame(r)
        external.pack(fill="x", padx=16, pady=(0, 8))
        T.Button(external, "Instalar um aplicativo baixado", self.open_package_installer, "primary").pack(side="left")
        ttk.Label(
            external,
            text="Chrome já vem instalado; use-o para baixar .deb, Flatpak, Snap, RPM ou AppImage.",
            style="Muted.TLabel",
        ).pack(side="left", padx=12)
        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        store = ttk.Frame(nb)
        upd = ttk.Frame(nb)
        nb.add(store, text="  Aplicativos  ")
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

        cols = ("name", "desc", "cat", "src", "state")
        self.tree = ttk.Treeview(store, columns=cols, show="headings", selectmode="browse")
        for c, t, w in zip(cols, ("Aplicativo", "Descrição", "Categoria", "Fonte", "Estado"), (190, 290, 130, 80, 110)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True, padx=6)
        self.tree.tag_configure("inst", foreground=C["ok"])
        ab = ttk.Frame(store)
        ab.pack(fill="x", padx=6, pady=8)
        T.Button(ab, "Instalar", lambda: self.act("install"), "primary").pack(side="left")
        T.Button(ab, "Remover", lambda: self.act("remove"), "danger").pack(side="left", padx=8)
        self.prog = ttk.Progressbar(ab, mode="indeterminate", length=160)
        self.prog.pack(side="right")

        self.log = tk.Text(store, height=7, bg=C["input"], fg=C["muted"], relief="flat", font=T.MONO,
                           highlightthickness=1, highlightbackground=C["border"])
        self.log.pack(fill="x", padx=6, pady=(0, 6))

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
        ttk.Label(upd, text="As atualizações do GVC OS preservam /home: apenas /opt/gvc e pacotes são alterados.",
                  style="Muted.TLabel", wraplength=700).pack(anchor="w", padx=16)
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
            self.root.after(0, self.fill)
        threading.Thread(target=work, daemon=True).start()

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        q, cat = self.q.get().lower(), self.cat.get()
        for i, (n, d, c, s, p) in enumerate(CATALOG):
            if (cat != "Todas" and c != cat) or (q and q not in (n + d + c).lower()):
                continue
            ok = p in self.installed
            self.tree.insert("", "end", iid=str(i), values=(n, d, c, s, "✓ Instalado" if ok else "—"),
                             tags=("inst",) if ok else ())

    def say(self, s):
        self.log.insert("end", s)
        self.log.see("end")

    def act(self, what):
        sel = self.tree.selection()
        if not sel or self.busy:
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
        self.run_bg(cmd, f"{'Instalando' if what == 'install' else 'Removendo'} {n}...")

    def run_bg(self, cmd, label, after=None):
        self.busy = True
        self.prog.start(12)
        self.say(f"\n$ {' '.join(cmd)}\n{label}\n")

        def work():
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in p.stdout:
                    self.root.after(0, self.say, line)
                p.wait()
                self.root.after(0, self.say, f"Concluído (código {p.returncode}).\n")
            except Exception as ex:
                self.root.after(0, self.say, f"Erro: {ex}\n")
            self.root.after(0, self.done, after)
        threading.Thread(target=work, daemon=True).start()

    def done(self, after):
        self.busy = False
        self.prog.stop()
        self.refresh_installed()
        if after:
            after()

    # ---------- atualizações do SO ----------
    def local_version(self):
        self.local = "desconhecida"
        for f in VERSION_FILES:
            d = T.load_json(f, None)
            if d and "version" in d:
                self.local = d["version"]
                break
        self.upd_lbl.config(text=f"GVC OS versão instalada: {self.local}")

    def check_update(self):
        url = self.url.get().strip()
        self.cfg["update_url"] = url
        T.save_json(self.cfg_path, self.cfg)
        if not url:
            self.upd_info.config(text="Informe a URL do manifesto para verificar.")
            return
        self.upd_info.config(text="Verificando...")

        def work():
            try:
                with urllib.request.urlopen(url, timeout=10) as r:
                    d = json.load(r)
                v = str(d.get("version", "?"))
                new = tuple(int(x) for x in v.split(".")) > tuple(int(x) for x in self.local.split(".")) \
                    if self.local[0].isdigit() and v[0].isdigit() else v != self.local
                msg = (f"Nova versão disponível: {v}\n{d.get('notes', '')}\nDownload: {d.get('url', '-')}"
                       if new else f"Você está atualizado (última: {v}).")
            except Exception as ex:
                msg = f"Falha ao verificar: {ex}"
            self.root.after(0, lambda: self.upd_info.config(text=msg))
        threading.Thread(target=work, daemon=True).start()

    def apt_upgrade(self):
        if self.busy:
            return
        sh = "apt-get update && apt-get -y upgrade"
        cmd = (["pkexec"] if shutil.which("pkexec") else ["sudo"]) + ["sh", "-c", sh]
        self.run_bg(cmd, "Atualizando pacotes (seus arquivos em /home não são tocados)...")


if __name__ == "__main__":
    Store().root.mainloop()
