#!/usr/bin/env python3
"""GVC SHEETS - planilha leve do GVC WORK.
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
Formatos: .xlsx (openpyxl), .csv e PDF limpo. Fórmulas avaliadas em Python (lista branca via ast, sem eval livre).
"""
import ast
import bisect
import copy
import csv
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
from gvc_common import Gtk, Gdk, GLib  # noqa: E402
import gi  # noqa: E402

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

HDR_W, HDR_H = 52, 26
DEF_W, DEF_H = 100, 26
MAX_R, MAX_C = 10000, 200
NUM_RE = re.compile(r"^[-+]?\d+([.,]\d+)?$|^[-+]?\.\d+$")
OPEN_FORMATS = [("Planilhas Excel", ["*.xlsx"]), ("CSV", ["*.csv"])]
SAVE_FORMATS = [("Planilha Excel", "xlsx"), ("CSV", "csv"), ("PDF (limpo)", "pdf")]
PT2EN = {"SOMA": "SUM", "MEDIA": "AVERAGE", "MÉDIA": "AVERAGE", "CONT": "COUNT", "RAIZ": "SQRT", "ARRED": "ROUND"}


def col_name(c):
    s = ""
    c += 1
    while c:
        c, rem = divmod(c - 1, 26)
        s = chr(65 + rem) + s
    return s


def col_index(s):
    n = 0
    for ch in s.upper():
        n = n * 26 + ord(ch) - 64
    return n - 1


def ref_to_rc(ref):
    m = re.match(r"\$?([A-Za-z]{1,3})\$?(\d+)$", ref)
    if not m:
        raise FormulaError("#REF!")
    return int(m.group(2)) - 1, col_index(m.group(1))


class FormulaError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def parse_number(s):
    s = s.strip()
    if NUM_RE.match(s):
        return float(s.replace(",", "."))
    return None


def fmt_number(v):
    if isinstance(v, bool):
        return "VERDADEIRO" if v else "FALSO"
    if isinstance(v, float):
        if v != v or v in (math.inf, -math.inf):
            return "#NUM!"
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return ("%.10g" % v).replace("e+", "E+")
    return str(v)


# =========================================================================== fórmulas
class _Pow(ast.NodeTransformer):
    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Pow):
            return ast.Call(func=ast.Name(id="F_POW", ctx=ast.Load()), args=[node.left, node.right], keywords=[])
        return node


ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Call, ast.Name, ast.Load,
           ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.USub, ast.UAdd)
REF_RE = re.compile(r"(?<![\w.])(\$?[A-Za-z]{1,3}\$?\d+)(?::(\$?[A-Za-z]{1,3}\$?\d+))?(?![\w(])")
FN_RE = re.compile(r"(?<![\w.])([A-Za-zÀ-ÿ_][A-Za-zÀ-ÿ_0-9.]*)\s*\(")


def flat(args):
    for a in args:
        if isinstance(a, list):
            yield from flat(a)
        else:
            yield a


def nums(args):
    return [x for x in flat(args) if isinstance(x, (int, float)) and not isinstance(x, bool)]


def f_sum(*a):
    return float(sum(nums(a)))


def f_avg(*a):
    n = nums(a)
    if not n:
        raise FormulaError("#DIV/0!")
    return sum(n) / len(n)


def f_min(*a):
    n = nums(a)
    return float(min(n)) if n else 0.0


def f_max(*a):
    n = nums(a)
    return float(max(n)) if n else 0.0


def f_pow(a, b):
    try:
        return float(a) ** float(b)
    except (OverflowError, ZeroDivisionError, ValueError):
        raise FormulaError("#NUM!")


def f_sqrt(x):
    if x < 0:
        raise FormulaError("#NUM!")
    return math.sqrt(x)


FUNCS = {"F_SUM": f_sum, "F_AVERAGE": f_avg, "F_MIN": f_min, "F_MAX": f_max, "F_POW": f_pow,
         "F_COUNT": lambda *a: float(len(nums(a))), "F_ABS": lambda x: abs(x), "F_SQRT": f_sqrt,
         "F_ROUND": lambda x, n=0: float(round(x, int(n)))}


