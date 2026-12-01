#!/usr/bin/env python3
"""GVC Paint - desenho e anotação rápida: pincel, formas, texto, borracha, balde, cores e salvar PNG/JPG."""
import os
import sys
import tkinter as tk
from tkinter import colorchooser, filedialog, simpledialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None

APP = "gvc-paint"
PALETTE = ["#000000", "#FFFFFF", "#6B7280", "#DC2626", "#F59E0B", "#FACC15", "#22C55E", "#14B8A6",
           "#2563EB", "#7C3AED", "#EC4899", "#92400E"]
TOOLS = [("brush", "🖌", "Pincel"), ("eraser", "🧽", "Borracha"), ("line", "╱", "Linha"), ("rect", "▭", "Retângulo"),
         ("oval", "◯", "Elipse"), ("arrow", "➜", "Seta"), ("text", "T", "Texto"), ("fill", "🪣", "Balde")]


def find_font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


class Paint:
    def __init__(self):
        self.root = T.setup("GVC Paint", 1100, 740, (800, 560))
        if Image is None:
            tk.Label(self.root, text="Instale o Pillow:\n\nsudo apt install python3-pil", bg=C["bg"], fg=C["danger"],
                     font=("Inter", 14)).pack(expand=True)
            return self.root.mainloop()
        self.W, self.H = 900, 600
        self.base = Image.new("RGB", (self.W, self.H), "white")
        self.ops, self.undo, self.redo = [], [], []
        self.tool, self.color, self.size, self.fillshape = "brush", "#000000", 4, False
        self.cur, self.start, self.photo, self.file = None, None, None, None
        self._build()
        self.redraw()
        self.root.bind("<Control-z>", lambda e: self.do_undo())
        self.root.bind("<Control-y>", lambda e: self.do_redo())
        self.root.bind("<Control-s>", lambda e: self.save())
        self.root.mainloop()

    def _build(self):
        r = self.root
        bar = ttk.Frame(r)
        bar.pack(fill="x", padx=12, pady=(10, 4))
        T.Button(bar, "Novo", self.new, width=60).pack(side="left", padx=2)
        T.Button(bar, "Abrir", self.open, width=60).pack(side="left", padx=2)
        T.Button(bar, "Salvar", self.save, "primary", width=70).pack(side="left", padx=2)
        T.Button(bar, "↶", self.do_undo, width=36).pack(side="left", padx=(14, 2))
        T.Button(bar, "↷", self.do_redo, width=36).pack(side="left", padx=2)
        T.Button(bar, "Redimensionar", self.resize, width=110).pack(side="left", padx=(14, 2))
        T.Button(bar, "Limpar", self.clear, "danger", width=64).pack(side="left", padx=2)
        self.info = ttk.Label(bar, text="", style="Muted.TLabel")
        self.info.pack(side="right")

        main = ttk.Frame(r)
        main.pack(fill="both", expand=True, padx=12, pady=4)
        tools = ttk.Frame(main, width=64)
        tools.pack(side="left", fill="y", padx=(0, 8))
        self.tbtn = {}
        for k, ic, tip in TOOLS:
            b = T.Button(tools, ic, lambda k=k: self.set_tool(k), "primary" if k == self.tool else "ghost", width=48, height=40)
            b.pack(pady=2)
            self.tbtn[k] = b
        ttk.Label(tools, text="Espessura", style="Muted.TLabel").pack(pady=(12, 0))
        self.sz = tk.Scale(tools, from_=1, to=40, orient="vertical", showvalue=True, bg=C["bg"], fg=C["fg"],
                           troughcolor=C["border"], highlightthickness=0, length=140, command=lambda v: setattr(self, "size", int(v)))
        self.sz.set(self.size)
        self.sz.pack()
        self.fv = tk.BooleanVar()
        ttk.Checkbutton(tools, text="Preencher", variable=self.fv, command=lambda: setattr(self, "fillshape", self.fv.get())).pack(pady=6)

        wrap = tk.Frame(main, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        wrap.pack(side="left", fill="both", expand=True)
        self.cv = tk.Canvas(wrap, bg="#8B97B1", highlightthickness=0, cursor="crosshair")
        xs = ttk.Scrollbar(wrap, orient="horizontal", command=self.cv.xview)
        ys = ttk.Scrollbar(wrap, orient="vertical", command=self.cv.yview)
        self.cv.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        xs.pack(side="bottom", fill="x")
        ys.pack(side="right", fill="y")
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<ButtonPress-1>", self.press)
        self.cv.bind("<B1-Motion>", self.drag)
        self.cv.bind("<ButtonRelease-1>", self.release)
        self.cv.bind("<Motion>", lambda e: self.info.config(text=f"{int(self.cv.canvasx(e.x)) - 10}, {int(self.cv.canvasy(e.y)) - 10}  •  {self.W}×{self.H}"))

        pal = ttk.Frame(r)
        pal.pack(fill="x", padx=12, pady=(4, 10))
        self.cur_sw = tk.Label(pal, bg=self.color, width=4, height=2, relief="flat", highlightthickness=2, highlightbackground=C["accent"])
        self.cur_sw.pack(side="left", padx=(0, 12))
        for c in PALETTE:
            s = tk.Label(pal, bg=c, width=3, height=1, cursor="hand2", highlightthickness=1, highlightbackground=C["border"])
            s.pack(side="left", padx=2)
            s.bind("<Button-1>", lambda e, c=c: self.set_color(c))
        T.Button(pal, "Mais cores...", self.pick_color, width=100).pack(side="left", padx=12)

    # ---------- estado ----------
    def set_tool(self, k):
        self.tool = k
        for n, b in self.tbtn.items():
            b.kind = "primary" if n == k else "ghost"
            b._draw(False)
        self.cv.config(cursor="xterm" if k == "text" else "crosshair")

    def set_color(self, c):
        self.color = c
        self.cur_sw.config(bg=c)

    def pick_color(self):
        c = colorchooser.askcolor(color=self.color, parent=self.root)[1]
        if c:
            self.set_color(c)

    def snapshot(self):
        self.undo.append((self.base, list(self.ops)))
        self.undo = self.undo[-60:]
        self.redo.clear()

    def do_undo(self):
        if self.undo:
            self.redo.append((self.base, list(self.ops)))
            self.base, self.ops = self.undo.pop()
            self.W, self.H = self.base.size
            self.redraw()

    def do_redo(self):
        if self.redo:
            self.undo.append((self.base, list(self.ops)))
            self.base, self.ops = self.redo.pop()
            self.W, self.H = self.base.size
            self.redraw()

    # ---------- renderização ----------
    def render_pil(self, ops=None):
        im = self.base.copy()
        d = ImageDraw.Draw(im)
        for op in (self.ops if ops is None else ops):
            self.draw_op(d, op)
        return im

    def draw_op(self, d, op):
        k, col, w = op["k"], op["c"], op["w"]
        if k in ("brush", "eraser"):
            pts = op["p"]
            if len(pts) == 1:
                x, y = pts[0]
                d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=col)
            else:
                d.line(pts, fill=col, width=w, joint="curve")
                for x, y in (pts[0], pts[-1]):
                    d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=col)
        else:
            (x1, y1), (x2, y2) = op["p"]
            if k == "line":
                d.line([x1, y1, x2, y2], fill=col, width=w)
            elif k == "rect":
                d.rectangle([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)], outline=col, width=w, fill=col if op["f"] else None)
            elif k == "oval":
                d.ellipse([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)], outline=col, width=w, fill=col if op["f"] else None)
            elif k == "arrow":
                import math
                d.line([x1, y1, x2, y2], fill=col, width=w)
                a = math.atan2(y2 - y1, x2 - x1)
                L = max(12, w * 4)
                d.polygon([(x2, y2), (x2 - L * math.cos(a - .45), y2 - L * math.sin(a - .45)),
                           (x2 - L * math.cos(a + .45), y2 - L * math.sin(a + .45))], fill=col)
            elif k == "text":
                d.text((x1, y1), op["t"], fill=col, font=find_font(op["fs"]))

    def redraw(self):
        c = self.cv
        c.delete("all")
        c.create_rectangle(12, 12, self.W + 12, self.H + 12, fill="#00000033", outline="")
        self.photo = self.pil_photo(self.base)
        c.create_image(10, 10, image=self.photo, anchor="nw")
        for op in self.ops:
            self.canvas_op(op)
        c.configure(scrollregion=(0, 0, self.W + 20, self.H + 20))

    @staticmethod
    def pil_photo(im):
        im = im.convert("RGB")
        return tk.PhotoImage(data=b"P6 %d %d 255\n" % im.size + im.tobytes(), format="PPM")

    def canvas_op(self, op, tag="op"):
        k, col, w, c = op["k"], op["c"], op["w"], self.cv
        o = 10
        if k in ("brush", "eraser"):
            pts = [(x + o, y + o) for x, y in op["p"]]
            if len(pts) == 1:
                x, y = pts[0]
                return c.create_oval(x - w / 2, y - w / 2, x + w / 2, y + w / 2, fill=col, outline=col, tags=tag)
            return c.create_line(*[v for p in pts for v in p], fill=col, width=w, capstyle="round", joinstyle="round", tags=tag)
        (x1, y1), (x2, y2) = op["p"]
        x1, y1, x2, y2 = x1 + o, y1 + o, x2 + o, y2 + o
        if k == "line":
            c.create_line(x1, y1, x2, y2, fill=col, width=w, capstyle="round", tags=tag)
        elif k == "arrow":
            c.create_line(x1, y1, x2, y2, fill=col, width=w, arrow="last", arrowshape=(max(12, w * 4),) * 2 + (max(5, w * 2),), tags=tag)
        elif k == "rect":
            c.create_rectangle(x1, y1, x2, y2, outline=col, width=w, fill=col if op["f"] else "", tags=tag)
        elif k == "oval":
            c.create_oval(x1, y1, x2, y2, outline=col, width=w, fill=col if op["f"] else "", tags=tag)
        elif k == "text":
            c.create_text(x1, y1, text=op["t"], fill=col, anchor="nw", font=("Inter", -op["fs"]), tags=tag)

    # ---------- mouse ----------
    def pos(self, e):
        return int(self.cv.canvasx(e.x)) - 10, int(self.cv.canvasy(e.y)) - 10

    def press(self, e):
        x, y = self.pos(e)
        col = "#FFFFFF" if self.tool == "eraser" else self.color
        if self.tool == "text":
            t = simpledialog.askstring("Texto", "Digite o texto:", parent=self.root)
            if t:
                self.snapshot()
                self.ops.append(dict(k="text", c=col, w=1, p=[(x, y), (x, y)], t=t, fs=max(12, self.size * 4), f=False))
                self.redraw()
            return
        if self.tool == "fill":
            self.snapshot()
            im = self.render_pil()
            rgb = tuple(int(self.color[i:i + 2], 16) for i in (1, 3, 5))
            if 0 <= x < self.W and 0 <= y < self.H:
                ImageDraw.floodfill(im, (x, y), rgb, thresh=30)
            self.base, self.ops = im, []
            return self.redraw()
        self.start = (x, y)
        self.cur = dict(k=self.tool, c=col, w=self.size, f=self.fillshape,
                        p=[(x, y)] if self.tool in ("brush", "eraser") else [(x, y), (x, y)])
        self.cv.delete("preview")

    def drag(self, e):
        if not self.cur:
            return
        x, y = self.pos(e)
        if self.cur["k"] in ("brush", "eraser"):
            self.cur["p"].append((x, y))
            p = self.cur["p"]
            self.cv.create_line(p[-2][0] + 10, p[-2][1] + 10, x + 10, y + 10, fill=self.cur["c"], width=self.cur["w"],
                                capstyle="round", tags="preview")
        else:
            self.cur["p"] = [self.start, (x, y)]
            self.cv.delete("preview")
            self.canvas_op(self.cur, "preview")

    def release(self, e):
        if not self.cur:
            return
        self.snapshot()
        self.ops.append(self.cur)
        self.cur = None
        self.cv.delete("preview")
        self.redraw()

    # ---------- arquivo ----------
    def new(self):
        d = simpledialog.askstring("Novo", "Tamanho (largura x altura):", initialvalue=f"{self.W}x{self.H}", parent=self.root)
        try:
            w, h = (int(v) for v in d.lower().split("x"))
            assert 16 <= w <= 8000 and 16 <= h <= 8000
        except Exception:
            return
        self.snapshot()
        self.W, self.H = w, h
        self.base, self.ops, self.file = Image.new("RGB", (w, h), "white"), [], None
        self.redraw()

    def clear(self):
        self.snapshot()
        self.base, self.ops = Image.new("RGB", (self.W, self.H), "white"), []
        self.redraw()

    def resize(self):
        d = simpledialog.askstring("Redimensionar", "Novo tamanho (LxA). Prefixo * para escalar a imagem:\nex.: 1280x720  ou  *800x600",
                                   initialvalue=f"{self.W}x{self.H}", parent=self.root)
        if not d:
            return
        try:
            scale = d.startswith("*")
            w, h = (int(v) for v in d.lstrip("*").lower().split("x"))
            assert 16 <= w <= 8000 and 16 <= h <= 8000
        except Exception:
            return
        self.snapshot()
        im = self.render_pil()
        if scale:
            im = im.resize((w, h), Image.LANCZOS)
        else:
            n = Image.new("RGB", (w, h), "white")
            n.paste(im, (0, 0))
            im = n
        self.base, self.ops, self.W, self.H = im, [], w, h
        self.redraw()

    def open(self):
        f = filedialog.askopenfilename(parent=self.root, filetypes=[("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"), ("Todos", "*")])
        if f:
            try:
                im = Image.open(f).convert("RGB")
            except Exception as ex:
                return self.info.config(text=f"Erro: {ex}")
            self.snapshot()
            self.base, self.ops, self.file = im, [], f
            self.W, self.H = im.size
            self.redraw()

    def save(self):
        f = filedialog.asksaveasfilename(parent=self.root, defaultextension=".png", initialfile=os.path.basename(self.file or "desenho.png"),
                                         initialdir=os.path.expanduser("~/Imagens") if os.path.isdir(os.path.expanduser("~/Imagens")) else os.path.expanduser("~"),
                                         filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg")])
        if f:
            im = self.render_pil()
            try:
                im.save(f, quality=92) if f.lower().endswith((".jpg", ".jpeg")) else im.save(f)
                self.file = f
                T.toast(self.root, "✓ Salvo")
            except Exception as ex:
                self.info.config(text=f"Erro: {ex}")


if __name__ == "__main__":
    Paint()
