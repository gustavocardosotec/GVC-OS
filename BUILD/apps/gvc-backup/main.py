#!/usr/bin/env python3
"""GVC Backup - backup incremental de pastas do /home com rsync."""
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-backup"
HOME = os.path.expanduser("~")


def removable_mounts():
    out = []
    try:
        for l in open("/proc/mounts"):
            p = l.split()
            mp = p[1].replace("\\040", " ")
            if mp.startswith(("/media/", "/run/media/", "/mnt/")):
                out.append(mp)
    except OSError:
        pass
    return out


class Backup:
    def __init__(self):
        self.root = T.setup("GVC Backup", 820, 640, (700, 520))
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"folders": [os.path.join(HOME, "Documentos")],
                                               "dest": "", "delete": False, "last": ""})
        self.proc = None
        self.cancel = False
        self._build()

    def _build(self):
        r = self.root
        T.header(r, "Backup", "Backup incremental com rsync — só copia o que mudou").pack(anchor="w", padx=20, pady=(16, 10))
        mid = ttk.Frame(r)
        mid.pack(fill="both", expand=True, padx=20)

        left = ttk.Frame(mid, style="Card.TFrame")
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="Pastas de origem (em /home)", style="Card.TLabel", font=T.FONT_B).pack(anchor="w", padx=12, pady=(12, 6))
        self.lb = T.listbox(left, height=8, selectmode="extended")
        self.lb.pack(fill="both", expand=True, padx=12)
        bf = ttk.Frame(left, style="Card.TFrame")
        bf.pack(fill="x", padx=12, pady=10)
        T.Button(bf, "Adicionar pasta", self.add_folder, icon="＋").pack(side="left")
        T.Button(bf, "Remover", self.rm_folder).pack(side="left", padx=8)

        right = ttk.Frame(mid, style="Card.TFrame", width=300)
        right.pack(side="right", fill="y", padx=(14, 0))
        right.pack_propagate(False)
        ttk.Label(right, text="Destino", style="Card.TLabel", font=T.FONT_B).pack(anchor="w", padx=12, pady=(12, 6))
        self.dest = ttk.Combobox(right, values=removable_mounts())
        self.dest.set(self.cfg.get("dest", ""))
        self.dest.pack(fill="x", padx=12)
        rf = ttk.Frame(right, style="Card.TFrame")
        rf.pack(fill="x", padx=12, pady=8)
        T.Button(rf, "Procurar...", self.pick_dest).pack(side="left")
        T.Button(rf, "Detectar USB", self.detect).pack(side="left", padx=6)
        self.delete = tk.BooleanVar(value=self.cfg.get("delete", False))
        ttk.Checkbutton(right, text="Espelhar (apagar no destino o que foi\nremovido na origem)",
                        variable=self.delete, style="TCheckbutton").pack(anchor="w", padx=12, pady=8)
        self.last = ttk.Label(right, text="Último backup: " + (self.cfg.get("last") or "nunca"),
                              style="Muted.TLabel", background=C["surface"])
        self.last.pack(anchor="w", padx=12)

        act = ttk.Frame(r)
        act.pack(fill="x", padx=20, pady=12)
        self.go = T.Button(act, "Iniciar backup", self.start, "primary", width=150)
        self.go.pack(side="left")
        T.Button(act, "Simular", lambda: self.start(True)).pack(side="left", padx=8)
        T.Button(act, "Cancelar", self.stop, "danger").pack(side="left")
        self.bar = ttk.Progressbar(act, maximum=100, length=220)
        self.bar.pack(side="right")
        self.status = ttk.Label(act, text="", style="Muted.TLabel")
        self.status.pack(side="right", padx=10)

        self.log = tk.Text(r, height=9, bg=C["input"], fg=C["muted"], relief="flat", font=T.MONO,
                           highlightthickness=1, highlightbackground=C["border"])
        self.log.pack(fill="both", padx=20, pady=(0, 16))
        self.refill()

    def refill(self):
        self.lb.delete(0, "end")
        for f in self.cfg["folders"]:
            self.lb.insert("end", f)

    def persist(self):
        self.cfg["dest"] = self.dest.get().strip()
        self.cfg["delete"] = self.delete.get()
        T.save_json(self.cfg_path, self.cfg)

    def add_folder(self):
        d = filedialog.askdirectory(initialdir=HOME, parent=self.root)
        if d and d not in self.cfg["folders"]:
            self.cfg["folders"].append(d)
            self.persist()
            self.refill()

    def rm_folder(self):
        for i in reversed(self.lb.curselection()):
            del self.cfg["folders"][i]
        self.persist()
        self.refill()

    def pick_dest(self):
        d = filedialog.askdirectory(initialdir="/media", parent=self.root)
        if d:
            self.dest.set(d)

    def detect(self):
        m = removable_mounts()
        self.dest["values"] = m
        if m:
            self.dest.set(m[0])
        else:
            T.toast(self.root, "Nenhum pendrive/HD externo montado")

    def say(self, s):
        self.log.insert("end", s)
        self.log.see("end")

    def start(self, dry=False):
        if self.proc:
            return
        if not shutil.which("rsync"):
            return self.say("rsync não encontrado. Instale: sudo apt install rsync\n")
        dest = self.dest.get().strip()
        if not dest or not os.path.isdir(dest):
            return T.toast(self.root, "Escolha um destino válido")
        srcs = [f for f in self.cfg["folders"] if os.path.isdir(f)]
        if not srcs:
            return T.toast(self.root, "Adicione ao menos uma pasta")
        self.persist()
        target = os.path.join(dest, "GVC_Backup", os.environ.get("USER", "usuario"))
        os.makedirs(target, exist_ok=True)
        self.cancel = False
        self.log.delete("1.0", "end")
        threading.Thread(target=self.work, args=(srcs, target, dry), daemon=True).start()

    def work(self, srcs, target, dry):
        ok = True
        for i, s in enumerate(srcs):
            if self.cancel:
                break
            cmd = ["rsync", "-a", "--human-readable", "--info=progress2,stats1", "--no-inc-recursive"]
            if self.delete.get():
                cmd.append("--delete")
            if dry:
                cmd.append("-n")
            cmd += [s.rstrip("/"), target + "/"]
            self.ui(self.say, f"\n▶ {s}\n")
            self.ui(self.status.config, text=f"{i + 1}/{len(srcs)}  {os.path.basename(s)}")
            try:
                self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             text=True, bufsize=1)
                buf = ""
                while True:
                    ch = self.proc.stdout.read(1)
                    if not ch:
                        break
                    if ch in "\r\n":
                        m = re.search(r"(\d+)%", buf)
                        if m:
                            self.ui(self.bar.configure, value=int(m.group(1)))
                        elif buf.strip():
                            self.ui(self.say, buf + "\n")
                        buf = ""
                    else:
                        buf += ch
                self.proc.wait()
                if self.proc.returncode not in (0,):
                    ok = False
            except Exception as ex:
                ok = False
                self.ui(self.say, f"Erro: {ex}\n")
            self.proc = None
        msg = "Cancelado." if self.cancel else ("Simulação concluída." if dry else
              ("Backup concluído ✓" if ok else "Concluído com avisos."))
        if ok and not dry and not self.cancel:
            T.sound("complete")
            self.cfg["last"] = dt.datetime.now().strftime("%d/%m/%Y %H:%M")
            T.save_json(self.cfg_path, self.cfg)
            self.ui(self.last.config, text="Último backup: " + self.cfg["last"])
        self.ui(self.status.config, text=msg)
        self.ui(self.bar.configure, value=100 if ok and not self.cancel else 0)

    def ui(self, fn, *a, **k):
        self.root.after(0, lambda: fn(*a, **k))

    def stop(self):
        self.cancel = True
        if self.proc:
            self.proc.terminate()


if __name__ == "__main__":
    Backup().root.mainloop()
