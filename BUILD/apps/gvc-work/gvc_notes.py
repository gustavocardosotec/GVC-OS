#!/usr/bin/env python3
"""GVC NOTES - bloco de notas puro do GVC WORK (texto simples, abertura instantânea).
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
Abre e salva .txt, .md, .py, .sh, .json e qualquer arquivo de texto/configuração (UTF-8, com fallback latin-1).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
from gvc_common import Gtk, Gdk, GLib  # noqa: E402
import gi  # noqa: E402

gi.require_version("Pango", "1.0")
from gi.repository import Pango  # noqa: E402

OPEN_FORMATS = [("Texto", ["*.txt"]), ("Markdown", ["*.md"]), ("Python", ["*.py"]), ("Shell", ["*.sh"]),
                ("JSON", ["*.json"]), ("Configuração", ["*.conf", "*.ini", "*.cfg", "*.yml", "*.yaml", "*.toml", "*.xml", "*.csv", "*.log"])]
SAVE_FORMATS = [("Texto", "txt"), ("Markdown", "md"), ("Python", "py"), ("Shell", "sh"), ("JSON", "json")]


class NotesWindow(C.DocWindow):
    APP_TITLE = "GVC NOTES"

    def __init__(self):
        super().__init__((820, 600))
        self.encoding = "utf-8"
        self.buf = Gtk.TextBuffer()
        self.view = Gtk.TextView(buffer=self.buf)
        self.view.set_monospace(True)
        self.view.set_left_margin(8)
        self.view.set_right_margin(8)
        self.view.set_top_margin(6)
        self.size = 11
        self.apply_font()

        self.wrap_item = None
        menu = [
            ("Arquivo", [("Novo", "<Primary>n", self.action_new), ("Abrir...", "<Primary>o", self.action_open),
                         ("Salvar", "<Primary>s", self.action_save), ("Salvar como...", "<Primary><Shift>s", self.action_save_as),
                         None, ("Fechar", "<Primary>q", self.close)]),
            ("Editar", [("Desfazer", "<Primary>z", lambda: self.undo.do_undo()), ("Refazer", "<Primary>y", lambda: self.undo.do_redo()),
                        None, ("Selecionar tudo", "<Primary>a", lambda: self.buf.select_range(self.buf.get_start_iter(), self.buf.get_end_iter())),
                        ("Inserir data e hora", "F5", self.insert_datetime)]),
            ("Formatar", [("check", "Quebra de linha automática", None, False, self.on_wrap),
                          None, ("Aumentar fonte", "<Primary>plus", lambda: self.zoom(1)), ("Diminuir fonte", "<Primary>minus", lambda: self.zoom(-1)),
                          ("Fonte padrão", "<Primary>0", lambda: self.zoom(0))]),
            ("Ajuda", [("Sobre o GVC NOTES", None, self.about)]),
        ]
        bar = C.build_menubar(self, menu)

        sw = Gtk.ScrolledWindow()
        sw.add(self.view)
        self.status = C.status_label()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w, exp in ((bar, False), (sw, True), (self.status, False)):
            box.pack_start(w, exp, exp, 0)
        self.add(box)

        self.buf.connect("changed", self.on_changed)
        self.buf.connect("mark-set", lambda *a: self.update_status())
        self.undo = C.UndoStack(lambda: self.get_text(), self.set_text, limit=100)
        self.update_status()
        self.view.grab_focus()

    # ------------------------------------------------------------------ texto
    def get_text(self):
        return self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), True)

    def set_text(self, text):
        self.buf.handler_block_by_func(self.on_changed)
        self.buf.set_text(text)
        self.buf.handler_unblock_by_func(self.on_changed)
        self.buf.place_cursor(self.buf.get_start_iter())
        self.update_status()
        self.set_modified(True) if self.undo.suspended else None

    def apply_font(self):
        self.view.override_font(Pango.FontDescription(f"Monospace {self.size}"))

    def zoom(self, d):
        self.size = 11 if d == 0 else max(6, min(48, self.size + d))
        self.apply_font()

    def on_wrap(self, item):
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR if item.get_active() else Gtk.WrapMode.NONE)

    def insert_datetime(self):
        import time
        self.buf.insert_at_cursor(time.strftime("%H:%M %d/%m/%Y"))

    def on_changed(self, _buf):
        self.set_modified(True)
        self.undo.changed(400)
        self.update_status()

    def update_status(self):
        it = self.buf.get_iter_at_mark(self.buf.get_insert())
        ln, col = it.get_line() + 1, it.get_line_offset() + 1
        self.status.set_text(f"Ln {ln}, Col {col}   |   {self.buf.get_line_count()} linhas   |   "
                             f"{self.buf.get_char_count()} caracteres   |   {self.encoding.upper()}")

    # ------------------------------------------------------------------ arquivos
    def action_new(self):
        if not self.save_before_continue():
            return
        self.undo.suspended = True
        self.set_text("")
        self.undo.suspended = False
        self.path = None
        self.encoding = "utf-8"
        self.set_modified(False)
        self.undo.reset()
        self.update_title()

    def action_open(self):
        if not self.save_before_continue():
            return
        p = C.ask_open(self, "Abrir arquivo", OPEN_FORMATS, self.start_dir())
        if p:
            self.open_path(p)

    def open_path(self, p):
        try:
            with open(p, "rb") as f:
                raw = f.read()
        except OSError as exc:
            C.message(self, "Não foi possível abrir o arquivo", str(exc), Gtk.MessageType.ERROR)
            return
        if b"\x00" in raw[:4096]:
            C.message(self, "Arquivo binário", "Este arquivo não parece ser de texto.", Gtk.MessageType.WARNING)
            return
        try:
            text, self.encoding = raw.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            text, self.encoding = raw.decode("latin-1"), "latin-1"
        self.undo.suspended = True
        self.set_text(text.replace("\r\n", "\n"))
        self.undo.suspended = False
        self.path = os.path.abspath(p)
        self.set_modified(False)
        self.undo.reset()
        self.update_title()

    def write(self, path):
        with open(path, "w", encoding=self.encoding, newline="\n") as f:
            f.write(self.get_text())

    def action_save(self):
        if not self.path:
            self.action_save_as()
            return
        try:
            self.write(self.path)
            self.set_modified(False)
        except OSError as exc:
            C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)

    def action_save_as(self):
        name = os.path.basename(self.path) if self.path else "Sem título.txt"
        path, _ext = C.ask_save(self, "Salvar como", name, SAVE_FORMATS, self.start_dir(), keep_any_ext=True)
        if not path:
            return
        try:
            self.write(path)
        except OSError as exc:
            C.message(self, "Erro ao salvar", str(exc), Gtk.MessageType.ERROR)
            return
        self.path = path
        self.set_modified(False)
        self.update_title()

    def about(self):
        C.about_dialog(self, "GVC NOTES", "gvc-notes", "GVC_Notes.png", "Bloco de notas simples e rápido do GVC WORK.")


def main():
    C.init_app("gvc-notes", "gvc-notes", "GVC_Notes.png")
    win = NotesWindow()
    files = C.argv_files()
    if files:
        win.open_path(files[0])
    C.run(win)


if __name__ == "__main__":
    main()
