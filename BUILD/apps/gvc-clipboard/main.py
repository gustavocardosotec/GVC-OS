#!/usr/bin/env python3
"""GVC Clipboard - histórico da área de transferência com busca e favoritos."""
import datetime as dt
import fcntl
import os
import shutil
import subprocess
import sys
import tkinter as tk
import time
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-clipboard"
MAX_ITEMS = 300
MAX_LEN = 20000


class Clip:
    def __init__(self):
        self.root = T.setup("GVC Clipboard", 560, 640, (420, 420))
        self.path = os.path.join(T.data_dir(APP), "history.json")
        self.items = T.load_json(self.path, [])   # {"text","pin","ts"}
        self.only_pins = False
        self.history_mtime = 0
        self._build()
        self.render()
        self.poll()
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=16, pady=(14, 6))
        T.header(top, "Área de transferência", "Clique em um item para copiar").pack(side="left")
        T.Button(top, "Limpar", self.clear_unpinned, "danger", width=70).pack(side="right")
        self.pin_btn = T.Button(top, "★ Fixados", self.toggle_pins, width=90)
        self.pin_btn.pack(side="right", padx=8)
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.render())
        ttk.Entry(r, textvariable=self.q).pack(fill="x", padx=16, pady=6)

        wrap = ttk.Frame(r)
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.cv = tk.Canvas(wrap, bg=C["bg"], highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.cv.yview)
        self.inner = tk.Frame(self.cv, bg=C["bg"])
        self.win = self.cv.create_window((0, 0), window=self.inner, anchor="nw")
        self.cv.configure(yscrollcommand=sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfig(self.win, width=e.width))
        for ev, d in (("<Button-4>", -1), ("<Button-5>", 1)):
            self.root.bind_all(ev, lambda e, d=d: self.cv.yview_scroll(d, "units"))
        self.root.bind_all("<MouseWheel>", lambda e: self.cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))

    # ---------- monitor ----------
    def poll(self):
        try:
            modified = os.path.getmtime(self.path)
            if modified != self.history_mtime:
                self.history_mtime = modified
                self.items = T.load_json(self.path, [])
                self.render()
        except OSError:
            pass
        self.root.after(600, self.poll)

    def add(self, text):
        for it in self.items:
            if it["text"] == text:
                it["ts"] = dt.datetime.now().isoformat(timespec="seconds")
                self.items.remove(it)
                self.items.insert(0, it)
                break
        else:
            self.items.insert(0, {"text": text, "pin": False, "ts": dt.datetime.now().isoformat(timespec="seconds")})
        unpinned = [i for i in self.items if not i["pin"]]
        for extra in unpinned[MAX_ITEMS:]:
            self.items.remove(extra)
        self.save()
        self.render()

    def save(self):
        T.save_json(self.path, self.items)

    # ---------- UI ----------
    def render(self):
        for w in self.inner.winfo_children():
            w.destroy()
        q = self.q.get().lower()
        shown = [i for i in self.items if (not self.only_pins or i["pin"]) and q in i["text"].lower()]
        shown.sort(key=lambda i: not i["pin"])
        if not shown:
            tk.Label(self.inner, text="Nada por aqui ainda.\nCopie algo (Ctrl+C) em qualquer app.",
                     bg=C["bg"], fg=C["muted"], justify="center").pack(pady=60)
        for it in shown[:120]:
            self.card(it)

    def card(self, it):
        f = tk.Frame(self.inner, bg=C["surface"], highlightthickness=1,
                     highlightbackground=C["accent"] if it["pin"] else C["border"], cursor="hand2")
        f.pack(fill="x", pady=4, padx=2)
        preview = it["text"].strip().replace("\n", " ↵ ")
        preview = preview[:160] + ("…" if len(preview) > 160 else "")
        lab = tk.Label(f, text=preview, bg=C["surface"], fg=C["fg"], anchor="w", justify="left",
                       wraplength=380, font=T.FONT)
        lab.pack(side="left", fill="x", expand=True, padx=12, pady=10)
        side = tk.Frame(f, bg=C["surface"])
        side.pack(side="right", padx=6)
        star = tk.Label(side, text="★" if it["pin"] else "☆", bg=C["surface"],
                        fg=C["warn"] if it["pin"] else C["muted"], font=("Inter", 14), cursor="hand2")
        star.pack(side="left", padx=4)
        star.bind("<Button-1>", lambda e, i=it: self.pin(i))
        x = tk.Label(side, text="✕", bg=C["surface"], fg=C["muted"], font=("Inter", 11), cursor="hand2")
        x.pack(side="left", padx=4)
        x.bind("<Button-1>", lambda e, i=it: self.remove(i))
        for w in (f, lab):
            w.bind("<Button-1>", lambda e, i=it: self.copy(i))
            w.bind("<Enter>", lambda e, f=f, l=lab: (f.config(bg=C["hover"]), l.config(bg=C["hover"])))
            w.bind("<Leave>", lambda e, f=f, l=lab: (f.config(bg=C["surface"]), l.config(bg=C["surface"])))

    def copy(self, it):
        self.root.clipboard_clear()
        self.root.clipboard_append(it["text"])
        self.root.update()
        self.last = it["text"]
        T.toast(self.root, "✓ Copiado")

    def pin(self, it):
        it["pin"] = not it["pin"]
        self.save()
        self.render()

    def remove(self, it):
        self.items.remove(it)
        self.save()
        self.render()

    def toggle_pins(self):
        self.only_pins = not self.only_pins
        self.pin_btn.kind = "primary" if self.only_pins else "ghost"
        self.pin_btn._draw(False)
        self.render()

    def clear_unpinned(self):
        if T.confirm(self.root, "Limpar", "Remover todos os itens não fixados?"):
            self.items = [i for i in self.items if i["pin"]]
            self.save()
            self.render()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--watch":
        def record_clipboard():
            cache = os.path.expanduser("~/.cache")
            os.makedirs(cache, exist_ok=True)
            lock_path = os.path.join(cache, "gvc-clipboard-watch.lock")
            with open(lock_path, "w", encoding="utf-8") as lock_file:
                try:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return 0
                history_path = os.path.join(T.data_dir(APP), "history.json")
                last = ""
                while True:
                    try:
                        if shutil.which("wl-paste"):
                            result = subprocess.run(["wl-paste", "--no-newline", "--type", "text/plain"],
                                                   capture_output=True, text=True, timeout=3)
                            text = result.stdout if result.returncode == 0 else ""
                        elif shutil.which("xclip"):
                            result = subprocess.run(["xclip", "-selection", "clipboard", "-o"],
                                                   capture_output=True, text=True, timeout=3)
                            text = result.stdout if result.returncode == 0 else ""
                        else:
                            text = ""
                        if text and text.strip() and text != last:
                            last = text[:MAX_LEN]
                            items = T.load_json(history_path, [])
                            now = dt.datetime.now().isoformat(timespec="seconds")
                            match = next((item for item in items if item.get("text") == last), None)
                            if match:
                                items.remove(match)
                                match["ts"] = now
                                items.insert(0, match)
                            else:
                                items.insert(0, {"text": last, "pin": False, "ts": now})
                            pinned = [item for item in items if item.get("pin")]
                            recent = [item for item in items if not item.get("pin")][:MAX_ITEMS]
                            T.save_json(history_path, pinned + recent)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                    time.sleep(0.8)

        raise SystemExit(record_clipboard())
    Clip()
