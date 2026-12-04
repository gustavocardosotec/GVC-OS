#!/usr/bin/env python3
"""GVC Clima - previsão do tempo via Open-Meteo (gratuito, sem chave)."""
import datetime as dt
import json
import os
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

APP = "gvc-clima"
GEO = "https://geocoding-api.open-meteo.com/v1/search?count=6&language=pt&name="
FC = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
      "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day"
      "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
      "&timezone=auto&forecast_days=7")
WMO = {0: ("☀️", "Céu limpo"), 1: ("🌤️", "Predominantemente limpo"), 2: ("⛅", "Parcialmente nublado"),
       3: ("☁️", "Nublado"), 45: ("🌫️", "Neblina"), 48: ("🌫️", "Neblina com geada"),
       51: ("🌦️", "Garoa fraca"), 53: ("🌦️", "Garoa"), 55: ("🌦️", "Garoa forte"),
       61: ("🌧️", "Chuva fraca"), 63: ("🌧️", "Chuva"), 65: ("🌧️", "Chuva forte"),
       66: ("🌧️", "Chuva congelante"), 67: ("🌧️", "Chuva congelante forte"),
       71: ("🌨️", "Neve fraca"), 73: ("🌨️", "Neve"), 75: ("❄️", "Neve forte"), 77: ("❄️", "Grãos de neve"),
       80: ("🌦️", "Pancadas fracas"), 81: ("🌧️", "Pancadas de chuva"), 82: ("⛈️", "Pancadas fortes"),
       85: ("🌨️", "Pancadas de neve"), 86: ("🌨️", "Pancadas de neve fortes"),
       95: ("⛈️", "Trovoada"), 96: ("⛈️", "Trovoada com granizo"), 99: ("⛈️", "Trovoada forte com granizo")}
DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"GVC-OS-Clima/{get_product_version()}"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.load(r)


