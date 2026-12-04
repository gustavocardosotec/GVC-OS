#!/usr/bin/env python3
"""GVC News - leitor de notícias via RSS/Atom com categorias e modo leitura limpo."""
import datetime as dt
import html
import os
import re
import sys
import threading
import tkinter as tk
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import gvc_theme as T
from gvc_theme import C
from gvc_version import get_product_version

APP = "gvc-news"
DEFAULT_FEEDS = [
    {"name": "G1", "url": "https://g1.globo.com/rss/g1/", "cat": "Brasil"},
    {"name": "Agência Brasil", "url": "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml", "cat": "Brasil"},
    {"name": "BBC Brasil", "url": "https://feeds.bbci.co.uk/portuguese/rss.xml", "cat": "Mundo"},
    {"name": "Tecnoblog", "url": "https://tecnoblog.net/feed/", "cat": "Tecnologia"},
    {"name": "Canaltech", "url": "https://canaltech.com.br/rss/", "cat": "Tecnologia"},
    {"name": "Hacker News", "url": "https://hnrss.org/frontpage", "cat": "Tecnologia"},
]
NS = {"atom": "http://www.w3.org/2005/Atom", "content": "http://purl.org/rss/1.0/modules/content/",
      "dc": "http://purl.org/dc/elements/1.2/", "media": "http://search.yahoo.com/mrss/"}


