#!/usr/bin/env python3
"""gen-sounds.py - sintetiza os sons do GVC OS 2.0 (sem amostras de terceiros: tudo gerado por código).

Uso: python3 build/gen-sounds.py [pasta_de_saida]
Saída padrão: assets/sounds/gvc/stereo/*.ogg  (Vorbis, 44.1 kHz, estéreo)
Requer: numpy, scipy e ffmpeg (com libvorbis).  O resultado é determinístico (semente fixa).
"""
import os, subprocess, sys, tempfile, wave
import numpy as np
from scipy import signal

SR = 44100
rng = np.random.default_rng(20)

NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
def hz(name):
    """'C5', 'F#4', 'Bb3' -> Hz"""
    n = NOTE[name[0]]; i = 1
    if name[i] == "#": n += 1; i += 1
    elif name[i] == "b": n -= 1; i += 1
    midi = 12 * (int(name[i:]) + 1) + n
    return 440.0 * 2 ** ((midi - 69) / 12)

def t_axis(d): return np.arange(int(SR * d)) / SR

def env(n, a=0.004, d=0.0, tau=0.2, r=0.01):
    """ataque linear curto + queda exponencial (som de sino/marimba) + release final."""
    t = np.arange(n) / SR
    e = np.exp(-t / tau)
    ai = max(1, int(a * SR)); e[:ai] *= np.linspace(0, 1, ai)
    ri = max(1, int(r * SR)); e[-ri:] *= np.linspace(1, 0, ri)
    return e

def bell(f, dur, tau=0.25, bright=0.35, vel=1.0):
    """Nota 'cristalina': fundamental + parciais inarmônicos suaves (tipo sino de vidro/marimba)."""
    t = t_axis(dur); n = len(t)
    parts = [(1.0, 1.0, 1.0), (2.0, 0.22 * bright / 0.35, 0.55), (2.76, 0.10 * bright / 0.35, 0.35),
             (4.07, 0.05 * bright / 0.35, 0.2), (0.5, 0.10, 1.2)]
    y = np.zeros(n)
    for mult, amp, dec in parts:
        y += amp * np.sin(2 * np.pi * f * mult * t) * np.exp(-t / (tau * dec))
    ai = max(1, int(0.003 * SR)); y[:ai] *= np.linspace(0, 1, ai)
    ri = int(0.02 * SR); y[-ri:] *= np.linspace(1, 0, ri)
    return vel * y

def soft(f, dur, tau=0.18, vel=1.0, harm=(1.0, 0.12)):
    """Nota mais 'redonda' (poucos harmônicos) - sons de alerta que não podem irritar."""
    t = t_axis(dur); n = len(t)
    y = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harm))
    y *= env(n, a=0.006, tau=tau, r=0.03)
    return vel * y

def thud(f0, dur, tau=0.07, vel=1.0, noise=0.25, cutoff=700):
    """Batida seca e grave (madeira/corda abafada): seno com queda de afinação + clique filtrado."""
    t = t_axis(dur); n = len(t)
    f = f0 * (1 + 0.9 * np.exp(-t / 0.018))
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / tau)
    nz = rng.standard_normal(n)
    b, a = signal.butter(2, cutoff / (SR / 2), "low")
    nz = signal.lfilter(b, a, nz) * np.exp(-t / 0.012) * noise
    y = y + nz
    ai = int(0.0015 * SR); y[:ai] *= np.linspace(0, 1, ai)
    ri = int(0.01 * SR); y[-ri:] *= np.linspace(1, 0, ri)
    return vel * y

def woodpop(f, dur=0.16, tau=0.03, vel=1.0):
    """'pop' de madeira: dois modos curtos, estilo bloco de madeira macio."""
    t = t_axis(dur); n = len(t)
    y = np.sin(2 * np.pi * f * t) * np.exp(-t / tau) + 0.35 * np.sin(2 * np.pi * f * 2.4 * t) * np.exp(-t / (tau * 0.6))
    ai = int(0.001 * SR); y[:ai] *= np.linspace(0, 1, ai)
    ri = int(0.02 * SR); y[-ri:] *= np.linspace(1, 0, ri)
    return vel * y

def place(track, seg, at):
    i = int(at * SR)
    if i + len(seg) > len(track):
        track = np.pad(track, (0, i + len(seg) - len(track)))
    track[i:i + len(seg)] += seg
    return track

def mix(*notes, tail=0.0):
    """notes = (inicio_s, sinal). Retorna mono."""
    out = np.zeros(1)
    for at, seg in notes:
        out = place(out, seg, at)
    if tail: out = np.pad(out, (0, int(tail * SR)))
    return out

