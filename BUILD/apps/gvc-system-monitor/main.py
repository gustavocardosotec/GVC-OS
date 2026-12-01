#!/usr/bin/env python3
"""GVC System Monitor - CPU, RAM, disco, rede e gráficos em tempo real (lê /proc; sem dependências)."""
import collections
import os
import shutil
import sys
import time
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-system-monitor"
N = 60            # amostras no gráfico (1 por segundo)


def human(n, suffix="B"):
    n = float(n)
    for u in ("", "K", "M", "G", "T"):
        if abs(n) < 1024 or u == "T":
            return f"{n:.0f} {u}{suffix}" if u == "" else f"{n:.1f} {u}{suffix}"
        n /= 1024


def read_cpu():
    """Retorna lista [(total, idle)] — primeiro item é o agregado, depois cada núcleo."""
    out = []
    with open("/proc/stat") as f:
        for l in f:
            if l.startswith("cpu"):
                v = [int(x) for x in l.split()[1:9]]
                out.append((sum(v), v[3] + v[4]))
    return out


def read_mem():
    d = {}
    with open("/proc/meminfo") as f:
        for l in f:
            k, v = l.split(":")
            d[k] = int(v.split()[0]) * 1024
    total = d["MemTotal"]
    avail = d.get("MemAvailable", d["MemFree"])
    return dict(total=total, used=total - avail, cached=d.get("Cached", 0) + d.get("Buffers", 0),
                swap_total=d.get("SwapTotal", 0), swap_used=d.get("SwapTotal", 0) - d.get("SwapFree", 0))


def read_net():
    rx = tx = 0
    with open("/proc/net/dev") as f:
        for l in list(f)[2:]:
            name, data = l.split(":")
            if name.strip() == "lo" or name.strip().startswith(("veth", "docker", "br-")):
                continue
            v = data.split()
            rx += int(v[0])
            tx += int(v[8])
    return rx, tx


def read_disk_io():
    r = w = 0
    try:
        with open("/proc/diskstats") as f:
            for l in f:
                p = l.split()
                name = p[2]
                if (name.startswith(("sd", "vd", "hd")) and not name[-1].isdigit()) or (name.startswith(("nvme", "mmcblk")) and "p" not in name[4:]):
                    r += int(p[5]) * 512
                    w += int(p[9]) * 512
    except OSError:
        pass
    return r, w


def cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            for l in f:
                if l.startswith("model name"):
                    return l.split(":", 1)[1].strip()
    except OSError:
        pass
    return "CPU"


def temperature():
    best = None
    base = "/sys/class/thermal"
    try:
        for z in os.listdir(base):
            if z.startswith("thermal_zone"):
                t = int(open(f"{base}/{z}/temp").read()) / 1000
                if best is None or t > best:
                    best = t
    except (OSError, ValueError):
        pass
    return best


def uptime():
    s = int(float(open("/proc/uptime").read().split()[0]))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    return (f"{d}d " if d else "") + f"{h}h {s // 60}min"


def mounts():
    seen, out = set(), []
    with open("/proc/mounts") as f:
        for l in f:
            dev, mp, fs = l.split()[:3]
            if dev.startswith("/dev/") and not dev.startswith("/dev/loop") and dev not in seen and not mp.startswith(("/snap", "/var/lib/docker")):
                seen.add(dev)
                try:
                    u = shutil.disk_usage(mp)
                    out.append((mp.replace("\\040", " "), dev, u))
                except OSError:
                    pass
    return out


class Graph(tk.Canvas):
    """Gráfico de linha com preenchimento. series: lista de (deque, cor)."""

    def __init__(self, master, series, maxv=None, fmt=lambda v: f"{v:.0f}%", height=130):
        super().__init__(master, height=height, bg=C["surface"], highlightthickness=0)
        self.series, self.maxv, self.fmt = series, maxv, fmt
        self.bind("<Configure>", lambda e: self.draw())

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20:
            return
        top = self.maxv or max(1.0, max((max(s) if s else 0) for s, _ in self.series) * 1.2)
        for i in range(1, 4):
            y = h * i / 4
            self.create_line(0, y, w, y, fill=C["border"], dash=(2, 4))
        for s, col in self.series:
            if len(s) < 2:
                continue
            pts = []
            for i, v in enumerate(s):
                pts += [w - (len(s) - 1 - i) * (w / (N - 1)), h - 4 - min(v / top, 1) * (h - 10)]
            self.create_polygon([pts[0], h] + pts + [pts[-2], h], fill=col, stipple="gray25", outline="")
            self.create_line(*pts, fill=col, width=2)
        self.create_text(w - 6, 6, anchor="ne", text=self.fmt(top), fill=C["muted"], font=T.FONT_S)


