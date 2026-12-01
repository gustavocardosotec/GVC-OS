#!/usr/bin/env python3
"""GVC Disk Manager - discos, partições, espaço e montagem/desmontagem segura de USB."""
import json
import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-disk-manager"
PROTECTED = {"/", "/boot", "/boot/efi", "/home", "/usr", "/var", "/opt", "/etc", "[SWAP]"}


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def lsblk():
    try:
        out = subprocess.run(["lsblk", "-J", "-b", "-o",
                              "NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINT,LABEL,RM,MODEL,TRAN,HOTPLUG,PKNAME"],
                             capture_output=True, text=True, timeout=10).stdout
        return json.loads(out).get("blockdevices", [])
    except Exception:
        return []


def usage(mp):
    try:
        u = shutil.disk_usage(mp)
        return u.used, u.total, u.free
    except Exception:
        return None


class Disks:
    def __init__(self):
        self.root = T.setup("GVC Disk Manager", 980, 640, (780, 480))
        self.nodes = {}
        self._build()
        self.refresh()
        self.root.after(5000, self.auto)
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=20, pady=(16, 8))
        T.header(top, "Disk Manager", "Discos, partições e unidades USB").pack(side="left")
        T.Button(top, "Atualizar", self.refresh).pack(side="right")

        self.tree = ttk.Treeview(r, columns=("type", "fs", "label", "size", "mount", "use"),
                                 selectmode="browse")
        self.tree.heading("#0", text="Dispositivo")
        for c, t, w in (("type", "Tipo", 70), ("fs", "Sistema", 80), ("label", "Rótulo", 140),
                        ("size", "Tamanho", 90), ("mount", "Ponto de montagem", 200), ("use", "Uso", 110)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w")
        self.tree.column("#0", width=230)
        self.tree.pack(fill="both", expand=True, padx=20)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.tag_configure("usb", foreground=C["accent_h"])

        self.card = tk.Frame(r, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        self.card.pack(fill="x", padx=20, pady=12)
        self.title = tk.Label(self.card, text="Selecione um dispositivo", bg=C["surface"], fg=C["fg"], font=T.FONT_B)
        self.title.pack(anchor="w", padx=16, pady=(12, 2))
        self.info = tk.Label(self.card, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, justify="left")
        self.info.pack(anchor="w", padx=16)
        self.bar = ttk.Progressbar(self.card, maximum=100)
        self.bar.pack(fill="x", padx=16, pady=8)
        bf = tk.Frame(self.card, bg=C["surface"])
        bf.pack(anchor="w", padx=16, pady=(0, 12))
        self.b_mount = T.Button(bf, "Montar", lambda: self.act("mount"), "primary")
        self.b_umount = T.Button(bf, "Desmontar", lambda: self.act("unmount"))
        self.b_eject = T.Button(bf, "Remover com segurança", self.eject, "danger", width=180)
        self.b_open = T.Button(bf, "Abrir pasta", self.open_folder)
        for b in (self.b_mount, self.b_umount, self.b_eject, self.b_open):
            b.pack(side="left", padx=(0, 8))
        self.msg = ttk.Label(r, text="", style="Muted.TLabel")
        self.msg.pack(anchor="w", padx=20, pady=(0, 10))

    def auto(self):
        if not self.root.focus_displayof() is None:
            self.refresh(keep=True)
        self.root.after(5000, self.auto)

    def refresh(self, keep=False):
        sel = self.tree.selection()
        old = sel[0] if sel else None
        self.tree.delete(*self.tree.get_children())
        self.nodes.clear()

        def add(dev, parent=""):
            mp = dev.get("mountpoint") or ""
            u = usage(mp) if mp and mp != "[SWAP]" else None
            usb = dev.get("tran") == "usb" or str(dev.get("hotplug")) in ("1", "True", "true")
            name = dev["name"] + (f"  {dev['model'].strip()}" if dev.get("model") else "")
            iid = self.tree.insert(parent, "end", iid=dev["path"], open=True, text=("🔌 " if usb else "💽 ") + name if dev["type"] == "disk" else name,
                                   values=(dev["type"], dev.get("fstype") or "", dev.get("label") or "", human(dev["size"]), mp,
                                           f"{u[0] / u[1] * 100:.0f}% usado" if u and u[1] else ""),
                                   tags=("usb",) if usb else ())
            self.nodes[iid] = dict(dev, usb=usb, mp=mp, use=u)
            for ch in dev.get("children", []) or []:
                ch.setdefault("hotplug", dev.get("hotplug"))
                ch.setdefault("tran", dev.get("tran"))
                add(ch, iid)

        for d in lsblk():
            if d["type"] in ("loop", "rom"):
                continue
            add(d)
        if old and old in self.nodes:
            self.tree.selection_set(old)
        else:
            self.on_select()

    def cur(self):
        s = self.tree.selection()
        return self.nodes.get(s[0]) if s else None

    def on_select(self, e=None):
        d = self.cur()
        for b in (self.b_mount, self.b_umount, self.b_eject, self.b_open):
            b.pack_forget()
        if not d:
            self.title.config(text="Selecione um dispositivo")
            self.info.config(text="")
            self.bar["value"] = 0
            return
        self.title.config(text=f"{d['path']}  —  {d.get('label') or d.get('model') or d['type']}")
        lines = [f"Tipo: {d['type']}   Sistema de arquivos: {d.get('fstype') or '-'}   Tamanho: {human(d['size'])}"]
        if d["use"]:
            used, total, free = d["use"]
            self.bar["value"] = used / total * 100
            lines.append(f"Usado {human(used)}  •  Livre {human(free)}  •  Montado em {d['mp']}")
        else:
            self.bar["value"] = 0
            lines.append("Não montado" if d["type"] != "disk" else "Disco físico")
        self.info.config(text="\n".join(lines))
        if d["type"] in ("part", "crypt", "lvm") and d.get("fstype"):
            if d["mp"]:
                self.b_umount.pack(side="left", padx=(0, 8))
                self.b_open.pack(side="left", padx=(0, 8))
            else:
                self.b_mount.pack(side="left", padx=(0, 8))
        if d.get("usb") or d["type"] == "disk" and d.get("tran") == "usb":
            self.b_eject.pack(side="left", padx=(0, 8))

    def run(self, cmd, ok_msg):
        def work():
            try:
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                msg = ok_msg if p.returncode == 0 else (p.stderr.strip() or p.stdout.strip() or "Falhou")
            except FileNotFoundError:
                msg = f"Comando não encontrado: {cmd[0]} (instale o pacote 'udisks2')"
            except Exception as ex:
                msg = str(ex)
            self.root.after(0, lambda: (self.msg.config(text=msg), self.refresh()))
        self.msg.config(text="Executando...")
        threading.Thread(target=work, daemon=True).start()

    def act(self, what):
        d = self.cur()
        if not d:
            return
        if what == "unmount" and (d["mp"] in PROTECTED or d["mp"].startswith("/boot")):
            return self.msg.config(text="⚠ Partição do sistema: desmontagem bloqueada por segurança.")
        self.run(["udisksctl", what, "-b", d["path"]], "Operação concluída ✓")

    def open_folder(self):
        d = self.cur()
        if d and d["mp"]:
            subprocess.Popen(["xdg-open", d["mp"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def eject(self):
        d = self.cur()
        if not d:
            return
        disk = d["path"] if d["type"] == "disk" else "/dev/" + (d.get("pkname") or "")
        parts = [v for v in self.nodes.values() if v.get("pkname") == os.path.basename(disk) or v["path"] == disk]
        if any(p["mp"] in PROTECTED for p in parts if p["mp"]):
            return self.msg.config(text="⚠ O dispositivo contém partições do sistema: bloqueado.")
        if not T.confirm(self.root, "Remover", f"Desmontar e desligar {disk}?"):
            return
        sh = " ; ".join(f"udisksctl unmount -b {p['path']}" for p in parts if p["mp"])
        sh = (sh + " ; " if sh else "") + f"sync ; udisksctl power-off -b {disk}"
        self.run(["sh", "-c", sh], "Pode remover o dispositivo com segurança ✓")


if __name__ == "__main__":
    Disks()
