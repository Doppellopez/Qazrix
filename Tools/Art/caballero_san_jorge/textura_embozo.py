"""Textura propia del embozo del caballero: lino pardo con trama, pliegues y pespunte. Sin imágenes ajenas.

    python Tools/Art/caballero_san_jorge/textura_embozo.py

La textura rodea la cabeza (u: una vuelta, con la cara en el centro) y va del pecho al puente de la nariz (v).
"""
from pathlib import Path

import numpy as np
from PIL import Image

ANCHO, ALTO, HILO = 1024, 256, 6                      # píxeles por hilo: unos 4 mm
BASE = np.array([66, 55, 42], dtype=float)
SALIDA = Path(__file__).resolve().parents[3] / "Assets/_Qazrix/Art/Characters/CaballeroSanJorge/Caballero_Embozo.png"

azar = np.random.default_rng(1229)
y, x = np.mgrid[0:ALTO, 0:ANCHO].astype(float)

# Trama: urdimbre y pasada se cruzan alternándose; cada hilo tiene su tono y su grueso.
urdimbre = azar.normal(0, 1, ANCHO // HILO + 1)[(x // HILO).astype(int)]
pasada = azar.normal(0, 1, ALTO // HILO + 1)[(y // HILO).astype(int)]
encima = ((x // HILO) + (y // HILO)) % 2 == 0
lomo = np.where(encima, np.sin(np.pi * (x % HILO + 0.5) / HILO), np.sin(np.pi * (y % HILO + 0.5) / HILO))
brillo = 0.72 + 0.36 * lomo + 0.07 * np.where(encima, urdimbre, pasada) + azar.normal(0, 0.035, (ALTO, ANCHO))

# Pliegues: la tela cae en arrugas casi horizontales que se comban por delante.
u, v = x / ANCHO, 1 - y / ALTO
comba = v + 0.10 * np.cos(2 * np.pi * (u - 0.5)) + 0.025 * np.sin(2 * np.pi * 3 * u)
brillo *= 1 + 0.16 * np.sin(2 * np.pi * comba * 3.2) + 0.06 * np.sin(2 * np.pi * (comba * 7 + u * 2))

# Borde de arriba doblado, con su pespunte.
brillo[: ALTO // 14] *= 0.82
puntada = (np.abs(y - ALTO // 14) < 2) & (x % 22 < 13)
brillo[puntada] = 1.55

pixeles = np.clip(BASE * brillo[..., None], 0, 255).astype(np.uint8)
Image.fromarray(pixeles, "RGB").save(SALIDA)
print(SALIDA)
