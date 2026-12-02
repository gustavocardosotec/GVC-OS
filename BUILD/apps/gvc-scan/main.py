#!/usr/bin/env python3
"""GVC Scan - digitalização via SANE (scanimage) e conversão rápida de imagens para PDF."""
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

try:
    from PIL import Image
except ImportError:
    Image = None

APP = "gvc-scan"
SCANIMAGE = shutil.which("scanimage")
MODES = {"Cores": "Color", "Tons de cinza": "Gray", "Preto e branco": "Lineart"}
PAGE = {"Área máxima": None, "A4": (210, 297), "Carta": (216, 279), "10×15 cm": (100, 150), "A5": (148, 210)}


def pictures_dir():
    p = os.path.expanduser("~/Pictures")
    return p if os.path.isdir(p) else os.path.expanduser("~")


def pil_photo(im, maxw, maxh):
    im = im.convert("RGB")
    im.thumbnail((maxw, maxh))
    return tk.PhotoImage(data=b"P6 %d %d 255\n" % im.size + im.tobytes(), format="PPM")


class Scan:
    def __init__(self):
        self.root = T.setup("GVC Scan", 1060, 700, (840, 560))
        if Image is None:
            tk.Label(self.root, text="Instale o Pillow:\n\nsudo apt install python3-pil", bg=C["bg"], fg=C["danger"], font=("Inter", 14)).pack(expand=True)
            return self.root.mainloop()
        self.dir = os.path.join(T.data_dir(APP), "pages")
        os.makedirs(self.dir, exist_ok=True)
        self.pages = []           # caminhos de arquivos
        self.devices = []
        self.proc = None
        self.photo = None
        self._build()
        self.detect()
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Scan", "Digitalize documentos e gere PDFs").pack(anchor="w", padx=20, pady=(14, 8))
        body = ttk.Frame(r)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        left = tk.Frame(body, bg=C["surface"], width=290, highlightthickness=1, highlightbackground=C["border"])
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        def lab(t):
            tk.Label(left, text=t, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=16, pady=(10, 0))
        lab("Scanner")
        self.dev = ttk.Combobox(left, state="readonly")
        self.dev.pack(fill="x", padx=16)
        T.Button(left, "Procurar scanners", self.detect, height=26).pack(anchor="w", padx=16, pady=(6, 0))
        lab("Modo")
        self.mode = ttk.Combobox(left, state="readonly", values=list(MODES))
        self.mode.set("Cores")
        self.mode.pack(fill="x", padx=16)
        lab("Resolução (DPI)")
        self.dpi = ttk.Combobox(left, state="readonly", values=["75", "100", "150", "200", "300", "600", "1200"])
        self.dpi.set("200")
        self.dpi.pack(fill="x", padx=16)
        lab("Tamanho da página")
        self.page = ttk.Combobox(left, state="readonly", values=list(PAGE))
        self.page.set("A4")
        self.page.pack(fill="x", padx=16)
        lab("Formato do arquivo")
        self.fmt = ttk.Combobox(left, state="readonly", values=["png", "jpeg", "tiff"])
        self.fmt.set("png")
        self.fmt.pack(fill="x", padx=16)
        self.btn = T.Button(left, "Digitalizar", self.scan, "primary", height=38)
        self.btn.pack(fill="x", padx=16, pady=(18, 4))
        T.Button(left, "Cancelar", self.cancel, "danger", height=28).pack(fill="x", padx=16)
        self.prog = ttk.Progressbar(left, mode="indeterminate")
        self.prog.pack(fill="x", padx=16, pady=10)
        self.msg = tk.Label(left, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, wraplength=250, justify="left")
        self.msg.pack(anchor="w", padx=16)

        mid = ttk.Frame(body)
        mid.pack(side="left", fill="both", expand=True, padx=12)
        self.cv = tk.Canvas(mid, bg="#0B0F19", highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.preview())

        right = ttk.Frame(body, width=250)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        ttk.Label(right, text="Páginas do documento", font=T.FONT_B).pack(anchor="w")
        self.lb = T.listbox(right)
        self.lb.pack(fill="both", expand=True, pady=6)
        self.lb.bind("<<ListboxSelect>>", lambda e: self.preview())
        row = ttk.Frame(right)
        row.pack(fill="x")
        T.Button(row, "▲", lambda: self.move(-1), width=36, height=26).pack(side="left", padx=1)
        T.Button(row, "▼", lambda: self.move(1), width=36, height=26).pack(side="left", padx=1)
        T.Button(row, "↻", self.rotate, width=36, height=26).pack(side="left", padx=1)
        T.Button(row, "Remover", self.remove, "danger", width=70, height=26).pack(side="left", padx=1)
        T.Button(right, "＋ Importar imagens", self.import_imgs, height=28).pack(fill="x", pady=(8, 2))
        T.Button(right, "Exportar PDF", self.export_pdf, "primary", height=34).pack(fill="x", pady=2)
        T.Button(right, "Salvar imagens...", self.save_images, height=28).pack(fill="x", pady=2)

    # ---------- scanners ----------
    def detect(self):
        if not SCANIMAGE:
            self.msg.config(text="SANE não encontrado.\nInstale: sudo apt install sane-utils\n(você ainda pode converter imagens em PDF)", fg=C["warn"])
            return
        self.msg.config(text="Procurando scanners...", fg=C["muted"])

        def work():
            try:
                out = subprocess.run([SCANIMAGE, "-f", "%d|%v %m%n"], capture_output=True, text=True, timeout=40).stdout
            except Exception:
                out = ""
            devs = [l.split("|", 1) for l in out.splitlines() if "|" in l]
            self.root.after(0, self.set_devices, devs)
        threading.Thread(target=work, daemon=True).start()

    def set_devices(self, devs):
        self.devices = devs
        self.dev["values"] = [f"{n}  ({d[:30]})" for d, n in devs]
        if devs:
            self.dev.current(0)
            self.msg.config(text=f"{len(devs)} scanner(s) encontrado(s).", fg=C["ok"])
        else:
            self.dev.set("")
            self.msg.config(text="Nenhum scanner detectado. Verifique cabo/energia e se o usuário está no grupo 'scanner'.", fg=C["warn"])

    # ---------- digitalizar ----------
    def scan(self):
        if self.proc:
            return
        if not self.devices or self.dev.current() < 0:
            return self.msg.config(text="Selecione um scanner.", fg=C["danger"])
        dev = self.devices[self.dev.current()][0]
        fmt = self.fmt.get()
        out = os.path.join(self.dir, f"scan_{dt.datetime.now():%Y%m%d_%H%M%S}.{'jpg' if fmt == 'jpeg' else fmt}")
        cmd = [SCANIMAGE, "-d", dev, f"--format={fmt}", f"--resolution={self.dpi.get()}", f"--mode={MODES[self.mode.get()]}", "-p"]
        sz = PAGE[self.page.get()]
        if sz:
            cmd += ["-x", str(sz[0]), "-y", str(sz[1])]
        self.prog.start(12)
        self.btn.set_text("Digitalizando...")
        self.msg.config(text="Digitalizando, aguarde...", fg=C["muted"])

        def work():
            try:
                with open(out, "wb") as f:
                    self.proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.PIPE, text=True)
                    err = self.proc.communicate(timeout=300)[1]
                rc = self.proc.returncode
            except Exception as ex:
                rc, err = 1, str(ex)
            self.proc = None
            self.root.after(0, self.done, out, rc, err)
        threading.Thread(target=work, daemon=True).start()

    def done(self, out, rc, err):
        self.prog.stop()
        self.btn.set_text("Digitalizar")
        if rc == 0 and os.path.exists(out) and os.path.getsize(out) > 0:
            self.pages.append(out)
            self.refresh(select=len(self.pages) - 1)
            self.msg.config(text="✓ Página adicionada.", fg=C["ok"])
        else:
            if os.path.exists(out):
                os.remove(out)
            clean = re.sub(r"Progress: [\d.]+%\s*", "", err or "").strip()
            self.msg.config(text=("Cancelado." if rc < 0 else "Erro: " + (clean[-200:] or "falha na digitalização")), fg=C["danger"])

    def cancel(self):
        if self.proc:
            self.proc.terminate()

    # ---------- páginas ----------
    def refresh(self, select=None):
        self.lb.delete(0, "end")
        for i, p in enumerate(self.pages, 1):
            self.lb.insert("end", f"  {i}.  {os.path.basename(p)}")
        if select is not None and self.pages:
            self.lb.selection_clear(0, "end")
            self.lb.selection_set(select)
        self.preview()

    def sel(self):
        s = self.lb.curselection()
        return s[0] if s else None

    def preview(self):
        self.cv.delete("all")
        i = self.sel()
        if i is None:
            self.cv.create_text(self.cv.winfo_width() / 2, self.cv.winfo_height() / 2, text="A pré-visualização aparece aqui",
                                fill=C["muted"], font=("Inter", 12))
            return
        try:
            with Image.open(self.pages[i]) as im:
                self.photo = pil_photo(im, max(self.cv.winfo_width() - 16, 50), max(self.cv.winfo_height() - 16, 50))
        except Exception:
            return
        self.cv.create_image(self.cv.winfo_width() / 2, self.cv.winfo_height() / 2, image=self.photo)

    def move(self, d):
        i = self.sel()
        if i is not None and 0 <= i + d < len(self.pages):
            self.pages[i], self.pages[i + d] = self.pages[i + d], self.pages[i]
            self.refresh(i + d)

    def rotate(self):
        i = self.sel()
        if i is not None:
            with Image.open(self.pages[i]) as im:
                r = im.rotate(-90, expand=True)
            r.save(self.pages[i])
            self.preview()

    def remove(self):
        i = self.sel()
        if i is not None:
            p = self.pages.pop(i)
            if os.path.dirname(p) == self.dir:
                try:
                    os.remove(p)
                except OSError:
                    pass
            self.refresh(min(i, len(self.pages) - 1) if self.pages else None)

    def import_imgs(self):
        fs = filedialog.askopenfilenames(parent=self.root, initialdir=pictures_dir(),
                                         filetypes=[("Imagens", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp"), ("Todos", "*")])
        for f in fs:
            self.pages.append(f)
        self.refresh(len(self.pages) - 1 if fs else None)

    def export_pdf(self):
        if not self.pages:
            return self.msg.config(text="Adicione páginas primeiro.", fg=C["danger"])
        f = filedialog.asksaveasfilename(parent=self.root, defaultextension=".pdf", initialfile=f"documento_{dt.datetime.now():%Y%m%d_%H%M}.pdf",
                                         initialdir=os.path.expanduser("~/Documentos") if os.path.isdir(os.path.expanduser("~/Documentos")) else os.path.expanduser("~"),
                                         filetypes=[("PDF", "*.pdf")])
        if not f:
            return
        try:
            ims = []
            for p in self.pages:
                im = Image.open(p)
                if im.mode in ("RGBA", "P", "LA"):
                    bg = Image.new("RGB", im.size, "white")
                    bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[-1])
                    im = bg
                ims.append(im.convert("RGB") if im.mode != "L" else im)
            res = float(self.dpi.get())
            ims[0].save(f, "PDF", save_all=True, append_images=ims[1:], resolution=res)
            self.msg.config(text=f"✓ PDF salvo ({len(ims)} página(s)).", fg=C["ok"])
        except Exception as ex:
            self.msg.config(text=f"Erro ao gerar PDF: {ex}", fg=C["danger"])

    def save_images(self):
        i = self.sel()
        if i is None:
            return self.msg.config(text="Selecione uma página.", fg=C["danger"])
        f = filedialog.asksaveasfilename(parent=self.root, initialdir=pictures_dir(), initialfile=os.path.basename(self.pages[i]),
                                         defaultextension=".png", filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("TIFF", "*.tif")])
        if f:
            with Image.open(self.pages[i]) as im:
                im.convert("RGB").save(f) if f.lower().endswith((".jpg", ".jpeg")) else im.save(f)
            self.msg.config(text="✓ Imagem salva.", fg=C["ok"])


if __name__ == "__main__":
    Scan()
