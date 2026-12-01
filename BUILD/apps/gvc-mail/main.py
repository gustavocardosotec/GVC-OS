#!/usr/bin/env python3
"""GVC Mail - cliente de e-mail leve IMAP/SMTP (caixa de entrada, leitura, envio e rascunhos)."""
import datetime as dt
import email
import html
import imaplib
import mimetypes
import os
import re
import smtplib
import sys
import threading
import tkinter as tk
import uuid
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import parseaddr, parsedate_to_datetime
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-mail"
PRESETS = {  # provedor: (imap, porta, smtp, porta, ssl_smtp)
    "Gmail (senha de app)": ("imap.gmail.com", 993, "smtp.gmail.com", 465, True),
    "Outlook/Hotmail": ("outlook.office365.com", 993, "smtp.office365.com", 587, False),
    "Yahoo": ("imap.mail.yahoo.com", 993, "smtp.mail.yahoo.com", 465, True),
    "UOL": ("imap.uol.com.br", 993, "smtps.uol.com.br", 465, True),
    "Personalizado": ("", 993, "", 465, True),
}
PAGE = 40


def dh(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def body_of(msg):
    plain, htm, atts = None, None, []
    for part in msg.walk():
        if part.is_multipart():
            continue
        cd = str(part.get("Content-Disposition") or "")
        fn = part.get_filename()
        if fn or "attachment" in cd:
            atts.append((dh(fn or "anexo"), part))
            continue
        ct = part.get_content_type()
        try:
            txt = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="replace")
        except Exception:
            continue
        if ct == "text/plain" and plain is None:
            plain = txt
        elif ct == "text/html" and htm is None:
            htm = txt
    if plain is None and htm:
        t = re.sub(r"(?is)<(script|style).*?</\1>", "", htm)
        t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</h\d>", "\n", t)
        plain = html.unescape(re.sub(r"<[^>]+>", "", t))
        plain = re.sub(r"\n\s*\n\s*\n+", "\n\n", plain).strip()
    return plain or "(sem conteúdo de texto)", atts


