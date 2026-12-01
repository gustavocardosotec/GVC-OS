#!/usr/bin/env python3
"""GVC Photos - galeria e visualizador de imagens com zoom, rotação, informações e papel de parede."""
import datetime as dt
import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

try:
    from PIL import ExifTags, Image, ImageOps
except ImportError:
    Image = None

APP = "gvc-photos"
EXTS = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff")
THUMB = 140


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def pil_photo(im):
    im = im.convert("RGB")
    return tk.PhotoImage(data=b"P6 %d %d 255\n" % im.size + im.tobytes(), format="PPM")


def set_wallpaper(path):
    """Define o papel de parede em Openbox/X11 (feh, nitrogen, xwallpaper) ou GNOME-like (gsettings)."""
    path = os.path.abspath(path)
    if shutil.which("feh"):
        r = subprocess.run(["feh", "--bg-fill", path], capture_output=True, text=True)
        if r.returncode == 0:
            try:  # persiste para a próxima sessão (~/.fehbg é executado no autostart)
                with open(os.path.expanduser("~/.fehbg"), "w") as f:
                    f.write(f"#!/bin/sh\nfeh --no-fehbg --bg-fill '{path}'\n")
                os.chmod(os.path.expanduser("~/.fehbg"), 0o755)
            except OSError:
                pass
            T.save_json(os.path.join(T.data_dir(APP), "wallpaper.json"), {"path": path})
            return True, "Papel de parede definido (feh)."
        return False, r.stderr.strip()
    if shutil.which("xwallpaper"):
        if subprocess.run(["xwallpaper", "--zoom", path]).returncode == 0:
            return True, "Papel de parede definido (xwallpaper)."
    if shutil.which("gsettings"):
        uri = "file://" + path
        for k in ("picture-uri", "picture-uri-dark"):
            subprocess.run(["gsettings", "set", "org.gnome.desktop.background", k, uri])
        return True, "Papel de parede definido (gsettings)."
    return False, "Instale o 'feh' para definir o papel de parede: sudo apt install feh"


