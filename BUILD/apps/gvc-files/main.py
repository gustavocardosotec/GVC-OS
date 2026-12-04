#!/usr/bin/env python3
"""GVC Arquivos - compactador e extrator visual: .zip, .tar.gz, .7z e .rar."""
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import tkinter as tk
import zipfile
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-files"
SEVENZ = next((b for b in ("7zz", "7z", "7za", "7zr") if shutil.which(b)), None)
UNRAR = shutil.which("unrar") or shutil.which("unrar-free")
RAR = shutil.which("rar")


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def kind_of(path):
    p = path.lower()
    if p.endswith((".tar.gz", ".tgz")):
        return "tar.gz"
    if p.endswith((".tar.bz2", ".tbz2")):
        return "tar.bz2"
    if p.endswith((".tar.xz", ".txz")):
        return "tar.xz"
    if p.endswith(".tar"):
        return "tar"
    for e in ("zip", "7z", "rar"):
        if p.endswith("." + e):
            return e
    return None


def safe_join(base, name):
    dest = os.path.realpath(os.path.join(base, name))
    if not (dest == os.path.realpath(base) or dest.startswith(os.path.realpath(base) + os.sep)):
        raise ValueError(f"Caminho inseguro no arquivo: {name}")
    return dest


def expand(paths):
    """Retorna lista de (caminho_real, nome_no_arquivo)."""
    out = []
    for p in paths:
        base = os.path.dirname(p.rstrip("/"))
        if os.path.isdir(p):
            out.append((p, os.path.relpath(p, base)))
            for dp, dns, fns in os.walk(p):
                for n in dns + fns:
                    f = os.path.join(dp, n)
                    out.append((f, os.path.relpath(f, base)))
        else:
            out.append((p, os.path.relpath(p, base)))
    return out


def list_archive(path):
    k = kind_of(path)
    rows = []
    if k == "zip":
        with zipfile.ZipFile(path) as z:
            rows = [(i.filename, i.file_size, i.compress_size) for i in z.infolist()]
    elif k and k.startswith("tar"):
        with tarfile.open(path) as t:
            rows = [(m.name + ("/" if m.isdir() else ""), m.size, 0) for m in t.getmembers()]
    elif k in ("7z", "rar"):
        tool = SEVENZ or (UNRAR if k == "rar" else None)
        if not tool:
            raise RuntimeError("Instale 'p7zip-full' (7z/rar) ou 'unrar' para abrir este formato.")
        if tool == UNRAR:
            out = subprocess.run([tool, "lb", path], capture_output=True, text=True).stdout
            rows = [(l, 0, 0) for l in out.splitlines() if l]
        else:
            out = subprocess.run([tool, "l", "-slt", "-ba", path], capture_output=True, text=True).stdout
            cur = {}
            for l in out.splitlines() + [""]:
                if not l.strip():
                    if "Path" in cur:
                        rows.append((cur["Path"] + ("/" if cur.get("Folder") == "+" else ""),
                                     int(cur.get("Size") or 0), int(cur.get("Packed Size") or 0)))
                    cur = {}
                elif " = " in l:
                    a, b = l.split(" = ", 1)
                    cur[a] = b
    else:
        raise RuntimeError("Formato não reconhecido.")
    return rows


