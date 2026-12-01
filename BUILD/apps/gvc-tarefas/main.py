#!/usr/bin/env python3
"""GVC Tarefas - lista de afazeres com listas/categorias, prioridades, data limite e filtros."""
import datetime as dt
import os
import sys
import tkinter as tk
import uuid
from tkinter import simpledialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-tarefas"
PRIO = {0: ("Baixa", "#22C55E"), 1: ("Média", "#F59E0B"), 2: ("Alta", "#DC2626")}
FILTERS = ["Pendentes", "Concluídas", "Todas"]


def parse_date(s):
    s = s.strip()
    if not s:
        return ""
    for f in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    low = s.lower()
    today = dt.date.today()
    if low == "hoje":
        return today.isoformat()
    if low in ("amanhã", "amanha"):
        return (today + dt.timedelta(days=1)).isoformat()
    raise ValueError("Data inválida (use DD/MM/AAAA, 'hoje' ou 'amanhã')")


def fmt_date(iso):
    if not iso:
        return ""
    d = dt.date.fromisoformat(iso)
    diff = (d - dt.date.today()).days
    if diff == 0:
        return "Hoje"
    if diff == 1:
        return "Amanhã"
    if diff == -1:
        return "Ontem"
    return d.strftime("%d/%m/%Y")