def reverb(x, wet=0.16, decay=0.35):
    """Reverb curtíssimo (cauda de ruído filtrado) para dar 'ar' sem encher."""
    n = int(SR * decay)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t / (decay / 4.5))
    b, a = signal.butter(2, 5500 / (SR / 2), "low")
    ir = signal.lfilter(b, a, ir); ir[0] = 0
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    wetsig = signal.fftconvolve(x, ir)          # len(x) + n - 1
    x = np.pad(x, (0, len(wetsig) - len(x)))
    return x + wet * wetsig

def finish(x, peak=0.60, fade_in_ms=2, hp=35, maxdur=None, fade_out_ms=12):
    """Filtro passa-alta (remove DC/subgrave), normaliza o pico e aplica fades."""
    x = np.asarray(x, dtype=np.float64)
    b, a = signal.butter(2, hp / (SR / 2), "high")
    if x.ndim == 1:
        x = signal.lfilter(b, a, x)
    else:
        x = np.stack([signal.lfilter(b, a, x[:, c]) for c in range(x.shape[1])], 1)
    # corta silêncio no fim (< -60 dB)
    amp = np.abs(x if x.ndim == 1 else x.max(1))
    idx = np.where(amp > 10 ** (-60 / 20) * amp.max())[0]
    x = x[: idx[-1] + int(0.01 * SR)] if len(idx) else x
    if maxdur and len(x) > int(maxdur * SR):
        x = x[: int(maxdur * SR)]
    m = np.abs(x).max()
    x = x / m * peak if m > 0 else x
    fi = int(fade_in_ms / 1000 * SR)
    fo = int(fade_out_ms / 1000 * SR)
    g = np.ones(len(x)); g[:fi] = np.linspace(0, 1, fi); g[-fo:] = np.linspace(1, 0, fo)
    return x * (g if x.ndim == 1 else g[:, None])

def to_stereo(x):
    """Distribui parciais com pequena diferença de tempo entre canais (Haas ~0.35 ms): palco mais aberto."""
    if x.ndim == 2: return x
    d = int(SR * 0.00035)
    l = x
    r = np.pad(x, (d, 0))[: len(x)]
    # leve decorrelação: R recebe versão ligeiramente filtrada
    b, a = signal.butter(1, 9000 / (SR / 2), "low")
    r = 0.8 * r + 0.2 * signal.lfilter(b, a, r)
    return np.stack([l, r], 1)

# ----------------------------------------------------------------------------- sons
def s_desktop_login():
    # Arpejo ascendente de Dó maior com 9ª (Sol-Dó-Mi-Sol-Ré), terminando em acorde suspenso que respira.
    seq = [("G4", 0.00, 0.9), ("C5", 0.11, 1.0), ("E5", 0.22, 1.0), ("G5", 0.35, 1.0)]
    notes = [(at, bell(hz(n), 1.9, tau=0.55 * v, bright=0.38, vel=0.55 + 0.1 * i)) for i, (n, at, v) in enumerate(seq)]
    # acorde final macio (C5+E5+G5+D6) que sustenta ~1.6 s
    for n, g in (("C5", 0.55), ("E5", 0.45), ("G5", 0.40), ("D6", 0.30)):
        notes.append((0.52, soft(hz(n), 1.5, tau=0.55, vel=g, harm=(1.0, 0.05))))
    notes.append((0.52, bell(hz("C6"), 1.5, tau=0.5, bright=0.3, vel=0.35)))
    return finish(to_stereo(reverb(mix(*notes), wet=0.26, decay=0.8)), peak=0.62, maxdur=3.0, fade_out_ms=700)

def s_desktop_logout():
    # Inverso: descendente e mais grave (Ré-Sol-Mi-Dó), acorde final em Dó/Sol grave e calmo.
    seq = [("D5", 0.00), ("B4", 0.13), ("G4", 0.27), ("E4", 0.43)]
    notes = [(at, bell(hz(n), 1.8, tau=0.45, bright=0.28, vel=0.62 - 0.05 * i)) for i, (n, at) in enumerate(seq)]
    for n, g in (("C4", 0.55), ("G3", 0.5), ("E4", 0.3)):
        notes.append((0.60, soft(hz(n), 1.4, tau=0.45, vel=g, harm=(1.0, 0.08))))
    return finish(to_stereo(reverb(mix(*notes), wet=0.24, decay=0.7)), peak=0.58, maxdur=2.9, fade_out_ms=700)

def s_service_login():
    notes = [(0.00, bell(hz("E5"), 0.5, tau=0.14, bright=0.3, vel=0.55)), (0.09, bell(hz("B5"), 0.7, tau=0.2, bright=0.3, vel=0.6))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.18, decay=0.35)), peak=0.42)

