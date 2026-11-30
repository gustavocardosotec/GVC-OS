#!/usr/bin/env python3
"""GVC Songs - player local leve do GVC OS, com fila e reprodução pelo GStreamer."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
from gvc_common import Gdk, GLib, Gtk  # noqa: E402
import gi  # noqa: E402

gi.require_version("Gst", "1.0")
from gi.repository import Gio, Gst  # noqa: E402

AUDIO_EXTENSIONS = {".flac", ".mp3", ".oga", ".ogg", ".opus", ".wav"}
FILE_FILTERS = [("Áudio", ["*.flac", "*.mp3", "*.oga", "*.ogg", "*.opus", "*.wav"])]


def audio_files(folder):
    """Retorna arquivos de áudio suportados encontrados na pasta e subpastas."""
    found = []
    for current, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files, key=str.casefold):
            path = os.path.join(current, name)
            if os.path.splitext(name)[1].casefold() in AUDIO_EXTENSIONS and os.path.isfile(path):
                found.append(os.path.abspath(path))
    return found


class SongsPlayer(Gtk.Window):
    def __init__(self, files=()):
        super().__init__(title="GVC Songs")
        self.set_default_size(820, 620)
        self.queue = []
        self.current_index = -1
        self.paused = True
        self.seeking = False

        self.player = Gst.ElementFactory.make("playbin", "gvc-songs-player")
        if self.player is None:
            C.message(self, "Player indisponível", "O GStreamer não conseguiu iniciar o reprodutor de áudio.",
                      Gtk.MessageType.ERROR)
            raise RuntimeError("GStreamer playbin is unavailable")
        self.player.set_property("volume", 0.78)
        bus = self.player.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self.on_bus_message)
        self.connect("destroy", self.stop_player)
        self.connect("key-press-event", self.on_key)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        header = Gtk.Box(spacing=14)
        header.set_border_width(18)
        icon = C.app_pixbuf("gvc-songs", "GVC_Songs.png", 72)
        if icon:
            header.pack_start(Gtk.Image.new_from_pixbuf(icon), False, False, 0)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        title = Gtk.Label(label="GVC Songs", xalign=0)
        title.get_style_context().add_class("gvc-title")
        subtitle = Gtk.Label(label="Sua música, em uma fila simples e leve.", xalign=0)
        subtitle.get_style_context().add_class("gvc-muted")
        titles.pack_start(title, False, False, 0)
        titles.pack_start(subtitle, False, False, 0)
        header.pack_start(titles, True, True, 0)
        header.pack_end(C.button("Sobre", handler=lambda _button: C.about_dialog(
            self, "GVC Songs", "gvc-songs", "GVC_Songs.png", "Player de música local do GVC OS.")), False, False, 0)
        root.pack_start(header, False, False, 0)

        toolbar = Gtk.Box(spacing=8)
        toolbar.set_border_width(12)
        toolbar.get_style_context().add_class("gvc-toolbar")
        toolbar.pack_start(C.button("Adicionar músicas", icon="list-add", handler=lambda _button: self.open_files()),
                           False, False, 0)
        toolbar.pack_start(C.button("Adicionar pasta", icon="folder-music", handler=lambda _button: self.open_folder()),
                           False, False, 0)
        toolbar.pack_end(C.button("Limpar fila", icon="edit-clear-all", handler=lambda _button: self.clear_queue()),
                         False, False, 0)
        root.pack_start(toolbar, False, False, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-activated", self.on_row_activated)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.add(self.listbox)
        root.pack_start(scroller, True, True, 0)

        player_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        player_box.set_border_width(14)
        player_box.get_style_context().add_class("gvc-card")
        self.track_label = Gtk.Label(label="Escolha uma música", xalign=0)
        self.track_label.set_ellipsize(3)
        self.track_label.get_style_context().add_class("gvc-title")
        player_box.pack_start(self.track_label, False, False, 0)

        seek_row = Gtk.Box(spacing=8)
        self.elapsed_label = Gtk.Label(label="0:00")
        self.seek = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1)
        self.seek.set_draw_value(False)
        self.seek.set_hexpand(True)
        self.seek.connect("button-press-event", self.on_seek_press)
        self.seek.connect("button-release-event", self.on_seek_release)
        self.seek.connect("value-changed", self.on_seek_changed)
        self.duration_label = Gtk.Label(label="0:00")
        seek_row.pack_start(self.elapsed_label, False, False, 0)
        seek_row.pack_start(self.seek, True, True, 0)
        seek_row.pack_start(self.duration_label, False, False, 0)
        player_box.pack_start(seek_row, False, False, 0)

        controls = Gtk.Box(spacing=8)
        controls.set_halign(Gtk.Align.CENTER)
        controls.pack_start(C.button("Anterior", icon="media-skip-backward", handler=lambda _button: self.previous()),
                            False, False, 0)
        self.play_button = C.button("Reproduzir", icon="media-playback-start",
                                    handler=lambda _button: self.toggle_playback())
        self.play_button.get_style_context().add_class("gvc-primary")
        controls.pack_start(self.play_button, False, False, 0)
        controls.pack_start(C.button("Próxima", icon="media-skip-forward", handler=lambda _button: self.next()),
                            False, False, 0)
        player_box.pack_start(controls, False, False, 0)

        volume_row = Gtk.Box(spacing=8)
        volume_row.set_halign(Gtk.Align.CENTER)
        volume_icon = Gtk.Image.new_from_icon_name("audio-volume-high", Gtk.IconSize.MENU)
        volume_row.pack_start(volume_icon, False, False, 0)
        self.volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.volume.set_draw_value(True)
        self.volume.set_value_pos(Gtk.PositionType.RIGHT)
        self.volume.set_value(self.player.get_property("volume") * 100)
        self.volume.set_size_request(190, -1)
        self.volume.set_digits(0)
        self.volume.set_tooltip_text("Volume")
        self.volume.connect("value-changed", self.on_volume_changed)
        volume_row.pack_start(self.volume, False, False, 0)
        player_box.pack_start(volume_row, False, False, 0)
        root.pack_start(player_box, False, False, 12)

        self.status = C.status_label()
        self.status.set_text("Pronto · MP3, FLAC, OGG, OPUS e WAV")
        root.pack_start(self.status, False, False, 0)

        GLib.timeout_add(500, self.update_position)
        if files:
            self.add_paths(files, autoplay=True)

    @staticmethod
    def format_time(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60}:{seconds % 60:02d}"

    def add_paths(self, paths, autoplay=False):
        added = []
        known = set(self.queue)
        for path in paths:
            path = os.path.abspath(os.path.expanduser(path))
            if os.path.isdir(path):
                candidates = audio_files(path)
            else:
                candidates = [path] if os.path.splitext(path)[1].casefold() in AUDIO_EXTENSIONS else []
            for candidate in candidates:
                if candidate not in known and os.path.isfile(candidate):
                    known.add(candidate)
                    added.append(candidate)
        for path in added:
            row = Gtk.ListBoxRow()
            box = Gtk.Box(spacing=10)
            box.set_border_width(8)
            icon = Gtk.Image.new_from_icon_name("audio-x-generic", Gtk.IconSize.DIALOG)
            label = Gtk.Label(label=os.path.basename(path), xalign=0)
            label.set_ellipsize(3)
            label.set_tooltip_text(path)
            box.pack_start(icon, False, False, 0)
            box.pack_start(label, True, True, 0)
            row.add(box)
            self.listbox.add(row)
            self.queue.append(path)
        self.listbox.show_all()
        self.status.set_text(f"{len(self.queue)} músicas na fila" if self.queue else
                             "Nenhum arquivo de áudio compatível foi encontrado")
        if autoplay and added:
            self.play_index(self.queue.index(added[0]))

    def open_files(self):
        dialog = Gtk.FileChooserDialog(title="Adicionar músicas", transient_for=self,
                                       action=Gtk.FileChooserAction.OPEN)
        dialog.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Adicionar", Gtk.ResponseType.ACCEPT)
        dialog.set_select_multiple(True)
        audio_filter = Gtk.FileFilter()
        audio_filter.set_name("Arquivos de áudio compatíveis")
        for ext in sorted(AUDIO_EXTENSIONS):
            audio_filter.add_pattern(f"*{ext}")
            audio_filter.add_pattern(f"*{ext.upper()}")
        dialog.add_filter(audio_filter)
        any_filter = Gtk.FileFilter()
        any_filter.set_name("Todos os arquivos")
        any_filter.add_pattern("*")
        dialog.add_filter(any_filter)
        paths = dialog.get_filenames() if dialog.run() == Gtk.ResponseType.ACCEPT else []
        dialog.destroy()
        self.add_paths(paths)

    def open_folder(self):
        dialog = Gtk.FileChooserDialog(title="Adicionar pasta de músicas", transient_for=self,
                                       action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Adicionar", Gtk.ResponseType.ACCEPT)
        folder = dialog.get_filename() if dialog.run() == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        if folder:
            self.add_paths([folder])

    def on_row_activated(self, _listbox, row):
        self.play_index(row.get_index())

    def play_index(self, index):
        if not 0 <= index < len(self.queue):
            return
        path = self.queue[index]
        self.player.set_state(Gst.State.NULL)
        self.player.set_property("uri", Gio.File.new_for_path(path).get_uri())
        self.current_index = index
        self.paused = False
        self.track_label.set_text(os.path.basename(path))
        self.play_button.set_label("Pausar")
        self.status.set_text(path)
        self.listbox.select_row(self.listbox.get_row_at_index(index))
        self.seek.set_range(0, 1)
        self.player.set_state(Gst.State.PLAYING)

    def toggle_playback(self):
        if not self.queue:
            self.open_files()
            return
        if self.current_index < 0:
            self.play_index(0)
        elif self.paused:
            self.player.set_state(Gst.State.PLAYING)
            self.paused = False
            self.play_button.set_label("Pausar")
        else:
            self.player.set_state(Gst.State.PAUSED)
            self.paused = True
            self.play_button.set_label("Reproduzir")

    def next(self):
        if self.queue:
            self.play_index((self.current_index + 1) % len(self.queue))

    def previous(self):
        if self.queue:
            position_ok, position = self.player.query_position(Gst.Format.TIME)
            if position_ok and position > 3 * Gst.SECOND:
                self.seek_to(0)
            else:
                self.play_index((self.current_index - 1) % len(self.queue))

    def clear_queue(self):
        self.player.set_state(Gst.State.NULL)
        self.queue.clear()
        self.current_index = -1
        self.paused = True
        for row in self.listbox.get_children():
            self.listbox.remove(row)
        self.track_label.set_text("Escolha uma música")
        self.play_button.set_label("Reproduzir")
        self.elapsed_label.set_text("0:00")
        self.duration_label.set_text("0:00")
        self.seek.set_range(0, 1)
        self.status.set_text("Fila limpa")

    def seek_to(self, seconds=None):
        if self.current_index < 0:
            return
        target = self.seek.get_value() if seconds is None else seconds
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT,
                                int(target * Gst.SECOND))

    def on_seek_press(self, *_args):
        self.seeking = True
        return False

    def on_seek_release(self, *_args):
        self.seeking = False
        self.seek_to()
        return False

    def on_seek_changed(self, scale):
        if self.seeking:
            self.elapsed_label.set_text(self.format_time(scale.get_value()))

    def on_volume_changed(self, scale):
        self.player.set_property("volume", scale.get_value() / 100.0)

    def update_position(self):
        if self.current_index < 0:
            return True
        pos_ok, position = self.player.query_position(Gst.Format.TIME)
        dur_ok, duration = self.player.query_duration(Gst.Format.TIME)
        if dur_ok and duration > 0:
            total = duration / Gst.SECOND
            self.seek.set_range(0, total)
            self.duration_label.set_text(self.format_time(total))
        if pos_ok and not self.seeking:
            seconds = position / Gst.SECOND
            self.seek.set_value(seconds)
            self.elapsed_label.set_text(self.format_time(seconds))
        return True

    def on_bus_message(self, _bus, message):
        if message.type == Gst.MessageType.EOS:
            if self.current_index + 1 < len(self.queue):
                self.play_index(self.current_index + 1)
            else:
                self.player.set_state(Gst.State.PAUSED)
                self.paused = True
                self.play_button.set_label("Reproduzir")
                self.status.set_text("Fim da fila")
        elif message.type == Gst.MessageType.ERROR:
            error, debug = message.parse_error()
            self.player.set_state(Gst.State.PAUSED)
            self.paused = True
            self.play_button.set_label("Reproduzir")
            self.status.set_text("Não foi possível reproduzir este arquivo")
            C.message(self, "Erro ao reproduzir", str(error), Gtk.MessageType.ERROR)
        elif message.type == Gst.MessageType.TAG:
            tags = message.parse_tag()
            title = tags.get_value(Gst.TAG_TITLE)
            if title and self.current_index >= 0:
                self.track_label.set_text(title)

    def on_key(self, _window, event):
        if event.keyval == Gdk.KEY_space:
            self.toggle_playback()
            return True
        if event.keyval == Gdk.KEY_Right:
            self.next()
            return True
        if event.keyval == Gdk.KEY_Left:
            self.previous()
            return True
        return False

    def stop_player(self, *_args):
        self.player.set_state(Gst.State.NULL)


def main():
    Gst.init(None)
    C.init_app("gvc-songs", "gvc-songs", "GVC_Songs.png")
    window = SongsPlayer(C.argv_files())
    C.run(window)


if __name__ == "__main__":
    main()