class Tarefas:
    def __init__(self):
        self.root = T.setup("GVC Tarefas", 960, 660, (760, 480))
        self.path = os.path.join(T.data_dir(APP), "tasks.json")
        self.data = T.load_json(self.path, {"lists": ["Pessoal", "Trabalho"], "tasks": []})
        self.cur_list = "Todas as listas"
        self.filter = "Pendentes"
        self._build()
        self.render()
        self.root.mainloop()

    def save(self):
        T.save_json(self.path, self.data)

    def _build(self):
        r = self.root
        side = ttk.Frame(r, width=210)
        side.pack(side="left", fill="y", padx=(16, 8), pady=16)
        side.pack_propagate(False)
        ttk.Label(side, text="Listas", style="H.TLabel").pack(anchor="w", pady=(0, 8))
        self.lb = T.listbox(side, exportselection=False)
        self.lb.pack(fill="both", expand=True)
        self.lb.bind("<<ListboxSelect>>", self.pick_list)
        bf = ttk.Frame(side)
        bf.pack(fill="x", pady=8)
        T.Button(bf, "＋ Lista", self.add_list, width=70, height=28).pack(side="left")
        T.Button(bf, "Renomear", self.ren_list, width=76, height=28).pack(side="left", padx=4)
        T.Button(bf, "✕", self.del_list, "danger", width=34, height=28).pack(side="left")

        main = ttk.Frame(r)
        main.pack(side="left", fill="both", expand=True, padx=(8, 16), pady=16)
        top = ttk.Frame(main)
        top.pack(fill="x")
        self.title = ttk.Label(top, text="", style="H.TLabel")
        self.title.pack(side="left")
        self.count = ttk.Label(top, text="", style="Muted.TLabel")
        self.count.pack(side="left", padx=12)
        self.fcb = ttk.Combobox(top, state="readonly", values=FILTERS, width=12)
        self.fcb.set(self.filter)
        self.fcb.pack(side="right")
        self.fcb.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "filter", self.fcb.get()), self.render()))
        self.sq = tk.StringVar()
        self.sq.trace_add("write", lambda *a: self.render())
        ttk.Entry(top, textvariable=self.sq, width=18).pack(side="right", padx=8)

        add = tk.Frame(main, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        add.pack(fill="x", pady=12)
        self.new_e = ttk.Entry(add, font=("Inter", 11))
        self.new_e.pack(side="left", fill="x", expand=True, padx=10, pady=10)
        self.new_e.bind("<Return>", lambda e: self.quick_add())
        self.new_p = ttk.Combobox(add, state="readonly", width=7, values=[v[0] for v in PRIO.values()])
        self.new_p.set("Média")
        self.new_p.pack(side="left", padx=4)
        self.new_d = ttk.Entry(add, width=11)
        self.new_d.pack(side="left", padx=4)
        ttk.Label(add, text="(data)", style="Card.TLabel", foreground=C["muted"]).pack(side="left")
        T.Button(add, "Adicionar", self.quick_add, "primary", width=90, height=30).pack(side="left", padx=10)

        wrap = ttk.Frame(main)
        wrap.pack(fill="both", expand=True)
        self.cv = tk.Canvas(wrap, bg=C["bg"], highlightthickness=0)
        sb = ttk.Scrollbar(wrap, command=self.cv.yview)
        self.inner = tk.Frame(self.cv, bg=C["bg"])
        self.win = self.cv.create_window((0, 0), window=self.inner, anchor="nw")
        self.cv.configure(yscrollcommand=sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfig(self.win, width=e.width))
        self.cv.bind_all("<Button-4>", lambda e: self.cv.yview_scroll(-2, "units"))
        self.cv.bind_all("<Button-5>", lambda e: self.cv.yview_scroll(2, "units"))

    # ---------- listas ----------
    def lists(self):
        return ["Todas as listas"] + self.data["lists"]

    def pick_list(self, e=None):
        s = self.lb.curselection()
        if s:
            self.cur_list = self.lists()[s[0]]
            self.render()

    def add_list(self):
        n = simpledialog.askstring("Nova lista", "Nome da lista:", parent=self.root)
        if n and n.strip() and n.strip() not in self.data["lists"]:
            self.data["lists"].append(n.strip())
            self.cur_list = n.strip()
            self.save()
            self.render()

    def ren_list(self):
        if self.cur_list not in self.data["lists"]:
            return
        n = simpledialog.askstring("Renomear", "Novo nome:", initialvalue=self.cur_list, parent=self.root)
        if n and n.strip() and n.strip() not in self.data["lists"]:
            i = self.data["lists"].index(self.cur_list)
            for t in self.data["tasks"]:
                if t["list"] == self.cur_list:
                    t["list"] = n.strip()
            self.data["lists"][i] = self.cur_list = n.strip()
            self.save()
            self.render()

    def del_list(self):
        if self.cur_list in self.data["lists"] and T.confirm(self.root, "Excluir lista", f"Excluir '{self.cur_list}' e todas as suas tarefas?"):
            self.data["tasks"] = [t for t in self.data["tasks"] if t["list"] != self.cur_list]
            self.data["lists"].remove(self.cur_list)
            self.cur_list = "Todas as listas"
            self.save()
            self.render()

    # ---------- tarefas ----------
    def quick_add(self):
        title = self.new_e.get().strip()
        if not title:
            return
        try:
            due = parse_date(self.new_d.get())
        except ValueError as ex:
            return T.toast(self.root, str(ex), 2500)
        lst = self.cur_list if self.cur_list in self.data["lists"] else (self.data["lists"][0] if self.data["lists"] else "Geral")
        if lst not in self.data["lists"]:
            self.data["lists"].append(lst)
        prio = next(k for k, v in PRIO.items() if v[0] == self.new_p.get())
        self.data["tasks"].append(dict(id=uuid.uuid4().hex, title=title, list=lst, prio=prio, due=due, done=False, notes="",
                                       created=dt.datetime.now().isoformat(timespec="seconds")))
        self.new_e.delete(0, "end")
        self.new_d.delete(0, "end")
        self.save()
        self.render()

    def visible(self):
        q = self.sq.get().lower()
        out = []
        for t in self.data["tasks"]:
            if self.cur_list != "Todas as listas" and t["list"] != self.cur_list:
                continue
            if self.filter == "Pendentes" and t["done"] or self.filter == "Concluídas" and not t["done"]:
                continue
            if q and q not in (t["title"] + t.get("notes", "")).lower():
                continue
            out.append(t)
        out.sort(key=lambda t: (t["done"], t["due"] or "9999", -t["prio"], t["title"].lower()))
        return out

    def render(self):
        self.lb.delete(0, "end")
        for l in self.lists():
            n = len([t for t in self.data["tasks"] if (l == "Todas as listas" or t["list"] == l) and not t["done"]])
            self.lb.insert("end", f"  {l}" + (f"   ({n})" if n else ""))
        self.lb.selection_set(self.lists().index(self.cur_list) if self.cur_list in self.lists() else 0)
        for w in self.inner.winfo_children():
            w.destroy()
        items = self.visible()
        self.title.config(text=self.cur_list)
        pend = len([t for t in items if not t["done"]])
        self.count.config(text=f"{len(items)} tarefa(s) • {pend} pendente(s)")
        if not items:
            tk.Label(self.inner, text="Nenhuma tarefa aqui. 🎉", bg=C["bg"], fg=C["muted"], font=("Inter", 12)).pack(pady=60)
        today = dt.date.today().isoformat()
        for t in items:
            self.row(t, today)

    def row(self, t, today):
        f = tk.Frame(self.inner, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        f.pack(fill="x", pady=3, padx=2)
        tk.Frame(f, bg=PRIO[t["prio"]][1], width=5).pack(side="left", fill="y")
        chk = tk.Label(f, text="☑" if t["done"] else "☐", bg=C["surface"], fg=C["ok"] if t["done"] else C["muted"], font=("Inter", 18), cursor="hand2")
        chk.pack(side="left", padx=(12, 8), pady=8)
        chk.bind("<Button-1>", lambda e, t=t: self.toggle(t))
        mid = tk.Frame(f, bg=C["surface"])
        mid.pack(side="left", fill="x", expand=True)
        lab = tk.Label(mid, text=t["title"], bg=C["surface"], fg=C["muted"] if t["done"] else C["fg"], anchor="w", justify="left",
                       font=("Inter", 11, "overstrike" if t["done"] else "normal"), wraplength=380)
        lab.pack(fill="x", anchor="w", pady=(8, 0))
        meta = [t["list"], f"Prioridade {PRIO[t['prio']][0].lower()}"]
        sub = tk.Frame(mid, bg=C["surface"])
        sub.pack(fill="x", anchor="w", pady=(0, 8))
        tk.Label(sub, text=" • ".join(meta), bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(side="left")
        if t["due"]:
            late = t["due"] < today and not t["done"]
            tk.Label(sub, text=f"  📅 {fmt_date(t['due'])}" + ("  (atrasada)" if late else ""), bg=C["surface"],
                     fg=C["danger"] if late else C["warn"] if t["due"] == today and not t["done"] else C["muted"], font=T.FONT_S).pack(side="left")
        x = tk.Label(f, text="✕", bg=C["surface"], fg=C["muted"], cursor="hand2", font=("Inter", 12))
        x.pack(side="right", padx=12)
        x.bind("<Button-1>", lambda e, t=t: self.delete(t))
        ed = tk.Label(f, text="✎", bg=C["surface"], fg=C["muted"], cursor="hand2", font=("Inter", 13))
        ed.pack(side="right", padx=4)
        ed.bind("<Button-1>", lambda e, t=t: self.edit(t))
        lab.bind("<Double-Button-1>", lambda e, t=t: self.edit(t))

    def toggle(self, t):
        t["done"] = not t["done"]
        t["completed"] = dt.datetime.now().isoformat(timespec="seconds") if t["done"] else ""
        self.save()
        self.render()

    def delete(self, t):
        self.data["tasks"].remove(t)
        self.save()
        self.render()

    def edit(self, t):
        w = tk.Toplevel(self.root)
        w.title("Editar tarefa")
        w.configure(bg=C["bg"])
        w.geometry("420x420")
        w.transient(self.root)
        ttk.Label(w, text="Título").pack(anchor="w", padx=20, pady=(16, 0))
        e = ttk.Entry(w)
        e.insert(0, t["title"])
        e.pack(fill="x", padx=20)
        row = ttk.Frame(w)
        row.pack(fill="x", padx=20, pady=(12, 0))
        ttk.Label(row, text="Lista").grid(row=0, column=0, sticky="w")
        ttk.Label(row, text="Prioridade").grid(row=0, column=1, sticky="w", padx=8)
        ttk.Label(row, text="Data limite").grid(row=0, column=2, sticky="w", padx=8)
        lc = ttk.Combobox(row, state="readonly", values=self.data["lists"], width=12)
        lc.set(t["list"])
        pc = ttk.Combobox(row, state="readonly", values=[v[0] for v in PRIO.values()], width=9)
        pc.set(PRIO[t["prio"]][0])
        de = ttk.Entry(row, width=12)
        de.insert(0, dt.date.fromisoformat(t["due"]).strftime("%d/%m/%Y") if t["due"] else "")
        lc.grid(row=1, column=0)
        pc.grid(row=1, column=1, padx=8)
        de.grid(row=1, column=2, padx=8)
        ttk.Label(w, text="Notas").pack(anchor="w", padx=20, pady=(12, 0))
        nt = T.text_widget(w, height=7)
        nt.insert("1.0", t.get("notes", ""))
        nt.pack(fill="x", padx=20)
        msg = ttk.Label(w, text="", foreground=C["danger"])
        msg.pack(pady=4)

        def ok():
            try:
                due = parse_date(de.get())
            except ValueError as ex:
                return msg.config(text=str(ex))
            if not e.get().strip():
                return msg.config(text="Informe um título.")
            t.update(title=e.get().strip(), list=lc.get(), prio=next(k for k, v in PRIO.items() if v[0] == pc.get()),
                     due=due, notes=nt.get("1.0", "end").strip())
            self.save()
            w.destroy()
            self.render()
        bf = ttk.Frame(w)
        bf.pack(pady=8)
        T.Button(bf, "Cancelar", w.destroy).pack(side="left", padx=4)
        T.Button(bf, "Salvar", ok, "primary").pack(side="left", padx=4)


if __name__ == "__main__":
    Tarefas()
