#!/usr/bin/env python3
"""GVC Security - painel de segurança: firewall (ufw), portas abertas, permissões e auditoria básica."""
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-security"
HOME = os.path.expanduser("~")
RISKY_PORTS = {23: "Telnet (sem criptografia)", 21: "FTP (sem criptografia)", 3389: "RDP", 5900: "VNC", 445: "SMB", 139: "NetBIOS",
               3306: "MySQL", 5432: "PostgreSQL", 6379: "Redis", 27017: "MongoDB"}


def run(cmd, timeout=20):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as ex:
        return 1, "", str(ex)


def priv(cmd):
    """Executa com privilégios via pkexec (diálogo gráfico do polkit)."""
    return run((["pkexec"] if shutil.which("pkexec") else ["sudo", "-n"]) + cmd, timeout=60)


def mode_of(path):
    try:
        return stat.S_IMODE(os.stat(path).st_mode)
    except OSError:
        return None


def firewall_state():
    """Lê o estado do ufw sem root (via /etc/ufw/ufw.conf)."""
    if not shutil.which("ufw") and not os.path.exists("/usr/sbin/ufw"):
        return "missing"
    try:
        for l in open("/etc/ufw/ufw.conf"):
            if l.startswith("ENABLED="):
                return "on" if l.strip().split("=")[1].lower() == "yes" else "off"
    except OSError:
        pass
    rc, out, _ = run(["systemctl", "is-active", "ufw"])
    return "on" if out.strip() == "active" else "unknown"


def listening_ports():
    rc, out, _ = run(["ss", "-H", "-tulnp"])
    rows = []
    for l in out.splitlines():
        p = l.split()
        if len(p) < 5:
            continue
        proto, local = p[0], p[4]
        host, _, port = local.rpartition(":")
        proc = re.search(r'\("([^"]+)"', l)
        exposed = host in ("0.0.0.0", "*", "[::]", "::")
        try:
            port = int(port)
        except ValueError:
            continue
        rows.append(dict(proto=proto, host=host.strip("[]") or "*", port=port, proc=proc.group(1) if proc else "—", exposed=exposed))
    return sorted(rows, key=lambda r: (not r["exposed"], r["port"]))


