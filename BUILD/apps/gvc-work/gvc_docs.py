#!/usr/bin/env python3
"""GVC DOCS - editor de texto rico leve do GVC WORK.
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
Formatos: .gvcdoc (HTML limpo), .html, .docx, .txt e exportação para PDF limpo (papel branco, A4).
"""
import base64
import html
import os
import re
import sys
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
import gvc_ooxml  # noqa: E402
from gvc_common import Gtk, Gdk, GdkPixbuf, GLib  # noqa: E402
import gi  # noqa: E402

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

OBJ = "￼"
ALIGN_PANGO = {"left": Gtk.Justification.LEFT, "center": Gtk.Justification.CENTER,
               "right": Gtk.Justification.RIGHT, "fill": Gtk.Justification.FILL}
DEF_FMT = {"b": False, "i": False, "u": False, "fam": None, "size": None, "fg": None}
OPEN_FORMATS = [("Word (.docx)", ["*.docx"]), ("Documentos GVC DOCS", ["*.gvcdoc"]),
                ("HTML", ["*.html", "*.htm"]), ("Texto", ["*.txt"])]
SAVE_FORMATS = [("Word (.docx) — padrão", "docx"), ("Documento GVC (.gvcdoc)", "gvcdoc"), ("PDF (limpo)", "pdf"),
                ("HTML", "html"), ("Texto simples", "txt")]


def pb_to_png(pb):
    ok, data = pb.save_to_bufferv("png", [], [])
    return data


def png_to_pb(data):
    loader = GdkPixbuf.PixbufLoader()
    loader.write(data)
    loader.close()
    return loader.get_pixbuf()


# =========================================================================== modelo <-> HTML
def model_to_html(paras, title="Documento"):
    out = ['<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">',
           '<meta name="generator" content="GVC DOCS - GVC Dev (Gustavo Vicente Cardoso)">',
           f"<title>{html.escape(title)}</title>",
           "<style>body{font-family:'Liberation Sans',Arial,sans-serif;font-size:12pt;max-width:800px;margin:2em auto;color:#111}"
           "p{margin:0 0 .4em}img{max-width:100%}</style></head><body>"]
    for p in paras:
        al = p.get("align", "left")
        css = {"fill": "justify"}.get(al, al)
        inner = []
        for r in p["runs"]:
            if r[0] == "i":
                inner.append('<img src="data:image/png;base64,%s" alt="">' % base64.b64encode(r[1]).decode())
                continue
            _, text, f = r
            st = []
            if f.get("fam"):
                st.append("font-family:'%s'" % f["fam"].replace("'", ""))
            if f.get("size"):
                st.append("font-size:%gpt" % f["size"])
            if f.get("b"):
                st.append("font-weight:bold")
            if f.get("i"):
                st.append("font-style:italic")
            if f.get("u"):
                st.append("text-decoration:underline")
            if f.get("fg"):
                st.append("color:%s" % f["fg"])
            t = html.escape(text).replace("\t", "&emsp;")
            inner.append('<span style="%s">%s</span>' % (";".join(st), t) if st else t)
        out.append('<p style="text-align:%s">%s</p>' % (css, "".join(inner) or "<br>"))
    out.append("</body></html>\n")
    return "\n".join(out)


