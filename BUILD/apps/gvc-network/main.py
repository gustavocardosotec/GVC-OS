#!/usr/bin/env python3
"""GVC Network - IP, interfaces, ping/latência, scanner da rede local e troca rápida de DNS."""
import concurrent.futures as cf
import ipaddress
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-network"
DNS_PRESETS = {
    "Automático (DHCP)": "",
    "Cloudflare (1.1.1.1)": "1.1.1.1 1.0.0.1",
    "Google (8.8.8.8)": "8.8.8.8 8.8.4.4",
    "Quad9 (9.9.9.9)": "9.9.9.9 149.112.112.112",
    "OpenDNS": "208.67.222.222 208.67.220.220",
    "AdGuard (bloqueia anúncios)": "94.140.14.14 94.140.15.15",
}


def sh(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except Exception as ex:
        class R:
            returncode, stdout, stderr = 1, "", str(ex)
        return R()


def active_route():
    out = sh(["ip", "-4", "route", "get", "1.1.1.1"]).stdout
    dev = re.search(r"dev (\S+)", out)
    src = re.search(r"src (\S+)", out)
    gw = re.search(r"via (\S+)", out)
    return (dev.group(1) if dev else "", src.group(1) if src else "", gw.group(1) if gw else "")


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return active_route()[1] or "—"


def current_dns():
    out = []
    try:
        for l in open("/etc/resolv.conf"):
            if l.startswith("nameserver"):
                out.append(l.split()[1])
    except OSError:
        pass
    return out


class Net:
    def __init__(self):
        self.root = T.setup("GVC Network", 860, 640, (720, 500))
        self.ping_proc = None
        self.lat = []
        self._build()
        self.overview()
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Network", "Diagnóstico e ferramentas de rede").pack(anchor="w", padx=20, pady=(16, 8))
        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.tabs = {}
        for k, t in (("ov", "Visão geral"), ("ping", "Ping / Latência"), ("scan", "Rede local"), ("dns", "DNS")):
            f = ttk.Frame(nb)
            nb.add(f, text=f"  {t}  ")
            self.tabs[k] = f
        self.t_overview(self.tabs["ov"])
        self.t_ping(self.tabs["ping"])
        self.t_scan(self.tabs["scan"])
        self.t_dns(self.tabs["dns"])

    # ---------- visão geral ----------
    def t_overview(self, p):
        grid = ttk.Frame(p)
        grid.pack(fill="x", padx=10, pady=12)
        self.cards = {}
        for i, (k, lab) in enumerate((("local", "IP local"), ("public", "IP público"), ("iface", "Interface ativa"),
                                      ("gw", "Gateway"), ("dns", "DNS em uso"), ("host", "Nome do host"))):
            f = tk.Frame(grid, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.grid(row=i // 3, column=i % 3, sticky="nsew", padx=5, pady=5)
            grid.columnconfigure(i % 3, weight=1, uniform="a")
            tk.Label(f, text=lab, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=12, pady=(10, 0))
            v = tk.Label(f, text="...", bg=C["surface"], fg=C["fg"], font=("Inter", 12, "bold"), anchor="w", wraplength=210, justify="left")
            v.pack(anchor="w", padx=12, pady=(0, 10))
            self.cards[k] = v
        ttk.Label(p, text="Interfaces", font=T.FONT_B).pack(anchor="w", padx=14)
        self.itv = ttk.Treeview(p, columns=("state", "addr"), show="tree headings", height=7)
        self.itv.heading("#0", text="Nome")
        self.itv.heading("state", text="Estado")
        self.itv.heading("addr", text="Endereços")
        self.itv.column("state", width=90)
        self.itv.column("addr", width=420)
        self.itv.pack(fill="both", expand=True, padx=14, pady=8)
        T.Button(p, "Atualizar", self.overview).pack(anchor="e", padx=14, pady=(0, 10))

    def overview(self):
        dev, src, gw = active_route()
        self.cards["local"].config(text=local_ip())
        self.cards["iface"].config(text=dev or "Sem conexão")
        self.cards["gw"].config(text=gw or "—")
        self.cards["dns"].config(text=", ".join(current_dns()[:3]) or "—")
        self.cards["host"].config(text=socket.gethostname())
        self.cards["public"].config(text="consultando...")
        self.itv.delete(*self.itv.get_children())
        for l in sh(["ip", "-br", "addr"]).stdout.splitlines():
            p = l.split()
            if len(p) >= 2:
                self.itv.insert("", "end", text=p[0], values=(p[1], "  ".join(p[2:])))

        def pub():
            try:
                req = urllib.request.Request("https://api.ipify.org", headers={"User-Agent": "GVC-OS"})
                ip = urllib.request.urlopen(req, timeout=8).read().decode().strip()
            except Exception:
                ip = "indisponível (offline?)"
            self.root.after(0, lambda: self.cards["public"].config(text=ip))
        threading.Thread(target=pub, daemon=True).start()

    # ---------- ping ----------
    def t_ping(self, p):
        bar = ttk.Frame(p)
        bar.pack(fill="x", padx=10, pady=12)
        self.host = ttk.Entry(bar, width=30)
        self.host.insert(0, "1.1.1.1")
        self.host.pack(side="left")
        self.host.bind("<Return>", lambda e: self.start_ping())
        self.cnt = ttk.Combobox(bar, state="readonly", width=6, values=["4", "10", "30", "∞"])
        self.cnt.set("10")
        self.cnt.pack(side="left", padx=8)
        self.pbtn = T.Button(bar, "Iniciar", self.start_ping, "primary", width=90)
        self.pbtn.pack(side="left")
        for h in ("1.1.1.1", "8.8.8.8", "google.com"):
            T.Button(bar, h, lambda h=h: (self.host.delete(0, "end"), self.host.insert(0, h)), height=26, width=84).pack(side="right", padx=2)
        self.graph = tk.Canvas(p, height=150, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        self.graph.pack(fill="x", padx=14)
        self.stats = ttk.Label(p, text="", font=T.FONT_B)
        self.stats.pack(anchor="w", padx=14, pady=8)
        self.plog = tk.Text(p, bg=C["input"], fg=C["muted"], relief="flat", font=T.MONO, height=10,
                            highlightthickness=1, highlightbackground=C["border"])
        self.plog.pack(fill="both", expand=True, padx=14, pady=(0, 12))

    def start_ping(self):
        if self.ping_proc:
            self.ping_proc.terminate()
            self.ping_proc = None
            return self.pbtn.set_text("Iniciar")
        host = self.host.get().strip()
        if not re.fullmatch(r"[A-Za-z0-9._:-]+", host or ""):
            return self.stats.config(text="Host inválido")
        n = self.cnt.get()
        cmd = ["ping", "-n"] + (["-c", n] if n != "∞" else []) + [host]
        self.lat, self.lost, self.sent = [], 0, 0
        self.plog.delete("1.0", "end")
        self.pbtn.set_text("Parar")
        try:
            self.ping_proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        except FileNotFoundError:
            self.pbtn.set_text("Iniciar")
            return self.stats.config(text="'ping' não encontrado: sudo apt install iputils-ping")
        proc = self.ping_proc

        def work():
            for line in proc.stdout:
                m = re.search(r"time[=<]([\d.]+)", line)
                self.root.after(0, self.ping_line, line, float(m.group(1)) if m else None)
            proc.wait()
            self.root.after(0, self.ping_done, proc)
        threading.Thread(target=work, daemon=True).start()

    def ping_line(self, line, ms):
        self.plog.insert("end", line)
        self.plog.see("end")
        if ms is not None:
            self.lat.append(ms)
            self.draw_graph()

    def ping_done(self, proc):
        if self.ping_proc is proc:
            self.ping_proc = None
        self.pbtn.set_text("Iniciar")
        tail = "".join(self.plog.get("1.0", "end").splitlines(True)[-3:])
        loss = re.search(r"([\d.]+)% packet loss", tail)
        if self.lat:
            self.stats.config(text=f"mín {min(self.lat):.1f} ms   média {sum(self.lat) / len(self.lat):.1f} ms   "
                                   f"máx {max(self.lat):.1f} ms   perda {loss.group(1) + '%' if loss else '—'}")
        else:
            self.stats.config(text="Sem resposta do host" + (f" (perda {loss.group(1)}%)" if loss else ""), foreground=C["danger"])

    def draw_graph(self):
        g = self.graph
        g.delete("all")
        w, h = g.winfo_width(), g.winfo_height()
        data = self.lat[-80:]
        if len(data) < 2:
            return
        mx = max(data) * 1.2 or 1
        pts = []
        for i, v in enumerate(data):
            pts += [10 + i * (w - 20) / (len(data) - 1), h - 15 - v / mx * (h - 30)]
        g.create_line(*pts, fill=C["accent"], width=2, smooth=True)
        g.create_text(8, 8, anchor="nw", text=f"{mx:.0f} ms", fill=C["muted"], font=T.FONT_S)
        g.create_text(w - 8, 8, anchor="ne", text=f"{data[-1]:.1f} ms", fill=C["fg"], font=T.FONT_B)
        avg = sum(self.lat) / len(self.lat)
        self.stats.config(text=f"Último {data[-1]:.1f} ms   média {avg:.1f} ms", foreground=C["fg"])

    # ---------- scanner ----------
    def t_scan(self, p):
        bar = ttk.Frame(p)
        bar.pack(fill="x", padx=10, pady=12)
        self.sbtn = T.Button(bar, "Escanear rede local", self.scan, "primary", width=170)
        self.sbtn.pack(side="left")
        self.sprog = ttk.Progressbar(bar, maximum=254, length=240)
        self.sprog.pack(side="left", padx=12)
        self.slbl = ttk.Label(bar, text="", style="Muted.TLabel")
        self.slbl.pack(side="left")
        self.stv = ttk.Treeview(p, columns=("host", "mac", "ms"), show="tree headings")
        self.stv.heading("#0", text="IP")
        self.stv.heading("host", text="Nome")
        self.stv.heading("mac", text="MAC")
        self.stv.heading("ms", text="Latência")
        self.stv.column("#0", width=150)
        self.stv.column("host", width=260)
        self.stv.column("mac", width=160)
        self.stv.column("ms", width=90, anchor="e")
        self.stv.pack(fill="both", expand=True, padx=14, pady=(0, 12))

    def scan(self):
        dev, src, gw = active_route()
        if not src:
            return self.slbl.config(text="Sem rede ativa.")
        net = ipaddress.ip_network(src + "/24", strict=False)
        self.stv.delete(*self.stv.get_children())
        self.sprog["value"] = 0
        self.sbtn.set_text("Escaneando...")
        self.slbl.config(text=str(net))
        done = [0]

        def probe(ip):
            r = sh(["ping", "-c", "1", "-W", "1", "-n", str(ip)], timeout=4)
            ms = re.search(r"time[=<]([\d.]+)", r.stdout)
            done[0] += 1
            if done[0] % 4 == 0:
                self.root.after(0, lambda v=done[0]: self.sprog.configure(value=v))
            return str(ip), float(ms.group(1)) if ms else None

        def work():
            with cf.ThreadPoolExecutor(64) as ex:
                res = [r for r in ex.map(probe, net.hosts()) if r[1] is not None]
            neigh = {}
            for l in sh(["ip", "neigh"]).stdout.splitlines():
                m = re.match(r"(\S+) .*lladdr (\S+)", l)
                if m:
                    neigh[m.group(1)] = m.group(2)

            def name(ip):
                try:
                    socket.setdefaulttimeout(1.5)
                    return socket.gethostbyaddr(ip)[0]
                except Exception:
                    return ""
            with cf.ThreadPoolExecutor(32) as ex:
                names = list(ex.map(lambda r: name(r[0]), res))
            res = sorted(zip(res, names), key=lambda x: ipaddress.ip_address(x[0][0]))
            self.root.after(0, self.scan_done, res, neigh, src, gw)
        threading.Thread(target=work, daemon=True).start()

    def scan_done(self, res, neigh, me, gw):
        for (ip, ms), nm in res:
            tag = " (você)" if ip == me else " (roteador)" if ip == gw else ""
            self.stv.insert("", "end", text=ip + tag, values=(nm, neigh.get(ip, ""), f"{ms:.1f} ms"))
        self.sprog["value"] = 254
        self.sbtn.set_text("Escanear rede local")
        self.slbl.config(text=f"{len(res)} dispositivo(s) ativo(s)")

    # ---------- DNS ----------
    def t_dns(self, p):
        ttk.Label(p, text="Troca rápida de DNS (NetworkManager)", font=T.FONT_B).pack(anchor="w", padx=14, pady=(16, 4))
        self.dns_now = ttk.Label(p, text="", style="Muted.TLabel")
        self.dns_now.pack(anchor="w", padx=14)
        self.dns_cb = ttk.Combobox(p, state="readonly", values=list(DNS_PRESETS), width=34)
        self.dns_cb.set("Cloudflare (1.1.1.1)")
        self.dns_cb.pack(anchor="w", padx=14, pady=14)
        self.dns_custom = ttk.Entry(p, width=36)
        self.dns_custom.pack(anchor="w", padx=14)
        ttk.Label(p, text="ou informe servidores manualmente (separados por espaço)", style="Muted.TLabel").pack(anchor="w", padx=14, pady=(2, 12))
        T.Button(p, "Aplicar DNS", self.apply_dns, "primary", width=130).pack(anchor="w", padx=14)
        self.dns_msg = ttk.Label(p, text="", wraplength=700, justify="left")
        self.dns_msg.pack(anchor="w", padx=14, pady=12)
        self.refresh_dns()

    def refresh_dns(self):
        self.dns_now.config(text="DNS atual: " + (", ".join(current_dns()) or "—"))

    def apply_dns(self):
        if not shutil.which("nmcli"):
            return self.dns_msg.config(text="nmcli não encontrado. Instale o NetworkManager: sudo apt install network-manager", foreground=C["danger"])
        servers = self.dns_custom.get().strip() or DNS_PRESETS[self.dns_cb.get()]
        if servers and not all(self.valid_ip(s) for s in servers.split()):
            return self.dns_msg.config(text="Endereço de DNS inválido.", foreground=C["danger"])
        dev = active_route()[0]
        out = sh(["nmcli", "-t", "-f", "NAME,DEVICE", "con", "show", "--active"]).stdout
        con = next((l.rsplit(":", 1)[0] for l in out.splitlines() if l.endswith(":" + dev)), None)
        if not con:
            return self.dns_msg.config(text="Conexão ativa não encontrada no NetworkManager.", foreground=C["danger"])
        mod = ["nmcli", "con", "mod", con, "ipv4.dns", servers, "ipv4.ignore-auto-dns", "yes" if servers else "no"]
        r = sh(mod)
        if r.returncode == 0:
            r = sh(["nmcli", "con", "up", con], timeout=30)
        if r.returncode == 0:
            self.dns_msg.config(text=f"✓ DNS aplicado na conexão '{con}'.", foreground=C["ok"])
        else:
            self.dns_msg.config(text=(r.stderr or r.stdout).strip() or "Falha ao aplicar (permissão?).", foreground=C["danger"])
        self.root.after(1500, self.refresh_dns)

    @staticmethod
    def valid_ip(s):
        try:
            ipaddress.ip_address(s)
            return True
        except ValueError:
            return False


if __name__ == "__main__":
    Net()
