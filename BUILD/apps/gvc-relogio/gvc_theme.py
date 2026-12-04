"""GVC OS - tema compartilhado (Tkinter puro, sem dependências extras).
Cada app carrega uma cópia local deste arquivo para manter isolamento total."""
import json
import os
import subprocess
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.expanduser("~/.local/share/gvc-os/settings.json")

DARK = dict(bg="#111622", surface="#1A2234", border="#2A354D", fg="#F3F6FC",
            muted="#8B97B1", accent="#2563EB", accent_h="#3B77F0", hover="#232E46",
            danger="#DC2626", ok="#22C55E", warn="#F59E0B", input="#0E1320")
LIGHT = dict(bg="#F5F6FA", surface="#FFFFFF", border="#D8DCE6", fg="#161B28",
             muted="#6B7388", accent="#2563EB", accent_h="#1D4FD0", hover="#E9ECF4",
             danger="#DC2626", ok="#16A34A", warn="#D97706", input="#FFFFFF")

FONT = ("Inter", 10)
FONT_B = ("Inter", 10, "bold")
FONT_H = ("Inter", 15, "bold")
FONT_S = ("Inter", 9)
MONO = ("DejaVu Sans Mono", 10)


def _mode():
    env = os.environ.get("GVC_THEME")
    if env in ("dark", "light"):
        return env
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            m = json.load(f).get("theme", "dark")
            return m if m in ("dark", "light") else "dark"
    except Exception:
        return "dark"


MODE = _mode()
C = dict(DARK if MODE == "dark" else LIGHT)


def data_dir(app):
    p = os.path.expanduser(f"~/.local/share/gvc-os/{app}")
    os.makedirs(p, exist_ok=True)
    return p


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def setup(title, w=900, h=620, minsize=(520, 380)):
    """Cria a janela raiz já estilizada com o ícone do app."""
    root = tk.Tk()
    root.title(title)
    root.geometry(f"{w}x{h}")
    root.minsize(*minsize)
    root.configure(bg=C["bg"])
    try:
        root._icon = tk.PhotoImage(file=os.path.join(HERE, "icon.png"))
        root.iconphoto(True, root._icon)
    except Exception:
        pass
    root.option_add("*Font", FONT)
    root.option_add("*TCombobox*Listbox.background", C["surface"])
    root.option_add("*TCombobox*Listbox.foreground", C["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", C["accent"])
    style(root)
    return root


def style(root):
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=C["bg"], foreground=C["fg"], fieldbackground=C["input"],
                bordercolor=C["border"], lightcolor=C["border"], darkcolor=C["border"],
                troughcolor=C["bg"], font=FONT)
    s.configure("TFrame", background=C["bg"])
    s.configure("Card.TFrame", background=C["surface"])
    s.configure("TLabel", background=C["bg"], foreground=C["fg"])
    s.configure("Card.TLabel", background=C["surface"])
    s.configure("Muted.TLabel", foreground=C["muted"], font=FONT_S)
    s.configure("H.TLabel", font=FONT_H)
    s.configure("TEntry", padding=6, fieldbackground=C["input"], foreground=C["fg"],
                insertcolor=C["fg"], bordercolor=C["border"])
    s.map("TEntry", bordercolor=[("focus", C["accent"])])
    s.configure("TCombobox", padding=5, fieldbackground=C["input"], background=C["surface"],
                foreground=C["fg"], arrowcolor=C["muted"], bordercolor=C["border"])
    s.map("TCombobox", fieldbackground=[("readonly", C["input"])],
          foreground=[("readonly", C["fg"])])
    s.configure("TCheckbutton", background=C["bg"], foreground=C["fg"])
    s.map("TCheckbutton", background=[("active", C["bg"])])
    s.configure("TRadiobutton", background=C["bg"], foreground=C["fg"])
    s.configure("TSpinbox", fieldbackground=C["input"], foreground=C["fg"], padding=4)
    s.configure("Treeview", background=C["surface"], fieldbackground=C["surface"],
                foreground=C["fg"], rowheight=28, borderwidth=0)
    s.configure("Treeview.Heading", background=C["bg"], foreground=C["muted"],
                relief="flat", font=FONT_B, padding=6)
    s.map("Treeview", background=[("selected", C["accent"])],
          foreground=[("selected", "#FFFFFF")])
    s.map("Treeview.Heading", background=[("active", C["hover"])])
    for o in ("Vertical", "Horizontal"):
        s.configure(f"{o}.TScrollbar", background=C["border"], troughcolor=C["bg"],
                    arrowcolor=C["muted"], bordercolor=C["bg"], relief="flat")
    s.configure("Horizontal.TProgressbar", background=C["accent"], troughcolor=C["border"],
                bordercolor=C["bg"], lightcolor=C["accent"], darkcolor=C["accent"])
    s.configure("TNotebook", background=C["bg"], borderwidth=0)
    s.configure("TNotebook.Tab", background=C["bg"], foreground=C["muted"], padding=(14, 7))
    s.map("TNotebook.Tab", background=[("selected", C["surface"])],
          foreground=[("selected", C["fg"])])


