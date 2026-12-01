#!/usr/bin/env python3
"""GVC Contatos - agenda de contatos com busca e importação/exportação .vcf/.json."""
import os
import sys
import tkinter as tk
import uuid
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-contatos"
FIELDS = [("name", "Nome"), ("phone", "Telefone"), ("email", "E-mail")]


# ---------- vCard ----------
def vcf_escape(s):
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def vcf_unescape(s):
    out, i = "", 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out += "\n" if s[i + 1] in "nN" else s[i + 1]
            i += 2
        else:
            out += s[i]
            i += 1
    return out


def to_vcf(contacts):
    out = []
    for c in contacts:
        out += ["BEGIN:VCARD", "VERSION:3.0", f"FN:{vcf_escape(c['name'])}", f"N:{vcf_escape(c['name'])};;;;"]
        if c.get("phone"):
            out.append(f"TEL;TYPE=CELL:{vcf_escape(c['phone'])}")
        if c.get("email"):
            out.append(f"EMAIL:{vcf_escape(c['email'])}")
        if c.get("notes"):
            out.append(f"NOTE:{vcf_escape(c['notes'])}")
        out.append("END:VCARD")
    return "\r\n".join(out) + "\r\n"


def from_vcf(text):
    # desdobra linhas continuadas (RFC 6350)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    unfolded = []
    for l in lines:
        if l[:1] in (" ", "\t") and unfolded:
            unfolded[-1] += l[1:]
        else:
            unfolded.append(l)
    res, cur = [], None
    for l in unfolded:
        u = l.strip()
        if u.upper() == "BEGIN:VCARD":
            cur = {"name": "", "phone": "", "email": "", "notes": ""}
        elif u.upper() == "END:VCARD" and cur is not None:
            if not cur["name"]:
                cur["name"] = cur["email"] or cur["phone"] or "Sem nome"
            cur["id"] = uuid.uuid4().hex
            res.append(cur)
            cur = None
        elif cur is not None and ":" in u:
            key, val = u.split(":", 1)
            k = key.split(";")[0].upper()
            if k == "FN":
                cur["name"] = vcf_unescape(val)
            elif k == "N" and not cur["name"]:
                p = [x for x in val.split(";") if x]
                cur["name"] = " ".join(reversed(p[:2])) if p else ""
            elif k == "TEL" and not cur["phone"]:
                cur["phone"] = vcf_unescape(val)
            elif k == "EMAIL" and not cur["email"]:
                cur["email"] = vcf_unescape(val)
            elif k == "NOTE":
                cur["notes"] = vcf_unescape(val)
    return res


