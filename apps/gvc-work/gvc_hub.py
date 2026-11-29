#!/usr/bin/env python3
"""GVC WORK - lançador/instalador da suíte de produtividade do GVC OS.
Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
Abre, instala e remove cada app (independentes) e cria arquivos novos escolhendo o formato.
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_common as C  # noqa: E402
from gvc_common import Gtk, GLib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

# id, nome, descrição, ícone, tipo no "Novo arquivo", formatos [(rótulo, extensão)]
APPS = [
    ("docs", "GVC DOCS", "Editor de texto rico: fontes, alinhamento, imagens, PDF limpo.", "GVC_Docs.png", "Documento",
     [("GVC DOCS (.gvcdoc)", "gvcdoc"), ("Word (.docx)", "docx"), ("HTML (.html)", "html"), ("Texto (.txt)", "txt")]),
    ("sheets", "GVC SHEETS", "Planilha com fórmulas, bordas e .xlsx / .csv.", "GVC_Sheets.png", "Planilha",
     [("Excel (.xlsx)", "xlsx"), ("CSV (.csv)", "csv")]),
    ("slides", "GVC SLIDES", "Slides, modo apresentação, PPTX e PDF.", "GVC_Slides.png", "Apresentação",
     [("GVC SLIDES (.gvcslides)", "gvcslides"), ("PowerPoint (.pptx)", "pptx")]),
    ("pdf", "GVC PDF", "Leitor de PDF rápido: zoom, rotação e busca.", "GVC_PDF.png", None, []),
    ("notes", "GVC NOTES", "Bloco de notas para .txt, .md, .py, .sh, .json e configs.", "GVC_Notes.png", "Notas",
     [("Texto (.txt)", "txt"), ("Markdown (.md)", "md"), ("Python (.py)", "py"), ("Shell (.sh)", "sh"), ("JSON (.json)", "json")]),
]
NEW_TYPES = [a for a in APPS if a[4]]


# --------------------------------------------------------------------------- criação de arquivos vazios
def create_empty(path, ext):
    """Cria um arquivo vazio válido no formato escolhido."""
    title = os.path.splitext(os.path.basename(path))[0]
    if ext in ("gvcdoc", "html"):
        import gvc_docs
        with open(path, "w", encoding="utf-8") as f:
            f.write(gvc_docs.model_to_html([{"align": "left", "runs": []}], title))
    elif ext == "docx":
        import gvc_ooxml
        gvc_ooxml.write_docx(path, [{"align": "left", "runs": []}], title)
    elif ext == "xlsx":
        import openpyxl
        openpyxl.Workbook().save(path)
    elif ext in ("gvcslides", "pptx"):
        import gvc_slides
        font = "Liberation Sans"
        slides = [{"bg": "dark", "items": [gvc_slides.new_text(font, "Título da apresentação", 80, 170, 800, 110, 54, True, "center"),
                                           gvc_slides.new_text(font, "Subtítulo", 80, 300, 800, 60, 28, False, "center")]}]
        if ext == "pptx":
            gvc_slides.export_pptx(slides, path)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(gvc_slides.slides_to_json(slides))
    else:
        text = {"sh": "#!/usr/bin/env bash\n", "json": "{}\n"}.get(ext, "")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def unique_path(folder, name, ext):
    base = os.path.join(folder, f"{name}.{ext}")
    n = 2
    while os.path.exists(base):
        base = os.path.join(folder, f"{name} ({n}).{ext}")
        n += 1
    return base


# --------------------------------------------------------------------------- execução dos apps
def _win_exe(app_id):
    """No Windows (instalador) cada app é um gvc-<app>.exe ao lado do GVC WORK."""
    base = os.path.dirname(sys.executable) if C.FROZEN else HERE
    p = os.path.join(base, f"gvc-{app_id}.exe")
    return p if os.path.exists(p) else None


def launcher_cmd(app_id):
    if C.IS_WIN:
        exe = _win_exe(app_id)
        if exe:
            return [exe]
        mod = os.path.join(HERE, f"gvc_{app_id}.py")
        return [sys.executable, mod] if (not C.FROZEN and os.path.exists(mod)) else None
    exe = shutil.which(f"gvc-{app_id}")
    if exe:
        return [exe]
    mod = os.path.join(HERE, f"gvc_{app_id}.py")
    return [sys.executable, mod] if os.path.exists(mod) else None


def is_installed(app_id):
    if C.IS_WIN:
        return _win_exe(app_id) is not None
    return shutil.which(f"gvc-{app_id}") is not None or os.path.exists(f"/usr/share/applications/gvc-{app_id}.desktop")


def launch(app_id, files=()):
    cmd = launcher_cmd(app_id)
    if not cmd:
        return False
    if C.IS_WIN:
        subprocess.Popen(cmd + list(files), creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    else:
        subprocess.Popen(cmd + list(files), start_new_session=True)
    return True


def terminal_cmd():
    for t in ("gvc-comands", "foot", "xterm"):
        if shutil.which(t):
            return [t, "-e"] if t != "xterm" else [t, "-e"]
    return None


class Hub(Gtk.Window):
    def __init__(self):
        super().__init__(title="GVC WORK")
        self.set_default_size(820, 680)
        self.busy = False
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)

        head = Gtk.Box(spacing=14)
        head.set_border_width(16)
        pb = C.app_pixbuf("gvc-work", "GVC_Work.png", 96)
        if pb:
            head.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t = Gtk.Label(xalign=0)
        t.set_markup(f'<span size="x-large" weight="bold" foreground="{C.YELLOW}">GVC WORK</span>')
        sub = Gtk.Label(label="Suíte de produtividade do GVC OS: 5 aplicativos leves e independentes.", xalign=0)
        sub.get_style_context().add_class("gvc-muted")
        titles.pack_start(t, False, False, 0)
        titles.pack_start(sub, False, False, 0)
        head.pack_start(titles, True, True, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.theme_button = C.button(
            "Tema claro" if C.current_theme() == "dark" else "Tema escuro",
            icon="preferences-desktop-theme",
            handler=lambda w: self.toggle_theme())
        col.pack_start(self.theme_button, False, False, 0)
        col.pack_start(C.button("Novo arquivo...", handler=lambda w: self.new_file_dialog()), False, False, 0)
        row = Gtk.Box(spacing=4)
        if not C.IS_WIN:
            row.pack_start(C.button("Instalar tudo", handler=lambda w: self.setup("install", "all")), True, True, 0)
            row.pack_start(C.button("Remover tudo", handler=lambda w: self.setup("remove", "all")), True, True, 0)
            col.pack_start(row, False, False, 0)
        head.pack_start(col, False, False, 0)
        root.pack_start(head, False, False, 0)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.list.set_border_width(12)
        sw = Gtk.ScrolledWindow()
        sw.add(self.list)
        root.pack_start(sw, True, True, 0)

        foot = Gtk.Box(spacing=8)
        foot.get_style_context().add_class("gvc-status")
        self.foot_lab = Gtk.Label(xalign=0)
        self.foot_lab.set_markup(f"GVC WORK {C.VERSION}  |  Copyright (c) 2026 {C.AUTHOR} ({C.BRAND})  |  ")
        link = Gtk.LinkButton.new_with_label(C.INSTAGRAM, "instagram.com/gvc.dev")
        link.set_can_focus(False)
        foot.pack_start(self.foot_lab, False, False, 0)
        foot.pack_start(link, False, False, 0)
        foot.pack_end(C.button("Sobre", handler=lambda w: C.about_dialog(self, "GVC WORK", "gvc-work", "GVC_Work.png",
                                                                          "Suíte de produtividade do GVC OS.")), False, False, 0)
        root.pack_start(foot, False, False, 0)
        self.rebuild()

    def toggle_theme(self):
        theme = C.set_theme("toggle")
        self.theme_button.set_label("Tema claro" if theme == "dark" else "Tema escuro")

    def rebuild(self):
        for ch in self.list.get_children():
            self.list.remove(ch)
        for app_id, name, desc, icon, _t, _f in APPS:
            installed = is_installed(app_id)
            avail = launcher_cmd(app_id) is not None
            card = Gtk.Box(spacing=12)
            card.get_style_context().add_class("gvc-card")
            pb = C.app_pixbuf(f"gvc-{app_id}", icon, 56)
            if pb:
                card.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 4)
            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            n = Gtk.Label(xalign=0)
            n.set_markup(f'<b>{name}</b>  <span foreground="{C.YELLOW if installed else C.ORANGE}" size="small">'
                         f'{"instalado" if installed else "não instalado"}</span>')
            d = Gtk.Label(label=desc, xalign=0)
            d.set_line_wrap(True)
            d.get_style_context().add_class("gvc-muted")
            info.pack_start(n, False, False, 0)
            info.pack_start(d, False, False, 0)
            card.pack_start(info, True, True, 0)
            btns = Gtk.Box(spacing=4)
            ob = C.button("Abrir", handler=lambda w, a=app_id: self.open_app(a))
            ob.get_style_context().add_class("gvc-primary")
            ob.set_sensitive(avail)
            btns.pack_start(ob, False, False, 0)
            nb = C.button("Novo...", handler=lambda w, a=app_id: self.new_file_dialog(a))
            nb.set_sensitive(avail and bool(_t))
            btns.pack_start(nb, False, False, 0)
            if C.IS_WIN:  # no Windows instalar/remover é feito pelo instalador/desinstalador do Windows
                card.pack_start(btns, False, False, 4)
                self.list.pack_start(card, False, False, 0)
                continue
            action = "remove" if installed else "install"
            ib = C.button("Remover" if installed else "Instalar", handler=lambda w, a=app_id, ac=action: self.setup(ac, a))
            if installed:
                ib.get_style_context().add_class("gvc-danger")
            btns.pack_start(ib, False, False, 0)
            card.pack_start(btns, False, False, 4)
            self.list.pack_start(card, False, False, 0)
        self.list.show_all()

    def open_app(self, app_id):
        if not launch(app_id):
            C.message(self, "Aplicativo não encontrado", f"gvc-{app_id} não está instalado.", Gtk.MessageType.WARNING)

    # ------------------------------------------------------------------ instalar / remover
    def setup(self, action, target):
        if self.busy:
            return
        setup_bin = shutil.which("gvc-work-setup") or os.path.join(HERE, "..", "..", "tools", "gvc-work-setup")
        term = terminal_cmd()
        if not os.path.exists(setup_bin) or term is None:
            C.message(self, "Instalador indisponível", "gvc-work-setup ou o terminal GVC COMANDS não foi encontrado.", Gtk.MessageType.WARNING)
            return
        cmd = term + ["sh", "-c", f'sudo "{os.path.abspath(setup_bin)}" {action} {target}; echo; read -r -p "Pressione Enter para fechar..." _']
        self.busy = True
        proc = subprocess.Popen(cmd, start_new_session=True)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid, self.on_setup_done)

    def on_setup_done(self, _pid, _status):
        self.busy = False
        self.rebuild()

    # ------------------------------------------------------------------ novo arquivo
    def new_file_dialog(self, app_id=None):
        d = Gtk.Dialog(title="Novo arquivo", transient_for=self, modal=True)
        d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Criar e abrir", Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(8)
        box.set_border_width(14)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        box.add(grid)
        type_cb, fmt_cb = Gtk.ComboBoxText(), Gtk.ComboBoxText()
        for a in NEW_TYPES:
            type_cb.append(a[0], a[4])
        name_e = Gtk.Entry(text="Novo arquivo", activates_default=True)
        docs = next((p for p in (os.path.expanduser("~/Documentos"), os.path.expanduser("~/Documents")) if os.path.isdir(p)), "")
        folder = Gtk.FileChooserButton(title="Pasta", action=Gtk.FileChooserAction.SELECT_FOLDER)
        folder.set_current_folder(docs if os.path.isdir(docs) else os.path.expanduser("~"))

        def fill(_cb=None):
            fmt_cb.remove_all()
            app = next((a for a in NEW_TYPES if a[0] == type_cb.get_active_id()), NEW_TYPES[0])
            for lab, ext in app[5]:
                fmt_cb.append(ext, lab)
            fmt_cb.set_active(0)
            name_e.set_text({"docs": "Novo documento", "sheets": "Nova planilha", "slides": "Nova apresentação", "notes": "Nova nota"}[app[0]])

        type_cb.connect("changed", fill)
        for r, (lab, w) in enumerate((("Tipo:", type_cb), ("Formato:", fmt_cb), ("Nome:", name_e), ("Pasta:", folder))):
            grid.attach(Gtk.Label(label=lab, xalign=1), 0, r, 1, 1)
            w.set_hexpand(True)
            grid.attach(w, 1, r, 1, 1)
        type_cb.set_active_id(app_id if app_id in [a[0] for a in NEW_TYPES] else NEW_TYPES[0][0])
        note = Gtk.Label(label="Em qualquer app, Arquivo > Salvar como permite trocar o formato; PDF limpo em Exportar para PDF.", xalign=0)
        note.set_line_wrap(True)
        note.get_style_context().add_class("gvc-muted")
        box.add(note)
        d.set_default_response(Gtk.ResponseType.OK)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            app = next(a for a in NEW_TYPES if a[0] == type_cb.get_active_id())
            ext = fmt_cb.get_active_id()
            folder_path = folder.get_filename() or os.path.expanduser("~")
            name = "".join(ch for ch in name_e.get_text().strip() if ch not in '/\\').strip() or "Novo arquivo"
            path = unique_path(folder_path, name, ext)
            d.destroy()
            try:
                create_empty(path, ext)
            except Exception as exc:  # noqa: BLE001
                C.message(self, "Não foi possível criar o arquivo", str(exc), Gtk.MessageType.ERROR)
                return
            if not launch(app[0], [path]):
                C.message(self, "Arquivo criado", f"{path}\n\nO aplicativo gvc-{app[0]} não está instalado.")
        else:
            d.destroy()


def main():
    C.init_app("gvc-work", "gvc-work", "GVC_Work.png")
    C.run(Hub())


if __name__ == "__main__":
    main()
