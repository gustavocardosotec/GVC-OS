#!/usr/bin/env python3
"""Centro visual de configurações do GVC OS, feito em GTK 3."""
import json
import os
import platform
import pwd
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402


HOME = Path.home()
CONFIG_DIR = HOME / ".config/gvc-os"
LABWC_ENV = HOME / ".config/labwc/environment"
PINNED_FILE = CONFIG_DIR / "pinned.list"
THEME_FILE = CONFIG_DIR / "theme"
WALLPAPER_FILE = CONFIG_DIR / "wallpaper"
REDUCE_MOTION_FILE = CONFIG_DIR / "reduce-motion"
REDUCE_TRANSPARENCY_FILE = CONFIG_DIR / "reduce-transparency"
LOCK_READY_FILE = CONFIG_DIR / "lock-ready"
AUTO_LOCK_FILE = CONFIG_DIR / "auto-lock-minutes"
APP_ID = "gvc-settings"
# A versão exibida vem sempre de apps/version.json via gvc_version.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gvc_version import get_version


DESKTOP_CONF = Path.home() / ".config" / "gvc-os" / "desktop.json"


def desktop_setting(key):
    defaults = {"show_home": False, "show_icons": True}
    try:
        return bool(json.loads(DESKTOP_CONF.read_text(encoding="utf-8")).get(key, defaults[key]))
    except (OSError, ValueError):
        return defaults[key]



PAGES = (
    ("home", "Início", "gvc-menu", "resumo página inicial recomendações"),
    ("system", "Sistema", "gvc-system-monitor", "sobre dispositivo hardware armazenamento energia"),
    ("display", "Telas", "video-display", "tela telas monitor monitores resolução hz taxa atualização orientação rotação vertical horizontal escala principal posição"),
    ("devices", "Dispositivos", "gvc-tools", "bluetooth áudio teclado driver firmware"),
    ("network", "Rede e Internet", "gvc-network", "wifi wi-fi conexão internet rede"),
    ("personalization", "Personalização", "gvc-settings", "tema claro escuro papel parede barra de tarefas"),
    ("apps", "Aplicativos", "gvc-app-store", "apps programas fixar barra de tarefas"),
    ("accounts", "Contas", "gvc-contatos", "usuário sessão conta"),
    ("time", "Hora e idioma", "gvc-relogio", "data hora fuso idioma"),
    ("accessibility", "Acessibilidade", "gvc-magnifier", "acessibilidade lupa magnifier"),
    ("security", "Privacidade e segurança", "gvc-security", "segurança firewall ufw"),
    ("power", "Energia e bateria", "battery", "energia bateria carregador suspensão economia"),
    ("updates", "Atualizações", "gvc-app-store", "atualização loja aplicativos"),
)

CORE_CATEGORIES = {
    "gvc-explorer": "Sistema",
    "gvc-files": "Utilitários",
    "gvc-work": "Produtividade",
    "gvc-docs": "Escritório",
    "gvc-sheets": "Escritório",
    "gvc-slides": "Escritório",
    "gvc-pdf": "Escritório",
    "gvc-notes": "Produtividade",
    "gvc-songs": "Multimídia",
    "gvc-settings": "Sistema",
    "gvc-comands": "Sistema",
    "gvc-menu": "Sistema",
}

PALETTES = {
    "dark": {
        "bg": "#080c12",
        "sidebar": "#05080d",
        "surface": "#111922",
        "surface2": "#17232d",
        "line": "#26343e",
        "text": "#f3f6fb",
        "muted": "#a8b5bf",
        "accent": "#4f9fb0",
        "accent_soft": "#17353d",
        "green": "#55d6a0",
        "red": "#f27883",
    },
    "light": {
        "bg": "#eaf1f4",
        "sidebar": "#f5f8fa",
        "surface": "#ffffff",
        "surface2": "#f8fafc",
        "line": "#dce2ea",
        "text": "#182230",
        "muted": "#637084",
        "accent": "#34727f",
        "accent_soft": "#d7e9ec",
        "green": "#16895a",
        "red": "#c83e4b",
    },
}

CSS = """
window.gvc-settings, .settings-root {
  background-color: {bg};
  color: {text};
  font-family: "Inter", sans-serif;
}
.settings-sidebar {
  background-color: {sidebar};
  border-right: 1px solid {line};
  padding: 18px 12px;
}
.settings-brand { font-size: 16pt; font-weight: 700; color: {text}; }
.settings-brand-sub { font-size: 9pt; color: {muted}; }
.settings-version { color: {muted}; font-size: 9pt; padding: 8px; }
.settings-page-title { font-size: 23pt; font-weight: 700; color: {text}; }
.settings-page-subtitle { font-size: 10pt; color: {muted}; }
.settings-card {
  background-color: {surface};
  border: 1px solid {line};
  border-radius: 18px;
  padding: 18px;
}
.settings-card-title { color: {text}; font-size: 12pt; font-weight: 700; }
.settings-card-subtitle, .settings-muted { color: {muted}; font-size: 9pt; }
.settings-row { border-bottom: 1px solid {line}; padding: 10px 2px; }
.settings-row:last-child { border-bottom: none; }
.settings-row-title { color: {text}; font-size: 10pt; font-weight: 600; }
.settings-row-subtitle { color: {muted}; font-size: 9pt; }
.settings-nav row { border-radius: 10px; margin: 2px 0; padding: 4px; transition: background-color 140ms ease; }
.settings-nav row:hover { background-color: {surface2}; }
.settings-nav row:selected { background-color: {accent_soft}; color: {text}; }
.settings-nav row:selected label { color: {text}; }
.settings-nav-icon { color: {muted}; }
button.settings-button {
  background-image: none;
  background-color: {surface2};
  color: {text};
  border: 1px solid {line};
  border-radius: 10px;
  padding: 8px 13px;
  box-shadow: none;
  transition: background-color 140ms ease, border-color 140ms ease;
}
button.settings-button:hover { background-color: {accent_soft}; border-color: {accent}; }
button.settings-button:focus, button.settings-primary:focus, entry:focus, searchentry:focus,
switch:focus, row:focus { outline-color: {accent}; outline-style: solid; outline-width: 2px; }
button.settings-primary {
  background-image: none;
  background-color: {accent};
  color: #ffffff;
  border: 1px solid {accent};
  border-radius: 10px;
  padding: 8px 13px;
  box-shadow: none;
}
button.settings-primary:hover { background-color: {accent_soft}; color: {text}; }
entry, searchentry {
  background-image: none;
  background-color: {surface};
  color: {text};
  border: 1px solid {line};
  border-radius: 12px;
  padding: 9px 12px;
  box-shadow: none;
}
entry:focus, searchentry:focus { border-color: {accent}; }
list, row, scrolledwindow, viewport { background-color: transparent; }
switch:checked { background-color: {accent}; }
scale trough { background-color: {line}; border-radius: 8px; min-height: 6px; }
scale highlight { background-color: {accent}; border-radius: 8px; }
scale slider { background-color: #ffffff; border: 1px solid {line}; min-width: 16px; min-height: 16px; }
progressbar trough { background-color: {line}; border-radius: 8px; min-height: 8px; }
progressbar progress { background-color: {accent}; border-radius: 8px; }
"""


def run_cmd(args, timeout=8):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def run_input_cmd(args, input_text, timeout=30):
    try:
        return subprocess.run(args, input=input_text, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def output(args, fallback="Indisponível", timeout=5):
    result = run_cmd(args, timeout)
    value = result.stdout.strip()
    return value if result.returncode == 0 and value else fallback


def safe_value(text, fallback="Indisponível"):
    value = str(text or "").strip()
    return value if value else fallback


def escaped_fields(line):
    fields = []
    part = []
    escaped = False
    for char in line:
        if escaped:
            part.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(part))
            part = []
        else:
            part.append(char)
    if escaped:
        part.append("\\")
    fields.append("".join(part))
    return fields


def current_theme():
    try:
        return "light" if THEME_FILE.read_text(encoding="utf-8").strip() == "light" else "dark"
    except OSError:
        return "dark"


def current_wifi():
    if not shutil.which("nmcli"):
        return False
    return output(["nmcli", "radio", "wifi"], "disabled", 3) == "enabled"


def current_network():
    if not shutil.which("nmcli"):
        return "NetworkManager indisponível"
    state = output(["nmcli", "-t", "-f", "STATE", "general"], "desconectada", 3)
    active = output(["nmcli", "-t", "-f", "NAME,DEVICE", "connection", "show", "--active"], "", 3)
    connection = ""
    for line in active.splitlines():
        fields = escaped_fields(line)
        if len(fields) > 1 and fields[1] != "lo":
            connection = f"{fields[0]} · {fields[1]}"
            break
    label = "Conectada" if "connected" in state.casefold() else state.capitalize()
    return f"{label} · {connection}" if connection else label


SOUND_CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "gvc-os", "sounds")


def system_sounds_enabled():
    try:
        with open(SOUND_CONF, encoding="utf-8") as fh:
            return fh.read().strip() != "off"
    except OSError:
        return True


def current_volume():
    result = run_cmd(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], 3)
    if result.returncode != 0:
        return 0.35, "Saída de áudio indisponível", False
    match = re.search(r"Volume:\s*([0-9.]+)", result.stdout)
    value = float(match.group(1)) if match else 0.35
    muted = "MUTED" in result.stdout.upper()
    name = output(["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"], "", 3)
    device = "Áudio ativo" if name else "Saída padrão"
    return max(0.0, min(value, 1.0)), device, muted


UFW_BIN = next((p for p in ("/usr/sbin/ufw", "/sbin/ufw") if os.path.exists(p)), shutil.which("ufw") or "")


FIREWALL_REASON = ""
def current_firewall():
    global FIREWALL_REASON
    if not UFW_BIN:
        FIREWALL_REASON = "O pacote UFW não está instalado."
        return None
    result = run_cmd(["sudo", "-n", UFW_BIN, "status"], 4)
    if getattr(result, "returncode", 0) != 0:
        detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "")).strip()
        FIREWALL_REASON = "Sem permissão para consultar o UFW." + (" " + detail if detail else "")
        return None
    FIREWALL_REASON = ""
    return bool(re.search(r"^Status:\s+active\s*$", result.stdout, re.IGNORECASE | re.MULTILINE))


