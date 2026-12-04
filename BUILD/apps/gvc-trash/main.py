#!/usr/bin/env python3
"""GVC Trash - gerenciador da Lixeira (padrão freedesktop.org): restaurar, excluir e esvaziar."""
import configparser
import datetime as dt
import os
import shutil
import sys
import tkinter as tk
import urllib.parse
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-trash"
TRASH = os.path.expanduser("~/.local/share/Trash")
FILES = os.path.join(TRASH, "files")
INFO = os.path.join(TRASH, "info")


def human(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def tree_size(p):
    if os.path.islink(p) or os.path.isfile(p):
        try:
            return os.lstat(p).st_size
        except OSError:
            return 0
    total = 0
    for dp, dns, fns in os.walk(p):
        for f in fns:
            try:
                total += os.lstat(os.path.join(dp, f)).st_size
            except OSError:
                pass
    return total


def read_info(name):
    """Lê <name>.trashinfo → (caminho_original, data) ou (None, None)."""
    cp = configparser.RawConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        cp.read(os.path.join(INFO, name + ".trashinfo"), encoding="utf-8")
        path = urllib.parse.unquote(cp.get("Trash Info", "Path"))
        try:
            date = dt.datetime.fromisoformat(cp.get("Trash Info", "DeletionDate"))
        except Exception:
            date = None
        return path, date
    except Exception:
        return None, None


def list_trash():
    items = []
    os.makedirs(FILES, exist_ok=True)
    os.makedirs(INFO, exist_ok=True)
    for name in os.listdir(FILES):
        p = os.path.join(FILES, name)
        orig, date = read_info(name)
        if orig and not os.path.isabs(orig):      # caminhos relativos são da lixeira do $HOME
            orig = os.path.join(os.path.expanduser("~"), orig)
        items.append(dict(name=name, path=p, orig=orig or "(origem desconhecida)", date=date, size=tree_size(p), isdir=os.path.isdir(p) and not os.path.islink(p)))
    # sobras de .trashinfo sem arquivo
    for f in os.listdir(INFO):
        if f.endswith(".trashinfo") and not os.path.lexists(os.path.join(FILES, f[:-10])):
            try:
                os.remove(os.path.join(INFO, f))
            except OSError:
                pass
    return items


def unique_path(path):
    if not os.path.lexists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.lexists(f"{base} (restaurado {i}){ext}"):
        i += 1
    return f"{base} (restaurado {i}){ext}"


def restore(item, dest=None):
    target = dest or item["orig"]
    if not target or target.startswith("("):
        raise ValueError("Origem desconhecida: escolha um destino.")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    target = unique_path(target)
    shutil.move(item["path"], target)
    try:
        os.remove(os.path.join(INFO, item["name"] + ".trashinfo"))
    except OSError:
        pass
    return target


def purge(item):
    p = item["path"]
    if os.path.isdir(p) and not os.path.islink(p):
        shutil.rmtree(p, ignore_errors=True)
    else:
        try:
            os.remove(p)
        except OSError:
            pass
    try:
        os.remove(os.path.join(INFO, item["name"] + ".trashinfo"))
    except OSError:
        pass


def send_to_trash(path):
    """Move um arquivo para a lixeira gravando o .trashinfo (especificação XDG)."""
    os.makedirs(FILES, exist_ok=True)
    os.makedirs(INFO, exist_ok=True)
    path = os.path.abspath(path)
    base = os.path.basename(path)
    name, n = base, 1
    while os.path.lexists(os.path.join(FILES, name)) or os.path.lexists(os.path.join(INFO, name + ".trashinfo")):
        name = f"{base}.{n}"
        n += 1
    with open(os.path.join(INFO, name + ".trashinfo"), "w", encoding="utf-8") as f:
        f.write("[Trash Info]\nPath=" + urllib.parse.quote(path) + "\nDeletionDate=" + dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    shutil.move(path, os.path.join(FILES, name))


class Trash:
    def __init__(self):
        self.root = T.setup("GVC Trash", 940, 620, (740, 440))
        self.items = []
        self.sort_col, self.sort_rev = "date", True
        self._build()
        self.refresh()
        self.root.after(5000, self.auto)
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=20, pady=(16, 8))
        T.header(top, "Trash", "Itens excluídos — ainda dá tempo de recuperar").pack(side="left")
        T.Button(top, "🗑 Esvaziar lixeira", self.empty, "danger", width=150).pack(side="right")
        bar = ttk.Frame(r)
        bar.pack(fill="x", padx=20, pady=(0, 6))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.render())
        ttk.Entry(bar, textvariable=self.q, width=30).pack(side="left")
        self.sum_l = ttk.Label(bar, text="", style="Muted.TLabel")
        self.sum_l.pack(side="right")
        wrap = ttk.Frame(r)
        wrap.pack(fill="both", expand=True, padx=20)
        cols = (("name", "Nome", 230), ("orig", "Local original", 330), ("date", "Excluído em", 130), ("size", "Tamanho", 80))
        self.tv = ttk.Treeview(wrap, columns=[c[0] for c in cols], show="headings", selectmode="extended")
        for k, t, w in cols:
            self.tv.heading(k, text=t, command=lambda k=k: self.sort_by(k))
            self.tv.column(k, width=w, anchor="e" if k == "size" else "w")
        sb = ttk.Scrollbar(wrap, command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv.bind("<Delete>", lambda e: self.delete_sel())
        self.tv.bind("<Return>", lambda e: self.restore_sel())
        bf = ttk.Frame(r)
        bf.pack(fill="x", padx=20, pady=12)
        T.Button(bf, "↩ Restaurar", self.restore_sel, "primary", width=110).pack(side="left")
        T.Button(bf, "Restaurar para...", self.restore_to, width=130).pack(side="left", padx=6)
        T.Button(bf, "Excluir permanentemente", self.delete_sel, "danger", width=180).pack(side="left")
        T.Button(bf, "＋ Enviar arquivo p/ lixeira", self.add_file, width=190).pack(side="right")
        self.msg = ttk.Label(r, text="", style="Muted.TLabel")
        self.msg.pack(anchor="w", padx=20, pady=(0, 10))

    def auto(self):
        self.refresh(keep=True)
        self.root.after(5000, self.auto)

    def refresh(self, keep=False):
        self.items = list_trash()
        self.render()

    def sort_by(self, k):
        self.sort_rev = not self.sort_rev if k == self.sort_col else k in ("date", "size")
        self.sort_col = k
        self.render()

    def render(self):
        sel = set(self.tv.selection())
        q = self.q.get().lower()
        rows = [i for i in self.items if q in (i["name"] + i["orig"]).lower()]
        key = {"date": lambda i: i["date"] or dt.datetime.min, "size": lambda i: i["size"], "orig": lambda i: i["orig"].lower()}.get(self.sort_col, lambda i: i["name"].lower())
        rows.sort(key=key, reverse=self.sort_rev)
        self.tv.delete(*self.tv.get_children())
        for i in rows:
            self.tv.insert("", "end", iid=i["name"], values=(("📁 " if i["isdir"] else "📄 ") + i["name"], i["orig"],
                                                             i["date"].strftime("%d/%m/%Y %H:%M") if i["date"] else "—", human(i["size"])))
        for s in sel:
            if self.tv.exists(s):
                self.tv.selection_add(s)
        self.sum_l.config(text=f"{len(self.items)} item(ns) • {human(sum(i['size'] for i in self.items))}" if self.items else "Lixeira vazia")

    def selected(self):
        names = set(self.tv.selection())
        return [i for i in self.items if i["name"] in names]

    def restore_sel(self):
        sel = self.selected()
        if not sel:
            return self.msg.config(text="Selecione itens para restaurar.")
        ok, errs = 0, []
        for i in sel:
            try:
                restore(i)
                ok += 1
            except Exception as ex:
                errs.append(f"{i['name']}: {ex}")
        self.msg.config(text=f"✓ {ok} item(ns) restaurado(s)." + (f"  Erros: {'; '.join(errs)[:200]}" if errs else ""))
        self.refresh()

    def restore_to(self):
        sel = self.selected()
        if not sel:
            return self.msg.config(text="Selecione itens para restaurar.")
        d = filedialog.askdirectory(parent=self.root, initialdir=os.path.expanduser("~"), title="Restaurar para")
        if not d:
            return
        try:
            for i in sel:
                restore(i, os.path.join(d, i["name"]))
            self.msg.config(text=f"✓ {len(sel)} item(ns) restaurado(s) em {d}")
        except Exception as ex:
            self.msg.config(text=f"Erro: {ex}")
        self.refresh()

    def delete_sel(self):
        sel = self.selected()
        if not sel:
            return
        if not T.confirm(self.root, "Excluir permanentemente", f"Excluir {len(sel)} item(ns) para sempre? Isso não pode ser desfeito."):
            return
        for i in sel:
            purge(i)
        self.msg.config(text=f"✓ {len(sel)} item(ns) excluído(s).")
        self.refresh()

    def empty(self):
        if not self.items:
            return self.msg.config(text="A lixeira já está vazia.")
        if not T.confirm(self.root, "Esvaziar lixeira", f"Excluir permanentemente todos os {len(self.items)} itens?"):
            return
        T.sound("trash-empty")
        for i in self.items:
            purge(i)
        self.msg.config(text="✓ Lixeira esvaziada.")
        self.refresh()

    def add_file(self):
        fs = filedialog.askopenfilenames(parent=self.root, initialdir=os.path.expanduser("~"))
        for f in fs:
            try:
                send_to_trash(f)
            except Exception as ex:
                self.msg.config(text=f"Erro: {ex}")
        self.refresh()


if __name__ == "__main__":
    Trash()
