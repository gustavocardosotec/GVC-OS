#!/usr/bin/env python3
"""GVC Tools - QR Code, seletor de cor na tela, contador de texto, UUID/Hash e calculadora elétrica."""
import base64
import colorsys
import hashlib
import math
import os
import re
import struct
import subprocess
import sys
import tkinter as tk
import uuid
import zlib
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

try:
    import qrcode
except ImportError:
    qrcode = None
try:
    from PIL import Image, ImageGrab
except ImportError:
    Image = ImageGrab = None

APP = "gvc-tools"


# ---------- utilidades puras (testáveis) ----------
def write_png(path, matrix, scale=10, border=4):
    """Grava uma matriz booleana como PNG 1-bit/8-bit cinza, sem Pillow."""
    n = len(matrix) + 2 * border
    size = n * scale
    rows = bytearray()
    for y in range(size):
        my = y // scale - border
        rows.append(0)
        line = bytearray()
        for x in range(size):
            mx = x // scale - border
            dark = 0 <= my < len(matrix) and 0 <= mx < len(matrix) and matrix[my][mx]
            line.append(0 if dark else 255)
        rows += line

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def count_text(t):
    words = re.findall(r"\S+", t)
    sentences = [s for s in re.split(r"[.!?…]+\s|[.!?…]+$", t.strip()) if s.strip()] if t.strip() else []
    return dict(chars=len(t), chars_ns=len(re.sub(r"\s", "", t)), words=len(words), lines=(t.count("\n") + 1) if t else 0,
                paragraphs=len([p for p in re.split(r"\n\s*\n", t) if p.strip()]), sentences=len(sentences), bytes=len(t.encode("utf-8")))


def solve_ohm(V=None, I=None, R=None, P=None):
    """Recebe quaisquer duas grandezas e devolve (V, I, R, P)."""
    given = {k: v for k, v in (("V", V), ("I", I), ("R", R), ("P", P)) if v is not None}
    if len(given) != 2:
        raise ValueError("Informe exatamente duas grandezas.")
    if any(v < 0 for v in given.values()):
        raise ValueError("Valores devem ser positivos.")
    k = set(given)
    g = given.get
    if k == {"V", "I"}:
        V, I = g("V"), g("I")
        if I == 0:
            raise ValueError("Corrente zero.")
        R, P = V / I, V * I
    elif k == {"V", "R"}:
        V, R = g("V"), g("R")
        if R == 0:
            raise ValueError("Resistência zero.")
        I, P = V / R, V * V / R
    elif k == {"V", "P"}:
        V, P = g("V"), g("P")
        if V == 0:
            raise ValueError("Tensão zero.")
        I, R = P / V, V * V / P if P else float("inf")
    elif k == {"I", "R"}:
        I, R = g("I"), g("R")
        V, P = I * R, I * I * R
    elif k == {"I", "P"}:
        I, P = g("I"), g("P")
        if I == 0:
            raise ValueError("Corrente zero.")
        V, R = P / I, P / (I * I)
    else:  # R, P
        R, P = g("R"), g("P")
        V, I = math.sqrt(P * R), math.sqrt(P / R) if R else float("inf")
    return V, I, R, P


def eng(v, unit):
    if v == 0 or v == float("inf"):
        return f"{'∞' if v else '0'} {unit}"
    for lim, pre in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n")):
        if abs(v) >= lim:
            return f"{v / lim:.4g} {pre}{unit}"
    return f"{v:.4g} {unit}"


def parallel(rs):
    return 1 / sum(1 / r for r in rs)