class Engine:
    """Avalia fórmulas de uma grade (dict (linha, coluna) -> texto) com cache e detecção de ciclos."""

    def __init__(self, cells):
        self.cells = cells
        self.cache = {}
        self.code_cache = {}

    def clear(self):
        self.cache.clear()

    def compile(self, formula):
        if formula in self.code_cache:
            return self.code_cache[formula]
        parts = re.split(r'("[^"]*")', formula[1:])
        out = []
        for p in parts:
            if p.startswith('"'):
                out.append(p)
                continue
            p = p.replace(";", ",").replace("^", "**")

            def fn(m):
                name = m.group(1).upper()
                return "F_" + PT2EN.get(name, name) + "("
            p = FN_RE.sub(fn, p)
            out.append(REF_RE.sub(lambda m: '_R("%s","%s")' % (m.group(1), m.group(2)) if m.group(2) else '_C("%s")' % m.group(1), p))
        try:
            tree = ast.parse("".join(out).strip(), mode="eval")
            tree = ast.fix_missing_locations(_Pow().visit(tree))
            for n in ast.walk(tree):
                if not isinstance(n, ALLOWED):
                    raise FormulaError("#ERRO!")
                if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and (n.func.id in FUNCS or n.func.id in ("_C", "_R"))):
                    raise FormulaError("#NOME?")
                if isinstance(n, ast.Name) and n.id not in FUNCS and n.id not in ("_C", "_R"):
                    raise FormulaError("#NOME?")
            code = compile(tree, "<formula>", "eval")
        except SyntaxError:
            code = FormulaError("#ERRO!")
        except FormulaError as e:
            code = e
        self.code_cache[formula] = code
        return code

    def value(self, r, c, stack=()):
        key = (r, c)
        if key in self.cache:
            return self.cache[key]
        raw = self.cells.get(key, "")
        if not raw.startswith("="):
            n = parse_number(raw) if raw else None
            val = n if n is not None else raw
        else:
            if key in stack:
                return FormulaError("#CICLO!")
            code = self.compile(raw)
            if isinstance(code, FormulaError):
                val = code
            else:
                st = stack + (key,)

                def cell(ref):
                    rr, cc = ref_to_rc(ref)
                    v = self.value(rr, cc, st)
                    if isinstance(v, FormulaError):
                        raise v
                    return 0.0 if v == "" else v

                def rng(a, b):
                    r1, c1 = ref_to_rc(a)
                    r2, c2 = ref_to_rc(b)
                    res = []
                    for rr in range(min(r1, r2), max(r1, r2) + 1):
                        for cc in range(min(c1, c2), max(c1, c2) + 1):
                            v = self.value(rr, cc, st)
                            if isinstance(v, FormulaError):
                                raise v
                            res.append(v)
                    return res
                try:
                    val = eval(code, {"__builtins__": {}, "_C": cell, "_R": rng, **FUNCS})  # noqa: S307 (AST em lista branca)
                    if isinstance(val, list):
                        raise FormulaError("#VALOR!")
                    if isinstance(val, int):
                        val = float(val)
                except FormulaError as e:
                    val = e
                except ZeroDivisionError:
                    val = FormulaError("#DIV/0!")
                except (TypeError, ValueError):
                    val = FormulaError("#VALOR!")
                except OverflowError:
                    val = FormulaError("#NUM!")
        if not stack or not isinstance(val, FormulaError) or val.code != "#CICLO!":
            self.cache[key] = val
        return val

    def display(self, r, c):
        v = self.value(r, c)
        if isinstance(v, FormulaError):
            return v.code, False
        if v == "":
            return "", False
        return (fmt_number(v) if not isinstance(v, str) else v), not isinstance(v, str)


def to_excel_formula(raw):
    parts = re.split(r'("[^"]*")', raw)
    out = []
    for p in parts:
        if p.startswith('"'):
            out.append(p)
        else:
            p = p.replace(";", ",")
            out.append(FN_RE.sub(lambda m: PT2EN.get(m.group(1).upper(), m.group(1).upper()) + "(", p))
    return "".join(out)


