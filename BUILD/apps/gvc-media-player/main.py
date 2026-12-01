#!/usr/bin/env python3
"""GVC Media Player - reprodutor de áudio/vídeo com playlist (backend mpv; fallback ffplay)."""
import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-media-player"
EXTS = (".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a", ".aac", ".wma", ".mp4", ".mkv", ".avi", ".mov",
        ".webm", ".flv", ".wmv", ".mpg", ".mpeg", ".m4v", ".3gp")
MPV, FFPLAY, FFPROBE = shutil.which("mpv"), shutil.which("ffplay"), shutil.which("ffprobe")


def fmt_t(s):
    s = max(0, int(s or 0))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


class MpvBackend:
    """Controla o mpv por IPC (socket UNIX)."""
    name = "mpv"

    def __init__(self, wid, volume):
        self.sock = os.path.join(tempfile.gettempdir(), f"gvc-mpv-{os.getpid()}.sock")
        self.wid, self.volume = wid, volume
        self.proc = None

    def start(self, path, start=0):
        self.stop()
        try:
            os.remove(self.sock)
        except OSError:
            pass
        cmd = [MPV, "--no-terminal", "--force-window=yes", f"--wid={self.wid}", "--osc=no", "--no-input-default-bindings",
               "--input-vo-keyboard=no", f"--input-ipc-server={self.sock}", f"--volume={self.volume}",
               "--keep-open=no", "--audio-display=no", "--idle=no", path]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def _cmd(self, *args):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(0.25)
            s.connect(self.sock)
            s.sendall((json.dumps({"command": list(args), "request_id": 7}) + "\n").encode())
            buf = b""
            end = time.time() + 0.3
            while time.time() < end:
                buf += s.recv(4096)
                for line in buf.split(b"\n"):
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if d.get("request_id") == 7:
                        s.close()
                        return d.get("data")
            s.close()
        except Exception:
            pass
        return None

    def position(self):
        return self._cmd("get_property", "time-pos") or 0

    def duration(self):
        return self._cmd("get_property", "duration") or 0

    def paused(self):
        return bool(self._cmd("get_property", "pause"))

    def toggle(self):
        self._cmd("cycle", "pause")

    def seek(self, t):
        self._cmd("seek", t, "absolute")

    def set_volume(self, v):
        self.volume = v
        self._cmd("set_property", "volume", v)

    def stop(self):
        if self.alive():
            self._cmd("quit")
            try:
                self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None


class FfplayBackend:
    """Fallback simples: sem IPC; posição estimada, pausa via SIGSTOP."""
    name = "ffplay"

    def __init__(self, wid, volume):
        self.wid, self.volume = wid, volume
        self.proc, self.path, self._paused = None, "", False
        self.t0, self.base, self.dur, self.t0_pause = 0, 0, 0, 0

    def start(self, path, start=0):
        self.stop()
        self.path, self.base, self._paused = path, start, False
        self.dur = 0
        if FFPROBE:
            try:
                self.dur = float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                                capture_output=True, text=True, timeout=8).stdout.strip() or 0)
            except Exception:
                pass
        env = dict(os.environ, SDL_WINDOWID=str(self.wid))
        cmd = [FFPLAY, "-autoexit", "-loglevel", "quiet", "-noborder", "-volume", str(int(self.volume)), "-ss", str(start), path]
        self.proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.t0 = time.time()

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def position(self):
        return self.base + ((self.t0_pause if self._paused else time.time()) - self.t0)

    def duration(self):
        return self.dur

    def paused(self):
        return self._paused

    def toggle(self):
        if not self.alive():
            return
        if self._paused:
            self.proc.send_signal(signal.SIGCONT)
            self.t0 += time.time() - self.t0_pause
        else:
            self.proc.send_signal(signal.SIGSTOP)
            self.t0_pause = time.time()
        self._paused = not self._paused

    def seek(self, t):
        self.start(self.path, t)

    def set_volume(self, v):
        self.volume = v  # aplicado na próxima faixa

    def stop(self):
        if self.alive():
            self.proc.send_signal(signal.SIGCONT)
            self.proc.terminate()
        self.proc = None


