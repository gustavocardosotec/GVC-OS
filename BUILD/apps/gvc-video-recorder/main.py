#!/usr/bin/env python3
"""GVC Video Recorder - gravador de tela e webcam (ffmpeg) com áudio, FPS e salvamento em ~/Vídeos."""
import datetime as dt
import glob
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gvc_theme as T
from gvc_theme import C

APP = "gvc-video-recorder"
FFMPEG = shutil.which("ffmpeg")


def videos_dir():
    try:
        out = subprocess.run(["xdg-user-dir", "VIDEOS"], capture_output=True, text=True, timeout=3).stdout.strip()
        if out and out != os.path.expanduser("~"):
            return out
    except Exception:
        pass
    for n in ("Vídeos", "Videos"):
        p = os.path.expanduser("~/" + n)
        if os.path.isdir(p):
            return p
    return os.path.expanduser("~/Vídeos")


def list_webcams():
    cams = []
    for dev in sorted(glob.glob("/dev/video*")):
        base = os.path.basename(dev)
        try:
            name = open(f"/sys/class/video4linux/{base}/name").read().strip()
            idx = open(f"/sys/class/video4linux/{base}/index").read().strip()
            if idx != "0":      # ignora nós de metadados
                continue
        except OSError:
            name = base
        cams.append((dev, f"{name} ({dev})"))
    return cams


def list_audio_sources():
    """[(id, descrição)] via PulseAudio/PipeWire; inclui 'áudio do sistema' (monitor)."""
    out = []
    if shutil.which("pactl"):
        try:
            txt = subprocess.run(["pactl", "list", "short", "sources"], capture_output=True, text=True, timeout=4).stdout
            for l in txt.splitlines():
                p = l.split("\t")
                if len(p) >= 2:
                    mon = p[1].endswith(".monitor")
                    out.append((p[1], ("🔊 Áudio do sistema — " if mon else "🎙 Microfone — ") + p[1].split(".")[-2 if mon else -1][:36]))
        except Exception:
            pass
    return out


