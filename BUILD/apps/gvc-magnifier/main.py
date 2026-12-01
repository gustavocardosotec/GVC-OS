#!/usr/bin/env python3
"""GVC Magnifier - lupa de tela em tempo real que segue o cursor."""
import os
import sys
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

try:
    from PIL import Image, ImageGrab
except ImportError:
    Image = ImageGrab = None

APP = "gvc-magnifier"
ZOOMS = [1.5, 2, 3, 4, 6, 8]


class Magnifier:
    def __init__(self):
        self.root = T.setup("GVC Magnifier", 380, 400, (340, 380))
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"zoom": 3, "size": 260, "mode": "cursor", "cross": True, "fps": 30})
        self.lens = None
        self.img = None
        self.running = False
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if Image is None:
            self.msg.config(text="Instale Pillow: sudo apt install python3-pil", foreground=C["danger"])
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Magnifier", "Lupa em tempo real ao redor do cursor").pack(anchor="w", padx=20, pady=(16, 10))
        f = ttk.Frame(r)
        f.pack(fill="x", padx=20)

        ttk.Label(f, text="Zoom").grid(row=0, column=0, sticky="w")
        self.zoom = tk.DoubleVar(value=self.cfg["zoom"])
        self.zl = ttk.Label(f, text="", font=T.FONT_B)
        self.zl.grid(row=0, column=1, sticky="e")
        tk.Scale(f, from_=1.5, to=8, resolution=0.5, orient="horizontal", variable=self.zoom, showvalue=False,
                 bg=C["bg"], fg=C["fg"], troughcolor=C["border"], highlightthickness=0, activebackground=C["accent"],
                 command=lambda v: self.upd()).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        ttk.Label(f, text="Tamanho da lente").grid(row=2, column=0, sticky="w")
        self.size = tk.IntVar(value=self.cfg["size"])
        self.sl = ttk.Label(f, text="", font=T.FONT_B)
        self.sl.grid(row=2, column=1, sticky="e")
        tk.Scale(f, from_=140, to=600, resolution=20, orient="horizontal", variable=self.size, showvalue=False,
                 bg=C["bg"], fg=C["fg"], troughcolor=C["border"], highlightthickness=0, activebackground=C["accent"],
                 command=lambda v: self.upd()).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        f.columnconfigure(0, weight=1)

        ttk.Label(r, text="Modo").pack(anchor="w", padx=20)
        self.mode = tk.StringVar(value=self.cfg["mode"])
        mf = ttk.Frame(r)
        mf.pack(anchor="w", padx=20, pady=4)
        ttk.Radiobutton(mf, text="Lente junto ao cursor", value="cursor", variable=self.mode, command=self.upd).pack(side="left")
        ttk.Radiobutton(mf, text="Painel fixo no canto", value="corner", variable=self.mode, command=self.upd).pack(side="left", padx=12)
        self.cross = tk.BooleanVar(value=self.cfg["cross"])
        ttk.Checkbutton(r, text="Mostrar mira central", variable=self.cross, command=self.upd).pack(anchor="w", padx=20, pady=6)

        self.btn = T.Button(r, "Iniciar lupa", self.toggle, "primary", width=160, height=38)
        self.btn.pack(pady=14)
        self.msg = ttk.Label(r, text="Dica: use a roda do mouse sobre a lente para ajustar o zoom.\nClique na lente para pausar/continuar.",
                             style="Muted.TLabel", justify="center")
        self.msg.pack()
        self.upd()

    def upd(self):
        self.zl.config(text=f"{self.zoom.get():g}×")
        self.sl.config(text=f"{self.size.get()} px")
        self.cfg.update(zoom=self.zoom.get(), size=self.size.get(), mode=self.mode.get(), cross=self.cross.get())
        T.save_json(self.cfg_path, self.cfg)
        if self.lens:
            n = self.size.get()
            self.canvas.config(width=n, height=n)

    def toggle(self):
        if self.running:
            return self.stop()
        if Image is None:
            return
        self.lens = tk.Toplevel(self.root)
        self.lens.overrideredirect(True)
        self.lens.attributes("-topmost", True)
        self.lens.configure(bg=C["accent"])
        n = self.size.get()
        self.canvas = tk.Canvas(self.lens, width=n, height=n, highlightthickness=0, bd=0, bg="black", cursor="none")
        self.canvas.pack(padx=2, pady=2)
        self.canvas.bind("<MouseWheel>", lambda e: self.wheel(1 if e.delta > 0 else -1))
        self.canvas.bind("<Button-4>", lambda e: self.wheel(1))
        self.canvas.bind("<Button-5>", lambda e: self.wheel(-1))
        self.canvas.bind("<Button-1>", lambda e: setattr(self, "paused", not getattr(self, "paused", False)))
        self.paused = False
        self.running = True
        self.btn.set_text("Parar lupa")
        self.loop()

    def wheel(self, d):
        z = max(1.5, min(8, self.zoom.get() + 0.5 * d))
        self.zoom.set(z)
        self.upd()

    def stop(self):
        self.running = False
        if self.lens:
            self.lens.destroy()
            self.lens = None
        self.btn.set_text("Iniciar lupa")

    def close(self):
        self.stop()
        self.root.destroy()

    def loop(self):
        if not self.running:
            return
        t0 = self.root.tk.call("clock", "milliseconds")
        try:
            if not getattr(self, "paused", False):
                self.frame()
        except Exception as ex:
            self.msg.config(text=f"Erro de captura: {ex}")
        dt_ms = int(self.root.tk.call("clock", "milliseconds")) - int(t0)
        self.root.after(max(10, 1000 // max(5, self.cfg.get("fps", 30)) - dt_ms), self.loop)

    def frame(self):
        n, z = self.size.get(), self.zoom.get()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        px, py = self.root.winfo_pointerxy()
        half = int(n / z / 2)
        x1, y1 = max(0, min(sw - 2 * half, px - half)), max(0, min(sh - 2 * half, py - half))
        box = (x1, y1, x1 + 2 * half, y1 + 2 * half)

        # posiciona a lente fora da região capturada
        total = n + 4
        if self.mode.get() == "cursor":
            lx = px + half + 24
            ly = py - total // 2
            if lx + total > sw:
                lx = px - half - 24 - total
        else:
            lx, ly = sw - total - 20, 20
            if px > lx - half - 10 and py < ly + total + half + 10:
                lx = 20
        ly = max(0, min(sh - total, ly))
        self.lens.geometry(f"+{int(lx)}+{int(ly)}")

        shot = ImageGrab.grab(bbox=box)
        shot = shot.resize((n, n), Image.NEAREST if z >= 4 else Image.BILINEAR).convert("RGB")
        data = b"P6 %d %d 255\n" % (n, n) + shot.tobytes()
        self.img = tk.PhotoImage(data=data, format="PPM")
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.img, anchor="nw")
        if self.cross.get():
            c = n // 2
            self.canvas.create_line(c - 10, c, c + 10, c, fill=C["accent"], width=1)
            self.canvas.create_line(c, c - 10, c, c + 10, fill=C["accent"], width=1)


if __name__ == "__main__":
    Magnifier()