class _HTMLToModel(HTMLParser):
    BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "blockquote", "pre"}
    HEAD = {"h1": 24, "h2": 20, "h3": 16, "h4": 14, "h5": 12, "h6": 11}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.stack, self.cur, self.align = [], [dict(DEF_FMT)], [], "left"
        self.skip = 0
        self.new_para()

    def new_para(self):
        self.cur = []
        self.paras.append({"align": self.align, "runs": self.cur})

    @staticmethod
    def parse_style(st, f):
        for decl in (st or "").split(";"):
            if ":" not in decl:
                continue
            k, v = (s.strip().strip("'\"") for s in decl.split(":", 1))
            k = k.lower()
            if k == "font-family":
                f["fam"] = v.split(",")[0].strip().strip("'\"") or None
            elif k == "font-size":
                m = re.match(r"([\d.]+)(pt|px)", v)
                if m:
                    f["size"] = float(m.group(1)) * (0.75 if m.group(2) == "px" else 1)
            elif k == "font-weight":
                f["b"] = v in ("bold", "700", "800", "900")
            elif k == "font-style":
                f["i"] = v == "italic"
            elif k == "text-decoration":
                f["u"] = "underline" in v
            elif k == "color" and re.match(r"#[0-9a-fA-F]{6}$", v):
                f["fg"] = v.upper()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "title", "head"):
            self.skip += 1
            return
        if tag in self.BLOCK:
            if self.cur:
                self.new_para()
            ta = re.search(r"text-align:\s*(\w+)", a.get("style", ""))
            al = {"justify": "fill"}.get(ta.group(1), ta.group(1)) if ta else a.get("align", "left")
            self.paras[-1]["align"] = al if al in ("left", "center", "right", "fill") else "left"
            self.align = "left"
        f = dict(self.stack[-1])
        if tag in ("b", "strong") or tag in self.HEAD:
            f["b"] = True
        if tag in self.HEAD:
            f["size"] = self.HEAD[tag]
        if tag in ("i", "em"):
            f["i"] = True
        if tag == "u":
            f["u"] = True
        self.parse_style(a.get("style"), f)
        if tag == "font" and a.get("color") and re.match(r"#[0-9a-fA-F]{6}$", a["color"]):
            f["fg"] = a["color"].upper()
        self.stack.append(f)
        if tag == "br":
            self.new_para()
            self.paras[-1]["align"] = self.paras[-2]["align"]
        elif tag == "img" and (a.get("src") or "").startswith("data:image"):
            try:
                self.cur.append(("i", base64.b64decode(a["src"].split(",", 1)[1])))
            except Exception:
                pass

    def handle_endtag(self, tag):
        if tag in ("style", "script", "title", "head"):
            self.skip = max(0, self.skip - 1)
            return
        if len(self.stack) > 1:
            self.stack.pop()
        if tag in self.BLOCK:
            self.new_para()

    def handle_data(self, data):
        if self.skip:
            return
        data = data.replace("\r", "")
        if not data.strip() and ("\n" in data):
            return
        data = re.sub(r"[ \n]+", " ", data)
        if data:
            self.cur.append(("t", data, dict(self.stack[-1])))


def html_to_model(text):
    p = _HTMLToModel()
    p.feed(text)
    paras = [x for x in p.paras]
    while len(paras) > 1 and not paras[-1]["runs"]:
        paras.pop()
    return paras or [{"align": "left", "runs": []}]


def text_to_model(text):
    return [{"align": "left", "runs": [("t", line, dict(DEF_FMT))] if line else []} for line in text.replace("\r\n", "\n").split("\n")]


def model_to_text(paras):
    return "\n".join("".join(r[1] for r in p["runs"] if r[0] == "t") for p in paras)


