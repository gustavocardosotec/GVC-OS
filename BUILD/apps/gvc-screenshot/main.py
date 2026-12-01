#!/usr/bin/env python3
"""GVC Screenshot - captura de tela inteira, janela ativa ou área, com atraso e salvamento em ~/Imagens."""
import datetime as dt
import io
import os
import re
import shutil
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

try:
    from PIL import Image, ImageGrab
except ImportError:
    Image = None

APP = "gvc-screenshot"


def pictures_dir():
    try:
        out = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True, timeout=3).stdout.strip()
        if out and out != os.path.expanduser("~"):
            return out
    except Exception:
        pass
    p = os.path.expanduser("~/Imagens")
    return p if os.path.isdir(p) else os.path.expanduser("~/Pictures") if os.path.isdir(os.path.expanduser("~/Pictures")) else p


def active_window_box():
    """Retorna (x, y, w, h) da janela ativa via xdotool, ou None."""
    if not shutil.which("xdotool"):
        return None
    try:
        out = subprocess.run(["xdotool", "getactivewindow", "getwindowgeometry", "--shell"], capture_output=True, text=True, timeout=3).stdout
        v = {k: int(n) for k, n in re.findall(r"(X|Y|WIDTH|HEIGHT)=(-?\d+)", out)}
        return v["X"], v["Y"], v["WIDTH"], v["HEIGHT"]
    except Exception:
        return None


def copy_to_clipboard(im):
    if not shutil.which("xclip"):
        return False
    buf = io.BytesIO()
    im.save(buf, "PNG")
    subprocess.run(["xclip", "-selection", "clipboard", "-t", "image/png"], input=buf.getvalue())
    return True