def build_cmd(mode, out, fps, size, scale, audio, cam, cam_size="1280x720", display=None, quality=23):
    """Monta a linha de comando do ffmpeg. mode: screen | webcam | both."""
    w, h = size
    display = display or os.environ.get("DISPLAY", ":0")
    cmd = [FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-nostdin" if False else "-hide_banner"]
    n = 0
    if mode in ("screen", "both"):
        cmd += ["-f", "x11grab", "-framerate", str(fps), "-draw_mouse", "1", "-video_size", f"{w - w % 2}x{h - h % 2}", "-i", f"{display}+0,0"]
        screen_idx = n
        n += 1
    if mode in ("webcam", "both"):
        cmd += ["-f", "v4l2", "-framerate", str(min(fps, 30)), "-video_size", cam_size, "-i", cam]
        cam_idx = n
        n += 1
    if audio:
        cmd += ["-f", "pulse", "-i", audio]
        a_idx = n
    even = "trunc(iw*{s}/2)*2:trunc(ih*{s}/2)*2".format(s=scale)
    if mode == "both":
        fc = f"[{screen_idx}:v]scale={even}[s];[{cam_idx}:v]scale=iw*min(1\\,320/iw):-2[c];[s][c]overlay=W-w-20:H-h-20,format=yuv420p[v]"
        cmd += ["-filter_complex", fc, "-map", "[v]"]
    elif mode == "screen":
        cmd += ["-vf", f"scale={even},format=yuv420p"]
    else:
        cmd += ["-vf", "format=yuv420p"]
    if audio:
        cmd += ["-map", f"{a_idx}:a"]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", str(quality), "-r", str(fps)]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "160k"]
    cmd += ["-movflags", "+faststart", out]
    return cmd


class Recorder:
    def __init__(self):
        self.root = T.setup("GVC Video Recorder", 620, 640, (560, 580))
        if not FFMPEG:
            tk.Label(self.root, text="ffmpeg não encontrado.\n\nInstale:  sudo apt install ffmpeg", bg=C["bg"], fg=C["danger"], font=("Inter", 14)).pack(expand=True)
            return self.root.mainloop()
        self.cfg_path = os.path.join(T.data_dir(APP), "config.json")
        self.cfg = T.load_json(self.cfg_path, {"fps": "30", "scale": "100%", "mode": "Tela", "quality": "Média", "countdown": 3})
        self.proc, self.t0, self.out, self.last = None, 0, "", None
        self.cams, self.audios = list_webcams(), list_audio_sources()
        self._build()
        self.tick()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.mainloop()

    def _build(self):
        r = self.root
        T.header(r, "Video Recorder", "Grave sua tela e/ou webcam em MP4").pack(anchor="w", padx=22, pady=(16, 8))
        card = tk.Frame(r, bg=C["surface"], highlightthickness=1, highlightbackground=C["border"])
        card.pack(fill="x", padx=22)

        def row(label, widget_fn, r_):
            tk.Label(card, text=label, bg=C["surface"], fg=C["muted"], font=T.FONT_S, anchor="w").grid(row=r_, column=0, sticky="w", padx=16, pady=(10, 0))
            w = widget_fn()
            w.grid(row=r_ + 1, column=0, sticky="ew", padx=16)
            return w
        card.columnconfigure(0, weight=1)
        self.mode = row("O que gravar", lambda: ttk.Combobox(card, state="readonly", values=["Tela", "Webcam", "Tela + webcam (janelinha)"]), 0)
        self.mode.set({"Tela": "Tela", "Webcam": "Webcam"}.get(self.cfg["mode"], "Tela + webcam (janelinha)") if self.cfg["mode"] in ("Tela", "Webcam") else "Tela + webcam (janelinha)")
        self.cam = row("Webcam", lambda: ttk.Combobox(card, state="readonly", values=[c[1] for c in self.cams] or ["Nenhuma webcam detectada"]), 2)
        self.cam.current(0)
        a_vals = ["Sem áudio"] + [a[1] for a in self.audios]
        self.audio = row("Áudio", lambda: ttk.Combobox(card, state="readonly", values=a_vals), 4)
        self.audio.current(next((i for i, a in enumerate(a_vals) if "Microfone" in a), 0))
        opt = tk.Frame(card, bg=C["surface"])
        opt.grid(row=6, column=0, sticky="ew", padx=16, pady=(10, 14))
        for i, (lab, attr, vals, dflt) in enumerate((("FPS", "fps", ["15", "24", "30", "60"], self.cfg["fps"]),
                                                      ("Escala da tela", "scale", ["100%", "75%", "50%"], self.cfg["scale"]),
                                                      ("Qualidade", "quality", ["Alta", "Média", "Leve"], self.cfg["quality"]))):
            f = tk.Frame(opt, bg=C["surface"])
            f.pack(side="left", padx=(0, 14))
            tk.Label(f, text=lab, bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w")
            cb = ttk.Combobox(f, state="readonly", values=vals, width=8)
            cb.set(dflt)
            cb.pack()
            setattr(self, attr, cb)
        f = tk.Frame(opt, bg=C["surface"])
        f.pack(side="left")
        tk.Label(f, text="Contagem", bg=C["surface"], fg=C["muted"], font=T.FONT_S).pack(anchor="w")
        self.cd = ttk.Spinbox(f, from_=0, to=10, width=4)
        self.cd.set(self.cfg["countdown"])
        self.cd.pack()

        self.timer = tk.Label(r, text="00:00:00", bg=C["bg"], fg=C["fg"], font=("Inter", 40, "bold"))
        self.timer.pack(pady=(22, 0))
        self.status = tk.Label(r, text="Pronto para gravar", bg=C["bg"], fg=C["muted"])
        self.status.pack()
        self.btn = T.Button(r, "● Iniciar gravação", self.toggle, "danger", width=200, height=44)
        self.btn.pack(pady=16)
        self.out_l = ttk.Label(r, text=f"Salvando em: {videos_dir()}", style="Muted.TLabel")
        self.out_l.pack()
        af = ttk.Frame(r)
        af.pack(pady=10)
        self.open_b = T.Button(af, "▶ Reproduzir última", self.play_last, width=150)
        self.open_b.pack(side="left", padx=4)
        T.Button(af, "Abrir pasta", lambda: subprocess.Popen(["xdg-open", videos_dir()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), width=110).pack(side="left", padx=4)
        self.msg = tk.Label(r, text="", bg=C["bg"], fg=C["muted"], font=T.FONT_S, wraplength=540, justify="left")
        self.msg.pack(padx=22, pady=6)

    # ---------- gravação ----------
    def toggle(self):
        if self.proc:
            return self.stop()
        try:
            n = int(float(self.cd.get()))
        except ValueError:
            n = 0
        if self.mode.get() != "Webcam":
            self.root.iconify()
        self.btn.set_text("Preparando...")
        self.countdown(n)

    def countdown(self, n):
        if n > 0:
            self.status.config(text=f"Começando em {n}…", fg=C["warn"])
            self.show_overlay(n)
            return self.root.after(1000, lambda: self.countdown(n - 1))
        self.close_overlay()
        self.start()

    def show_overlay(self, n):
        self.close_overlay()
        o = self.ov = tk.Toplevel(self.root)
        o.overrideredirect(True)
        o.attributes("-topmost", True)
        o.configure(bg=C["danger"])
        tk.Label(o, text=f"  {n}  ", bg=C["danger"], fg="white", font=("Inter", 40, "bold")).pack()
        o.geometry(f"+{self.root.winfo_screenwidth() // 2 - 50}+60")

    def close_overlay(self):
        if getattr(self, "ov", None):
            self.ov.destroy()
            self.ov = None

    def start(self):
        m = self.mode.get()
        mode = "screen" if m == "Tela" else "webcam" if m == "Webcam" else "both"
        cam = ""
        if mode != "screen":
            if not self.cams:
                self.root.deiconify()
                self.btn.set_text("● Iniciar gravação")
                return self.msg.config(text="Nenhuma webcam detectada (/dev/video*).", fg=C["danger"])
            cam = self.cams[max(0, self.cam.current())][0]
        ai = self.audio.current()
        audio = self.audios[ai - 1][0] if ai > 0 else None
        os.makedirs(videos_dir(), exist_ok=True)
        self.out = os.path.join(videos_dir(), f"Gravacao_{dt.datetime.now():%Y-%m-%d_%H-%M-%S}.mp4")
        scale = int(self.scale.get().rstrip("%")) / 100
        crf = {"Alta": 18, "Média": 23, "Leve": 29}[self.quality.get()]
        cmd = build_cmd(mode, self.out, int(self.fps.get()), (self.root.winfo_screenwidth(), self.root.winfo_screenheight()), scale, audio, cam, quality=crf)
        self.cfg.update(fps=self.fps.get(), scale=self.scale.get(), mode=m if m in ("Tela", "Webcam") else "Both", quality=self.quality.get(), countdown=int(float(self.cd.get() or 0)))
        T.save_json(self.cfg_path, self.cfg)
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        except Exception as ex:
            self.root.deiconify()
            self.btn.set_text("● Iniciar gravação")
            return self.msg.config(text=f"Erro ao iniciar o ffmpeg: {ex}", fg=C["danger"])
        time.sleep(0.8)
        if self.proc.poll() is not None:
            err = self.proc.stderr.read()[-400:]
            self.proc = None
            self.root.deiconify()
            self.btn.set_text("● Iniciar gravação")
            return self.msg.config(text="Falha ao gravar:\n" + err, fg=C["danger"])
        self.t0 = time.time()
        self.btn.set_text("■ Parar gravação")
        self.status.config(text="● Gravando", fg=C["danger"])
        self.msg.config(text="Dica: restaure esta janela pela barra de tarefas para parar a gravação.", fg=C["muted"])

    def stop(self):
        p = self.proc
        self.proc = None
        self.status.config(text="Finalizando arquivo…", fg=C["warn"])
        self.root.update_idletasks()
        try:
            p.stdin.write("q")
            p.stdin.flush()
            p.wait(timeout=15)
        except Exception:
            p.terminate()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        self.root.deiconify()
        self.root.lift()
        self.btn.set_text("● Iniciar gravação")
        if os.path.exists(self.out) and os.path.getsize(self.out) > 1024:
            self.last = self.out
            self.status.config(text="✓ Gravação salva", fg=C["ok"])
            self.msg.config(text=f"{self.out}  ({os.path.getsize(self.out) / 1048576:.1f} MB)", fg=C["muted"])
        else:
            self.status.config(text="Gravação vazia ou com erro", fg=C["danger"])

    def play_last(self):
        if self.last and os.path.exists(self.last):
            subprocess.Popen(["xdg-open", self.last], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def tick(self):
        if self.proc:
            if self.proc.poll() is not None:       # ffmpeg caiu
                self.proc = None
                self.btn.set_text("● Iniciar gravação")
                self.status.config(text="A gravação foi interrompida", fg=C["danger"])
            else:
                s = int(time.time() - self.t0)
                self.timer.config(text=f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}")
        self.root.after(250, self.tick)

    def close(self):
        if self.proc:
            self.stop()
        self.root.destroy()


if __name__ == "__main__":
    Recorder()
