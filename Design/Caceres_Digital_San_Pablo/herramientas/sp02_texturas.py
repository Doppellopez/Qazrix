"""Texturas de la iglesia de San Pablo: mamposteria irregular y sillares de granito, con paleta muestreada de la foto
referencias/commons/fachada_zarateman_1.jpg (Zarateman, CC BY-SA 3.0): lo derivado va con la misma licencia y atribucion.
Idea y codigo como en Veletas/ve03_texturas.py.   python herramientas/sp02_texturas.py
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RAIZ = Path(__file__).resolve().parents[1]
foto = Image.open(RAIZ / "referencias" / "commons" / "fachada_zarateman_1.jpg").convert("RGB")


def paleta(caja, umbral, lmin):
    m = np.asarray(foto.crop(caja)).reshape(-1, 3).astype(float)
    mortero = tuple(int(c) for c in np.percentile(m, 65, axis=0))
    lum = m.mean(axis=1)
    st = m[(np.abs(m - np.array(mortero)).sum(axis=1) > umbral) & (lum > lmin)]
    medio = np.median(st, axis=0)
    return mortero, 0.45 * st + 0.55 * medio                                         # misma gama que la foto, sin colores sueltos


rnd = random.Random(1492)
N = 2048


def piedra(dr, cx, cy, rx, ry, rot, color):
    k = rnd.randint(9, 13)
    pts = []
    for i in range(k):
        a = 2 * math.pi * i / k
        r = rnd.uniform(0.9, 1.08)
        x, y = rx * r * math.cos(a), ry * r * math.sin(a)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)))
    for dx in (-N, 0, N):
        for dy in (-N, 0, N):
            dr.polygon([(x + dx, y + dy) for x, y in pts], fill=color)


def mamposteria():
    mortero, piedras = paleta((650, 320, 780, 740), 30, 70)                          # lienzo del abside, sin huecos
    im = Image.new("RGB", (N, N), mortero)
    dr = ImageDraw.Draw(im)
    y = 0.0
    while y < N:
        alto = rnd.uniform(70, 120)
        x = rnd.uniform(0, 80)
        while x < N + 60:
            ancho = rnd.uniform(60, 200)
            base = piedras[rnd.randrange(len(piedras))]
            col = tuple(int(min(255, max(0, c * rnd.uniform(0.9, 1.1)))) for c in base)
            piedra(dr, x + ancho / 2, y + alto / 2 + rnd.uniform(-8, 8), ancho / 2 - 2, alto / 2 - 2, rnd.uniform(-0.15, 0.15), col)
            x += ancho + rnd.uniform(2, 6)
        y += alto + rnd.uniform(2, 6)
    im = im.filter(ImageFilter.GaussianBlur(1.5))
    arr = np.clip(np.asarray(im).astype(float) + np.random.default_rng(3).normal(0, 6, (N, N, 1)), 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(RAIZ / "texturas" / "mamposteria_iglesia.jpg", quality=92)


def sillares():
    mortero, piedras = paleta((1170, 270, 1440, 520), 18, 80)                        # sillares de granito de la espadaña
    im = Image.new("RGB", (N, N), tuple(int(c * 0.82) for c in mortero))
    dr = ImageDraw.Draw(im)
    y = 0
    while y < N:
        alto = rnd.choice((150, 170, 190))
        x = rnd.uniform(0, 120)
        while x < N + 200:
            ancho = rnd.choice((260, 330, 400))
            base = piedras[rnd.randrange(len(piedras))]
            col = tuple(int(min(255, c * rnd.uniform(0.95, 1.1))) for c in base)
            for dx in (-N, 0, N):
                dr.rectangle((x + dx + 4, y + 4, x + dx + ancho - 4, y + alto - 4), fill=col)
            x += ancho
        y += alto
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    arr = np.clip(np.asarray(im).astype(float) + np.random.default_rng(4).normal(0, 5, (N, N, 1)), 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(RAIZ / "texturas" / "sillares_granito.jpg", quality=92)


mamposteria()
sillares()
print("texturas escritas")
