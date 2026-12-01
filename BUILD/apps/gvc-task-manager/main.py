#!/usr/bin/env python3
"""GVC Task Manager - processos do sistema: PID, CPU, memória, busca, novo processo e encerrar/forçar (lê /proc)."""
import os
import pwd
import shlex
import signal
import subprocess
import sys
import time
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-task-manager"
CLK = os.sysconf("SC_CLK_TCK")
PAGE = os.sysconf("SC_PAGE_SIZE")
NCPU = os.cpu_count() or 1
STATES = {"R": "Executando", "S": "Dormindo", "D": "E/S", "Z": "Zumbi", "T": "Parado", "I": "Ocioso", "t": "Rastreado"}


def human(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def total_jiffies():
    with open("/proc/stat") as f:
        return sum(int(x) for x in f.readline().split()[1:9])


def read_proc(pid):
    """Retorna dict do processo ou None se sumiu."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            s = f.read()
        i, j = s.index("("), s.rindex(")")
        comm = s[i + 1:j]
        rest = s[j + 2:].split()
        state, ppid = rest[0], int(rest[1])
        ticks = int(rest[11]) + int(rest[12])
        nthreads = int(rest[17])
        rss = int(rest[21]) * PAGE
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode(errors="replace").strip()
        except OSError:
            cmd = ""
        try:
            uid = os.stat(f"/proc/{pid}").st_uid
            user = pwd.getpwuid(uid).pw_name
        except (OSError, KeyError):
            user = "?"
        return dict(pid=pid, name=comm, ppid=ppid, state=state, ticks=ticks, threads=nthreads, rss=rss, cmd=cmd or f"[{comm}]", user=user)
    except (OSError, ValueError, IndexError):
        return None


def mem_total():
    with open("/proc/meminfo") as f:
        for l in f:
            if l.startswith("MemTotal"):
                return int(l.split()[1]) * 1024
    return 1


class TaskManager:
    COLS = [("name", "Nome", 190, "w"), ("pid", "PID", 70, "e"), ("user", "Usuário", 90, "w"), ("cpu", "CPU %", 70, "e"),
            ("mem", "Memória", 90, "e"), ("threads", "Threads", 70, "e"), ("state", "Estado", 90, "w"), ("cmd", "Comando", 380, "w")]

    def __init__(self):
        self.root = T.setup("GVC Task Manager", 1100, 700, (860, 500))
        self.prev = {}
        self.t_prev = total_jiffies()
        self.mem_total = mem_total()
        self.sort_col, self.sort_rev = "cpu", True
        self.paused = False
        self.me = os.getuid()
        self.only_mine = tk.BooleanVar(value=False)
        self._build()
        self.root.bind("<Delete>", lambda e: self.kill(signal.SIGTERM))
        self.root.bind("<F5>", lambda e: self.refresh())
        self.refresh()
        self.root.after(2000, self.auto)
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=18, pady=(14, 6))
        T.header(top, "Task Manager", "Processos em execução").pack(side="left")
        T.Button(top, "＋ Nova tarefa", self.new_task, "primary", width=120).pack(side="right")

        sm = ttk.Frame(r)
        sm.pack(fill="x", padx=18, pady=6)
        self.cpu_l = self.stat_card(sm, "CPU")
        self.mem_l = self.stat_card(sm, "Memória")
        self.proc_l = self.stat_card(sm, "Processos")

        bar = ttk.Frame(r)
        bar.pack(fill="x", padx=18, pady=(4, 6))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.render())
        ttk.Entry(bar, textvariable=self.q, width=30).pack(side="left")
        ttk.Label(bar, text="buscar por nome, PID ou comando", style="Muted.TLabel").pack(side="left", padx=8)
        ttk.Checkbutton(bar, text="Somente meus processos", variable=self.only_mine, command=self.render).pack(side="left", padx=14)
        self.pause_b = T.Button(bar, "Pausar atualização", self.toggle_pause, width=140, height=28)
        self.pause_b.pack(side="right")

        wrap = ttk.Frame(r)
        wrap.pack(fill="both", expand=True, padx=18)
        self.tv = ttk.Treeview(wrap, columns=[c[0] for c in self.COLS], show="headings", selectmode="browse")
        for k, t, w, a in self.COLS:
            self.tv.heading(k, text=t, command=lambda k=k: self.sort_by(k))
            self.tv.column(k, width=w, anchor=a, stretch=(k == "cmd"))
        sb = ttk.Scrollbar(wrap, command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv.tag_configure("hot", foreground=C["warn"])
        self.tv.tag_configure("zombie", foreground=C["muted"])
        self.tv.bind("<Button-3>", self.context)
        self.menu = tk.Menu(self.root, tearoff=0, bg=C["surface"], fg=C["fg"], activebackground=C["accent"], activeforeground="white")
        self.menu.add_command(label="Encerrar tarefa (SIGTERM)", command=lambda: self.kill(signal.SIGTERM))
        self.menu.add_command(label="Forçar encerramento (SIGKILL)", command=lambda: self.kill(signal.SIGKILL))
        self.menu.add_separator()
        self.menu.add_command(label="Suspender (SIGSTOP)", command=lambda: self.kill(signal.SIGSTOP))
        self.menu.add_command(label="Continuar (SIGCONT)", command=lambda: self.kill(signal.SIGCONT))
        self.menu.add_separator()
        self.menu.add_command(label="Copiar comando", command=self.copy_cmd)

        bf = ttk.Frame(r)
        bf.pack(fill="x", padx=18, pady=10)
        T.Button(bf, "Encerrar tarefa", lambda: self.kill(signal.SIGTERM), width=120).pack(side="left")
        T.Button(bf, "Forçar encerramento", lambda: self.kill(signal.SIGKILL), "danger", width=150).pack(side="left", padx=8)
        self.msg = ttk.Label(bf, text="", style="Muted.TLabel")
        self.msg.pack(side="left", padx=12)

    def stat_card(self, parent, title):
        f = tk.Frame(parent, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        f.pack(side="left", fill="x", expand=True, padx=4)
        tk.Label(f, text=title, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=12, pady=(8, 0))
        v = tk.Label(f, text="—", bg=C["surface"], fg=C["fg"], font=("Inter", 15, "bold"))
        v.pack(anchor="w", padx=12, pady=(0, 8))
        return v

    # ---------- dados ----------
    def auto(self):
        if not self.paused:
            self.refresh()
        self.root.after(2000, self.auto)

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_b.set_text("Retomar atualização" if self.paused else "Pausar atualização")

    def refresh(self):
        tj = total_jiffies()
        dj = max(tj - self.t_prev, 1)
        self.t_prev = tj
        procs, cur = [], {}
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            p = read_proc(int(d))
            if not p:
                continue
            cur[p["pid"]] = p["ticks"]
            last = self.prev.get(p["pid"])
            p["cpu"] = (p["ticks"] - last) / dj * 100 * NCPU if last is not None else 0.0
            p["cpu"] = min(p["cpu"], 100.0 * NCPU)
            procs.append(p)
        self.prev = cur
        self.procs = procs
        total_cpu = sum(p["cpu"] for p in procs) / NCPU
        mem_used = sum(p["rss"] for p in procs)
        self.cpu_l.config(text=f"{min(total_cpu, 100):.0f}%")
        self.mem_l.config(text=f"{human(mem_used)}  ({mem_used / self.mem_total * 100:.0f}%)")
        self.proc_l.config(text=f"{len(procs)}  •  {sum(p['threads'] for p in procs)} threads")
        self.render()

    def sort_by(self, k):
        self.sort_rev = not self.sort_rev if k == self.sort_col else k in ("cpu", "mem", "threads")
        self.sort_col = k
        self.render()

    def render(self):
        if not hasattr(self, "procs"):
            return
        sel = self.tv.selection()
        keep = sel[0] if sel else None
        q = self.q.get().lower().strip()
        rows = []
        for p in self.procs:
            if self.only_mine.get() and p["user"] != pwd.getpwuid(self.me).pw_name:
                continue
            if q and q not in p["name"].lower() and q not in str(p["pid"]) and q not in p["cmd"].lower():
                continue
            rows.append(p)
        key = {"mem": lambda p: p["rss"], "name": lambda p: p["name"].lower(), "cmd": lambda p: p["cmd"].lower(),
               "user": lambda p: p["user"], "state": lambda p: p["state"]}.get(self.sort_col, lambda p: p[self.sort_col])
        rows.sort(key=key, reverse=self.sort_rev)
        self.tv.delete(*self.tv.get_children())
        for p in rows[:600]:
            tags = ("zombie",) if p["state"] == "Z" else ("hot",) if p["cpu"] > 50 else ()
            self.tv.insert("", "end", iid=str(p["pid"]), values=(p["name"], p["pid"], p["user"], f"{p['cpu'] / NCPU:.1f}", human(p["rss"]),
                                                                 p["threads"], STATES.get(p["state"], p["state"]), p["cmd"][:300]), tags=tags)
        if keep and self.tv.exists(keep):
            self.tv.selection_set(keep)

    # ---------- ações ----------
    def selected(self):
        s = self.tv.selection()
        return int(s[0]) if s else None

    def context(self, e):
        row = self.tv.identify_row(e.y)
        if row:
            self.tv.selection_set(row)
            self.menu.tk_popup(e.x_root, e.y_root)

    def copy_cmd(self):
        pid = self.selected()
        p = next((x for x in self.procs if x["pid"] == pid), None)
        if p:
            self.root.clipboard_clear()
            self.root.clipboard_append(p["cmd"])

    def kill(self, sig):
        pid = self.selected()
        if pid is None:
            return self.msg.config(text="Selecione um processo.")
        p = next((x for x in self.procs if x["pid"] == pid), None)
        name = p["name"] if p else str(pid)
        if pid in (1, os.getpid()) or pid == os.getppid():
            return self.msg.config(text="⚠ Processo protegido (init, este aplicativo ou seu processo pai).")
        if sig in (signal.SIGTERM, signal.SIGKILL):
            what = "Forçar o encerramento de" if sig == signal.SIGKILL else "Encerrar"
            if not T.confirm(self.root, "Confirmar", f"{what} '{name}' (PID {pid})?\nDados não salvos podem ser perdidos."):
                return
        try:
            os.kill(pid, sig)
            self.msg.config(text=f"✓ Sinal {signal.Signals(sig).name} enviado a {name} ({pid}).")
        except ProcessLookupError:
            self.msg.config(text="O processo já não existe.")
        except PermissionError:
            self.msg.config(text="Sem permissão: este processo pertence a outro usuário (execute como administrador).")
        self.root.after(600, self.refresh)

    def new_task(self):
        w = tk.Toplevel(self.root)
        w.title("Nova tarefa")
        w.configure(bg=C["bg"])
        w.geometry("460x180")
        w.transient(self.root)
        ttk.Label(w, text="Digite o comando ou programa a executar:").pack(anchor="w", padx=20, pady=(18, 4))
        e = ttk.Entry(w, font=("Inter", 12))
        e.pack(fill="x", padx=20)
        msg = ttk.Label(w, text="", foreground=C["danger"])
        msg.pack(pady=6)

        def run(ev=None):
            try:
                args = shlex.split(e.get())
                if not args:
                    return
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
            except FileNotFoundError:
                return msg.config(text="Programa não encontrado.")
            except Exception as ex:
                return msg.config(text=f"Erro: {ex}")
            w.destroy()
            self.root.after(800, self.refresh)
        bf = ttk.Frame(w)
        bf.pack()
        T.Button(bf, "Cancelar", w.destroy).pack(side="left", padx=4)
        T.Button(bf, "Executar", run, "primary").pack(side="left", padx=4)
        e.bind("<Return>", run)
        e.focus()


if __name__ == "__main__":
    TaskManager()
