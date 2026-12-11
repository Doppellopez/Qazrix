"""Texturas de las Veletas: mamposteria irregular sin espejos (piedras dibujadas con la paleta de la foto de 2012) y teja.

La paleta (colores de las piedras y del mortero) se muestrea de referencias/commons/fachada_jesusccastillo_2012.jpg
(Jesusccastillo, CC BY-SA 3.0 es): lo derivado va con la misma licencia y atribucion.

python herramientas/ve03_texturas.py          (usa Pillow y numpy)
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RAIZ = Path(__file__).resolve().parents[1]
foto = Image.open(RAIZ / "referencias" / "commons" / "fachada_jesusccastillo_2012.jpg").convert("RGB")
muestra = np.asarray(foto.crop((60, 560, 800, 740))).reshape(-1, 3).astype(float)       # lienzo de mamposteria sin huecos
mortero = tuple(int(c) for c in np.percentile(muestra, 65, axis=0))
lum = muestra.mean(axis=1)
piedras = muestra[(np.abs(muestra - np.array(mortero)).sum(axis=1) > 30) & (lum > 85)]                # lo que se aparta del mortero
rnd = random.Random(1229)
N = 2048                                                                                # 3,2 m por lado -> 640 px/m


def piedra(draw, cx, cy, rx, ry, rot, color):
    pts = []
    k = rnd.randint(9, 13)
    for i in range(k):
        a = 2 * math.pi * i / k
        r = rnd.uniform(0.88, 1.1)
        x, y = rx * r * math.cos(a), ry * r * math.sin(a)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)))
    for dx in (-N, 0, N):                                                                # envuelve en los bordes (sin costuras)
        for dy in (-N, 0, N):
            draw.polygon([(x + dx, y + dy) for x, y in pts], fill=color)


im = Image.new("RGB", (N, N), mortero)
dr = ImageDraw.Draw(im)
# hiladas irregulares: filas de ~19 cm con piedras de 12 a 34 cm
y = 0.0
while y < N:
    alto = rnd.uniform(70, 115)
    x = rnd.uniform(0, 80)
    while x < N + 60:
        ancho = rnd.uniform(60, 190)
        base = piedras[rnd.randrange(len(piedras))] if len(piedras) else np.array(mortero)
        tono = rnd.uniform(0.9, 1.12)
        col = tuple(int(min(255, max(0, c * tono))) for c in base)
        piedra(dr, x + ancho / 2, y + alto / 2 + rnd.uniform(-10, 10), ancho / 2 - 2, alto / 2 - 2, rnd.uniform(-0.18, 0.18), col)
        x += ancho + rnd.uniform(2, 6)
    y += alto + rnd.uniform(2, 6)
im = im.filter(ImageFilter.GaussianBlur(1.6))
ruido = np.random.default_rng(7).normal(0, 7, (N, N, 1))
arr = np.clip(np.asarray(im).astype(float) + ruido, 0, 255).astype(np.uint8)
Image.fromarray(arr).save(RAIZ / "texturas" / "mamposteria_fachada.jpg", quality=92)

# teja curva: hileras de canales con variacion de tono
M = 1024
t = Image.new("RGB", (M, M))
td = ImageDraw.Draw(t)
rnd2 = random.Random(5)
ancho_canal = 64
for fila in range(0, M, 4):
    pass
for cx in range(0, M, ancho_canal):
    for yy in range(0, M, 96):
        tono = rnd2.uniform(0.8, 1.1)
        col = (int(150 * tono), int(66 * tono), int(40 * tono))
        td.rectangle((cx, yy, cx + ancho_canal, yy + 96), fill=col)
        td.rectangle((cx, yy, cx + ancho_canal, yy + 8), fill=(int(95 * tono), int(40 * tono), int(26 * tono)))
    td.rectangle((cx, 0, cx + 6, M), fill=(88, 38, 25))
t = t.filter(ImageFilter.GaussianBlur(1.2))
t.save(RAIZ / "texturas" / "teja.jpg", quality=92)
print("texturas escritas")