class Shot:
    def __init__(self):
        self.root = T.setup("GVC Screenshot", 640, 560, (560, 480))
        if Image is None:
            tk.Label(self.root, text="Instale o Pillow:\n\nsudo apt install python3-pil", bg=C["bg"], fg=C["danger"], font=("Inter", 14)).pack(expand=True)
            return self.root.mainloop()
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"delay": 0, "copy": True, "dir": ""})
        self.dir = self.cfg["dir"] or pictures_dir()
        self.last = None
        self.photo = None
        self._build()
        self.root.bind("<Escape>", lambda e: None)
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Screenshot", "Capture sua tela rapidamente").pack(anchor="w", padx=20, pady=(16, 10))
        row = ttk.Frame(r)
        row.pack(fill="x", padx=20)
        for i, (ic, t, cmd) in enumerate((("🖥", "Tela inteira", lambda: self.go("full")),
                                          ("🪟", "Janela ativa", lambda: self.go("window")),
                                          ("✂️", "Selecionar área", lambda: self.go("area")))):
            f = tk.Frame(row, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"], cursor="hand2")
            f.grid(row=0, column=i, sticky="nsew", padx=5)
            row.columnconfigure(i, weight=1, uniform="b")
            l1 = tk.Label(f, text=ic, bg=C["surface"], font=("Inter", 26))
            l2 = tk.Label(f, text=t, bg=C["surface"], fg=C["fg"], font=T.FONT_B)
            l1.pack(pady=(16, 2))
            l2.pack(pady=(0, 14))
            for w in (f, l1, l2):
                w.bind("<Button-1>", lambda e, c=cmd: c())
                w.bind("<Enter>", lambda e, f=f, a=l1, b=l2: [x.config(bg=C["hover"]) for x in (f, a, b)])
                w.bind("<Leave>", lambda e, f=f, a=l1, b=l2: [x.config(bg=C["surface"]) for x in (f, a, b)])

        opt = ttk.Frame(r)
        opt.pack(fill="x", padx=20, pady=14)
        ttk.Label(opt, text="Atraso").pack(side="left")
        self.delay = ttk.Spinbox(opt, from_=0, to=60, width=4)
        self.delay.set(self.cfg["delay"])
        self.delay.pack(side="left", padx=6)
        ttk.Label(opt, text="segundos").pack(side="left")
        self.cp = tk.BooleanVar(value=self.cfg["copy"])
        ttk.Checkbutton(opt, text="Copiar para a área de transferência", variable=self.cp).pack(side="left", padx=20)
        dr = ttk.Frame(r)
        dr.pack(fill="x", padx=20)
        ttk.Label(dr, text="Salvar em:").pack(side="left")
        self.dlabel = ttk.Label(dr, text=self.dir, style="Muted.TLabel")
        self.dlabel.pack(side="left", padx=8)
        T.Button(dr, "Alterar", self.change_dir, height=26, width=70).pack(side="right")

        self.prev = tk.Canvas(r, bg="#0B0F19", highlightthickness=1, highlightbackground=C["border"])
        self.prev.pack(fill="both", expand=True, padx=20, pady=14)
        self.prev.create_text(10, 10, anchor="nw", text="A última captura aparece aqui", fill=C["muted"])
        self.prev.bind("<Configure>", lambda e: self.show_prev())
        bf = ttk.Frame(r)
        bf.pack(fill="x", padx=20, pady=(0, 6))
        T.Button(bf, "Salvar como...", self.save_as, width=110).pack(side="left")
        T.Button(bf, "Copiar", self.copy_last, width=70).pack(side="left", padx=6)
        T.Button(bf, "Abrir pasta", self.open_dir, width=100).pack(side="left")
        self.msg = ttk.Label(r, text="", style="Muted.TLabel")
        self.msg.pack(anchor="w", padx=20, pady=(2, 12))

    def change_dir(self):
        d = filedialog.askdirectory(parent=self.root, initialdir=self.dir)
        if d:
            self.dir = d
            self.dlabel.config(text=d)

    def persist(self):
        try:
            self.cfg.update(delay=int(float(self.delay.get())), copy=self.cp.get(), dir=self.dir)
        except ValueError:
            pass
        T.save_json(self.cfg_path, self.cfg)

    # ---------- captura ----------
    def go(self, mode):
        self.persist()
        try:
            delay = max(0, int(float(self.delay.get())))
        except ValueError:
            delay = 0
        self.root.withdraw()
        self.count(delay, mode)

    def count(self, n, mode):
        if n > 0:
            self.msg_overlay(n)
            return self.root.after(1000, lambda: self.count(n - 1, mode))
        self.close_overlay()
        self.root.after(350, lambda: self.capture(mode))

    def msg_overlay(self, n):
        self.close_overlay()
        o = self.ov = tk.Toplevel(self.root)
        o.overrideredirect(True)
        o.attributes("-topmost", True)
        o.configure(bg=C["accent"])
        tk.Label(o, text=f"  {n}  ", bg=C["accent"], fg="white", font=("Inter", 36, "bold")).pack()
        o.geometry(f"+{self.root.winfo_screenwidth() - 140}+30")

    def close_overlay(self):
        if getattr(self, "ov", None):
            self.ov.destroy()
            self.ov = None

    def capture(self, mode):
        try:
            shot = ImageGrab.grab()
        except Exception as ex:
            self.root.deiconify()
            return self.msg.config(text=f"Falha na captura: {ex}")
        if mode == "full":
            return self.finish(shot)
        if mode == "window":
            box = active_window_box()
            if not box:
                self.root.deiconify()
                return self.msg.config(text="Para capturar a janela ativa instale o xdotool: sudo apt install xdotool")
            x, y, w, h = box
            return self.finish(shot.crop((max(0, x), max(0, y), min(shot.width, x + w), min(shot.height, y + h))))
        self.select_area(shot)

    def select_area(self, shot):
        top = tk.Toplevel(self.root)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.geometry(f"{shot.width}x{shot.height}+0+0")
        cv = tk.Canvas(top, width=shot.width, height=shot.height, highlightthickness=0, cursor="crosshair")
        cv.pack()
        dim = Image.eval(shot.convert("RGB"), lambda v: int(v * 0.55))
        bg = tk.PhotoImage(data=b"P6 %d %d 255\n" % dim.size + dim.tobytes(), format="PPM")
        bright = tk.PhotoImage(data=b"P6 %d %d 255\n" % shot.size + shot.convert("RGB").tobytes(), format="PPM")
        cv.create_image(0, 0, image=bg, anchor="nw")
        cv.create_text(shot.width // 2, 40, text="Arraste para selecionar a área  •  Esc cancela", fill="white", font=("Inter", 14, "bold"))
        st = {"x": 0, "y": 0, "sel": None, "img": None}

        def press(e):
            st["x"], st["y"] = e.x, e.y

        def drag(e):
            x1, y1, x2, y2 = min(st["x"], e.x), min(st["y"], e.y), max(st["x"], e.x), max(st["y"], e.y)
            cv.delete("sel")
            if x2 - x1 > 1 and y2 - y1 > 1:
                sub = tk.PhotoImage(width=x2 - x1, height=y2 - y1)
                sub.tk.call(sub, "copy", bright, "-from", x1, y1, x2, y2)
                st["img"] = sub
                cv.create_image(x1, y1, image=sub, anchor="nw", tags="sel")
            cv.create_rectangle(x1, y1, x2, y2, outline=C["accent_h"], width=2, tags="sel")
            cv.create_text(x1 + 4, max(10, y1 - 12), anchor="w", text=f"{x2 - x1} × {y2 - y1}", fill="white", font=T.FONT_B, tags="sel")

        def release(e):
            x1, y1, x2, y2 = min(st["x"], e.x), min(st["y"], e.y), max(st["x"], e.x), max(st["y"], e.y)
            top.destroy()
            if x2 - x1 < 3 or y2 - y1 < 3:
                self.root.deiconify()
                return self.msg.config(text="Seleção cancelada.")
            self.finish(shot.crop((x1, y1, x2, y2)))

        def cancel(e=None):
            top.destroy()
            self.root.deiconify()
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", drag)
        cv.bind("<ButtonRelease-1>", release)
        top.bind("<Escape>", cancel)
        top.focus_force()
        top.bg_refs = (bg, bright)

    def finish(self, im):
        os.makedirs(self.dir, exist_ok=True)
        name = f"Captura_{dt.datetime.now():%Y-%m-%d_%H-%M-%S}.png"
        path = os.path.join(self.dir, name)
        im.convert("RGB").save(path)
        self.last, self.last_path = im, path
        note = f"✓ Salvo em {path}"
        if self.cp.get():
            note += "  •  copiado" if copy_to_clipboard(im) else "  (instale 'xclip' para copiar)"
        self.root.deiconify()
        self.root.lift()
        self.msg.config(text=note)
        self.show_prev()

    def show_prev(self):
        if not self.last:
            return
        self.prev.delete("all")
        im = self.last.convert("RGB")
        im.thumbnail((max(self.prev.winfo_width() - 8, 50), max(self.prev.winfo_height() - 8, 50)))
        self.photo = tk.PhotoImage(data=b"P6 %d %d 255\n" % im.size + im.tobytes(), format="PPM")
        self.prev.create_image(self.prev.winfo_width() / 2, self.prev.winfo_height() / 2, image=self.photo)

    def save_as(self):
        if not self.last:
            return
        f = filedialog.asksaveasfilename(parent=self.root, initialdir=self.dir, initialfile=os.path.basename(self.last_path),
                                         defaultextension=".png", filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg")])
        if f:
            self.last.convert("RGB").save(f)
            self.msg.config(text=f"✓ Salvo em {f}")

    def copy_last(self):
        if self.last:
            self.msg.config(text="✓ Copiado" if copy_to_clipboard(self.last) else "Instale o 'xclip' para copiar imagens.")

    def open_dir(self):
        subprocess.Popen(["xdg-open", self.dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    Shot()