class Mail:
    def __init__(self):
        self.root = T.setup("GVC Mail", 1100, 700, (860, 520))
        d = T.data_dir(APP)
        self.cfg_path = os.path.join(d, "account.json")
        self.drafts_path = os.path.join(d, "drafts.json")
        self.cfg = T.load_json(self.cfg_path, {})
        self.drafts = T.load_json(self.drafts_path, [])
        self.pw = self.cfg.get("password", "")
        self.imap = None
        self.folder = "INBOX"
        self.msgs = []          # [{uid, from, subject, date, unread}]
        self.cur_msg = None
        self.lock = threading.Lock()
        self._build()
        if self.cfg.get("user"):
            self.connect()
        else:
            self.root.after(300, self.settings)
        self.root.mainloop()

    # ---------- UI ----------
    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=16, pady=(14, 8))
        T.Button(top, "Escrever", lambda: self.compose(), "primary", icon="✎").pack(side="left")
        T.Button(top, "Atualizar", self.refresh).pack(side="left", padx=8)
        T.Button(top, "Conta", self.settings).pack(side="right")
        self.status = ttk.Label(top, text="", style="Muted.TLabel")
        self.status.pack(side="right", padx=12)

        body = ttk.Frame(r)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        side = ttk.Frame(body, width=170)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.flist = T.listbox(side)
        self.flist.pack(fill="both", expand=True, padx=(0, 10))
        self.flist.bind("<<ListboxSelect>>", self.pick_folder)
        self.flist.insert("end", "  📥  Entrada", "  📤  Enviados", "  📝  Rascunhos", "  🗑  Lixeira")
        self.flist.selection_set(0)
        self.fmap = ["INBOX", "SENT", "DRAFTS", "TRASH"]

        pw = tk.PanedWindow(body, orient="vertical", bg=C["bg"], sashwidth=6, bd=0)
        pw.pack(side="left", fill="both", expand=True)
        lf = ttk.Frame(pw)
        self.tv = ttk.Treeview(lf, columns=("from", "subject", "date"), show="headings", selectmode="browse")
        for c, t, w in (("from", "De", 220), ("subject", "Assunto", 420), ("date", "Data", 120)):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=w)
        sb = ttk.Scrollbar(lf, command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv.tag_configure("unread", font=T.FONT_B)
        self.tv.bind("<<TreeviewSelect>>", self.open_msg)
        self.tv.bind("<Double-1>", self.dbl)
        pw.add(lf, minsize=150, height=260)

        rf = tk.Frame(pw, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        self.subj = tk.Label(rf, text="", bg=C["surface"], fg=C["fg"], font=("Inter", 13, "bold"), anchor="w",
                             wraplength=700, justify="left")
        self.subj.pack(fill="x", padx=14, pady=(10, 0))
        self.meta = tk.Label(rf, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.meta.pack(fill="x", padx=14)
        bf = tk.Frame(rf, bg=C["surface"])
        bf.pack(fill="x", padx=14, pady=6)
        self.btns = [T.Button(bf, "Responder", self.reply, height=28, width=90),
                     T.Button(bf, "Excluir", self.delete, "danger", height=28, width=80)]
        for b in self.btns:
            b.pack(side="left", padx=(0, 6))
        self.attbar = tk.Frame(rf, bg=C["surface"])
        self.attbar.pack(fill="x", padx=14)
        self.view = T.text_widget(rf, state="disabled")
        self.view.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        pw.add(rf, minsize=150)

    def say(self, s):
        self.status.config(text=s)

    # ---------- conta ----------
    def settings(self):
        w = tk.Toplevel(self.root)
        w.title("Conta de e-mail")
        w.configure(bg=C["bg"])
        w.geometry("440x560")
        w.transient(self.root)
        ents = {}

        def row(label, key, show=None, default=""):
            ttk.Label(w, text=label).pack(anchor="w", padx=22, pady=(8, 0))
            e = ttk.Entry(w, show=show) if show else ttk.Entry(w)
            e.insert(0, str(self.cfg.get(key, default)))
            e.pack(fill="x", padx=22)
            ents[key] = e

        ttk.Label(w, text="Provedor").pack(anchor="w", padx=22, pady=(16, 0))
        prov = ttk.Combobox(w, state="readonly", values=list(PRESETS))
        prov.set(self.cfg.get("provider", "Gmail (senha de app)"))
        prov.pack(fill="x", padx=22)
        row("Seu nome", "name")
        row("E-mail / usuário", "user")
        row("Senha (Gmail/Yahoo: use senha de app)", "pw", show="•")
        ents["pw"].delete(0, "end")
        ents["pw"].insert(0, self.pw)
        row("Servidor IMAP", "imap")
        row("Servidor SMTP", "smtp")
        rem = tk.BooleanVar(value=self.cfg.get("remember", False))
        ttk.Checkbutton(w, text="Lembrar senha neste computador (arquivo com permissão 600)",
                        variable=rem).pack(anchor="w", padx=22, pady=10)

        def fill_preset(e=None):
            p = PRESETS[prov.get()]
            if prov.get() != "Personalizado":
                for k, v in (("imap", p[0]), ("smtp", p[2])):
                    ents[k].delete(0, "end")
                    ents[k].insert(0, v)
        prov.bind("<<ComboboxSelected>>", fill_preset)
        if not self.cfg.get("imap"):
            fill_preset()

        def ok():
            self.cfg.update(provider=prov.get(), name=ents["name"].get().strip(), user=ents["user"].get().strip(),
                            imap=ents["imap"].get().strip(), smtp=ents["smtp"].get().strip(), remember=rem.get())
            self.pw = ents["pw"].get()
            save = dict(self.cfg)
            if rem.get():
                save["password"] = self.pw
            T.save_json(self.cfg_path, save)
            os.chmod(self.cfg_path, 0o600)
            w.destroy()
            self.connect()
        T.Button(w, "Salvar e conectar", ok, "primary", width=160).pack(pady=12)

    def preset(self):
        return PRESETS.get(self.cfg.get("provider"), PRESETS["Personalizado"])

    # ---------- IMAP ----------
    def bg(self, fn, done=None, err=None):
        def work():
            try:
                res = fn()
                if done:
                    self.root.after(0, lambda: done(res))
            except Exception as ex:
                self.root.after(0, lambda: (err or self.say)(f"Erro: {ex}"))
        threading.Thread(target=work, daemon=True).start()

    def connect(self):
        self.say("Conectando...")

        def job():
            with self.lock:
                try:
                    if self.imap:
                        self.imap.logout()
                except Exception:
                    pass
                im = imaplib.IMAP4_SSL(self.cfg["imap"], self.preset()[1], timeout=25)
                im.login(self.cfg["user"], self.pw)
                self.imap = im
                self.special = {}
                typ, boxes = im.list()
                for b in boxes or []:
                    s = b.decode(errors="replace")
                    m = re.match(r'\((.*?)\) "(.*?)" (.*)', s)
                    if m:
                        name = m.group(3).strip('"')
                        for flag, key in (("\\Sent", "SENT"), ("\\Drafts", "DRAFTS"), ("\\Trash", "TRASH")):
                            if flag in m.group(1):
                                self.special[key] = name
                return True
        self.bg(job, lambda _: (self.say("Conectado ✓"), self.load_folder()))

    def mailbox(self):
        k = self.fmap[self.flist.curselection()[0]] if self.flist.curselection() else "INBOX"
        if k == "INBOX":
            return "INBOX"
        if k == "DRAFTS":
            return None
        guess = {"SENT": ["Sent", "Sent Items", "Enviados", "INBOX.Sent"],
                 "TRASH": ["Trash", "Deleted Items", "Lixeira", "INBOX.Trash"]}[k]
        return self.special.get(k) or guess[0]

    def pick_folder(self, e=None):
        self.load_folder()

    def refresh(self):
        self.load_folder()

    def load_folder(self):
        self.tv.delete(*self.tv.get_children())
        self.clear_view()
        box = self.mailbox()
        if box is None:
            self.msgs = []
            for d in reversed(self.drafts):
                self.tv.insert("", "end", iid="d" + d["id"], values=(d.get("to", ""), d.get("subject", "(sem assunto)"), d.get("date", "")))
            return self.say(f"{len(self.drafts)} rascunho(s)")
        if not self.imap:
            return self.say("Não conectado — abra 'Conta'.")
        self.say("Carregando...")
        self.folder = box

        def job():
            with self.lock:
                typ, d = self.imap.select(f'"{box}"', readonly=True)
                if typ != "OK":
                    raise RuntimeError(f"Pasta '{box}' indisponível")
                typ, data = self.imap.uid("search", None, "ALL")
                uids = data[0].split()[-PAGE:][::-1]
                out = []
                if uids:
                    typ, resp = self.imap.uid("fetch", b",".join(uids),
                                              "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
                    for i in range(0, len(resp)):
                        it = resp[i]
                        if isinstance(it, tuple):
                            meta = it[0].decode(errors="replace")
                            uid = re.search(r"UID (\d+)", meta)
                            h = email.message_from_bytes(it[1])
                            try:
                                dtv = parsedate_to_datetime(h.get("Date")).strftime("%d/%m/%Y %H:%M")
                            except Exception:
                                dtv = ""
                            who = dh(h.get("To") if box != "INBOX" else h.get("From"))
                            name, addr = parseaddr(who)
                            out.append(dict(uid=uid.group(1) if uid else "", who=name or addr, subject=dh(h.get("Subject")) or "(sem assunto)",
                                            date=dtv, unread="\\Seen" not in meta))
                out.sort(key=lambda m: int(m["uid"] or 0), reverse=True)
                return out

        def done(res):
            self.msgs = res
            for m in res:
                self.tv.insert("", "end", iid=m["uid"], values=(m["who"], m["subject"], m["date"]),
                               tags=("unread",) if m["unread"] else ())
            self.say(f"{len(res)} mensagens")
        self.bg(job, done)

    def clear_view(self):
        self.subj.config(text="")
        self.meta.config(text="")
        for w in self.attbar.winfo_children():
            w.destroy()
        self.view.config(state="normal")
        self.view.delete("1.0", "end")
        self.view.config(state="disabled")
        self.cur_msg = None

    def open_msg(self, e=None):
        s = self.tv.selection()
        if not s:
            return
        iid = s[0]
        if iid.startswith("d"):
            return
        self.say("Abrindo...")

        def job():
            with self.lock:
                typ, data = self.imap.uid("fetch", iid, "(RFC822)")
                return email.message_from_bytes(data[0][1])

        def done(msg):
            text, atts = body_of(msg)
            self.cur_msg = msg
            self.subj.config(text=dh(msg.get("Subject")) or "(sem assunto)")
            self.meta.config(text=f"De: {dh(msg.get('From'))}   •   {dh(msg.get('Date'))}")
            self.view.config(state="normal")
            self.view.delete("1.0", "end")
            self.view.insert("1.0", text)
            self.view.config(state="disabled")
            for w in self.attbar.winfo_children():
                w.destroy()
            for name, part in atts:
                T.Button(self.attbar, "📎 " + name[:28], lambda n=name, p=part: self.save_att(n, p), height=26).pack(side="left", padx=(0, 6), pady=2)
            self.tv.item(iid, tags=())
            self.say("")
            try:  # marca como lido
                def mark():
                    with self.lock:
                        self.imap.select(f'"{self.folder}"')
                        self.imap.uid("store", iid, "+FLAGS", "\\Seen")
                self.bg(mark)
            except Exception:
                pass
        self.bg(job, done)

    def save_att(self, name, part):
        f = filedialog.asksaveasfilename(parent=self.root, initialfile=name, initialdir=os.path.expanduser("~/Downloads"))
        if f:
            with open(f, "wb") as fh:
                fh.write(part.get_payload(decode=True) or b"")
            self.say(f"Anexo salvo em {f}")

    def dbl(self, e):
        s = self.tv.selection()
        if s and s[0].startswith("d"):
            d = next((x for x in self.drafts if "d" + x["id"] == s[0]), None)
            if d:
                self.compose(draft=d)

    def delete(self):
        s = self.tv.selection()
        if not s:
            return
        iid = s[0]
        if iid.startswith("d"):
            self.drafts = [d for d in self.drafts if "d" + d["id"] != iid]
            T.save_json(self.drafts_path, self.drafts)
            return self.load_folder()
        if not T.confirm(self.root, "Excluir", "Mover esta mensagem para a lixeira?"):
            return

        def job():
            with self.lock:
                self.imap.select(f'"{self.folder}"')
                self.imap.uid("store", iid, "+FLAGS", "\\Deleted")
                self.imap.expunge()
        self.bg(job, lambda _: self.load_folder())

    # ---------- escrever ----------
    def reply(self):
        m = self.cur_msg
        if not m:
            return
        subj = dh(m.get("Subject"))
        if not subj.lower().startswith("re:"):
            subj = "Re: " + subj
        body, _ = body_of(m)
        quote = "\n".join("> " + l for l in body.splitlines()[:60])
        self.compose(to=parseaddr(m.get("Reply-To") or m.get("From"))[1], subject=subj,
                     body=f"\n\nEm {dh(m.get('Date'))}, {dh(m.get('From'))} escreveu:\n{quote}")

    def compose(self, to="", subject="", body="", draft=None):
        w = tk.Toplevel(self.root)
        w.title("Nova mensagem")
        w.configure(bg=C["bg"])
        w.geometry("680x560")
        atts = []
        fr = ttk.Frame(w)
        fr.pack(fill="x", padx=16, pady=(14, 0))
        fr.columnconfigure(1, weight=1)
        e_to, e_cc, e_sub = ttk.Entry(fr), ttk.Entry(fr), ttk.Entry(fr)
        for i, (lab, e) in enumerate((("Para", e_to), ("Cc", e_cc), ("Assunto", e_sub))):
            ttk.Label(fr, text=lab, width=8).grid(row=i, column=0, pady=3, sticky="w")
            e.grid(row=i, column=1, sticky="ew", pady=3)
        txt = T.text_widget(w)
        txt.pack(fill="both", expand=True, padx=16, pady=8)
        if draft:
            to, subject, body = draft.get("to", ""), draft.get("subject", ""), draft.get("body", "")
            e_cc.insert(0, draft.get("cc", ""))
        e_to.insert(0, to)
        e_sub.insert(0, subject)
        txt.insert("1.0", body or ("\n\n-- \n" + self.cfg.get("name", "") if body == "" and not draft else ""))
        txt.mark_set("insert", "1.0")
        al = ttk.Label(w, text="", style="Muted.TLabel")
        al.pack(anchor="w", padx=16)
        msg = ttk.Label(w, text="", foreground=C["danger"])
        msg.pack(anchor="w", padx=16)

        def attach():
            for f in filedialog.askopenfilenames(parent=w):
                atts.append(f)
            al.config(text="Anexos: " + ", ".join(os.path.basename(a) for a in atts))

        def save_draft():
            d = dict(id=draft["id"] if draft else uuid.uuid4().hex, to=e_to.get(), cc=e_cc.get(), subject=e_sub.get(),
                     body=txt.get("1.0", "end").rstrip(), date=dt.datetime.now().strftime("%d/%m/%Y %H:%M"))
            self.drafts = [x for x in self.drafts if x["id"] != d["id"]] + [d]
            T.save_json(self.drafts_path, self.drafts)
            w.destroy()
            self.say("Rascunho salvo")
            if self.mailbox() is None:
                self.load_folder()

        def send():
            if not e_to.get().strip():
                return msg.config(text="Informe o destinatário.")
            m = EmailMessage()
            m["From"] = f"{self.cfg.get('name', '')} <{self.cfg['user']}>"
            m["To"] = e_to.get()
            if e_cc.get().strip():
                m["Cc"] = e_cc.get()
            m["Subject"] = e_sub.get()
            m["Date"] = email.utils.formatdate(localtime=True)
            m["Message-ID"] = email.utils.make_msgid()
            m.set_content(txt.get("1.0", "end"))
            for a in atts:
                ct = mimetypes.guess_type(a)[0] or "application/octet-stream"
                with open(a, "rb") as fh:
                    m.add_attachment(fh.read(), maintype=ct.split("/")[0], subtype=ct.split("/")[1],
                                     filename=os.path.basename(a))
            msg.config(text="Enviando...", foreground=C["muted"])

            def job():
                p = self.preset()
                host, port, ssl = self.cfg["smtp"], p[3], p[4]
                s = smtplib.SMTP_SSL(host, port, timeout=30) if ssl else smtplib.SMTP(host, port, timeout=30)
                with s:
                    if not ssl:
                        s.starttls()
                    s.login(self.cfg["user"], self.pw)
                    s.send_message(m)
                return True

            def done(_):
                if draft:
                    self.drafts = [x for x in self.drafts if x["id"] != draft["id"]]
                    T.save_json(self.drafts_path, self.drafts)
                w.destroy()
                self.say("Mensagem enviada ✓")
            self.bg(job, done, lambda t: msg.config(text=t, foreground=C["danger"]))

        bf = ttk.Frame(w)
        bf.pack(fill="x", padx=16, pady=(0, 14))
        T.Button(bf, "Enviar", send, "primary", icon="➤").pack(side="left")
        T.Button(bf, "Anexar", attach).pack(side="left", padx=6)
        T.Button(bf, "Salvar rascunho", save_draft, width=130).pack(side="left")
        T.Button(bf, "Descartar", w.destroy, "danger").pack(side="right")
        (e_to if not to else txt).focus()


if __name__ == "__main__":
    Mail()
