#!/usr/bin/env python3
"""GVC Cleaner - limpeza de cache, temporários e lixeira + análise de espaço em disco."""
import os
import shutil
import sys
import threading
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-cleaner"
HOME = os.path.expanduser("~")
UID = os.getuid()

CATEGORIES = [
    ("cache", "Cache de aplicativos", "~/.cache (exceto cache do GVC)", [os.path.join(HOME, ".cache")]),
    ("thumbs", "Miniaturas", "Miniaturas de imagens geradas", [os.path.join(HOME, ".cache/thumbnails"),
                                                               os.path.join(HOME, ".thumbnails")]),
    ("tmp", "Arquivos temporários", "/tmp e /var/tmp (somente seus arquivos)", ["/tmp", "/var/tmp"]),
    ("trash", "Lixeira", "~/.local/share/Trash", [os.path.join(HOME, ".local/share/Trash/files"),
                                                  os.path.join(HOME, ".local/share/Trash/info")]),
    ("logs", "Logs do usuário", "~/.local/share/xorg e .xsession-errors", [os.path.join(HOME, ".local/share/xorg"),
                                                                           os.path.join(HOME, ".xsession-errors.old")]),
]


def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def tree_size(path, only_own=False):
    total = 0
    stack = [path]
    while stack:
        p = stack.pop()
        try:
            with os.scandir(p) as it:
                for e in it:
                    try:
                        st = e.stat(follow_symlinks=False)
                        if only_own and st.st_uid != UID:
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            total += st.st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def skip(path):
    # preserva os dados do próprio GVC e sockets ativos
    return "gvc-os" in path or path.startswith("/tmp/.X") or path.startswith("/tmp/.ICE")


def clean_dir(path, only_own=False):
    freed = 0
    try:
        entries = list(os.scandir(path))
    except OSError:
        return 0
    for e in entries:
        if skip(e.path):
            continue
        try:
            st = e.stat(follow_symlinks=False)
            if only_own and st.st_uid != UID:
                continue
            size = tree_size(e.path) if e.is_dir(follow_symlinks=False) else st.st_size
            if e.is_dir(follow_symlinks=False):
                shutil.rmtree(e.path, ignore_errors=True)
            else:
                os.remove(e.path)
            freed += size
        except OSError:
            pass
    return freed