def audit():
    """Retorna lista de achados: (severidade, título, detalhe). Severidade: ok | warn | bad."""
    f = []
    # firewall
    fw = firewall_state()
    f.append(("ok", "Firewall ativo", "O ufw está habilitado.") if fw == "on" else
             ("bad", "Firewall desativado", "Ative o ufw para bloquear conexões de entrada.") if fw in ("off",) else
             ("warn", "Firewall não instalado" if fw == "missing" else "Estado do firewall desconhecido", "Instale: sudo apt install ufw") if fw == "missing" else
             ("warn", "Estado do firewall desconhecido", "Não foi possível ler o status do ufw."))
    # arquivos sensíveis
    shadow = mode_of("/etc/shadow")
    if shadow is not None:
        f.append(("ok", "/etc/shadow protegido", f"Permissões {oct(shadow)[2:]}.") if shadow & 0o007 == 0 else
                 ("bad", "/etc/shadow legível por todos", f"Permissões {oct(shadow)[2:]} — corrija com chmod 640."))
    ssh = os.path.join(HOME, ".ssh")
    if os.path.isdir(ssh):
        m = mode_of(ssh)
        f.append(("ok", "~/.ssh com permissões corretas", "Somente você acessa.") if m & 0o077 == 0 else
                 ("bad", "~/.ssh acessível a outros", f"Permissões {oct(m)[2:]} — use chmod 700 ~/.ssh."))
        bad = [n for n in os.listdir(ssh) if n.startswith("id_") and not n.endswith(".pub") and (mode_of(os.path.join(ssh, n)) or 0) & 0o077]
        if bad:
            f.append(("bad", "Chaves SSH privadas expostas", ", ".join(bad) + " — use chmod 600."))
    hm = mode_of(HOME)
    f.append(("ok", "Pasta pessoal restrita", f"Permissões {oct(hm)[2:]}.") if hm & 0o007 == 0 else
             ("warn", "Pasta pessoal legível por outros usuários", f"Permissões {oct(hm)[2:]} — considere chmod 750 ~."))
    # contas
    try:
        uid0 = [l.split(":")[0] for l in open("/etc/passwd") if l.split(":")[2] == "0"]
        extra = [u for u in uid0 if u != "root"]
        f.append(("bad", "Outras contas com privilégios de root", ", ".join(extra))) if extra else f.append(("ok", "Apenas root possui UID 0", ""))
    except OSError:
        pass
    try:
        empty = [l.split(":")[0] for l in open("/etc/shadow") if l.split(":")[1] == ""]
        if empty:
            f.append(("bad", "Contas sem senha", ", ".join(empty)))
    except OSError:
        pass
    # ssh
    cfg = "/etc/ssh/sshd_config"
    if os.path.exists(cfg):
        txt = open(cfg, errors="ignore").read()
        if re.search(r"(?im)^\s*PermitRootLogin\s+yes", txt):
            f.append(("bad", "SSH permite login como root", "Defina PermitRootLogin no em /etc/ssh/sshd_config."))
        if re.search(r"(?im)^\s*PasswordAuthentication\s+yes", txt):
            f.append(("warn", "SSH aceita senha", "Prefira autenticação por chave."))
    # atualizações
    if shutil.which("apt"):
        rc, out, _ = run(["apt", "list", "--upgradable"], timeout=30)
        n = max(0, len([l for l in out.splitlines() if "/" in l]))
        sec = len([l for l in out.splitlines() if "security" in l])
        f.append(("ok", "Sistema atualizado", "Nenhum pacote pendente.") if n == 0 else
                 ("bad" if sec else "warn", f"{n} atualização(ões) pendente(s)", f"{sec} de segurança." if sec else "Use o GVC App Store para atualizar."))
    # portas expostas
    ports = [p for p in listening_ports() if p["exposed"]]
    risky = [p for p in ports if p["port"] in RISKY_PORTS]
    if risky:
        f.append(("bad", "Portas de risco abertas", ", ".join(f"{p['port']} ({RISKY_PORTS[p['port']]})" for p in risky)))
    f.append(("ok" if len(ports) <= 3 else "warn", f"{len(ports)} porta(s) exposta(s) à rede", "Veja a aba Portas para detalhes."))
    # arquivos graváveis por todos na home
    ww = []
    for dp, dns, fns in os.walk(HOME):
        dns[:] = [d for d in dns if not d.startswith(".") or d in (".ssh", ".gnupg")]
        for n in fns:
            p = os.path.join(dp, n)
            try:
                if os.lstat(p).st_mode & stat.S_IWOTH and not os.path.islink(p):
                    ww.append(p)
            except OSError:
                pass
        if len(ww) > 30 or dp.count(os.sep) - HOME.count(os.sep) > 4:
            dns[:] = []
    if ww:
        f.append(("warn", f"{len(ww)}+ arquivo(s) graváveis por qualquer usuário", "Ex.: " + ww[0]))
    else:
        f.append(("ok", "Sem arquivos graváveis por todos na sua pasta", ""))
    # sudo / atualizações automáticas
    rc, out, _ = run(["id", "-nG"])
    if " sudo " in f" {out.strip()} ":
        f.append(("warn", "Seu usuário tem acesso sudo", "Normal para administrador; evite rodar apps como root."))
    if shutil.which("dpkg"):
        rc, out, _ = run(["dpkg", "-s", "unattended-upgrades"])
        f.append(("ok", "Atualizações automáticas de segurança instaladas", "") if rc == 0 else
                 ("warn", "Atualizações automáticas desativadas", "Instale: sudo apt install unattended-upgrades"))
    return f


