#!/usr/bin/env python3
"""GVC Gravador de Voz - grava do microfone (arecord), pausa, reproduz e salva em .wav/.ogg."""
import datetime as dt
import glob
import math
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
import wave
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-gravador-de-voz"
REC_DIR = os.path.join(T.data_dir(APP), "recordings")
os.makedirs(REC_DIR, exist_ok=True)
PLAYER = [c for c in (["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"])
          if shutil.which(c[0])]


def fmt_t(s):
    s = int(s)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def join_wavs(parts, out):
    """Concatena segmentos WAV (mesmo formato) em um único arquivo."""
    parts = [p for p in parts if os.path.exists(p) and os.path.getsize(p) > 44]
    if not parts:
        return False
    with wave.open(parts[0], "rb") as w0:
        params = w0.getparams()
    with wave.open(out, "wb") as wo:
        wo.setparams(params)
        for p in parts:
            with wave.open(p, "rb") as w:
                wo.writeframes(w.readframes(w.getnframes()))
    return True


def wav_info(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0


class Rec:
    def __init__(self):
        self.root = T.setup("GVC Gravador de Voz", 520, 680, (440, 560))
        self.state = "idle"       # idle | rec | pause
        self.segments, self.proc = [], None
        self.elapsed, self.t0 = 0.0, 0.0
        self.play_proc = None
        self.session = ""
        self._build()
        self.fill()
        self.tick()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Gravador de Voz", "Microfone → WAV / OGG").pack(anchor="w", padx=20, pady=(16, 0))
        self.timer = tk.Label(r, text="00:00", bg=C["bg"], fg=C["fg"], font=("Inter", 46, "bold"))
        self.timer.pack(pady=(18, 0))
        self.status = tk.Label(r, text="Pronto", bg=C["bg"], fg=C["muted"])
        self.status.pack()
        self.wave = tk.Canvas(r, height=60, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        self.wave.pack(fill="x", padx=20, pady=14)
        bf = ttk.Frame(r)
        bf.pack()
        self.b_rec = T.Button(bf, "Gravar", self.toggle_rec, "danger", width=110, icon="●")
        self.b_rec.pack(side="left", padx=5)
        self.b_pause = T.Button(bf, "Pausar", self.toggle_pause, width=100, icon="❚❚")
        self.b_pause.pack(side="left", padx=5)
        self.b_stop = T.Button(bf, "Parar", self.stop, width=90, icon="■")
        self.b_stop.pack(side="left", padx=5)
        self.msg = ttk.Label(r, text="", style="Muted.TLabel")
        self.msg.pack(pady=6)

        ttk.Label(r, text="Gravações", font=T.FONT_B).pack(anchor="w", padx=20, pady=(8, 4))
        self.tv = ttk.Treeview(r, columns=("dur", "date"), show="tree headings", height=8)
        self.tv.heading("#0", text="Arquivo")
        self.tv.heading("dur", text="Duração")
        self.tv.heading("date", text="Data")
        self.tv.column("dur", width=80, anchor="e")
        self.tv.column("date", width=130)
        self.tv.pack(fill="both", expand=True, padx=20)
        af = ttk.Frame(r)
        af.pack(fill="x", padx=20, pady=12)
        self.b_play = T.Button(af, "Reproduzir", self.play, "primary", width=110, icon="▶")
        self.b_play.pack(side="left")
        T.Button(af, "Salvar como...", self.save_as, width=110).pack(side="left", padx=6)
        T.Button(af, "Renomear", self.rename, width=80).pack(side="left")
        T.Button(af, "Excluir", self.delete, "danger", width=70).pack(side="right")

    # ---------- gravação ----------
    def start_segment(self):
        if not shutil.which("arecord"):
            self.msg.config(text="'arecord' não encontrado: sudo apt install alsa-utils")
            return False
        seg = os.path.join(REC_DIR, f".seg_{len(self.segments)}_{os.getpid()}.wav")
        self.proc = subprocess.Popen(["arecord", "-q", "-f", "cd", "-t", "wav", seg],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(0.15)
        if self.proc.poll() is not None:
            err = self.proc.stderr.read().decode(errors="replace").strip()
            self.msg.config(text="Falha no microfone: " + (err[:120] or "dispositivo indisponível"))
            self.proc = None
            return False
        self.segments.append(seg)
        self.t0 = time.time()
        return True

    def end_segment(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.elapsed += time.time() - self.t0
            self.proc = None

    def toggle_rec(self):
        if self.state != "idle":
            return
        self.stop_play()
        self.segments, self.elapsed = [], 0.0
        if self.start_segment():
            self.state = "rec"
            self.msg.config(text="")
            self.status.config(text="● Gravando", fg=C["danger"])

    def toggle_pause(self):
        if self.state == "rec":
            self.end_segment()
            self.state = "pause"
            self.b_pause.set_text("❚❚ Continuar")
            self.status.config(text="Em pausa", fg=C["warn"])
        elif self.state == "pause":
            if self.start_segment():
                self.state = "rec"
                self.b_pause.set_text("❚❚ Pausar")
                self.status.config(text="● Gravando", fg=C["danger"])

    def stop(self):
        if self.state == "idle":
            self.stop_play()
            return
        self.end_segment()
        name = dt.datetime.now().strftime("Gravacao_%Y-%m-%d_%H-%M-%S.wav")
        out = os.path.join(REC_DIR, name)
        try:
            ok = join_wavs(self.segments, out)
            self.msg.config(text=f"✓ Salvo: {name}" if ok else "Nada foi gravado.")
        except Exception as ex:
            self.msg.config(text=f"Erro ao salvar: {ex}")
        for s in self.segments:
            try:
                os.remove(s)
            except OSError:
                pass
        self.segments = []
        self.state = "idle"
        self.b_pause.set_text("❚❚ Pausar")
        self.status.config(text="Pronto", fg=C["muted"])
        self.fill()

    def tick(self):
        t = self.elapsed + (time.time() - self.t0 if self.state == "rec" else 0)
        if self.state != "idle":
            self.timer.config(text=fmt_t(t))
        self.draw_wave()
        if self.play_proc and self.play_proc.poll() is not None:
            self.play_proc = None
            self.b_play.set_text("▶ Reproduzir")
        self.root.after(120, self.tick)

    def draw_wave(self):
        c = self.wave
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        n = max(1, w // 6)
        ph = time.time() * 6
        for i in range(n):
            amp = (0.12 + 0.35 * abs(math.sin(i * 0.37 + ph)) * abs(math.sin(i * 0.11 - ph / 2))) \
                if self.state == "rec" else 0.04
            col = C["danger"] if self.state == "rec" else C["border"]
            c.create_line(i * 6 + 3, h / 2 - amp * h, i * 6 + 3, h / 2 + amp * h, fill=col, width=3, capstyle="round")

    # ---------- lista ----------
    def files(self):
        return sorted(glob.glob(os.path.join(REC_DIR, "*.wav")), reverse=True)

    def fill(self):
        self.tv.delete(*self.tv.get_children())
        for f in self.files():
            d = dt.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%d/%m/%Y %H:%M")
            self.tv.insert("", "end", iid=f, text="🎙 " + os.path.basename(f), values=(fmt_t(wav_info(f)), d))

    def sel(self):
        s = self.tv.selection()
        return s[0] if s else None

    def play(self):
        if self.play_proc:
            return self.stop_play()
        f = self.sel()
        if not f or not PLAYER:
            return self.msg.config(text="Selecione uma gravação." if PLAYER else "Instale pulseaudio-utils ou alsa-utils.")
        self.play_proc = subprocess.Popen(PLAYER[0] + [f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.b_play.set_text("■ Parar")

    def stop_play(self):
        if self.play_proc:
            self.play_proc.terminate()
            self.play_proc = None
            self.b_play.set_text("▶ Reproduzir")

    def save_as(self):
        f = self.sel()
        if not f:
            return
        out = filedialog.asksaveasfilename(parent=self.root, initialfile=os.path.basename(f),
                                           initialdir=os.path.expanduser("~"), defaultextension=".wav",
                                           filetypes=[("WAV", "*.wav"), ("OGG Vorbis", "*.ogg")])
        if not out:
            return
        if out.lower().endswith(".ogg"):
            if shutil.which("ffmpeg"):
                cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", f, "-c:a", "libvorbis", "-q:a", "5", out]
            elif shutil.which("oggenc"):
                cmd = ["oggenc", "-q", "5", "-o", out, f]
            else:
                return self.msg.config(text="Para OGG instale ffmpeg ou vorbis-tools.")
            p = subprocess.run(cmd, capture_output=True, text=True)
            self.msg.config(text=f"✓ Salvo em {out}" if p.returncode == 0 else "Erro: " + p.stderr.strip()[:150])
        else:
            shutil.copyfile(f, out)
            self.msg.config(text=f"✓ Salvo em {out}")

    def rename(self):
        f = self.sel()
        if not f:
            return
        win = tk.Toplevel(self.root)
        win.title("Renomear")
        win.configure(bg=C["bg"])
        win.geometry("340x120")
        win.transient(self.root)
        e = ttk.Entry(win)
        e.insert(0, os.path.splitext(os.path.basename(f))[0])
        e.pack(fill="x", padx=18, pady=(18, 8))

        def ok():
            n = "".join(ch for ch in e.get().strip() if ch not in '/\\:*?"<>|')
            if n:
                os.replace(f, os.path.join(REC_DIR, n + ".wav"))
                win.destroy()
                self.fill()
        T.Button(win, "OK", ok, "primary").pack()
        e.focus()
        e.bind("<Return>", lambda ev: ok())

    def delete(self):
        f = self.sel()
        if f and T.confirm(self.root, "Excluir", "Excluir esta gravação?"):
            self.stop_play()
            os.remove(f)
            self.fill()

    def close(self):
        if self.state != "idle":
            self.stop()
        self.stop_play()
        self.root.destroy()


if __name__ == "__main__":
    Rec()
