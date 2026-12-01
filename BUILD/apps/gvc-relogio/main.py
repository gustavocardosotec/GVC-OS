#!/usr/bin/env python3
"""GVC Relógio - hora local/mundial, alarmes, cronômetro com voltas e temporizador com alerta sonoro."""
import datetime as dt
import math
import os
import shutil
import struct
import subprocess
import sys
import time
import tkinter as tk
import uuid
import wave
from tkinter import ttk
from zoneinfo import ZoneInfo, available_timezones

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-relogio"
DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
DEFAULT_ZONES = ["America/Sao_Paulo", "America/New_York", "Europe/London", "Europe/Lisbon", "Asia/Tokyo"]
PLAYERS = [c for c in (["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]) if shutil.which(c[0])]


def beep_file():
    p = os.path.join(T.data_dir(APP), "beep.wav")
    if not os.path.exists(p):
        rate, frames = 22050, bytearray()
        for rep in range(3):
            for i in range(int(rate * 0.18)):
                env = min(1, i / 400, (int(rate * 0.18) - i) / 400)
                frames += struct.pack("<h", int(12000 * env * math.sin(2 * math.pi * 1000 * i / rate)))
            frames += b"\x00\x00" * int(rate * 0.1)
        with wave.open(p, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(bytes(frames))
    return p


class Clock:
    def __init__(self):
        self.root = T.setup("GVC Relógio", 760, 640, (640, 540))
        self.path = os.path.join(T.data_dir(APP), "data.json")
        self.d = T.load_json(self.path, {"zones": DEFAULT_ZONES, "alarms": []})
        self.all_zones = sorted(available_timezones())
        # cronômetro
        self.sw_run, self.sw_t0, self.sw_acc, self.laps = False, 0, 0, []
        # temporizador
        self.tm_run, self.tm_end, self.tm_left, self.tm_total = False, 0, 0, 0
        self.ring_proc = None
        self.ring_job = None
        self._build()
        self.tick()
        self.root.mainloop()

    def _build(self):
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=14, pady=14)
        self.f = {}
        for k, t in (("world", "Relógio"), ("alarm", "Alarmes"), ("sw", "Cronômetro"), ("tm", "Temporizador")):
            fr = ttk.Frame(nb)
            nb.add(fr, text=f"  {t}  ")
            self.f[k] = fr
        self.ui_world(self.f["world"])
        self.ui_alarm(self.f["alarm"])
        self.ui_sw(self.f["sw"])
        self.ui_tm(self.f["tm"])

    # ---------- relógio ----------
    def ui_world(self, p):
        self.face = tk.Canvas(p, width=230, height=230, bg=C["bg"], highlightthickness=0)
        self.face.pack(pady=(10, 0))
        self.dig = tk.Label(p, text="", bg=C["bg"], fg=C["fg"], font=("Inter", 30, "bold"))
        self.dig.pack()
        self.dt = tk.Label(p, text="", bg=C["bg"], fg=C["muted"], font=("Inter", 11))
        self.dt.pack(pady=(0, 8))
        bar = ttk.Frame(p)
        bar.pack(fill="x", padx=16)
        self.zcb = ttk.Combobox(bar, values=self.all_zones, width=30)
        self.zcb.set("America/Argentina/Buenos_Aires")
        self.zcb.pack(side="left")
        T.Button(bar, "Adicionar fuso", self.add_zone, width=110, height=28).pack(side="left", padx=6)
        self.zbox = ttk.Frame(p)
        self.zbox.pack(fill="both", expand=True, padx=16, pady=8)
        self.zrows = {}
        self.fill_zones()

    def fill_zones(self):
        for w in self.zbox.winfo_children():
            w.destroy()
        self.zrows = {}
        for z in self.d["zones"]:
            f = tk.Frame(self.zbox, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.pack(fill="x", pady=3)
            tk.Label(f, text=z.split("/")[-1].replace("_", " "), bg=C["surface"], fg=C["fg"], font=T.FONT_B, width=22, anchor="w").pack(side="left", padx=12, pady=8)
            sub = tk.Label(f, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, width=18, anchor="w")
            sub.pack(side="left")
            x = tk.Label(f, text="✕", bg=C["surface"], fg=C["muted"], cursor="hand2")
            x.pack(side="right", padx=10)
            x.bind("<Button-1>", lambda e, z=z: self.rm_zone(z))
            tm = tk.Label(f, text="", bg=C["surface"], fg=C["fg"], font=("Inter", 16, "bold"))
            tm.pack(side="right", padx=8)
            self.zrows[z] = (tm, sub)

    def add_zone(self):
        z = self.zcb.get().strip()
        if z in self.all_zones and z not in self.d["zones"]:
            self.d["zones"].append(z)
            self.save()
            self.fill_zones()

    def rm_zone(self, z):
        self.d["zones"].remove(z)
        self.save()
        self.fill_zones()

    def draw_face(self, now):
        c = self.face
        c.delete("all")
        cx = cy = 115
        c.create_oval(8, 8, 222, 222, fill=C["surface"], outline=C["border"], width=2)
        for i in range(60):
            a = math.radians(i * 6)
            r1 = 100 if i % 5 == 0 else 106
            c.create_line(cx + r1 * math.sin(a), cy - r1 * math.cos(a), cx + 110 * math.sin(a), cy - 110 * math.cos(a),
                          fill=C["fg"] if i % 5 == 0 else C["muted"], width=2 if i % 5 == 0 else 1)
        h, m, s = now.hour % 12 + now.minute / 60, now.minute + now.second / 60, now.second + now.microsecond / 1e6
        for val, per, ln, w, col in ((h, 12, 58, 5, C["fg"]), (m, 60, 82, 3, C["fg"]), (s, 60, 92, 1, C["accent"])):
            a = math.radians(val / per * 360)
            c.create_line(cx, cy, cx + ln * math.sin(a), cy - ln * math.cos(a), fill=col, width=w, capstyle="round")
        c.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill=C["accent"], outline="")

    # ---------- alarmes ----------
    def ui_alarm(self, p):
        bar = ttk.Frame(p)
        bar.pack(fill="x", padx=16, pady=14)
        ttk.Label(bar, text="Hora").pack(side="left")
        self.ah = ttk.Spinbox(bar, from_=0, to=23, width=3, format="%02.0f", wrap=True)
        self.am = ttk.Spinbox(bar, from_=0, to=59, width=3, format="%02.0f", wrap=True)
        self.ah.set("07")
        self.am.set("00")
        self.ah.pack(side="left", padx=(6, 2))
        ttk.Label(bar, text=":").pack(side="left")
        self.am.pack(side="left", padx=2)
        self.alabel = ttk.Entry(bar, width=22)
        self.alabel.insert(0, "Alarme")
        self.alabel.pack(side="left", padx=10)
        T.Button(bar, "Adicionar", self.add_alarm, "primary", width=90, height=30).pack(side="left")
        dr = ttk.Frame(p)
        dr.pack(fill="x", padx=16)
        ttk.Label(dr, text="Repetir:", style="Muted.TLabel").pack(side="left")
        self.adays = []
        for i, n in enumerate(DIAS):
            v = tk.BooleanVar()
            ttk.Checkbutton(dr, text=n, variable=v).pack(side="left", padx=4)
            self.adays.append(v)
        self.albox = ttk.Frame(p)
        self.albox.pack(fill="both", expand=True, padx=16, pady=12)
        self.fill_alarms()

    def fill_alarms(self):
        for w in self.albox.winfo_children():
            w.destroy()
        if not self.d["alarms"]:
            ttk.Label(self.albox, text="Nenhum alarme definido.", style="Muted.TLabel").pack(pady=30)
        for a in sorted(self.d["alarms"], key=lambda a: a["time"]):
            f = tk.Frame(self.albox, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.pack(fill="x", pady=3)
            tk.Label(f, text=a["time"], bg=C["surface"], fg=C["fg"] if a["on"] else C["muted"], font=("Inter", 22, "bold")).pack(side="left", padx=14, pady=6)
            days = ", ".join(DIAS[i] for i in a["days"]) if a["days"] else "Uma vez"
            tk.Label(f, text=f"{a['label']}\n{days}", bg=C["surface"], fg=C["muted"], justify="left", font=T.FONT_S).pack(side="left")
            T.Button(f, "Excluir", lambda a=a: self.del_alarm(a), "danger", width=70, height=26).pack(side="right", padx=10)
            T.Button(f, "Ativo" if a["on"] else "Inativo", lambda a=a: self.toggle_alarm(a), "primary" if a["on"] else "ghost", width=70, height=26).pack(side="right")

    def add_alarm(self):
        try:
            h, m = int(float(self.ah.get())), int(float(self.am.get()))
            assert 0 <= h < 24 and 0 <= m < 60
        except Exception:
            return
        self.d["alarms"].append(dict(id=uuid.uuid4().hex, time=f"{h:02d}:{m:02d}", label=self.alabel.get().strip() or "Alarme",
                                     days=[i for i, v in enumerate(self.adays) if v.get()], on=True, last=""))
        self.save()
        self.fill_alarms()

    def toggle_alarm(self, a):
        a["on"] = not a["on"]
        self.save()
        self.fill_alarms()

    def del_alarm(self, a):
        self.d["alarms"].remove(a)
        self.save()
        self.fill_alarms()

    def check_alarms(self, now):
        key = now.strftime("%Y-%m-%d %H:%M")
        for a in self.d["alarms"]:
            if a["on"] and a["time"] == now.strftime("%H:%M") and a.get("last") != key and (not a["days"] or now.weekday() in a["days"]):
                a["last"] = key
                if not a["days"]:
                    a["on"] = False
                self.save()
                self.fill_alarms()
                self.alert(f"⏰ {a['label']}", a["time"])

    # ---------- cronômetro ----------
    def ui_sw(self, p):
        self.sw_l = tk.Label(p, text="00:00.00", bg=C["bg"], fg=C["fg"], font=("Inter", 54, "bold"))
        self.sw_l.pack(pady=(30, 14))
        bf = ttk.Frame(p)
        bf.pack()
        self.sw_b = T.Button(bf, "Iniciar", self.sw_toggle, "primary", width=100, height=38)
        self.sw_b.pack(side="left", padx=5)
        T.Button(bf, "Volta", self.sw_lap, width=90, height=38).pack(side="left", padx=5)
        T.Button(bf, "Zerar", self.sw_reset, "danger", width=90, height=38).pack(side="left", padx=5)
        self.lap_tv = ttk.Treeview(p, columns=("lap", "split", "total"), show="headings", height=8)
        for c, t in (("lap", "Volta"), ("split", "Tempo da volta"), ("total", "Total")):
            self.lap_tv.heading(c, text=t)
            self.lap_tv.column(c, width=100, anchor="center")
        self.lap_tv.pack(fill="both", expand=True, padx=40, pady=16)

    @staticmethod
    def fmt_sw(t):
        return f"{int(t // 60):02d}:{int(t % 60):02d}.{int(t * 100 % 100):02d}"

    def sw_now(self):
        return self.sw_acc + (time.time() - self.sw_t0 if self.sw_run else 0)

    def sw_toggle(self):
        if self.sw_run:
            self.sw_acc += time.time() - self.sw_t0
            self.sw_run = False
            self.sw_b.set_text("Continuar")
        else:
            self.sw_t0, self.sw_run = time.time(), True
            self.sw_b.set_text("Pausar")

    def sw_lap(self):
        t = self.sw_now()
        if t <= 0:
            return
        prev = self.laps[-1] if self.laps else 0
        self.laps.append(t)
        self.lap_tv.insert("", 0, values=(len(self.laps), self.fmt_sw(t - prev), self.fmt_sw(t)))

    def sw_reset(self):
        self.sw_run, self.sw_acc, self.laps = False, 0, []
        self.sw_b.set_text("Iniciar")
        self.sw_l.config(text="00:00.00")
        self.lap_tv.delete(*self.lap_tv.get_children())

    # ---------- temporizador ----------
    def ui_tm(self, p):
        self.tm_l = tk.Label(p, text="00:05:00", bg=C["bg"], fg=C["fg"], font=("Inter", 54, "bold"))
        self.tm_l.pack(pady=(30, 8))
        self.tm_bar = ttk.Progressbar(p, maximum=1000, length=420)
        self.tm_bar.pack()
        row = ttk.Frame(p)
        row.pack(pady=16)
        self.tm_e = []
        for lab, v, mx in (("h", "00", 99), ("min", "05", 59), ("s", "00", 59)):
            sp = ttk.Spinbox(row, from_=0, to=mx, width=4, format="%02.0f", wrap=True, font=("Inter", 16))
            sp.set(v)
            sp.pack(side="left")
            ttk.Label(row, text=lab).pack(side="left", padx=(2, 12))
            self.tm_e.append(sp)
        pr = ttk.Frame(p)
        pr.pack()
        for lab, s in (("1 min", 60), ("5 min", 300), ("10 min", 600), ("25 min", 1500), ("1 h", 3600)):
            T.Button(pr, lab, lambda s=s: self.tm_preset(s), width=64, height=28).pack(side="left", padx=3)
        bf = ttk.Frame(p)
        bf.pack(pady=18)
        self.tm_b = T.Button(bf, "Iniciar", self.tm_toggle, "primary", width=110, height=38)
        self.tm_b.pack(side="left", padx=5)
        T.Button(bf, "Cancelar", self.tm_cancel, "danger", width=110, height=38).pack(side="left", padx=5)

    def tm_preset(self, s):
        for sp, v in zip(self.tm_e, (s // 3600, s % 3600 // 60, s % 60)):
            sp.set(f"{v:02d}")
        if not self.tm_run:
            self.tm_left = 0
            self.tm_l.config(text=f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}")

    def tm_toggle(self):
        if self.tm_run:
            self.tm_left = max(0, self.tm_end - time.time())
            self.tm_run = False
            self.tm_b.set_text("Continuar")
            return
        if self.tm_left <= 0:
            try:
                h, m, s = (int(float(e.get())) for e in self.tm_e)
            except ValueError:
                return
            self.tm_left = self.tm_total = h * 3600 + m * 60 + s
        if self.tm_left <= 0:
            return
        self.tm_end = time.time() + self.tm_left
        self.tm_run = True
        self.tm_b.set_text("Pausar")

    def tm_cancel(self):
        self.tm_run, self.tm_left = False, 0
        self.tm_b.set_text("Iniciar")
        self.tm_bar["value"] = 0
        self.stop_ring()

    # ---------- alerta sonoro ----------
    def alert(self, title, sub=""):
        self.start_ring()
        w = tk.Toplevel(self.root)
        w.title("GVC Relógio")
        w.configure(bg=C["bg"])
        w.geometry("340x170")
        w.attributes("-topmost", True)
        tk.Label(w, text=title, bg=C["bg"], fg=C["fg"], font=("Inter", 18, "bold"), wraplength=300).pack(pady=(26, 4))
        tk.Label(w, text=sub, bg=C["bg"], fg=C["muted"]).pack()

        def close():
            self.stop_ring()
            w.destroy()
        T.Button(w, "Parar", close, "primary", width=100).pack(pady=18)
        w.protocol("WM_DELETE_WINDOW", close)

    def start_ring(self):
        self.stop_ring()
        n = [0]

        def ring():
            if n[0] >= 30:
                return self.stop_ring()
            n[0] += 1
            if PLAYERS:
                self.ring_proc = subprocess.Popen(PLAYERS[0] + [beep_file()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                self.root.bell()
            self.ring_job = self.root.after(1500, ring)
        ring()

    def stop_ring(self):
        if self.ring_job:
            self.root.after_cancel(self.ring_job)
            self.ring_job = None
        if self.ring_proc and self.ring_proc.poll() is None:
            self.ring_proc.terminate()

    # ---------- loop ----------
    def save(self):
        T.save_json(self.path, self.d)

    def tick(self):
        now = dt.datetime.now()
        self.draw_face(now)
        self.dig.config(text=now.strftime("%H:%M:%S"))
        self.dt.config(text=f"{DIAS[now.weekday()]}, {now:%d/%m/%Y}")
        for z, (tm, sub) in self.zrows.items():
            try:
                zn = dt.datetime.now(ZoneInfo(z))
                tm.config(text=zn.strftime("%H:%M"))
                diff = (zn.utcoffset() - now.astimezone().utcoffset()).total_seconds() / 3600
                sub.config(text=("hoje" if zn.date() == now.date() else "amanhã" if zn.date() > now.date() else "ontem") +
                                (f", {diff:+g}h" if diff else ", mesmo horário"))
            except Exception:
                tm.config(text="--:--")
        if now.second == 0 or now.microsecond < 120000:
            self.check_alarms(now)
        if self.sw_run:
            self.sw_l.config(text=self.fmt_sw(self.sw_now()))
        if self.tm_run:
            left = self.tm_end - time.time()
            if left <= 0:
                self.tm_run, self.tm_left = False, 0
                self.tm_b.set_text("Iniciar")
                self.tm_l.config(text="00:00:00")
                self.tm_bar["value"] = 1000
                self.alert("⏳ Tempo esgotado!", "O temporizador chegou a zero.")
            else:
                s = math.ceil(left)
                self.tm_l.config(text=f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}")
                self.tm_bar["value"] = (1 - left / self.tm_total) * 1000 if self.tm_total else 0
        self.root.after(100, self.tick)


if __name__ == "__main__":
    Clock()