class Cleaner:
    def __init__(self):
        self.root = T.setup("GVC Cleaner", 860, 640, (720, 520))
        self.sizes = {}
        self.vars = {}
        self._build()
        self.scan()
        self.disk_scan()
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Cleaner", "Libere espaço com segurança — seus documentos nunca são tocados").pack(anchor="w", padx=20, pady=(16, 8))
        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        a, b = ttk.Frame(nb), ttk.Frame(nb)
        nb.add(a, text="  Limpeza  ")
        nb.add(b, text="  Espaço em disco  ")

        self.rows = ttk.Frame(a)
        self.rows.pack(fill="x", padx=10, pady=10)
        for key, name, desc, _ in CATEGORIES:
            f = tk.Frame(self.rows, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.pack(fill="x", pady=4)
            v = tk.BooleanVar(value=key != "trash")
            self.vars[key] = v
            ttk.Checkbutton(f, variable=v, style="TCheckbutton").pack(side="left", padx=10, pady=10)
            tf = tk.Frame(f, bg=C["surface"])
            tf.pack(side="left", fill="x", expand=True)
            tk.Label(tf, text=name, bg=C["surface"], fg=C["fg"], font=T.FONT_B).pack(anchor="w")
            tk.Label(tf, text=desc, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w")
            lbl = tk.Label(f, text="...", bg=C["surface"], fg=C["muted"], font=T.FONT_B, width=12)
            lbl.pack(side="right", padx=12)
            self.sizes[key] = lbl
        bf = ttk.Frame(a)
        bf.pack(fill="x", padx=10)
        self.total = ttk.Label(bf, text="", font=T.FONT_B)
        self.total.pack(side="left")
        T.Button(bf, "Limpar selecionados", self.clean, "primary", width=170).pack(side="right")
        T.Button(bf, "Reanalisar", self.scan).pack(side="right", padx=8)
        self.msg = ttk.Label(a, text="", style="Muted.TLabel")
        self.msg.pack(anchor="w", padx=14, pady=10)

        # disco
        top = ttk.Frame(b)
        top.pack(fill="x", padx=14, pady=12)
        self.disk_bar = ttk.Progressbar(top, maximum=100)
        self.disk_bar.pack(fill="x")
        self.disk_lbl = ttk.Label(top, text="", style="Muted.TLabel")
        self.disk_lbl.pack(anchor="w", pady=4)
        ttk.Label(b, text="Maiores pastas em /home", font=T.FONT_B).pack(anchor="w", padx=14)
        self.tv = ttk.Treeview(b, columns=("size", "path"), show="headings", height=12)
        self.tv.heading("size", text="Tamanho")
        self.tv.heading("path", text="Pasta")
        self.tv.column("size", width=100, anchor="e")
        self.tv.column("path", width=500)
        self.tv.pack(fill="both", expand=True, padx=14, pady=8)
        T.Button(b, "Reanalisar disco", self.disk_scan).pack(anchor="e", padx=14, pady=(0, 10))

    def scan(self):
        self.total.config(text="Analisando...")
        for l in self.sizes.values():
            l.config(text="...")

        def work():
            res = {}
            for key, _, _, paths in CATEGORIES:
                s = 0
                for p in paths:
                    if key == "cache":
                        s += sum(tree_size(e.path) if e.is_dir(follow_symlinks=False) else e.stat().st_size
                                 for e in self._ls(p) if not skip(e.path))
                    else:
                        s += tree_size(p, only_own=p.startswith(("/tmp", "/var/tmp"))) if os.path.isdir(p) \
                            else (os.path.getsize(p) if os.path.exists(p) else 0)
                res[key] = s
            self.root.after(0, self.show_scan, res)
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _ls(p):
        try:
            return list(os.scandir(p))
        except OSError:
            return []

    def show_scan(self, res):
        self.res = res
        for k, v in res.items():
            self.sizes[k].config(text=human(v))
        self.total.config(text="Total recuperável: " + human(sum(res.values())))

    def clean(self):
        sel = [k for k, v in self.vars.items() if v.get()]
        if not sel:
            return
        if "trash" in sel and not T.confirm(self.root, "Lixeira", "Esvaziar a lixeira? Isso é permanente."):
            sel.remove("trash")
        self.msg.config(text="Limpando...")

        def work():
            freed = 0
            for key, _, _, paths in CATEGORIES:
                if key not in sel:
                    continue
                for p in paths:
                    if os.path.isdir(p):
                        freed += clean_dir(p, only_own=p.startswith(("/tmp", "/var/tmp")))
                    elif os.path.isfile(p):
                        try:
                            freed += os.path.getsize(p)
                            os.remove(p)
                        except OSError:
                            pass
            self.root.after(0, lambda: (T.sound("complete"), self.msg.config(text=f"✓ {human(freed)} liberados"), self.scan(), self.disk_scan()))
        threading.Thread(target=work, daemon=True).start()

    def disk_scan(self):
        u = shutil.disk_usage(HOME)
        self.disk_bar["value"] = u.used / u.total * 100
        self.disk_lbl.config(text=f"Usado {human(u.used)} de {human(u.total)} — livre {human(u.free)}")
        self.tv.delete(*self.tv.get_children())
        self.tv.insert("", "end", values=("...", "Calculando..."))

        def work():
            items = []
            for e in self._ls(HOME):
                try:
                    if e.is_dir(follow_symlinks=False):
                        items.append((tree_size(e.path), e.path))
                    else:
                        items.append((e.stat(follow_symlinks=False).st_size, e.path))
                except OSError:
                    pass
            items.sort(reverse=True)

            def fill():
                self.tv.delete(*self.tv.get_children())
                for s, p in items[:25]:
                    self.tv.insert("", "end", values=(human(s), p))
            self.root.after(0, fill)
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    Cleaner()
