#!/usr/bin/env python3
"""GVC WORK - biblioteca comum: tema GVC OS, menus, diálogos, desfazer/refazer e créditos.

Cada aplicativo (gvc-docs, gvc-sheets, gvc-slides, gvc-pdf, gvc-notes) é independente;
este módulo só concentra o que é igual entre eles (tema escuro, atalhos, diálogos).
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
"""
import hashlib
import os
import sys
import subprocess
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

AUTHOR = "Gustavo Vicente Cardoso"
BRAND = "GVC Dev"
INSTAGRAM = "https://www.instagram.com/gvc.dev/"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gvc_version import get_product_version

VERSION = get_product_version()
CREDITS_FILE = "/usr/share/gvc-os/CREDITS"

BLACK, PANEL, LINE = "#10141d", "#171c27", "#303a4b"
YELLOW, ORANGE = "#FCB825", "#F18D76"

THEME_FILE = os.path.expanduser("~/.config/gvc-os/theme")
_THEME_PROVIDER = None


def current_theme():
    try:
        with open(THEME_FILE, encoding="utf-8") as handle:
            return "light" if handle.read().strip() == "light" else "dark"
    except OSError:
        return "dark"


def _theme_css(theme):
    if theme == "light":
        bg, surface, elevated, line = "#f3f5f9", "#ffffff", "#eef2f8", "#dce3ee"
        text, muted, accent, accent_text = "#202735", "#697487", "#3978d2", "#ffffff"
        canvas, paper_text = "#ffffff", "#202735"
    else:
        bg, surface, elevated, line = "#171c27", "#202735", "#283142", "#384356"
        text, muted, accent, accent_text = "#f4f6fb", "#a7b0c0", "#5a8ed8", "#ffffff"
        canvas, paper_text = "#121722", "#f4f6fb"
    return f"""
* {{ font-family: "Inter", sans-serif; }}
window, .background {{ background-color: {bg}; color: {text}; }}
menubar, menubar > menuitem {{ background-color: {surface}; color: {text}; padding: 5px 8px; }}
menubar > menuitem:hover {{ background-color: {elevated}; color: {text}; }}
menu, .menu, .popup {{ background-color: {surface}; color: {text}; border: 1px solid {line}; border-radius: 12px; }}
menuitem {{ padding: 5px 8px; }}
menuitem:hover {{ background-color: {elevated}; color: {text}; }}
separator {{ background-color: {line}; min-height: 1px; min-width: 1px; }}
button {{ background-image: none; background-color: {elevated}; color: {text}; border: 1px solid {line};
  border-radius: 11px; padding: 6px 11px; box-shadow: none; text-shadow: none; min-height: 30px; }}
button:hover, button:focus {{ background-color: {surface}; border-color: {accent}; }}
button:active {{ background-color: {accent}; color: {accent_text}; }}
button:checked, button.gvc-primary {{ background-color: {accent}; color: {accent_text}; border-color: {accent}; }}
button.gvc-danger:hover {{ border-color: {ORANGE}; color: {ORANGE}; }}
entry, spinbutton, combobox button, combobox entry {{ background-image: none; background-color: {surface}; color: {text};
  border: 1px solid {line}; border-radius: 11px; box-shadow: none; min-height: 30px; padding: 4px 8px; }}
entry:focus, spinbutton:focus {{ border-color: {accent}; }}
spinbutton button {{ padding: 0 5px; }}
toolbar-box, .gvc-toolbar {{ background-color: {bg}; padding: 6px 8px; border-bottom: 1px solid {line}; }}
.gvc-status {{ background-color: {surface}; color: {muted}; padding: 6px 12px; border-top: 1px solid {line}; font-size: 9pt; }}
.gvc-status label {{ color: {muted}; }}
.gvc-title {{ color: {accent}; font-weight: bold; font-size: 15pt; }}
.gvc-muted {{ color: {muted}; }}
.gvc-card {{ background-color: {surface}; border: 1px solid {line}; border-radius: 14px; padding: 12px; }}
.gvc-docs-workspace {{ background-color: {bg}; }}
.gvc-paper-page {{ background-color: #ffffff; border: 1px solid #d8dee8; box-shadow: 0 8px 28px rgba(0,0,0,.20); }}
.gvc-paper-page-dark {{ background-color: {canvas}; border-color: {line}; }}
textview, textview text {{ background-color: {canvas}; color: {paper_text}; caret-color: {accent}; }}
textview.gvc-paper, textview.gvc-paper text {{ background-color: #ffffff; color: #202020; caret-color: #202020; }}
textview selection, textview text selection {{ background-color: {accent}; color: #ffffff; }}
button.link, button.flat {{ background-color: transparent; border-color: transparent; padding: 2px 4px; min-height: 0; }}
button.link:hover {{ background-color: transparent; border-color: transparent; }}
button.link label {{ color: {accent}; }}
scrolledwindow {{ border: none; }}
scrollbar {{ background-color: {bg}; }}
scrollbar slider {{ background-color: {line}; border-radius: 8px; min-width: 10px; min-height: 10px; }}
scrollbar slider:hover {{ background-color: {accent}; }}
list, row {{ background-color: {bg}; color: {text}; }}
row:selected {{ background-color: {elevated}; border-left: 3px solid {accent}; }}
tooltip, tooltip * {{ background-color: {surface}; color: {text}; }}
"""


