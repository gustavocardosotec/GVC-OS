#!/usr/bin/env python3
"""GVC Passwords - cofre local criptografado (scrypt + Fernet/AES), gerador de senhas e cópia com limpeza automática."""
import base64
import hashlib
import json
import os
import secrets
import string
import sys
import time
import tkinter as tk
import uuid
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:
    Fernet = None

APP = "gvc-passwords"
MAGIC = b"GVCV1"
AUTOLOCK_S = 300
CLIP_CLEAR_S = 20


def derive(password, salt):
    key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
    return base64.urlsafe_b64encode(key)


def gen_password(n=20, lower=True, upper=True, digits=True, symbols=True, avoid_amb=True):
    pools = []
    amb = "O0oIl1|"
    for on, chars in ((lower, string.ascii_lowercase), (upper, string.ascii_uppercase), (digits, string.digits),
                      (symbols, "!@#$%&*?+-=_.:;")):
        if on:
            pools.append("".join(c for c in chars if not (avoid_amb and c in amb)))
    if not pools:
        pools = [string.ascii_lowercase]
    n = max(n, len(pools))
    pw = [secrets.choice(p) for p in pools]                      # garante ao menos um de cada tipo
    allc = "".join(pools)
    pw += [secrets.choice(allc) for _ in range(n - len(pw))]
    secrets.SystemRandom().shuffle(pw)
    return "".join(pw)


def strength(pw):
    pool = sum(len(p) for p, t in ((string.ascii_lowercase, any(c.islower() for c in pw)), (string.ascii_uppercase, any(c.isupper() for c in pw)),
                                   (string.digits, any(c.isdigit() for c in pw)), (string.punctuation, any(not c.isalnum() for c in pw))) if t)
    import math
    bits = len(pw) * math.log2(pool) if pool else 0
    return bits, ("Fraca", C["danger"]) if bits < 45 else ("Razoável", C["warn"]) if bits < 70 else ("Forte", C["ok"]) if bits < 100 else ("Excelente", C["ok"])


class Vault:
    def __init__(self):
        self.path = os.path.join(T.data_dir(APP), "vault.gvc")
        self.key, self.salt, self.items = None, None, []

    def exists(self):
        return os.path.exists(self.path)

    def create(self, pw):
        self.salt = os.urandom(16)
        self.key = derive(pw, self.salt)
        self.items = []
        self.save()

    def unlock(self, pw):
        raw = open(self.path, "rb").read()
        if not raw.startswith(MAGIC):
            raise ValueError("Arquivo de cofre inválido")
        salt, token = raw[5:21], raw[21:]
        key = derive(pw, salt)
        try:
            data = Fernet(key).decrypt(token)
        except InvalidToken:
            raise ValueError("Senha mestra incorreta")
        self.salt, self.key, self.items = salt, key, json.loads(data)

    def save(self):
        token = Fernet(self.key).encrypt(json.dumps(self.items, ensure_ascii=False).encode())
        tmp = self.path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(MAGIC + self.salt + token)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    def change_master(self, new):
        self.salt = os.urandom(16)
        self.key = derive(new, self.salt)
        self.save()

    def lock(self):
        self.key, self.items = None, []