class Security:
    ICON = {"ok": ("✓", "ok"), "warn": ("!", "warn"), "bad": ("✕", "danger")}

    def __init__(self):
        self.root = T.setup("GVC Security", 960, 700, (780, 540))
        self._build()
        self.refresh_all()
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=20, pady=(16, 8))
        T.header(top, "Security", "Firewall, portas e auditoria do sistema").pack(side="left")
        T.Button(top, "Reexecutar auditoria", self.refresh_all, "primary", width=150).pack(side="right")
        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.tab = {}
        for k, t in (("sum", "Resumo"), ("fw", "Firewall"), ("ports", "Portas abertas"), ("perm", "Permissões")):
            f = ttk.Frame(nb)
            nb.add(f, text=f"  {t}  ")
            self.tab[k] = f
        # resumo
        self.score = tk.Label(self.tab["sum"], text="…", bg=C["bg"], fg=C["fg"], font=("Inter", 44, "bold"))
        self.score.pack(pady=(18, 0))
        self.score_l = tk.Label(self.tab["sum"], text="Analisando...", bg=C["bg"], fg=C["muted"])
        self.score_l.pack()
        self.cards = ttk.Frame(self.tab["sum"])
        self.cards.pack(fill="both", expand=True, padx=14, pady=12)
        # firewall
        p = self.tab["fw"]
        self.fw_big = tk.Label(p, text="", bg=C["bg"], font=("Inter", 22, "bold"))
        self.fw_big.pack(pady=(24, 4))
        self.fw_sub = ttk.Label(p, text="", style="Muted.TLabel")
        self.fw_sub.pack()
        bf = ttk.Frame(p)
        bf.pack(pady=14)
        self.fw_btn = T.Button(bf, "Ativar", self.toggle_fw, "primary", width=130, height=36)
        self.fw_btn.pack(side="left", padx=4)
        T.Button(bf, "Ver regras", self.show_rules, width=110, height=36).pack(side="left", padx=4)
        self.rules = tk.Text(p, bg=C["input"], fg=C["fg"], relief="flat", font=T.MONO, height=12, highlightthickness=1, highlightbackground=C["border"])
        self.rules.pack(fill="both", expand=True, padx=20, pady=(0, 14))
        # portas
        p = self.tab["ports"]
        self.ptv = ttk.Treeview(p, columns=("proto", "addr", "port", "proc", "note"), show="headings")
        for c, t, w in (("proto", "Proto", 60), ("addr", "Endereço", 150), ("port", "Porta", 70), ("proc", "Processo", 170), ("note", "Exposição", 240)):
            self.ptv.heading(c, text=t)
            self.ptv.column(c, width=w)
        self.ptv.pack(fill="both", expand=True, padx=14, pady=14)
        self.ptv.tag_configure("exp", foreground=C["warn"])
        self.ptv.tag_configure("risk", foreground=C["danger"])
        ttk.Label(p, text="Portas em 0.0.0.0/:: aceitam conexões da rede; 127.0.0.1 só aceita este computador. Nomes de processos de outros usuários exigem root.",
                  style="Muted.TLabel", wraplength=800).pack(anchor="w", padx=16, pady=(0, 10))
        # permissões
        p = self.tab["perm"]
        self.pmt = ttk.Treeview(p, columns=("mode", "exp", "state"), show="tree headings")
        self.pmt.heading("#0", text="Caminho")
        self.pmt.heading("mode", text="Permissão")
        self.pmt.heading("exp", text="Esperado")
        self.pmt.heading("state", text="Estado")
        self.pmt.column("#0", width=340)
        for c in ("mode", "exp", "state"):
            self.pmt.column(c, width=100, anchor="center")
        self.pmt.pack(fill="both", expand=True, padx=14, pady=14)
        self.pmt.tag_configure("bad", foreground=C["danger"])
        self.pmt.tag_configure("ok", foreground=C["ok"])

    def refresh_all(self):
        self.score.config(text="…")
        self.score_l.config(text="Analisando...")
        self.refresh_fw()
        self.refresh_ports()
        self.refresh_perms()

        def work():
            res = audit()
            self.root.after(0, self.show_audit, res)
        threading.Thread(target=work, daemon=True).start()

    def show_audit(self, res):
        for w in self.cards.winfo_children():
            w.destroy()
        pts = {"ok": 0, "warn": 1, "bad": 3}
        penalty = sum(pts[s] for s, _, _ in res)
        score = max(0, 100 - penalty * 6)
        col = C["ok"] if score >= 80 else C["warn"] if score >= 55 else C["danger"]
        self.score.config(text=f"{score}", fg=col)
        self.score_l.config(text="Pontuação de segurança " + ("(boa)" if score >= 80 else "(atenção)" if score >= 55 else "(crítica)"))
        for sev, title, detail in sorted(res, key=lambda r: ["bad", "warn", "ok"].index(r[0])):
            ic, ck = self.ICON[sev]
            f = tk.Frame(self.cards, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
            f.pack(fill="x", pady=2)
            tk.Label(f, text=ic, bg=C[ck], fg="white", width=3, font=T.FONT_B).pack(side="left", fill="y")
            tf = tk.Frame(f, bg=C["surface"])
            tf.pack(side="left", padx=12, pady=6)
            tk.Label(tf, text=title, bg=C["surface"], fg=C["fg"], font=T.FONT_B, anchor="w").pack(anchor="w")
            if detail:
                tk.Label(tf, text=detail, bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w", wraplength=760, justify="left").pack(anchor="w")

    # ---------- firewall ----------
    def refresh_fw(self):
        s = firewall_state()
        txt, col = {"on": ("🛡 Firewall ATIVO", C["ok"]), "off": ("⚠ Firewall DESATIVADO", C["danger"]),
                    "missing": ("ufw não instalado", C["warn"]), "unknown": ("Estado desconhecido", C["warn"])}[s]
        self.fw_big.config(text=txt, fg=col)
        self.fw_sub.config(text={"missing": "Instale com: sudo apt install ufw", "on": "Conexões de entrada não autorizadas estão bloqueadas.",
                                 "off": "Seu computador aceita conexões de entrada em portas abertas."}.get(s, ""))
        self.fw_state = s
        self.fw_btn.set_text("Desativar" if s == "on" else "Ativar")
        self.fw_btn.kind = "danger" if s == "on" else "primary"
        self.fw_btn._draw(False)

    def toggle_fw(self):
        if self.fw_state in ("missing",):
            return
        if self.fw_state == "on":
            if not T.confirm(self.root, "Firewall", "Desativar o firewall deixa o computador mais exposto. Continuar?"):
                return
            cmd = ["ufw", "disable"]
        else:
            cmd = ["sh", "-c", "ufw default deny incoming && ufw default allow outgoing && ufw --force enable"]
        self.fw_sub.config(text="Aguardando autorização...")

        def work():
            rc, out, err = priv(cmd)
            self.root.after(0, lambda: (self.fw_sub.config(text=(out or err).strip()[-200:] if rc else "Alterado com sucesso."), self.refresh_all()))
        threading.Thread(target=work, daemon=True).start()

    def show_rules(self):
        self.rules.delete("1.0", "end")
        self.rules.insert("1.0", "Solicitando autorização...")

        def work():
            rc, out, err = priv(["ufw", "status", "verbose"])
            self.root.after(0, lambda: (self.rules.delete("1.0", "end"), self.rules.insert("1.0", out or err or "Sem saída.")))
        threading.Thread(target=work, daemon=True).start()

    # ---------- portas / permissões ----------
    def refresh_ports(self):
        self.ptv.delete(*self.ptv.get_children())
        for r in listening_ports():
            note = "Local (apenas este PC)" if not r["exposed"] else ("⚠ Exposta — " + RISKY_PORTS[r["port"]] if r["port"] in RISKY_PORTS else "Exposta à rede")
            tag = ("risk",) if r["exposed"] and r["port"] in RISKY_PORTS else ("exp",) if r["exposed"] else ()
            self.ptv.insert("", "end", values=(r["proto"], r["host"], r["port"], r["proc"], note), tags=tag)

    def refresh_perms(self):
        self.pmt.delete(*self.pmt.get_children())
        checks = [("/etc/passwd", 0o644), ("/etc/shadow", 0o640), ("/etc/sudoers", 0o440), ("/etc/ssh/sshd_config", 0o644),
                  (HOME, 0o750), (os.path.join(HOME, ".ssh"), 0o700), (os.path.join(HOME, ".gnupg"), 0o700),
                  (os.path.join(HOME, ".local/share/gvc-os/gvc-passwords/vault.gvc"), 0o600)]
        for p, exp in checks:
            m = mode_of(p)
            if m is None:
                continue
            strict = m & ~exp == 0 or (p == HOME and m & 0o007 == 0)
            self.pmt.insert("", "end", text=p, values=(oct(m)[2:], oct(exp)[2:], "OK" if strict else "Revisar"), tags=("ok" if strict else "bad",))


if __name__ == "__main__":
    Security()