class Monitor:
    def __init__(self):
        self.root = T.setup("GVC System Monitor", 1020, 760, (860, 620))
        self.cpu_prev = read_cpu()
        self.net_prev = read_net()
        self.io_prev = read_disk_io()
        self.t_prev = time.time()
        self.h = {k: collections.deque(maxlen=N) for k in ("cpu", "mem", "rx", "tx", "dr", "dw")}
        self.cores = len(self.cpu_prev) - 1
        self._build()
        self.tick()
        self.root.mainloop()

    def card(self, parent, title, row, col, colspan=1):
        f = tk.Frame(parent, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        f.grid(row=row, column=col, columnspan=colspan, sticky="nsew", padx=6, pady=6)
        hd = tk.Frame(f, bg=C["surface"])
        hd.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(hd, text=title, bg=C["surface"], fg=C["muted"], font=T.FONT_B).pack(side="left")
        val = tk.Label(hd, text="", bg=C["surface"], fg=C["fg"], font=("Inter", 16, "bold"))
        val.pack(side="right")
        return f, val

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=20, pady=(14, 0))
        T.header(top, "System Monitor", cpu_model()).pack(side="left")
        self.up = ttk.Label(top, text="", style="Muted.TLabel")
        self.up.pack(side="right")
        g = ttk.Frame(r)
        g.pack(fill="both", expand=True, padx=14, pady=6)
        for i in range(2):
            g.columnconfigure(i, weight=1, uniform="g")
        g.rowconfigure((0, 1, 2), weight=1)

        f, self.v_cpu = self.card(g, "CPU", 0, 0)
        self.g_cpu = Graph(f, [(self.h["cpu"], C["accent"])], 100)
        self.g_cpu.pack(fill="both", expand=True, padx=10, pady=8)
        self.cpu_info = tk.Label(f, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.cpu_info.pack(fill="x", padx=14, pady=(0, 10))

        f, self.v_mem = self.card(g, "Memória RAM", 0, 1)
        self.g_mem = Graph(f, [(self.h["mem"], "#A855F7")], 100)
        self.g_mem.pack(fill="both", expand=True, padx=10, pady=8)
        self.mem_info = tk.Label(f, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.mem_info.pack(fill="x", padx=14, pady=(0, 10))

        f, self.v_net = self.card(g, "Rede", 1, 0)
        self.g_net = Graph(f, [(self.h["rx"], C["ok"]), (self.h["tx"], C["warn"])], None, lambda v: human(v, "B/s"))
        self.g_net.pack(fill="both", expand=True, padx=10, pady=8)
        self.net_info = tk.Label(f, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.net_info.pack(fill="x", padx=14, pady=(0, 10))

        f, self.v_io = self.card(g, "Disco (E/S)", 1, 1)
        self.g_io = Graph(f, [(self.h["dr"], "#38BDF8"), (self.h["dw"], "#F472B6")], None, lambda v: human(v, "B/s"))
        self.g_io.pack(fill="both", expand=True, padx=10, pady=8)
        self.io_info = tk.Label(f, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.io_info.pack(fill="x", padx=14, pady=(0, 10))

        f, _ = self.card(g, "Núcleos da CPU", 2, 0)
        self.core_box = tk.Frame(f, bg=C["surface"])
        self.core_box.pack(fill="both", expand=True, padx=14, pady=10)
        self.core_bars = []
        for i in range(self.cores):
            row = tk.Frame(self.core_box, bg=C["surface"])
            row.grid(row=i % 8, column=i // 8, sticky="ew", padx=6, pady=1)
            self.core_box.columnconfigure(i // 8, weight=1)
            tk.Label(row, text=f"{i}", bg=C["surface"], fg=C["muted"], font=T.FONT_S, width=2).pack(side="left")
            pb = ttk.Progressbar(row, maximum=100, length=140)
            pb.pack(side="left", fill="x", expand=True)
            lb = tk.Label(row, text="0%", bg=C["surface"], fg=C["fg"], font=T.FONT_S, width=5)
            lb.pack(side="left")
            self.core_bars.append((pb, lb))

        f, _ = self.card(g, "Armazenamento", 2, 1)
        self.disk_box = tk.Frame(f, bg=C["surface"])
        self.disk_box.pack(fill="both", expand=True, padx=14, pady=10)
        self.disk_widgets = {}
        self.disk_t = 0

    def tick(self):
        now = time.time()
        dt = max(now - self.t_prev, 0.2)
        self.t_prev = now
        # CPU
        cur = read_cpu()
        usage = []
        for (t1, i1), (t0, i0) in zip(cur, self.cpu_prev):
            dtot = t1 - t0
            usage.append(100 * (1 - (i1 - i0) / dtot) if dtot else 0)
        self.cpu_prev = cur
        self.h["cpu"].append(usage[0])
        self.v_cpu.config(text=f"{usage[0]:.0f}%")
        for (pb, lb), u in zip(self.core_bars, usage[1:]):
            pb["value"] = u
            lb.config(text=f"{u:.0f}%")
        la = os.getloadavg()
        temp = temperature()
        self.cpu_info.config(text=f"{self.cores} núcleos  •  carga {la[0]:.2f} {la[1]:.2f} {la[2]:.2f}" + (f"  •  {temp:.0f} °C" if temp else ""))
        # memória
        m = read_mem()
        pct = m["used"] / m["total"] * 100
        self.h["mem"].append(pct)
        self.v_mem.config(text=f"{pct:.0f}%")
        self.mem_info.config(text=f"Em uso {human(m['used'])} de {human(m['total'])}  •  cache {human(m['cached'])}" +
                                  (f"  •  swap {human(m['swap_used'])}/{human(m['swap_total'])}" if m["swap_total"] else ""))
        # rede
        rx, tx = read_net()
        drx, dtx = (rx - self.net_prev[0]) / dt, (tx - self.net_prev[1]) / dt
        self.net_prev = (rx, tx)
        self.h["rx"].append(max(0, drx))
        self.h["tx"].append(max(0, dtx))
        self.v_net.config(text=f"↓ {human(drx, 'B/s')}   ↑ {human(dtx, 'B/s')}")
        self.net_info.config(text=f"Total recebido {human(rx)}  •  enviado {human(tx)}   (verde = download, laranja = upload)")
        # disco I/O
        r, w = read_disk_io()
        dr, dw = (r - self.io_prev[0]) / dt, (w - self.io_prev[1]) / dt
        self.io_prev = (r, w)
        self.h["dr"].append(max(0, dr))
        self.h["dw"].append(max(0, dw))
        self.v_io.config(text=f"L {human(dr, 'B/s')}   E {human(dw, 'B/s')}")
        self.io_info.config(text="azul = leitura, rosa = escrita")
        for g in (self.g_cpu, self.g_mem, self.g_net, self.g_io):
            g.draw()
        self.up.config(text=f"Ligado há {uptime()}")
        if now - self.disk_t > 5:
            self.disk_t = now
            self.update_disks()
        self.root.after(1000, self.tick)

    def update_disks(self):
        ms = mounts()
        if set(self.disk_widgets) != {mp for mp, _, _ in ms}:
            for w in self.disk_box.winfo_children():
                w.destroy()
            self.disk_widgets = {}
            for mp, dev, u in ms[:6]:
                lb = tk.Label(self.disk_box, text="", bg=C["surface"], fg=C["fg"], font=T.FONT_S, anchor="w")
                lb.pack(fill="x", pady=(4, 0))
                pb = ttk.Progressbar(self.disk_box, maximum=100)
                pb.pack(fill="x")
                self.disk_widgets[mp] = (lb, pb)
        for mp, dev, u in ms[:6]:
            if mp in self.disk_widgets:
                lb, pb = self.disk_widgets[mp]
                lb.config(text=f"{mp}  ({dev})   {human(u.used)} / {human(u.total)}  —  livre {human(u.free)}")
                pb["value"] = u.used / u.total * 100


if __name__ == "__main__":
    Monitor()