# =========================================================================== modelo -> PDF (limpo, A4, papel branco)
def export_pdf(paras, path, default_font, default_size=12.0):
    PW, PH, M = 595.0, 842.0, 56.7
    surf = cairo.PDFSurface(path, PW, PH)
    surf.set_metadata(cairo.PDF_METADATA_CREATOR, "GVC DOCS - GVC Dev")
    cr = cairo.Context(surf)
    width = PW - 2 * M
    y = M

    def new_page():
        nonlocal y
        cr.show_page()
        y = M

    def layout_for(runs, align):
        lay = PangoCairo.create_layout(cr)
        PangoCairo.context_set_resolution(lay.get_context(), 72)
        lay.set_width(int(width * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        lay.set_alignment({"left": Pango.Alignment.LEFT, "center": Pango.Alignment.CENTER,
                           "right": Pango.Alignment.RIGHT, "fill": Pango.Alignment.LEFT}[align])
        lay.set_justify(align == "fill")
        first = next((r[2] for r in runs if r[0] == "t"), DEF_FMT)
        lay.set_font_description(Pango.FontDescription("%s %g" % (first.get("fam") or default_font, first.get("size") or default_size)))
        mk = []
        for r in runs:
            _, text, f = r
            at = 'font_family="%s" font_size="%d" foreground="%s"' % (
                html.escape(f.get("fam") or default_font, True), int((f.get("size") or default_size) * 1024), f.get("fg") or "#000000")
            if f.get("b"):
                at += ' weight="bold"'
            if f.get("i"):
                at += ' style="italic"'
            if f.get("u"):
                at += ' underline="single"'
            mk.append("<span %s>%s</span>" % (at, html.escape(text)))
        lay.set_markup("".join(mk) if mk else " ")
        if not mk:
            lay.set_markup('<span font_size="%d"> </span>' % int(default_size * 1024))
        return lay

    def draw_text(runs, align):
        nonlocal y
        lay = layout_for(runs, align)
        it = lay.get_iter()
        while True:
            _ink, logical = it.get_line_extents()
            top, h = logical.y / Pango.SCALE, logical.height / Pango.SCALE
            if y + h > PH - M and y > M:
                new_page()
            cr.set_source_rgb(0, 0, 0)
            cr.move_to(M + logical.x / Pango.SCALE, y + it.get_baseline() / Pango.SCALE - top)
            PangoCairo.show_layout_line(cr, it.get_line_readonly())
            y += h
            if not it.next_line():
                break
        y += 4

    for p in paras:
        al, seg = p.get("align", "left"), []
        for r in p["runs"] + [("end",)]:
            if r[0] == "t":
                seg.append(r)
                continue
            if seg or (r[0] == "end" and not p["runs"]):
                draw_text(seg, al)
                seg = []
            if r[0] == "i":
                pb = png_to_pb(r[1])
                w, h = pb.get_width() * 0.75, pb.get_height() * 0.75
                if w > width:
                    h, w = h * width / w, width
                if h > PH - 2 * M:
                    w, h = w * (PH - 2 * M) / h, PH - 2 * M
                if y + h > PH - M and y > M:
                    new_page()
                cr.save()
                cr.translate(M + {"center": (width - w) / 2, "right": width - w}.get(al, 0), y)
                cr.scale(w / pb.get_width(), h / pb.get_height())
                Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                cr.paint()
                cr.restore()
                y += h + 4
    surf.finish()


# =========================================================================== janela
class DocsWindow(C.DocWindow):
    APP_TITLE = "GVC DOCS"

    def __init__(self):
        super().__init__((1000, 720))
        self.families = C.font_families()
        self.def_font = C.default_font(self.families)
        self.def_size = 12
        self.pending = None          # formatação pendente (sem seleção)
        self.pending_align = None    # (linha, alinhamento) para linha vazia
        self.guard = False
        self.case_step = 0

        self.buf = Gtk.TextBuffer()
        self.view = Gtk.TextView(buffer=self.buf)
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.set_left_margin(76)
        self.view.set_right_margin(76)
        self.view.set_top_margin(78)
        self.view.set_bottom_margin(72)
        self.view.set_pixels_below_lines(3)
        self.view.get_style_context().add_class("gvc-paper")
        self.apply_default_font()

        # menu
        menu = [
            ("Arquivo", [("Novo", "<Primary>n", self.action_new), ("Abrir...", "<Primary>o", self.action_open),
                         ("Salvar", "<Primary>s", self.action_save), ("Salvar como...", "<Primary><Shift>s", self.action_save_as),
                         ("Exportar para PDF...", "<Primary><Shift>e", self.action_export_pdf), None,
                         ("Fechar", "<Primary>q", self.close)]),
            ("Editar", [("Desfazer", "<Primary>z", lambda: self.undo.do_undo()), ("Refazer", "<Primary>y", lambda: self.undo.do_redo()),
                        None, ("Selecionar tudo", "<Primary>a", lambda: self.buf.select_range(self.buf.get_start_iter(), self.buf.get_end_iter()))]),
            ("Formatar", [("Negrito", "<Primary>b", lambda: self.toggle_fmt("b")), ("Itálico", "<Primary>i", lambda: self.toggle_fmt("i")),
                          ("Sublinhado", "<Primary>u", lambda: self.toggle_fmt("u")), None,
                          ("MAIÚSCULA", "<Primary><Shift>u", lambda: self.change_case("upper")),
                          ("minúscula", "<Primary><Shift>l", lambda: self.change_case("lower")),
                          ("Capitalizar Cada Palavra", "<Primary><Shift>k", lambda: self.change_case("cap")),
                          ("Alternar maiúscula/minúscula", "<Shift>F3", lambda: self.change_case("cycle")), None,
                          ("Alinhar à esquerda", "<Primary>l", lambda: self.set_align("left")),
                          ("Centralizar", "<Primary>e", lambda: self.set_align("center")),
                          ("Alinhar à direita", "<Primary>r", lambda: self.set_align("right")),
                          ("Justificar", "<Primary>j", lambda: self.set_align("fill"))]),
            ("Inserir", [("Imagem...", None, self.insert_image)]),
            ("Ajuda", [("Sobre o GVC DOCS", None, self.about)]),
        ]
        bar = C.build_menubar(self, menu)

        # barra de ferramentas
        self.font_combo = Gtk.ComboBoxText.new_with_entry()
        for f in self.families:
            self.font_combo.append_text(f)
        self.font_combo.get_child().set_width_chars(16)
        self.font_combo.get_child().set_text(self.def_font)
        self.font_combo.connect("changed", self.on_font)
        self.size_spin = Gtk.SpinButton.new_with_range(6, 96, 1)
        self.size_spin.set_value(self.def_size)
        self.size_spin.connect("value-changed", self.on_size)
        self.tb = {}
        self.tb["b"] = C.button(markup="<b>N</b>", tooltip="Negrito (Ctrl+B)", toggle=True, handler=lambda w: self.on_toggle("b", w))
        self.tb["i"] = C.button(markup="<i>I</i>", tooltip="Itálico (Ctrl+I)", toggle=True, handler=lambda w: self.on_toggle("i", w))
        self.tb["u"] = C.button(markup="<u>S</u>", tooltip="Sublinhado (Ctrl+U)", toggle=True, handler=lambda w: self.on_toggle("u", w))
        self.color_btn = C.button("A", tooltip="Cor do texto", handler=lambda w: self.pick_color())
        aligns = [C.button(icon=f"format-justify-{n}-symbolic", tooltip=t, handler=lambda w, a=a: self.set_align(a))
                  for n, t, a in (("left", "Esquerda (Ctrl+L)", "left"), ("center", "Centro (Ctrl+E)", "center"),
                                  ("right", "Direita (Ctrl+R)", "right"), ("fill", "Justificado (Ctrl+J)", "fill"))]
        case_btn = C.button("Aa", tooltip="Alternar MAIÚSCULA / minúscula / Capitalizar (Shift+F3)", handler=lambda w: self.change_case("cycle"))
        up_btn = C.button("AA", tooltip="MAIÚSCULA (Ctrl+Shift+U)", handler=lambda w: self.change_case("upper"))
        lo_btn = C.button("aa", tooltip="minúscula (Ctrl+Shift+L)", handler=lambda w: self.change_case("lower"))
        img_btn = C.button("Imagem", icon="insert-image-symbolic", tooltip="Inserir imagem local", handler=lambda w: self.insert_image())
        paper = C.button("Papel escuro", tooltip="Alternar papel branco/escuro (só visual)",
                         toggle=True, handler=self.on_paper)
        self.paper_button = paper
        toolbar = C.toolbar_row(self.font_combo, self.size_spin, "|", self.tb["b"], self.tb["i"], self.tb["u"], self.color_btn, "|",
                                *aligns, "|", up_btn, lo_btn, case_btn, "|", img_btn, paper)

        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        workspace = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        workspace.set_halign(Gtk.Align.CENTER)
        workspace.set_border_width(28)
        workspace.get_style_context().add_class("gvc-docs-workspace")
        self.page = Gtk.Frame()
        self.page.set_shadow_type(Gtk.ShadowType.NONE)
        self.page.set_size_request(794, 1123)
        self.page.get_style_context().add_class("gvc-paper-page")
        self.page.add(self.view)
        paper.set_active(True)
        workspace.pack_start(self.page, False, False, 0)
        sw.add(workspace)
        self.status = C.status_label()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w, exp in ((bar, False), (toolbar, False), (sw, True), (self.status, False)):
            box.pack_start(w, exp, exp, 0)
        self.add(box)

        self.buf.connect_after("insert-text", self.on_inserted)
        self.buf.connect("changed", self.on_changed)
        self.buf.connect("mark-set", self.on_mark_set)
        self.undo = C.UndoStack(self.capture, self.restore)
        self.update_status()

    # ------------------------------------------------------------------ tags
    def apply_default_font(self):
        self.view.override_font(Pango.FontDescription("%s %d" % (self.def_font, self.def_size)))

    def tag(self, name):
        t = self.buf.get_tag_table().lookup(name)
        if t:
            return t
        kind, _, val = name.partition(":")
        props = {"b": {"weight": Pango.Weight.BOLD}, "i": {"style": Pango.Style.ITALIC},
                 "u": {"underline": Pango.Underline.SINGLE}, "fam": {"family": val},
                 "size": {"size-points": float(val) if kind == "size" else 0}, "fg": {"foreground": val},
                 "al": {"justification": ALIGN_PANGO.get(val, Gtk.Justification.LEFT)}}[kind]
        return self.buf.create_tag(name, **props)

    def fmt_tags(self, it):
        """Formatação (dict) dos caracteres após `it`."""
        f = dict(DEF_FMT)
        for t in it.get_tags():
            n = t.get_property("name") or ""
            k, _, v = n.partition(":")
            if k in ("b", "i", "u"):
                f[k] = True
            elif k == "fam":
                f["fam"] = v
            elif k == "size":
                f["size"] = float(v)
            elif k == "fg":
                f["fg"] = v
        return f

    def remove_prefix(self, prefix, s, e):
        names = []
        self.buf.get_tag_table().foreach(lambda t, _d: names.append(t.get_property("name")), None)
        for n in names:
            if n and (n == prefix or n.startswith(prefix + ":")):
                self.buf.remove_tag_by_name(n, s, e)

    def apply_fmt(self, f, s, e):
        for k in ("b", "i", "u"):
            self.remove_prefix(k, s, e) if not f.get(k) else self.buf.apply_tag(self.tag(k), s, e)
        for k, fmt in (("fam", "fam:%s"), ("size", "size:%g"), ("fg", "fg:%s")):
            self.remove_prefix(k, s, e)
            if f.get(k):
                self.buf.apply_tag(self.tag(fmt % f[k]), s, e)

    # ------------------------------------------------------------------ digitação com formatação herdada
    def on_inserted(self, buf, loc, text, length):
        if self.guard or len(text) != 1:
            return
        end = loc.copy()
        start = end.copy()
        start.backward_char()
        if self.pending is not None:
            f = self.pending
        elif not start.starts_line():
            p = start.copy()
            p.backward_char()
            f = self.fmt_tags(p)
        elif not end.ends_line():
            f = self.fmt_tags(end)
        else:
            f = dict(DEF_FMT)
        self.guard = True
        self.apply_fmt(f, start, end)
        ln = end.get_line()
        if text == "\n":
            self.pending = None
            prev_al = self.line_align(ln - 1)
            ls = self.buf.get_iter_at_line(ln)
            le = ls.copy()
            le.forward_to_line_end()
            if prev_al != "left":
                if le.get_offset() > ls.get_offset():
                    self.set_line_align(ln, prev_al)
                else:
                    self.pending_align = (ln, prev_al)
        else:
            if self.pending_align and self.pending_align[0] == ln:
                self.set_line_align(ln, self.pending_align[1])
                self.pending_align = None
            else:
                al = self.line_align(ln)
                if al != "left":
                    self.set_line_align(ln, al)
            self.pending = None
        self.guard = False

    def line_align(self, ln):
        if ln < 0:
            return "left"
        it = self.buf.get_iter_at_line(ln)
        for t in it.get_tags():
            n = t.get_property("name") or ""
            if n.startswith("al:"):
                return n[3:]
        if it.ends_line() and self.pending_align and self.pending_align[0] == ln:
            return self.pending_align[1]
        return "left"

    def set_line_align(self, ln, al):
        s = self.buf.get_iter_at_line(ln)
        e = s.copy()
        if not e.ends_line():
            e.forward_to_line_end()
        if e.get_offset() == s.get_offset():
            self.pending_align = (ln, al)
            return
        e.forward_char() if not e.is_end() else None
        self.remove_prefix("al", s, e)
        if al != "left":
            self.buf.apply_tag(self.tag("al:" + al), s, e)

    def set_align(self, al):
        was = self.guard
        self.guard = True
        b = self.buf.get_selection_bounds()
        cur = self.buf.get_iter_at_mark(self.buf.get_insert())
        l1, l2 = (b[0].get_line(), b[1].get_line()) if b else (cur.get_line(), cur.get_line())
        for ln in range(l1, l2 + 1):
            self.set_line_align(ln, al)
        self.guard = was
        self.view.grab_focus()
        self.undo.changed()
        self.set_modified()

    # ------------------------------------------------------------------ botões de formatação
    def on_toggle(self, key, widget):
        if self.guard:
            return
        self.toggle_fmt(key, widget.get_active())

    def toggle_fmt(self, key, state=None):
        b = self.buf.get_selection_bounds()
        if b:
            s, e = b
            if state is None:
                state = not self.all_have(s, e, key)
            self.guard = True
            (self.buf.apply_tag if state else self.buf.remove_tag)(self.tag(key), s, e)
            self.guard = False
            self.undo.changed()
            self.set_modified()
        else:
            cur = self.buf.get_iter_at_mark(self.buf.get_insert())
            f = dict(self.pending if self.pending is not None else self.cursor_fmt(cur))
            f[key] = (not f[key]) if state is None else state
            self.pending = f
        self.sync_toolbar()
        self.view.grab_focus()

    def all_have(self, s, e, key):
        it = s.copy()
        while it.compare(e) < 0:
            if key not in [t.get_property("name") for t in it.get_tags()]:
                return False
            it.forward_char()
        return True

    def cursor_fmt(self, cur):
        it = cur.copy()
        if it.starts_line() or not it.backward_char():
            return self.fmt_tags(cur) if not cur.is_end() and not cur.ends_line() else dict(DEF_FMT)
        return self.fmt_tags(it)

    def apply_to_selection_or_pending(self, **kv):
        b = self.buf.get_selection_bounds()
        if b:
            f = None
            self.guard = True
            s, e = b
            for k, v in kv.items():
                self.remove_prefix(k, s, e)
                if v:
                    self.buf.apply_tag(self.tag({"fam": "fam:%s", "size": "size:%g", "fg": "fg:%s"}[k] % v), s, e)
            self.guard = False
            self.undo.changed()
            self.set_modified()
        else:
            cur = self.buf.get_iter_at_mark(self.buf.get_insert())
            f = dict(self.pending if self.pending is not None else self.cursor_fmt(cur))
            f.update(kv)
            self.pending = f
        self.view.grab_focus()

    def on_font(self, combo):
        if self.guard:
            return
        name = combo.get_child().get_text().strip()
        if name in self.families:
            self.apply_to_selection_or_pending(fam=name)

    def on_size(self, spin):
        if not self.guard:
            self.apply_to_selection_or_pending(size=float(spin.get_value()))

    def pick_color(self):
        col = C.ask_color(self, "Cor do texto")
        if col:
            self.apply_to_selection_or_pending(fg=col)

    def on_paper(self, w):
        ctx = self.view.get_style_context()
        if w.get_active():
            ctx.add_class("gvc-paper")
            self.page.get_style_context().remove_class("gvc-paper-page-dark")
            w.set_label("Papel escuro")
        else:
            ctx.remove_class("gvc-paper")
            self.page.get_style_context().add_class("gvc-paper-page-dark")
            w.set_label("Papel branco")

    def on_mark_set(self, buf, it, mark):
        if mark.get_name() == "insert":
            self.pending = None
            if self.pending_align and self.pending_align[0] != it.get_line():
                self.pending_align = None
            self.sync_toolbar()
            self.update_status()

    def sync_toolbar(self):
        cur = self.buf.get_iter_at_mark(self.buf.get_insert())
        b = self.buf.get_selection_bounds()
        f = self.pending if self.pending is not None else (self.fmt_tags(b[0]) if b else self.cursor_fmt(cur))
        self.guard = True
        for k in ("b", "i", "u"):
            self.tb[k].set_active(bool(f.get(k)))
        self.font_combo.get_child().set_text(f.get("fam") or self.def_font)
        self.size_spin.set_value(f.get("size") or self.def_size)
        self.guard = False

    def on_changed(self, buf):
        self.update_status()
        if not self.guard and not self.undo.suspended:
            self.set_modified()
            self.undo.changed()

    def update_status(self):
        cur = self.buf.get_iter_at_mark(self.buf.get_insert())
        text = self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False)
        words = len(text.replace(OBJ, " ").split())
        self.status.set_text(f"Linha {cur.get_line() + 1}, Col {cur.get_line_offset() + 1}   |   {words} palavras   |   {len(text)} caracteres")

    # ------------------------------------------------------------------ MAIÚSCULA / minúscula / Capitalizar
    def change_case(self, mode):
        b = self.buf.get_selection_bounds()
        if not b:
            return
        s, e = b
        start_off = s.get_offset()
        runs = list(self.iter_runs(s, e))
        text = "".join(r[1] if r[0] == "t" else OBJ for r in runs)
        if mode == "cycle":
            mode = ("upper", "lower", "cap")[self.case_step % 3]
            self.case_step += 1
        if mode == "upper":
            new = "".join(c.upper() if len(c.upper()) == 1 else c for c in text)
        elif mode == "lower":
            new = "".join(c.lower() if len(c.lower()) == 1 else c for c in text)
        else:
            chars, prev_alpha = [], False
            for c in text:
                x = (c.lower() if prev_alpha else c.upper()) if c.isalpha() else c
                chars.append(x if len(x) == 1 else c)
                prev_alpha = c.isalpha() or (prev_alpha and c in "'’")
            new = "".join(chars)
        self.guard = True
        pos = 0
        for r in runs:
            n = len(r[1]) if r[0] == "t" else 1
            if r[0] == "t":
                a = self.buf.get_iter_at_offset(start_off + pos)
                z = self.buf.get_iter_at_offset(start_off + pos + n)
                tags = [t for t in a.get_tags()]
                self.buf.delete(a, z)
                a = self.buf.get_iter_at_offset(start_off + pos)
                self.buf.insert(a, new[pos:pos + n])
                a = self.buf.get_iter_at_offset(start_off + pos)
                z = self.buf.get_iter_at_offset(start_off + pos + n)
                for t in tags:
                    self.buf.apply_tag(t, a, z)
            pos += n
        self.buf.select_range(self.buf.get_iter_at_offset(start_off), self.buf.get_iter_at_offset(start_off + len(new)))
        self.guard = False
        self.undo.changed()
        self.set_modified()

    # ------------------------------------------------------------------ buffer <-> modelo
    def iter_runs(self, s, e):
        """Trechos ('t', texto, fmt) e ('i', pixbuf) entre s e e (sem quebras de linha)."""
        it = s.copy()
        while it.compare(e) < 0:
            nxt = it.copy()
            if not nxt.forward_to_tag_toggle(None) or nxt.compare(e) > 0:
                nxt = e.copy()
            seg = self.buf.get_text(it, nxt, True)
            f = self.fmt_tags(it)
            off = it.get_offset()
            pieces = re.split("(%s)" % OBJ, seg)
            for pc in pieces:
                if pc == OBJ:
                    pb = self.buf.get_iter_at_offset(off).get_pixbuf()
                    yield ("i", pb)
                    off += 1
                elif pc:
                    yield ("t", pc, f)
                    off += len(pc)
            it = nxt

    def to_model(self):
        paras = []
        for ln in range(self.buf.get_line_count()):
            s = self.buf.get_iter_at_line(ln)
            e = s.copy()
            if not e.ends_line():
                e.forward_to_line_end()
            runs = []
            for r in self.iter_runs(s, e):
                if r[0] == "i":
                    if r[1] is not None:
                        runs.append(("i", pb_to_png(r[1])))
                else:
                    runs.append(r)
            paras.append({"align": self.line_align(ln), "runs": runs})
        return paras

    def load_model(self, paras):
        self.guard = True
        self.buf.set_text("")
        for i, p in enumerate(paras):
            if i:
                self.buf.insert(self.buf.get_end_iter(), "\n")
            ls = self.buf.get_end_iter().get_offset()
            for r in p["runs"]:
                if r[0] == "i":
                    try:
                        self.buf.insert_pixbuf(self.buf.get_end_iter(), png_to_pb(r[1]))
                    except GLib.Error:
                        pass
                else:
                    a = self.buf.get_end_iter().get_offset()
                    self.buf.insert(self.buf.get_end_iter(), r[1])
                    self.apply_fmt(r[2], self.buf.get_iter_at_offset(a), self.buf.get_end_iter())
            if p.get("align", "left") != "left":
                s = self.buf.get_iter_at_offset(ls)
                e = self.buf.get_end_iter()
                if e.get_offset() > ls:
                    self.buf.apply_tag(self.tag("al:" + p["align"]), s, e)
        self.guard = False
        self.buf.place_cursor(self.buf.get_start_iter())
        self.update_status()

    def capture(self):
        return (self.to_model(), self.buf.get_iter_at_mark(self.buf.get_insert()).get_offset())

    def restore(self, state):
        self.load_model(state[0])
        self.buf.place_cursor(self.buf.get_iter_at_offset(min(state[1], self.buf.get_char_count())))
        self.set_modified()

    # ------------------------------------------------------------------ imagens
    def insert_image(self):
        path = C.ask_open(self, "Inserir imagem", [("Imagens", ["*.png", "*.jpg", "*.jpeg", "*.gif", "*.bmp", "*.webp"])], self.start_dir())
        if not path:
            return
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path)
        except GLib.Error as exc:
            C.message(self, "Não foi possível abrir a imagem", str(exc), Gtk.MessageType.ERROR)
            return
        mw, mh = 640, 800
        if pb.get_width() > mw or pb.get_height() > mh:
            k = min(mw / pb.get_width(), mh / pb.get_height())
            pb = pb.scale_simple(int(pb.get_width() * k), int(pb.get_height() * k), GdkPixbuf.InterpType.BILINEAR)
        self.buf.delete_selection(True, True)
        self.buf.insert_pixbuf(self.buf.get_iter_at_mark(self.buf.get_insert()), pb)
        self.view.grab_focus()

    # ------------------------------------------------------------------ arquivo
    def action_new(self):
        if not self.save_before_continue():
            return
        self.load_model([{"align": "left", "runs": []}])
        self.path = None
        self.set_modified(False)
        self.undo.reset()
        self.update_title()

    def action_open(self):
        if not self.save_before_continue():
            return
        p = C.ask_open(self, "Abrir documento", OPEN_FORMATS, self.start_dir())
        if p:
            self.open_path(p)

    def open_path(self, p):
        try:
            ext = os.path.splitext(p)[1].lower()
            if ext == ".docx":
                model = gvc_ooxml.read_docx(p)
            else:
                with open(p, "rb") as f:
                    raw = f.read()
                try:
                    txt = raw.decode("utf-8")
                except UnicodeDecodeError:
                    txt = raw.decode("latin-1")
                model = html_to_model(txt) if ext in (".gvcdoc", ".html", ".htm") else text_to_model(txt)
        except Exception as exc:  # noqa: BLE001
            C.message(self, "Não foi possível abrir o arquivo", str(exc), Gtk.MessageType.ERROR)
            return
        self.load_model(model)
        self.path = p if ext in (".gvcdoc", ".docx", ".html", ".htm", ".txt") else None
        self.set_modified(False)
        self.undo.reset()
        self.update_title()

    def write_file(self, path, ext):
        model = self.to_model()
        title = os.path.splitext(os.path.basename(path))[0]
        if ext in ("gvcdoc", "html"):
            with open(path, "w", encoding="utf-8") as f:
                f.write(model_to_html(model, title))
        elif ext == "docx":
            gvc_ooxml.write_docx(path, model, title)
        elif ext == "txt":
            with open(path, "w", encoding="utf-8") as f:
                f.write(model_to_text(model))
        elif ext == "pdf":
            export_pdf(model, path, self.def_font, self.def_size)

    def action_save(self):
        ext = os.path.splitext(self.path or "")[1].lstrip(".").lower()
        ext = "html" if ext == "htm" else ext
        if ext in ("gvcdoc", "docx", "html", "txt"):
            try:
                self.write_file(self.path, ext)
                self.set_modified(False)
            except OSError as exc:
                C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)
        else:
            self.action_save_as()

    def action_save_as(self):
        name = os.path.splitext(self.display_name())[0]
        path, ext = C.ask_save(self, "Salvar como", name + ".docx", SAVE_FORMATS, self.start_dir())
        if not path:
            return
        try:
            self.write_file(path, ext)
        except Exception as exc:  # noqa: BLE001
            C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)
            return
        if ext in ("gvcdoc", "docx", "html", "txt"):
            self.path = path
            self.set_modified(False)
            self.update_title()

    def action_export_pdf(self):
        name = os.path.splitext(self.display_name())[0]
        path, _ = C.ask_save(self, "Exportar para PDF", name + ".pdf", [("PDF (limpo)", "pdf")], self.start_dir())
        if path:
            try:
                export_pdf(self.to_model(), path, self.def_font, self.def_size)
            except Exception as exc:  # noqa: BLE001
                C.message(self, "Erro ao exportar", str(exc), Gtk.MessageType.ERROR)

    def about(self):
        C.about_dialog(self, "GVC DOCS", "gvc-docs", "GVC_Docs.png", "Editor de texto rico do GVC WORK.")