def clean_html(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", "", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "• ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", s)).strip()


def parse_date(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo:
        d = d.astimezone().replace(tzinfo=None)
    return d


def parse_feed(data):
    root = ET.fromstring(data)
    items = []
    if root.tag.endswith("rss") or root.tag.endswith("RDF"):
        for it in root.iter("item"):
            g = lambda t, ns=None: (it.findtext(t) or "").strip() if not ns else (it.findtext(ns, namespaces=NS) or "").strip()
            body = g("content:encoded", "content:encoded") or g("description")
            items.append(dict(title=clean_html(g("title")), link=g("link"), date=parse_date(g("pubDate") or g("dc:date", "dc:date")),
                              text=clean_html(body)))
    else:
        for it in root.findall("atom:entry", NS):
            link = it.find("atom:link[@rel='alternate']", NS)
            if link is None:
                link = it.find("atom:link", NS)
            body = it.findtext("atom:content", namespaces=NS) or it.findtext("atom:summary", namespaces=NS) or ""
            items.append(dict(title=clean_html(it.findtext("atom:title", namespaces=NS) or ""),
                              link=link.get("href") if link is not None else "",
                              date=parse_date(it.findtext("atom:updated", namespaces=NS) or it.findtext("atom:published", namespaces=NS)),
                              text=clean_html(body)))
    return [i for i in items if i["title"]]


class News:
    def __init__(self):
        self.root = T.setup("GVC News", 1120, 720, (860, 520))
        self.path = os.path.join(T.data_dir(APP), "feeds.json")
        self.cache_path = os.path.join(T.data_dir(APP), "cache.json")
        self.feeds = T.load_json(self.path, DEFAULT_FEEDS)
        raw = T.load_json(self.cache_path, {})
        self.cache = {u: [dict(i, date=parse_date(i["date"]) if i.get("date") else None) for i in v] for u, v in raw.items()}
        self.items, self.cat, self.errors = [], "Todas", {}
        self._build()
        self.show()
        self.refresh()
        self.root.mainloop()

    def _build(self):
        r = self.root
        top = ttk.Frame(r)
        top.pack(fill="x", padx=16, pady=(14, 8))
        T.header(top, "News", "Seus feeds RSS num só lugar").pack(side="left")
        T.Button(top, "Feeds", self.manage).pack(side="right")
        T.Button(top, "Atualizar", self.refresh, "primary").pack(side="right", padx=8)
        self.status = ttk.Label(top, text="", style="Muted.TLabel")
        self.status.pack(side="right", padx=8)
        body = ttk.Frame(r)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        side = ttk.Frame(body, width=160)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.catlb = T.listbox(side)
        self.catlb.pack(fill="both", expand=True, padx=(0, 10))
        self.catlb.bind("<<ListboxSelect>>", self.pick_cat)
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.show())
        mid = ttk.Frame(body, width=420)
        mid.pack(side="left", fill="y")
        mid.pack_propagate(False)
        ttk.Entry(mid, textvariable=self.q).pack(fill="x", pady=(0, 8))
        self.tv = ttk.Treeview(mid, columns=("t",), show="tree", selectmode="browse")
        self.tv.column("#0", width=400)
        sb = ttk.Scrollbar(mid, command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", self.read)
        self.tv.tag_configure("src", foreground=C["muted"])
        rd = tk.Frame(body, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        rd.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.title = tk.Label(rd, text="Selecione uma notícia", bg=C["surface"], fg=C["fg"], font=("Inter", 16, "bold"),
                              anchor="w", justify="left", wraplength=480)
        self.title.pack(fill="x", padx=24, pady=(20, 4))
        self.meta = tk.Label(rd, text="", bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w")
        self.meta.pack(fill="x", padx=24)
        bf = tk.Frame(rd, bg=C["surface"])
        bf.pack(fill="x", padx=24, pady=10)
        self.obtn = T.Button(bf, "Abrir no navegador", self.open_link, "primary", width=160)
        self.obtn.pack(side="left")
        self.txt = tk.Text(rd, bg=C["surface"], fg=C["fg"], relief="flat", wrap="word", font=("Inter", 12), padx=24,
                           spacing2=5, spacing3=8, highlightthickness=0, state="disabled", cursor="arrow")
        self.txt.pack(fill="both", expand=True, pady=(0, 16))
        self.rd = rd
        rd.bind("<Configure>", lambda e: self.title.config(wraplength=max(200, e.width - 50)))

    def cats(self):
        return ["Todas"] + sorted({f["cat"] for f in self.feeds})

    def pick_cat(self, e=None):
        s = self.catlb.curselection()
        if s:
            self.cat = self.cats()[s[0]]
            self.show()

    def refresh(self):
        self.status.config(text="Atualizando...")
        self.pending = len(self.feeds)
        for f in self.feeds:
            threading.Thread(target=self.fetch, args=(f,), daemon=True).start()
        if not self.feeds:
            self.status.config(text="")

    def fetch(self, f):
        try:
            req = urllib.request.Request(f["url"], headers={"User-Agent": f"Mozilla/5.0 GVC-News/{get_product_version()}"})
            with urllib.request.urlopen(req, timeout=15) as r:
                items = parse_feed(r.read())[:40]
            self.cache[f["url"]] = items
            self.errors.pop(f["url"], None)
        except Exception as ex:
            self.errors[f["url"]] = str(ex)
        self.root.after(0, self.fetched)

    def fetched(self):
        self.pending -= 1
        if self.pending <= 0:
            T.save_json(self.cache_path, {u: [dict(i, date=i["date"].isoformat() if i["date"] else None) for i in v] for u, v in self.cache.items()})
            self.status.config(text=f"Atualizado {dt.datetime.now():%H:%M}" + (f" • {len(self.errors)} feed(s) com erro" if self.errors else ""))
        self.show()

    def show(self):
        sel = self.catlb.curselection()
        self.catlb.delete(0, "end")
        cats = self.cats()
        for c in cats:
            self.catlb.insert("end", "  " + c)
        self.catlb.selection_set(cats.index(self.cat) if self.cat in cats else 0)
        q = self.q.get().lower()
        self.items = []
        for f in self.feeds:
            if self.cat != "Todas" and f["cat"] != self.cat:
                continue
            for i in self.cache.get(f["url"], []):
                if q in (i["title"] + i["text"]).lower():
                    self.items.append(dict(i, src=f["name"]))
        self.items.sort(key=lambda i: i["date"] or dt.datetime.min, reverse=True)
        self.tv.delete(*self.tv.get_children())
        for n, i in enumerate(self.items[:300]):
            d = i["date"].strftime("%d/%m %H:%M") if i["date"] else ""
            self.tv.insert("", "end", iid=str(n), text=f"{i['title'][:90]}\n{i['src']} • {d}")
        self.tv.configure(style="Treeview")
        ttk.Style().configure("Treeview", rowheight=44)

    def read(self, e=None):
        s = self.tv.selection()
        if not s:
            return
        i = self.items[int(s[0])]
        self.cur = i
        self.title.config(text=i["title"])
        self.meta.config(text=f"{i['src']}  •  {i['date']:%d/%m/%Y %H:%M}" if i["date"] else i["src"])
        self.txt.config(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", i["text"] or "(Sem resumo disponível — abra no navegador para ler a matéria completa.)")
        self.txt.config(state="disabled")

    def open_link(self):
        if getattr(self, "cur", None) and self.cur.get("link"):
            webbrowser.open(self.cur["link"])

    def manage(self):
        w = tk.Toplevel(self.root)
        w.title("Gerenciar feeds")
        w.configure(bg=C["bg"])
        w.geometry("620x460")
        w.transient(self.root)
        lb = T.listbox(w)
        lb.pack(fill="both", expand=True, padx=16, pady=(16, 8))

        def fill():
            lb.delete(0, "end")
            for f in self.feeds:
                lb.insert("end", f"  [{f['cat']}]  {f['name']}  —  {f['url']}")
        fill()
        fr = ttk.Frame(w)
        fr.pack(fill="x", padx=16)
        n, u, c = ttk.Entry(fr, width=14), ttk.Entry(fr, width=34), ttk.Combobox(fr, values=self.cats()[1:], width=12)
        for wd, ph in ((n, "Nome"), (u, "URL do feed"), (c, "Categoria")):
            wd.pack(side="left", padx=3)
        n.insert(0, "")
        c.set("Geral")

        def add():
            if u.get().strip().startswith("http") and n.get().strip():
                self.feeds.append({"name": n.get().strip(), "url": u.get().strip(), "cat": c.get().strip() or "Geral"})
                T.save_json(self.path, self.feeds)
                fill()
                n.delete(0, "end")
                u.delete(0, "end")
                self.show()
                self.refresh()

        def rm():
            s = lb.curselection()
            if s:
                del self.feeds[s[0]]
                T.save_json(self.path, self.feeds)
                fill()
                self.show()
        bf = ttk.Frame(w)
        bf.pack(fill="x", padx=16, pady=12)
        T.Button(bf, "Adicionar", add, "primary").pack(side="left")
        T.Button(bf, "Remover selecionado", rm, "danger", width=150).pack(side="left", padx=8)
        ttk.Label(bf, text="(preencha Nome, URL e Categoria)", style="Muted.TLabel").pack(side="left")


if __name__ == "__main__":
    News()
