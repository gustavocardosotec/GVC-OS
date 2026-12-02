#!/usr/bin/env python3
"""GVC SLIDES - criador e apresentador de slides leve do GVC WORK.
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
Formatos: .gvcslides (JSON + imagens em base64), exportação para .pptx e PDF (960x540 por página).
"""
import base64
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
import gvc_ooxml  # noqa: E402
from gvc_common import Gtk, Gdk, GdkPixbuf, GLib  # noqa: E402
import gi  # noqa: E402

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

SW, SH = 960, 540
PAD = 4
HANDLE = 12
BG = {"dark": (0x0A / 255, 0x0A / 255, 0x0A / 255), "light": (1, 1, 1)}
AUTO_TEXT = {"dark": "#FFFFFF", "light": "#111111"}
ALIGN = {"left": Pango.Alignment.LEFT, "center": Pango.Alignment.CENTER, "right": Pango.Alignment.RIGHT}
OPEN_FORMATS = [("Apresentações GVC SLIDES", ["*.gvcslides"]), ("PowerPoint", ["*.pptx"])]
SAVE_FORMATS = [("PowerPoint (.pptx) — padrão", "pptx"), ("Apresentação GVC (.gvcslides)", "gvcslides"), ("PDF", "pdf")]
IMG_FORMATS = [("Imagens", ["*.png", "*.jpg", "*.jpeg", "*.gif", "*.bmp", "*.webp"])]

_PIX = {}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def png_to_pb(data):
    key = (len(data), hash(data))
    pb = _PIX.get(key)
    if pb is None:
        loader = GdkPixbuf.PixbufLoader()
        loader.write(data)
        loader.close()
        pb = loader.get_pixbuf()
        _PIX[key] = pb
    return pb


def new_text(font, text="Novo texto", x=80, y=60, w=800, h=80, size=40, b=False, align="left"):
    return {"type": "text", "x": x, "y": y, "w": w, "h": h, "text": text, "font": font, "size": size,
            "b": b, "i": False, "align": align, "color": None}


def make_layout(cr, it, width):
    lay = PangoCairo.create_layout(cr)
    fo = cairo.FontOptions()
    fo.set_hint_metrics(cairo.HINT_METRICS_OFF)
    fo.set_hint_style(cairo.HINT_STYLE_NONE)
    PangoCairo.context_set_font_options(lay.get_context(), fo)
    fd = Pango.FontDescription(it.get("font") or "Sans")
    fd.set_absolute_size(float(it.get("size", 28)) * Pango.SCALE)
    fd.set_weight(Pango.Weight.BOLD if it.get("b") else Pango.Weight.NORMAL)
    fd.set_style(Pango.Style.ITALIC if it.get("i") else Pango.Style.NORMAL)
    lay.set_font_description(fd)
    lay.set_width(int(width * Pango.SCALE))
    lay.set_wrap(Pango.WrapMode.WORD_CHAR)
    lay.set_alignment(ALIGN.get(it.get("align", "left"), Pango.Alignment.LEFT))
    lay.set_text(it.get("text", ""), -1)
    PangoCairo.update_layout(cr, lay)
    return lay


_SCRATCH = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4))


def text_height(it):
    lay = make_layout(_SCRATCH, it, it["w"] - 2 * PAD)
    return lay.get_extents()[1].height / Pango.SCALE + 2 * PAD


def draw_slide(cr, slide):
    """Desenha um slide em coordenadas 960x540 (o chamador aplica translate/scale)."""
    bg = slide.get("bg", "dark")
    cr.set_source_rgb(*BG.get(bg, BG["dark"]))
    cr.rectangle(0, 0, SW, SH)
    cr.fill()
    for it in slide["items"]:
        if it["type"] == "img":
            try:
                pb = png_to_pb(it["png"])
            except GLib.Error:
                continue
            cr.save()
            cr.rectangle(it["x"], it["y"], it["w"], it["h"])
            cr.clip()
            cr.translate(it["x"], it["y"])
            cr.scale(it["w"] / pb.get_width(), it["h"] / pb.get_height())
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_BEST)
            cr.paint()
            cr.restore()
        else:
            cr.save()
            cr.set_source_rgb(*hex_rgb(it.get("color") or AUTO_TEXT.get(bg, "#FFFFFF")))
            cr.move_to(it["x"] + PAD, it["y"] + PAD)
            PangoCairo.show_layout(cr, make_layout(cr, it, it["w"] - 2 * PAD))
            cr.restore()