def _apply_gtk_theme(theme):
    global _THEME_PROVIDER
    settings = Gtk.Settings.get_default()
    settings.set_property("gtk-application-prefer-dark-theme", theme == "dark")
    provider = Gtk.CssProvider()
    provider.load_from_data(_theme_css(theme).encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if _THEME_PROVIDER:
        Gtk.StyleContext.remove_provider_for_screen(screen, _THEME_PROVIDER)
    Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    _THEME_PROVIDER = provider


def set_theme(theme):
    if theme == "toggle":
        theme = "light" if current_theme() == "dark" else "dark"
    if theme not in ("dark", "light"):
        raise ValueError("O tema deve ser dark, light ou toggle.")
    try:
        subprocess.run(["gvc-theme", theme], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
    _apply_gtk_theme(theme)
    return theme


def app_root():
    """Pasta onde está o código do app."""
    return os.path.dirname(os.path.abspath(__file__))


def res_dirs():
    """Pastas onde procurar assets/work (repositório e payload do sistema)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return (os.path.join(app_root(), "assets", "work"),
            os.path.join(here, "..", "..", "assets", "work"),
            "/usr/share/gvc-work/payload/assets/work")



# --------------------------------------------------------------------------- tema
def init_app(prgname, icon_name, icon_file):
    """Define app-id (ícone/agrupamento na Waybar), ícone padrão e tema escuro."""
    GLib.set_prgname(prgname)
    GLib.set_application_name(prgname.upper().replace("-", " "))
    _apply_gtk_theme(current_theme())
    theme = Gtk.IconTheme.get_default()
    for d in res_dirs():
        if os.path.isdir(os.path.join(d, "hicolor")):
            theme.append_search_path(os.path.join(d, "hicolor"))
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
    b.set_can_focus(True)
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
    appearance = Gtk.MenuItem(label="Aparência")
    appearance_menu = Gtk.Menu()
    light = Gtk.RadioMenuItem.new_with_label(None, "Modo claro")
    dark = Gtk.RadioMenuItem.new_with_label_from_widget(light, "Modo escuro")
    light.set_active(current_theme() == "light")
    dark.set_active(current_theme() == "dark")
    light.connect("toggled", lambda item: set_theme("light") if item.get_active() else None)
    dark.connect("toggled", lambda item: set_theme("dark") if item.get_active() else None)
    appearance_menu.append(light)
    appearance_menu.append(dark)
    appearance.set_submenu(appearance_menu)
    bar.append(appearance)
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


def document_start(title, subtitle, new_label="Criar em branco", templates=(), open_only=False):
    """Tela inicial curta; retorna (ação, modelo) sem criar arquivo no perfil."""
    dialog = Gtk.Dialog(title=f"Início — {title}", flags=Gtk.DialogFlags.MODAL)
    dialog.set_default_size(700, 450)
    dialog.set_resizable(False)
    area = dialog.get_content_area()
    area.set_border_width(24)
    area.set_spacing(10)

    heading = Gtk.Label(label=title, xalign=0)
    heading.get_style_context().add_class("gvc-title")
    area.pack_start(heading, False, False, 0)
    summary = Gtk.Label(label=subtitle, xalign=0, yalign=0)
    summary.set_line_wrap(True)
    summary.get_style_context().add_class("gvc-muted")
    area.pack_start(summary, False, False, 0)

    cards = Gtk.Grid(column_spacing=12, row_spacing=12)
    area.pack_start(cards, True, True, 8)

    def add_card(label, detail, response_id, column, row):
        button = Gtk.Button()
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.set_size_request(260, 88)
        button.get_style_context().add_class("gvc-card")
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        name = Gtk.Label(label=label, xalign=0)
        name.set_line_wrap(True)
        name.get_style_context().add_class("gvc-title")
        help_text = Gtk.Label(label=detail, xalign=0)
        help_text.set_line_wrap(True)
        help_text.get_style_context().add_class("gvc-muted")
        body.pack_start(name, False, False, 0)
        body.pack_start(help_text, False, False, 0)
        button.add(body)
        button.connect("clicked", lambda *_: dialog.response(response_id))
        cards.attach(button, column, row, 1, 1)

    if open_only:
        add_card("Abrir arquivo", "Escolha um arquivo existente no computador.", 2, 0, 0)
    else:
        add_card(new_label, "Comece um arquivo sem criar modelos na pasta pessoal.", 1, 0, 0)
        add_card("Abrir arquivo existente", "Continue um arquivo salvo no computador.", 2, 1, 0)
        for index, template in enumerate(templates):
            add_card(template, "Usar este modelo como ponto de partida.", 100 + index,
                     index % 2, 1 + index // 2)

    result = dialog.run()
    dialog.destroy()
    if result == 1:
        return "new", None
    if result == 2:
        return "open", None
    if 100 <= result < 100 + len(templates):
        return "template", templates[result - 100]
    return None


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
