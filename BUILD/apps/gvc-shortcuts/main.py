#!/usr/bin/env python3
"""GVC Shortcuts - teclado virtual na tela (ABNT2) + mapa de caracteres especiais para copiar com 1 clique."""
import os
import shutil
import subprocess
import sys
import tkinter as tk
import unicodedata
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-shortcuts"
XDO = shutil.which("xdotool")

# (normal, shift, keysym do xdotool para a tecla física, largura)
ROWS = [
    [("'", '"', "apostrophe", 1), ("1", "!", "1", 1), ("2", "@", "2", 1), ("3", "#", "3", 1), ("4", "$", "4", 1), ("5", "%", "5", 1),
     ("6", "¨", "6", 1), ("7", "&", "7", 1), ("8", "*", "8", 1), ("9", "(", "9", 1), ("0", ")", "0", 1), ("-", "_", "minus", 1),
     ("=", "+", "equal", 1), ("⌫", "⌫", "BackSpace", 2)],
    [("Tab", "Tab", "Tab", 1.5), ("q", "Q", "q", 1), ("w", "W", "w", 1), ("e", "E", "e", 1), ("r", "R", "r", 1), ("t", "T", "t", 1),
     ("y", "Y", "y", 1), ("u", "U", "u", 1), ("i", "I", "i", 1), ("o", "O", "o", 1), ("p", "P", "p", 1), ("´", "`", "dead_acute", 1),
     ("[", "{", "bracketleft", 1), ("Enter", "Enter", "Return", 1.5)],
    [("Caps", "Caps", "CAPS", 1.8), ("a", "A", "a", 1), ("s", "S", "s", 1), ("d", "D", "d", 1), ("f", "F", "f", 1), ("g", "G", "g", 1),
     ("h", "H", "h", 1), ("j", "J", "j", 1), ("k", "K", "k", 1), ("l", "L", "l", 1), ("ç", "Ç", "ccedilla", 1), ("~", "^", "dead_tilde", 1),
     ("]", "}", "bracketright", 1), ("\\", "|", "backslash", 1.2)],
    [("Shift", "Shift", "SHIFT", 2.2), ("z", "Z", "z", 1), ("x", "X", "x", 1), ("c", "C", "c", 1), ("v", "V", "v", 1), ("b", "B", "b", 1),
     ("n", "N", "n", 1), ("m", "M", "m", 1), (",", "<", "comma", 1), (".", ">", "period", 1), (";", ":", "semicolon", 1), ("/", "?", "slash", 1),
     ("Shift", "Shift", "SHIFT", 2.2)],
    [("Ctrl", "Ctrl", "CTRL", 1.5), ("Alt", "Alt", "ALT", 1.5), ("Espaço", "Espaço", "space", 7), ("AltGr", "AltGr", "ISO_Level3_Shift", 1.5),
     ("←", "←", "Left", 1), ("↑", "↑", "Up", 1), ("↓", "↓", "Down", 1), ("→", "→", "Right", 1), ("Esc", "Esc", "Escape", 1.2)],
]