def item_bounds(it):
    h = it["h"]
    if it["type"] == "text":
        h = max(h, text_height(it))
    return it["x"], it["y"], it["w"], h


# =========================================================================== arquivos
def slides_to_json(slides):
    out = []
    for s in slides:
        items = []
        for it in s["items"]:
            d = dict(it)
            if d["type"] == "img":
                d["png"] = base64.b64encode(d["png"]).decode()
            items.append(d)
        out.append({"bg": s.get("bg", "dark"), "items": items})
    return json.dumps({"format": "gvcslides", "version": 1, "generator": "GVC SLIDES - GVC Dev (Gustavo Vicente Cardoso)",
                       "slides": out}, ensure_ascii=False)


def slides_from_json(text):
    data = json.loads(text)
    if data.get("format") != "gvcslides":
        raise ValueError("Arquivo não é uma apresentação GVC SLIDES.")
    slides = []
    for s in data["slides"]:
        items = []
        for d in s.get("items", []):
            d = dict(d)
            if d.get("type") == "img":
                d["png"] = base64.b64decode(d["png"])
            items.append(d)
        slides.append({"bg": s.get("bg", "dark"), "items": items})
    return slides or [{"bg": "dark", "items": []}]


def slides_from_pptx(path):
    """Importa um .pptx (texto e imagens); imagens são normalizadas para PNG."""
    slides = gvc_ooxml.read_pptx(path)
    for sl in slides:
        for it in list(sl["items"]):
            if it["type"] == "img":
                try:
                    ok, data = png_to_pb(it["png"]).save_to_bufferv("png", [], [])
                    it["png"] = bytes(data)
                except (GLib.Error, AttributeError):
                    sl["items"].remove(it)
    return slides or [{"bg": "dark", "items": []}]


def export_pdf(slides, path):
    surf = cairo.PDFSurface(path, SW, SH)
    surf.set_metadata(cairo.PDF_METADATA_CREATOR, "GVC SLIDES - GVC Dev")
    cr = cairo.Context(surf)
    for s in slides:
        draw_slide(cr, s)
        cr.show_page()
    surf.finish()


def export_pptx(slides, path):
    out = []
    for s in slides:
        items = []
        for it in s["items"]:
            d = dict(it)
            x, y, w, h = item_bounds(it)
            d.update(x=x, y=y, w=w, h=h)
            items.append(d)
        out.append({"bg": s.get("bg", "dark"), "items": items})
    gvc_ooxml.write_pptx(path, out)


# =========================================================================== apresentação
class PresentWindow(Gtk.Window):
    def __init__(self, slides, start=0):
        super().__init__()
        self.slides, self.idx = slides, start
        self.set_title("GVC SLIDES - Apresentação")
        self.da = Gtk.DrawingArea()
        self.da.connect("draw", self.on_draw)
        self.add(self.da)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("key-press-event", self.on_key)
        self.connect("button-press-event", self.on_button)
        self.connect("realize", self.on_realize)
        self.fullscreen()

    def on_realize(self, *_a):
        win = self.get_window()
        if win:
            win.set_cursor(Gdk.Cursor.new_for_display(win.get_display(), Gdk.CursorType.BLANK_CURSOR))

    def go(self, i):
        self.idx = max(0, min(len(self.slides) - 1, i))
        self.da.queue_draw()

    def on_key(self, _w, ev):
        k = ev.keyval
        if k == Gdk.KEY_Escape:
            self.destroy()
        elif k in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_space, Gdk.KEY_Page_Down, Gdk.KEY_Return):
            self.go(self.idx + 1)
        elif k in (Gdk.KEY_Left, Gdk.KEY_Up, Gdk.KEY_BackSpace, Gdk.KEY_Page_Up):
            self.go(self.idx - 1)
        elif k == Gdk.KEY_Home:
            self.go(0)
        elif k == Gdk.KEY_End:
            self.go(len(self.slides) - 1)
        return True

    def on_button(self, _w, ev):
        self.go(self.idx + (1 if ev.button == 1 else -1))
        return True

    def on_draw(self, da, cr):
        W, H = da.get_allocated_width(), da.get_allocated_height()
        cr.set_source_rgb(0, 0, 0)
        cr.paint()
        sc = min(W / SW, H / SH)
        cr.translate((W - SW * sc) / 2, (H - SH * sc) / 2)
        cr.scale(sc, sc)
        cr.rectangle(0, 0, SW, SH)
        cr.clip()
        draw_slide(cr, self.slides[self.idx])
        return True


