#!/usr/bin/env python3
"""GVC WORK - biblioteca comum: tema GVC OS, menus, diálogos, desfazer/refazer e créditos.

Cada aplicativo (gvc-docs, gvc-sheets, gvc-slides, gvc-pdf, gvc-notes) é independente;
este módulo só concentra o que é igual entre eles (tema escuro, atalhos, diálogos).
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
"""
import hashlib
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

AUTHOR = "Gustavo Vicente Cardoso"
BRAND = "GVC Dev"
INSTAGRAM = "https://www.instagram.com/gvc.dev/"
VERSION = "1.0.0"
CREDITS_FILE = "/usr/share/gvc-os/CREDITS"

BLACK, PANEL, LINE = "#000000", "#0a0a0a", "#262626"
YELLOW, ORANGE = "#FCB825", "#F4511E"

CSS = f"""
* {{ font-family: "DejaVu Sans", sans-serif; }}
window, .background {{ background-color: {PANEL}; color: #eaeaea; }}
menubar, menubar > menuitem {{ background-color: {BLACK}; color: #eaeaea; }}
menubar > menuitem:hover {{ background-color: {YELLOW}; color: #000; }}
menu, .menu, .popup {{ background-color: {BLACK}; color: #eaeaea; border: 1px solid {LINE}; }}
menuitem:hover {{ background-color: {YELLOW}; color: #000; }}
menuitem:hover * {{ color: #000; }}
separator {{ background-color: {LINE}; min-height: 1px; min-width: 1px; }}
button {{ background-image: none; background-color: #141414; color: #eaeaea; border: 1px solid {LINE};
  border-radius: 4px; padding: 2px 8px; box-shadow: none; text-shadow: none; min-height: 24px; }}
button:hover {{ background-color: #1f1f1f; border-color: {YELLOW}; }}
button:checked, button.gvc-primary {{ background-color: {YELLOW}; color: #000; border-color: {YELLOW}; }}
button.gvc-danger:hover {{ border-color: {ORANGE}; color: {ORANGE}; }}
entry, spinbutton, combobox button, combobox entry {{ background-image: none; background-color: #111; color: #eaeaea;
  border: 1px solid {LINE}; border-radius: 4px; box-shadow: none; min-height: 24px; }}
entry:focus, spinbutton:focus {{ border-color: {YELLOW}; }}
spinbutton button {{ padding: 0 4px; }}
toolbar-box, .gvc-toolbar {{ background-color: {PANEL}; padding: 4px 6px; border-bottom: 1px solid {LINE}; }}
.gvc-status {{ background-color: {BLACK}; color: #9a9a9a; padding: 3px 10px; border-top: 1px solid {LINE}; font-size: 9pt; }}
.gvc-title {{ color: {YELLOW}; font-weight: bold; font-size: 15pt; }}
.gvc-muted {{ color: #8a8a8a; }}
.gvc-card {{ background-color: #111; border: 1px solid {LINE}; border-radius: 8px; padding: 8px; }}
textview, textview text {{ background-color: #121212; color: #eaeaea; caret-color: {YELLOW}; }}
textview.gvc-paper, textview.gvc-paper text {{ background-color: #ffffff; color: #111111; caret-color: #111111; }}
textview selection, textview text selection {{ background-color: {YELLOW}; color: #000; }}
scrolledwindow {{ border: none; }}
scrollbar {{ background-color: {BLACK}; }}
scrollbar slider {{ background-color: #333; border-radius: 6px; min-width: 9px; min-height: 9px; }}
scrollbar slider:hover {{ background-color: {YELLOW}; }}
list, row {{ background-color: {PANEL}; color: #eaeaea; }}
row:selected {{ background-color: #1d1d1d; border-left: 3px solid {YELLOW}; }}
tooltip, tooltip * {{ background-color: {BLACK}; color: #eaeaea; }}
"""


IS_WIN = os.name == "nt"
FROZEN = bool(getattr(sys, "frozen", False))