CHARS = {
    "Símbolos comuns": "© ® ™ § ¶ † ‡ • · … ‰ ′ ″ ° ¦ ¤ № ℗ ℠ ¡ ¿ « » “ ” ‘ ’ „ ‚ ‹ › – — ‐ ‑ ¬ ¯ ¨ ´ ` ^ ~ ¸".split(),
    "Moedas": "$ € £ ¥ ₹ ₽ ₩ ¢ ₿ ₪ ₫ ₺ ₴ ₦ ₱ ₡ ₲ ₵ ₭ ₮ ₸ ฿ ¤".split(),
    "Matemática": "± × ÷ ≠ ≈ ≡ ≤ ≥ < > ∞ √ ∛ ∑ ∏ ∫ ∂ ∆ ∇ ∈ ∉ ∪ ∩ ⊂ ⊃ ⊆ ⊇ ∧ ∨ ¬ ∀ ∃ ∅ ℕ ℤ ℚ ℝ ℂ π ° ′ ″ ½ ⅓ ¼ ¾ ⅔ ⅛ ² ³ ⁴ ⁿ ₀ ₁ ₂ ₃ ‰ ∝ ∠ ⊥ ∥ ≪ ≫".split(),
    "Setas": "← ↑ → ↓ ↔ ↕ ↖ ↗ ↘ ↙ ⇐ ⇑ ⇒ ⇓ ⇔ ⇕ ↩ ↪ ↺ ↻ ➔ ➜ ➤ ➥ ▲ ▼ ◀ ▶ ⏴ ⏵ ⏶ ⏷ ⟵ ⟶ ⟷".split(),
    "Grego": "α β γ δ ε ζ η θ ι κ λ μ ν ξ ο π ρ σ ς τ υ φ χ ψ ω Α Β Γ Δ Ε Ζ Η Θ Ι Κ Λ Μ Ν Ξ Ο Π Ρ Σ Τ Υ Φ Χ Ψ Ω".split(),
    "Latinos": "á à â ã ä å æ ç é è ê ë í ì î ï ñ ó ò ô õ ö ø œ ú ù û ü ý ÿ ß Á À Â Ã Ä Å Æ Ç É È Ê Ë Í Ì Î Ï Ñ Ó Ò Ô Õ Ö Ø Œ Ú Ù Û Ü Ý Ÿ ð þ Ð Þ ł Ł š Š ž Ž č Č ř Ř ő ű".split(),
    "Formas": "■ □ ▪ ▫ ● ○ ◉ ◌ ◆ ◇ ★ ☆ ✓ ✔ ✗ ✘ ✚ ✱ ✦ ✧ ♠ ♣ ♥ ♦ ♪ ♫ ☀ ☁ ☂ ☃ ☎ ✉ ✂ ⚠ ⚡ ☑ ☒ ⌘ ⌥ ⇧ ⌃ ⎋ ⏎ ⌫".split(),
    "Emojis": "😀 😁 😂 🤣 😊 😍 😘 😎 🤔 😅 😭 😡 👍 👎 👏 🙏 💪 🙌 ❤️ 💔 🔥 ✨ 🎉 🚀 ✅ ❌ ⭐ 💡 📌 📎 📅 📧 💻 📱 🔒 🔑 🌎 ☕ 🍕 🎵 🏠 ⏰ 🆗".split(),
}


