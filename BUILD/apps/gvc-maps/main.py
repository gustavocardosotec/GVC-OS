#!/usr/bin/env python3
"""GVC Maps - mapa interativo leve com tiles do OpenStreetMap e busca (Nominatim)."""
import json
import math
import os
import queue
import sys
import threading
import tkinter as tk
import urllib.parse
import urllib.request
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import gvc_theme as T
from gvc_theme import C
from gvc_version import get_product_version

APP = "gvc-maps"
UA = f"GVC-OS-Maps/{get_product_version()} (desktop leve; contato: gvc-os@localhost)"
TILE = 256
MIN_Z, MAX_Z = 2, 19


def to_world(lat, lon, z):
    n = TILE * 2 ** z
    lat = max(-85.0511, min(85.0511, lat))
    x = (lon + 180.0) / 360.0 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def from_world(x, y, z):
    n = TILE * 2 ** z
    lon = x / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat, lon


class Maps:
    def __init__(self):
        self.root = T.setup("GVC Maps", 1000, 700, (640, 480))
        d = T.data_dir(APP)
        self.tile_dir = os.path.join(d, "tiles")
        self.cfg_path = os.path.join(d, "config.json")
        self.cfg = T.load_json(self.cfg_path, {"lat": -22.35, "lon": -48.95, "z": 12, "mark": None})
        self.lat, self.lon, self.z = self.cfg["lat"], self.cfg["lon"], self.cfg["z"]
        self.mark = self.cfg.get("mark")
        self.imgs = {}       # (z,x,y) -> PhotoImage
        self.pending = set()
        self.q = queue.Queue()
        self.drag = None
        self.results = []
        self._build()
        for _ in range(4):
            threading.Thread(target=self.worker, daemon=True).start()
        self.root.after(100, self.draw)
        self.root.mainloop()

    def _build(self):
        r = self.root
        bar = ttk.Frame(r)
        bar.pack(fill="x", padx=14, pady=10)
        self.e = ttk.Entry(bar)
        self.e.pack(side="left", fill="x", expand=True)
        self.e.bind("<Return>", lambda e: self.search())
        T.Button(bar, "Buscar", self.search, "primary", width=80).pack(side="left", padx=8)
        T.Button(bar, "−", lambda: self.zoom(-1), width=36).pack(side="right")
        self.zl = ttk.Label(bar, text="", width=4, anchor="center")
        self.zl.pack(side="right")
        T.Button(bar, "＋", lambda: self.zoom(1), width=36).pack(side="right")

        self.sug = T.listbox(r, height=0)
        self.sug.bind("<<ListboxSelect>>", self.pick)
        self.cv = tk.Canvas(r, bg="#CAD2D3", highlightthickness=0, cursor="fleur")
        self.cv.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.cv.bind("<ButtonPress-1>", self.press)
        self.cv.bind("<B1-Motion>", self.move)
        self.cv.bind("<ButtonRelease-1>", lambda e: self.release())
        self.cv.bind("<Double-Button-1>", lambda e: self.zoom(1, e.x, e.y))
        self.cv.bind("<MouseWheel>", lambda e: self.zoom(1 if e.delta > 0 else -1, e.x, e.y))
        self.cv.bind("<Button-4>", lambda e: self.zoom(1, e.x, e.y))
        self.cv.bind("<Button-5>", lambda e: self.zoom(-1, e.x, e.y))
        self.info = ttk.Label(r, text="© colaboradores do OpenStreetMap", style="Muted.TLabel")
        self.info.pack(anchor="w", padx=16, pady=(0, 8))

    # ---------- tiles ----------
    def worker(self):
        while True:
            z, x, y = self.q.get()
            p = os.path.join(self.tile_dir, str(z), str(x), f"{y}.png")
            try:
                if not os.path.exists(p):
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    req = urllib.request.Request(f"https://tile.openstreetmap.org/{z}/{x}/{y}.png", headers={"User-Agent": UA})
                    with urllib.request.urlopen(req, timeout=12) as r:
                        data = r.read()
                    with open(p, "wb") as f:
                        f.write(data)
                self.root.after(0, self.loaded, (z, x, y), p)
            except Exception:
                self.pending.discard((z, x, y))

    def loaded(self, key, path):
        self.pending.discard(key)
        try:
            if len(self.imgs) > 400:
                self.imgs.clear()
            self.imgs[key] = tk.PhotoImage(file=path)
        except tk.TclError:
            try:
                os.remove(path)
            except OSError:
                pass
            return
        if key[0] == self.z:
            self.draw()

    def draw(self):
        c = self.cv
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 10:
            return
        cx, cy = to_world(self.lat, self.lon, self.z)
        ox, oy = cx - w / 2, cy - h / 2
        n = 2 ** self.z
        for tx in range(int(ox // TILE), int((ox + w) // TILE) + 1):
            for ty in range(int(oy // TILE), int((oy + h) // TILE) + 1):
                if ty < 0 or ty >= n:
                    continue
                wx = tx % n
                key = (self.z, wx, ty)
                px, py = tx * TILE - ox, ty * TILE - oy
                if key in self.imgs:
                    c.create_image(px, py, image=self.imgs[key], anchor="nw")
                else:
                    c.create_rectangle(px, py, px + TILE, py + TILE, fill="#DDE3E4", outline="#CAD2D3")
                    if key not in self.pending:
                        self.pending.add(key)
                        self.q.put(key)
        if self.mark:
            mx, my = to_world(self.mark["lat"], self.mark["lon"], self.z)
            x, y = mx - ox, my - oy
            c.create_oval(x - 5, y - 4, x + 5, y + 4, fill="#30405A", outline="")
            c.create_polygon(x, y, x - 9, y - 22, x + 9, y - 22, fill=C["danger"], outline="white", width=2)
            c.create_oval(x - 9, y - 31, x + 9, y - 13, fill=C["danger"], outline="white", width=2)
            c.create_oval(x - 3, y - 25, x + 3, y - 19, fill="white", outline="")
        self.zl.config(text=str(self.z))
        c.create_text(8, h - 8, text=f"{self.lat:.5f}, {self.lon:.5f}", anchor="sw", fill="#333", font=T.FONT_S)

    # ---------- interação ----------
    def press(self, e):
        self.drag = (e.x, e.y)

    def move(self, e):
        if not self.drag:
            return
        dx, dy = e.x - self.drag[0], e.y - self.drag[1]
        self.drag = (e.x, e.y)
        cx, cy = to_world(self.lat, self.lon, self.z)
        self.lat, self.lon = from_world(cx - dx, cy - dy, self.z)
        self.lon = (self.lon + 180) % 360 - 180
        self.draw()

    def release(self):
        self.drag = None
        self.persist()

    def zoom(self, d, mx=None, my=None):
        nz = max(MIN_Z, min(MAX_Z, self.z + d))
        if nz == self.z:
            return
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        if mx is not None:  # mantém o ponto sob o cursor fixo
            cx, cy = to_world(self.lat, self.lon, self.z)
            wx, wy = cx + (mx - w / 2), cy + (my - h / 2)
            plat, plon = from_world(wx, wy, self.z)
            self.z = nz
            px, py = to_world(plat, plon, nz)
            self.lat, self.lon = from_world(px - (mx - w / 2), py - (my - h / 2), nz)
        else:
            self.z = nz
        self.draw()
        self.persist()

    def persist(self):
        self.cfg.update(lat=self.lat, lon=self.lon, z=self.z, mark=self.mark)
        T.save_json(self.cfg_path, self.cfg)

    # ---------- busca ----------
    def search(self):
        q = self.e.get().strip()
        if not q:
            return
        self.info.config(text="Buscando...")

        def work():
            try:
                url = "https://nominatim.openstreetmap.org/search?format=json&limit=6&accept-language=pt-BR&q=" + urllib.parse.quote(q)
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=12) as r:
                    res = json.load(r)
            except Exception as ex:
                return self.root.after(0, lambda: self.info.config(text=f"Erro de rede: {ex}"))
            self.root.after(0, self.show_results, res)
        threading.Thread(target=work, daemon=True).start()

    def show_results(self, res):
        self.results = res
        self.info.config(text="© colaboradores do OpenStreetMap")
        if not res:
            return self.info.config(text="Nenhum resultado encontrado.")
        if len(res) == 1:
            return self.go(res[0])
        self.sug.delete(0, "end")
        for r in res:
            self.sug.insert("end", "  " + r["display_name"][:120])
        self.sug.configure(height=len(res))
        self.sug.pack(fill="x", padx=14, before=self.cv)

    def pick(self, e):
        s = self.sug.curselection()
        if s:
            self.sug.pack_forget()
            self.go(self.results[s[0]])

    def go(self, r):
        self.lat, self.lon = float(r["lat"]), float(r["lon"])
        self.mark = {"lat": self.lat, "lon": self.lon, "name": r["display_name"]}
        bb = r.get("boundingbox")
        z = 15
        if bb:
            span = max(abs(float(bb[1]) - float(bb[0])), abs(float(bb[3]) - float(bb[2])), 1e-5)
            z = max(MIN_Z, min(17, int(math.log2(360 / span)) - 1))
        self.z = z
        self.info.config(text=r["display_name"][:150])
        self.draw()
        self.persist()


if __name__ == "__main__":
    Maps()
