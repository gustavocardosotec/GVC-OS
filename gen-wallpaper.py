#!/usr/bin/env python3
"""GVC OS 0.4 "Aurora": gera o papel de parede (SVG editável + PNG) a partir da geometria medida
na referência 1920x1200. Só precisa de Pillow e numpy; não depende de rsvg/ImageMagick.

Uso: python3 build/gen-wallpaper.py   ->  assets/wallpaper/gvc-wallpaper.svg, wallpaper.png,
                                           wallpaper-light.png, wallpaper-blur.png, wallpaper-blur-light.png
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1200
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "wallpaper")

TOP = [(-40, 375), (0, 361), (120, 324), (240, 303), (360, 299), (480, 312), (600, 339), (720, 379), (840, 432),
       (960, 485), (1080, 521), (1200, 539), (1300, 540), (1420, 527), (1540, 500), (1660, 468), (1780, 449),
       (1920, 432), (1960, 425)]
BOT = [(1960, 598), (1900, 577), (1800, 615), (1680, 651), (1560, 677), (1440, 693), (1320, 698), (1200, 693),
       (1080, 678), (960, 654), (840, 621), (720, 578), (600, 543), (480, 521), (360, 513), (240, 521), (120, 543),
       (0, 580), (-40, 590)]
LEAF_TOP = [(1305, 440), (1360, 413), (1420, 387), (1480, 362), (1540, 337), (1600, 314), (1660, 291), (1720, 270),
            (1780, 251), (1840, 233), (1900, 217), (1960, 205)]
LEAF_BOT = [(1960, 330), (1900, 360), (1800, 405), (1700, 445), (1650, 462), (1600, 464), (1540, 467), (1480, 467),
            (1420, 464), (1360, 455), (1305, 440)]
WEDGE_TOP = [(1660, 462), (1720, 430), (1800, 395), (1900, 360), (1960, 340)]
WEDGE_BOT = [(1960, 436), (1900, 437), (1840, 441), (1780, 449), (1720, 458), (1660, 468)]
RED1 = [(-40, 890), (0, 880), (80, 859), (160, 845), (240, 836), (320, 833), (400, 835), (480, 842), (560, 854),
        (640, 869), (720, 887), (800, 908), (880, 930), (960, 955), (1040, 978), (1120, 996), (1200, 1008),
        (1280, 1016), (1360, 1017), (1440, 1013), (1520, 1004), (1600, 989), (1680, 970), (1760, 948),
        (1840, 921), (1919, 893), (1960, 880)]
RED2 = [(-40, 994), (0, 987), (80, 970), (160, 959), (240, 952), (320, 949), (400, 950), (480, 955), (560, 962),
        (640, 973), (720, 986), (800, 1001), (880, 1018), (960, 1040), (1040, 1058), (1120, 1075), (1200, 1085),
        (1280, 1090), (1360, 1088), (1440, 1080), (1520, 1068), (1600, 1058), (1680, 1050), (1760, 1034),
        (1840, 1016), (1919, 997), (1960, 990)]


def bezier_segments(pts):
    out, n = [], len(pts)
    for i in range(n - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out.append((p1, c1, c2, p2))
    return out


def svg_path(pts, move=True):
    d = ("M" if move else "L") + f"{pts[0][0]} {pts[0][1]}"
    for _p1, c1, c2, p2 in bezier_segments(pts):
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]} {p2[1]}"
    return d


def sample(pts, steps=24):
    out = []
    for p1, c1, c2, p2 in bezier_segments(pts):
        for k in range(steps):
            t = k / steps
            u = 1 - t
            out.append((u**3 * p1[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * p2[0],
                        u**3 * p1[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * p2[1]))
    out.append(pts[-1])
    return out


def closed(top, bottom=None, floor=None):
    """Polígono: curva `top` + (curva `bottom` já em ordem inversa) ou piso reto."""
    poly = sample(top)
    if bottom is not None:
        poly += sample(bottom)
    else:
        poly += [(top[-1][0], floor), (top[0][0], floor)]
    return poly


def shapes():
    return {
        "band": closed(TOP, BOT),
        "leaf": closed(LEAF_TOP, LEAF_BOT),
        "wedge": closed(WEDGE_TOP, WEDGE_BOT),
        "red1": closed(RED1, floor=1240),
        "red2": closed(RED2, floor=1240),
    }


def mask(poly, blur=2.5, ss=2):
    img = Image.new("L", (W * ss, H * ss), 0)
    ImageDraw.Draw(img).polygon([(x * ss, y * ss) for x, y in poly], fill=255)
    img = img.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(img, dtype=np.float32)[..., None] / 255.0


def hgrad(stops):
    xs = np.linspace(0, 1, W)
    offs = [s[0] for s in stops]
    chan = [np.interp(xs, offs, [s[1][c] for s in stops]) for c in range(3)]
    return np.stack(chan, -1)[None, :, :].repeat(H, 0).astype(np.float32)


def vgrad(y0, y1, c0, c1):
    ys = np.clip((np.arange(H) - y0) / float(y1 - y0), 0, 1)
    arr = np.array(c0)[None, :] * (1 - ys[:, None]) + np.array(c1)[None, :] * ys[:, None]
    return arr[:, None, :].repeat(W, 1).astype(np.float32)


def solid(color):
    return np.ones((H, W, 3), np.float32) * np.array(color, np.float32)


def render(light=False):
    base = solid((234, 241, 244) if light else (2, 5, 10))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt(((xx - 1580) / 1000.0) ** 2 + ((yy - 90) / 720.0) ** 2)
    alpha = np.interp(dist, [0, .55, 1], [.52, .25, 0])[..., None]
    if light:  # no claro o brilho vira um véu azul-gelo bem leve
        alpha = alpha * .35
        img = base * (1 - alpha) + np.array((93, 182, 201), np.float32) * alpha
    else:
        img = base * (1 - alpha) + np.array((31, 125, 156), np.float32) * alpha
    m = {k: mask(v) for k, v in shapes().items()}
    teal = hgrad([(0, (33, 68, 78)), (.2, (34, 71, 81)), (.5, (37, 82, 93)), (.78, (48, 102, 118)), (1, (54, 114, 128))])
    for name, layer in (("band", teal), ("leaf", solid((47, 102, 118))), ("wedge", solid((74, 149, 167))),
                        ("red1", vgrad(830, 1010, (191, 74, 95), (186, 70, 89))),
                        ("red2", vgrad(950, 1200, (215, 85, 106), (208, 79, 101)))):
        img = img * (1 - m[name]) + layer * m[name]
    return np.clip(img, 0, 255).astype(np.uint8)


def blurred(arr, radius=44):
    # blur(44px) brightness(.7) saturate(1.3) do launcher, pré-calculado (GTK3 não tem backdrop-filter)
    img = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(radius * 0.5))
    a = np.asarray(img, dtype=np.float32) * 0.7
    gray = a.mean(-1, keepdims=True)
    a = gray + (a - gray) * 1.3
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def write_svg(path):
    s = shapes()  # noqa: F841 (garante que a geometria é válida)
    band = svg_path(TOP) + " " + svg_path(BOT, move=False) + " Z"
    leaf = svg_path(LEAF_TOP) + " " + svg_path(LEAF_BOT, move=False) + " Z"
    wedge = svg_path(WEDGE_TOP) + " " + svg_path(WEDGE_BOT, move=False) + " Z"
    red1 = svg_path(RED1) + " L1960 1240 L-40 1240 Z"
    red2 = svg_path(RED2) + " L1960 1240 L-40 1240 Z"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1200" viewBox="0 0 1920 1200">
<!-- GVC OS 0.4 "Aurora": ondas petróleo e coral sobre fundo quase preto. Gerado por build/gen-wallpaper.py -->
<defs>
<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="1580" cy="90" r="1000" gradientTransform="translate(1580 90) scale(1 .72) translate(-1580 -90)"><stop offset="0" stop-color="#1f7d9c" stop-opacity=".52"/><stop offset=".55" stop-color="#1f7d9c" stop-opacity=".25"/><stop offset="1" stop-color="#1f7d9c" stop-opacity="0"/></radialGradient>
<linearGradient id="teal" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1920" y2="0"><stop offset="0" stop-color="#21444e"/><stop offset=".2" stop-color="#224751"/><stop offset=".5" stop-color="#25525d"/><stop offset=".78" stop-color="#306676"/><stop offset="1" stop-color="#367280"/></linearGradient>
<linearGradient id="red1" gradientUnits="userSpaceOnUse" x1="0" y1="830" x2="0" y2="1010"><stop offset="0" stop-color="#bf4a5f"/><stop offset="1" stop-color="#ba4659"/></linearGradient>
<linearGradient id="red2" gradientUnits="userSpaceOnUse" x1="0" y1="950" x2="0" y2="1200"><stop offset="0" stop-color="#d7556a"/><stop offset="1" stop-color="#d04f65"/></linearGradient>
<filter id="soft" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="2.5"/></filter>
</defs>
<rect width="1920" height="1200" fill="#02050a"/>
<rect width="1920" height="1200" fill="url(#glow)"/>
<g filter="url(#soft)">
<path d="{band}" fill="url(#teal)"/>
<path d="{leaf}" fill="#2f6676"/>
<path d="{wedge}" fill="#4a95a7"/>
<path d="{red1}" fill="url(#red1)"/>
<path d="{red2}" fill="url(#red2)"/>
</g>
</svg>
'''
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(svg)


def main():
    os.makedirs(OUT, exist_ok=True)
    dark = render(False)
    light = render(True)
    Image.fromarray(dark).save(os.path.join(OUT, "wallpaper.png"), optimize=True)
    Image.fromarray(light).save(os.path.join(OUT, "wallpaper-light.png"), optimize=True)
    blurred(dark).save(os.path.join(OUT, "wallpaper-blur.png"), optimize=True)
    blurred(light).save(os.path.join(OUT, "wallpaper-blur-light.png"), optimize=True)
    write_svg(os.path.join(OUT, "gvc-wallpaper.svg"))
    print("[wallpaper] gerado em", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
