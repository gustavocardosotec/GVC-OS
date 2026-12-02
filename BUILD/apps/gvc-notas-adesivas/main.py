#!/usr/bin/env python3
"""GVC Notas Adesivas - notas flutuantes e coloridas com salvamento automático."""
import os
import sys
import time
import tkinter as tk
import uuid
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-notas-adesivas"
COLORS = {  # nome: (fundo, barra, texto)
    "Amarelo": ("#FFF3A8", "#F5E27A", "#3B3300"), "Rosa": ("#FFD1DC", "#F6B0C3", "#4A1A27"),
    "Azul": ("#CDE4FF", "#A9CBF5", "#10305A"), "Verde": ("#D3F2C8", "#B1E0A2", "#173A0E"),
    "Roxo": ("#E4D4FF", "#CDB4F5", "#2C1A55"), "Laranja": ("#FFDDB5", "#F5C28A", "#4D2B00"),
    "Grafite": ("#2B3248", "#38405A", "#F3F6FC"),
}


class Note:
    def __init__(self, app, data):
        self.app, self.d = app, data
        bg, bar, fg = COLORS[data["color"]]
        w = self.w = tk.Toplevel(app.root)
        w.title("Nota")
        w.geometry(f"{data['w']}x{data['h']}+{data['x']}+{data['y']}")
        w.minsize(180, 140)
        w.configure(bg=bg)
        try:
            w.attributes("-topmost", data.get("top", False))
        except tk.TclError:
            pass
        self.bar = tk.Frame(w, bg=bar)
        self.bar.pack(fill="x")
        self.btn(self.bar, "＋", app.new_note)
        self.btn(self.bar, "✕", self.delete, side="right")
        self.pin = self.btn(self.bar, "📌" if data.get("top") else "📍", self.toggle_top, side="right")
        self.dots = tk.Frame(self.bar, bg=bar)
        self.dots.pack(side="left", padx=8)
        for name, (cbg, _, _) in COLORS.items():
            dot = tk.Label(self.dots, text="●", bg=bar, fg=cbg if name != "Grafite" else "#5A6488", font=("Inter", 11), cursor="hand2")
            dot.pack(side="left")
            dot.bind("<Button-1>", lambda e, n=name: self.set_color(n))
        self.text = tk.Text(w, bg=bg, fg=fg, insertbackground=fg, relief="flat", wrap="word", font=("Inter", 12),
                            padx=12, pady=8, highlightthickness=0, undo=True, selectbackground=bar)
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", data["text"])
        self.text.bind("<KeyRelease>", lambda e: self.schedule())
        w.bind("<Configure>", lambda e: self.schedule() if e.widget is w else None)
        w.protocol("WM_DELETE_WINDOW", self.delete)
        self.job = None

    def btn(self, parent, text, cmd, side="left"):
        b = tk.Label(parent, text=text, bg=parent["bg"], fg=COLORS[self.d["color"]][2],
                     font=("Inter", 12), cursor="hand2", padx=6, pady=3)
        b.pack(side=side)
        b.bind("<Button-1>", lambda e: cmd())
        return b

    def schedule(self):
        if self.job:
            self.w.after_cancel(self.job)
        self.job = self.w.after(500, self.save)

    def save(self):
        self.job = None
        try:
            self.d.update(text=self.text.get("1.0", "end-1c"), x=self.w.winfo_x(), y=self.w.winfo_y(),
                          w=self.w.winfo_width(), h=self.w.winfo_height())
        except tk.TclError:
            return
        self.app.save()

    def set_color(self, name):
        bg, bar, fg = COLORS[name]
        self.d["color"] = name
        for wd, col in ((self.w, bg), (self.text, bg), (self.bar, bar), (self.dots, bar)):
            wd.configure(bg=col)
        self.text.configure(fg=fg, insertbackground=fg, selectbackground=bar)
        for b in list(self.bar.winfo_children()):
            if isinstance(b, tk.Label):
                b.configure(bg=bar)
        for d in self.dots.winfo_children():
            d.configure(bg=bar)
        self.save()

    def toggle_top(self):
        self.d["top"] = not self.d.get("top", False)
        self.w.attributes("-topmost", self.d["top"])
        self.pin.config(text="📌" if self.d["top"] else "📍")
        self.save()

    def delete(self):
        if self.text.get("1.0", "end-1c").strip() and not messagebox.askyesno("Excluir nota", "Excluir esta nota?", parent=self.w):
            return
        self.w.destroy()
        self.app.remove(self)


class Notas:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        T.style(self.root)
        try:
            self.root._icon = tk.PhotoImage(file=os.path.join(T.HERE, "icon.png"))
            self.root.iconphoto(True, self.root._icon)
        except Exception:
            pass
        self.path = os.path.join(T.data_dir(APP), "notes.json")
        self.data = T.load_json(self.path, [])
        self.notes = []
        for d in self.data:
            self.notes.append(Note(self, d))
        if not self.notes:
            self.new_note()
        self.root.mainloop()

    def new_note(self):
        n = len(self.notes)
        colors = list(COLORS)
        d = dict(id=uuid.uuid4().hex, text="", color=colors[n % 6], x=120 + 30 * (n % 8), y=100 + 30 * (n % 8), w=260, h=260, top=False)
        self.data.append(d)
        note = Note(self, d)
        self.notes.append(note)
        note.text.focus()
        self.save()

    def remove(self, note):
        self.notes.remove(note)
        if note.d in self.data:
            self.data.remove(note.d)
        self.save()
        if not self.notes:
            self.root.destroy()

    def save(self):
        T.save_json(self.path, self.data)


if __name__ == "__main__":
    Notas()