def rgb_to_hsl(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return round(h * 360), round(s * 100), round(l * 100)


class Tools:
    def __init__(self):
        self.root = T.setup("GVC Tools", 900, 680, (780, 560))
        self.hist_path = os.path.join(T.data_dir(APP), "colors.json")
        self.colors = T.load_json(self.hist_path, [])
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=14, pady=14)
        self.pages = {}
        for k, t in (("qr", "QR Code"), ("color", "Cores"), ("count", "Contador"), ("hash", "UUID / Hash"), ("ohm", "Elétrica"), ("more", "Mais ferramentas")):
            f = ttk.Frame(nb)
            nb.add(f, text=f"  {t}  ")
            self.pages[k] = f
        self.ui_qr(self.pages["qr"])
        self.ui_color(self.pages["color"])
        self.ui_count(self.pages["count"])
        self.ui_hash(self.pages["hash"])
        self.ui_ohm(self.pages["ohm"])
        self.ui_more(self.pages["more"])
        self.root.mainloop()

    def ui_more(self, page):
        ttk.Label(page, text="Ferramentas do GVC OS", font=T.FONT_B).pack(anchor="w", padx=16, pady=(16, 4))
        ttk.Label(page, text="Utilitários menores ficam reunidos aqui para manter o Menu Iniciar organizado.",
                  style="Muted.TLabel", wraplength=720).pack(anchor="w", padx=16, pady=(0, 10))
        tools = (
            ("Arquivos compactados", "Criar, abrir e extrair arquivos ZIP, TAR, 7Z e RAR.", ["gvc-app", "gvc-files"]),
            ("GVC Backup", "Copiar e restaurar arquivos pessoais.", ["gvc-app", "gvc-backup"]),
            ("GVC Cleaner", "Revisar caches e arquivos temporários antes de removê-los.", ["gvc-app", "gvc-cleaner"]),
            ("GVC Songs", "Organizar e reproduzir músicas locais.", ["gvc-songs"]),
            ("Gravador de voz", "Gravar áudio do microfone.", ["gvc-app", "gvc-gravador-de-voz"]),
            ("Gravador de vídeo", "Gravar a tela ou uma webcam.", ["gvc-app", "gvc-video-recorder"]),
            ("Reprodutor de mídia", "Abrir arquivos de áudio e vídeo.", ["gvc-app", "gvc-media-player"]),
        )
        for name, description, command in tools:
            row = ttk.Frame(page)
            row.pack(fill="x", padx=16, pady=4)
            info = ttk.Frame(row)
            info.pack(side="left", fill="x", expand=True)
            ttk.Label(info, text=name, font=T.FONT_B).pack(anchor="w")
            ttk.Label(info, text=description, style="Muted.TLabel", wraplength=600).pack(anchor="w")
            T.Button(row, "Abrir", lambda cmd=command: self.launch_tool(cmd), width=88).pack(side="right", padx=(8, 0))

    def launch_tool(self, command):
        try:
            subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as exc:
            T.toast(self.root, f"Não foi possível abrir: {exc}")

    def copy(self, s, msg="Copiado"):
        self.root.clipboard_clear()
        self.root.clipboard_append(s)
        self.root.update()
        T.toast(self.root, msg)

    # ---------- QR ----------
    def ui_qr(self, p):
        ttk.Label(p, text="Texto ou link para o QR Code").pack(anchor="w", padx=16, pady=(16, 4))
        self.qr_t = T.text_widget(p, height=4)
        self.qr_t.pack(fill="x", padx=16)
        self.qr_t.bind("<KeyRelease>", lambda e: self.make_qr())
        row = ttk.Frame(p)
        row.pack(fill="x", padx=16, pady=8)
        ttk.Label(row, text="Correção de erros").pack(side="left")
        self.qr_ec = ttk.Combobox(row, state="readonly", width=14, values=["Baixa (7%)", "Média (15%)", "Alta (25%)", "Máxima (30%)"])
        self.qr_ec.set("Média (15%)")
        self.qr_ec.pack(side="left", padx=8)
        self.qr_ec.bind("<<ComboboxSelected>>", lambda e: self.make_qr())
        T.Button(row, "Salvar PNG", self.save_qr, "primary", width=100, height=30).pack(side="right")
        self.qr_cv = tk.Canvas(p, bg="white", height=330, highlightthickness=1, highlightbackground=C["border"])
        self.qr_cv.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.qr_cv.bind("<Configure>", lambda e: self.make_qr())
        self.qr_msg = ttk.Label(p, text="" if qrcode else "Instale a biblioteca: sudo apt install python3-qrcode", foreground=C["warn"])
        self.qr_msg.pack(anchor="w", padx=16, pady=(0, 10))
        self.matrix = None

    def make_qr(self):
        c = self.qr_cv
        c.delete("all")
        txt = self.qr_t.get("1.0", "end-1c")
        self.matrix = None
        if not qrcode or not txt.strip():
            return
        ec = {"Baixa": qrcode.constants.ERROR_CORRECT_L, "Média": qrcode.constants.ERROR_CORRECT_M,
              "Alta": qrcode.constants.ERROR_CORRECT_Q, "Máxima": qrcode.constants.ERROR_CORRECT_H}[self.qr_ec.get().split()[0]]
        try:
            q = qrcode.QRCode(error_correction=ec, border=0)
            q.add_data(txt)
            q.make(fit=True)
            self.matrix = q.get_matrix()
        except Exception as ex:
            return self.qr_msg.config(text=f"Texto grande demais para QR: {ex}")
        self.qr_msg.config(text="")
        n = len(self.matrix)
        w, h = c.winfo_width(), c.winfo_height()
        s = max(1, min(w, h) // (n + 4))
        ox, oy = (w - n * s) // 2, (h - n * s) // 2
        for y, row in enumerate(self.matrix):
            for x, v in enumerate(row):
                if v:
                    c.create_rectangle(ox + x * s, oy + y * s, ox + (x + 1) * s, oy + (y + 1) * s, fill="black", outline="")

    def save_qr(self):
        if not self.matrix:
            return T.toast(self.root, "Digite um texto primeiro")
        f = filedialog.asksaveasfilename(parent=self.root, defaultextension=".png", initialfile="qrcode.png", filetypes=[("PNG", "*.png")])
        if f:
            write_png(f, self.matrix, scale=12)
            T.toast(self.root, "✓ QR Code salvo")

    # ---------- cores ----------
    def ui_color(self, p):
        top = ttk.Frame(p)
        top.pack(fill="x", padx=16, pady=16)
        T.Button(top, "🎯 Escolher cor da tela", self.pick_screen, "primary", width=190, height=38).pack(side="left")
        ttk.Label(top, text="Clique em qualquer pixel da tela (Esc cancela)" + ("" if Image else " — requer python3-pil"), style="Muted.TLabel").pack(side="left", padx=12)
        box = tk.Frame(p, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        box.pack(fill="x", padx=16)
        self.swatch = tk.Frame(box, bg="#2563EB", width=130, height=130)
        self.swatch.pack(side="left", padx=16, pady=16)
        self.swatch.pack_propagate(False)
        info = tk.Frame(box, bg=C["surface"])
        info.pack(side="left", fill="x", expand=True)
        self.cvals = {}
        for k in ("HEX", "RGB", "HSL", "CSS"):
            r = tk.Frame(info, bg=C["surface"])
            r.pack(fill="x", pady=3, padx=6)
            tk.Label(r, text=k, bg=C["surface"], fg=C["muted"], width=5, anchor="w").pack(side="left")
            e = ttk.Entry(r, width=30, font=T.MONO)
            e.pack(side="left")
            T.Button(r, "Copiar", lambda e=e: self.copy(e.get()), width=64, height=26).pack(side="left", padx=6)
            self.cvals[k] = e
        ttk.Label(p, text="Histórico", font=T.FONT_B).pack(anchor="w", padx=16, pady=(16, 4))
        self.hist_f = tk.Frame(p, bg=C["bg"])
        self.hist_f.pack(fill="x", padx=16)
        self.set_color("#2563EB", add=False)

    def set_color(self, hexs, add=True):
        hexs = hexs.upper()
        r, g, b = (int(hexs[i:i + 2], 16) for i in (1, 3, 5))
        h, s, l = rgb_to_hsl(r, g, b)
        self.swatch.config(bg=hexs)
        for k, v in (("HEX", hexs), ("RGB", f"rgb({r}, {g}, {b})"), ("HSL", f"hsl({h}, {s}%, {l}%)"), ("CSS", f"color: {hexs};")):
            self.cvals[k].delete(0, "end")
            self.cvals[k].insert(0, v)
        if add:
            if hexs in self.colors:
                self.colors.remove(hexs)
            self.colors.insert(0, hexs)
            self.colors = self.colors[:24]
            T.save_json(self.hist_path, self.colors)
        for w in self.hist_f.winfo_children():
            w.destroy()
        for c in self.colors:
            s = tk.Label(self.hist_f, bg=c, width=4, height=2, cursor="hand2", highlightthickness=1, highlightbackground=C["border"])
            s.pack(side="left", padx=2, pady=2)
            s.bind("<Button-1>", lambda e, c=c: self.set_color(c, add=False))

    def pick_screen(self):
        if Image is None:
            return T.toast(self.root, "Instale python3-pil")
        self.root.withdraw()
        self.root.after(250, self._pick)

    def _pick(self):
        shot = ImageGrab.grab().convert("RGB")
        top = tk.Toplevel(self.root)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.geometry(f"{shot.width}x{shot.height}+0+0")
        cv = tk.Canvas(top, width=shot.width, height=shot.height, highlightthickness=0, cursor="crosshair")
        cv.pack()
        bg = tk.PhotoImage(data=b"P6 %d %d 255\n" % shot.size + shot.tobytes(), format="PPM")
        cv.create_image(0, 0, image=bg, anchor="nw")
        top.bg = bg
        lens = {"img": None}

        def move(e):
            cv.delete("lens")
            r = 8
            box = (max(0, e.x - r), max(0, e.y - r), min(shot.width, e.x + r + 1), min(shot.height, e.y + r + 1))
            crop = shot.crop(box).resize(((box[2] - box[0]) * 10, (box[3] - box[1]) * 10), Image.NEAREST)
            lens["img"] = tk.PhotoImage(data=b"P6 %d %d 255\n" % crop.size + crop.tobytes(), format="PPM")
            lx, ly = e.x + 24, e.y + 24
            if lx + crop.width > shot.width:
                lx = e.x - 24 - crop.width
            if ly + crop.height + 24 > shot.height:
                ly = e.y - 24 - crop.height - 24
            cv.create_image(lx, ly, image=lens["img"], anchor="nw", tags="lens")
            cv.create_rectangle(lx, ly, lx + crop.width, ly + crop.height, outline="white", width=2, tags="lens")
            cx, cy = lx + (e.x - box[0]) * 10, ly + (e.y - box[1]) * 10
            cv.create_rectangle(cx, cy, cx + 10, cy + 10, outline="black", width=2, tags="lens")
            px = shot.getpixel((min(e.x, shot.width - 1), min(e.y, shot.height - 1)))
            cv.create_text(lx, ly + crop.height + 4, anchor="nw", text="#%02X%02X%02X" % px, fill="white", font=T.FONT_B, tags="lens")

        def click(e):
            px = shot.getpixel((min(e.x, shot.width - 1), min(e.y, shot.height - 1)))
            top.destroy()
            self.root.deiconify()
            self.set_color("#%02X%02X%02X" % px)
            self.copy("#%02X%02X%02X" % px, "Cor copiada")

        def cancel(e=None):
            top.destroy()
            self.root.deiconify()
        cv.bind("<Motion>", move)
        cv.bind("<Button-1>", click)
        top.bind("<Escape>", cancel)
        top.focus_force()

    # ---------- contador ----------
    def ui_count(self, p):
        self.ct = T.text_widget(p, height=12)
        self.ct.pack(fill="both", expand=True, padx=16, pady=16)
        self.ct.bind("<KeyRelease>", lambda e: self.update_count())
        g = ttk.Frame(p)
        g.pack(fill="x", padx=16, pady=(0, 16))
        self.cl = {}
        for i, (k, lab) in enumerate((("chars", "Caracteres"), ("chars_ns", "Sem espaços"), ("words", "Palavras"), ("lines", "Linhas"),
                                      ("paragraphs", "Parágrafos"), ("sentences", "Frases"), ("bytes", "Bytes (UTF-8)"))):
            f = tk.Frame(g, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.grid(row=0, column=i, sticky="nsew", padx=3)
            g.columnconfigure(i, weight=1, uniform="c")
            v = tk.Label(f, text="0", bg=C["surface"], fg=C["fg"], font=("Inter", 18, "bold"))
            v.pack(pady=(8, 0))
            tk.Label(f, text=lab, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(pady=(0, 8))
            self.cl[k] = v
        self.read_l = ttk.Label(p, text="", style="Muted.TLabel")
        self.read_l.pack(anchor="w", padx=16, pady=(0, 10))

    def update_count(self):
        r = count_text(self.ct.get("1.0", "end-1c"))
        for k, v in r.items():
            self.cl[k].config(text=f"{v:,}".replace(",", "."))
        self.read_l.config(text=f"Tempo de leitura estimado: {max(1, round(r['words'] / 200 * 60))} s" if r["words"] else "")

    # ---------- UUID / Hash ----------
    def ui_hash(self, p):
        a = tk.Frame(p, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        a.pack(fill="x", padx=16, pady=(16, 8))
        tk.Label(a, text="UUID", bg=C["surface"], fg=C["fg"], font=T.FONT_B).pack(anchor="w", padx=14, pady=(10, 0))
        row = tk.Frame(a, bg=C["surface"])
        row.pack(fill="x", padx=14, pady=10)
        self.uv = ttk.Combobox(row, state="readonly", width=12, values=["UUID v4", "UUID v1", "UUID v5 (nome)"])
        self.uv.set("UUID v4")
        self.uv.pack(side="left")
        self.un = ttk.Entry(row, width=20)
        self.un.pack(side="left", padx=6)
        self.uo = ttk.Entry(row, width=40, font=T.MONO)
        self.uo.pack(side="left", padx=6)
        T.Button(row, "Gerar", self.gen_uuid, "primary", width=64, height=28).pack(side="left")
        T.Button(row, "Copiar", lambda: self.copy(self.uo.get()), width=64, height=28).pack(side="left", padx=4)
        self.gen_uuid()

        b = tk.Frame(p, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        b.pack(fill="both", expand=True, padx=16, pady=8)
        tk.Label(b, text="Hash de texto ou arquivo", bg=C["surface"], fg=C["fg"], font=T.FONT_B).pack(anchor="w", padx=14, pady=(10, 0))
        self.ht = T.text_widget(b, height=4)
        self.ht.pack(fill="x", padx=14, pady=8)
        self.ht.bind("<KeyRelease>", lambda e: self.hash_text())
        bf = tk.Frame(b, bg=C["surface"])
        bf.pack(fill="x", padx=14)
        T.Button(bf, "Escolher arquivo...", self.hash_file, width=140, height=28).pack(side="left")
        self.hsrc = tk.Label(bf, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S)
        self.hsrc.pack(side="left", padx=10)
        self.hout = {}
        for algo in ("MD5", "SHA1", "SHA256", "SHA512", "BASE64"):
            r = tk.Frame(b, bg=C["surface"])
            r.pack(fill="x", padx=14, pady=3)
            tk.Label(r, text=algo, bg=C["surface"], fg=C["muted"], width=8, anchor="w").pack(side="left")
            e = ttk.Entry(r, font=T.MONO)
            e.pack(side="left", fill="x", expand=True)
            T.Button(r, "Copiar", lambda e=e: self.copy(e.get()), width=64, height=26).pack(side="left", padx=6)
            self.hout[algo] = e

    def gen_uuid(self):
        k = self.uv.get()
        u = uuid.uuid1() if k == "UUID v1" else uuid.uuid5(uuid.NAMESPACE_DNS, self.un.get() or "gvc-os") if "v5" in k else uuid.uuid4()
        self.uo.delete(0, "end")
        self.uo.insert(0, str(u))

    def show_hashes(self, data, b64=True):
        for algo, fn in (("MD5", hashlib.md5), ("SHA1", hashlib.sha1), ("SHA256", hashlib.sha256), ("SHA512", hashlib.sha512)):
            self.hout[algo].delete(0, "end")
            self.hout[algo].insert(0, fn(data).hexdigest())
        self.hout["BASE64"].delete(0, "end")
        if b64 and len(data) < 200000:
            self.hout["BASE64"].insert(0, base64.b64encode(data).decode())

    def hash_text(self):
        self.hsrc.config(text="")
        self.show_hashes(self.ht.get("1.0", "end-1c").encode())

    def hash_file(self):
        f = filedialog.askopenfilename(parent=self.root)
        if not f:
            return
        hs = {n: fn() for n, fn in (("MD5", hashlib.md5), ("SHA1", hashlib.sha1), ("SHA256", hashlib.sha256), ("SHA512", hashlib.sha512))}
        with open(f, "rb") as fh:
            while chunk := fh.read(1 << 20):
                for h in hs.values():
                    h.update(chunk)
        for n, h in hs.items():
            self.hout[n].delete(0, "end")
            self.hout[n].insert(0, h.hexdigest())
        self.hout["BASE64"].delete(0, "end")
        self.hsrc.config(text=os.path.basename(f))

    # ---------- elétrica ----------
    def ui_ohm(self, p):
        ttk.Label(p, text="Lei de Ohm e potência — preencha DUAS grandezas", font=T.FONT_B).pack(anchor="w", padx=16, pady=(16, 8))
        g = ttk.Frame(p)
        g.pack(fill="x", padx=16)
        self.oe, self.ou = {}, {}
        units = {"V": ("Tensão", ["V", "mV", "kV"]), "I": ("Corrente", ["A", "mA", "µA"]),
                 "R": ("Resistência", ["Ω", "kΩ", "MΩ", "mΩ"]), "P": ("Potência", ["W", "mW", "kW"])}
        for i, (k, (lab, us)) in enumerate(units.items()):
            ttk.Label(g, text=f"{lab} ({k})").grid(row=0, column=i, sticky="w", padx=6)
            e = ttk.Entry(g, width=12, font=("Inter", 12))
            e.grid(row=1, column=i, padx=6, pady=2)
            u = ttk.Combobox(g, state="readonly", values=us, width=6)
            u.set(us[0])
            u.grid(row=2, column=i, padx=6)
            self.oe[k], self.ou[k] = e, u
        bf = ttk.Frame(p)
        bf.pack(anchor="w", padx=16, pady=12)
        T.Button(bf, "Calcular", self.calc_ohm, "primary", width=100).pack(side="left")
        T.Button(bf, "Limpar", self.clear_ohm, width=80).pack(side="left", padx=6)
        self.ores = tk.Label(p, text="", bg=C["bg"], fg=C["fg"], font=("Inter", 13, "bold"), justify="left", anchor="w")
        self.ores.pack(fill="x", padx=16)
        ttk.Separator(p).pack(fill="x", padx=16, pady=14)
        ttk.Label(p, text="Resistores em série / paralelo (valores em Ω separados por vírgula ou espaço)", font=T.FONT_B).pack(anchor="w", padx=16)
        row = ttk.Frame(p)
        row.pack(fill="x", padx=16, pady=8)
        self.rs = ttk.Entry(row, width=36, font=("Inter", 12))
        self.rs.insert(0, "100, 220, 330")
        self.rs.pack(side="left")
        T.Button(row, "Calcular", self.calc_rs, width=90, height=30).pack(side="left", padx=8)
        self.rres = tk.Label(p, text="", bg=C["bg"], fg=C["fg"], font=("Inter", 12), justify="left", anchor="w")
        self.rres.pack(fill="x", padx=16)

    FACT = {"V": 1, "mV": 1e-3, "kV": 1e3, "A": 1, "mA": 1e-3, "µA": 1e-6, "Ω": 1, "kΩ": 1e3, "MΩ": 1e6, "mΩ": 1e-3,
            "W": 1, "mW": 1e-3, "kW": 1e3}

    def calc_ohm(self):
        vals = {}
        try:
            for k, e in self.oe.items():
                s = e.get().strip().replace(",", ".")
                if s:
                    vals[k] = float(s) * self.FACT[self.ou[k].get()]
            V, I, R, P = solve_ohm(**vals)
        except ValueError as ex:
            return self.ores.config(text=str(ex) if "grandeza" in str(ex) or "zero" in str(ex) or "positivos" in str(ex) else "Valor numérico inválido.", fg=C["danger"])
        self.ores.config(text=f"Tensão  {eng(V, 'V')}      Corrente  {eng(I, 'A')}\nResistência  {eng(R, 'Ω')}      Potência  {eng(P, 'W')}", fg=C["fg"])

    def clear_ohm(self):
        for e in self.oe.values():
            e.delete(0, "end")
        self.ores.config(text="")

    def calc_rs(self):
        try:
            rs = [float(x) for x in re.split(r"[,\s;]+", self.rs.get().strip().replace(",", " ")) if x]
            assert rs and all(r > 0 for r in rs)
        except Exception:
            return self.rres.config(text="Informe valores positivos.", fg=C["danger"])
        self.rres.config(text=f"Série: {eng(sum(rs), 'Ω')}\nParalelo: {eng(parallel(rs), 'Ω')}", fg=C["fg"])


if __name__ == "__main__":
    Tools()