class Photos:
    def __init__(self, start=None):
        self.root = T.setup("GVC Photos", 1100, 740, (760, 520))
        if Image is None:
            tk.Label(self.root, text="Instale o Pillow:\n\nsudo apt install python3-pil", bg=C["bg"], fg=C["danger"],
                     font=("Inter", 14)).pack(expand=True)
            return self.root.mainloop()
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"dir": os.path.expanduser("~/Imagens")})
        self.files, self.idx = [], -1
        self.thumbs, self.im, self.rot, self.zoom, self.fit = {}, None, 0, 1.0, True
        self.off = [0, 0]
        self.drag = None
        self.mode = "grid"
        self._build()
        d = start or self.cfg["dir"]
        if os.path.isfile(d):
            self.load_dir(os.path.dirname(d))
            self.view(self.files.index(d) if d in self.files else 0)
        elif os.path.isdir(d):
            self.load_dir(d)
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=16, pady=(12, 6))
        T.Button(top, "Abrir pasta", self.choose_dir, "primary", width=100).pack(side="left")
        T.Button(top, "Abrir imagem", self.choose_file, width=100).pack(side="left", padx=6)
        self.path_l = ttk.Label(top, text="", style="Muted.TLabel")
        self.path_l.pack(side="left", padx=10)
        self.tools = ttk.Frame(top)
        self.tools.pack(side="right")
        self.stage = ttk.Frame(r)
        self.stage.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        # galeria
        self.gal = tk.Canvas(self.stage, bg=C["bg"], highlightthickness=0)
        self.gsb = ttk.Scrollbar(self.stage, command=self.gal.yview)
        self.gal.configure(yscrollcommand=self.gsb.set)
        self.gal.bind("<Configure>", lambda e: self.layout_grid())
        self.gal.bind("<Button-1>", self.grid_click)
        for ev, d in (("<Button-4>", -2), ("<Button-5>", 2)):
            self.gal.bind(ev, lambda e, d=d: self.gal.yview_scroll(d, "units"))
        self.gal.bind("<MouseWheel>", lambda e: self.gal.yview_scroll(-2 if e.delta > 0 else 2, "units"))
        # visualizador
        self.vw = tk.Canvas(self.stage, bg="#0B0F19", highlightthickness=0)
        self.vw.bind("<Configure>", lambda e: self.render())
        self.vw.bind("<ButtonPress-1>", lambda e: setattr(self, "drag", (e.x, e.y)))
        self.vw.bind("<B1-Motion>", self.pan)
        self.vw.bind("<Double-Button-1>", lambda e: self.set_fit())
        self.vw.bind("<MouseWheel>", lambda e: self.zoom_by(1.15 if e.delta > 0 else 1 / 1.15))
        self.vw.bind("<Button-4>", lambda e: self.zoom_by(1.15))
        self.vw.bind("<Button-5>", lambda e: self.zoom_by(1 / 1.15))
        self.root.bind("<Left>", lambda e: self.step(-1))
        self.root.bind("<Right>", lambda e: self.step(1))
        self.root.bind("<Escape>", lambda e: self.show_grid())
        self.root.bind("<plus>", lambda e: self.zoom_by(1.2))
        self.root.bind("<minus>", lambda e: self.zoom_by(1 / 1.2))
        self.root.bind("r", lambda e: self.rotate(90))
        self.info_l = tk.Label(r, text="", bg=C["bg"], fg=C["muted"], font=T.FONT_S, anchor="w", justify="left")
        self.info_l.pack(fill="x", padx=18, pady=(0, 10))
        self.show_grid()

    def tool_buttons(self):
        for w in self.tools.winfo_children():
            w.destroy()
        if self.mode == "view":
            for t, cmd, k, w in (("◀", lambda: self.step(-1), "ghost", 36), ("▶", lambda: self.step(1), "ghost", 36),
                                 ("－", lambda: self.zoom_by(1 / 1.2), "ghost", 36), ("＋", lambda: self.zoom_by(1.2), "ghost", 36),
                                 ("Ajustar", self.set_fit, "ghost", 66), ("100%", self.set_100, "ghost", 56),
                                 ("↻", lambda: self.rotate(90), "ghost", 36), ("↺", lambda: self.rotate(-90), "ghost", 36),
                                 ("Salvar rotação", self.save_rot, "ghost", 110), ("🖼 Papel de parede", self.wallpaper, "primary", 150),
                                 ("Galeria", self.show_grid, "ghost", 70)):
                T.Button(self.tools, t, cmd, k, width=w, height=28).pack(side="left", padx=2)

    # ---------- pasta / galeria ----------
    def choose_dir(self):
        d = filedialog.askdirectory(parent=self.root, initialdir=self.cfg["dir"])
        if d:
            self.load_dir(d)
            self.show_grid()

    def choose_file(self):
        f = filedialog.askopenfilename(parent=self.root, initialdir=self.cfg["dir"],
                                       filetypes=[("Imagens", " ".join("*" + e for e in EXTS)), ("Todos", "*")])
        if f:
            self.load_dir(os.path.dirname(f))
            self.view(self.files.index(f))

    def load_dir(self, d):
        self.cfg["dir"] = d
        T.save_json(self.cfg_path, self.cfg)
        self.files = sorted((os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(EXTS)), key=lambda p: p.lower())
        self.thumbs.clear()
        self.path_l.config(text=f"{d}  —  {len(self.files)} imagens")
        self.layout_grid()

    def thumb(self, p):
        if p not in self.thumbs:
            try:
                im = Image.open(p)
                im = ImageOps.exif_transpose(im)
                im.thumbnail((THUMB, THUMB))
                self.thumbs[p] = pil_photo(im)
            except Exception:
                self.thumbs[p] = None
        return self.thumbs[p]

    def layout_grid(self):
        if self.mode != "grid":
            return
        g = self.gal
        g.delete("all")
        w = max(g.winfo_width(), 300)
        cols = max(1, w // (THUMB + 16))
        self.cells = []
        if not self.files:
            g.create_text(w / 2, 120, text="Nenhuma imagem nesta pasta.\nUse “Abrir pasta”.", fill=C["muted"], font=("Inter", 12), justify="center")
        for i, p in enumerate(self.files):
            x, y = 8 + (i % cols) * (THUMB + 16), 8 + (i // cols) * (THUMB + 34)
            self.cells.append((x, y, p))
        g.configure(scrollregion=(0, 0, w, 16 + ((len(self.files) + cols - 1) // cols) * (THUMB + 34)))
        self.draw_visible()
        g.bind("<Motion>", lambda e: None)
        self.gal.after(60, self.poll_scroll)

    def draw_visible(self):
        g = self.gal
        top = g.canvasy(0)
        bot = top + g.winfo_height()
        g.delete("t")
        for i, (x, y, p) in enumerate(self.cells):
            if y + THUMB + 30 < top - 200 or y > bot + 200:
                continue
            g.create_rectangle(x, y, x + THUMB + 8, y + THUMB + 8, fill=C["surface"], outline=C["border"], tags="t")
            ph = self.thumb(p)
            if ph:
                g.create_image(x + 4 + (THUMB - ph.width()) // 2, y + 4 + (THUMB - ph.height()) // 2, image=ph, anchor="nw", tags="t")
            g.create_text(x + 4, y + THUMB + 18, text=os.path.basename(p)[:20], fill=C["muted"], anchor="w", font=T.FONT_S, tags="t")

    def poll_scroll(self):
        if self.mode == "grid":
            cur = self.gal.canvasy(0)
            if getattr(self, "_last_y", None) != cur:
                self._last_y = cur
                self.draw_visible()
            self.gal.after(120, self.poll_scroll)

    def grid_click(self, e):
        x, y = self.gal.canvasx(e.x), self.gal.canvasy(e.y)
        for i, (cx, cy, p) in enumerate(self.cells):
            if cx <= x <= cx + THUMB + 8 and cy <= y <= cy + THUMB + 8:
                return self.view(i)

    def show_grid(self):
        self.mode = "grid"
        self.vw.pack_forget()
        self.gsb.pack(side="right", fill="y")
        self.gal.pack(side="left", fill="both", expand=True)
        self.tool_buttons()
        self.info_l.config(text="Clique em uma imagem para abrir  •  ← → navegar  •  R girar  •  + − zoom")
        self.root.title("GVC Photos")
        self.layout_grid()

    # ---------- visualizador ----------
    def view(self, i):
        if not (0 <= i < len(self.files)):
            return
        self.idx = i
        p = self.files[i]
        try:
            im = Image.open(p)
            im.load()
            self.exif = im.getexif() if hasattr(im, "getexif") else {}
            self.im = ImageOps.exif_transpose(im)
        except Exception as ex:
            self.info_l.config(text=f"Erro ao abrir: {ex}")
            return
        self.rot, self.fit, self.off = 0, True, [0, 0]
        self.mode = "view"
        self.gal.pack_forget()
        self.gsb.pack_forget()
        self.vw.pack(fill="both", expand=True)
        self.tool_buttons()
        self.root.title(f"GVC Photos — {os.path.basename(p)}")
        self.root.update_idletasks()
        self.render()
        self.update_info()

    def step(self, d):
        if self.mode == "view" and self.files:
            self.view((self.idx + d) % len(self.files))

    def cur_img(self):
        return self.im.rotate(-self.rot, expand=True) if self.rot else self.im

    def render(self):
        if self.mode != "view" or self.im is None:
            return
        im = self.cur_img()
        cw, ch = max(self.vw.winfo_width(), 50), max(self.vw.winfo_height(), 50)
        if self.fit:
            self.zoom = min(cw / im.width, ch / im.height, 1.0 if False else 100)
            self.zoom = min(self.zoom, cw / im.width, ch / im.height)
        w, h = max(1, int(im.width * self.zoom)), max(1, int(im.height * self.zoom))
        # recorta a região visível antes de redimensionar para manter leve em zooms altos
        cx, cy = cw / 2 + self.off[0], ch / 2 + self.off[1]
        x0, y0 = cx - w / 2, cy - h / 2
        vx0, vy0 = max(0, -x0), max(0, -y0)
        vx1, vy1 = min(w, cw - x0), min(h, ch - y0)
        self.vw.delete("all")
        if vx1 <= vx0 or vy1 <= vy0:
            return
        sx0, sy0, sx1, sy1 = vx0 / self.zoom, vy0 / self.zoom, vx1 / self.zoom, vy1 / self.zoom
        crop = im.crop((int(sx0), int(sy0), min(im.width, int(sx1) + 1), min(im.height, int(sy1) + 1)))
        tw, th = max(1, int(crop.width * self.zoom)), max(1, int(crop.height * self.zoom))
        crop = crop.resize((tw, th), Image.NEAREST if self.zoom > 3 else Image.BILINEAR if self.zoom > 1 else Image.LANCZOS)
        self.photo = pil_photo(crop)
        self.vw.create_image(x0 + int(sx0) * self.zoom, y0 + int(sy0) * self.zoom, image=self.photo, anchor="nw")
        self.vw.create_text(10, 10, anchor="nw", fill="#FFFFFF99", font=T.FONT_S,
                            text=f"{self.zoom * 100:.0f}%   {self.idx + 1}/{len(self.files)}")

    def zoom_by(self, f):
        if self.mode != "view":
            return
        self.fit = False
        self.zoom = max(0.02, min(32, self.zoom * f))
        self.render()

    def set_fit(self):
        self.fit, self.off = True, [0, 0]
        self.render()

    def set_100(self):
        self.fit, self.zoom, self.off = False, 1.0, [0, 0]
        self.render()

    def pan(self, e):
        if self.drag and not self.fit:
            self.off[0] += e.x - self.drag[0]
            self.off[1] += e.y - self.drag[1]
            self.drag = (e.x, e.y)
            self.render()
        elif self.drag:
            self.drag = (e.x, e.y)

    def rotate(self, d):
        if self.mode == "view":
            self.rot = (self.rot + d) % 360
            self.off = [0, 0]
            self.render()

    def save_rot(self):
        if self.mode != "view" or not self.rot:
            return T.toast(self.root, "Nenhuma rotação para salvar")
        p = self.files[self.idx]
        if not T.confirm(self.root, "Salvar rotação", f"Sobrescrever {os.path.basename(p)} com a imagem girada?"):
            return
        try:
            self.cur_img().save(p)
            self.im, self.rot = self.cur_img(), 0
            self.thumbs.pop(p, None)
            self.render()
            self.update_info()
            T.toast(self.root, "✓ Imagem salva")
        except Exception as ex:
            self.info_l.config(text=f"Erro ao salvar: {ex}")

    def wallpaper(self):
        ok, msg = set_wallpaper(self.files[self.idx])
        T.toast(self.root, ("✓ " if ok else "⚠ ") + msg, 2800)

    def update_info(self):
        p = self.files[self.idx]
        st = os.stat(p)
        parts = [f"{os.path.basename(p)}", f"{self.im.width}×{self.im.height} px", human(st.st_size),
                 f"Modificado {dt.datetime.fromtimestamp(st.st_mtime):%d/%m/%Y %H:%M}", self.im.format or os.path.splitext(p)[1][1:].upper()]
        try:
            tags = {ExifTags.TAGS.get(k, k): v for k, v in self.exif.items()}
            ex = self.exif.get_ifd(0x8769) if hasattr(self.exif, "get_ifd") else {}
            tags.update({ExifTags.TAGS.get(k, k): v for k, v in ex.items()})
            if tags.get("Model"):
                parts.append(f"📷 {str(tags['Model']).strip()}")
            if tags.get("DateTimeOriginal"):
                parts.append(f"Tirada em {tags['DateTimeOriginal']}")
        except Exception:
            pass
        self.info_l.config(text="   •   ".join(parts))


if __name__ == "__main__":
    Photos(sys.argv[1] if len(sys.argv) > 1 else None)