# =========================================================================== janela
class SheetsWindow(C.DocWindow):
    APP_TITLE = "GVC SHEETS"

    def __init__(self):
        super().__init__((1100, 720))
        self.families = C.font_families()
        self.def_font = C.default_font(self.families)
        self.cells, self.styles, self.col_w, self.row_h = {}, {}, {}, {}
        self.NR, self.NC = 200, 26
        self.sel = [0, 0, 0, 0]     # r1, c1, r2, c2 (âncora = r1,c1; foco = r2,c2)
        self.engine = Engine(self.cells)
        self.drag = None
        self.guard = False
        self.layout_cache()

        menu = [
            ("Arquivo", [("Novo", "<Primary>n", self.action_new), ("Abrir...", "<Primary>o", self.action_open),
                         ("Salvar", "<Primary>s", self.action_save), ("Salvar como...", "<Primary><Shift>s", self.action_save_as),
                         ("Exportar para PDF...", "<Primary><Shift>e", self.action_export_pdf), None, ("Fechar", "<Primary>q", self.close)]),
            ("Editar", [("Desfazer", "<Primary>z", lambda: self.undo.do_undo()), ("Refazer", "<Primary>y", lambda: self.undo.do_redo()), None,
                        ("Copiar", "<Primary>c", self.copy), ("Recortar", "<Primary>x", self.cut), ("Colar", "<Primary>v", self.paste),
                        ("Limpar células", None, self.clear_sel)]),
            ("Formatar", [("Negrito", "<Primary>b", self.toggle_bold), None,
                          ("Contorno fino", None, lambda: self.set_borders("outline", 1)), ("Contorno grosso", None, lambda: self.set_borders("outline", 3)),
                          ("Todas as bordas finas", None, lambda: self.set_borders("all", 1)), ("Todas as bordas grossas", None, lambda: self.set_borders("all", 3)),
                          ("Remover bordas", None, lambda: self.set_borders("all", 0))]),
            ("Ajuda", [("Sobre o GVC SHEETS", None, lambda: C.about_dialog(self, "GVC SHEETS", "gvc-sheets", "GVC_Sheets.png", "Planilha leve do GVC WORK."))]),
        ]
        bar = C.build_menubar(self, menu)

        self.font_combo = Gtk.ComboBoxText.new_with_entry()
        for f in self.families:
            self.font_combo.append_text(f)
        self.font_combo.get_child().set_width_chars(16)
        self.font_combo.get_child().set_text(self.def_font)
        self.font_combo.connect("changed", self.on_font)
        self.size_spin = Gtk.SpinButton.new_with_range(6, 72, 1)
        self.size_spin.set_value(11)
        self.size_spin.connect("value-changed", self.on_size)
        self.bold_btn = C.button(markup="<b>N</b>", tooltip="Negrito (Ctrl+B)", handler=lambda w: self.toggle_bold())
        bmenu = Gtk.Menu()
        for lab, mode, w in (("Contorno fino", "outline", 1), ("Contorno grosso", "outline", 3), ("Todas as bordas finas", "all", 1),
                             ("Todas as bordas grossas", "all", 3), ("Sem bordas", "all", 0)):
            mi = Gtk.MenuItem(label=lab)
            mi.connect("activate", lambda _w, m=mode, ww=w: self.set_borders(m, ww))
            bmenu.append(mi)
        bmenu.show_all()
        self.border_btn = Gtk.MenuButton(label="Bordas")
        self.border_btn.set_popup(bmenu)
        self.border_btn.set_can_focus(False)
        toolbar = C.toolbar_row(self.font_combo, self.size_spin, self.bold_btn, "|", self.border_btn)

        self.name_lbl = Gtk.Label(label="A1", width_chars=6)
        self.formula = Gtk.Entry()
        self.formula.connect("activate", self.on_formula_enter)
        self.formula.connect("key-press-event", self.on_formula_key)
        fb = Gtk.Box(spacing=6)
        fb.get_style_context().add_class("gvc-toolbar")
        fb.pack_start(self.name_lbl, False, False, 4)
        fb.pack_start(Gtk.Label(label="fx"), False, False, 0)
        fb.pack_start(self.formula, True, True, 0)

        self.canvas = Gtk.DrawingArea()
        self.canvas.set_can_focus(True)
        self.canvas.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                               | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.canvas.connect("draw", self.on_draw)
        self.canvas.connect("button-press-event", self.on_press)
        self.canvas.connect("button-release-event", self.on_release)
        self.canvas.connect("motion-notify-event", self.on_motion)
        self.canvas.connect("key-press-event", self.on_key)
        self.sw = Gtk.ScrolledWindow()
        self.sw.add(self.canvas)
        for adj in (self.sw.get_hadjustment(), self.sw.get_vadjustment()):
            adj.connect("value-changed", lambda *_: self.canvas.queue_draw())
        self.status = C.status_label()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w, exp in ((bar, False), (toolbar, False), (fb, False), (self.sw, True), (self.status, False)):
            box.pack_start(w, exp, exp, 0)
        self.add(box)
        self.undo = C.UndoStack(self.capture, self.restore)
        self.refresh_ui()

    # ------------------------------------------------------------------ geometria
    def cw(self, c):
        return self.col_w.get(c, DEF_W)

    def rh(self, r):
        return self.row_h.get(r, DEF_H)

    def layout_cache(self):
        self.xs, x = [0], 0
        for c in range(self.NC):
            x += self.cw(c)
            self.xs.append(x)
        self.ys, y = [0], 0
        for r in range(self.NR):
            y += self.rh(r)
            self.ys.append(y)
        if hasattr(self, "canvas"):
            self.canvas.set_size_request(HDR_W + x + 40, HDR_H + y + 40)

    def ensure_size(self, r, c):
        ch = False
        if r >= self.NR - 5 and self.NR < MAX_R:
            self.NR = min(MAX_R, r + 50)
            ch = True
        if c >= self.NC - 2 and self.NC < MAX_C:
            self.NC = min(MAX_C, c + 6)
            ch = True
        if ch:
            self.layout_cache()

    def sel_rect(self):
        r1, c1, r2, c2 = self.sel
        return min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2)

    # ------------------------------------------------------------------ desenho
    def style(self, r, c):
        return self.styles.get((r, c), {})

    def make_layout(self, cr, text, st, res=None):
        lay = PangoCairo.create_layout(cr)
        if res:
            PangoCairo.context_set_resolution(lay.get_context(), res)
        fd = Pango.FontDescription("%s %g" % (st.get("fam") or self.def_font, st.get("size") or 11))
        if st.get("b"):
            fd.set_weight(Pango.Weight.BOLD)
        lay.set_font_description(fd)
        lay.set_text(text, -1)
        return lay

    def on_draw(self, w, cr):
        x0, y0, x1, y1 = cr.clip_extents()
        hx, vy = self.sw.get_hadjustment().get_value(), self.sw.get_vadjustment().get_value()
        cr.set_source_rgb(0.06, 0.06, 0.06)
        cr.paint()
        c_first = max(0, bisect.bisect_right(self.xs, x0 - HDR_W) - 1)
        c_last = min(self.NC - 1, bisect.bisect_right(self.xs, x1 - HDR_W))
        r_first = max(0, bisect.bisect_right(self.ys, y0 - HDR_H) - 1)
        r_last = min(self.NR - 1, bisect.bisect_right(self.ys, y1 - HDR_H))
        # grade
        cr.set_line_width(1)
        cr.set_source_rgb(0.17, 0.17, 0.17)
        for c in range(c_first, c_last + 2):
            x = HDR_W + self.xs[min(c, self.NC)] + 0.5
            cr.move_to(x, HDR_H + self.ys[r_first])
            cr.line_to(x, HDR_H + self.ys[min(r_last + 1, self.NR)])
        for r in range(r_first, r_last + 2):
            y = HDR_H + self.ys[min(r, self.NR)] + 0.5
            cr.move_to(HDR_W + self.xs[c_first], y)
            cr.line_to(HDR_W + self.xs[min(c_last + 1, self.NC)], y)
        cr.stroke()
        # texto
        for r in range(r_first, r_last + 1):
            for c in range(c_first, c_last + 1):
                if (r, c) not in self.cells:
                    continue
                txt, is_num = self.engine.display(r, c)
                if not txt:
                    continue
                st = self.style(r, c)
                lay = self.make_layout(cr, txt, st)
                x, y, wd, hh = HDR_W + self.xs[c], HDR_H + self.ys[r], self.cw(c), self.rh(r)
                cr.save()
                cr.rectangle(x + 1, y + 1, wd - 1, hh - 1)
                cr.clip()
                tw = lay.get_pixel_size()[0]
                tx = x + wd - tw - 5 if is_num or txt.startswith("#") else x + 5
                cr.move_to(tx, y + (hh - lay.get_pixel_size()[1]) / 2)
                cr.set_source_rgb(0.92, 0.92, 0.92)
                PangoCairo.show_layout(cr, lay)
                cr.restore()
        # bordas
        for r in range(r_first, r_last + 1):
            for c in range(c_first, c_last + 1):
                st = self.styles.get((r, c))
                if st:
                    for edge in "tbl r".replace(" ", ""):
                        wdt = self.edge_width(r, c, edge)
                        if wdt:
                            self.draw_edge(cr, r, c, edge, wdt)
        # seleção
        r1, c1, r2, c2 = self.sel_rect()
        sx, sy = HDR_W + self.xs[c1], HDR_H + self.ys[r1]
        sw_, sh_ = self.xs[c2 + 1] - self.xs[c1], self.ys[r2 + 1] - self.ys[r1]
        cr.set_source_rgba(0.99, 0.72, 0.145, 0.12)
        cr.rectangle(sx, sy, sw_, sh_)
        cr.fill()
        cr.set_source_rgb(0.99, 0.72, 0.145)
        cr.set_line_width(2)
        cr.rectangle(sx + 1, sy + 1, sw_ - 2, sh_ - 2)
        cr.stroke()
        # cabeçalhos fixos
        cr.set_source_rgb(0, 0, 0)
        cr.rectangle(hx, vy, 100000, HDR_H)
        cr.fill()
        cr.rectangle(hx, vy, HDR_W, 100000)
        cr.fill()
        for c in range(c_first, c_last + 1):
            x = HDR_W + self.xs[c]
            if c1 <= c <= c2:
                cr.set_source_rgb(0.99, 0.72, 0.145)
                cr.rectangle(x, vy + HDR_H - 3, self.cw(c), 3)
                cr.fill()
            self.hdr_text(cr, col_name(c), x, vy, self.cw(c), HDR_H)
        for r in range(r_first, r_last + 1):
            y = HDR_H + self.ys[r]
            if r1 <= r <= r2:
                cr.set_source_rgb(0.99, 0.72, 0.145)
                cr.rectangle(hx + HDR_W - 3, y, 3, self.rh(r))
                cr.fill()
            self.hdr_text(cr, str(r + 1), hx, y, HDR_W, self.rh(r))
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.rectangle(hx, vy, HDR_W, HDR_H)
        cr.fill()
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.set_line_width(1)
        cr.move_to(hx, vy + HDR_H + .5)
        cr.line_to(hx + 100000, vy + HDR_H + .5)
        cr.move_to(hx + HDR_W + .5, vy)
        cr.line_to(hx + HDR_W + .5, vy + 100000)
        cr.stroke()
        return False

    def hdr_text(self, cr, text, x, y, w, h):
        lay = self.make_layout(cr, text, {"size": 9})
        tw, th = lay.get_pixel_size()
        cr.set_source_rgb(0.6, 0.6, 0.6)
        cr.move_to(x + (w - tw) / 2, y + (h - th) / 2)
        PangoCairo.show_layout(cr, lay)

    def edge_width(self, r, c, e):
        own = self.styles.get((r, c), {}).get("b" + e, 0)
        nb = {"t": (r - 1, c, "bb"), "b": (r + 1, c, "bt"), "l": (r, c - 1, "br"), "r": (r, c + 1, "bl")}[e]
        return max(own, self.styles.get((nb[0], nb[1]), {}).get(nb[2], 0))

    def draw_edge(self, cr, r, c, e, wdt):
        x, y = HDR_W + self.xs[c], HDR_H + self.ys[r]
        x2, y2 = HDR_W + self.xs[c + 1], HDR_H + self.ys[r + 1]
        cr.set_source_rgb(0.95, 0.95, 0.95)
        cr.set_line_width(wdt)
        o = 0.5 if wdt % 2 else 0
        if e == "t":
            cr.move_to(x, y + o); cr.line_to(x2, y + o)
        elif e == "b":
            cr.move_to(x, y2 + o); cr.line_to(x2, y2 + o)
        elif e == "l":
            cr.move_to(x + o, y); cr.line_to(x + o, y2)
        else:
            cr.move_to(x2 + o, y); cr.line_to(x2 + o, y2)
        cr.stroke()

    # ------------------------------------------------------------------ mouse e teclado
    def hit(self, x, y):
        hx, vy = self.sw.get_hadjustment().get_value(), self.sw.get_vadjustment().get_value()
        in_col_hdr = y < vy + HDR_H
        in_row_hdr = x < hx + HDR_W
        c = min(self.NC - 1, max(0, bisect.bisect_right(self.xs, x - HDR_W) - 1)) if x >= HDR_W else 0
        r = min(self.NR - 1, max(0, bisect.bisect_right(self.ys, y - HDR_H) - 1)) if y >= HDR_H else 0
        return in_col_hdr, in_row_hdr, r, c

    def border_near(self, x, y, in_col, in_row):
        if in_col and not in_row:
            for c in range(self.NC):
                if abs(x - (HDR_W + self.xs[c + 1])) <= 4:
                    return ("col", c)
        if in_row and not in_col:
            for r in range(self.NR):
                if abs(y - (HDR_H + self.ys[r + 1])) <= 4:
                    return ("row", r)
        return None

    def on_press(self, w, ev):
        self.canvas.grab_focus()
        self.commit_edit()
        ic, ir, r, c = self.hit(ev.x, ev.y)
        b = self.border_near(ev.x, ev.y, ic, ir)
        if b:
            self.drag = ("resize", b[0], b[1], ev.x if b[0] == "col" else ev.y, self.cw(b[1]) if b[0] == "col" else self.rh(b[1]))
            return True
        if ic and ir:
            self.sel = [0, 0, self.NR - 1, self.NC - 1]
        elif ic:
            self.sel = [0, c, self.NR - 1, c] if not (ev.state & Gdk.ModifierType.SHIFT_MASK) else [self.sel[0], self.sel[1], self.NR - 1, c]
            self.drag = ("selcol", c)
        elif ir:
            self.sel = [r, 0, r, self.NC - 1]
            self.drag = ("selrow", r)
        else:
            if ev.state & Gdk.ModifierType.SHIFT_MASK:
                self.sel[2], self.sel[3] = r, c
            else:
                self.sel = [r, c, r, c]
            self.drag = ("sel",)
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self.start_edit()
        self.refresh_ui()
        return True

    def on_motion(self, w, ev):
        ic, ir, r, c = self.hit(ev.x, ev.y)
        if not (ev.state & Gdk.ModifierType.BUTTON1_MASK):
            b = self.border_near(ev.x, ev.y, ic, ir)
            cur = Gdk.Cursor.new_from_name(w.get_display(), "col-resize" if b and b[0] == "col" else "row-resize" if b else "default")
            w.get_window().set_cursor(cur)
            return
        if not self.drag:
            return
        if self.drag[0] == "resize":
            _, kind, idx, start, orig = self.drag
            if kind == "col":
                self.col_w[idx] = max(20, int(orig + ev.x - start))
            else:
                self.row_h[idx] = max(14, int(orig + ev.y - start))
            self.layout_cache()
        elif self.drag[0] == "sel":
            self.sel[2], self.sel[3] = r, c
        elif self.drag[0] == "selcol":
            self.sel[2], self.sel[3] = self.NR - 1, c
        elif self.drag[0] == "selrow":
            self.sel[2], self.sel[3] = r, self.NC - 1
        self.refresh_ui(light=True)

    def on_release(self, w, ev):
        if self.drag and self.drag[0] == "resize":
            self.set_modified()
            self.undo.changed(0)
        self.drag = None

    def move(self, dr, dc, extend=False):
        r, c = (self.sel[2], self.sel[3]) if extend else (self.sel[0], self.sel[1])
        r, c = max(0, min(MAX_R - 1, r + dr)), max(0, min(MAX_C - 1, c + dc))
        self.ensure_size(r, c)
        r, c = min(r, self.NR - 1), min(c, self.NC - 1)
        if extend:
            self.sel[2], self.sel[3] = r, c
        else:
            self.sel = [r, c, r, c]
        self.refresh_ui()
        self.scroll_to(r, c)

    def scroll_to(self, r, c):
        h, v = self.sw.get_hadjustment(), self.sw.get_vadjustment()
        x, y = HDR_W + self.xs[c], HDR_H + self.ys[r]
        if x < h.get_value() + HDR_W:
            h.set_value(max(0, x - HDR_W))
        elif x + self.cw(c) > h.get_value() + h.get_page_size():
            h.set_value(x + self.cw(c) - h.get_page_size())
        if y < v.get_value() + HDR_H:
            v.set_value(max(0, y - HDR_H))
        elif y + self.rh(r) > v.get_value() + v.get_page_size():
            v.set_value(y + self.rh(r) - v.get_page_size())

    def on_key(self, w, ev):
        k = ev.keyval
        shift = bool(ev.state & Gdk.ModifierType.SHIFT_MASK)
        ctrl = bool(ev.state & Gdk.ModifierType.CONTROL_MASK)
        mv = {Gdk.KEY_Up: (-1, 0), Gdk.KEY_Down: (1, 0), Gdk.KEY_Left: (0, -1), Gdk.KEY_Right: (0, 1),
              Gdk.KEY_Return: (-1 if shift else 1, 0), Gdk.KEY_Tab: (0, -1 if shift else 1), Gdk.KEY_ISO_Left_Tab: (0, -1)}
        if k in mv:
            self.move(*mv[k], extend=shift and k in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Left, Gdk.KEY_Right))
            return True
        if k == Gdk.KEY_Page_Down:
            self.move(20, 0)
            return True
        if k == Gdk.KEY_Page_Up:
            self.move(-20, 0)
            return True
        if k == Gdk.KEY_Home:
            self.move(0, -self.sel[1])
            return True
        if k in (Gdk.KEY_Delete, Gdk.KEY_BackSpace):
            self.clear_sel()
            return True
        if k == Gdk.KEY_F2:
            self.start_edit()
            return True
        ch = ev.string
        if ch and not ctrl and ch.isprintable():
            self.start_edit(ch)
            return True
        return False

    # ------------------------------------------------------------------ edição
    def start_edit(self, initial=None):
        r, c = self.sel[0], self.sel[1]
        self.formula.grab_focus()
        if initial is not None:
            self.formula.set_text(initial)
        else:
            self.formula.set_text(self.cells.get((r, c), ""))
        self.formula.set_position(-1)
        self.editing = True

    def commit_edit(self):
        if getattr(self, "editing", False):
            self.editing = False
            self.set_cell(self.sel[0], self.sel[1], self.formula.get_text())

    def on_formula_enter(self, e):
        self.commit_edit()
        self.canvas.grab_focus()
        self.move(1, 0)

    def on_formula_key(self, e, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.editing = False
            self.refresh_ui()
            self.canvas.grab_focus()
            return True
        if ev.keyval == Gdk.KEY_Tab:
            self.commit_edit()
            self.canvas.grab_focus()
            self.move(0, 1)
            return True
        return False

    def set_cell(self, r, c, text):
        if text == "":
            self.cells.pop((r, c), None)
        else:
            self.cells[(r, c)] = text
        self.ensure_size(r, c)
        self.engine.clear()
        self.changed()

    def changed(self):
        self.set_modified()
        self.undo.changed()
        self.refresh_ui()

    def clear_sel(self):
        r1, c1, r2, c2 = self.sel_rect()
        for key in [k for k in self.cells if r1 <= k[0] <= r2 and c1 <= k[1] <= c2]:
            del self.cells[key]
        self.engine.clear()
        self.changed()

    def refresh_ui(self, light=False):
        r, c = self.sel[0], self.sel[1]
        self.name_lbl.set_text("%s%d" % (col_name(c), r + 1))
        if not getattr(self, "editing", False):
            self.formula.set_text(self.cells.get((r, c), ""))
        st = self.style(r, c)
        self.guard = True
        self.font_combo.get_child().set_text(st.get("fam") or self.def_font)
        self.size_spin.set_value(st.get("size") or 11)
        self.guard = False
        r1, c1, r2, c2 = self.sel_rect()
        vals = [v for rr in range(r1, min(r2, r1 + 500) + 1) for cc in range(c1, min(c2, c1 + 100) + 1)
                for v in [self.engine.value(rr, cc)] if isinstance(v, float)]
        self.status.set_text("Seleção: %s%d:%s%d" % (col_name(c1), r1 + 1, col_name(c2), r2 + 1)
                             + (f"   |   Soma: {fmt_number(sum(vals))}   Média: {fmt_number(sum(vals) / len(vals))}   Contagem: {len(vals)}" if vals else ""))
        self.canvas.queue_draw()

    # ------------------------------------------------------------------ estilo
    def apply_style(self, **kv):
        r1, c1, r2, c2 = self.sel_rect()
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                st = self.styles.setdefault((r, c), {})
                st.update(kv)
        self.changed()

    def on_font(self, combo):
        n = combo.get_child().get_text().strip()
        if not self.guard and n in self.families:
            self.apply_style(fam=n)

    def on_size(self, spin):
        if not self.guard:
            self.apply_style(size=float(spin.get_value()))

    def toggle_bold(self):
        self.apply_style(b=not self.style(self.sel[0], self.sel[1]).get("b", False))

    def set_borders(self, mode, width):
        r1, c1, r2, c2 = self.sel_rect()
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                st = self.styles.setdefault((r, c), {})
                edges = {"t": r == r1, "b": r == r2, "l": c == c1, "r": c == c2} if mode == "outline" else dict.fromkeys("tblr", True)
                for e, on in edges.items():
                    if on:
                        st["b" + e] = width
                        nb = {"t": (r - 1, c, "bb"), "b": (r + 1, c, "bt"), "l": (r, c - 1, "br"), "r": (r, c + 1, "bl")}[e]
                        if width == 0 and nb[:2] in self.styles:
                            self.styles[nb[:2]][nb[2]] = 0
        self.changed()

    # ------------------------------------------------------------------ área de transferência
    def copy(self):
        if self.formula.has_focus():
            self.formula.copy_clipboard()
            return
        r1, c1, r2, c2 = self.sel_rect()
        txt = "\n".join("\t".join(self.cells.get((r, c), "") for c in range(c1, c2 + 1)) for r in range(r1, r2 + 1))
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(txt, -1)

    def cut(self):
        if self.formula.has_focus():
            self.formula.cut_clipboard()
            return
        self.copy()
        self.clear_sel()

    def paste(self):
        if self.formula.has_focus():
            self.formula.paste_clipboard()
            return
        txt = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        if not txt:
            return
        r0, c0 = self.sel[0], self.sel[1]
        for i, line in enumerate(txt.rstrip("\n").split("\n")):
            for j, v in enumerate(line.split("\t")):
                if r0 + i < MAX_R and c0 + j < MAX_C:
                    self.ensure_size(r0 + i, c0 + j)
                    if v:
                        self.cells[(r0 + i, c0 + j)] = v
                    else:
                        self.cells.pop((r0 + i, c0 + j), None)
        self.engine.clear()
        self.changed()

    # ------------------------------------------------------------------ desfazer
    def capture(self):
        return (copy.deepcopy(self.cells), copy.deepcopy(self.styles), dict(self.col_w), dict(self.row_h))

    def restore(self, st):
        self.cells.clear()
        self.cells.update(copy.deepcopy(st[0]))
        self.styles, self.col_w, self.row_h = copy.deepcopy(st[1]), dict(st[2]), dict(st[3])
        self.engine.clear()
        self.layout_cache()
        self.set_modified()
        self.refresh_ui()

    # ------------------------------------------------------------------ arquivos
    def action_new(self):
        if not self.save_before_continue():
            return
        self.reset_data()
        self.path = None
        self.set_modified(False)
        self.update_title()

    def reset_data(self):
        self.cells.clear()
        self.styles.clear()
        self.col_w.clear()
        self.row_h.clear()
        self.NR, self.NC = 200, 26
        self.sel = [0, 0, 0, 0]
        self.engine.clear()
        self.layout_cache()
        self.undo.reset()
        self.refresh_ui()

    def action_open(self):
        if self.save_before_continue():
            p = C.ask_open(self, "Abrir planilha", OPEN_FORMATS, self.start_dir())
            if p:
                self.open_path(p)

    def open_path(self, p):
        try:
            ext = os.path.splitext(p)[1].lower()
            data = self.load_xlsx(p) if ext == ".xlsx" else self.load_csv(p)
        except Exception as exc:  # noqa: BLE001
            C.message(self, "Não foi possível abrir o arquivo", str(exc), Gtk.MessageType.ERROR)
            return
        self.reset_data()
        self.cells.update(data[0])
        self.styles.update(data[1])
        self.col_w.update(data[2])
        self.row_h.update(data[3])
        mr = max([k[0] for k in self.cells] + [0])
        mc = max([k[1] for k in self.cells] + [0])
        self.NR, self.NC = max(200, min(MAX_R, mr + 50)), max(26, min(MAX_C, mc + 6))
        self.layout_cache()
        self.path = p
        self.engine.clear()
        self.undo.reset()
        self.set_modified(False)
        self.update_title()
        self.refresh_ui()

    @staticmethod
    def load_csv(p):
        with open(p, "rb") as f:
            raw = f.read()
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            txt = raw.decode("latin-1")
        try:
            dialect = csv.Sniffer().sniff(txt[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        cells = {}
        for r, row in enumerate(csv.reader(txt.splitlines(), dialect)):
            if r >= MAX_R:
                break
            for c, v in enumerate(row[:MAX_C]):
                if v != "":
                    cells[(r, c)] = v
        return cells, {}, {}, {}

    @staticmethod
    def load_xlsx(p):
        import openpyxl
        wb = openpyxl.load_workbook(p)
        ws = wb.active
        cells, styles, cw, rh = {}, {}, {}, {}
        for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, MAX_R), max_col=min(ws.max_column, MAX_C)):
            for cell in row:
                r, c = cell.row - 1, cell.column - 1
                if cell.value is not None:
                    v = cell.value
                    cells[(r, c)] = v if isinstance(v, str) else fmt_number(float(v)) if isinstance(v, (int, float)) else str(v)
                st = {}
                if cell.has_style:
                    f = cell.font
                    if f and f.name:
                        st["fam"] = f.name
                    if f and f.sz:
                        st["size"] = float(f.sz)
                    if f and f.b:
                        st["b"] = True
                    bd = cell.border
                    for e, side in (("t", bd.top), ("b", bd.bottom), ("l", bd.left), ("r", bd.right)):
                        if side and side.style:
                            st["b" + e] = 3 if side.style in ("medium", "thick", "double") else 1
                if st:
                    styles[(r, c)] = st
        for letter, d in ws.column_dimensions.items():
            if d.width:
                cw[col_index(letter)] = int(d.width * 7 + 5)
        for r, d in ws.row_dimensions.items():
            if d.height and r <= MAX_R:
                rh[r - 1] = int(d.height * 4 / 3)
        return cells, styles, cw, rh

    def save_xlsx(self, p):
        import openpyxl
        from openpyxl.styles import Border, Font, Side
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Planilha1"
        sidew = {1: "thin", 3: "thick"}
        for key in set(self.cells) | set(self.styles):
            r, c = key
            cell = ws.cell(row=r + 1, column=c + 1)
            raw = self.cells.get(key)
            if raw is not None:
                if raw.startswith("="):
                    cell.value = to_excel_formula(raw)
                else:
                    n = parse_number(raw)
                    cell.value = (int(n) if n == int(n) else n) if n is not None else raw
            st = self.styles.get(key, {})
            if st:
                cell.font = Font(name=st.get("fam") or self.def_font, size=st.get("size") or 11, bold=bool(st.get("b")))
                cell.border = Border(**{n: Side(style=sidew[st.get("b" + e)]) for e, n in (("t", "top"), ("b", "bottom"), ("l", "left"), ("r", "right")) if st.get("b" + e)})
        for c, w in self.col_w.items():
            ws.column_dimensions[col_name(c)].width = max(1, (w - 5) / 7)
        for r, h in self.row_h.items():
            ws.row_dimensions[r + 1].height = h * 0.75
        wb.save(p)

    def save_csv(self, p):
        mr, mc = self.used_range()
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            for r in range(mr + 1):
                w.writerow([self.engine.display(r, c)[0] for c in range(mc + 1)])

    def used_range(self):
        keys = list(self.cells) + [k for k, v in self.styles.items() if any(v.get("b" + e) for e in "tblr")]
        return (max([k[0] for k in keys] + [0]), max([k[1] for k in keys] + [0]))

    def action_save(self):
        if self.path and self.path.lower().endswith((".xlsx", ".csv")):
            self.write(self.path, os.path.splitext(self.path)[1].lstrip(".").lower())
        else:
            self.action_save_as()

    def action_save_as(self):
        name = os.path.splitext(self.display_name())[0] if self.path else "Planilha"
        p, ext = C.ask_save(self, "Salvar como", name + ".xlsx", SAVE_FORMATS, self.start_dir())
        if p:
            self.write(p, ext)
            if ext in ("xlsx", "csv") and not self.modified:
                self.path = p
                self.update_title()

    def write(self, p, ext):
        self.commit_edit()
        try:
            {"xlsx": self.save_xlsx, "csv": self.save_csv, "pdf": self.save_pdf}[ext](p)
            if ext in ("xlsx", "csv"):
                self.path = p
                self.set_modified(False)
                self.update_title()
        except Exception as exc:  # noqa: BLE001
            C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)

    def action_export_pdf(self):
        name = os.path.splitext(self.display_name())[0] if self.path else "Planilha"
        p, _ = C.ask_save(self, "Exportar para PDF", name + ".pdf", [("PDF (limpo)", "pdf")], self.start_dir())
        if p:
            self.write(p, "pdf")

    def save_pdf(self, p):
        PW, PH, M = 842.0, 595.0, 36.0
        mr, mc = self.used_range()
        surf = cairo.PDFSurface(p, PW, PH)
        cr = cairo.Context(surf)
        wpt = [self.cw(c) * 0.75 for c in range(mc + 1)]
        hpt = [self.rh(r) * 0.75 for r in range(mr + 1)]

        def blocks(sizes, limit):
            out, start, acc = [], 0, 0
            for i, s in enumerate(sizes):
                if acc + s > limit and i > start:
                    out.append((start, i - 1))
                    start, acc = i, 0
                acc += s
            out.append((start, len(sizes) - 1))
            return out
        first = True
        for rb in blocks(hpt, PH - 2 * M):
            for cb in blocks(wpt, PW - 2 * M):
                if not first:
                    cr.show_page()
                first = False
                xs, ys = [M], [M]
                for c in range(cb[0], cb[1] + 1):
                    xs.append(xs[-1] + wpt[c])
                for r in range(rb[0], rb[1] + 1):
                    ys.append(ys[-1] + hpt[r])
                cr.set_source_rgb(0.75, 0.75, 0.75)
                cr.set_line_width(0.5)
                for x in xs:
                    cr.move_to(x, ys[0]); cr.line_to(x, ys[-1])
                for y in ys:
                    cr.move_to(xs[0], y); cr.line_to(xs[-1], y)
                cr.stroke()
                for r in range(rb[0], rb[1] + 1):
                    for c in range(cb[0], cb[1] + 1):
                        i, j = r - rb[0], c - cb[0]
                        x, y, w, h = xs[j], ys[i], wpt[c], hpt[r]
                        if (r, c) in self.cells:
                            txt, is_num = self.engine.display(r, c)
                            if txt:
                                lay = self.make_layout(cr, txt, self.style(r, c), res=72)
                                tw, th = lay.get_size()
                                cr.save()
                                cr.rectangle(x, y, w, h)
                                cr.clip()
                                cr.move_to(x + w - tw / Pango.SCALE - 3 if is_num else x + 3, y + (h - th / Pango.SCALE) / 2)
                                cr.set_source_rgb(0, 0, 0)
                                PangoCairo.show_layout(cr, lay)
                                cr.restore()
                        cr.set_source_rgb(0, 0, 0)
                        for e in "tblr":
                            bw = self.edge_width(r, c, e)
                            if bw:
                                cr.set_line_width(bw * 0.75)
                                if e == "t":
                                    cr.move_to(x, y); cr.line_to(x + w, y)
                                elif e == "b":
                                    cr.move_to(x, y + h); cr.line_to(x + w, y + h)
                                elif e == "l":
                                    cr.move_to(x, y); cr.line_to(x, y + h)
                                else:
                                    cr.move_to(x + w, y); cr.line_to(x + w, y + h)
                                cr.stroke()
        surf.finish()


def main():
    C.init_app("gvc-sheets", "gvc-sheets", "GVC_Sheets.png")
    files = C.argv_files()
    choice = None if files else C.document_start(
        "GVC SHEETS", "Comece uma planilha do zero, use uma estrutura simples ou abra um arquivo existente.",
        new_label="Planilha em branco", templates=("Orçamento mensal",),
    )
    if not files and choice is None:
        return
    win = SheetsWindow()
    if files:
        win.open_path(files[0])
    elif choice[0] == "open":
        GLib.idle_add(win.action_open)
    elif choice[0] == "template":
        win.cells.update({
            (0, 0): "Categoria", (0, 1): "Valor",
            (1, 0): "Moradia", (1, 1): "0",
            (2, 0): "Alimentação", (2, 1): "0",
            (3, 0): "Transporte", (3, 1): "0",
            (4, 0): "Outros", (4, 1): "0",
            (5, 0): "Total", (5, 1): "=B2+B3+B4+B5",
        })
        win.refresh_ui()
        win.set_modified(True)
        win.undo.reset()
    C.run(win)


if __name__ == "__main__":
    main()