class App:
    def __init__(self):
        self.root = T.setup("GVC Passwords", 960, 640, (760, 500))
        if Fernet is None:
            tk.Label(self.root, text="Instale a biblioteca de criptografia:\n\nsudo apt install python3-cryptography",
                     bg=C["bg"], fg=C["danger"], font=("Inter", 13)).pack(expand=True)
            return self.root.mainloop()
        self.v = Vault()
        self.last = time.time()
        self.clip_job = None
        self.cur = None
        self.show_pw = False
        self.main = None
        for ev in ("<Key>", "<Button>", "<Motion>"):
            self.root.bind_all(ev, lambda e: setattr(self, "last", time.time()), add="+")
        self.login_ui()
        self.root.after(5000, self.autolock)
        self.root.mainloop()

    def clear(self):
        for w in self.root.winfo_children():
            w.destroy()

    # ---------- login ----------
    def login_ui(self):
        self.clear()
        self.root.unbind("<Control-l>")
        f = ttk.Frame(self.root)
        f.place(relx=.5, rely=.45, anchor="center")
        tk.Label(f, text="🔐", bg=C["bg"], font=("Inter", 44)).pack()
        new = not self.v.exists()
        ttk.Label(f, text="Criar cofre" if new else "Cofre bloqueado", style="H.TLabel").pack(pady=(4, 2))
        ttk.Label(f, text="Defina uma senha mestra forte. Ela NÃO pode ser recuperada." if new else "Digite a senha mestra para abrir",
                  style="Muted.TLabel").pack(pady=(0, 14))
        e1 = ttk.Entry(f, show="•", width=32, font=("Inter", 12))
        e1.pack(pady=4)
        e2 = None
        if new:
            e2 = ttk.Entry(f, show="•", width=32, font=("Inter", 12))
            e2.pack(pady=4)
            ttk.Label(f, text="(repita a senha)", style="Muted.TLabel").pack()
        msg = ttk.Label(f, text="", foreground=C["danger"])
        msg.pack(pady=6)

        def go(ev=None):
            pw = e1.get()
            try:
                if new:
                    if len(pw) < 8:
                        return msg.config(text="Use ao menos 8 caracteres.")
                    if pw != e2.get():
                        return msg.config(text="As senhas não coincidem.")
                    self.v.create(pw)
                else:
                    msg.config(text="Verificando...", foreground=C["muted"])
                    self.root.update_idletasks()
                    self.v.unlock(pw)
            except ValueError as ex:
                msg.config(text=str(ex), foreground=C["danger"])
                return
            self.vault_ui()
        T.Button(f, "Criar e abrir" if new else "Desbloquear", go, "primary", width=160, height=36).pack(pady=8)
        e1.bind("<Return>", go)
        if e2:
            e2.bind("<Return>", go)
        e1.focus()

    def autolock(self):
        if self.v.key and time.time() - self.last > AUTOLOCK_S:
            self.lock()
        self.root.after(5000, self.autolock)

    def lock(self):
        self.v.lock()
        self.cur = None
        self.login_ui()

    # ---------- cofre ----------
    def vault_ui(self):
        self.clear()
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=16, pady=(14, 8))
        T.header(top, "Passwords", "Cofre desbloqueado • bloqueio automático em 5 min").pack(side="left")
        T.Button(top, "🔒 Bloquear", self.lock, width=100).pack(side="right")
        T.Button(top, "Gerador", self.generator, width=80).pack(side="right", padx=6)
        T.Button(top, "Senha mestra", self.change_master, width=110).pack(side="right")
        body = ttk.Frame(r)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        left = ttk.Frame(body, width=300)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        sf = ttk.Frame(left)
        sf.pack(fill="x", pady=(0, 8))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.fill())
        ttk.Entry(sf, textvariable=self.q).pack(side="left", fill="x", expand=True)
        T.Button(sf, "＋", self.new, "primary", width=38).pack(side="left", padx=(6, 0))
        self.lb = T.listbox(left)
        self.lb.pack(fill="both", expand=True)
        self.lb.bind("<<ListboxSelect>>", self.pick)
        self.form = tk.Frame(body, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        self.form.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.ents = {}
        for k, lab in (("title", "Título"), ("user", "Usuário / e-mail"), ("url", "Site"), ("pw", "Senha")):
            tk.Label(self.form, text=lab, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=24, pady=(14 if k == "title" else 6, 0))
            row = tk.Frame(self.form, bg=C["surface"])
            row.pack(fill="x", padx=24)
            e = ttk.Entry(row, show="•" if k == "pw" else "")
            e.pack(side="left", fill="x", expand=True)
            self.ents[k] = e
            if k in ("user", "pw"):
                T.Button(row, "Copiar", lambda k=k: self.copy(k), height=28, width=64).pack(side="left", padx=(6, 0))
            if k == "pw":
                T.Button(row, "👁", self.toggle_show, height=28, width=36).pack(side="left", padx=(6, 0))
                T.Button(row, "Gerar", self.fill_gen, height=28, width=56).pack(side="left", padx=(6, 0))
        self.meter = tk.Label(self.form, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.meter.pack(fill="x", padx=24)
        self.ents["pw"].bind("<KeyRelease>", lambda e: self.update_meter())
        tk.Label(self.form, text="Notas", bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=24, pady=(8, 0))
        self.notes = T.text_widget(self.form, height=5)
        self.notes.pack(fill="x", padx=24)
        self.msg = tk.Label(self.form, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S)
        self.msg.pack(pady=6)
        bf = tk.Frame(self.form, bg=C["surface"])
        bf.pack()
        T.Button(bf, "Salvar", self.save_item, "primary").pack(side="left", padx=4)
        T.Button(bf, "Excluir", self.delete, "danger").pack(side="left", padx=4)
        self.fill()

    def fill(self):
        q = self.q.get().lower()
        self.view = sorted([i for i in self.v.items if q in (i["title"] + i.get("user", "") + i.get("url", "")).lower()],
                           key=lambda i: i["title"].lower())
        self.lb.delete(0, "end")
        for i in self.view:
            self.lb.insert("end", f"  {i['title']}   ·   {i.get('user', '')}")

    def pick(self, e=None):
        s = self.lb.curselection()
        if s:
            self.load(self.view[s[0]])

    def load(self, it):
        self.cur = it
        for k, e in self.ents.items():
            e.delete(0, "end")
            e.insert(0, it.get(k, ""))
        self.show_pw = False
        self.ents["pw"].config(show="•")
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", it.get("notes", ""))
        self.update_meter()
        self.msg.config(text="")

    def new(self):
        self.cur = {"id": uuid.uuid4().hex, "title": "", "user": "", "url": "", "pw": "", "notes": "", "_new": True}
        self.load(self.cur)
        self.lb.selection_clear(0, "end")
        self.ents["title"].focus()

    def update_meter(self):
        pw = self.ents["pw"].get()
        if pw:
            bits, (lab, col) = strength(pw)
            self.meter.config(text=f"Força: {lab} (~{bits:.0f} bits)", fg=col)
        else:
            self.meter.config(text="")

    def toggle_show(self):
        self.show_pw = not self.show_pw
        self.ents["pw"].config(show="" if self.show_pw else "•")

    def fill_gen(self):
        self.ents["pw"].delete(0, "end")
        self.ents["pw"].insert(0, gen_password(20))
        self.ents["pw"].config(show="")
        self.update_meter()

    def save_item(self):
        if not self.cur:
            return
        title = self.ents["title"].get().strip()
        if not title:
            return self.msg.config(text="Informe um título.", fg=C["danger"])
        for k, e in self.ents.items():
            self.cur[k] = e.get().strip() if k != "pw" else e.get()
        self.cur["notes"] = self.notes.get("1.0", "end").strip()
        if self.cur.pop("_new", False):
            self.v.items.append(self.cur)
        self.v.save()
        self.fill()
        if self.cur in self.view:
            self.lb.selection_set(self.view.index(self.cur))
        self.msg.config(text="✓ Salvo e criptografado", fg=C["ok"])

    def delete(self):
        if self.cur and self.cur in self.v.items and T.confirm(self.root, "Excluir", f"Excluir '{self.cur['title']}'?"):
            self.v.items.remove(self.cur)
            self.v.save()
            self.cur = None
            for e in self.ents.values():
                e.delete(0, "end")
            self.notes.delete("1.0", "end")
            self.fill()

    def copy(self, k):
        val = self.ents[k].get()
        if not val:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(val)
        self.root.update()
        T.toast(self.root, f"Copiado — será limpo em {CLIP_CLEAR_S}s" if k == "pw" else "Copiado")
        if k == "pw":
            if self.clip_job:
                self.root.after_cancel(self.clip_job)
            self.clip_job = self.root.after(CLIP_CLEAR_S * 1000, lambda v=val: self.clear_clip(v))

    def clear_clip(self, val):
        try:
            if self.root.clipboard_get() == val:
                self.root.clipboard_clear()
                self.root.clipboard_append("")
        except tk.TclError:
            pass

    def change_master(self):
        w = tk.Toplevel(self.root)
        w.title("Alterar senha mestra")
        w.configure(bg=C["bg"])
        w.geometry("360x260")
        w.transient(self.root)
        es = []
        for lab in ("Senha atual", "Nova senha", "Repita a nova senha"):
            ttk.Label(w, text=lab).pack(anchor="w", padx=22, pady=(10, 0))
            e = ttk.Entry(w, show="•")
            e.pack(fill="x", padx=22)
            es.append(e)
        msg = ttk.Label(w, text="", foreground=C["danger"])
        msg.pack(pady=4)

        def ok():
            try:
                chk = Vault()
                chk.unlock(es[0].get())
            except ValueError:
                return msg.config(text="Senha atual incorreta.")
            if len(es[1].get()) < 8 or es[1].get() != es[2].get():
                return msg.config(text="Nova senha inválida ou diferente (mín. 8).")
            self.v.change_master(es[1].get())
            w.destroy()
            T.toast(self.root, "✓ Senha mestra alterada")
        T.Button(w, "Alterar", ok, "primary").pack()

    def generator(self):
        w = tk.Toplevel(self.root)
        w.title("Gerador de senhas")
        w.configure(bg=C["bg"])
        w.geometry("460x360")
        w.transient(self.root)
        out = tk.StringVar()
        ttk.Entry(w, textvariable=out, font=T.MONO, justify="center").pack(fill="x", padx=22, pady=(22, 6))
        meter = ttk.Label(w, text="", style="Muted.TLabel")
        meter.pack()
        n = tk.IntVar(value=20)
        row = ttk.Frame(w)
        row.pack(fill="x", padx=22, pady=10)
        ttk.Label(row, text="Tamanho").pack(side="left")
        ln = ttk.Label(row, text="20", font=T.FONT_B)
        ln.pack(side="right")
        sc = tk.Scale(w, from_=8, to=64, orient="horizontal", variable=n, showvalue=False, bg=C["bg"], troughcolor=C["border"],
                      highlightthickness=0, activebackground=C["accent"])
        sc.pack(fill="x", padx=22)
        opts = {k: tk.BooleanVar(value=True) for k in ("lower", "upper", "digits", "symbols", "avoid_amb")}
        labels = {"lower": "minúsculas (a-z)", "upper": "MAIÚSCULAS (A-Z)", "digits": "números (0-9)", "symbols": "símbolos (!@#...)",
                  "avoid_amb": "evitar caracteres ambíguos (O 0 l 1)"}
        for k, v in opts.items():
            ttk.Checkbutton(w, text=labels[k], variable=v, command=lambda: gen()).pack(anchor="w", padx=22)

        def gen(*a):
            ln.config(text=str(n.get()))
            out.set(gen_password(n.get(), **{k: v.get() for k, v in opts.items()}))
            bits, (lab, col) = strength(out.get())
            meter.config(text=f"{lab} (~{bits:.0f} bits)", foreground=col)
        sc.config(command=gen)

        def cp():
            self.root.clipboard_clear()
            self.root.clipboard_append(out.get())
            self.root.update()
            T.toast(w, "Copiado")

        def use():
            if self.cur is not None:
                self.ents["pw"].delete(0, "end")
                self.ents["pw"].insert(0, out.get())
                self.update_meter()
            w.destroy()
        bf = ttk.Frame(w)
        bf.pack(pady=14)
        T.Button(bf, "Gerar outra", gen).pack(side="left", padx=4)
        T.Button(bf, "Copiar", cp, "primary").pack(side="left", padx=4)
        T.Button(bf, "Usar no item", use).pack(side="left", padx=4)
        gen()


if __name__ == "__main__":
    App()