class Player:
    def __init__(self):
        self.root = T.setup("GVC Media Player", 1060, 640, (760, 460))
        self.path = os.path.join(T.data_dir(APP), "state.json")
        st = T.load_json(self.path, {"playlist": [], "volume": 80, "repeat": False, "shuffle": False})
        self.pl = [p for p in st["playlist"] if os.path.exists(p)]
        self.vol = st["volume"]
        self.repeat, self.shuffle = st["repeat"], st["shuffle"]
        self.idx, self.be, self.user_stop = -1, None, False
        self.seeking = False
        self._build()
        self.fill()
        self.root.update_idletasks()
        Back = MpvBackend if MPV else FfplayBackend if FFPLAY else None
        if Back is None:
            self.title.config(text="Instale o mpv:  sudo apt install mpv", fg=C["danger"])
        else:
            self.be = Back(self.screen.winfo_id(), self.vol)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<space>", lambda e: self.toggle())
        self.root.bind("<Left>", lambda e: self.skip(-5))
        self.root.bind("<Right>", lambda e: self.skip(5))
        self.root.after(400, self.tick)
        self.root.mainloop()

    def _build(self):
        r = self.root
        main = ttk.Frame(r)
        main.pack(fill="both", expand=True, padx=14, pady=(14, 6))
        left = ttk.Frame(main)
        left.pack(side="left", fill="both", expand=True)
        self.screen = tk.Frame(left, bg="black", highlightthickness=1, highlightbackground=C["border"])
        self.screen.pack(fill="both", expand=True)
        self.title = tk.Label(self.screen, text="Adicione mídia à playlist", bg="black", fg="#8B97B1", font=("Inter", 12))
        self.title.place(relx=.5, rely=.5, anchor="center")

        right = ttk.Frame(main, width=280)
        right.pack(side="right", fill="y", padx=(12, 0))
        right.pack_propagate(False)
        top = ttk.Frame(right)
        top.pack(fill="x")
        ttk.Label(top, text="Playlist", font=T.FONT_B).pack(side="left")
        T.Button(top, "＋ Pasta", self.add_dir, height=26, width=70).pack(side="right")
        T.Button(top, "＋ Arquivos", self.add_files, height=26, width=90).pack(side="right", padx=4)
        self.lb = T.listbox(right)
        self.lb.pack(fill="both", expand=True, pady=8)
        self.lb.bind("<Double-1>", lambda e: self.play(self.lb.curselection()[0]) if self.lb.curselection() else None)
        self.lb.bind("<Delete>", lambda e: self.remove())
        bf = ttk.Frame(right)
        bf.pack(fill="x")
        T.Button(bf, "Remover", self.remove, height=26, width=80).pack(side="left")
        T.Button(bf, "Limpar", self.clear, "danger", height=26, width=70).pack(side="left", padx=4)

        ctl = ttk.Frame(r)
        ctl.pack(fill="x", padx=14, pady=(0, 12))
        row = ttk.Frame(ctl)
        row.pack(fill="x")
        self.tl = ttk.Label(row, text="0:00", width=7)
        self.tl.pack(side="left")
        self.seek = tk.Scale(row, from_=0, to=1000, orient="horizontal", showvalue=False, bg=C["bg"], troughcolor=C["border"],
                             highlightthickness=0, activebackground=C["accent"], sliderrelief="flat", bd=0)
        self.seek.pack(side="left", fill="x", expand=True)
        self.seek.bind("<ButtonPress-1>", lambda e: setattr(self, "seeking", True))
        self.seek.bind("<ButtonRelease-1>", self.do_seek)
        self.tr = ttk.Label(row, text="0:00", width=7, anchor="e")
        self.tr.pack(side="left")
        row = ttk.Frame(ctl)
        row.pack(fill="x", pady=(6, 0))
        T.Button(row, "⏮", self.prev, width=44).pack(side="left", padx=2)
        self.pbtn = T.Button(row, "▶", self.toggle, "primary", width=60)
        self.pbtn.pack(side="left", padx=2)
        T.Button(row, "■", self.stop, width=44).pack(side="left", padx=2)
        T.Button(row, "⏭", self.next, width=44).pack(side="left", padx=2)
        self.shb = T.Button(row, "🔀", self.tg_shuffle, "primary" if self.shuffle else "ghost", width=44)
        self.shb.pack(side="left", padx=(14, 2))
        self.rpb = T.Button(row, "🔁", self.tg_repeat, "primary" if self.repeat else "ghost", width=44)
        self.rpb.pack(side="left", padx=2)
        self.vs = tk.Scale(row, from_=0, to=130, orient="horizontal", showvalue=False, length=120, bg=C["bg"],
                           troughcolor=C["border"], highlightthickness=0, activebackground=C["accent"], bd=0,
                           command=self.set_vol)
        self.vs.set(self.vol)
        self.vs.pack(side="right")
        ttk.Label(row, text="🔊").pack(side="right", padx=4)

    # ---------- playlist ----------
    def save(self):
        T.save_json(self.path, {"playlist": self.pl, "volume": self.vol, "repeat": self.repeat, "shuffle": self.shuffle})

    def fill(self):
        self.lb.delete(0, "end")
        for i, p in enumerate(self.pl):
            self.lb.insert("end", ("▶ " if i == self.idx else "   ") + os.path.basename(p))

    def add_files(self):
        fs = filedialog.askopenfilenames(parent=self.root, filetypes=[("Mídia", " ".join("*" + e for e in EXTS)), ("Todos", "*")])
        self.add(list(fs))

    def add_dir(self):
        d = filedialog.askdirectory(parent=self.root)
        if d:
            fs = []
            for dp, _, fn in os.walk(d):
                fs += [os.path.join(dp, f) for f in sorted(fn) if f.lower().endswith(EXTS)]
            self.add(fs)

    def add(self, fs):
        for f in fs:
            if f not in self.pl:
                self.pl.append(f)
        self.save()
        self.fill()
        if self.idx < 0 and self.pl and self.be and not self.be.alive():
            self.play(0)

    def remove(self):
        s = self.lb.curselection()
        if s:
            i = s[0]
            del self.pl[i]
            if i < self.idx:
                self.idx -= 1
            elif i == self.idx:
                self.stop()
            self.save()
            self.fill()

    def clear(self):
        self.stop()
        self.pl = []
        self.save()
        self.fill()

    # ---------- reprodução ----------
    def play(self, i):
        if not self.be or not (0 <= i < len(self.pl)):
            return
        self.idx = i
        self.user_stop = False
        self.title.place_forget()
        self.be.start(self.pl[i])
        self.pbtn.set_text("❚❚")
        self.fill()
        self.root.title("GVC Media Player — " + os.path.basename(self.pl[i]))

    def toggle(self):
        if not self.be:
            return
        if self.be.alive():
            self.be.toggle()
            self.pbtn.set_text("▶" if self.be.paused() else "❚❚")
        elif self.pl:
            sel = self.lb.curselection()
            self.play(sel[0] if sel else max(0, self.idx))

    def stop(self):
        self.user_stop = True
        if self.be:
            self.be.stop()
        self.idx = -1
        self.pbtn.set_text("▶")
        self.seek.set(0)
        self.tl.config(text="0:00")
        self.tr.config(text="0:00")
        self.title.place(relx=.5, rely=.5, anchor="center")
        self.root.title("GVC Media Player")
        self.fill()

    def next(self):
        if not self.pl:
            return
        n = random.randrange(len(self.pl)) if self.shuffle else (self.idx + 1)
        if n >= len(self.pl):
            n = 0 if self.repeat else -1
        if n < 0:
            return self.stop()
        self.play(n)

    def prev(self):
        if self.pl:
            if self.be and self.be.alive() and self.be.position() > 4:
                return self.be.seek(0)
            self.play(max(0, self.idx - 1))

    def skip(self, d):
        if self.be and self.be.alive():
            self.be.seek(max(0, self.be.position() + d))

    def do_seek(self, e):
        self.seeking = False
        if self.be and self.be.alive():
            dur = self.be.duration()
            if dur:
                self.be.seek(self.seek.get() / 1000 * dur)

    def set_vol(self, v):
        self.vol = int(float(v))
        if self.be:
            self.be.set_volume(self.vol)

    def tg_shuffle(self):
        self.shuffle = not self.shuffle
        self.shb.kind = "primary" if self.shuffle else "ghost"
        self.shb._draw(False)
        self.save()

    def tg_repeat(self):
        self.repeat = not self.repeat
        self.rpb.kind = "primary" if self.repeat else "ghost"
        self.rpb._draw(False)
        self.save()

    def tick(self):
        if self.be:
            if self.be.alive():
                if not self.seeking:
                    pos, dur = self.be.position(), self.be.duration()
                    self.tl.config(text=fmt_t(pos))
                    self.tr.config(text=fmt_t(dur))
                    if dur:
                        self.seek.set(int(pos / dur * 1000))
            elif self.idx >= 0 and not self.user_stop and self.be.proc is not None:
                self.be.proc = None
                self.next()       # faixa terminou: próxima
        self.root.after(400, self.tick)

    def close(self):
        self.save()
        if self.be:
            self.be.stop()
        self.root.destroy()


if __name__ == "__main__":
    Player()