def s_service_logout():
    notes = [(0.00, bell(hz("B5"), 0.5, tau=0.14, bright=0.3, vel=0.55)), (0.09, bell(hz("E5"), 0.7, tau=0.2, bright=0.3, vel=0.6))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.18, decay=0.35)), peak=0.40)

def s_message():
    # Duas notas rápidas subindo uma quinta (Mi5 -> Si5), tipo gota melódica.
    notes = [(0.000, bell(hz("E5"), 0.55, tau=0.11, bright=0.3, vel=0.70)),
             (0.115, bell(hz("B5"), 0.80, tau=0.20, bright=0.32, vel=0.80))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.20, decay=0.4)), peak=0.55)

def s_bell():
    # 'pop' de madeira + um fiozinho de sino fosco; < 300 ms
    x = mix((0, woodpop(hz("A5"), 0.2, tau=0.028, vel=0.9)), (0, bell(hz("A5"), 0.22, tau=0.05, bright=0.2, vel=0.25)))
    x = x[: int(0.28 * SR)]
    return finish(to_stereo(x), peak=0.50)

def s_warning():
    # Dois toques na mesma nota médio-grave (Sol3), redondos.
    notes = [(0.00, soft(hz("G3"), 0.30, tau=0.09, vel=0.8, harm=(1.0, 0.35, 0.10))),
             (0.19, soft(hz("G3"), 0.45, tau=0.12, vel=0.85, harm=(1.0, 0.35, 0.10)))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.10, decay=0.25)), peak=0.55)

def s_error():
    # Batida seca e grave, uma só.
    x = thud(98.0, 0.28, tau=0.075, vel=1.0, noise=0.18, cutoff=500)
    return finish(to_stereo(x), peak=0.62, hp=40)

def s_trash():
    # Farfalhar de papel (ruído filtrado em rajadas) + sopro/clique suave no fim.
    n = int(SR * 0.95); t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    b, a = signal.butter(3, [1800 / (SR / 2), 9000 / (SR / 2)], "band")
    nz = signal.lfilter(b, a, nz)
    # rajadas irregulares de amassar
    g = np.zeros(n)
    for c, w, h in [(0.05, 0.05, 0.8), (0.13, 0.04, 0.55), (0.20, 0.07, 1.0), (0.31, 0.05, 0.6), (0.38, 0.08, 0.9),
                    (0.49, 0.05, 0.5), (0.57, 0.06, 0.7), (0.66, 0.04, 0.35)]:
        g += h * np.exp(-0.5 * ((t - c) / (w / 2.2)) ** 2)
    # textura crocante: modulação rápida
    crackle = 0.55 + 0.45 * np.abs(signal.lfilter(*signal.butter(1, 400 / (SR / 2), "low"), rng.standard_normal(n)))
    paper = nz * g * crackle
    # sopro final (ar saindo) + clique macio
    puff = signal.lfilter(*signal.butter(2, [500 / (SR / 2), 3500 / (SR / 2)], "band"), rng.standard_normal(n))
    puff *= np.exp(-0.5 * ((t - 0.79) / 0.06) ** 2) * 0.35
    click = np.zeros(n); ci = int(0.86 * SR)
    click[ci:ci + int(0.02 * SR)] = np.sin(2 * np.pi * 1600 * t[: int(0.02 * SR)]) * np.exp(-t[: int(0.02 * SR)] / 0.004)
    x = paper + puff + 0.3 * click
    return finish(to_stereo(x), peak=0.55, hp=120)

def s_complete():
    # Duas notas ascendentes brilhantes (Sol5 -> Dó6 -> Mi6 sutil): 'bling' suave.
    notes = [(0.00, bell(hz("G5"), 0.6, tau=0.13, bright=0.45, vel=0.65)),
             (0.10, bell(hz("C6"), 1.0, tau=0.28, bright=0.45, vel=0.8)),
             (0.10, bell(hz("E6"), 0.9, tau=0.22, bright=0.3, vel=0.25))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.22, decay=0.5)), peak=0.55)

def s_screen():
    # Obturador moderno e seco: dois cliques curtos (abre/fecha) com leve corpo, sem metal.
    n = int(SR * 0.22); t = np.arange(n) / SR
    def click(at, f, tau, g):
        y = np.zeros(n); i = int(at * SR); m = int(0.05 * SR)
        tt = np.arange(m) / SR
        nz = signal.lfilter(*signal.butter(2, [1500 / (SR / 2), 7000 / (SR / 2)], "band"), rng.standard_normal(m))
        y[i:i + m] = g * (nz * np.exp(-tt / tau) * 0.7 + np.sin(2 * np.pi * f * tt) * np.exp(-tt / (tau * 1.5)) * 0.6)
        return y
    x = click(0.000, 900, 0.006, 1.0) + click(0.055, 620, 0.009, 0.75)
    return finish(to_stereo(x), peak=0.55, hp=120)