class SettingsWindow:
    def __init__(self):
        self.theme = current_theme()
        self.css_provider = None
        self.nav_rows = {}
        self.page_rows = {}
        self.app_rows = []
        self.app_filter = ""
        self.updating_switch = False

        self.window = Gtk.Window(title="Configurações")
        self.window.set_default_size(1180, 760)
        self.window.set_size_request(900, 600)
        self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.set_icon_name("gvc-settings")
        self.window.get_style_context().add_class("gvc-settings")
        self.window.connect("destroy", Gtk.main_quit)
        self.load_css()

        shell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        shell.get_style_context().add_class("settings-root")
        self.window.add(shell)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sidebar.set_size_request(242, -1)
        sidebar.get_style_context().add_class("settings-sidebar")
        shell.pack_start(sidebar, False, False, 0)

        brand = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        brand.set_margin_start(8)
        brand.set_margin_bottom(6)
        title = Gtk.Label(label="Configurações", xalign=0)
        title.get_style_context().add_class("settings-brand")
        subtitle = Gtk.Label(label="GVC OS · sistema e dispositivos", xalign=0)
        subtitle.get_style_context().add_class("settings-brand-sub")
        brand.pack_start(title, False, False, 0)
        brand.pack_start(subtitle, False, False, 0)
        sidebar.pack_start(brand, False, False, 0)

        self.nav = Gtk.ListBox()
        self.nav.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.nav.get_style_context().add_class("settings-nav")
        self.nav.connect("row-selected", self.on_nav_selected)
        nav_scroll = Gtk.ScrolledWindow()
        nav_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        nav_scroll.add(self.nav)
        sidebar.pack_start(nav_scroll, True, True, 0)

        version = Gtk.Label(label=f"GVC OS {get_version()}", xalign=0)
        version.get_style_context().add_class("settings-version")
        sidebar.pack_end(version, False, False, 4)

        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        main.set_hexpand(True)
        shell.pack_start(main, True, True, 0)

        topbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        topbar.set_margin_start(30)
        topbar.set_margin_end(30)
        topbar.set_margin_top(18)
        topbar.set_margin_bottom(14)
        search_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Localizar uma configuração")
        self.search.set_size_request(280, -1)
        self.search.connect("search-changed", self.on_search_changed)
        self.search.connect("activate", self.on_search_activate)
        search_box.pack_end(self.search, False, False, 0)
        topbar.pack_end(search_box, False, False, 0)
        main.pack_start(topbar, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(180)
        self.stack.set_hexpand(True)
        self.stack.set_vexpand(True)
        main.pack_start(self.stack, True, True, 0)

        builders = {
            "home": self.page_home,
            "system": self.page_system,
            "display": self.page_display,
            "devices": self.page_devices,
            "network": self.page_network,
            "personalization": self.page_personalization,
            "apps": self.page_apps,
            "accounts": self.page_accounts,
            "time": self.page_time,
            "accessibility": self.page_accessibility,
            "security": self.page_security,
            "power": self.page_power,
            "updates": self.page_updates,
        }
        for page_id, label, icon, keywords in PAGES:
            row = self.make_nav_row(label, icon)
            row.page_id = page_id
            row.search_text = f"{label} {keywords}".casefold()
            self.nav.add(row)
            self.nav_rows[page_id] = row
            self.stack.add_named(builders[page_id](), page_id)

        self.nav.show_all()
        self.window.show_all()
        self.nav.select_row(self.nav_rows["home"])
        self.stack.set_visible_child_name("home")
        GLib.timeout_add_seconds(12, self.refresh_home)

    def load_css(self):
        screen = Gdk.Screen.get_default()
        if self.css_provider:
            Gtk.StyleContext.remove_provider_for_screen(screen, self.css_provider)
        self.css_provider = Gtk.CssProvider()
        css = CSS
        for key, value in PALETTES[self.theme].items():
            css = css.replace("{" + key + "}", value)
        self.css_provider.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            screen, self.css_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1
        )
        Gtk.Settings.get_default().set_property(
            "gtk-application-prefer-dark-theme", self.theme == "dark"
        )

    def make_nav_row(self, label, icon_name):
        row = Gtk.ListBoxRow()
        row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row_box.set_border_width(7)
        icon = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON)
        icon.get_style_context().add_class("settings-nav-icon")
        icon.set_pixel_size(18)
        text = Gtk.Label(label=label, xalign=0)
        row_box.pack_start(icon, False, False, 0)
        row_box.pack_start(text, True, True, 0)
        row.add(row_box)
        return row

    def on_nav_selected(self, _listbox, row):
        if not row:
            return
        self.stack.set_visible_child_name(row.page_id)

    def on_search_changed(self, entry):
        query = entry.get_text().strip().casefold()
        for page_id, row in self.nav_rows.items():
            row.set_visible(not query or query in row.search_text)
        if query:
            for page_id, _label, _icon, keywords in PAGES:
                haystack = self.nav_rows[page_id].search_text
                if query in haystack:
                    self.nav.select_row(self.nav_rows[page_id])
                    break
        self.app_filter = query
        if hasattr(self, "app_search"):
            self.app_search.set_text(query)

    def on_search_activate(self, entry):
        query = entry.get_text().strip().casefold()
        if not query:
            return
        for page_id, _label, _icon, _keywords in PAGES:
            if query in self.nav_rows[page_id].search_text:
                self.nav.select_row(self.nav_rows[page_id])
                return

    def navigate(self, page_id):
        row = self.nav_rows.get(page_id)
        if row:
            self.nav.select_row(row)

    def page(self, page_id, title, subtitle):
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        content.set_margin_start(30)
        content.set_margin_end(30)
        content.set_margin_bottom(28)
        heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        label = Gtk.Label(label=title, xalign=0)
        label.get_style_context().add_class("settings-page-title")
        desc = Gtk.Label(label=subtitle, xalign=0)
        desc.get_style_context().add_class("settings-page-subtitle")
        heading.pack_start(label, False, False, 0)
        heading.pack_start(desc, False, False, 0)
        content.pack_start(heading, False, False, 3)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(content)
        return scroll, content

    def card(self, title, subtitle=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.get_style_context().add_class("settings-card")
        if title:
            heading = Gtk.Label(label=title, xalign=0)
            heading.get_style_context().add_class("settings-card-title")
            box.pack_start(heading, False, False, 0)
        if subtitle:
            desc = Gtk.Label(label=subtitle, xalign=0)
            desc.set_line_wrap(True)
            desc.get_style_context().add_class("settings-card-subtitle")
            box.pack_start(desc, False, False, 0)
        return box

    def row(self, title, description="", control=None):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        box.get_style_context().add_class("settings-row")
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        name = Gtk.Label(label=title, xalign=0)
        name.get_style_context().add_class("settings-row-title")
        labels.pack_start(name, False, False, 0)
        if description:
            detail = Gtk.Label(label=description, xalign=0)
            detail.set_line_wrap(True)
            detail.get_style_context().add_class("settings-row-subtitle")
            labels.pack_start(detail, False, False, 0)
        box.pack_start(labels, True, True, 0)
        if control is not None:
            box.pack_end(control, False, False, 0)
        return box

    def button(self, label, callback, primary=False):
        control = Gtk.Button(label=label)
        control.get_style_context().add_class(
            "settings-primary" if primary else "settings-button"
        )
        control.connect("clicked", callback)
        return control

    def set_switch_active(self, switch, active):
        self.updating_switch = True
        try:
            switch.set_active(active)
        finally:
            self.updating_switch = False

    def message(self, title, detail, error=False):
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            message_type=Gtk.MessageType.ERROR if error else Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=title,
        )
        dialog.format_secondary_text(detail)
        dialog.run()
        dialog.destroy()

    def page_home(self):
        scroll, content = self.page(
            "home", "Início", "Veja o estado do seu dispositivo e acesse os ajustes mais usados."
        )
        hero = self.card(
            "Tudo em ordem no GVC OS",
            f"{self.os_name()} {get_version()} · baseado em {self.base_name()} · {platform.machine()}",
        )
        host = output(["hostnamectl", "--static"], output(["hostname"], "Computador", 2), 2)
        hero.pack_start(
            self.row("Este dispositivo", f"{host} · sessão de {pwd.getpwuid(os.getuid()).pw_name}"),
            False, False, 0
        )
        content.pack_start(hero, False, False, 0)

        quick = Gtk.Grid()
        quick.set_column_spacing(14)
        quick.set_row_spacing(14)
        self.home_wifi_value = Gtk.Label(label=current_network(), xalign=0)
        self.home_theme_value = Gtk.Label(label="Modo escuro" if current_theme() == "dark" else "Modo claro", xalign=0)
        volume, device, muted = current_volume()
        self.home_audio_value = Gtk.Label(
            label=f"{'Mudo' if muted else f'{int(volume * 100)}%'} · {device}", xalign=0
        )
        self.home_security_value = Gtk.Label(
            label=self.firewall_summary(), xalign=0
        )
        for widget in (
            self.home_wifi_value,
            self.home_theme_value,
            self.home_audio_value,
            self.home_security_value,
        ):
            widget.get_style_context().add_class("settings-card-subtitle")

        self.home_wifi_switch = Gtk.Switch()
        self.home_wifi_switch.set_active(current_wifi())
        self.home_wifi_switch.connect("state-set", self.on_wifi_state)
        self.home_firewall_switch = Gtk.Switch()
        firewall = current_firewall()
        self.home_firewall_switch.set_active(bool(firewall))
        self.home_firewall_switch.set_sensitive(firewall is not None)
        self.home_firewall_switch.connect("state-set", self.on_firewall_state)
        self.home_volume_slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.home_volume_slider.set_draw_value(True)
        self.home_volume_slider.set_value(volume * 100)
        self.home_volume_slider.connect("value-changed", self.on_volume_changed)
        theme_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        theme_buttons.pack_start(self.button("Escuro", lambda *_: self.set_theme("dark")), False, False, 0)
        theme_buttons.pack_start(self.button("Claro", lambda *_: self.set_theme("light")), False, False, 0)

        quick_specs = (
            ("Rede e Internet", self.home_wifi_value, "gvc-network",
             self.row("Wi-Fi", "Ligar ou desligar o rádio.", self.home_wifi_switch)),
            ("Personalização", self.home_theme_value, "gvc-settings", theme_buttons),
            ("Áudio", self.home_audio_value, "audio-volume-high", self.home_volume_slider),
            ("Segurança", self.home_security_value, "gvc-security",
             self.row("Firewall", "Ative para bloquear conexões de entrada.", self.home_firewall_switch)),
        )
        for index, (title, value, icon_name, control) in enumerate(quick_specs):
            tile = self.card(None)
            line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            icon = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.DIALOG)
            icon.set_pixel_size(22)
            line.pack_start(icon, False, False, 0)
            name = Gtk.Label(label=title, xalign=0)
            name.get_style_context().add_class("settings-row-title")
            line.pack_start(name, True, True, 0)
            tile.pack_start(line, False, False, 0)
            tile.pack_start(value, False, False, 0)
            tile.pack_start(control, False, False, 0)
            quick.attach(tile, index % 2, index // 2, 1, 1)
        content.pack_start(quick, False, False, 0)

        recommended = self.card(
            "Ajustes recomendados",
            "Acesse rapidamente as áreas que você mais usa.",
        )
        for label, detail, page_id, icon_name in (
            ("Configurar uma conexão", "Wi-Fi, rede cabeada e conexões salvas.", "network", "network-wireless"),
            ("Personalizar o ambiente", "Tema, papel de parede e aplicativos fixados.", "personalization", "preferences-desktop-wallpaper"),
            ("Ver informações do sistema", "Hardware, armazenamento e versão do GVC OS.", "system", "computer"),
        ):
            action = self.button("Abrir", lambda _button, target=page_id: self.navigate(target))
            row = self.row(label, detail, action)
            recommended.pack_start(row, False, False, 0)
        content.pack_start(recommended, False, False, 0)
        return scroll

    def os_name(self):
        return "GVC OS"

    def base_name(self):
        codename = "Trixie"
        try:
            for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
                if line.startswith("VERSION_CODENAME="):
                    codename = line.partition("=")[2].strip('"').title()
                    break
        except OSError:
            pass
        return f"Debian {codename}"

    def page_system(self):
        scroll, content = self.page("system", "Sistema", "Identificação do dispositivo e recursos disponíveis.")
        info = self.card("Sobre o GVC OS")
        info.pack_start(self.row("Sistema", self.os_name()), False, False, 0)
        info.pack_start(self.row("Base do sistema", self.base_name()), False, False, 0)
        info.pack_start(self.row("Kernel", platform.release()), False, False, 0)
        info.pack_start(self.row("Arquitetura", platform.machine()), False, False, 0)
        info.pack_start(self.row("Processadores", f"{os.cpu_count() or 1} núcleos lógicos"), False, False, 0)
        content.pack_start(info, False, False, 0)

        usage = shutil.disk_usage("/")
        disk_used = usage.used / (1024 ** 3)
        disk_total = usage.total / (1024 ** 3)
        storage = self.card("Armazenamento")
        storage.pack_start(
            self.row("Sistema de arquivos", f"{disk_used:.1f} GB usados de {disk_total:.1f} GB"),
            False, False, 0
        )
        bar = Gtk.ProgressBar()
        bar.set_fraction(usage.used / max(1, usage.total))
        storage.pack_start(bar, False, False, 0)
        memory = self.memory_summary()
        storage.pack_start(self.row("Memória", memory), False, False, 0)
        content.pack_start(storage, False, False, 0)

        hardware = self.card("Componentes do computador", "Resumo do hardware detectado, sem despejo técnico.")
        hw_grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        hardware.pack_start(hw_grid, False, False, 4)
        self.hardware_labels = {}
        for idx, (key, title, icon) in enumerate((("cpu", "Processador", "processor"), ("ram", "Memória RAM", "computer"),
                                                  ("gpu", "Placa de vídeo", "video-display"), ("disk", "Armazenamento", "drive-harddisk"),
                                                  ("board", "Placa-mãe", "computer"))):
            tile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            tile.set_border_width(12)
            tile.get_style_context().add_class("settings-card")
            image = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG)
            image.set_pixel_size(30)
            tile.pack_start(image, False, False, 0)
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            title_label = Gtk.Label(label=title, xalign=0)
            title_label.get_style_context().add_class("settings-row-title")
            value_label = Gtk.Label(label="Detectando…", xalign=0)
            value_label.set_line_wrap(True)
            labels.pack_start(title_label, False, False, 0)
            labels.pack_start(value_label, False, False, 0)
            tile.pack_start(labels, True, True, 0)
            hw_grid.attach(tile, idx % 2, idx // 2, 1, 1)
            self.hardware_labels[key] = value_label
        expander = Gtk.Expander(label="Ver detalhes técnicos")
        details = Gtk.TextView()
        details.set_editable(False); details.set_cursor_visible(False)
        details.set_wrap_mode(Gtk.WrapMode.WORD_CHAR); details.set_monospace(True)
        details.set_size_request(-1, 240)
        details_scroll = Gtk.ScrolledWindow(); details_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        details_scroll.set_size_request(-1, 240); details_scroll.add(details)
        expander.add(details_scroll); hardware.pack_start(expander, False, False, 4)
        content.pack_start(hardware, False, False, 0)
        def load_hw():
            summary = self.hardware_summary()
            raw = self.hardware_details()
            def apply():
                for key, value in summary.items():
                    self.hardware_labels[key].set_text(value)
                details.get_buffer().set_text(raw)
                return False
            GLib.idle_add(apply)
        threading.Thread(target=load_hw, daemon=True).start()

        power = self.card("Energia e sessão", "Desligue ou reinicie o dispositivo com segurança.")
        power.pack_start(
            self.row("Controles de energia", "Desligar, reiniciar, suspender ou encerrar sessão.",
                     self.button("Abrir", lambda *_: self.launch_command("gvc-power"))),
            False, False, 0
        )
        content.pack_start(power, False, False, 0)
        return scroll

    @staticmethod
    def hardware_summary():
        result = {"cpu":"Informação indisponível", "ram":"Informação indisponível", "gpu":"Não detectada", "disk":"Informação indisponível", "board":"Não identificada"}
        try:
            cpu = run_cmd(["lscpu"], 5).stdout
            vals = {}
            for line in cpu.splitlines():
                if ":" in line:
                    k,v=line.split(":",1); vals[k.strip()]=v.strip()
            model = vals.get("Model name", vals.get("Nome do modelo", "Processador detectado"))
            logical = vals.get("CPU(s)", "?")
            try: cores = int(vals.get("Core(s) per socket", "0")) * int(vals.get("Socket(s)", "1"))
            except ValueError: cores = 0
            mhz = vals.get("CPU max MHz", "")
            freq = (f" · até {float(mhz)/1000:.2f} GHz" if mhz.replace('.','',1).isdigit() else "")
            cache_total = 0.0
            for key in ("L1d cache", "L1i cache", "L2 cache", "L3 cache"):
                raw = vals.get(key, "")
                match = re.match(r"([0-9.]+)\s*(B|KiB|MiB|GiB)", raw, re.I)
                if match:
                    amount=float(match.group(1)); unit=match.group(2).lower()
                    cache_total += amount * {"b":1,"kib":1024,"mib":1024**2,"gib":1024**3}[unit]
            cache_text = (f" · cache {cache_total/1024/1024:.1f} MB" if cache_total else "")
            core_text = f"{cores} núcleos" if cores else f"{logical} lógicos"
            result["cpu"] = f"{model} · {core_text} · {logical} threads{freq}{cache_text}"
        except Exception: pass
        try:
            ram = SettingsWindow.memory_summary()
            dmi = run_cmd(["sudo", "-n", "/usr/sbin/dmidecode", "-t", "memory"], 8)
            if dmi.returncode == 0:
                types = sorted(set(re.findall(r"^\s*Type:\s+([^\r\n]+)", dmi.stdout, re.M)))
                speeds = sorted(set(re.findall(r"^\s*Configured Memory Speed:\s+([^\r\n]+)", dmi.stdout, re.M)))
                if not speeds: speeds = sorted(set(re.findall(r"^\s*Speed:\s+([^\r\n]+)", dmi.stdout, re.M)))
                if types and types != ["Unknown"]: ram += " · " + "/".join(types[:2])
                if speeds: ram += " · " + "/".join(speeds[:2])
                else: ram += " · velocidade indisponível"
            else: ram += " · tipo/velocidade indisponíveis"
            result["ram"] = ram
        except Exception: pass
        try:
            import shlex
            gpu_out = run_cmd(["lspci", "-mm"], 5).stdout
            gpu_names=[]
            for line in gpu_out.splitlines():
                fields=shlex.split(line)
                if len(fields)>=4 and any(k in fields[1].lower() for k in ("vga","3d","display")):
                    gpu_names.append(" ".join(fields[2:4]))
            if gpu_names: result["gpu"] = " · ".join(gpu_names[:2])
            if shutil.which("nvidia-smi"):
                mem=run_cmd(["nvidia-smi","--query-gpu=memory.total","--format=csv,noheader"],4).stdout.strip()
                if mem: result["gpu"] += " · VRAM " + mem.splitlines()[0]
        except Exception: pass
        try:
            disk = run_cmd(["lsblk","-dn","-o","MODEL,SIZE,TYPE,ROTA"],5).stdout
            rows=[]
            for line in disk.splitlines():
                parts=line.split()
                if len(parts)>=4 and parts[-2]=="disk":
                    media="HD" if parts[-1]=="1" else "SSD"
                    rows.append(f"{' '.join(parts[:-2])} · {media}")
            if rows: result["disk"] = " · ".join(rows[:3])
        except Exception: pass
        try:
            vendor = Path("/sys/class/dmi/id/sys_vendor").read_text(encoding="utf-8").strip()
            product = Path("/sys/class/dmi/id/product_name").read_text(encoding="utf-8").strip()
            if not product: product = Path("/sys/class/dmi/id/board_name").read_text(encoding="utf-8").strip()
            if product: result["board"] = f"{vendor} {product}".strip()
        except OSError: pass
        return result

    @staticmethod
    def memory_summary():
        try:
            values = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                key, _, rest = line.partition(":")
                if key in {"MemTotal", "MemAvailable"}:
                    values[key] = int(rest.strip().split()[0]) / (1024 ** 2)
            total = values["MemTotal"]
            used = total - values["MemAvailable"]
            return f"{used:.1f} GB em uso de {total:.1f} GB"
        except (OSError, KeyError, ValueError):
            return "Dados de memória indisponíveis"

    @staticmethod
    def hardware_details():
        sections = []
        for title, command in (
            ("Processador", ["lscpu"]),
            ("Memória física (DMI)", ["sudo", "-n", "/usr/sbin/dmidecode", "-t", "memory"]),
            ("Placa-mãe, BIOS e fabricante", ["sh", "-c", "for f in sys_vendor product_name board_name bios_vendor bios_version; do p=/sys/class/dmi/id/$f; [ ! -r $p ] || printf '%s: %s\\n' \"$f\" \"$(cat \"$p\")\"; done"]),
            ("Vídeo, chipset, som e controladores PCI", ["lspci", "-nnk"]),
            ("Discos e partições", ["lsblk", "-o", "NAME,MODEL,SIZE,TYPE,FSTYPE,MOUNTPOINTS"]),
            ("USB", ["lsusb"]),
            ("Interfaces e endereços de rede", ["ip", "-brief", "address"]),
            ("Áudio detectado", ["wpctl", "status"]),
        ):
            result = run_cmd(command, 8)
            if result.returncode == 0 and result.stdout.strip():
                sections.append(f"{title}\n{result.stdout.strip()}")
        return "\n\n".join(sections) if sections else "Os detalhes do hardware não estão disponíveis nesta sessão."

    def apply_display_preset(self, command):
        result = run_cmd(command, 20)
        if result.returncode != 0:
            self.message("Não foi possível alterar o modo de exibição", result.stderr.strip() or result.stdout.strip(), True)
            return
        self.message("Modo de exibição atualizado", result.stderr.strip() or result.stdout.strip() or "A configuração foi aplicada.")
        if hasattr(self, "display_mode_label"): self.display_mode_label.set_text(self.display_mode_summary())
        self.dp_refresh()

    def display_mode_summary(self):
        try:
            data=json.loads((Path.home()/".config/gvc-os/displays.json").read_text(encoding="utf-8"))
            mode=data.get("mode", "extend")
            outputs=data.get("outputs", {})
            count=sum(1 for value in outputs.values() if value.get("enabled"))
            if mode=="mirror": return f"Duplicado: {count} telas"
            if mode=="only": return f"Somente uma tela · {data.get('primary','')}"
            return f"Estendido: {count} telas"
        except Exception:
            return "Modo atual: configuração do compositor"

    def read_displays(self):
        if not shutil.which("wlr-randr"):
            return []
        result = run_cmd(["wlr-randr"], 4)
        if result.returncode != 0:
            return []
        displays = []
        current = None
        for line in result.stdout.splitlines():
            if line and not line[0].isspace() and not line.startswith("Output"):
                name = line.split()[0]
                current = {"name": name, "modes": [], "current": "", "scale": "1", "transform": "normal"}
                displays.append(current)
            elif current:
                details = line.strip().split()
                if len(details) == 2 and details[0] == "Scale:" and details[1] in {"1", "1.0", "1.25", "1.5", "1.75", "2", "2.0"}:
                    current["scale"] = str(float(details[1])).rstrip("0").rstrip(".")
                if len(details) == 2 and details[0] == "Transform:":
                    current["transform"] = details[1]
                match = re.search(r"(\d+x\d+) px,\s*([\d.]+) Hz(.*)", line)
                if match:
                    mode, hz, flags = match.groups()
                    value = f"{mode}@{hz}Hz"
                    label = f"{mode.replace('x', ' × ')} · {float(hz):g} Hz"
                    current["modes"].append((value, label))
                    if "current" in flags:
                        current["current"] = value
        return displays

    def page_devices(self):
        scroll, content = self.page("devices", "Dispositivos", "Teclado, Bluetooth, impressoras e áudio.")
        hardware = self.card(
            "Hardware e drivers",
            "Drivers do kernel e firmware cobrem uma ampla faixa de PCs. Drivers dedicados dependem do fabricante e do modelo.",
        )
        hardware.pack_start(
            self.row("Informações completas", "Veja o processador, placas, memória, discos, rede e dispositivos USB em Sobre.",
                     self.button("Abrir Sobre", lambda *_: self.navigate("system"))),
            False, False, 0,
        )
        driver_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        driver_actions.pack_start(
            self.button("Atualizar firmware e microcódigo", self.install_firmware, primary=True),
            False, False, 0,
        )
        driver_actions.pack_start(
            self.button("Detectar driver NVIDIA", self.detect_nvidia),
            False, False, 0,
        )
        hardware.pack_start(driver_actions, False, False, 4)
        content.pack_start(hardware, False, False, 0)

        keyboard = self.card(
            "Teclado",
            "Português do Brasil é o padrão. A opção EUA aplica-se após encerrar e iniciar a sessão.",
        )
        self.keyboard_selector = Gtk.ComboBoxText()
        self.keyboard_selector.append("br", "Português do Brasil (ABNT2)")
        self.keyboard_selector.append("us", "EUA (US)")
        self.keyboard_selector.set_active_id(self.keyboard_layout())
        keyboard.pack_start(
            self.row("Layout", "Escolha o formato físico do teclado.", self.keyboard_selector),
            False, False, 0,
        )
        keyboard.pack_start(
            self.button("Salvar teclado", self.save_keyboard_layout),
            False, False, 0,
        )
        content.pack_start(keyboard, False, False, 0)

        screens = self.card("Telas e monitores", "Posição, tela principal, resolução, Hz, escala e rotação de cada monitor.")
        screens.pack_start(
            self.row("Configurar telas", "Arraste os monitores para a posição real, como no Windows.",
                     self.button("Abrir Telas", lambda *_: self.navigate("display"), primary=True)),
            False, False, 0,
        )
        content.pack_start(screens, False, False, 0)

        bluetooth = self.card("Bluetooth", "Ative o rádio para procurar e emparelhar dispositivos.")
        state = self.bluetooth_state()
        self.bluetooth_switch = Gtk.Switch()
        self.bluetooth_switch.set_active(state)
        self.bluetooth_switch.connect("state-set", self.on_bluetooth_state)
        bluetooth.pack_start(self.row("Bluetooth", "O estado é detectado pelo serviço BlueZ.", self.bluetooth_switch), False, False, 0)
        self.bluetooth_status = Gtk.Label(label="Ligado" if state else "Desligado ou sem adaptador", xalign=0)
        self.bluetooth_status.get_style_context().add_class("settings-card-subtitle")
        bluetooth.pack_start(self.bluetooth_status, False, False, 0)
        self.bluetooth_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        bluetooth.pack_start(self.bluetooth_list, False, False, 4)
        bluetooth.pack_start(
            self.button("Procurar e emparelhar dispositivos", self.scan_bluetooth, primary=True),
            False, False, 0,
        )
        self.refresh_bluetooth_devices()
        content.pack_start(bluetooth, False, False, 0)

        printer = self.card("Impressoras", "Veja as impressoras instaladas ou abra o assistente de impressoras.")
        printer_status = output(["lpstat", "-p", "-d"], "Nenhuma impressora configurada ou serviço de impressão indisponível.", 4)
        printer.pack_start(self.row("Estado", printer_status), False, False, 0)
        printer.pack_start(
            self.button("Gerenciar impressoras", lambda *_: self.launch_command("system-config-printer"), primary=True),
            False, False, 0,
        )
        content.pack_start(printer, False, False, 0)

        audio = self.card("Áudio")
        self.audio_slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.audio_slider.set_draw_value(True)
        self.audio_slider.set_value(current_volume()[0] * 100)
        self.audio_slider.connect("value-changed", self.on_volume_changed)
        mute = self.button("Alternar mudo", self.toggle_mute)
        audio.pack_start(self.row("Volume de saída", "O controle usa o dispositivo de áudio padrão do sistema.", self.audio_slider), False, False, 0)
        audio.pack_start(mute, False, False, 0)
        sounds_switch = Gtk.Switch()
        sounds_switch.set_active(system_sounds_enabled())
        sounds_switch.set_valign(Gtk.Align.CENTER)
        sounds_switch.set_halign(Gtk.Align.END)
        sounds_switch.connect("notify::active", self.on_system_sounds_toggled)
        audio.pack_start(self.row("Sons do sistema", "Login, notificações, lixeira, USB, carregador e bateria fraca.", sounds_switch), False, False, 0)
        audio.pack_start(self.button("Ouvir o som de notificação", lambda *_: run_cmd(["gvc-sound", "message-new-instant"], 2)), False, False, 0)
        audio.pack_start(
            self.button("Gerenciar microfone e dispositivos de áudio", lambda *_: self.launch_command("pavucontrol")),
            False, False, 0,
        )
        content.pack_start(audio, False, False, 0)
        return scroll

    @staticmethod
    def hardware_report():
        sections = []
        for title, command in (
            ("Processador", ["lscpu"]),
            ("Placas PCI", ["lspci", "-nnk"]),
            ("Dispositivos USB", ["lsusb"]),
        ):
            result = run_cmd(command, 8)
            if result.returncode == 0 and result.stdout.strip():
                sections.append(f"{title}\n{result.stdout.strip()}")
        return "\n\n".join(sections) if sections else "Não foi possível ler os dispositivos conectados."

    def install_firmware(self, *_):
        if not shutil.which("pkexec"):
            self.message("Autorização indisponível", "O diálogo de autorização do sistema não foi encontrado.", True)
            return
        self.run_admin_packages(
            ["firmware-linux-nonfree", "firmware-iwlwifi", "firmware-realtek",
             "firmware-atheros", "firmware-brcm80211", "firmware-mediatek",
             "firmware-intel-graphics", "firmware-amd-graphics", "firmware-nvidia-graphics",
             "firmware-sof-signed", "amd64-microcode", "intel-microcode"],
            "Atualizando o firmware disponível para este computador.",
        )

    def detect_nvidia(self, *_):
        result = run_cmd(["nvidia-detect"], 12)
        detail = result.stdout.strip() or result.stderr.strip()
        if result.returncode == 0 and detail:
            dialog = Gtk.MessageDialog(
                transient_for=self.window, modal=True, message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.OK_CANCEL, text="Driver NVIDIA recomendado",
            )
            dialog.format_secondary_text(detail + "\n\nInstalar o pacote recomendado agora?")
            accepted = dialog.run() == Gtk.ResponseType.OK
            dialog.destroy()
            if accepted:
                self.run_admin_packages(["nvidia-driver"], "Instalando o driver recomendado pela Debian.")
        else:
            self.message("Nenhum driver NVIDIA recomendado", detail or "O detector não encontrou uma GPU compatível.")

    @staticmethod
    def keyboard_layout():
        try:
            for line in LABWC_ENV.read_text(encoding="utf-8").splitlines():
                if line.startswith("XKB_DEFAULT_LAYOUT="):
                    layout = line.partition("=")[2].strip().strip('"')
                    return layout if layout in {"br", "us"} else "br"
        except OSError:
            pass
        return "br"

    def save_keyboard_layout(self, *_):
        layout = self.keyboard_selector.get_active_id()
        if layout not in {"br", "us"}:
            return
        LABWC_ENV.parent.mkdir(parents=True, exist_ok=True)
        try:
            lines = LABWC_ENV.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        key = "XKB_DEFAULT_LAYOUT="
        replacement = f"{key}{layout}"
        if any(line.startswith(key) for line in lines):
            lines = [replacement if line.startswith(key) else line for line in lines]
        else:
            lines.append(replacement)
        LABWC_ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.message("Teclado salvo", "O novo layout será aplicado quando você iniciar uma nova sessão.")

    def run_admin_packages(self, packages, message):
        self.message("Instalação de driver", message)
        command = ["pkexec", "sh", "-c", "apt-get update && apt-get install -y -- " + " ".join(packages)]
        def worker():
            result = run_cmd(command, 1800)
            detail = result.stderr.strip() or result.stdout.strip() or message
            GLib.idle_add(
                self.message,
                "Instalação concluída" if result.returncode == 0 else "Não foi possível instalar o driver",
                detail,
                result.returncode != 0,
            )
        threading.Thread(target=worker, daemon=True).start()

    def apply_display_mode(self, output_name, mode):
        if not output_name or not mode or mode == "none":
            return
        result = run_cmd(["wlr-randr", "--output", output_name, "--mode", mode], 8)
        self.message("Tela atualizada" if result.returncode == 0 else "Não foi possível alterar a tela",
                     result.stderr.strip() or mode, result.returncode != 0)

    def apply_display_scale(self, output_name, scale):
        if not output_name or scale not in {"1", "1.25", "1.5", "1.75", "2"}:
            return
        result = run_cmd(["wlr-randr", "--output", output_name, "--scale", scale], 8)
        self.message("Escala atualizada" if result.returncode == 0 else "Não foi possível alterar a escala",
                     result.stderr.strip() or scale, result.returncode != 0)

    def apply_display_transform(self, output_name, transform):
        if not output_name or transform not in {"normal", "90", "180", "270"}:
            return
        result = run_cmd(["wlr-randr", "--output", output_name, "--transform", transform], 8)
        self.message("Orientação atualizada" if result.returncode == 0 else "Não foi possível girar a tela",
                     result.stderr.strip() or transform, result.returncode != 0)

    # ------------------------------------------------------------------ Telas (vários monitores)
    DP_SCALES = (("1", "100%"), ("1.25", "125%"), ("1.5", "150%"), ("1.75", "175%"), ("2", "200%"))
    DP_ORIENTATIONS = (
        ("normal", "Horizontal"),
        ("90", "Vertical (girada 90°)"),
        ("180", "Horizontal invertido (180°)"),
        ("270", "Vertical invertido (270°)"),
    )

    def dp_read(self):
        """Lê as telas ao vivo e prepara o estado editável (nada fixo: tudo vem do hardware atual)."""
        result = run_cmd(["gvc-display", "list"], 10)
        data = {}
        if result.returncode == 0:
            try:
                data = json.loads(result.stdout)
            except ValueError:
                data = {}
        self.dp_outputs = data.get("outputs", [])
        self.dp_primary = data.get("primary") or (self.dp_outputs[0]["name"] if self.dp_outputs else "")
        self.dp_layout = {}
        for out in self.dp_outputs:
            self.dp_layout[out["name"]] = {
                "enabled": bool(out["enabled"]), "mode": out["mode"], "x": int(out["x"]), "y": int(out["y"]),
                "transform": out["transform"], "scale": float(out["scale"]), "vrr": out["vrr"],
            }
        self.dp_original = json.loads(json.dumps(self.dp_layout))
        self.dp_original_primary = self.dp_primary
        if self.dp_outputs and getattr(self, "dp_selected", None) not in self.dp_layout:
            self.dp_selected = self.dp_primary or self.dp_outputs[0]["name"]

    def dp_number(self, name):
        for out in self.dp_outputs:
            if out["name"] == name:
                return out["number"]
        return 0

    def dp_output(self, name):
        for out in self.dp_outputs:
            if out["name"] == name:
                return out
        return None

    def dp_size(self, name):
        """Tamanho lógico da tela no layout (modo + rotação + escala)."""
        cfg = self.dp_layout[name]
        match = re.match(r"(\d+)x(\d+)@", cfg.get("mode") or "")
        w, h = (int(match.group(1)), int(match.group(2))) if match else (1920, 1080)
        if cfg["transform"] in ("90", "270"):
            w, h = h, w
        scale = cfg["scale"] or 1.0
        return max(1, int(round(w / scale))), max(1, int(round(h / scale)))

    def dp_rect(self, name):
        cfg = self.dp_layout[name]
        w, h = self.dp_size(name)
        return cfg["x"], cfg["y"], w, h

    def page_display(self):
        scroll, content = self.page(
            "display", "Telas",
            "Arraste cada tela para a posição real dos seus monitores, escolha a principal e ajuste cada uma.",
        )
        self.dp_selected = None
        self.dp_drag = None
        self.dp_view = (1.0, 0.0, 0.0, 0.0, 0.0)
        self.dp_read()
        connected = [o for o in self.read_displays()]
        if len(connected) >= 2:
            mode_card = self.card("Modo de exibição", "Estenda a área de trabalho, duplique a imagem ou use apenas uma tela.")
            modes = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            for label, command in (("Estender", ["gvc-display", "mode", "extend"]),
                                   ("Duplicar", ["gvc-display", "mode", "mirror"]),
                                   ("Somente tela 1", ["gvc-display", "mode", "only", connected[0]["name"]]),
                                   ("Somente tela 2", ["gvc-display", "mode", "only", connected[1]["name"]])):
                modes.pack_start(self.button(label, lambda *_a, c=command: self.apply_display_preset(c)), False, False, 0)
            mode_card.pack_start(modes, False, False, 0)
            self.display_mode_label = Gtk.Label(label=self.display_mode_summary(), xalign=0)
            self.display_mode_label.get_style_context().add_class("muted")
            mode_card.pack_start(self.display_mode_label, False, False, 4)
            content.pack_start(mode_card, False, False, 0)

        layout_card = self.card(
            "Organizar telas",
            "Clique em uma tela para selecioná-la. Arraste para encaixar ao lado de outra, como no Windows.",
        )
        self.dp_area = Gtk.DrawingArea()
        self.dp_area.set_size_request(-1, 300)
        self.dp_area.set_hexpand(True)
        self.dp_area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK
        )
        self.dp_area.connect("draw", self.dp_draw)
        self.dp_area.connect("button-press-event", self.dp_press)
        self.dp_area.connect("motion-notify-event", self.dp_motion)
        self.dp_area.connect("button-release-event", self.dp_release)
        layout_card.pack_start(self.dp_area, False, False, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        actions.pack_start(self.button("Identificar", lambda *_: self.dp_identify()), False, False, 0)
        actions.pack_start(self.button("Atualizar lista", lambda *_: self.dp_refresh()), False, False, 0)
        actions.pack_end(self.button("Aplicar", lambda *_: self.dp_apply(), primary=True), False, False, 0)
        actions.pack_end(self.button("Descartar alterações", lambda *_: self.dp_refresh()), False, False, 0)
        layout_card.pack_start(actions, False, False, 4)
        content.pack_start(layout_card, False, False, 0)

        self.dp_props = self.card("", None)
        content.pack_start(self.dp_props, False, False, 0)
        self.dp_build_props()
        return scroll

    # --- desenho / arrasto -------------------------------------------------
    def dp_compute_view(self, width, height):
        names = [n for n in self.dp_layout]
        if not names:
            return 1.0, 0.0, 0.0, 0.0, 0.0
        rects = [self.dp_rect(n) for n in names]
        min_x = min(r[0] for r in rects)
        min_y = min(r[1] for r in rects)
        max_x = max(r[0] + r[2] for r in rects)
        max_y = max(r[1] + r[3] for r in rects)
        pad_x, pad_y = max(1, (max_x - min_x)) * 0.35, max(1, (max_y - min_y)) * 0.35
        min_x, min_y, max_x, max_y = min_x - pad_x, min_y - pad_y, max_x + pad_x, max_y + pad_y
        scale = min(width / max(1.0, max_x - min_x), height / max(1.0, max_y - min_y))
        off_x = (width - (max_x - min_x) * scale) / 2 - min_x * scale
        off_y = (height - (max_y - min_y) * scale) / 2 - min_y * scale
        return scale, off_x, off_y, width, height

    def dp_draw(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        dark = self.theme == "dark"
        cr.set_source_rgb(*((0.06, 0.06, 0.07) if dark else (0.93, 0.93, 0.94)))
        cr.paint()
        if not self.dp_layout:
            cr.set_source_rgb(0.6, 0.6, 0.6)
            cr.select_font_face("Inter")
            cr.set_font_size(14)
            cr.move_to(24, height / 2)
            cr.show_text("Nenhuma tela detectada pelo compositor.")
            return False
        if self.dp_drag is None:
            self.dp_view = self.dp_compute_view(width, height)
        scale, off_x, off_y = self.dp_view[0], self.dp_view[1], self.dp_view[2]
        order = [n for n in self.dp_layout if n != self.dp_selected] + ([self.dp_selected] if self.dp_selected in self.dp_layout else [])
        for name in order:
            x, y, w, h = self.dp_rect(name)
            rx, ry, rw, rh = x * scale + off_x, y * scale + off_y, w * scale, h * scale
            enabled = self.dp_layout[name]["enabled"]
            selected = name == self.dp_selected
            if dark:
                cr.set_source_rgb(*((0.16, 0.16, 0.18) if enabled else (0.10, 0.10, 0.11)))
            else:
                cr.set_source_rgb(*((1.0, 1.0, 1.0) if enabled else (0.85, 0.85, 0.86)))
            cr.rectangle(rx, ry, rw, rh)
            cr.fill_preserve()
            if selected:
                cr.set_source_rgb(0.988, 0.722, 0.145)  # #FCB825
                cr.set_line_width(3.5)
            else:
                cr.set_source_rgb(*((0.4, 0.4, 0.43) if dark else (0.6, 0.6, 0.63)))
                cr.set_line_width(1.5)
            cr.stroke()
            cr.set_source_rgb(*((0.96, 0.96, 0.96) if dark else (0.1, 0.1, 0.1)))
            if not enabled:
                cr.set_source_rgb(0.5, 0.5, 0.5)
            cr.select_font_face("Inter", 0, 1)
            cr.set_font_size(max(18.0, min(rw, rh) * 0.42))
            label = str(self.dp_number(name))
            ext = cr.text_extents(label)
            cr.move_to(rx + rw / 2 - ext.width / 2 - ext.x_bearing, ry + rh / 2 + ext.height / 2 - 4)
            cr.show_text(label)
            cr.select_font_face("Inter", 0, 0)
            cr.set_font_size(11)
            caption = name + ("  ·  Principal" if name == self.dp_primary else "") + ("  ·  desligada" if not enabled else "")
            ext = cr.text_extents(caption)
            cr.move_to(rx + rw / 2 - ext.width / 2, ry + rh - 10)
            cr.show_text(caption)
        return False

    def dp_hit(self, px, py):
        scale, off_x, off_y = self.dp_view[0], self.dp_view[1], self.dp_view[2]
        order = ([self.dp_selected] if self.dp_selected in self.dp_layout else []) + \
                [n for n in self.dp_layout if n != self.dp_selected]
        for name in order:
            x, y, w, h = self.dp_rect(name)
            if x * scale + off_x <= px <= (x + w) * scale + off_x and y * scale + off_y <= py <= (y + h) * scale + off_y:
                return name
        return None

    def dp_press(self, widget, event):
        if event.button != 1:
            return False
        name = self.dp_hit(event.x, event.y)
        if not name:
            return True
        scale, off_x, off_y = self.dp_view[0], self.dp_view[1], self.dp_view[2]
        cfg = self.dp_layout[name]
        self.dp_drag = (name, (event.x - off_x) / scale - cfg["x"], (event.y - off_y) / scale - cfg["y"])
        if name != self.dp_selected:
            self.dp_selected = name
            self.dp_build_props()
        widget.queue_draw()
        return True

    def dp_motion(self, widget, event):
        if not self.dp_drag:
            return False
        name, dx, dy = self.dp_drag
        scale, off_x, off_y = self.dp_view[0], self.dp_view[1], self.dp_view[2]
        x = int(round((event.x - off_x) / scale - dx))
        y = int(round((event.y - off_y) / scale - dy))
        w, h = self.dp_size(name)
        snap = int(28 / max(scale, 0.01) * 0.5) + 12
        best_x, best_y = None, None
        for other in self.dp_layout:
            if other == name or not self.dp_layout[other]["enabled"]:
                continue
            ox, oy, ow, oh = self.dp_rect(other)
            for target, edge in ((ox + ow, x), (ox - w, x), (ox, x), (ox + ow - w, x)):
                if abs(edge - target) <= snap and (best_x is None or abs(edge - target) < abs(x - best_x)):
                    best_x = target
            for target, edge in ((oy + oh, y), (oy - h, y), (oy, y), (oy + oh - h, y)):
                if abs(edge - target) <= snap and (best_y is None or abs(edge - target) < abs(y - best_y)):
                    best_y = target
        self.dp_layout[name]["x"] = best_x if best_x is not None else x
        self.dp_layout[name]["y"] = best_y if best_y is not None else y
        widget.queue_draw()
        return True

    def dp_release(self, widget, event):
        if not self.dp_drag:
            return False
        name = self.dp_drag[0]
        self.dp_drag = None
        self.dp_resolve_overlap(name)
        widget.queue_draw()
        return True

    def dp_resolve_overlap(self, name):
        """Telas não podem se sobrepor: empurra para o lado mais próximo."""
        for _ in range(4):
            x, y, w, h = self.dp_rect(name)
            moved = False
            for other in self.dp_layout:
                if other == name or not self.dp_layout[other]["enabled"]:
                    continue
                ox, oy, ow, oh = self.dp_rect(other)
                if x < ox + ow and ox < x + w and y < oy + oh and oy < y + h:
                    options = ((ox + ow - x, "x", ox + ow), (x + w - ox, "x", ox - w),
                               (oy + oh - y, "y", oy + oh), (y + h - oy, "y", oy - h))
                    _cost, axis, value = min(options, key=lambda item: item[0])
                    self.dp_layout[name][axis] = value
                    moved = True
                    break
            if not moved:
                break

    # --- painel da tela selecionada ----------------------------------------
    def dp_modes(self, name):
        out = self.dp_output(name)
        return out["modes"] if out else []

    def dp_build_props(self):
        for child in self.dp_props.get_children():
            self.dp_props.remove(child)
        name = self.dp_selected
        if not name or name not in self.dp_layout:
            self.dp_props.pack_start(Gtk.Label(label="Nenhuma tela detectada.", xalign=0), False, False, 0)
            self.dp_props.show_all()
            return
        out, cfg = self.dp_output(name), self.dp_layout[name]
        number = self.dp_number(name)
        title = Gtk.Label(label=f"Tela {number} · {name}", xalign=0)
        title.get_style_context().add_class("settings-card-title")
        self.dp_props.pack_start(title, False, False, 0)
        model = Gtk.Label(label=out.get("label", name) if out else name, xalign=0)
        model.get_style_context().add_class("settings-card-subtitle")
        self.dp_props.pack_start(model, False, False, 0)

        on = Gtk.Switch()
        on.set_valign(Gtk.Align.CENTER)
        on.set_active(cfg["enabled"])
        on.connect("state-set", self.dp_on_enabled)
        self.dp_props.pack_start(self.row("Usar esta tela", "Desligue para apagar o monitor sem desconectá-lo.", on), False, False, 0)

        primary_text = "Esta é a tela principal" if name == self.dp_primary else "Define onde ficam a área de trabalho e o menu iniciais."
        primary_btn = self.button("Principal" if name == self.dp_primary else "Definir como principal",
                                  lambda *_: self.dp_set_primary(), primary=name != self.dp_primary)
        primary_btn.set_sensitive(name != self.dp_primary and cfg["enabled"])
        self.dp_props.pack_start(self.row("Tela principal", primary_text, primary_btn), False, False, 0)

        # Resolução e frequência (Hz) em listas separadas, como no Windows
        resolutions, seen = [], set()
        for mode in sorted(self.dp_modes(name), key=lambda m: (m["w"] * m["h"], m["w"]), reverse=True):
            key = f"{mode['w']}x{mode['h']}"
            if key not in seen:
                seen.add(key)
                resolutions.append((key, mode))
        self.dp_res = Gtk.ComboBoxText()
        current = re.match(r"(\d+x\d+)@", cfg.get("mode") or "")
        current_res = current.group(1) if current else ""
        preferred = next((m for m in self.dp_modes(name) if m["preferred"]), None)
        for key, mode in resolutions:
            suffix = " (recomendada)" if preferred and preferred["w"] == mode["w"] and preferred["h"] == mode["h"] else ""
            self.dp_res.append(key, f"{mode['w']} × {mode['h']}{suffix}")
        if current_res:
            self.dp_res.set_active_id(current_res)
        self.dp_res.connect("changed", self.dp_on_resolution)
        self.dp_props.pack_start(self.row("Resolução", "Qualidade da imagem: quanto maior, mais nítida e menor a interface.", self.dp_res), False, False, 0)

        self.dp_hz = Gtk.ComboBoxText()
        self.dp_fill_hz(name, cfg.get("mode") or "")
        self.dp_hz.connect("changed", self.dp_on_hz)
        self.dp_props.pack_start(self.row("Taxa de atualização", "Hz que o monitor anuncia para essa resolução.", self.dp_hz), False, False, 0)

        scale = Gtk.ComboBoxText()
        for value, label in self.DP_SCALES:
            scale.append(value, label)
        active = f"{cfg['scale']:g}"
        scale.set_active_id(active if active in {v for v, _ in self.DP_SCALES} else "1")
        scale.connect("changed", self.dp_on_scale)
        self.dp_props.pack_start(self.row("Escala", "Tamanho dos textos e botões nesta tela.", scale), False, False, 0)

        orient = Gtk.ComboBoxText()
        for value, label in self.DP_ORIENTATIONS:
            orient.append(value, label)
        orient.set_active_id(cfg["transform"] if cfg["transform"] in {v for v, _ in self.DP_ORIENTATIONS} else "normal")
        orient.connect("changed", self.dp_on_orientation)
        self.dp_props.pack_start(self.row("Orientação", "Use Vertical para monitor em pé.", orient), False, False, 0)

        if out and out.get("vrr") is not None:
            vrr = Gtk.Switch()
            vrr.set_valign(Gtk.Align.CENTER)
            vrr.set_active(bool(cfg.get("vrr")))
            vrr.connect("state-set", self.dp_on_vrr)
            self.dp_props.pack_start(self.row("Taxa variável (VRR)", "Adaptive Sync / FreeSync / G-Sync, se o monitor suportar.", vrr), False, False, 0)
        self.dp_props.show_all()

    def dp_fill_hz(self, name, mode_value):
        self.dp_hz.remove_all()
        match = re.match(r"(\d+x\d+)@([\d.]+)", mode_value or "")
        res = match.group(1) if match else ""
        for mode in self.dp_modes(name):
            if f"{mode['w']}x{mode['h']}" == res:
                self.dp_hz.append(mode["value"], f"{float(mode['hz']):g} Hz")
        if mode_value:
            self.dp_hz.set_active_id(mode_value)

    def dp_on_enabled(self, switch, state):
        if self.dp_selected:
            self.dp_layout[self.dp_selected]["enabled"] = state
            if not state and self.dp_primary == self.dp_selected:
                others = [n for n, c in self.dp_layout.items() if c["enabled"] and n != self.dp_selected]
                if others:
                    self.dp_primary = others[0]
            self.dp_area.queue_draw()
        return False

    def dp_set_primary(self):
        if self.dp_selected and self.dp_layout[self.dp_selected]["enabled"]:
            self.dp_primary = self.dp_selected
            self.dp_build_props()
            self.dp_area.queue_draw()

    def dp_on_resolution(self, combo):
        res = combo.get_active_id()
        if not res or not self.dp_selected:
            return
        cfg = self.dp_layout[self.dp_selected]
        old = re.match(r"\d+x\d+@([\d.]+)", cfg.get("mode") or "")
        old_hz = float(old.group(1)) if old else 0.0
        options = [m for m in self.dp_modes(self.dp_selected) if f"{m['w']}x{m['h']}" == res]
        if not options:
            return
        pick = min(options, key=lambda m: abs(float(m["hz"]) - old_hz)) if old_hz else max(options, key=lambda m: float(m["hz"]))
        cfg["mode"] = pick["value"]
        self.dp_fill_hz(self.dp_selected, cfg["mode"])
        self.dp_area.queue_draw()

    def dp_on_hz(self, combo):
        value = combo.get_active_id()
        if value and self.dp_selected:
            self.dp_layout[self.dp_selected]["mode"] = value

    def dp_on_scale(self, combo):
        value = combo.get_active_id()
        if value and self.dp_selected:
            self.dp_layout[self.dp_selected]["scale"] = float(value)
            self.dp_resolve_overlap(self.dp_selected)
            self.dp_area.queue_draw()

    def dp_on_orientation(self, combo):
        value = combo.get_active_id()
        if value and self.dp_selected:
            self.dp_layout[self.dp_selected]["transform"] = value
            self.dp_resolve_overlap(self.dp_selected)
            self.dp_area.queue_draw()

    def dp_on_vrr(self, switch, state):
        if self.dp_selected:
            self.dp_layout[self.dp_selected]["vrr"] = state
        return False

    # --- ações ---------------------------------------------------------------
    def dp_identify(self):
        subprocess.Popen(["gvc-display", "identify"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)

    def dp_refresh(self):
        self.dp_drag = None
        self.dp_read()
        self.dp_build_props()
        self.dp_area.queue_draw()

    def dp_layout_payload(self):
        """Layout pronto para salvar: posições normalizadas (canto superior esquerdo em 0,0)."""
        enabled = [n for n, c in self.dp_layout.items() if c["enabled"]]
        min_x = min((self.dp_layout[n]["x"] for n in enabled), default=0)
        min_y = min((self.dp_layout[n]["y"] for n in enabled), default=0)
        outputs = {}
        for name, cfg in self.dp_layout.items():
            item = dict(cfg)
            item["x"] = cfg["x"] - min_x
            item["y"] = cfg["y"] - min_y
            outputs[name] = item
        primary = self.dp_primary if self.dp_primary in enabled else (enabled[0] if enabled else "")
        return {"primary": primary, "outputs": outputs}

    def dp_write_json(self, filename, payload):
        directory = HOME / ".cache" / "gvc-os"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def dp_apply(self):
        if not any(c["enabled"] for c in self.dp_layout.values()):
            self.message("Pelo menos uma tela precisa ficar ligada", "Ligue uma tela antes de aplicar.", True)
            return
        new_payload = self.dp_layout_payload()
        old_payload = {"primary": self.dp_original_primary,
                       "outputs": json.loads(json.dumps(self.dp_original))}
        new_file = self.dp_write_json("displays.new.json", new_payload)
        old_file = self.dp_write_json("displays.old.json", old_payload)
        result = run_cmd(["gvc-display", "apply", new_file], 20)
        if result.returncode != 0:
            run_cmd(["gvc-display", "apply", old_file], 20)
            self.message("Não foi possível aplicar as telas", result.stderr.strip() or "O compositor recusou o layout.", True)
            self.dp_refresh()
            return
        if self.dp_confirm_keep():
            run_input_cmd(["gvc-display", "save"], json.dumps(new_payload, ensure_ascii=False), 10)
            run_cmd(["gvc-wallpaper", "start"], 8)
            subprocess.Popen(["sh", "-c", "gvc-desktop stop; sleep 0.6; gvc-desktop start"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            self.dp_refresh()
        else:
            run_cmd(["gvc-display", "apply", old_file], 20)
            self.dp_refresh()

    def dp_confirm_keep(self):
        """Como no Windows: se a imagem sumir e ninguém confirmar em 15 s, volta ao layout anterior."""
        dialog = Gtk.MessageDialog(
            transient_for=self.window, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE, text="Manter estas configurações de tela?",
        )
        dialog.add_button("Reverter", Gtk.ResponseType.CANCEL)
        dialog.add_button("Manter alterações", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        state = {"left": 15}

        def tick():
            state["left"] -= 1
            if state["left"] <= 0:
                dialog.response(Gtk.ResponseType.CANCEL)
                return False
            dialog.format_secondary_text(f"Voltando ao layout anterior em {state['left']} s se você não confirmar.")
            return True

        dialog.format_secondary_text("Voltando ao layout anterior em 15 s se você não confirmar.")
        timer = GLib.timeout_add_seconds(1, tick)
        response = dialog.run()
        if state["left"] > 0:
            GLib.source_remove(timer)
        dialog.destroy()
        return response == Gtk.ResponseType.OK

    def bluetooth_state(self):
        if not shutil.which("bluetoothctl"):
            return False
        info = output(["bluetoothctl", "show"], "", 4)
        return bool(re.search(r"Powered:\s+yes", info, re.IGNORECASE))

    def on_bluetooth_state(self, switch, state):
        if self.updating_switch:
            return True
        if not shutil.which("bluetoothctl"):
            self.message("Bluetooth indisponível", "O serviço Bluetooth não foi encontrado.", True)
            self.set_switch_active(switch, False)
            return True
        result = run_cmd(["bluetoothctl", "power", "on" if state else "off"], 8)
        if result.returncode != 0:
            self.set_switch_active(switch, not state)
            self.message("Não foi possível alterar o Bluetooth", result.stderr.strip() or result.stdout.strip(), True)
            return True
        self.set_switch_active(switch, state)
        self.bluetooth_status.set_text("Ligado" if state else "Desligado")
        if state:
            self.refresh_bluetooth_devices()
        return True

    def refresh_bluetooth_devices(self, *_args):
        if not hasattr(self, "bluetooth_list"):
            return
        for child in self.bluetooth_list.get_children():
            self.bluetooth_list.remove(child)
        if not shutil.which("bluetoothctl") or not self.bluetooth_state():
            self.bluetooth_status.set_text("Ative o Bluetooth para listar dispositivos próximos.")
            return
        self.bluetooth_status.set_text("Carregando dispositivos emparelhados…")
        def worker():
            devices = run_cmd(["bluetoothctl", "devices"], 8)
            paired = run_cmd(["bluetoothctl", "devices", "Paired"], 8)
            connected = run_cmd(["bluetoothctl", "devices", "Connected"], 8)
            GLib.idle_add(self.render_bluetooth_devices, devices.stdout, paired.stdout, connected.stdout)
        threading.Thread(target=worker, daemon=True).start()

    def scan_bluetooth(self, *_args):
        if not shutil.which("bluetoothctl") or not self.bluetooth_state():
            self.message("Bluetooth desligado", "Ative o Bluetooth antes de procurar dispositivos.", True)
            return
        self.bluetooth_status.set_text("Procurando por até 8 segundos…")
        def worker():
            scan = run_cmd(["bluetoothctl", "--timeout", "8", "scan", "on"], 12)
            devices = run_cmd(["bluetoothctl", "devices"], 8)
            paired = run_cmd(["bluetoothctl", "devices", "Paired"], 8)
            connected = run_cmd(["bluetoothctl", "devices", "Connected"], 8)
            GLib.idle_add(self.render_bluetooth_devices, devices.stdout, paired.stdout, connected.stdout)
            if scan.returncode != 0:
                GLib.idle_add(self.bluetooth_status.set_text, scan.stderr.strip() or "A busca terminou com um aviso.")
        threading.Thread(target=worker, daemon=True).start()

    def render_bluetooth_devices(self, devices_text, paired_text, connected_text):
        paired = {line.split()[1] for line in paired_text.splitlines() if len(line.split()) >= 3 and line.startswith("Device ")}
        connected_devices = {line.split()[1] for line in connected_text.splitlines() if len(line.split()) >= 3 and line.startswith("Device ")}
        devices = {}
        for line in devices_text.splitlines():
            fields = line.split(maxsplit=2)
            if len(fields) == 3 and fields[0] == "Device" and re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", fields[1], re.I):
                devices[fields[1]] = fields[2]
        for child in self.bluetooth_list.get_children():
            self.bluetooth_list.remove(child)
        if not devices:
            self.bluetooth_status.set_text("Nenhum dispositivo encontrado. Coloque-o em modo de pareamento e tente novamente.")
            return GLib.SOURCE_REMOVE
        for address, name in sorted(devices.items(), key=lambda pair: pair[1].casefold()):
            connected = address in connected_devices
            is_paired = address in paired
            action_label = "Desconectar" if connected else ("Conectar" if is_paired else "Emparelhar")
            action = self.button(action_label, lambda _button, mac=address, paired_device=is_paired, connected_device=connected:
                                 self.bluetooth_action(mac, paired_device, connected_device))
            self.bluetooth_list.pack_start(self.row(name, f"{address} · {'Conectado' if connected else 'Emparelhado' if is_paired else 'Disponível'}", action), False, False, 0)
        self.bluetooth_list.show_all()
        self.bluetooth_status.set_text(f"{len(devices)} dispositivos detectados")
        return GLib.SOURCE_REMOVE

    def bluetooth_action(self, address, paired, connected):
        if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address, re.I):
            return
        if connected:
            command, label = ["bluetoothctl", "--timeout", "12", "disconnect", address], "desconexão"
        elif paired:
            command, label = ["bluetoothctl", "--timeout", "20", "connect", address], "conexão"
        else:
            command, label = ["bluetoothctl", "--agent", "KeyboardDisplay", "--timeout", "25", "pair", address], "emparelhamento"
        self.bluetooth_status.set_text(f"Iniciando {label}…")
        def worker():
            result = run_cmd(command, 30)
            GLib.idle_add(self.message, "Bluetooth atualizado" if result.returncode == 0 else "Não foi possível concluir a ação Bluetooth",
                           result.stdout.strip() or result.stderr.strip() or label, result.returncode != 0)
            GLib.idle_add(self.refresh_bluetooth_devices)
        threading.Thread(target=worker, daemon=True).start()

    def on_volume_changed(self, scale):
        value = max(0, min(100, int(scale.get_value())))
        run_cmd(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{value}%"], 2)
        if hasattr(self, "home_audio_value"):
            self.refresh_home()

    def on_system_sounds_toggled(self, switch, _param):
        run_cmd(["gvc-sound", "on" if switch.get_active() else "off"], 3)
        if switch.get_active():
            run_cmd(["gvc-sound", "message-new-instant"], 2)

    def toggle_mute(self, *_args):
        result = run_cmd(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], 3)
        if result.returncode != 0:
            self.message("Áudio indisponível", result.stderr.strip() or "Não foi possível alterar o volume.", True)
        self.refresh_home()

    def page_network(self):
        scroll, content = self.page(
            "network", "Rede e Internet", "Conecte-se à Internet e controle o Wi-Fi."
        )
        card = self.card("Conexão atual", "O GVC OS detecta o estado da rede em tempo real.")
        self.network_value = Gtk.Label(label=current_network(), xalign=0)
        self.network_value.get_style_context().add_class("settings-row-title")
        card.pack_start(self.row("Estado", "Conexão cabeada, Wi-Fi ou rede salva.", self.network_value), False, False, 0)
        self.wifi_switch = Gtk.Switch()
        self.wifi_switch.set_active(current_wifi())
        self.wifi_switch.connect("state-set", self.on_wifi_state)
        card.pack_start(self.row("Wi-Fi", "Ative ou desative o rádio sem abrir outro aplicativo.", self.wifi_switch), False, False, 0)
        content.pack_start(card, False, False, 0)

        networks = self.card("Redes Wi-Fi", "Selecione uma rede para conectar.")
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.network_status = Gtk.Label(label="Toque em Atualizar para procurar redes.", xalign=0)
        self.network_status.get_style_context().add_class("settings-card-subtitle")
        toolbar.pack_start(self.network_status, True, True, 0)
        refresh = self.button("Atualizar", self.refresh_networks, primary=True)
        toolbar.pack_end(refresh, False, False, 0)
        networks.pack_start(toolbar, False, False, 0)
        self.wifi_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        networks.pack_start(self.wifi_list, False, False, 0)
        content.pack_start(networks, False, False, 0)

        advanced = self.card("Conexões avançadas", "Configure rede cabeada, VPN, proxy e conexões salvas.")
        advanced.pack_start(
            self.button("Abrir configurações de rede", lambda *_: self.launch_command("nm-connection-editor"), primary=True),
            False, False, 0,
        )
        content.pack_start(advanced, False, False, 0)
        return scroll

    def on_wifi_state(self, switch, state):
        if self.updating_switch:
            return True
        if not shutil.which("nmcli"):
            self.set_switch_active(switch, False)
            self.message("Rede indisponível", "O NetworkManager não foi encontrado.", True)
            return True
        result = run_cmd(["nmcli", "radio", "wifi", "on" if state else "off"], 6)
        if result.returncode != 0:
            self.set_switch_active(switch, not state)
            self.message("Não foi possível alterar o Wi-Fi", result.stderr.strip(), True)
            return True
        self.set_switch_active(switch, state)
        network = current_network()
        self.home_wifi_value.set_text(network)
        if hasattr(self, "network_value"):
            self.network_value.set_text(network)
        for widget in (getattr(self, "wifi_switch", None), getattr(self, "home_wifi_switch", None)):
            if widget is not None and widget is not switch:
                self.set_switch_active(widget, state)
        if state:
            self.refresh_networks()
        return True

    def refresh_networks(self, *_args):
        if not hasattr(self, "network_status"):
            return
        if not current_wifi():
            self.network_status.set_text("O Wi-Fi está desligado ou não há adaptador disponível.")
            return
        self.network_status.set_text("Procurando redes disponíveis…")

        def worker():
            result = run_cmd(
                ["nmcli", "-t", "--escape", "yes", "-f", "IN-USE,SSID,SECURITY,SIGNAL",
                 "device", "wifi", "list", "--rescan", "yes"],
                20,
            )
            GLib.idle_add(self.render_networks, result)

        threading.Thread(target=worker, daemon=True).start()

    def render_networks(self, result):
        for child in self.wifi_list.get_children():
            self.wifi_list.remove(child)
        if result.returncode != 0:
            self.network_status.set_text(result.stderr.strip() or "Não foi possível procurar redes.")
            return GLib.SOURCE_REMOVE
        networks = []
        seen = set()
        for line in result.stdout.splitlines():
            fields = escaped_fields(line)
            if len(fields) < 4:
                continue
            in_use, ssid, security, signal = fields[:4]
            if not ssid or ssid in seen:
                continue
            seen.add(ssid)
            networks.append((in_use, ssid, security, signal))
        networks.sort(key=lambda item: (item[0] != "*", item[1].casefold()))
        for in_use, ssid, security, signal in networks[:12]:
            detail = f"{'Conectada · ' if in_use == '*' else ''}{security or 'Rede aberta'} · sinal {signal}%"
            action = self.button("Conectar" if in_use != "*" else "Conectada",
                                 lambda _button, name=ssid, secure=bool(security), active=in_use == "*":
                                    self.connect_wifi(name, secure) if not active else None)
            row = self.row(ssid, detail, action)
            self.wifi_list.pack_start(row, False, False, 0)
        self.wifi_list.show_all()
        self.network_status.set_text(f"{len(networks)} redes encontradas" if networks else "Nenhuma rede encontrada.")
        return GLib.SOURCE_REMOVE

    def connect_wifi(self, ssid, secure):
        dialog = Gtk.Dialog(
            title=f"Conectar a {ssid}",
            transient_for=self.window,
            modal=True,
            flags=Gtk.DialogFlags.DESTROY_WITH_PARENT,
        )
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Conectar", Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_spacing(10)
        box.set_border_width(18)
        box.pack_start(Gtk.Label(label=f"Conectar à rede {ssid}?", xalign=0), False, False, 0)
        password = Gtk.Entry()
        password.set_visibility(False)
        password.set_placeholder_text("Senha da rede")
        if secure:
            box.pack_start(password, False, False, 0)
        dialog.show_all()
        response = dialog.run()
        secret = password.get_text() if secure else ""
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        args = ["nmcli", "device", "wifi", "connect", ssid]
        if secure:
            args += ["password", secret]
        self.network_status.set_text("Conectando…")

        def worker():
            result = run_cmd(args, 45)
            GLib.idle_add(self.finish_wifi_connect, result)

        threading.Thread(target=worker, daemon=True).start()

    def finish_wifi_connect(self, result):
        if result.returncode == 0:
            self.network_status.set_text("Conectado à rede Wi-Fi.")
            self.network_value.set_text(current_network())
            self.home_wifi_value.set_text(current_network())
            self.message("Conexão estabelecida", result.stdout.strip() or "A rede está conectada.")
        else:
            self.network_status.set_text("Não foi possível conectar.")
            self.message("Falha ao conectar", result.stderr.strip() or result.stdout.strip(), True)
        return GLib.SOURCE_REMOVE

    def page_personalization(self):
        scroll, content = self.page(
            "personalization", "Personalização", "Escolha uma aparência confortável e organize a barra de tarefas."
        )
        appearance = self.card("Aparência", "O tema selecionado também atualiza os aplicativos GVC.")
        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        dark = self.button("Escuro", lambda *_: self.set_theme("dark"))
        light = self.button("Claro", lambda *_: self.set_theme("light"))
        buttons.pack_start(dark, False, False, 0)
        buttons.pack_start(light, False, False, 0)
        appearance.pack_start(self.row("Modo de cor", "As janelas mudam com uma transição suave.", buttons), False, False, 0)
        content.pack_start(appearance, False, False, 0)

        wallpaper = self.card("Papel de parede", "Escolha uma imagem para o fundo da área de trabalho.")
        current = WALLPAPER_FILE.read_text(encoding="utf-8").strip() if WALLPAPER_FILE.exists() else "Padrão do GVC OS"
        self.wallpaper_label = Gtk.Label(label=Path(current).name if current != "Padrão do GVC OS" else current, xalign=0)
        choose = self.button("Escolher imagem", self.choose_wallpaper)
        wallpaper.pack_start(self.row("Imagem atual", "PNG, JPG e outros formatos aceitos pelo sistema.", self.wallpaper_label), False, False, 0)
        wallpaper.pack_start(choose, False, False, 0)
        content.pack_start(wallpaper, False, False, 0)
        desk = self.card("Área de trabalho", "A Lixeira fica na barra de tarefas; aqui você escolhe o que mais aparece na área de trabalho.")
        for key, title, desc in (("show_home", "Pasta pessoal", "Mostrar a Pasta pessoal na área de trabalho."),
                                 ("show_icons", "Ícones da área de trabalho", "Mostrar ou ocultar todos os ícones.")):
            switch = Gtk.Switch()
            switch.set_valign(Gtk.Align.CENTER)
            switch.set_active(desktop_setting(key))
            switch.connect("notify::active", lambda sw, _p, k=key: run_cmd(["gvc-desktop", "set", k, "true" if sw.get_active() else "false"], 5))
            desk.pack_start(self.row(title, desc, switch), False, False, 0)
        content.pack_start(desk, False, False, 0)

        dock = self.card("Barra de tarefas", "Personalize e organize os atalhos sem editar arquivos de configuração.")
        count = len(self.pinned_ids())
        self.dock_count = Gtk.Label(label=f"{count} aplicativos fixados", xalign=0)
        self.dock_count.get_style_context().add_class("settings-row-title")
        dock.pack_start(self.row("Atalhos fixados", "Ative, desative ou reordene os aplicativos na aba Aplicativos.",
                                self.button("Gerenciar", lambda *_: self.navigate("apps"))), False, False, 0)
        dock.pack_start(self.dock_count, False, False, 0)
        content.pack_start(dock, False, False, 0)
        return scroll

    def set_theme(self, theme):
        result = run_cmd(["gvc-theme", theme], 8)
        if result.returncode != 0:
            self.message("Não foi possível alterar a aparência", result.stderr.strip(), True)
            return
        self.theme = theme
        self.load_css()
        self.home_theme_value.set_text("Modo escuro" if theme == "dark" else "Modo claro")

    def choose_wallpaper(self, *_args):
        dialog = Gtk.FileChooserDialog(
            title="Escolher papel de parede",
            transient_for=self.window,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Usar imagem", Gtk.ResponseType.OK)
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            result = run_cmd(["gvc-wallpaper", path], 8)
            if result.returncode == 0:
                self.wallpaper_label.set_text(Path(path).name)
            else:
                self.message("Não foi possível aplicar o papel de parede", result.stderr.strip(), True)
        dialog.destroy()

    def pinned_ids(self):
        try:
            return [
                line.strip()
                for line in PINNED_FILE.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")
            ]
        except OSError:
            return []

    def page_apps(self):
        scroll, content = self.page(
            "apps", "Aplicativos", "Abra seus aplicativos e escolha quais ficam à mão na barra de tarefas."
        )
        card = self.card("Seus aplicativos", "Use a busca para abrir um app ou fixá-lo na barra de tarefas.")
        order_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.reorder_combo = Gtk.ComboBoxText()
        self.reorder_combo.set_size_request(230, -1)
        order_row.pack_start(self.reorder_combo, False, False, 0)
        order_row.pack_start(self.button("Mover para a esquerda", lambda *_: self.move_pinned("up")), False, False, 0)
        order_row.pack_start(self.button("Mover para a direita", lambda *_: self.move_pinned("down")), False, False, 0)
        card.pack_start(self.row("Ordem da barra", "Selecione um atalho e mova-o na lista.", order_row), False, False, 0)
        self.app_search = Gtk.SearchEntry()
        self.app_search.set_placeholder_text("Buscar aplicativo")
        self.app_search.connect("search-changed", self.on_app_search)
        card.pack_start(self.app_search, False, False, 0)
        self.apps_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.pack_start(self.apps_list, False, False, 0)
        content.pack_start(card, False, False, 0)
        self.populate_apps()
        return scroll

    def populate_apps(self):
        if not hasattr(self, "apps_list"):
            return
        for child in self.apps_list.get_children():
            self.apps_list.remove(child)
        self.app_rows.clear()
        pinned = self.pinned_ids()
        apps = [
            app for app in Gio.AppInfo.get_all()
            if app.should_show()
            and (app.get_id() or "").casefold() != "gvc-menu.desktop"
            and not (app.get_id() or "").casefold().startswith(("gvc-security", "gvc-network"))
        ]
        def key(app):
            identity = os.path.basename(app.get_id() or "").removesuffix(".desktop")
            category = app_category(app, identity)
            return (category.casefold(), (app.get_display_name() or "").casefold())
        for app in sorted(apps, key=key):
            identity = os.path.basename(app.get_id() or "").removesuffix(".desktop")
            name = app.get_display_name() or app.get_name() or identity
            category = app_category(app, identity)
            is_pinned = identity in pinned
            toggle = Gtk.Switch()
            toggle.set_active(is_pinned)
            toggle.connect("state-set", self.on_pin_state, identity)
            open_button = self.button("Abrir", lambda _button, app_id=identity: self.launch_command(app_id))
            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            actions.pack_start(open_button, False, False, 0)
            actions.pack_start(toggle, False, False, 0)
            row = self.row(name, f"{category} · {'Fixado na barra de tarefas' if is_pinned else 'Disponível no Menu Iniciar'}", actions)
            row.search_text = f"{name} {category} {identity}".casefold()
            self.apps_list.pack_start(row, False, False, 0)
            self.app_rows.append(row)
        self.apps_list.show_all()
        self.on_app_search(self.app_search)
        self.dock_count.set_text(f"{len(pinned)} aplicativos fixados")
        if hasattr(self, "reorder_combo"):
            self.reorder_combo.remove_all()
            app_names = {
                os.path.basename(app.get_id() or "").removesuffix(".desktop"): app.get_display_name() or app.get_name()
                for app in apps
            }
            for app_id in pinned:
                self.reorder_combo.append(app_id, app_names.get(app_id, app_id))
            if pinned:
                self.reorder_combo.set_active_id(pinned[0])
            self.reorder_combo.set_sensitive(bool(pinned))

    def on_app_search(self, entry):
        query = entry.get_text().strip().casefold()
        for row in self.app_rows:
            row.set_visible(not query or query in row.search_text)

    def move_pinned(self, direction):
        app_id = self.reorder_combo.get_active_id() if hasattr(self, "reorder_combo") else None
        if not app_id:
            return self.message("Nenhum atalho fixado", "Fixe um aplicativo antes de alterar a ordem.")
        result = run_cmd(["gvc-dock", "move", app_id, direction], 8)
        if result.returncode != 0:
            return self.message("Não foi possível reordenar a barra", result.stderr.strip() or result.stdout.strip(), True)
        self.populate_apps()

    def on_pin_state(self, switch, state, app_id):
        if self.updating_switch:
            return True
        current = app_id in self.pinned_ids()
        if state == current:
            return True
        result = run_cmd(["gvc-dock", "toggle", app_id], 8)
        if result.returncode != 0:
            self.set_switch_active(switch, current)
            self.message("Não foi possível atualizar a barra de tarefas", result.stderr.strip() or result.stdout.strip(), True)
            return True
        self.dock_count.set_text(f"{len(self.pinned_ids())} aplicativos fixados")
        self.set_switch_active(switch, state)
        self.populate_apps()
        return True

    def page_accounts(self):
        scroll, content = self.page("accounts", "Contas", "Informações da sessão atual do GVC OS.")
        user = pwd.getpwuid(os.getuid())
        card = self.card("Conta desta sessão", "A sessão live entra diretamente na área de trabalho.")
        card.pack_start(self.row("Usuário", user.pw_name), False, False, 0)
        card.pack_start(self.row("Diretório pessoal", str(HOME)), False, False, 0)
        card.pack_start(self.row("Dispositivo", output(["hostname"], "GVC OS", 2)), False, False, 0)
        content.pack_start(card, False, False, 0)

        password = self.card("Senha e bloqueio", "Crie uma senha pessoal para poder bloquear a tela com segurança.")
        password.pack_start(
            self.row("Senha da conta", "A sessão entra automaticamente; a senha é usada para autenticar ao desbloquear.",
                     self.button("Definir senha", self.change_account_password, primary=True)),
            False, False, 0,
        )
        content.pack_start(password, False, False, 0)
        return scroll

    def change_account_password(self, *_args):
        dialog = Gtk.Dialog(
            title="Definir senha da sessão", transient_for=self.window, modal=True,
            flags=Gtk.DialogFlags.DESTROY_WITH_PARENT,
        )
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Salvar senha", Gtk.ResponseType.OK)
        area = dialog.get_content_area()
        area.set_spacing(10)
        area.set_border_width(18)
        area.pack_start(Gtk.Label(label="Use uma senha pessoal com pelo menos 8 caracteres.", xalign=0), False, False, 0)
        first = Gtk.Entry()
        first.set_visibility(False)
        first.set_placeholder_text("Nova senha")
        second = Gtk.Entry()
        second.set_visibility(False)
        second.set_placeholder_text("Repita a nova senha")
        area.pack_start(first, False, False, 0)
        area.pack_start(second, False, False, 0)
        dialog.show_all()
        response = dialog.run()
        password = first.get_text()
        confirmation = second.get_text()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        if len(password) < 8 or "\n" in password or ":" in password:
            self.message("Senha muito curta", "Escolha pelo menos 8 caracteres, sem dois-pontos ou quebra de linha.", True)
            return
        if password != confirmation:
            self.message("As senhas não coincidem", "Confira os dois campos e tente novamente.", True)
            return
        username = pwd.getpwuid(os.getuid()).pw_name
        self.message("Atualizando senha", "A nova senha será usada ao desbloquear esta sessão.")
        def worker():
            result = run_input_cmd(["sudo", "-n", "/usr/local/bin/gvc-set-password"], f"{password}\n", 45)
            def finish():
                if result.returncode == 0:
                    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
                    LOCK_READY_FILE.write_text(username + "\n", encoding="utf-8")
                    if hasattr(self, "lock_button"):
                        self.lock_button.set_label("Bloquear tela")
                    self.message("Senha atualizada", "Agora você pode usar Super+L ou ativar o bloqueio automático.")
                else:
                    self.message("Não foi possível salvar a senha", result.stderr.strip() or result.stdout.strip() or "A ação foi recusada.", True)
                return GLib.SOURCE_REMOVE
            GLib.idle_add(finish)
        threading.Thread(target=worker, daemon=True).start()

    def page_time(self):
        scroll, content = self.page(
            "time", "Hora e idioma", "Ajuste o fuso e a sincronização da hora."
        )
        current = output(["timedatectl", "show", "-p", "Timezone", "--value"], "America/Sao_Paulo", 3)
        card = self.card("Data e hora", "O relógio segue o fuso horário escolhido.")
        self.time_value = Gtk.Label(label=output(["date", "+%A, %d de %B de %Y · %H:%M"], "", 2), xalign=0)
        card.pack_start(self.row("Agora", self.time_value.get_text()), False, False, 0)
        self.timezone_entry = Gtk.Entry()
        self.timezone_entry.set_text(current)
        self.timezone_entry.set_placeholder_text("Ex.: America/Sao_Paulo")
        apply_tz = self.button("Aplicar fuso", self.apply_timezone, primary=True)
        card.pack_start(self.row("Fuso horário", "Informe o identificador IANA do local.", self.timezone_entry), False, False, 0)
        card.pack_start(apply_tz, False, False, 0)
        self.ntp_switch = Gtk.Switch()
        self.ntp_switch.set_active(output(["timedatectl", "show", "-p", "NTP", "--value"], "yes", 3) == "yes")
        self.ntp_switch.connect("state-set", self.on_ntp_state)
        card.pack_start(self.row("Sincronização automática", "Usa o serviço de hora do sistema quando há rede.", self.ntp_switch), False, False, 0)
        content.pack_start(card, False, False, 0)
        language = self.card("Idioma", "A interface padrão do GVC OS usa português do Brasil.")
        language.pack_start(self.row("Idioma do sistema", output(["locale"], "pt_BR.UTF-8", 3).splitlines()[0]), False, False, 0)
        content.pack_start(language, False, False, 0)
        return scroll

    def apply_timezone(self, *_args):
        timezone = self.timezone_entry.get_text().strip()
        if not timezone or "/" not in timezone:
            self.message("Fuso horário inválido", "Use um identificador como America/Sao_Paulo.", True)
            return
        result = run_cmd(["sudo", "-n", "/usr/bin/timedatectl", "set-timezone", timezone], 8)
        if result.returncode == 0:
            self.message("Fuso atualizado", timezone)
        else:
            self.message("Não foi possível alterar o fuso", result.stderr.strip(), True)

    def on_ntp_state(self, switch, state):
        if self.updating_switch:
            return True
        result = run_cmd(
            ["sudo", "-n", "/usr/bin/timedatectl", "set-ntp", "true" if state else "false"],
            8,
        )
        if result.returncode != 0:
            self.set_switch_active(switch, not state)
            self.message("Não foi possível alterar a sincronização", result.stderr.strip(), True)
            return True
        self.set_switch_active(switch, state)
        return True

    def page_accessibility(self):
        scroll, content = self.page(
            "accessibility", "Acessibilidade", "Ajustes simples para leitura e navegação."
        )
        card = self.card("Leitura e visualização")
        card.pack_start(
            self.row(
                "GVC Magnifier",
                "Amplie uma região da tela para facilitar a leitura.",
                self.button("Abrir lupa", lambda *_: self.launch_command("gvc-magnifier"), primary=True),
            ),
            False, False, 0
        )
        card.pack_start(
            self.row(
                "Contraste e tema",
                "Alterne entre os temas claro e escuro na seção Personalização.",
                self.button("Aparência", lambda *_: self.navigate("personalization")),
            ),
            False, False, 0
        )
        card.pack_start(
            self.row(
                "Teclado virtual",
                "Abra o teclado na tela e o mapa de caracteres especiais.",
                self.button("Abrir teclado virtual", lambda *_: self.launch_command("gvc-shortcuts")),
            ),
            False, False, 0
        )
        content.pack_start(card, False, False, 0)

        effects = self.card("Movimento e efeitos visuais", "Ajuste animações e transparência da interface.")
        motion = Gtk.Switch()
        motion.set_active(REDUCE_MOTION_FILE.exists() and REDUCE_MOTION_FILE.read_text(encoding="utf-8").strip() == "1")
        motion.connect("notify::active", self.on_accessibility_option, REDUCE_MOTION_FILE)
        effects.pack_start(
            self.row("Reduzir movimento", "Diminui as animações e transições entre telas.", motion),
            False, False, 0,
        )
        transparency = Gtk.Switch()
        transparency.set_active(
            REDUCE_TRANSPARENCY_FILE.exists()
            and REDUCE_TRANSPARENCY_FILE.read_text(encoding="utf-8").strip() == "1"
        )
        transparency.connect("notify::active", self.on_accessibility_option, REDUCE_TRANSPARENCY_FILE)
        effects.pack_start(
            self.row("Reduzir transparência", "Deixa painéis e menus mais opacos.", transparency),
            False, False, 0,
        )
        content.pack_start(effects, False, False, 0)
        return scroll

    def on_accessibility_option(self, switch, _property, path):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text("1\n" if switch.get_active() else "0\n", encoding="utf-8")
        if path == REDUCE_MOTION_FILE:
            self.stack.set_transition_type(
                Gtk.StackTransitionType.CROSSFADE if switch.get_active()
                else Gtk.StackTransitionType.SLIDE_LEFT_RIGHT
            )
            self.stack.set_transition_duration(120 if switch.get_active() else 180)
        result = run_cmd(["gvc-theme", self.theme], 8)
        if result.returncode != 0:
            self.message("Não foi possível aplicar a preferência", result.stderr.strip(), True)

    def firewall_summary(self):
        status = current_firewall()
        if status is None:
            return FIREWALL_REASON or "Não foi possível consultar o firewall"
        return "Firewall ativo" if status else "Firewall desativado"

    def page_power(self):
        scroll, content = self.page("power", "Energia e bateria", "Estado da bateria e controles de energia do dispositivo.")
        card = self.card("Bateria")
        supplies = Path("/sys/class/power_supply")
        found = False
        try:
            for item in supplies.iterdir():
                if (item / "type").read_text(encoding="utf-8").strip() != "Battery":
                    continue
                found = True
                try: pct = int((item / "capacity").read_text().strip())
                except (OSError, ValueError): pct = None
                try: state = (item / "status").read_text(encoding="utf-8").strip()
                except OSError: state = "Estado indisponível"
                card.pack_start(self.row(item.name, (f"{pct}% · {state}" if pct is not None else state)), False, False, 0)
        except OSError:
            pass
        if not found:
            card.pack_start(self.row("Estado", "Nenhuma bateria detectada neste computador."), False, False, 0)
        content.pack_start(card, False, False, 0)
        actions = self.card("Energia e sessão", "Use os controles do sistema para encerrar ou suspender a sessão.")
        actions.pack_start(self.row("Controles", "Desligar, reiniciar ou suspender.", self.button("Abrir controles", lambda *_: self.launch_command("gvc-power"))), False, False, 0)
        content.pack_start(actions, False, False, 0)
        return scroll

    def page_security(self):
        scroll, content = self.page(
            "security", "Privacidade e segurança", "Veja o estado da proteção de rede e do sistema."
        )
        card = self.card("Firewall", "O firewall controla conexões de entrada não autorizadas.")
        status = current_firewall()
        if status is None:
            detail = FIREWALL_REASON or "Não foi possível consultar o firewall."
            self.firewall_switch = Gtk.Switch()
            self.firewall_switch.set_sensitive(False)
        else:
            detail = "Ative para bloquear conexões de entrada não autorizadas." if not status else "O firewall está ativo."
            self.firewall_switch = Gtk.Switch()
            self.firewall_switch.set_active(status)
            self.firewall_switch.connect("state-set", self.on_firewall_state)
        card.pack_start(self.row("Estado do firewall", detail, self.firewall_switch), False, False, 0)
        content.pack_start(card, False, False, 0)

        privacy = self.card("Privacidade")
        privacy.pack_start(
            self.row(
                "Rede",
                "As conexões Wi-Fi e cabeadas são gerenciadas nesta janela.",
                self.button("Abrir rede", lambda *_: self.navigate("network")),
            ),
            False, False, 0
        )
        content.pack_start(privacy, False, False, 0)

        lock = self.card("Bloqueio de tela", "O bloqueio só é liberado depois que você define uma senha pessoal.")
        ready = LOCK_READY_FILE.exists()
        self.lock_button = self.button("Bloquear tela" if ready else "Definir senha", self.lock_screen_or_setup, primary=True)
        lock.pack_start(
            self.row("Bloquear agora", "Atalho: Super+L.", self.lock_button),
            False, False, 0,
        )
        timeout = Gtk.ComboBoxText()
        for minutes, label in (("5", "5 minutos"), ("10", "10 minutos"), ("15", "15 minutos"), ("30", "30 minutos")):
            timeout.append(minutes, label)
        saved_timeout = AUTO_LOCK_FILE.read_text(encoding="utf-8").strip() if AUTO_LOCK_FILE.exists() else "0"
        auto = Gtk.Switch()
        auto.set_active(ready and saved_timeout in {"5", "10", "15", "30"})
        timeout.set_active_id(saved_timeout if saved_timeout in {"5", "10", "15", "30"} else "10")
        self.auto_lock_switch = auto
        self.auto_lock_timeout = timeout
        auto.connect("state-set", self.on_auto_lock_state)
        lock.pack_start(self.row("Bloquear automaticamente", "Bloqueia após inatividade e antes de suspender.", auto), False, False, 0)
        lock.pack_start(self.row("Tempo sem atividade", "Escolha quando a tela deve ser bloqueada.", timeout), False, False, 0)
        lock.pack_start(self.button("Salvar tempo", self.save_auto_lock_timeout), False, False, 0)
        lock.pack_start(
            self.row("Alterar senha", "A senha de desbloqueio é a senha desta conta.",
                     self.button("Gerenciar conta", lambda *_: self.navigate("accounts"))),
            False, False, 0,
        )
        content.pack_start(lock, False, False, 0)
        return scroll

    def lock_screen_or_setup(self, *_args):
        if LOCK_READY_FILE.exists():
            self.launch_command("gvc-lock-screen")
        else:
            self.navigate("accounts")

    def on_auto_lock_state(self, switch, state):
        if self.updating_switch:
            return True
        if state and not LOCK_READY_FILE.exists():
            self.set_switch_active(switch, False)
            self.message("Defina sua senha primeiro", "Abra Contas e defina uma senha pessoal antes de ativar o bloqueio automático.")
            self.navigate("accounts")
            return True
        self.set_switch_active(switch, state)
        self.save_auto_lock_timeout()
        return True

    def save_auto_lock_timeout(self, *_args):
        minutes = self.auto_lock_timeout.get_active_id()
        if minutes not in {"5", "10", "15", "30"}:
            return
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        AUTO_LOCK_FILE.write_text(minutes + "\n" if self.auto_lock_switch.get_active() else "0\n", encoding="utf-8")
        result = run_cmd(["gvc-idle-lock", "restart"], 8)
        if result.returncode != 0:
            self.message("Não foi possível atualizar o bloqueio automático", result.stderr.strip() or result.stdout.strip(), True)
            return
        self.message("Bloqueio automático atualizado", f"{'Ativo' if self.auto_lock_switch.get_active() else 'Desativado'} · {minutes} minutos")

    def on_firewall_state(self, switch, state):
        if self.updating_switch:
            return True
        ufw = UFW_BIN or "/usr/sbin/ufw"
        args = ["sudo", "-n", ufw, "--force", "enable"] if state else ["sudo", "-n", ufw, "disable"]
        result = run_cmd(args, 30)
        if result.returncode != 0:
            self.set_switch_active(switch, not state)
            self.message(
                "Não foi possível alterar o firewall",
                result.stderr.strip() or "A ação foi recusada pelo sistema.",
                True,
            )
            return True
        self.set_switch_active(switch, state)
        self.home_security_value.set_text("Firewall ativo" if state else "Firewall desativado")
        for widget in (getattr(self, "firewall_switch", None), getattr(self, "home_firewall_switch", None)):
            if widget is not None and widget is not switch:
                self.set_switch_active(widget, state)
        return True

    def page_updates(self):
        scroll, content = self.page(
            "updates", "Atualizações", "Mantenha os aplicativos GVC atualizados."
        )
        card = self.card("GVC App Store", "Gerencie os aplicativos GVC e fontes adicionais.")
        card.pack_start(
            self.row(
                "Abrir a loja",
                "O catálogo local e as atualizações de aplicativos ficam em um só lugar.",
                self.button("Abrir GVC App Store", lambda *_: self.launch_command("gvc-app-store"), primary=True),
            ),
            False, False, 0
        )
        content.pack_start(card, False, False, 0)
        system = self.card("GVC OS", "A versão do produto é mantida em um único arquivo do sistema.")
        system.pack_start(
            self.row("Versão instalada", f"GVC OS {get_version()}"),
            False, False, 0
        )
        content.pack_start(system, False, False, 0)
        return scroll

    def launch_command(self, command):
        try:
            if shutil.which(command):
                args = [command]
            elif command.startswith("gvc-"):
                args = ["gvc-app", command]
            else:
                args = [command]
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as exc:
            self.message("Não foi possível abrir o aplicativo", str(exc), True)

    def refresh_home(self):
        if not self.window.get_visible():
            return GLib.SOURCE_REMOVE
        if hasattr(self, "home_wifi_value"):
            self.home_wifi_value.set_text(current_network())
            self.home_theme_value.set_text("Modo escuro" if current_theme() == "dark" else "Modo claro")
            volume, device, muted = current_volume()
            self.home_audio_value.set_text(f"{'Mudo' if muted else f'{int(volume * 100)}%'} · {device}")
            self.home_security_value.set_text(self.firewall_summary())
        return GLib.SOURCE_CONTINUE


def app_category(app, identity):
    if identity in CORE_CATEGORIES:
        return CORE_CATEGORIES[identity]
    try:
        value = app.get_string("X-GVC-Category")
        if value:
            return value
    except (AttributeError, GLib.Error):
        pass
    return "Sistema" if identity.startswith("gvc-") else "Outros"


def main():
    GLib.set_prgname(APP_ID)
    window = SettingsWindow()
    if "--menu" in sys.argv:
        index = sys.argv.index("--menu") + 1
        if index < len(sys.argv):
            window.navigate(sys.argv[index])
    if "--lock-setup" in sys.argv:
        window.navigate("accounts")
        GLib.idle_add(window.message, "Defina uma senha para bloquear a tela", "Use Super+L depois de salvar sua senha pessoal.")
    Gtk.main()


if __name__ == "__main__":
    main()
