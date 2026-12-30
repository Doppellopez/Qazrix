"""Textura propia del embozo del caballero: lana y lino pardos, tejidos a mano. Sin imágenes ajenas.

    python Tools/Art/caballero_san_jorge/textura_embozo.py

La textura rodea la cabeza (u: una vuelta, con la cara en el centro) y va del pecho al puente de la nariz (v). Las arrugas
grandes las pone la malla (caballero.py); aquí van el tejido, con hilos desiguales, la pelusa y el desgaste.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ANCHO, ALTO = 1024, 384
BASE = np.array([84, 70, 52], dtype=float)
SALIDA = Path(__file__).resolve().parents[3] / "Assets/_Qazrix/Art/Characters/CaballeroSanJorge/Caballero_Embozo.png"

azar = np.random.default_rng(1229)
y, x = np.mgrid[0:ALTO, 0:ANCHO].astype(float)


def ruido(celda_x, celda_y):
    """Ruido suave entre -1 y 1 que se repite al dar la vuelta en u."""
    nx, ny = max(2, ANCHO // celda_x), ALTO // celda_y + 3
    rejilla = azar.uniform(-1, 1, (ny, nx))
    fx, fy = x / ANCHO * nx, y / celda_y
    ix, iy = fx.astype(int), fy.astype(int)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a, b = rejilla[iy, ix % nx], rejilla[iy, (ix + 1) % nx]
    c, d = rejilla[iy + 1, ix % nx], rejilla[iy + 1, (ix + 1) % nx]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def hilos(posicion, largo):
    """Para cada píxel, qué hilo le toca y por dónde lo cruza (0..1). Cada hilo tiene su grueso."""
    gruesos = azar.uniform(4.0, 8.0, largo)
    bordes = np.concatenate([[0], np.cumsum(gruesos)]) - 12
    n = np.clip(np.searchsorted(bordes, posicion, side="right") - 1, 0, largo - 1)
    return n, np.clip((posicion - bordes[n]) / gruesos[n], 0, 1)


# Los hilos no van rectos: la tela está dada de sí.
ni, ti = hilos(x + 3.0 * ruido(40, 55) + 1.2 * ruido(9, 11), ANCHO // 4 + 16)
nj, tj = hilos(y + 3.0 * ruido(60, 36) + 1.2 * ruido(12, 8), ALTO // 4 + 16)
encima = (ni + nj) % 2 == 0
a_lo_ancho = np.where(encima, ti, tj)          # a través del hilo que queda arriba
a_lo_largo = np.where(encima, tj, ti)
relieve = np.sin(np.pi * a_lo_ancho) ** 0.6 * (0.75 + 0.25 * np.sin(np.pi * a_lo_largo))

tono_i = azar.normal(0, 1, ni.max() + 1)[ni]
tono_j = azar.normal(0, 1, nj.max() + 1)[nj]
brillo = 0.70 + 0.34 * relieve + 0.07 * np.where(encima, tono_i, tono_j)

# Motas de hilatura (nudos y partes más gordas), pelusa, tinte desigual y suciedad abajo.
brillo += 0.20 * np.clip(ruido(26, 4) - 0.45, 0, None) / 0.55 - 0.14 * np.clip(-ruido(4, 30) - 0.55, 0, None) / 0.45
brillo += 0.07 * ruido(3, 3) + 0.04 * azar.normal(0, 1, (ALTO, ANCHO))
brillo *= 1 + 0.12 * ruido(150, 120) + 0.08 * ruido(45, 40)
v = 1 - y / ALTO
brillo *= 1 - 0.20 * np.clip((0.22 - v) / 0.22, 0, 1) * (0.7 + 0.3 * ruido(30, 30))

# Dobladillo de arriba: tela doblada, con su sombra y unas puntadas cortas y desiguales.
dobladillo = ALTO // 13
brillo *= np.where(y < dobladillo, 0.90 + 0.18 * np.sin(np.pi * y / dobladillo), 1.0)
brillo *= 1 - 0.28 * np.exp(-((y - dobladillo - 2) / 2.5) ** 2)
puntada = (np.abs(y - (dobladillo - 6 + 1.5 * ruido(30, 30))) < 1.3) & ((x + 3 * ruido(17, 17)) % 15 < 7)
brillo = np.where(puntada, brillo * 1.28, brillo)

calor = 1 + 0.05 * ruido(90, 70)[..., None] * np.array([1.0, 0.2, -0.8])
pixeles = np.clip(BASE * brillo[..., None] * calor, 0, 255).astype(np.uint8)
Image.fromarray(pixeles, "RGB").save(SALIDA)
print(SALIDA)
