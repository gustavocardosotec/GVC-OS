#!/usr/bin/env python3
"""GVC Calculadora - Padrão, Científica e Conversor de Unidades."""
import ast
import math
import operator as op
import os
import sys
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-calculadora"

# ---------- avaliador seguro ----------
BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
       ast.Pow: op.pow, ast.Mod: op.mod, ast.FloorDiv: op.floordiv}
UN = {ast.USub: op.neg, ast.UAdd: op.pos}
FUNCS = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin, "acos": math.acos,
         "atan": math.atan, "log": math.log10, "ln": math.log, "sqrt": math.sqrt, "abs": abs,
         "fact": lambda x: math.factorial(int(x)), "exp": math.exp}
CONST = {"pi": math.pi, "e": math.e}


def safe_eval(expr, deg=True):
    def conv(f, name):
        if deg and name in ("sin", "cos", "tan"):
            return lambda x: f(math.radians(x))
        if deg and name in ("asin", "acos", "atan"):
            return lambda x: math.degrees(f(x))
        return f

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 1000:
                raise ValueError("expoente grande")
            return BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in UN:
            return UN[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in CONST:
            return CONST[n.id]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and len(n.args) == 1:
            return conv(FUNCS[n.func.id], n.func.id)(ev(n.args[0]))
        raise ValueError("expressão inválida")

    e = expr.replace("×", "*").replace("÷", "/").replace("^", "**").replace("−", "-").replace(",", ".")
    e = e.replace("π", "pi").replace("√", "sqrt").replace("%", "/100")
    return ev(ast.parse(e, mode="eval"))


def fmt(v):
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return f"{v:.12g}"
    return str(v)


# ---------- conversor ----------
UNITS = {
    "Comprimento": {"m": 1, "km": 1000, "cm": .01, "mm": .001, "mi": 1609.344, "yd": .9144, "ft": .3048, "in": .0254},
    "Massa": {"kg": 1, "g": .001, "mg": 1e-6, "t": 1000, "lb": .45359237, "oz": .028349523125},
    "Dados": {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4, "bit": .125},
    "Tensão": {"V": 1, "mV": .001, "kV": 1000, "µV": 1e-6},
    "Corrente": {"A": 1, "mA": .001, "µA": 1e-6, "kA": 1000},
    "Resistência": {"Ω": 1, "kΩ": 1000, "MΩ": 1e6, "mΩ": .001},
    "Potência": {"W": 1, "mW": .001, "kW": 1000, "MW": 1e6, "cv": 735.49875, "hp": 745.69987},
    "Temperatura": {"°C": 0, "°F": 0, "K": 0},
}


def convert(cat, v, a, b):
    if cat == "Temperatura":
        c = v if a == "°C" else (v - 32) * 5 / 9 if a == "°F" else v - 273.15
        return c if b == "°C" else c * 9 / 5 + 32 if b == "°F" else c + 273.15
    return v * UNITS[cat][a] / UNITS[cat][b]


class Calc:
    def __init__(self):
        self.root = T.setup("GVC Calculadora", 400, 640, (360, 560))
        self.expr = ""
        self.deg = True
        self.hist = []
        self.mode = "Padrão"
        self._build()
        self.root.bind("<Key>", self.key)
        self.show("Padrão")

    def _build(self):
        r = self.root
        seg = ttk.Frame(r)
        seg.pack(fill="x", padx=14, pady=(12, 6))
        self.seg = {}
        for m in ("Padrão", "Científica", "Conversor"):
            b = T.Button(seg, m, lambda m=m: self.show(m), "ghost", width=112)
            b.pack(side="left", padx=2)
            self.seg[m] = b
        self.body = ttk.Frame(r)
        self.body.pack(fill="both", expand=True)

    def show(self, m):
        self.mode = m
        for k, b in self.seg.items():
            b.kind = "primary" if k == m else "ghost"
            b._draw(False)
        for w in self.body.winfo_children():
            w.destroy()
        {"Padrão": self.calc_ui, "Científica": self.calc_ui, "Conversor": self.conv_ui}[m]()
        w = {"Padrão": 400, "Científica": 520, "Conversor": 440}[m]
        self.root.geometry(f"{w}x{640 if m != 'Conversor' else 520}")

    # ----- calculadora -----
    def calc_ui(self):
        b = self.body
        disp = tk.Frame(b, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        disp.pack(fill="x", padx=14, pady=8)
        self.l_expr = tk.Label(disp, text="", bg=C["surface"], fg=C["muted"], anchor="e", font=("Inter", 11))
        self.l_expr.pack(fill="x", padx=12, pady=(10, 0))
        self.l_res = tk.Label(disp, text="0", bg=C["surface"], fg=C["fg"], anchor="e", font=("Inter", 30, "bold"))
        self.l_res.pack(fill="x", padx=12, pady=(0, 10))
        grid = ttk.Frame(b)
        grid.pack(fill="both", expand=True, padx=12, pady=4)
        sci = [["sin(", "cos(", "tan(", "π", "e"], ["asin(", "acos(", "atan(", "ln(", "log("],
               ["√(", "^", "!", "(", ")"], ["DEG", "abs(", "exp(", "Ans", "⌫"]]
        std = [["C", "(", ")", "÷"], ["7", "8", "9", "×"], ["4", "5", "6", "−"],
               ["1", "2", "3", "+"], ["±", "0", ",", "="]]
        rows = (sci if self.mode == "Científica" else []) + std
        if self.mode == "Científica":
            std_cols = 5
        else:
            std_cols = 4
        for ri, row in enumerate(rows):
            grid.rowconfigure(ri, weight=1)
            for ci, k in enumerate(row):
                grid.columnconfigure(ci, weight=1)
                isop = k in "÷×−+=" and len(k) == 1
                kind = "primary" if k == "=" else "ghost"
                if k == "C":
                    kind = "danger"
                lab = ("DEG" if self.deg else "RAD") if k == "DEG" else k
                bt = T.Button(grid, lab, lambda k=k: self.press(k), kind, width=60, height=44)
                if isop and k != "=":
                    bt.kind = "ghost"
                bt.grid(row=ri, column=ci, padx=3, pady=3, sticky="nsew")
        self.hist_lb = tk.Label(b, text="", bg=C["bg"], fg=C["muted"], font=T.FONT_S, justify="right", anchor="e")
        self.hist_lb.pack(fill="x", padx=16, pady=(0, 8))
        self.refresh()

    def refresh(self):
        self.l_expr.config(text=self.expr)
        self.hist_lb.config(text="\n".join(self.hist[-3:]))

    def press(self, k):
        if k == "C":
            self.expr = ""
            self.l_res.config(text="0")
        elif k == "⌫":
            self.expr = self.expr[:-1]
        elif k == "=":
            self.evaluate()
        elif k == "±":
            self.expr = f"-({self.expr})" if self.expr else "-"
        elif k == "DEG":
            self.deg = not self.deg
            self.show(self.mode)
            return
        elif k == "Ans":
            self.expr += self.last if hasattr(self, "last") else ""
        elif k == "!":
            self.expr += "!"
        else:
            self.expr += k
        self.refresh()
        if k not in ("=", "C"):
            self.live()

    def prep(self):
        import re
        e = re.sub(r"(\d+(?:[.,]\d+)?)!", r"fact(\1)", self.expr)
        e = re.sub(r"\)!", ")", e)
        return e + ")" * (e.count("(") - e.count(")"))

    def live(self):
        try:
            self.l_res.config(text=fmt(safe_eval(self.prep(), self.deg)), fg=C["fg"])
        except Exception:
            pass

    def evaluate(self):
        if not self.expr:
            return
        try:
            v = fmt(safe_eval(self.prep(), self.deg))
            self.hist.append(f"{self.expr} = {v}")
            self.last = v
            self.l_res.config(text=v, fg=C["fg"])
            self.expr = v
        except ZeroDivisionError:
            self.l_res.config(text="Divisão por zero", fg=C["danger"])
        except Exception:
            self.l_res.config(text="Erro", fg=C["danger"])

    def key(self, e):
        if self.mode == "Conversor" or isinstance(self.root.focus_get(), (ttk.Entry, ttk.Combobox)):
            return
        k = e.char
        m = {"*": "×", "/": "÷", "-": "−", "\r": "=", "\x08": "⌫", "\x7f": "C", ".": ","}
        if e.keysym in ("Return", "KP_Enter"):
            k = "="
        elif e.keysym == "BackSpace":
            k = "⌫"
        elif e.keysym == "Escape":
            k = "C"
        elif k in m:
            k = m[k]
        if k and (k in "0123456789+−×÷=,()^C⌫" ):
            self.press(k)

    # ----- conversor -----
    def conv_ui(self):
        b = self.body
        ttk.Label(b, text="Conversor de Unidades", style="H.TLabel").pack(anchor="w", padx=18, pady=(10, 10))
        self.cat = ttk.Combobox(b, values=list(UNITS), state="readonly")
        self.cat.set("Comprimento")
        self.cat.pack(fill="x", padx=18)
        self.cat.bind("<<ComboboxSelected>>", self.cat_change)
        f = ttk.Frame(b)
        f.pack(fill="x", padx=18, pady=16)
        f.columnconfigure((0, 2), weight=1)
        self.v_in = tk.StringVar(value="1")
        self.v_out = tk.StringVar()
        ttk.Entry(f, textvariable=self.v_in, font=("Inter", 16)).grid(row=0, column=0, sticky="ew")
        ttk.Label(f, text="⇄", font=("Inter", 16)).grid(row=0, column=1, padx=10)
        ttk.Entry(f, textvariable=self.v_out, font=("Inter", 16), state="readonly").grid(row=0, column=2, sticky="ew")
        self.u_a, self.u_b = ttk.Combobox(f, state="readonly"), ttk.Combobox(f, state="readonly")
        self.u_a.grid(row=1, column=0, sticky="ew", pady=8)
        self.u_b.grid(row=1, column=2, sticky="ew", pady=8)
        for w in (self.u_a, self.u_b):
            w.bind("<<ComboboxSelected>>", lambda e: self.do_conv())
        self.v_in.trace_add("write", lambda *a: self.do_conv())
        T.Button(b, "Trocar unidades", self.swap).pack(pady=6)
        self.hint = ttk.Label(b, text="", style="Muted.TLabel")
        self.hint.pack(pady=10)
        self.cat_change()

    def cat_change(self, e=None):
        us = list(UNITS[self.cat.get()])
        self.u_a["values"] = self.u_b["values"] = us
        self.u_a.set(us[0])
        self.u_b.set(us[1])
        self.do_conv()

    def swap(self):
        a, b = self.u_a.get(), self.u_b.get()
        self.u_a.set(b)
        self.u_b.set(a)
        self.do_conv()

    def do_conv(self):
        try:
            v = float(self.v_in.get().replace(",", "."))
            self.v_out.set(fmt(round(convert(self.cat.get(), v, self.u_a.get(), self.u_b.get()), 10)))
            self.hint.config(text="")
        except ValueError:
            self.v_out.set("")
            self.hint.config(text="Digite um número válido")


if __name__ == "__main__":
    Calc().root.mainloop()