def app_root():
    """Pasta do app: do executável (Windows/PyInstaller) ou do repositório."""
    if FROZEN:
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def res_dirs():
    """Pastas onde procurar assets/work (repositório, payload do sistema, pasta do instalador Windows)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return (os.path.join(app_root(), "assets", "work"),
            os.path.join(here, "..", "..", "assets", "work"),
            "/usr/share/gvc-work/payload/assets/work")



# --------------------------------------------------------------------------- tema
def init_app(prgname, icon_name, icon_file):
    """Define app-id (ícone/agrupamento na Waybar), ícone padrão e tema escuro."""
    GLib.set_prgname(prgname)
    GLib.set_application_name(prgname.upper().replace("-", " "))
    settings = Gtk.Settings.get_default()
    settings.set_property("gtk-application-prefer-dark-theme", True)
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    theme = Gtk.IconTheme.get_default()
    here = os.path.dirname(os.path.abspath(__file__))
    for d in res_dirs():
        theme.append_search_path(os.path.join(d, "hicolor")) if os.path.isdir(os.path.join(d, "hicolor")) else None
    if theme.has_icon(icon_name):
        Gtk.Window.set_default_icon_name(icon_name)
    else:
        for d in res_dirs():
            p = os.path.join(d, icon_file)
            if os.path.exists(p):
                Gtk.Window.set_default_icon(GdkPixbuf.Pixbuf.new_from_file_at_size(p, 256, 256))
                break


def app_pixbuf(name, icon_file, size):
    """Ícone do app como pixbuf (tema do sistema ou arquivo do repositório)."""
    theme = Gtk.IconTheme.get_default()
    try:
        if theme.has_icon(name):
            return theme.load_icon(name, size, 0)
    except GLib.Error:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    for d in res_dirs():
        p = os.path.join(d, icon_file)
        if os.path.exists(p):
            return GdkPixbuf.Pixbuf.new_from_file_at_size(p, size, size)
    return None


# --------------------------------------------------------------------------- créditos
def credits_text():
    """Créditos oficiais: lê do arquivo protegido do sistema; se faltar, usa a cópia embutida."""
    for path in (CREDITS_FILE, os.path.join(app_root(), "CREDITS")):
        try:
            with open(path, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            continue
    return f"GVC OS / GVC WORK\nCopyright (c) 2026 {AUTHOR} ({BRAND}). Todos os direitos reservados.\n{INSTAGRAM}"


def about_dialog(parent, title, icon_name, icon_file, description):
    d = Gtk.AboutDialog(transient_for=parent, modal=True)
    d.set_program_name(title)
    d.set_version(VERSION)
    d.set_comments(description)
    d.set_copyright(f"Copyright (c) 2026 {AUTHOR} ({BRAND})")
    d.set_authors([AUTHOR])
    d.set_website(INSTAGRAM)
    d.set_website_label("instagram.com/gvc.dev")
    d.set_license("Todos os direitos reservados. Parte do GVC OS / GVC WORK.\n" + credits_text())
    d.set_wrap_license(True)
    pb = app_pixbuf(icon_name, icon_file, 96)
    if pb:
        d.set_logo(pb)
    d.run()
    d.destroy()


# --------------------------------------------------------------------------- widgets
def button(label=None, icon=None, tooltip=None, handler=None, toggle=False, markup=None):
    b = Gtk.ToggleButton() if toggle else Gtk.Button()
    if icon:
        b.set_image(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON))
        b.set_always_show_image(True)
    if markup:
        lab = Gtk.Label()
        lab.set_markup(markup)
        b.add(lab)
    elif label:
        b.set_label(label)
    if tooltip:
        b.set_tooltip_text(tooltip)
    if handler:
        b.connect("toggled" if toggle else "clicked", handler)
    b.set_can_focus(False)
    return b


def toolbar_row(*widgets):
    box = Gtk.Box(spacing=4)
    box.get_style_context().add_class("gvc-toolbar")
    for w in widgets:
        if w == "|":
            box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 4)
        else:
            box.pack_start(w, False, False, 0)
    return box


def status_label():
    lab = Gtk.Label(xalign=0)
    lab.get_style_context().add_class("gvc-status")
    return lab


def build_menubar(window, spec):
    """spec: [(titulo, [(rótulo, atalho|None, callback) | None (separador) | ('check', rótulo, atalho, ativo, callback)])]"""
    accel = Gtk.AccelGroup()
    window.add_accel_group(accel)
    bar = Gtk.MenuBar()
    for title, items in spec:
        top = Gtk.MenuItem(label=title)
        menu = Gtk.Menu()
        for it in items:
            if it is None:
                menu.append(Gtk.SeparatorMenuItem())
                continue
            if it[0] == "check":
                _, lab, acc, active, cb = it
                mi = Gtk.CheckMenuItem(label=lab)
                mi.set_active(active)
                mi.connect("toggled", cb)
            else:
                lab, acc, cb = it
                mi = Gtk.MenuItem(label=lab)
                mi.connect("activate", lambda _w, f=cb: f())
            if acc:
                key, mods = Gtk.accelerator_parse(acc)
                mi.add_accelerator("activate", accel, key, mods, Gtk.AccelFlags.VISIBLE)
            menu.append(mi)
        top.set_submenu(menu)
        bar.append(top)
    return bar


# --------------------------------------------------------------------------- diálogos
def _dialog_parent_ok(parent):
    return parent if isinstance(parent, Gtk.Window) else None


def message(parent, text, secondary=None, kind=Gtk.MessageType.INFO):
    d = Gtk.MessageDialog(transient_for=_dialog_parent_ok(parent), modal=True, message_type=kind,
                          buttons=Gtk.ButtonsType.OK, text=text)
    if secondary:
        d.format_secondary_text(secondary)
    d.run()
    d.destroy()


def confirm_discard(parent, name):
    """True = pode continuar (salvou ou descartou)."""
    d = Gtk.MessageDialog(transient_for=_dialog_parent_ok(parent), modal=True, message_type=Gtk.MessageType.QUESTION,
                          text=f"Salvar alterações em \"{name}\"?")
    d.format_secondary_text("Se não salvar, as alterações serão perdidas.")
    d.add_button("Descartar", Gtk.ResponseType.REJECT)
    d.add_button("Cancelar", Gtk.ResponseType.CANCEL)
    d.add_button("Salvar", Gtk.ResponseType.ACCEPT)
    r = d.run()
    d.destroy()
    return r


def ask_open(parent, title, formats, start_dir=None):
    """formats: [(rótulo, [padrões])]. Retorna caminho ou None."""
    d = Gtk.FileChooserDialog(title=title, transient_for=_dialog_parent_ok(parent), action=Gtk.FileChooserAction.OPEN)
    d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Abrir", Gtk.ResponseType.ACCEPT)
    allp = []
    for label, pats in formats:
        allp += pats
    f0 = Gtk.FileFilter()
    f0.set_name("Todos os formatos compatíveis")
    for p in allp:
        f0.add_pattern(p)
        f0.add_pattern(p.upper())
    d.add_filter(f0)
    for label, pats in formats:
        f = Gtk.FileFilter()
        f.set_name(label)
        for p in pats:
            f.add_pattern(p)
            f.add_pattern(p.upper())
        d.add_filter(f)
    fa = Gtk.FileFilter()
    fa.set_name("Todos os arquivos")
    fa.add_pattern("*")
    d.add_filter(fa)
    if start_dir and os.path.isdir(start_dir):
        d.set_current_folder(start_dir)
    path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    return path


def ask_save(parent, title, default_name, formats, start_dir=None, keep_any_ext=False):
    """formats: [(rótulo, 'ext')]. O filtro escolhido define o formato.
    Retorna (caminho, ext) ou (None, None). Se o nome digitado já tem uma extensão da lista, ela vence."""
    d = Gtk.FileChooserDialog(title=title, transient_for=_dialog_parent_ok(parent), action=Gtk.FileChooserAction.SAVE)
    d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Salvar", Gtk.ResponseType.ACCEPT)
    d.set_do_overwrite_confirmation(True)
    filters = {}
    for label, ext in formats:
        f = Gtk.FileFilter()
        f.set_name(f"{label} (*.{ext})")
        f.add_pattern(f"*.{ext}")
        d.add_filter(f)
        filters[f] = ext
    d.set_current_name(default_name)
    if start_dir and os.path.isdir(start_dir):
        d.set_current_folder(start_dir)
    if d.run() != Gtk.ResponseType.ACCEPT:
        d.destroy()
        return None, None
    path = d.get_filename()
    chosen = filters.get(d.get_filter(), formats[0][1])
    d.destroy()
    exts = [e for _, e in formats]
    typed = os.path.splitext(path)[1].lstrip(".").lower()
    if typed in exts:
        chosen = typed
    elif keep_any_ext and typed:   # bloco de notas: respeita qualquer extensão digitada (.conf, .ini...)
        chosen = typed
    else:
        path = f"{path}.{chosen}"
    return path, chosen


def ask_text(parent, title, label, default=""):
    d = Gtk.Dialog(title=title, transient_for=_dialog_parent_ok(parent), modal=True)
    d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
    box = d.get_content_area()
    box.set_spacing(8)
    box.set_border_width(12)
    box.add(Gtk.Label(label=label, xalign=0))
    e = Gtk.Entry(text=default, activates_default=True)
    box.add(e)
    d.set_default_response(Gtk.ResponseType.OK)
    d.show_all()
    out = e.get_text() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return out


def ask_color(parent, title, current=None):
    d = Gtk.ColorChooserDialog(title=title, transient_for=_dialog_parent_ok(parent))
    d.set_use_alpha(False)
    palette = [YELLOW, ORANGE, "#FFFFFF", "#000000", "#D32F2F", "#2E7D32", "#1565C0", "#6A1B9A", "#757575", "#FFEB3B"]
    cols = []
    for h in palette:
        c = Gdk.RGBA()
        c.parse(h)
        cols.append(c)
    d.add_palette(Gtk.Orientation.HORIZONTAL, 10, cols)
    if current:
        c = Gdk.RGBA()
        if c.parse(current):
            d.set_rgba(c)
    out = None
    if d.run() == Gtk.ResponseType.OK:
        c = d.get_rgba()
        out = "#%02X%02X%02X" % (round(c.red * 255), round(c.green * 255), round(c.blue * 255))
    d.destroy()
    return out


def font_families():
    """Famílias de fonte instaladas no sistema (lidas em tempo real)."""
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import PangoCairo
    names = sorted({f.get_name() for f in PangoCairo.font_map_get_default().list_families()}, key=str.lower)
    return names or ["Sans"]


def default_font(families):
    for pref in ("Liberation Sans", "DejaVu Sans", "Sans"):
        if pref in families:
            return pref
    return families[0]


# --------------------------------------------------------------------------- desfazer / refazer
class UndoStack:
    """Desfazer/refazer por instantâneos. capture() devolve o estado; restore(estado) o reaplica."""

    def __init__(self, capture, restore, limit=100):
        self.capture, self.restore, self.limit = capture, restore, limit
        self.undo, self.redo = [], []
        self.current = capture()
        self._timer = None
        self.suspended = False

    def changed(self, delay=500):
        """Chame após qualquer alteração; junta edições rápidas em um único passo."""
        if self.suspended:
            return
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(delay, self._commit)

    def _commit(self):
        self._timer = None
        self.flush()
        return False

    def flush(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
        state = self.capture()
        if state != self.current:
            self.undo.append(self.current)
            del self.undo[:-self.limit]
            self.current = state
            self.redo.clear()

    def do_undo(self):
        self.flush()
        if not self.undo:
            return
        self.redo.append(self.current)
        self.current = self.undo.pop()
        self._apply()

    def do_redo(self):
        self.flush()
        if not self.redo:
            return
        self.undo.append(self.current)
        self.current = self.redo.pop()
        self._apply()

    def _apply(self):
        self.suspended = True
        try:
            self.restore(self.current)
        finally:
            self.suspended = False

    def reset(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
        self.undo.clear()
        self.redo.clear()
        self.current = self.capture()


# --------------------------------------------------------------------------- base de janela de documento
class DocWindow(Gtk.Window):
    """Janela com nome de arquivo, marcação de modificado e confirmação ao fechar."""
    APP_TITLE = "GVC WORK"

    def __init__(self, size=(1000, 700)):
        super().__init__()
        self.path = None
        self.modified = False
        self.set_default_size(*size)
        self.connect("delete-event", self._on_delete)
        self.update_title()

    def display_name(self):
        return os.path.basename(self.path) if self.path else "Sem título"

    def update_title(self):
        self.set_title(f"{'* ' if self.modified else ''}{self.display_name()} - {self.APP_TITLE}")

    def set_modified(self, value=True):
        if self.modified != value:
            self.modified = value
            self.update_title()

    def save_before_continue(self):
        """True se pode seguir (novo/abrir/fechar)."""
        if not self.modified:
            return True
        r = confirm_discard(self, self.display_name())
        if r == Gtk.ResponseType.ACCEPT:
            self.action_save()
            return not self.modified
        return r == Gtk.ResponseType.REJECT

    def _on_delete(self, *_a):
        return not self.save_before_continue()

    def action_save(self):  # sobrescrito
        pass

    def start_dir(self):
        return os.path.dirname(self.path) if self.path else os.path.expanduser("~")


def run(window):
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()


def argv_files():
    """Arquivos passados na linha de comando (aceita file:// vindos do %U do .desktop)."""
    out = []
    for a in sys.argv[1:]:
        if a.startswith("file://"):
            a = GLib.filename_from_uri(a)[0]
        if not a.startswith("-"):
            out.append(a)
    return out


def sha256_file(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""
