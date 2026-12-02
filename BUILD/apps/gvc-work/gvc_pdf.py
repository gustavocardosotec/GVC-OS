#!/usr/bin/env python3
"""GVC PDF - leitor de PDF rápido e leve do GVC WORK (backend Poppler).
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
Uso: gvc-pdf arquivo.pdf   |   Zoom (+ / - / 0 = largura), girar (R), página (PgUp/PgDn), busca (Ctrl+F).
"""
import math
import os
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
from gvc_common import Gtk, Gdk, GLib  # noqa: E402
import gi  # noqa: E402

gi.require_version("Poppler", "0.18")
from gi.repository import Poppler  # noqa: E402
import cairo  # noqa: E402

MARGIN = 18
GAP = 14
PX = 96.0 / 72.0          # 1 pt -> px a 96 dpi (zoom 100% = tamanho real)
ZOOM_MIN, ZOOM_MAX = 0.2, 6.0
CACHE_MAX = 14
OPEN_FORMATS = [("Documentos PDF", ["*.pdf"])]


class PdfWindow(C.DocWindow):
    APP_TITLE = "GVC PDF"

    def __init__(self):
        super().__init__((1000, 760))
        self.doc = None
        self.n = 0
        self.sizes = []            # (w, h) em pt, sem rotação
        self.rot = 0               # 0, 90, 180, 270
        self.zoom = 1.0
        self.fit = True
        self.tops, self.dims = [], []
        self.cache = OrderedDict()
        self.query = ""
        self.hits = {}             # página -> [(x1, y1, x2, y2)] em pt, origem no topo
        self.hit_pos = None        # (página, índice)
        self.guard = False
        self.pan = None
        self.anchor = None         # página a manter visível depois de zoom/rotação

        menu = [
            ("Arquivo", [("Abrir...", "<Primary>o", self.action_open), None, ("Fechar", "<Primary>q", self.close)]),
            ("Exibir", [("Aumentar zoom", "<Primary>plus", lambda: self.zoom_by(1.2)),
                        ("Diminuir zoom", "<Primary>minus", lambda: self.zoom_by(1 / 1.2)),
                        ("Ajustar à largura", "<Primary>0", self.fit_width), ("Tamanho real (100%)", "<Primary>1", lambda: self.set_zoom(1.0)),
                        None, ("Girar à direita", "<Primary>r", lambda: self.rotate(90)),
                        ("Girar à esquerda", "<Primary><Shift>r", lambda: self.rotate(-90)), None,
                        ("Primeira página", "Home", lambda: self.goto(0)), ("Última página", "End", lambda: self.goto(self.n - 1))]),
            ("Buscar", [("Buscar texto...", "<Primary>f", self.show_search), ("Próximo resultado", "F3", lambda: self.find(1)),
                        ("Resultado anterior", "<Shift>F3", lambda: self.find(-1))]),
            ("Ajuda", [("Sobre o GVC PDF", None, self.about)]),
        ]
        bar = C.build_menubar(self, menu)

        self.zoom_lab = Gtk.Label(label="100%")
        self.zoom_lab.set_width_chars(5)
        self.page_spin = Gtk.SpinButton.new_with_range(1, 1, 1)
        self.page_spin.set_width_chars(4)
        self.page_spin.connect("value-changed", self.on_page_spin)
        self.total_lab = Gtk.Label(label="/ 0")
        toolbar = C.toolbar_row(
            C.button("Abrir", tooltip="Abrir PDF (Ctrl+O)", handler=lambda w: self.action_open()), "|",
            C.button("−", tooltip="Diminuir zoom (-)", handler=lambda w: self.zoom_by(1 / 1.2)), self.zoom_lab,
            C.button("+", tooltip="Aumentar zoom (+)", handler=lambda w: self.zoom_by(1.2)),
            C.button("Largura", tooltip="Ajustar à largura (0)", handler=lambda w: self.fit_width()), "|",
            C.button("↺", tooltip="Girar à esquerda", handler=lambda w: self.rotate(-90)),
            C.button("↻", tooltip="Girar à direita (R)", handler=lambda w: self.rotate(90)), "|",
            C.button("◀", tooltip="Página anterior (PgUp)", handler=lambda w: self.goto(self.current_page() - 1)),
            self.page_spin, self.total_lab,
            C.button("▶", tooltip="Próxima página (PgDn)", handler=lambda w: self.goto(self.current_page() + 1)), "|",
            C.button("Buscar", tooltip="Buscar texto (Ctrl+F)", handler=lambda w: self.show_search()))

        # barra de busca
        self.search = Gtk.Entry(placeholder_text="Buscar no documento...")
        self.search.set_width_chars(28)
        self.search.connect("activate", lambda e: self.start_search())
        self.search.connect("key-press-event", self.on_search_key)
        self.search_info = Gtk.Label(label="")
        self.search_info.get_style_context().add_class("gvc-muted")
        self.search_bar = C.toolbar_row(self.search, C.button("Próximo", handler=lambda w: self.find(1)),
                                        C.button("Anterior", handler=lambda w: self.find(-1)), self.search_info,
                                        C.button("Fechar", handler=lambda w: self.hide_search()))
        self.search_bar.set_no_show_all(True)

        self.da = Gtk.DrawingArea()
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.da.connect("draw", self.on_draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("button-release-event", lambda *a: setattr(self, "pan", None))
        self.da.connect("motion-notify-event", self.on_motion)
        self.da.connect("scroll-event", self.on_scroll)
        self.da.connect("size-allocate", lambda *_a: self.apply_anchor())
        self.sw = Gtk.ScrolledWindow()
        self.sw.add(self.da)
        self.vadj, self.hadj = self.sw.get_vadjustment(), self.sw.get_hadjustment()
        self.vadj.connect("value-changed", self.on_scrolled)
        self.sw.connect("size-allocate", self.on_sw_size)
        self.connect("key-press-event", self.on_key)

        self.status = C.status_label()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w, exp in ((bar, False), (toolbar, False), (self.search_bar, False), (self.sw, True), (self.status, False)):
            box.pack_start(w, exp, exp, 0)
        self.add(box)
        self.update_status()

    # ------------------------------------------------------------------ documento
    def display_name(self):
        return os.path.basename(self.path) if self.path else "Nenhum arquivo"

    def action_open(self):
        p = C.ask_open(self, "Abrir PDF", OPEN_FORMATS, self.start_dir())
        if p:
            self.open_path(p)

    def open_path(self, p):
        p = os.path.abspath(p)
        uri = GLib.filename_to_uri(p, None)
        pwd = None
        doc = None
        while doc is None:
            try:
                doc = Poppler.Document.new_from_file(uri, pwd)
            except GLib.Error as exc:
                if "ncrypt" in str(exc) or "assword" in str(exc):
                    pwd = C.ask_text(self, "PDF protegido", "Senha do documento:")
                    if pwd is None:
                        return
                    continue
                C.message(self, "Não foi possível abrir o PDF", str(exc.message), Gtk.MessageType.ERROR)
                return
        self.doc, self.path = doc, p
        self.n = doc.get_n_pages()
        self.sizes = [doc.get_page(i).get_size() for i in range(self.n)]
        self.rot = 0
        self.fit = True
        self.cache.clear()
        self.hits.clear()
        self.hit_pos = None
        self.guard = True
        self.page_spin.set_range(1, max(1, self.n))
        self.page_spin.set_value(1)
        self.guard = False
        self.total_lab.set_text(f"/ {self.n}")
        self.update_title()
        self.relayout()
        self.vadj.set_value(0)

    # ------------------------------------------------------------------ layout
    def page_dim(self, i):
        w, h = self.sizes[i]
        if self.rot in (90, 270):
            w, h = h, w
        s = self.zoom * PX
        return w * s, h * s

    def relayout(self):
        if not self.doc:
            self.da.set_size_request(1, 1)
            return
        vw = max(self.sw.get_allocated_width() - 20, 100)
        if self.fit:
            widest = max((self.sizes[i][1] if self.rot in (90, 270) else self.sizes[i][0]) for i in range(self.n))
            self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, (vw - 2 * MARGIN) / (widest * PX)))
        self.dims = [self.page_dim(i) for i in range(self.n)]
        y, self.tops = MARGIN, []
        for _w, h in self.dims:
            self.tops.append(y)
            y += h + GAP
        total_w = int(max(w for w, _h in self.dims) + 2 * MARGIN)
        self.da.set_size_request(total_w, int(y - GAP + MARGIN))
        self.zoom_lab.set_text(f"{round(self.zoom * 100)}%")
        self.da.queue_draw()
        self.update_status()

    def on_sw_size(self, *_a):
        if self.doc and self.fit:
            w = self.sw.get_allocated_width()
            if getattr(self, "_last_w", None) != w:
                self._last_w = w
                GLib.idle_add(self.relayout)

    def set_zoom(self, z):
        anchor = self.current_page()
        self.fit = False
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, z))
        self.cache.clear()
        self.relayout()
        self.keep_page(anchor)

    def keep_page(self, i):
        """A rolagem só vale depois que o GTK realoca a área; aplica no size-allocate (ou em 120 ms)."""
        self.anchor = i
        GLib.timeout_add(120, lambda: (self.apply_anchor(), False)[1])

    def apply_anchor(self):
        if self.anchor is not None and self.doc:
            i, self.anchor = self.anchor, None
            self.goto(i, scroll_only=True)

    def zoom_by(self, k):
        self.set_zoom(self.zoom * k)

    def fit_width(self):
        anchor = self.current_page()
        self.fit = True
        self.cache.clear()
        self.relayout()
        self.keep_page(anchor)

    def rotate(self, d):
        anchor = self.current_page()
        self.rot = (self.rot + d) % 360
        self.cache.clear()
        self.relayout()
        self.keep_page(anchor)

    # ------------------------------------------------------------------ navegação
    def current_page(self):
        if not self.tops:
            return 0
        mid = self.vadj.get_value() + self.vadj.get_page_size() * 0.35
        cur = 0
        for i, t in enumerate(self.tops):
            if t <= mid:
                cur = i
        return cur

    def goto(self, i, scroll_only=False):
        if not self.doc:
            return
        i = max(0, min(self.n - 1, i))
        self.vadj.set_value(max(0, self.tops[i] - MARGIN))
        if not scroll_only:
            self.sync_page_spin()

    def on_page_spin(self, spin):
        if not self.guard and self.doc:
            self.goto(int(spin.get_value()) - 1, scroll_only=True)

    def sync_page_spin(self):
        self.guard = True
        self.page_spin.set_value(self.current_page() + 1)
        self.guard = False

    def on_scrolled(self, *_a):
        self.sync_page_spin()
        self.update_status()

    def update_status(self):
        if self.doc:
            self.status.set_text(f"Página {self.current_page() + 1} de {self.n}  |  Zoom {round(self.zoom * 100)}%  |  "
                                 f"Rotação {self.rot}°  |  {self.display_name()}")
        else:
            self.status.set_text("Abra um PDF (Ctrl+O) ou execute: gvc-pdf arquivo.pdf")

    # ------------------------------------------------------------------ renderização
    def render(self, i):
        key = (i, round(self.zoom * 1000), self.rot)
        surf = self.cache.get(key)
        if surf is not None:
            self.cache.move_to_end(key)
            return surf
        w, h = self.dims[i]
        pw, ph = self.sizes[i]
        s = self.zoom * PX
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, max(1, int(math.ceil(w))), max(1, int(math.ceil(h))))
        cr = cairo.Context(surf)
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        if self.rot == 90:
            cr.translate(ph * s, 0)
        elif self.rot == 180:
            cr.translate(pw * s, ph * s)
        elif self.rot == 270:
            cr.translate(0, pw * s)
        cr.rotate(math.radians(self.rot))
        cr.scale(s, s)
        self.doc.get_page(i).render(cr)
        self.cache[key] = surf
        while len(self.cache) > CACHE_MAX:
            self.cache.popitem(last=False)
        return surf

    def point(self, i, x, y):
        pw, ph = self.sizes[i]
        s = self.zoom * PX
        if self.rot == 0:
            return x * s, y * s
        if self.rot == 90:
            return (ph - y) * s, x * s
        if self.rot == 180:
            return (pw - x) * s, (ph - y) * s
        return y * s, (pw - x) * s

    def on_draw(self, da, cr):
        cr.set_source_rgb(0.067, 0.067, 0.067)
        cr.paint()
        if not self.doc:
            return True
        _x0, y0, _x1, y1 = cr.clip_extents()
        W = da.get_allocated_width()
        for i in range(self.n):
            top, (w, h) = self.tops[i], self.dims[i]
            if top + h < y0 or top > y1:
                continue
            x = max(MARGIN, (W - w) / 2)
            cr.set_source_rgb(0, 0, 0)
            cr.rectangle(x + 3, top + 3, w, h)
            cr.fill()
            cr.set_source_surface(self.render(i), x, top)
            cr.paint()
            for k, (ax, ay, bx, by) in enumerate(self.hits.get(i, [])):
                p1, p2 = self.point(i, ax, ay), self.point(i, bx, by)
                rx, ry = min(p1[0], p2[0]), min(p1[1], p2[1])
                rw, rh = abs(p1[0] - p2[0]), abs(p1[1] - p2[1])
                cur = self.hit_pos == (i, k)
                cr.set_source_rgba(*(C_ORANGE if cur else C_YELLOW))
                cr.rectangle(x + rx, top + ry, rw, rh)
                cr.fill()
        return True

    # ------------------------------------------------------------------ busca
    def show_search(self):
        self.search_bar.set_no_show_all(False)
        self.search_bar.show_all()
        self.search.grab_focus()

    def hide_search(self):
        self.search_bar.hide()
        self.hits.clear()
        self.hit_pos = None
        self.da.queue_draw()

    def on_search_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide_search()
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and ev.state & Gdk.ModifierType.SHIFT_MASK:
            self.find(-1)
            return True
        return False

    def page_hits(self, i):
        page = self.doc.get_page(i)
        _w, h = self.sizes[i]
        out = []
        for r in page.find_text(self.query) or []:
            # Poppler devolve y com origem na base da página; convertemos para origem no topo
            out.append((r.x1, h - r.y2, r.x2, h - r.y1))
        return out

    def start_search(self):
        q = self.search.get_text().strip()
        if not self.doc or not q:
            return
        if q != self.query:
            self.query = q
            self.hits.clear()
            self.hit_pos = None
        self.find(1)

    def find(self, d):
        if not self.doc:
            return
        q = self.search.get_text().strip()
        if not q:
            return
        if q != self.query:
            self.query = q
            self.hits.clear()
            self.hit_pos = None
        if self.hit_pos is None:
            p, k = self.current_page(), None
        else:
            p, k = self.hit_pos
        for _ in range(self.n + 1):
            lst = self.hits.get(p)
            if lst is None:
                lst = self.hits[p] = self.page_hits(p)
            if k is None:                       # primeira página da busca
                k = -1 if d > 0 else len(lst)
            k2 = k + d
            if 0 <= k2 < len(lst):
                self.hit_pos = (p, k2)
                self.reveal(p, lst[k2])
                total = sum(len(v) for v in self.hits.values())
                self.search_info.set_text(f"Página {p + 1}  (resultados já encontrados: {total})")
                self.da.queue_draw()
                return
            p = (p + d) % self.n
            k = None
            lst = self.hits.get(p)
            if lst is None:
                lst = self.hits[p] = self.page_hits(p)
            k = -1 if d > 0 else len(lst)
        self.search_info.set_text("Nenhum resultado")
        self.da.queue_draw()

    def reveal(self, p, rect):
        ay = self.point(p, rect[0], rect[1])[1]
        by = self.point(p, rect[2], rect[3])[1]
        y = self.tops[p] + min(ay, by)
        lo, hi = self.vadj.get_value(), self.vadj.get_value() + self.vadj.get_page_size()
        if y < lo + 20 or y > hi - 60:
            self.vadj.set_value(max(0, y - self.vadj.get_page_size() / 3))

    # ------------------------------------------------------------------ entrada
    def on_key(self, _w, ev):
        if self.search.has_focus():
            return False
        k = ev.keyval
        step = self.vadj.get_page_size() * 0.9
        if k in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self.zoom_by(1.2)
        elif k in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.zoom_by(1 / 1.2)
        elif k in (Gdk.KEY_0, Gdk.KEY_KP_0):
            self.fit_width()
        elif k in (Gdk.KEY_r, Gdk.KEY_R):
            self.rotate(-90 if ev.state & Gdk.ModifierType.SHIFT_MASK else 90)
        elif k in (Gdk.KEY_Page_Down, Gdk.KEY_space):
            self.vadj.set_value(self.vadj.get_value() + step)
        elif k in (Gdk.KEY_Page_Up, Gdk.KEY_BackSpace):
            self.vadj.set_value(self.vadj.get_value() - step)
        elif k == Gdk.KEY_Home and not ev.state & Gdk.ModifierType.CONTROL_MASK:
            self.goto(0)
        elif k == Gdk.KEY_End:
            self.goto(self.n - 1)
        else:
            return False
        return True

    def on_scroll(self, _w, ev):
        if ev.state & Gdk.ModifierType.CONTROL_MASK:
            ok, dx, dy = ev.get_scroll_deltas()
            up = ev.direction == Gdk.ScrollDirection.UP or (ok and dy < 0)
            down = ev.direction == Gdk.ScrollDirection.DOWN or (ok and dy > 0)
            if up:
                self.zoom_by(1.1)
            elif down:
                self.zoom_by(1 / 1.1)
            return True
        return False

    def on_press(self, _w, ev):
        if ev.button == 1:
            self.pan = (ev.x_root, ev.y_root, self.hadj.get_value(), self.vadj.get_value())
        return True

    def on_motion(self, _w, ev):
        if self.pan and ev.state & Gdk.ModifierType.BUTTON1_MASK:
            x0, y0, h0, v0 = self.pan
            self.hadj.set_value(h0 - (ev.x_root - x0))
            self.vadj.set_value(v0 - (ev.y_root - y0))
        return True

    def about(self):
        C.about_dialog(self, "GVC PDF", "gvc-pdf", "GVC_PDF.png", "Leitor de PDF rápido e leve do GVC WORK.")


def _rgba(h, a):
    c = C.Gdk.RGBA()
    c.parse(h)
    return c.red, c.green, c.blue, a


C_YELLOW = _rgba(C.YELLOW, 0.40)
C_ORANGE = _rgba(C.ORANGE, 0.55)


def main():
    C.init_app("gvc-pdf", "gvc-pdf", "GVC_PDF.png")
    files = C.argv_files()
    choice = None if files else C.document_start(
        "GVC PDF", "Abra e leia documentos PDF salvos no computador.", open_only=True,
    )
    if not files and choice is None:
        return
    win = PdfWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    if files:  # abre depois de mostrar a janela, para o "ajustar à largura" usar o tamanho real
        GLib.idle_add(lambda: (win.open_path(files[0]), False)[1])
    elif choice[0] == "open":
        GLib.idle_add(win.action_open)
    Gtk.main()


if __name__ == "__main__":
    main()