class Files:
    def __init__(self, initial_archive=None):
        self.root = T.setup("GVC Arquivos", 900, 640, (760, 520))
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"last_dir": os.path.expanduser("~")})
        self.sources = []
        self.arch = ""
        self._build()
        if initial_archive and os.path.isfile(initial_archive):
            self.open_archive(initial_archive)
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Files", "Compacte e extraia arquivos — ZIP, TAR.GZ, 7Z e RAR").pack(anchor="w", padx=20, pady=(16, 8))
        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        c, x = ttk.Frame(nb), ttk.Frame(nb)
        nb.add(c, text="  Compactar  ")
        nb.add(x, text="  Extrair / Abrir  ")

        # --- compactar ---
        bar = ttk.Frame(c)
        bar.pack(fill="x", padx=8, pady=10)
        T.Button(bar, "Adicionar arquivos", self.add_files, icon="＋", width=150).pack(side="left")
        T.Button(bar, "Adicionar pasta", self.add_dir, width=130).pack(side="left", padx=6)
        T.Button(bar, "Limpar", self.clear_src).pack(side="left")
        self.src = ttk.Treeview(c, columns=("size",), show="tree headings", height=10)
        self.src.heading("#0", text="Item")
        self.src.heading("size", text="Tamanho")
        self.src.column("size", width=100, anchor="e")
        self.src.pack(fill="both", expand=True, padx=8)
        opt = ttk.Frame(c)
        opt.pack(fill="x", padx=8, pady=10)
        ttk.Label(opt, text="Formato").grid(row=0, column=0, sticky="w")
        self.fmt = ttk.Combobox(opt, state="readonly", width=10, values=["zip", "tar.gz", "7z", "rar"])
        self.fmt.set("zip")
        self.fmt.grid(row=1, column=0, padx=(0, 12))
        ttk.Label(opt, text="Nível").grid(row=0, column=1, sticky="w")
        self.lvl = ttk.Combobox(opt, state="readonly", width=12, values=["Rápido", "Normal", "Máximo"])
        self.lvl.set("Normal")
        self.lvl.grid(row=1, column=1, padx=(0, 12))
        ttk.Label(opt, text="Senha (zip/7z/rar, opcional)").grid(row=0, column=2, sticky="w")
        self.pw = ttk.Entry(opt, show="•", width=24)
        self.pw.grid(row=1, column=2, padx=(0, 12))
        T.Button(opt, "Criar arquivo", self.compress, "primary", width=130).grid(row=1, column=3, padx=8)
        self.cprog = ttk.Progressbar(c, mode="indeterminate")
        self.cprog.pack(fill="x", padx=8)
        self.cmsg = ttk.Label(c, text="", style="Muted.TLabel")
        self.cmsg.pack(anchor="w", padx=8, pady=6)

        # --- extrair ---
        bar = ttk.Frame(x)
        bar.pack(fill="x", padx=8, pady=10)
        T.Button(bar, "Abrir arquivo...", self.open_archive, "primary", width=140).pack(side="left")
        self.alabel = ttk.Label(bar, text="Nenhum arquivo aberto", style="Muted.TLabel")
        self.alabel.pack(side="left", padx=12)
        self.lst = ttk.Treeview(x, columns=("size", "packed"), show="tree headings")
        self.lst.heading("#0", text="Conteúdo")
        self.lst.heading("size", text="Tamanho")
        self.lst.heading("packed", text="Compactado")
        self.lst.column("size", width=100, anchor="e")
        self.lst.column("packed", width=100, anchor="e")
        self.lst.pack(fill="both", expand=True, padx=8)
        ob = ttk.Frame(x)
        ob.pack(fill="x", padx=8, pady=10)
        ttk.Label(ob, text="Senha:").pack(side="left")
        self.xpw = ttk.Entry(ob, show="•", width=18)
        self.xpw.pack(side="left", padx=6)
        T.Button(ob, "Extrair para...", self.extract, "primary", width=130).pack(side="right")
        self.xprog = ttk.Progressbar(x, mode="indeterminate")
        self.xprog.pack(fill="x", padx=8)
        self.xmsg = ttk.Label(x, text="", style="Muted.TLabel")
        self.xmsg.pack(anchor="w", padx=8, pady=6)

    # ---------- compactar ----------
    def add_files(self):
        fs = filedialog.askopenfilenames(parent=self.root, initialdir=self.cfg["last_dir"])
        for f in fs:
            self.add_src(f)

    def add_dir(self):
        d = filedialog.askdirectory(parent=self.root, initialdir=self.cfg["last_dir"])
        if d:
            self.add_src(d)

    def add_src(self, p):
        if p in self.sources:
            return
        self.sources.append(p)
        self.cfg["last_dir"] = os.path.dirname(p)
        T.save_json(self.cfg_path, self.cfg)
        sz = sum(os.path.getsize(f) for f, _ in expand([p]) if os.path.isfile(f))
        self.src.insert("", "end", text=("📁 " if os.path.isdir(p) else "📄 ") + p, values=(human(sz),))

    def clear_src(self):
        self.sources.clear()
        self.src.delete(*self.src.get_children())

    def compress(self):
        if not self.sources:
            return self.cmsg.config(text="Adicione arquivos ou pastas.")
        fmt = self.fmt.get()
        out = filedialog.asksaveasfilename(parent=self.root, defaultextension="." + fmt,
                                           initialdir=self.cfg["last_dir"], initialfile="arquivo." + fmt)
        if not out:
            return
        if fmt in ("7z", "rar"):
            need = SEVENZ if fmt == "7z" else RAR
            if not need:
                return self.cmsg.config(text="Criar .rar exige o programa 'rar' (não-livre); use 7z ou zip." if fmt == "rar"
                                        else "Instale p7zip-full: sudo apt install p7zip-full")
        self.cprog.start(12)
        self.cmsg.config(text="Compactando...")
        lvl, pw = self.lvl.get(), self.pw.get()
        threading.Thread(target=self._compress, args=(out, fmt, lvl, pw), daemon=True).start()

    def _compress(self, out, fmt, lvl, pw):
        try:
            level = {"Rápido": 1, "Normal": 6, "Máximo": 9}[lvl]
            if fmt == "zip" and not pw:
                with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as z:
                    for f, n in expand(self.sources):
                        z.write(f, n)
            elif fmt == "tar.gz":
                with tarfile.open(out, "w:gz", compresslevel=level) as t:
                    for s in self.sources:
                        t.add(s, arcname=os.path.basename(s.rstrip("/")))
            else:
                self._external(out, fmt, level, pw)
            msg = f"✓ Criado: {out} ({human(os.path.getsize(out))})"
            T.sound("complete")
        except Exception as ex:
            msg = f"Erro: {ex}"
            T.sound("dialog-error")
        self.root.after(0, lambda: (self.cprog.stop(), self.cmsg.config(text=msg)))

    def _external(self, out, fmt, level, pw):
        if os.path.exists(out):
            os.remove(out)
        if fmt == "rar":
            cmd = [RAR, "a", f"-m{min(5, level // 2 + 1)}", "-ep1"] + ([f"-p{pw}"] if pw else []) + [out] + self.sources
        else:
            t = SEVENZ
            if not t:
                raise RuntimeError("Instale p7zip-full")
            cmd = [t, "a", f"-t{'zip' if fmt == 'zip' else '7z'}", f"-mx={level}"] + (
                [f"-p{pw}"] + (["-mhe=on"] if fmt == "7z" else []) if pw else []) + [out] + self.sources
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(p.stderr.strip() or p.stdout.strip()[-300:])

    # ---------- extrair ----------
    def open_archive(self, initial_archive=None):
        f = initial_archive or filedialog.askopenfilename(
            parent=self.root, initialdir=self.cfg["last_dir"],
            filetypes=[("Arquivos compactados", "*.zip *.tar *.tar.gz *.tgz *.tar.bz2 *.tar.xz *.7z *.rar"), ("Todos", "*")]
        )
        if not f:
            return
        self.cfg["last_dir"] = os.path.dirname(f)
        T.save_json(self.cfg_path, self.cfg)
        try:
            rows = list_archive(f)
        except Exception as ex:
            return self.xmsg.config(text=f"Erro ao abrir: {ex}")
        self.arch = f
        self.alabel.config(text=f"{os.path.basename(f)} — {len(rows)} itens")
        self.lst.delete(*self.lst.get_children())
        for n, s, p in rows[:5000]:
            self.lst.insert("", "end", text=("📁 " if n.endswith("/") else "📄 ") + n,
                            values=(human(s) if s else "", human(p) if p else ""))
        self.xmsg.config(text="")

    def extract(self):
        if not self.arch:
            return self.xmsg.config(text="Abra um arquivo primeiro.")
        d = filedialog.askdirectory(parent=self.root, initialdir=self.cfg["last_dir"], title="Extrair para")
        if not d:
            return
        self.xprog.start(12)
        self.xmsg.config(text="Extraindo...")
        threading.Thread(target=self._extract, args=(self.arch, d, self.xpw.get()), daemon=True).start()

    def _extract(self, arch, dest, pw):
        try:
            k = kind_of(arch)
            if k == "zip" and not SEVENZ or k == "zip":
                with zipfile.ZipFile(arch) as z:
                    for i in z.infolist():
                        safe_join(dest, i.filename)
                    z.extractall(dest, pwd=pw.encode() if pw else None)
            elif k and k.startswith("tar"):
                with tarfile.open(arch) as t:
                    for m in t.getmembers():
                        safe_join(dest, m.name)
                        if m.issym() or m.islnk():
                            safe_join(dest, os.path.join(os.path.dirname(m.name), m.linkname))
                    t.extractall(dest)
            else:
                tool = SEVENZ or UNRAR
                if not tool:
                    raise RuntimeError("Instale p7zip-full ou unrar.")
                cmd = ([tool, "x", "-y", f"-o{dest}"] + ([f"-p{pw}"] if pw else []) + [arch]) if tool == SEVENZ \
                    else [tool, "x", "-y"] + ([f"-p{pw}"] if pw else []) + [arch, dest + "/"]
                p = subprocess.run(cmd, capture_output=True, text=True)
                if p.returncode != 0:
                    raise RuntimeError(p.stderr.strip() or p.stdout.strip()[-300:])
            msg = f"✓ Extraído em {dest}"
            T.sound("complete")
        except RuntimeError as ex:
            msg = f"Erro: {ex}"
            T.sound("dialog-error")
        except Exception as ex:
            msg = f"Erro: {ex} (senha incorreta?)" if "password" in str(ex).lower() else f"Erro: {ex}"
            T.sound("dialog-error")
        self.root.after(0, lambda: (self.xprog.stop(), self.xmsg.config(text=msg)))


if __name__ == "__main__":
    Files(os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None)