def main():
    C.init_app("gvc-docs", "gvc-docs", "GVC_Docs.png")
    files = C.argv_files()
    choice = None if files else C.document_start(
        "GVC DOCS", "Crie um documento, use um modelo inicial ou abra um arquivo salvo.",
        templates=("Currículo básico", "Carta simples"),
    )
    if not files and choice is None:
        return
    win = DocsWindow()
    if files:
        win.open_path(files[0])
    elif choice[0] == "open":
        GLib.idle_add(win.action_open)
    elif choice[0] == "template":
        starters = {
            "Currículo básico": "CURRÍCULO\n\nNome completo\nCidade · Telefone · E-mail\n\nOBJETIVO PROFISSIONAL\nEscreva aqui o objetivo da candidatura.\n\nEXPERIÊNCIA\nCargo · Empresa · Período\nDescreva suas principais atividades e resultados.\n\nFORMAÇÃO\nCurso · Instituição · Ano\n\nHABILIDADES\nInclua conhecimentos e competências relevantes.",
            "Carta simples": "Cidade, data\n\nÀ pessoa responsável,\n\nEscreva aqui a mensagem.\n\nAtenciosamente,\n\nSeu nome",
        }
        win.buf.set_text(starters[choice[1]])
        win.set_modified(True)
    C.run(win)


if __name__ == "__main__":
    main()
