#!/usr/bin/env python3
"""GVC Task Manager - processos do sistema: PID, CPU, memória, busca, novo processo e encerrar/forçar (lê /proc)."""
import os
import json
import pwd
import re
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path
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
        self.root = T.setup("Gerenciador de tarefas", 1100, 700, (860, 500))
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
        T.header(top, "Gerenciador de tarefas", "Aplicativos e processos em execução").pack(side="left")
        T.Button(top, "＋ Nova tarefa", self.new_task, "primary", width=120).pack(side="right")
        T.Button(top, "Desempenho detalhado", self.open_system_monitor, width=160).pack(side="right", padx=8)

        sm = ttk.Frame(r)
        sm.pack(fill="x", padx=18, pady=6)
        self.cpu_l = self.stat_card(sm, "CPU")
        self.mem_l = self.stat_card(sm, "Memória")
        self.proc_l = self.stat_card(sm, "Processos")

        self.tabs = ttk.Notebook(r)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=(2, 8))
        apps_page = ttk.Frame(self.tabs)
        process_page = ttk.Frame(self.tabs)
        self.tabs.add(apps_page, text="Aplicativos")
        self.tabs.add(process_page, text="Detalhes avançados")
        ttk.Label(apps_page, text="Aplicativos em execução", font=T.FONT_B).pack(anchor="w", padx=8, pady=(8, 2))
        ttk.Label(apps_page, text="Alterne entre janelas abertas com Alt+Tab.",
                  style="Muted.TLabel").pack(anchor="w", padx=8, pady=(0, 6))
        app_wrap = ttk.Frame(apps_page)
        app_wrap.pack(fill="both", expand=True, padx=8)
        self.app_tree = ttk.Treeview(app_wrap, columns=("state", "memory"), show="tree headings", selectmode="browse")
        self.app_tree.heading("#0", text="Aplicativo")
        self.app_tree.heading("state", text="Estado")
        self.app_tree.heading("memory", text="Memória")
        self.app_tree.column("#0", width=430)
        self.app_tree.column("state", width=150, anchor="center")
        self.app_tree.column("memory", width=130, anchor="e")
        self.app_tree.pack(fill="both", expand=True)
        app_actions = ttk.Frame(apps_page)
        app_actions.pack(fill="x", padx=8, pady=8)
        T.Button(app_actions, "Encerrar aplicativo", self.end_open_app, "danger", width=160).pack(side="left")
        self.app_status = ttk.Label(app_actions, text="", style="Muted.TLabel")
        self.app_status.pack(side="left", padx=10)

        bar = ttk.Frame(process_page)
        bar.pack(fill="x", padx=18, pady=(4, 6))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.render())
        ttk.Entry(bar, textvariable=self.q, width=30).pack(side="left")
        ttk.Label(bar, text="buscar por nome, PID ou comando", style="Muted.TLabel").pack(side="left", padx=8)
        ttk.Checkbutton(bar, text="Somente meus processos", variable=self.only_mine, command=self.render).pack(side="left", padx=14)
        self.pause_b = T.Button(bar, "Pausar atualização", self.toggle_pause, width=140, height=28)
        self.pause_b.pack(side="right")

        wrap = ttk.Frame(process_page)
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

        bf = ttk.Frame(process_page)
        bf.pack(fill="x", padx=18, pady=10)
        T.Button(bf, "Encerrar tarefa", lambda: self.kill(signal.SIGTERM), width=120).pack(side="left")
        T.Button(bf, "Forçar encerramento", lambda: self.kill(signal.SIGKILL), "danger", width=150).pack(side="left", padx=8)
        self.msg = ttk.Label(bf, text="", style="Muted.TLabel")
        self.msg.pack(side="left", padx=12)
        self.open_app_pids = {}
        self.open_app_names = {}
        self.app_icon_cache = {}

    def stat_card(self, parent, title):
        f = tk.Frame(parent, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        f.pack(side="left", fill="x", expand=True, padx=4)
        tk.Label(f, text=title, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=12, pady=(8, 0))
        v = tk.Label(f, text="—", bg=C["surface"], fg=C["fg"], font=("Inter", 15, "bold"))
        v.pack(anchor="w", padx=12, pady=(0, 8))
        return v

    def open_system_monitor(self):
        try:
            subprocess.Popen(["gvc-app", "gvc-system-monitor"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as exc:
            self.msg.config(text=f"Não foi possível abrir os gráficos de desempenho: {exc}")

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
        self.render_apps()

    def app_for_process(self, process):
        command = process["cmd"]
        lowered = command.casefold()
        if "--updates-only" in lowered or "--watch" in lowered:
            return None
        match = re.search(r"/apps/(gvc-[a-z0-9-]+)/main\.py", command)
        if match:
            app_id = match.group(1)
            manifest = Path(f"/opt/gvc/apps/{app_id}/app.json")
            name = app_id.replace("gvc-", "").replace("-", " ").title()
            try:
                name = json.loads(manifest.read_text(encoding="utf-8")).get("name", name)
            except (OSError, ValueError, TypeError):
                pass
            icon = f"/usr/share/icons/hicolor/512x512/apps/{app_id}.png"
            return app_id, name, icon
        work_apps = {
            "gvc_docs.py": ("gvc-docs", "GVC DOCS", "gvc-docs"),
            "gvc_sheets.py": ("gvc-sheets", "GVC SHEETS", "gvc-sheets"),
            "gvc_slides.py": ("gvc-slides", "GVC SLIDES", "gvc-slides"),
            "gvc_pdf.py": ("gvc-pdf", "GVC PDF", "gvc-pdf"),
            "gvc_notes.py": ("gvc-notes", "GVC NOTES", "gvc-notes"),
            "gvc_songs.py": ("gvc-songs", "GVC Songs", "gvc-songs"),
        }
        for marker, (identity, name, icon_id) in work_apps.items():
            if marker in lowered:
                return identity, name, f"/usr/share/icons/hicolor/512x512/apps/{icon_id}.png"
        if "pcmanfm" in lowered:
            return "gvc-explorer", "GVC Explorer", "/usr/share/icons/hicolor/512x512/apps/gvc-explorer.png"
        if "foot" in lowered:
            return "gvc-comands", "GVC COMANDS", "/usr/share/icons/hicolor/512x512/apps/gvc-comands.png"
        if "google-chrome" in lowered and "--type=" not in lowered:
            return "google-chrome", "Google Chrome", "/usr/share/pixmaps/google-chrome.png"
        if "firefox-esr" in lowered and "--type=" not in lowered:
            return "firefox-esr", "Firefox ESR", ""
        if "chromium" in lowered and "--type=" not in lowered:
            return "chromium", "Chromium", ""
        return None

    def render_apps(self):
        if not hasattr(self, "app_tree"):
            return
        selected = self.app_tree.selection()
        keep = selected[0] if selected else None
        active = {}
        for process in self.procs:
            info = self.app_for_process(process)
            if info:
                identity, name, icon = info
                current = active.get(identity)
                if current is None or ("--type=" in current["cmd"] and "--type=" not in process["cmd"]):
                    active[identity] = {**process, "app_name": name, "app_icon": icon}
        self.app_tree.delete(*self.app_tree.get_children())
        self.open_app_pids = {}
        self.open_app_names = {}
        self.app_icons = []
        for identity, process in sorted(active.items(), key=lambda item: item[1]["app_name"].casefold()):
            icon = None
            path = process["app_icon"]
            if path and os.path.isfile(path):
                if path not in self.app_icon_cache:
                    try:
                        icon = tk.PhotoImage(file=path)
                        factor = max(1, max(icon.width(), icon.height()) // 28)
                        if factor > 1:
                            icon = icon.subsample(factor, factor)
                        self.app_icon_cache[path] = icon
                    except tk.TclError:
                        self.app_icon_cache[path] = None
                icon = self.app_icon_cache[path]
            iid = str(process["pid"])
            if icon:
                self.open_app_pids[iid] = process["pid"]
                self.open_app_names[iid] = process["app_name"]
                if not hasattr(self, "app_icons"):
                    self.app_icons = []
                self.app_icons.append(icon)
                self.app_tree.insert("", "end", iid=iid, text=process["app_name"], image=icon,
                                     values=("Em execução", human(process["rss"])))
            else:
                self.open_app_pids[iid] = process["pid"]
                self.open_app_names[iid] = process["app_name"]
                self.app_tree.insert("", "end", iid=iid, text=process["app_name"],
                                     values=("Em execução", human(process["rss"])))
        if keep and self.app_tree.exists(keep):
            self.app_tree.selection_set(keep)
        if not active:
            self.app_status.config(text="Nenhum aplicativo aberto foi encontrado.")
        else:
            self.app_status.config(text=f"{len(active)} aplicativo(s) em execução")

    def end_open_app(self):
        selection = self.app_tree.selection()
        if not selection:
            return self.app_status.config(text="Selecione um aplicativo primeiro.")
        pid = self.open_app_pids.get(selection[0])
        name = self.open_app_names.get(selection[0], "aplicativo")
        if not pid:
            return
        if not T.confirm(self.root, "Encerrar aplicativo?", f"Encerrar {name}? Alterações não salvas podem ser perdidas."):
            return
        try:
            os.kill(pid, signal.SIGTERM)
            self.app_status.config(text=f"Encerrando {name}…")
        except ProcessLookupError:
            self.app_status.config(text="O aplicativo já foi fechado.")
        except PermissionError:
            self.app_status.config(text="Não há permissão para encerrar este aplicativo.")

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