class Contatos:
    def __init__(self):
        self.root = T.setup("GVC Contatos", 880, 580, (700, 440))
        self.path = os.path.join(T.data_dir(APP), "contacts.json")
        self.items = T.load_json(self.path, [])
        self.cur = None
        self._build()
        self.fill()
        self.root.mainloop()

    def _build(self):
        r = self.root
        left = ttk.Frame(r, width=300)
        left.pack(side="left", fill="y", padx=(16, 8), pady=16)
        left.pack_propagate(False)
        top = ttk.Frame(left)
        top.pack(fill="x")
        ttk.Label(top, text="Contatos", style="H.TLabel").pack(side="left")
        T.Button(top, "＋", self.new, "primary", width=40).pack(side="right")
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.fill())
        ttk.Entry(left, textvariable=self.q).pack(fill="x", pady=10)
        self.lb = T.listbox(left)
        self.lb.pack(fill="both", expand=True)
        self.lb.bind("<<ListboxSelect>>", self.select)
        self.count = ttk.Label(left, text="", style="Muted.TLabel")
        self.count.pack(anchor="w", pady=(6, 0))
        bf = ttk.Frame(left)
        bf.pack(fill="x", pady=(8, 0))
        T.Button(bf, "Importar", self.import_).pack(side="left")
        T.Button(bf, "Exportar", self.export).pack(side="left", padx=6)

        right = tk.Frame(r, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        right.pack(side="right", fill="both", expand=True, padx=(8, 16), pady=16)
        self.avatar = tk.Label(right, text="👤", bg=C["surface"], fg=C["muted"], font=("Inter", 40))
        self.avatar.pack(pady=(20, 6))
        self.entries = {}
        for k, lab in FIELDS:
            tk.Label(right, text=lab, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=28)
            e = ttk.Entry(right)
            e.pack(fill="x", padx=28, pady=(0, 8))
            self.entries[k] = e
        tk.Label(right, text="Observações", bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w", padx=28)
        self.notes = T.text_widget(right, height=5)
        self.notes.pack(fill="x", padx=28, pady=(0, 10))
        self.msg = tk.Label(right, text="", bg=C["surface"], fg=C["danger"], font=T.FONT_S)
        self.msg.pack()
        bf = tk.Frame(right, bg=C["surface"])
        bf.pack(pady=6)
        T.Button(bf, "Salvar", self.save_cur, "primary").pack(side="left", padx=4)
        T.Button(bf, "Copiar telefone", self.copy_phone).pack(side="left", padx=4)
        T.Button(bf, "Excluir", self.delete, "danger").pack(side="left", padx=4)

    # ---------- lista ----------
    def fill(self):
        q = self.q.get().lower()
        self.view = sorted([c for c in self.items if q in (c["name"] + c.get("phone", "") + c.get("email", "")).lower()],
                           key=lambda c: c["name"].lower())
        self.lb.delete(0, "end")
        for c in self.view:
            self.lb.insert("end", "  " + c["name"])
        self.count.config(text=f"{len(self.items)} contato(s)")

    def select(self, e=None):
        s = self.lb.curselection()
        if s:
            self.load(self.view[s[0]])

    def load(self, c):
        self.cur = c
        for k, _ in FIELDS:
            self.entries[k].delete(0, "end")
            self.entries[k].insert(0, c.get(k, ""))
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", c.get("notes", ""))
        self.avatar.config(text=(c["name"][:1] or "?").upper(), fg=C["accent"])
        self.msg.config(text="")

    def new(self):
        self.cur = {"id": uuid.uuid4().hex, "name": "", "phone": "", "email": "", "notes": "", "_new": True}
        self.load(self.cur)
        self.lb.selection_clear(0, "end")
        self.entries["name"].focus()

    def save_cur(self):
        if self.cur is None:
            return
        name = self.entries["name"].get().strip()
        if not name:
            return self.msg.config(text="O nome é obrigatório.")
        email = self.entries["email"].get().strip()
        if email and ("@" not in email or "." not in email.split("@")[-1]):
            return self.msg.config(text="E-mail inválido.")
        for k, _ in FIELDS:
            self.cur[k] = self.entries[k].get().strip()
        self.cur["notes"] = self.notes.get("1.0", "end").strip()
        if self.cur.pop("_new", False):
            self.items.append(self.cur)
        T.save_json(self.path, self.items)
        self.fill()
        if self.cur in self.view:
            i = self.view.index(self.cur)
            self.lb.selection_set(i)
            self.lb.see(i)
        self.msg.config(text="")
        T.toast(self.root, "✓ Contato salvo")

    def delete(self):
        if self.cur and self.cur in self.items and T.confirm(self.root, "Excluir", f"Excluir {self.cur['name']}?"):
            self.items.remove(self.cur)
            T.save_json(self.path, self.items)
            self.cur = None
            for e in self.entries.values():
                e.delete(0, "end")
            self.notes.delete("1.0", "end")
            self.fill()

    def copy_phone(self):
        p = self.entries["phone"].get().strip()
        if p:
            self.root.clipboard_clear()
            self.root.clipboard_append(p)
            T.toast(self.root, "✓ Telefone copiado")

    # ---------- import / export ----------
    def import_(self):
        f = filedialog.askopenfilename(parent=self.root, filetypes=[("Contatos", "*.vcf *.json"), ("Todos", "*")])
        if not f:
            return
        try:
            if f.lower().endswith(".json"):
                new = T.load_json(f, [])
                new = [{"id": uuid.uuid4().hex, "name": str(c.get("name", "")), "phone": str(c.get("phone", "")),
                        "email": str(c.get("email", "")), "notes": str(c.get("notes", ""))}
                       for c in new if isinstance(c, dict) and c.get("name")]
            else:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    new = from_vcf(fh.read())
        except Exception as ex:
            return T.toast(self.root, f"Erro ao importar: {ex}", 3000)
        have = {(c["name"].lower(), c.get("phone", "")) for c in self.items}
        added = [c for c in new if (c["name"].lower(), c.get("phone", "")) not in have]
        self.items += added
        T.save_json(self.path, self.items)
        self.fill()
        T.toast(self.root, f"{len(added)} contato(s) importado(s)")

    def export(self):
        f = filedialog.asksaveasfilename(parent=self.root, defaultextension=".vcf", initialfile="contatos.vcf",
                                         filetypes=[("vCard", "*.vcf"), ("JSON", "*.json")])
        if not f:
            return
        if f.lower().endswith(".json"):
            T.save_json(f, [{k: c.get(k, "") for k in ("name", "phone", "email", "notes")} for c in self.items])
        else:
            with open(f, "w", encoding="utf-8", newline="") as fh:
                fh.write(to_vcf(self.items))
        T.toast(self.root, "✓ Exportado")


if __name__ == "__main__":
    Contatos()