class Clima:
    def __init__(self):
        self.root = T.setup("GVC Clima", 820, 600, (700, 520))
        self.path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.path, {"city": {"name": "São Paulo", "country": "Brasil",
                                                    "lat": -23.5475, "lon": -46.6361}, "fav": []})
        self.results = []
        self._build()
        self.load(self.cfg["city"])
        self.root.mainloop()

    def _build(self):
        r = self.root
        bar = ttk.Frame(r)
        bar.pack(fill="x", padx=20, pady=(16, 8))
        self.q = ttk.Entry(bar, width=34)
        self.q.pack(side="left")
        self.q.bind("<Return>", lambda e: self.search())
        T.Button(bar, "Buscar cidade", self.search, "primary").pack(side="left", padx=8)
        T.Button(bar, "★ Favoritar", self.fav).pack(side="right")
        self.favs = ttk.Combobox(bar, state="readonly", width=22)
        self.favs.pack(side="right", padx=8)
        self.favs.bind("<<ComboboxSelected>>", self.pick_fav)
        self.refresh_favs()

        self.sug = T.listbox(r, height=0)
        self.sug.bind("<<ListboxSelect>>", self.pick_result)

        self.card = tk.Frame(r, bg=C["accent"])
        self.card.pack(fill="x", padx=20, pady=10)
        self.city = tk.Label(self.card, text="", bg=C["accent"], fg="#fff", font=("Inter", 15, "bold"))
        self.city.pack(anchor="w", padx=22, pady=(18, 0))
        row = tk.Frame(self.card, bg=C["accent"])
        row.pack(fill="x", padx=22)
        self.icon = tk.Label(row, text="", bg=C["accent"], fg="#fff", font=("Inter", 52))
        self.icon.pack(side="left")
        self.temp = tk.Label(row, text="--°", bg=C["accent"], fg="#fff", font=("Inter", 52, "bold"))
        self.temp.pack(side="left", padx=14)
        self.desc = tk.Label(self.card, text="Carregando...", bg=C["accent"], fg="#DCE7FF", font=("Inter", 12))
        self.desc.pack(anchor="w", padx=22)
        self.detail = tk.Label(self.card, text="", bg=C["accent"], fg="#DCE7FF", font=T.FONT_S)
        self.detail.pack(anchor="w", padx=22, pady=(2, 18))

        self.days = ttk.Frame(r)
        self.days.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        for i in range(7):
            self.days.columnconfigure(i, weight=1, uniform="d")
        self.day_w = []
        for i in range(7):
            f = tk.Frame(self.days, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.grid(row=0, column=i, sticky="nsew", padx=3)
            labs = [tk.Label(f, text="", bg=C["surface"], fg=C["fg"], font=T.FONT_B),
                    tk.Label(f, text="", bg=C["surface"], font=("Inter", 22)),
                    tk.Label(f, text="", bg=C["surface"], fg=C["fg"], font=T.FONT_B),
                    tk.Label(f, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S),
                    tk.Label(f, text="", bg=C["surface"], fg=C["accent"], font=T.FONT_S)]
            for l in labs:
                l.pack(pady=3)
            self.day_w.append(labs)

    def refresh_favs(self):
        self.favs["values"] = [f"{c['name']}, {c.get('country', '')}" for c in self.cfg["fav"]]
        self.favs.set("Favoritas" if self.cfg["fav"] else "Sem favoritas")

    def fav(self):
        c = self.cfg["city"]
        if not any(f["name"] == c["name"] and f["lat"] == c["lat"] for f in self.cfg["fav"]):
            self.cfg["fav"].append(c)
            T.save_json(self.path, self.cfg)
            self.refresh_favs()
            T.toast(self.root, "Cidade adicionada às favoritas")

    def pick_fav(self, e):
        i = self.favs.current()
        if i >= 0:
            self.load(self.cfg["fav"][i])

    def search(self):
        q = self.q.get().strip()
        if not q:
            return
        self.desc.config(text="Buscando...")

        def work():
            try:
                res = get_json(GEO + urllib.parse.quote(q)).get("results", [])
            except Exception as ex:
                return self.root.after(0, lambda: self.desc.config(text=f"Erro de rede: {ex}"))
            self.root.after(0, self.show_results, res)
        threading.Thread(target=work, daemon=True).start()

    def show_results(self, res):
        self.results = [dict(name=x["name"], country=x.get("country", ""), admin=x.get("admin1", ""),
                             lat=x["latitude"], lon=x["longitude"]) for x in res]
        if not self.results:
            return self.desc.config(text="Nenhuma cidade encontrada")
        if len(self.results) == 1:
            return self.load(self.results[0])
        self.sug.delete(0, "end")
        for c in self.results:
            self.sug.insert("end", f"{c['name']} — {c['admin']}, {c['country']}")
        self.sug.configure(height=len(self.results))
        self.sug.pack(fill="x", padx=20, before=self.card)
        self.desc.config(text="Selecione a cidade acima")

    def pick_result(self, e):
        s = self.sug.curselection()
        if s:
            self.sug.pack_forget()
            self.load(self.results[s[0]])

    def load(self, c):
        self.cfg["city"] = c
        T.save_json(self.path, self.cfg)
        self.city.config(text=f"{c['name']}" + (f", {c['country']}" if c.get("country") else ""))
        self.desc.config(text="Carregando...")

        def work():
            try:
                d = get_json(FC.format(lat=c["lat"], lon=c["lon"]))
            except Exception as ex:
                return self.root.after(0, lambda: self.desc.config(text=f"Sem conexão: {ex}"))
            self.root.after(0, self.show, d)
        threading.Thread(target=work, daemon=True).start()

    def show(self, d):
        cur = d["current"]
        ic, txt = WMO.get(cur["weather_code"], ("🌡️", "—"))
        self.icon.config(text=ic)
        self.temp.config(text=f"{cur['temperature_2m']:.0f}°")
        self.desc.config(text=txt)
        self.detail.config(text=f"Sensação {cur['apparent_temperature']:.0f}°  •  Umidade {cur['relative_humidity_2m']}%  •  "
                                f"Vento {cur['wind_speed_10m']:.0f} km/h")
        dd = d["daily"]
        for i, labs in enumerate(self.day_w):
            day = dt.date.fromisoformat(dd["time"][i])
            labs[0].config(text="Hoje" if i == 0 else DIAS[day.weekday()])
            labs[1].config(text=WMO.get(dd["weather_code"][i], ("🌡️", ""))[0])
            labs[2].config(text=f"{dd['temperature_2m_max'][i]:.0f}°")
            labs[3].config(text=f"{dd['temperature_2m_min'][i]:.0f}°")
            p = dd["precipitation_probability_max"][i]
            labs[4].config(text=f"💧 {p}%" if p is not None else "")


if __name__ == "__main__":
    Clima()