class Shortcuts:
    def __init__(self):
        self.root = T.setup("GVC Shortcuts", 1020, 560, (860, 480))
        self.shift = self.caps = self.ctrl = self.alt = False
        self.target = None
        self.kb_buttons = []
        self.mods = {}
        self._build()
        self.poll_focus()
        self.root.mainloop()

    def _build(self):
        r = self.root
        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=14, pady=14)
        a, b = ttk.Frame(nb), ttk.Frame(nb)
        nb.add(a, text="  ⌨  Teclado virtual  ")
        nb.add(b, text="  Ω  Caracteres especiais  ")
        self.kb_ui(a)
        self.map_ui(b)

    # ---------- teclado ----------
    def kb_ui(self, p):
        self.status = ttk.Label(p, text="", style="Muted.TLabel")
        self.status.pack(anchor="w", padx=12, pady=(10, 4))
        self.preview = ttk.Entry(p, font=("Inter", 13))
        self.preview.pack(fill="x", padx=12, pady=(0, 10))
        self.hint = ttk.Label(p, text="", style="Muted.TLabel")
        wrap = tk.Frame(p, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=8)
        U = 56
        for ri, row in enumerate(ROWS):
            f = tk.Frame(wrap, bg=C["bg"])
            f.pack(pady=3)
            for k in row:
                norm, sh, sym, w = k
                b = T.Button(f, norm, lambda k=k: self.press(k), "ghost", width=int(U * w), height=46)
                b.pack(side="left", padx=2)
                self.kb_buttons.append((b, k))
                if sym in ("SHIFT", "CAPS", "CTRL", "ALT"):
                    self.mods.setdefault(sym, []).append(b)
        self.hint.pack(anchor="w", padx=12, pady=8)
        self.hint.config(text=("Clique no campo de texto da janela onde quer digitar; o teclado envia as teclas para ela." if XDO else
                               "Instale 'xdotool' (sudo apt install xdotool) para digitar em outras janelas. Por enquanto, o texto vai para o campo acima."))

    def poll_focus(self):
        """Memoriza a última janela ativa que não é o próprio teclado."""
        if XDO:
            try:
                out = subprocess.run([XDO, "getactivewindow"], capture_output=True, text=True, timeout=1).stdout.strip()
                own = hex(self.root.winfo_id())
                if out and int(out) != self.root.winfo_id() and not self.is_own(out):
                    self.target = out
                    self.status.config(text=f"Digitando na janela ativa (id {out})")
                elif self.target is None:
                    self.status.config(text="Aguardando uma janela de destino…")
            except Exception:
                pass
        self.root.after(400, self.poll_focus)

    def is_own(self, wid):
        try:
            out = subprocess.run([XDO, "getwindowpid", str(wid)], capture_output=True, text=True, timeout=1).stdout.strip()
            return out == str(os.getpid())
        except Exception:
            return False

    def refresh_keys(self):
        up = self.shift != self.caps
        for b, (norm, sh, sym, w) in self.kb_buttons:
            if sym in ("SHIFT", "CAPS", "CTRL", "ALT"):
                on = {"SHIFT": self.shift, "CAPS": self.caps, "CTRL": self.ctrl, "ALT": self.alt}[sym]
                b.kind = "primary" if on else "ghost"
            else:
                label = (sh if (self.shift if not norm.isalpha() else up) else norm)
                b.set_text(label)
                continue
            b._draw(False)

    def press(self, k):
        norm, sh, sym, w = k
        if sym == "SHIFT":
            self.shift = not self.shift
            return self.refresh_keys()
        if sym == "CAPS":
            self.caps = not self.caps
            return self.refresh_keys()
        if sym == "CTRL":
            self.ctrl = not self.ctrl
            return self.refresh_keys()
        if sym == "ALT":
            self.alt = not self.alt
            return self.refresh_keys()
        up = self.shift != self.caps if norm.isalpha() else self.shift
        char = sh if up else norm
        if XDO and self.target:
            mods = (["ctrl"] if self.ctrl else []) + (["alt"] if self.alt else []) + (["shift"] if self.shift and (self.ctrl or self.alt or len(norm) > 1) else [])
            if self.ctrl or self.alt or len(norm) > 1 or sym in ("space",):
                combo = "+".join(mods + [sym if sym not in ("space",) else "space"])
                self.send(["key", "--clearmodifiers", combo])
            else:
                self.send(["type", "--clearmodifiers", "--delay", "0", char])
        else:
            self.local_type(char, sym)
        if self.shift:
            self.shift = False
        self.ctrl = self.alt = False
        self.refresh_keys()

    def send(self, args):
        try:
            subprocess.run([XDO, "windowfocus", "--sync", self.target], timeout=2, capture_output=True)
            subprocess.run([XDO] + args, timeout=3, capture_output=True)
        except Exception as ex:
            self.status.config(text=f"Erro: {ex}")

    def local_type(self, char, sym):
        e = self.preview
        if sym == "BackSpace":
            s = e.get()
            e.delete(max(0, len(s) - 1), "end")
        elif sym == "Return":
            pass
        elif sym == "space":
            e.insert("end", " ")
        elif len(char) == 1 or char in ("Espaço",):
            e.insert("end", char)

    # ---------- caracteres ----------
    def map_ui(self, p):
        top = ttk.Frame(p)
        top.pack(fill="x", padx=12, pady=10)
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.render_chars())
        ttk.Entry(top, textvariable=self.q, width=30).pack(side="left")
        ttk.Label(top, text="buscar por nome (ex.: seta, euro, copyright, grego)", style="Muted.TLabel").pack(side="left", padx=10)
        self.sel = tk.StringVar()
        self.out = ttk.Entry(top, textvariable=self.sel, width=22, font=("Inter", 13))
        T.Button(top, "Copiar texto", self.copy_sel, "primary", width=100, height=28).pack(side="right")
        self.out.pack(side="right", padx=6)
        ttk.Label(top, text="Seleção:", style="Muted.TLabel").pack(side="right")
        body = ttk.Frame(p)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.catlb = T.listbox(body, width=18, exportselection=False)
        self.catlb.pack(side="left", fill="y", padx=(0, 10))
        for c in CHARS:
            self.catlb.insert("end", "  " + c)
        self.catlb.selection_set(0)
        self.catlb.bind("<<ListboxSelect>>", lambda e: self.render_chars())
        self.cv = tk.Canvas(body, bg=C["bg"], highlightthickness=0)
        sb = ttk.Scrollbar(body, command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.render_chars())
        self.cv.bind("<Button-4>", lambda e: self.cv.yview_scroll(-2, "units"))
        self.cv.bind("<Button-5>", lambda e: self.cv.yview_scroll(2, "units"))
        self.name_l = ttk.Label(p, text="", style="Muted.TLabel")
        self.name_l.pack(anchor="w", padx=14, pady=(0, 8))

    def search_all(self, q):
        q = q.lower().strip()
        res = []
        for lst in CHARS.values():
            for ch in lst:
                try:
                    nm = unicodedata.name(ch[0], "").lower()
                except Exception:
                    nm = ""
                if q in nm or q in ch:
                    res.append(ch)
        syn = {"seta": "arrow", "euro": "euro", "grego": "greek", "copyright": "copyright", "estrela": "star", "coração": "heart", "raiz": "root"}
        if not res and q in syn:
            return self.search_all(syn[q])
        return list(dict.fromkeys(res))

    def render_chars(self):
        c = self.cv
        c.delete("all")
        q = self.q.get()
        if q.strip():
            chars = self.search_all(q)
        else:
            s = self.catlb.curselection()
            chars = CHARS[list(CHARS)[s[0] if s else 0]]
        w = max(c.winfo_width(), 200)
        cols = max(1, w // 56)
        for i, ch in enumerate(chars):
            x, y = (i % cols) * 56 + 4, (i // cols) * 56 + 4
            tag = f"c{i}"
            c.create_rectangle(x, y, x + 50, y + 50, fill=C["surface"], outline=C["border"], tags=(tag, "cell"))
            c.create_text(x + 25, y + 25, text=ch, fill=C["fg"], font=("Noto Sans Symbols2", 18) if False else ("Inter", 18), tags=(tag,))
            c.tag_bind(tag, "<Button-1>", lambda e, ch=ch: self.pick(ch))
            c.tag_bind(tag, "<Enter>", lambda e, ch=ch, t=tag: (c.itemconfig(t + "&&cell", fill=C["hover"]) if False else None, self.name(ch)))
        c.configure(scrollregion=(0, 0, w, ((len(chars) + cols - 1) // cols) * 56 + 8))
        if q.strip() and not chars:
            c.create_text(w / 2, 60, text="Nada encontrado", fill=C["muted"])

    def name(self, ch):
        try:
            self.name_l.config(text=f"{ch}   U+{ord(ch[0]):04X}   {unicodedata.name(ch[0], '').title()}")
        except Exception:
            pass

    def pick(self, ch):
        self.sel.set(self.sel.get() + ch)
        self.root.clipboard_clear()
        self.root.clipboard_append(ch)
        self.root.update()
        T.toast(self.root, f"“{ch}” copiado")

    def copy_sel(self):
        t = self.sel.get()
        if t:
            self.root.clipboard_clear()
            self.root.clipboard_append(t)
            self.root.update()
            T.toast(self.root, "Texto copiado")


if __name__ == "__main__":
    Shortcuts()