# =========================================================================== janela principal
class SlidesWindow(C.DocWindow):
    APP_TITLE = "GVC SLIDES"

    def __init__(self):
        super().__init__((1180, 740))
        self.families = C.font_families()
        self.def_font = C.default_font(self.families)
        self.slides = [self.first_slide()]
        self.cur = 0
        self.sel = None          # item selecionado do slide atual
        self.drag = None
        self.guard = False
        self.clip = None
        self.geo = (0, 0, 1.0)   # ox, oy, escala do canvas

        menu = [
            ("Arquivo", [("Novo", "<Primary>n", self.action_new), ("Abrir...", "<Primary>o", self.action_open),
                         ("Salvar", "<Primary>s", self.action_save), ("Salvar como...", "<Primary><Shift>s", self.action_save_as),
                         None, ("Exportar para PDF...", "<Primary><Shift>e", self.action_export_pdf),
                         ("Exportar para PowerPoint (.pptx)...", None, self.action_export_pptx), None,
                         ("Fechar", "<Primary>q", self.close)]),
            ("Editar", [("Desfazer", "<Primary>z", lambda: self.undo.do_undo()), ("Refazer", "<Primary>y", lambda: self.undo.do_redo()),
                        None, ("Copiar objeto", "<Primary>c", self.copy_item), ("Colar objeto", "<Primary>v", self.paste_item),
                        ("Duplicar objeto", "<Primary>d", self.duplicate_item), ("Excluir objeto (Delete)", None, self.delete_item),
                        ("Editar texto (Enter / duplo clique)", None, self.edit_text)]),
            ("Slide", [("Novo slide", "<Primary>m", self.add_slide), ("Duplicar slide", None, self.dup_slide),
                       ("Remover slide", None, self.del_slide), None,
                       ("Mover para cima", "<Primary>Up", lambda: self.move_slide(-1)),
                       ("Mover para baixo", "<Primary>Down", lambda: self.move_slide(1)), None,
                       ("Alternar fundo escuro/claro", "<Primary>b", self.toggle_bg)]),
            ("Inserir", [("Caixa de texto", "<Primary>t", self.add_text), ("Imagem...", "<Primary>i", self.add_image)]),
            ("Apresentar", [("Do início", "F5", lambda: self.present(0)), ("Do slide atual", "<Shift>F5", lambda: self.present(self.cur))]),
            ("Ajuda", [("Sobre o GVC SLIDES", None, self.about)]),
        ]
        bar = C.build_menubar(self, menu)

        self.font_combo = Gtk.ComboBoxText.new_with_entry()
        for f in self.families:
            self.font_combo.append_text(f)
        self.font_combo.get_child().set_width_chars(16)
        self.font_combo.get_child().set_text(self.def_font)
        self.font_combo.connect("changed", self.on_font)
        self.size_spin = Gtk.SpinButton.new_with_range(8, 200, 2)
        self.size_spin.set_value(40)
        self.size_spin.connect("value-changed", self.on_size)
        self.tb = {}
        self.tb["b"] = C.button(markup="<b>N</b>", tooltip="Negrito", toggle=True, handler=lambda w: self.on_toggle("b", w))
        self.tb["i"] = C.button(markup="<i>I</i>", tooltip="Itálico", toggle=True, handler=lambda w: self.on_toggle("i", w))
        self.color_btn = C.button("A", tooltip="Cor do texto", handler=lambda w: self.pick_color())
        aligns = [C.button(icon=f"format-justify-{n}-symbolic", tooltip=t, handler=lambda w, a=a: self.set_align(a))
                  for n, t, a in (("left", "Esquerda", "left"), ("center", "Centro", "center"), ("right", "Direita", "right"))]
        self.bg_btn = C.button("Fundo claro", tooltip="Alternar fundo do slide (escuro GVC OS / claro)", toggle=True,
                               handler=lambda w: self.toggle_bg() if not self.guard else None)
        play = C.button("Apresentar", icon="media-playback-start-symbolic", tooltip="Modo apresentação (F5)",
                        handler=lambda w: self.present(0))
        play.get_style_context().add_class("gvc-primary")
        toolbar = C.toolbar_row(C.button("Texto", icon="insert-text-symbolic", tooltip="Inserir caixa de texto (Ctrl+T)", handler=lambda w: self.add_text()),
                                C.button("Imagem", icon="insert-image-symbolic", tooltip="Inserir imagem local (Ctrl+I)", handler=lambda w: self.add_image()),
                                "|", self.font_combo, self.size_spin, "|", self.tb["b"], self.tb["i"], self.color_btn, "|",
                                *aligns, "|", self.bg_btn, "|", play)

        # lista lateral
        self.listbox = Gtk.ListBox()
        self.listbox.connect("row-selected", self.on_row_selected)
        lsw = Gtk.ScrolledWindow()
        lsw.set_size_request(210, -1)
        lsw.add(self.listbox)
        side_btns = Gtk.Box(spacing=3)
        for lab, tip, cb in (("+", "Novo slide", self.add_slide), ("Dup", "Duplicar slide", self.dup_slide),
                             ("Del", "Remover slide", self.del_slide), ("↑", "Subir", lambda: self.move_slide(-1)),
                             ("↓", "Descer", lambda: self.move_slide(1))):
            b = C.button(lab, tooltip=tip, handler=lambda w, f=cb: f())
            side_btns.pack_start(b, True, True, 0)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        side.set_border_width(4)
        side.pack_start(lsw, True, True, 0)
        side.pack_start(side_btns, False, False, 0)

        # canvas
        self.da = Gtk.DrawingArea()
        self.da.set_can_focus(True)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.da.connect("draw", self.on_draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("button-release-event", self.on_release)
        self.da.connect("motion-notify-event", self.on_motion)
        self.da.connect("key-press-event", self.on_key)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.pack1(side, False, False)
        paned.pack2(self.da, True, True)
        self.status = C.status_label()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w, exp in ((bar, False), (toolbar, False), (paned, True), (self.status, False)):
            box.pack_start(w, exp, exp, 0)
        self.add(box)

        self.undo = C.UndoStack(self.capture, self.restore)
        self.refresh_list()

    # ------------------------------------------------------------------ modelo
    def first_slide(self):
        return {"bg": "dark", "items": [
            new_text(self.def_font, "Título da apresentação", 80, 170, 800, 110, 54, True, "center"),
            new_text(self.def_font, "Subtítulo", 80, 300, 800, 60, 28, False, "center")]}

    def blank_slide(self, bg="dark"):
        return {"bg": bg, "items": [new_text(self.def_font, "Título do slide", 60, 40, 840, 80, 40, True)]}

    def slide(self):
        return self.slides[self.cur]

    def capture(self):
        return (copy.deepcopy(self.slides), self.cur)

    def restore(self, state):
        self.slides, self.cur = copy.deepcopy(state[0]), min(state[1], len(state[0]) - 1)
        self.sel = None
        self.refresh_list()
        self.sync_toolbar()
        self.set_modified(True)

    def touch(self, thumbs_only=False):
        self.set_modified(True)
        self.undo.changed()
        self.da.queue_draw()
        self.redraw_thumbs()
        self.update_status()

    def selected_item(self):
        s = self.slide()
        return s["items"][self.sel] if self.sel is not None and self.sel < len(s["items"]) else None

    # ------------------------------------------------------------------ lista lateral
    def refresh_list(self):
        self.guard = True
        for r in self.listbox.get_children():
            self.listbox.remove(r)
        for i, s in enumerate(self.slides):
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=6)
            hb.set_border_width(4)
            num = Gtk.Label(label=str(i + 1))
            num.get_style_context().add_class("gvc-muted")
            th = Gtk.DrawingArea()
            th.set_size_request(160, 90)
            th.connect("draw", self.on_thumb_draw, i)
            hb.pack_start(num, False, False, 2)
            hb.pack_start(th, False, False, 0)
            row.add(hb)
            self.listbox.add(row)
        self.listbox.show_all()
        row = self.listbox.get_row_at_index(self.cur)
        if row:
            self.listbox.select_row(row)
        self.guard = False
        self.da.queue_draw()
        self.update_status()

    def redraw_thumbs(self):
        for r in self.listbox.get_children():
            r.get_child().get_children()[1].queue_draw()

    def on_thumb_draw(self, da, cr, i):
        W, H = da.get_allocated_width(), da.get_allocated_height()
        if i >= len(self.slides):
            return True
        cr.scale(W / SW, H / SH)
        cr.rectangle(0, 0, SW, SH)
        cr.clip()
        draw_slide(cr, self.slides[i])
        return True

    def on_row_selected(self, _lb, row):
        if self.guard or row is None:
            return
        self.cur = row.get_index()
        self.sel = None
        self.sync_toolbar()
        self.da.queue_draw()
        self.update_status()

    # ------------------------------------------------------------------ slides
    def add_slide(self):
        self.slides.insert(self.cur + 1, self.blank_slide(self.slide().get("bg", "dark")))
        self.cur += 1
        self.sel = None
        self.refresh_list()
        self.touch()

    def dup_slide(self):
        self.slides.insert(self.cur + 1, copy.deepcopy(self.slide()))
        self.cur += 1
        self.sel = None
        self.refresh_list()
        self.touch()

    def del_slide(self):
        if len(self.slides) <= 1:
            self.slides[0] = {"bg": self.slides[0].get("bg", "dark"), "items": []}
        else:
            del self.slides[self.cur]
            self.cur = min(self.cur, len(self.slides) - 1)
        self.sel = None
        self.refresh_list()
        self.touch()

    def move_slide(self, d):
        j = self.cur + d
        if 0 <= j < len(self.slides):
            self.slides[self.cur], self.slides[j] = self.slides[j], self.slides[self.cur]
            self.cur = j
            self.refresh_list()
            self.touch()

    def toggle_bg(self):
        s = self.slide()
        s["bg"] = "light" if s.get("bg", "dark") == "dark" else "dark"
        self.sync_toolbar()
        self.touch()

    # ------------------------------------------------------------------ objetos
    def add_text(self):
        it = new_text(self.def_font, "Novo texto", 100, 200, 560, 70, int(self.size_spin.get_value()))
        self.slide()["items"].append(it)
        self.sel = len(self.slide()["items"]) - 1
        self.touch()
        self.edit_text()

    def add_image(self):
        p = C.ask_open(self, "Inserir imagem", IMG_FORMATS, self.start_dir())
        if not p:
            return
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(p)
            mx = max(pb.get_width(), pb.get_height())
            if mx > 1600:  # mantém o arquivo leve
                k = 1600 / mx
                pb = pb.scale_simple(int(pb.get_width() * k), int(pb.get_height() * k), GdkPixbuf.InterpType.BILINEAR)
            ok, data = pb.save_to_bufferv("png", [], [])
        except GLib.Error as exc:
            C.message(self, "Não foi possível abrir a imagem", str(exc), Gtk.MessageType.ERROR)
            return
        k = min(640 / pb.get_width(), 400 / pb.get_height(), 1.0)
        w, h = pb.get_width() * k, pb.get_height() * k
        self.slide()["items"].append({"type": "img", "x": (SW - w) / 2, "y": (SH - h) / 2, "w": w, "h": h, "png": bytes(data)})
        self.sel = len(self.slide()["items"]) - 1
        self.touch()

    def delete_item(self):
        if self.selected_item() is not None:
            del self.slide()["items"][self.sel]
            self.sel = None
            self.touch()

    def duplicate_item(self):
        it = self.selected_item()
        if it is not None:
            n = copy.deepcopy(it)
            n["x"] += 20
            n["y"] += 20
            self.slide()["items"].append(n)
            self.sel = len(self.slide()["items"]) - 1
            self.touch()

    def copy_item(self):
        it = self.selected_item()
        if it is not None:
            self.clip = copy.deepcopy(it)

    def paste_item(self):
        if self.clip:
            n = copy.deepcopy(self.clip)
            n["x"] += 20
            n["y"] += 20
            self.slide()["items"].append(n)
            self.sel = len(self.slide()["items"]) - 1
            self.touch()

    def edit_text(self):
        it = self.selected_item()
        if it is None or it["type"] != "text":
            return
        d = Gtk.Dialog(title="Editar texto", transient_for=self, modal=True)
        d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        tv = Gtk.TextView()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.get_buffer().set_text(it["text"])
        sw = Gtk.ScrolledWindow()
        sw.set_size_request(520, 240)
        sw.add(tv)
        d.get_content_area().pack_start(sw, True, True, 6)
        d.show_all()
        tv.get_buffer().select_range(tv.get_buffer().get_start_iter(), tv.get_buffer().get_end_iter())
        if d.run() == Gtk.ResponseType.OK:
            b = tv.get_buffer()
            it["text"] = b.get_text(b.get_start_iter(), b.get_end_iter(), False)
            it["h"] = max(it["h"], text_height(it))
            self.touch()
        d.destroy()

    # ------------------------------------------------------------------ formatação
    def sync_toolbar(self):
        self.guard = True
        it = self.selected_item()
        if it is not None and it["type"] == "text":
            self.font_combo.get_child().set_text(it.get("font") or self.def_font)
            self.size_spin.set_value(it.get("size", 28))
            self.tb["b"].set_active(bool(it.get("b")))
            self.tb["i"].set_active(bool(it.get("i")))
        self.bg_btn.set_active(self.slide().get("bg", "dark") == "light")
        self.guard = False

    def text_item(self):
        it = self.selected_item()
        return it if it is not None and it["type"] == "text" else None

    def on_font(self, combo):
        name = combo.get_child().get_text()
        it = self.text_item()
        if self.guard:
            return
        if name in self.families:
            self.def_font = name
            if it is not None:
                it["font"] = name
                it["h"] = max(it["h"], text_height(it))
                self.touch()

    def on_size(self, spin):
        it = self.text_item()
        if self.guard or it is None:
            return
        it["size"] = spin.get_value()
        it["h"] = max(it["h"], text_height(it))
        self.touch()

    def on_toggle(self, key, widget):
        it = self.text_item()
        if self.guard or it is None:
            return
        it[key] = widget.get_active()
        self.touch()

    def pick_color(self):
        it = self.text_item()
        if it is None:
            return
        col = C.ask_color(self, "Cor do texto", it.get("color") or AUTO_TEXT[self.slide().get("bg", "dark")])
        if col:
            it["color"] = col
            self.touch()

    def set_align(self, a):
        it = self.text_item()
        if it is not None:
            it["align"] = a
            self.touch()

    # ------------------------------------------------------------------ canvas
    def on_draw(self, da, cr):
        W, H = da.get_allocated_width(), da.get_allocated_height()
        cr.set_source_rgb(0, 0, 0)
        cr.paint()
        m = 24
        sc = max(0.05, min((W - 2 * m) / SW, (H - 2 * m) / SH))
        ox, oy = (W - SW * sc) / 2, (H - SH * sc) / 2
        self.geo = (ox, oy, sc)
        cr.save()
        cr.translate(ox, oy)
        cr.scale(sc, sc)
        cr.rectangle(0, 0, SW, SH)
        cr.clip()
        draw_slide(cr, self.slide())
        cr.restore()
        cr.set_source_rgb(*hex_rgb(C.LINE))
        cr.set_line_width(1)
        cr.rectangle(ox - 0.5, oy - 0.5, SW * sc + 1, SH * sc + 1)
        cr.stroke()
        it = self.selected_item()
        if it is not None:
            x, y, w, h = item_bounds(it)
            cr.set_source_rgb(*hex_rgb(C.YELLOW))
            cr.set_line_width(1.5)
            cr.set_dash([5, 3])
            cr.rectangle(ox + x * sc, oy + y * sc, w * sc, h * sc)
            cr.stroke()
            cr.set_dash([])
            cr.rectangle(ox + (x + w) * sc - 5, oy + (y + h) * sc - 5, 10, 10)
            cr.fill()
        return True

    def to_slide(self, ev):
        ox, oy, sc = self.geo
        return (ev.x - ox) / sc, (ev.y - oy) / sc

    def hit(self, x, y):
        for i in range(len(self.slide()["items"]) - 1, -1, -1):
            bx, by, bw, bh = item_bounds(self.slide()["items"][i])
            if bx <= x <= bx + bw and by <= y <= by + bh:
                return i
        return None

    def on_press(self, da, ev):
        da.grab_focus()
        if ev.button != 1:
            return False
        x, y = self.to_slide(ev)
        sc = self.geo[2]
        it = self.selected_item()
        if it is not None:
            bx, by, bw, bh = item_bounds(it)
            if abs(x - (bx + bw)) <= HANDLE / sc and abs(y - (by + bh)) <= HANDLE / sc:
                self.drag = ("resize", x, y, dict(it))
                return True
        i = self.hit(x, y)
        self.sel = i
        self.sync_toolbar()
        if i is not None:
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self.edit_text()
                return True
            self.drag = ("move", x, y, dict(self.slide()["items"][i]))
        self.da.queue_draw()
        return True

    def on_motion(self, da, ev):
        x, y = self.to_slide(ev)
        if not self.drag:
            it = self.selected_item()
            cur = None
            if it is not None:
                bx, by, bw, bh = item_bounds(it)
                sc = self.geo[2]
                if abs(x - (bx + bw)) <= HANDLE / sc and abs(y - (by + bh)) <= HANDLE / sc:
                    cur = "se-resize"
            win = da.get_window()
            if win:
                win.set_cursor(Gdk.Cursor.new_from_name(win.get_display(), cur) if cur else None)
            return False
        mode, x0, y0, orig = self.drag
        it = self.selected_item()
        if it is None:
            return False
        if mode == "move":
            it["x"], it["y"] = orig["x"] + (x - x0), orig["y"] + (y - y0)
        else:
            it["w"] = max(30, orig["w"] + (x - x0))
            it["h"] = max(20, orig["h"] + (y - y0))
            if it["type"] == "img" and (ev.state & Gdk.ModifierType.SHIFT_MASK):
                it["h"] = it["w"] * orig["h"] / orig["w"]
        self.da.queue_draw()
        self.redraw_thumbs()
        return True

    def on_release(self, _da, _ev):
        if self.drag:
            self.drag = None
            self.touch()
        return True

    def on_key(self, _da, ev):
        k = ev.keyval
        step = 10 if ev.state & Gdk.ModifierType.SHIFT_MASK else 1
        it = self.selected_item()
        if k == Gdk.KEY_Delete:
            self.delete_item()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_F2):
            self.edit_text()
        elif k == Gdk.KEY_Escape:
            self.sel = None
            self.da.queue_draw()
        elif it is not None and k in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
            dx = {Gdk.KEY_Left: -step, Gdk.KEY_Right: step}.get(k, 0)
            dy = {Gdk.KEY_Up: -step, Gdk.KEY_Down: step}.get(k, 0)
            it["x"] += dx
            it["y"] += dy
            self.touch()
        else:
            return False
        return True

    def update_status(self):
        self.status.set_text(f"Slide {self.cur + 1} de {len(self.slides)}  |  {SW}x{SH}  |  "
                             f"Arraste para mover, canto inferior direito redimensiona (Shift mantém proporção da imagem), "
                             f"duplo clique edita o texto")

    # ------------------------------------------------------------------ arquivos
    def present(self, start):
        PresentWindow(self.slides, start).show_all()

    def action_new(self):
        if not self.save_before_continue():
            return
        self.slides, self.cur, self.sel = [self.first_slide()], 0, None
        self.path = None
        self.refresh_list()
        self.set_modified(False)
        self.undo.reset()
        self.update_title()

    def action_open(self):
        if not self.save_before_continue():
            return
        p = C.ask_open(self, "Abrir apresentação", OPEN_FORMATS, self.start_dir())
        if p:
            self.open_path(p)

    def open_path(self, p):
        try:
            if p.lower().endswith(".pptx"):
                slides = slides_from_pptx(p)
            else:
                with open(p, encoding="utf-8") as f:
                    slides = slides_from_json(f.read())
        except Exception as exc:  # noqa: BLE001
            C.message(self, "Não foi possível abrir o arquivo", str(exc), Gtk.MessageType.ERROR)
            return
        self.slides, self.cur, self.sel = slides, 0, None
        self.path = p
        self.refresh_list()
        self.sync_toolbar()
        self.set_modified(False)
        self.undo.reset()
        self.update_title()

    def write_file(self, path, ext):
        if ext == "pdf":
            export_pdf(self.slides, path)
        elif ext == "pptx":
            export_pptx(self.slides, path)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(slides_to_json(self.slides))

    def action_save(self):
        ext = os.path.splitext(self.path or "")[1].lstrip(".").lower()
        if ext not in ("gvcslides", "pptx"):
            self.action_save_as()
            return
        try:
            self.write_file(self.path, ext)
            self.set_modified(False)
        except OSError as exc:
            C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)

    def action_save_as(self):
        name = os.path.splitext(self.display_name())[0]
        path, ext = C.ask_save(self, "Salvar como", name + ".pptx", SAVE_FORMATS, self.start_dir())
        if not path:
            return
        try:
            self.write_file(path, ext)
        except Exception as exc:  # noqa: BLE001
            C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)
            return
        if ext in ("gvcslides", "pptx"):
            self.path = path
            self.set_modified(False)
            self.update_title()

    def _export(self, ext, title, label):
        name = os.path.splitext(self.display_name())[0]
        path, _ = C.ask_save(self, title, f"{name}.{ext}", [(label, ext)], self.start_dir())
        if path:
            try:
                self.write_file(path, ext)
            except Exception as exc:  # noqa: BLE001
                C.message(self, "Erro ao exportar", str(exc), Gtk.MessageType.ERROR)

    def action_export_pdf(self):
        self._export("pdf", "Exportar para PDF", "PDF")

    def action_export_pptx(self):
        self._export("pptx", "Exportar para PowerPoint", "PowerPoint")

    def about(self):
        C.about_dialog(self, "GVC SLIDES", "gvc-slides", "GVC_Slides.png", "Criador e apresentador de slides do GVC WORK.")


def main():
    C.init_app("gvc-slides", "gvc-slides", "GVC_Slides.png")
    files = C.argv_files()
    choice = None if files else C.document_start(
        "GVC SLIDES", "Crie uma apresentação em branco ou abra um arquivo salvo.",
        new_label="Apresentação em branco", templates=("Apresentação de projeto",),
    )
    if not files and choice is None:
        return
    win = SlidesWindow()
    if files:
        win.open_path(files[0])
    elif choice[0] == "open":
        GLib.idle_add(win.action_open)
    elif choice[0] == "template":
        items = win.slides[0]["items"]
        items[0]["text"] = "Projeto"
        items[1]["text"] = "Objetivo, equipe e data"
        win.refresh_list()
        win.sync_toolbar()
        win.set_modified(True)
        win.undo.reset()
    C.run(win)


if __name__ == "__main__":
    main()