def s_device_added():
    notes = [(0.00, bell(hz("C5"), 0.5, tau=0.12, bright=0.3, vel=0.7)), (0.11, bell(hz("G5"), 0.8, tau=0.22, bright=0.32, vel=0.8))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.2, decay=0.4)), peak=0.52)

def s_device_removed():
    notes = [(0.00, bell(hz("G5"), 0.5, tau=0.12, bright=0.3, vel=0.7)), (0.11, bell(hz("C5"), 0.8, tau=0.22, bright=0.3, vel=0.75))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.2, decay=0.4)), peak=0.50)

def s_power_plug():
    # Toque curto com 'brilho' ascendente: nota + glissando agudo rápido (tipo MagSafe, sem copiar).
    t = t_axis(0.5)
    f = hz("A5") * (1 + 0.5 * (1 - np.exp(-t / 0.05)))
    ph = 2 * np.pi * np.cumsum(f) / SR
    sweep = np.sin(ph) * np.exp(-t / 0.09) * 0.5
    notes = [(0.0, bell(hz("A4"), 0.5, tau=0.16, bright=0.3, vel=0.7)), (0.015, sweep), (0.06, bell(hz("E6"), 0.6, tau=0.2, bright=0.3, vel=0.45))]
    return finish(to_stereo(reverb(mix(*notes), wet=0.16, decay=0.3)), peak=0.50)

def s_power_unplug():
    notes = [(0.0, bell(hz("D5"), 0.6, tau=0.17, bright=0.25, vel=0.7))]
    t = t_axis(0.4)
    f = hz("E5") * (1 - 0.25 * (1 - np.exp(-t / 0.08)))
    sweep = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.08) * 0.35
    notes.append((0.0, sweep))
    return finish(to_stereo(reverb(mix(*notes), wet=0.14, decay=0.3)), peak=0.44)

def s_battery_low():
    # Pulso duplo grave e suave (Ré3 + Lá3), sem susto.
    def pulse(at):
        return [(at, soft(hz("D3"), 0.34, tau=0.11, vel=0.8, harm=(1.0, 0.3, 0.08))),
                (at, soft(hz("A3"), 0.34, tau=0.11, vel=0.45, harm=(1.0, 0.2)))]
    notes = pulse(0.0) + pulse(0.26)
    return finish(to_stereo(reverb(mix(*notes), wet=0.12, decay=0.3)), peak=0.55)

def s_volume():
    # 'pop' curto e neutro (Dó6), ~90 ms.
    x = woodpop(hz("C6"), 0.11, tau=0.018, vel=0.9)
    return finish(to_stereo(x), peak=0.42, hp=120)

def s_button():
    # Micro-clique tátil (~40 ms), bem sutil.
    m = int(0.045 * SR); tt = np.arange(m) / SR
    y = np.sin(2 * np.pi * 1900 * tt) * np.exp(-tt / 0.005) + 0.4 * signal.lfilter(*signal.butter(2, [2500 / (SR / 2), 8000 / (SR / 2)], "band"), rng.standard_normal(m)) * np.exp(-tt / 0.003)
    return finish(to_stereo(y), peak=0.32, hp=200)

SOUNDS = {
    "desktop-login": s_desktop_login, "desktop-logout": s_desktop_logout,
    "service-login": s_service_login, "service-logout": s_service_logout,
    "message-new-instant": s_message, "bell": s_bell,
    "dialog-warning": s_warning, "dialog-error": s_error,
    "trash-empty": s_trash, "complete": s_complete, "screen-capture": s_screen,
    "device-added": s_device_added, "device-removed": s_device_removed,
    "power-plug": s_power_plug, "power-unplug": s_power_unplug, "battery-low": s_battery_low,
    "audio-volume-change": s_volume, "button-pressed": s_button,
}
# Reaproveitamentos pedidos: o mesmo som serve a mais de um evento (cópias leves, mesmo conteúdo)
ALIASES = {"dialog-information": "bell"}

def write_ogg(name, x, outdir):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, name + ".wav")
        with wave.open(wav, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
        out = os.path.join(outdir, name + ".ogg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "libvorbis", "-q:a", "5", "-map_metadata", "-1", "-fflags", "+bitexact", out], check=True)
    return out

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "assets", "sounds", "gvc", "stereo")
    os.makedirs(outdir, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn()
        p = write_ogg(name, x, outdir)
        print(f"{name:22s} {len(x) / SR:5.2f}s  {os.path.getsize(p) / 1024:5.1f} KB")
    import shutil
    for alias, src in ALIASES.items():
        shutil.copyfile(os.path.join(outdir, src + ".ogg"), os.path.join(outdir, alias + ".ogg"))
        print(f"{alias:22s} = {src}")

if __name__ == "__main__":
    main()
