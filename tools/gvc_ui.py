"""GVC OS 0.4 "Aurora": utilidades visuais compartilhadas (tokens, movimento, papel de parede).

Instalado ao lado das ferramentas (/usr/local/bin) para ser importado por gvc-welcome e gvc-menu.
Sem dependências além de GTK3/PyGObject.
"""
import os
import subprocess

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

CONFIG_DIR = os.path.expanduser("~/.config/gvc-os")
THEME_FILE = os.path.join(CONFIG_DIR, "theme")
THEME_DIRS = ("/usr/share/gvc-os/themes", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "themes"))
WALL_DIRS = ("/usr/share/backgrounds/gvc-os", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "wallpaper"))
FONT_STACK = '"SF Pro Display", "SF Pro Text", Inter, "DejaVu Sans", sans-serif'

# Variáveis de movimento (cubic-bezier) e durações, em ms.
EASE_OUT = (.2, .8, .2, 1)
EASE_SPRING = (.34, 1.56, .64, 1)
EASE_IN = (.4, 0, 1, 1)
DUR_FAST, DUR_BASE, DUR_SLOW = 120, 200, 400


def read_theme():
    try:
        with open(THEME_FILE, encoding="utf-8") as handle:
            return "light" if handle.read().strip() == "light" else "dark"
    except OSError:
        return "dark"


def _read_setting(name, default="auto"):
    try:
        with open(os.path.join(CONFIG_DIR, name), encoding="utf-8") as handle:
            value = handle.read().strip().lower()
            return value or default
    except OSError:
        return default


def weak_hardware():
    """Hardware modesto: pouca RAM, poucos núcleos ou máquina virtual (sem 3D confiável)."""
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            kb = int(handle.readline().split()[1])
        if kb < 2_500_000:
            return True
    except (OSError, ValueError, IndexError):
        pass
    if (os.cpu_count() or 4) <= 2:
        return True
    try:
        out = subprocess.run(["systemd-detect-virt", "--vm"], capture_output=True, text=True, timeout=2).stdout.strip()
        return bool(out) and out != "none"
    except (OSError, subprocess.SubprocessError):
        return False


def reduce_transparency():
    """Arquivo ~/.config/gvc-os/transparency: reduce | full | auto (padrão: auto)."""
    if os.environ.get("GVC_REDUCE_TRANSPARENCY") in ("1", "0"):
        return os.environ["GVC_REDUCE_TRANSPARENCY"] == "1"
    mode = _read_setting("transparency")
    if mode in ("reduce", "on", "1"):
        return True
    if mode in ("full", "off", "0"):
        return False
    return weak_hardware()


def reduce_motion():
    """Equivalente a prefers-reduced-motion: arquivo ~/.config/gvc-os/motion (reduce|full) ou animações GTK desligadas."""
    if os.environ.get("GVC_REDUCE_MOTION") in ("1", "0"):
        return os.environ["GVC_REDUCE_MOTION"] == "1"
    if _read_setting("motion", "full") in ("reduce", "on", "1"):
        return True
    settings = Gtk.Settings.get_default()
    return bool(settings) and not settings.get_property("gtk-enable-animations")


def _first_existing(directories, name):
    for directory in directories:
        path = os.path.join(directory, name)
        if os.path.isfile(path):
            return path
    return None


def tokens_css(theme):
    """Texto @define-color do tema (mais as substituições do modo 'Reduzir transparência')."""
    parts = []
    names = [f"tokens-{theme}.css"]
    if reduce_transparency():
        names.append(f"tokens-solid-{theme}.css")
    for name in names:
        path = _first_existing(THEME_DIRS, name)
        if path:
            with open(path, encoding="utf-8") as handle:
                parts.append(handle.read())
    return "\n".join(parts)


def install_css(css, priority=Gtk.STYLE_PROVIDER_PRIORITY_USER, old=None):
    screen = Gdk.Screen.get_default()
    if old is not None:
        Gtk.StyleContext.remove_provider_for_screen(screen, old)
    provider = Gtk.CssProvider()
    try:
        provider.load_from_data(css.encode("utf-8"))
    except GLib.Error as exc:  # CSS inválido não pode derrubar a sessão
        print(f"gvc-ui: CSS ignorado: {exc.message}")
    Gtk.StyleContext.add_provider_for_screen(screen, provider, priority)
    return provider


def screen_scale(widget=None):
    """Fator de escala relativo à tela de referência 1920x1200 (limitado entre .6 e 1.6)."""
    try:
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        height = monitor.get_geometry().height
    except (AttributeError, TypeError):
        height = 1200
    return max(.6, min(1.6, height / 1200.0))


def px(value, scale):
    return max(1, int(round(value * scale)))


def wallpaper_path(theme, blurred=False):
    stem = "wallpaper-blur" if blurred else "wallpaper"
    if theme == "light":
        found = _first_existing(WALL_DIRS, f"{stem}-light.png")
        if found:
            return found
    return _first_existing(WALL_DIRS, f"{stem}.png") or _first_existing(WALL_DIRS, "wallpaper.png")


def load_pixbuf(path):
    if not path:
        return None
    try:
        return GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error:
        return None


def draw_cover(context, pixbuf, width, height):
    """Desenha o pixbuf cobrindo a área (estilo background-size: cover), com cache de escala feito pelo chamador."""
    if not pixbuf:
        return
    ratio = max(width / pixbuf.get_width(), height / pixbuf.get_height())
    new_w, new_h = int(pixbuf.get_width() * ratio) + 1, int(pixbuf.get_height() * ratio) + 1
    scaled = pixbuf.scale_simple(new_w, new_h, GdkPixbuf.InterpType.BILINEAR)
    Gdk.cairo_set_source_pixbuf(context, scaled, (width - new_w) / 2, (height - new_h) / 2)
    context.paint()


# ---- Movimento: easing cubic-bezier + animador por frame (60 fps, só opacidade/posição) ----
def cubic_bezier(x1, y1, x2, y2):
    def sample(t, a, b):
        return 3 * a * (1 - t) ** 2 * t + 3 * b * (1 - t) * t ** 2 + t ** 3

    def ease(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi, t = 0.0, 1.0, x
        for _ in range(18):
            current = sample(t, x1, x2)
            if abs(current - x) < 1e-4:
                break
            if current < x:
                lo = t
            else:
                hi = t
            t = (lo + hi) / 2
        return sample(t, y1, y2)

    return ease


class Animator:
    """Executa tick(progresso_suavizado) a cada frame por `duration` ms. Respeita 'reduzir movimento'."""

    def __init__(self, widget):
        self.widget = widget
        self.tick_id = None

    def run(self, tick, duration=DUR_BASE, easing=EASE_OUT, delay=0, done=None, fade_only=False):
        self.stop()
        if reduce_motion():
            duration = min(duration, DUR_FAST) if fade_only else 0
        curve = cubic_bezier(*easing)
        state = {"start": None}

        def on_tick(widget, clock):
            now = clock.get_frame_time() / 1000.0
            if state["start"] is None:
                state["start"] = now + delay
            elapsed = now - state["start"]
            if elapsed < 0:
                return GLib.SOURCE_CONTINUE
            progress = 1.0 if duration <= 0 else min(1.0, elapsed / duration)
            tick(curve(progress))
            if progress >= 1.0:
                self.tick_id = None
                if done:
                    done()
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        if duration <= 0 and delay <= 0:
            tick(1.0)
            if done:
                done()
            return
        self.tick_id = self.widget.add_tick_callback(on_tick)

    def stop(self):
        if self.tick_id is not None:
            self.widget.remove_tick_callback(self.tick_id)
            self.tick_id = None
