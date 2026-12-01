#!/usr/bin/env python3
"""GVC Agenda - calendário mensal/semanal com compromissos e lembretes."""
import calendar
import datetime as dt
import os
import sys
import tkinter as tk
import uuid
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-agenda"
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
         "Setembro", "Outubro", "Novembro", "Dezembro"]
DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
LEMBRETES = {"Sem lembrete": -1, "Na hora": 0, "5 min antes": 5, "15 min antes": 15,
             "30 min antes": 30, "1 hora antes": 60, "1 dia antes": 1440}


class Agenda:
    def __init__(self):
        self.root = T.setup("GVC Agenda", 1020, 680, (820, 520))
        self.path = os.path.join(T.data_dir(APP), "events.json")
        self.events = T.load_json(self.path, [])
        self.today = dt.date.today()
        self.cur = self.today.replace(day=1)
        self.sel = self.today
        self.view = "month"
        self.fired = set()
        self._build()
        self.render()
        self.root.after(1000, self.check_reminders)
        self.root.mainloop()

    # ---------- dados ----------
    def save(self):
        T.save_json(self.path, self.events)

    def by_day(self, d):
        iso = d.isoformat()
        return sorted([e for e in self.events if e["date"] == iso], key=lambda e: e["time"])

    # ---------- UI ----------
    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=18, pady=(16, 8))
        self.title = ttk.Label(top, text="", style="H.TLabel")
        self.title.pack(side="left")
        T.Button(top, "Novo", lambda: self.editor(None), "primary", icon="＋").pack(side="right")
        self.vbtn = T.Button(top, "Semana", self.toggle_view)
        self.vbtn.pack(side="right", padx=8)
        T.Button(top, "Hoje", self.go_today).pack(side="right")
        T.Button(top, "›", lambda: self.move(1), width=36).pack(side="right", padx=(0, 6))
        T.Button(top, "‹", lambda: self.move(-1), width=36).pack(side="right", padx=(0, 6))

        body = ttk.Frame(r)
        body.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        self.grid_f = ttk.Frame(body)
        self.grid_f.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(body, style="Card.TFrame", width=290)
        side.pack(side="right", fill="y", padx=(14, 0))
        side.pack_propagate(False)
        self.side_title = ttk.Label(side, text="", style="Card.TLabel", font=T.FONT_B)
        self.side_title.pack(anchor="w", padx=14, pady=(14, 6))
        self.side_list = ttk.Frame(side, style="Card.TFrame")
        self.side_list.pack(fill="both", expand=True, padx=10)

    def toggle_view(self):
        self.view = "week" if self.view == "month" else "month"
        self.vbtn.set_text("Mês" if self.view == "week" else "Semana")
        self.render()

    def go_today(self):
        self.sel = self.today
        self.cur = self.today.replace(day=1)
        self.render()

    def move(self, n):
        if self.view == "month":
            m = self.cur.month - 1 + n
            self.cur = dt.date(self.cur.year + m // 12, m % 12 + 1, 1)
            self.sel = self.cur
        else:
            self.sel += dt.timedelta(days=7 * n)
            self.cur = self.sel.replace(day=1)
        self.render()

    def render(self):
        for w in self.grid_f.winfo_children():
            w.destroy()
        for i in range(7):
            self.grid_f.columnconfigure(i, weight=1, uniform="c")
            ttk.Label(self.grid_f, text=DIAS[i], style="Muted.TLabel").grid(row=0, column=i, pady=4)
        if self.view == "month":
            self.title.config(text=f"{MESES[self.cur.month - 1]} {self.cur.year}")
            weeks = calendar.Calendar(0).monthdatescalendar(self.cur.year, self.cur.month)
        else:
            start = self.sel - dt.timedelta(days=self.sel.weekday())
            weeks = [[start + dt.timedelta(days=i) for i in range(7)]]
            self.title.config(text=f"Semana de {start.strftime('%d/%m/%Y')}")
        for ri, wk in enumerate(weeks, 1):
            self.grid_f.rowconfigure(ri, weight=1, uniform="r")
            for ci, d in enumerate(wk):
                self.cell(d, ri, ci)
        self.render_side()

    def cell(self, d, r, c):
        is_sel, is_today = d == self.sel, d == self.today
        other = self.view == "month" and d.month != self.cur.month
        bg = C["surface"]
        f = tk.Frame(self.grid_f, bg=bg, highlightthickness=2 if is_sel else 1,
                     highlightbackground=C["accent"] if is_sel else C["border"])
        f.grid(row=r, column=c, sticky="nsew", padx=2, pady=2)
        num = tk.Label(f, text=str(d.day), bg=C["accent"] if is_today else bg,
                       fg="#fff" if is_today else (C["muted"] if other else C["fg"]),
                       font=T.FONT_B, width=3)
        num.pack(anchor="nw", padx=6, pady=4)
        evs = self.by_day(d)
        for e in evs[:(3 if self.view == "month" else 9)]:
            l = tk.Label(f, text=f"{e['time']} {e['title']}", bg=C["accent"], fg="#fff",
                         font=T.FONT_S, anchor="w", padx=4)
            l.pack(fill="x", padx=5, pady=1)
            l.bind("<Button-1>", lambda ev, x=d: self.select(x))
            l.bind("<Double-Button-1>", lambda ev, x=e: self.editor(x))
        if len(evs) > 3 and self.view == "month":
            tk.Label(f, text=f"+{len(evs) - 3} mais", bg=bg, fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=6)
        for w in (f, num):
            w.bind("<Button-1>", lambda ev, x=d: self.select(x))
            w.bind("<Double-Button-1>", lambda ev, x=d: self.editor(None, x))

    def select(self, d):
        self.sel = d
        if self.view == "month" and d.month != self.cur.month:
            self.cur = d.replace(day=1)
        self.render()

    def render_side(self):
        for w in self.side_list.winfo_children():
            w.destroy()
        self.side_title.config(text=self.sel.strftime("%A, %d de ") + MESES[self.sel.month - 1])
        evs = self.by_day(self.sel)
        if not evs:
            ttk.Label(self.side_list, text="Nenhum compromisso.\nDuplo clique em um dia\npara criar.",
                      style="Card.TLabel", foreground=C["muted"], justify="left").pack(anchor="w", pady=10)
        for e in evs:
            card = tk.Frame(self.side_list, bg=C["bg"], highlightthickness=1, highlightbackground=C["border"])
            card.pack(fill="x", pady=4)
            tk.Label(card, text=f"{e['time']}  {e['title']}", bg=C["bg"], fg=C["fg"], font=T.FONT_B,
                     anchor="w", wraplength=240, justify="left").pack(fill="x", padx=10, pady=(8, 0))
            if e.get("notes"):
                tk.Label(card, text=e["notes"], bg=C["bg"], fg=C["muted"], font=T.FONT_S, anchor="w",
                         wraplength=240, justify="left").pack(fill="x", padx=10)
            bf = tk.Frame(card, bg=C["bg"])
            bf.pack(anchor="e", padx=8, pady=6)
            T.Button(bf, "Editar", lambda x=e: self.editor(x), height=26, width=64).pack(side="left", padx=3)
            T.Button(bf, "Excluir", lambda x=e: self.delete(x), "danger", height=26, width=64).pack(side="left")

    # ---------- editor ----------
    def editor(self, ev, date=None):
        d = date or self.sel
        win = tk.Toplevel(self.root)
        win.title("Compromisso")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.geometry("400x430")
        pad = dict(padx=18, pady=(10, 2), anchor="w")
        ttk.Label(win, text="Título").pack(**pad)
        title = ttk.Entry(win)
        title.pack(fill="x", padx=18)
        row = ttk.Frame(win)
        row.pack(fill="x", padx=18, pady=(10, 0))
        ttk.Label(row, text="Data (AAAA-MM-DD)").grid(row=0, column=0, sticky="w")
        ttk.Label(row, text="Hora (HH:MM)").grid(row=0, column=1, sticky="w", padx=10)
        date_e, time_e = ttk.Entry(row, width=16), ttk.Entry(row, width=10)
        date_e.grid(row=1, column=0)
        time_e.grid(row=1, column=1, padx=10)
        ttk.Label(win, text="Lembrete").pack(**pad)
        rem = ttk.Combobox(win, values=list(LEMBRETES), state="readonly")
        rem.pack(fill="x", padx=18)
        ttk.Label(win, text="Notas").pack(**pad)
        notes = T.text_widget(win, height=5)
        notes.pack(fill="x", padx=18)
        title.insert(0, ev["title"] if ev else "")
        date_e.insert(0, ev["date"] if ev else d.isoformat())
        time_e.insert(0, ev["time"] if ev else "09:00")
        rem.set(next((k for k, v in LEMBRETES.items() if ev and v == ev.get("remind")), "15 min antes")
                if ev else "15 min antes")
        if ev:
            notes.insert("1.0", ev.get("notes", ""))
        err = ttk.Label(win, text="", foreground=C["danger"])
        err.pack(pady=4)

        def ok():
            try:
                dd = dt.date.fromisoformat(date_e.get().strip())
                dt.datetime.strptime(time_e.get().strip(), "%H:%M")
            except ValueError:
                err.config(text="Data ou hora inválida.")
                return
            if not title.get().strip():
                err.config(text="Informe um título.")
                return
            data = dict(title=title.get().strip(), date=dd.isoformat(), time=time_e.get().strip(),
                        notes=notes.get("1.0", "end").strip(), remind=LEMBRETES[rem.get()])
            if ev:
                ev.update(data)
                self.fired = {k for k in self.fired if k[0] != ev["id"]}
            else:
                data["id"] = uuid.uuid4().hex
                self.events.append(data)
            self.save()
            self.sel = dd
            self.cur = dd.replace(day=1)
            win.destroy()
            self.render()

        bf = ttk.Frame(win)
        bf.pack(side="bottom", pady=14)
        T.Button(bf, "Cancelar", win.destroy).pack(side="left", padx=6)
        T.Button(bf, "Salvar", ok, "primary").pack(side="left", padx=6)
        title.focus()

    def delete(self, ev):
        if T.confirm(self.root, "Excluir", f"Excluir '{ev['title']}'?"):
            self.events.remove(ev)
            self.save()
            self.render()

    # ---------- lembretes ----------
    def check_reminders(self):
        now = dt.datetime.now()
        for e in self.events:
            if e.get("remind", -1) < 0:
                continue
            try:
                when = dt.datetime.fromisoformat(f"{e['date']}T{e['time']}")
            except ValueError:
                continue
            trig = when - dt.timedelta(minutes=e["remind"])
            key = (e["id"], e["date"], e["time"], e["remind"])
            if trig <= now <= when + dt.timedelta(minutes=1) and key not in self.fired:
                self.fired.add(key)
                self.popup(e)
        self.root.after(15000, self.check_reminders)

    def popup(self, e):
        self.root.bell()
        w = tk.Toplevel(self.root)
        w.title("Lembrete")
        w.configure(bg=C["bg"])
        w.attributes("-topmost", True)
        w.geometry("340x150")
        ttk.Label(w, text="⏰ " + e["title"], style="H.TLabel", wraplength=300).pack(padx=18, pady=(18, 4), anchor="w")
        ttk.Label(w, text=f"{e['date']} às {e['time']}", style="Muted.TLabel").pack(padx=18, anchor="w")
        T.Button(w, "OK", w.destroy, "primary").pack(pady=16)


if __name__ == "__main__":
    Agenda()