def rounded_rect(cv, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


class Button(tk.Canvas):
    """Botão arredondado com hover. kind: primary | ghost | danger."""

    def __init__(self, master, text, command=None, kind="ghost", width=None, height=32, icon=""):
        self.kind, self.cmd, self.label = kind, command, (icon + " " + text).strip()
        w = width or max(70, len(self.label) * 8 + 28)
        super().__init__(master, width=w, height=height, highlightthickness=0, bd=0,
                         bg=master.cget("bg") if "bg" in master.keys() else C["bg"],
                         cursor="hand2")
        self.w, self.h = w, height
        self.bind("<Enter>", lambda e: self._draw(True))
        self.bind("<Leave>", lambda e: self._draw(False))
        self.bind("<ButtonRelease-1>", self._click)
        self._draw(False)

    def _colors(self, hover):
        if self.kind == "primary":
            return (C["accent_h"] if hover else C["accent"]), C["accent"], "#FFFFFF"
        if self.kind == "danger":
            return (C["danger"] if hover else C["surface"]), C["danger"], \
                   ("#FFFFFF" if hover else C["danger"])
        return (C["hover"] if hover else C["surface"]), C["border"], C["fg"]

    def _draw(self, hover):
        self.delete("all")
        bg, br, fg = self._colors(hover)
        rounded_rect(self, 1, 1, self.w - 1, self.h - 1, 9, fill=bg, outline=br)
        self.create_text(self.w / 2, self.h / 2, text=self.label, fill=fg, font=FONT_B)

    def _click(self, e):
        if 0 <= e.x <= self.w and 0 <= e.y <= self.h and self.cmd:
            self.cmd()

    def set_text(self, text):
        self.label = text
        self._draw(False)


def header(parent, title, subtitle=""):
    f = ttk.Frame(parent)
    ttk.Label(f, text=title, style="H.TLabel").pack(anchor="w")
    if subtitle:
        ttk.Label(f, text=subtitle, style="Muted.TLabel").pack(anchor="w")
    return f


def text_widget(parent, **kw):
    t = tk.Text(parent, bg=C["input"], fg=C["fg"], insertbackground=C["fg"], relief="flat",
                highlightthickness=1, highlightbackground=C["border"],
                highlightcolor=C["accent"], padx=8, pady=6, wrap="word", font=FONT, **kw)
    return t


def listbox(parent, **kw):
    return tk.Listbox(parent, bg=C["surface"], fg=C["fg"], selectbackground=C["accent"],
                      selectforeground="#FFFFFF", relief="flat", highlightthickness=0,
                      activestyle="none", font=FONT, **kw)


def toast(root, msg, ms=1600):
    t = tk.Toplevel(root)
    t.overrideredirect(True)
    t.configure(bg=C["border"])
    tk.Label(t, text=msg, bg=C["surface"], fg=C["fg"], padx=16, pady=8, font=FONT).pack(padx=1, pady=1)
    root.update_idletasks()
    x = root.winfo_rootx() + (root.winfo_width() - t.winfo_reqwidth()) // 2
    y = root.winfo_rooty() + root.winfo_height() - 70
    t.geometry(f"+{x}+{y}")
    t.after(ms, t.destroy)


def sound(name):
    """Toca um som do sistema (gvc-sound). Nunca falha nem trava: sem som ou sem a ferramenta, não faz nada."""
    try:
        subprocess.Popen(["gvc-sound", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def confirm(root, title, msg):
    from tkinter import messagebox
    sound("dialog-information")
    return messagebox.askyesno(title, msg, parent=root)
