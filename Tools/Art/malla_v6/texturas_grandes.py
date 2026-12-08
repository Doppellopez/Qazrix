"""Texturas extensas (12,8 x 12,8 m, 4096 px) para las fachadas de las zonas detalladas.

Mismo metodo que la silleria de Santa Maria (texturas_foto.py): despiece generado por codigo, con el grano y los
tonos de las fotos propias. Con una repeticion tan grande las paredes no se ven como un mosaico.

  blender -b --factory-startup -P Tools/Art/malla_v6/texturas_grandes.py
"""
import sys
from pathlib import Path

import bpy
import numpy as np

QAZRIX = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(QAZRIX / "Design" / "Caceres_Digital_Santa_Maria" / "herramientas"))
import silleria  # noqa: E402

LADO_M = 12.8
silleria.ANCHO_M = silleria.ALTO_M = LADO_M
import texturas_foto as tf  # noqa: E402

SALIDA = Path(__file__).resolve().parent / "texturas"
SALIDA.mkdir(exist_ok=True)
PX = silleria.PX
LADO = int(LADO_M * PX)
ruido = silleria.ruido


def guardar(nombre, datos):
    """datos con la fila 0 arriba."""
    img = bpy.data.images.new(nombre, LADO, LADO, alpha=False)
    rgba = np.ones((LADO, LADO, 4), np.float32)
    rgba[..., :3] = datos[::-1]
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(SALIDA / f"{nombre}.jpg")
    img.file_format = "JPEG"
    img.save(quality=95 if nombre.endswith("normal") else 92)
    bpy.data.images.remove(img)
    print("TEXTURA", nombre)


def normales(relieve):
    """Fila 0 arriba (silleria.normales espera la fila 0 abajo)."""
    return silleria.normales(relieve[::-1])[::-1]


def grano_de_fotos(rng):
    foto = tf.cargar("20261125_184935.jpg")
    piedras = [tf.detalle(r, foto, 5, 22) for r in tf.SILLARES]
    celda = 128
    grano = np.zeros((LADO, LADO, 3), np.float32)
    for y in range(0, LADO, celda):
        for x in range(0, LADO, celda):
            grano[y:y + celda, x:x + celda] = tf.parche(rng, piedras[rng.integers(len(piedras))], celda, celda)
    return grano


def mamposteria(rng, grano):
    """Piedras irregulares: Voronoi repetible sobre una rejilla desordenada de 0,34 x 0,27 m."""
    nx, ny = int(round(LADO_M / 0.34)), int(round(LADO_M / 0.27))
    cw, ch = LADO / nx, LADO / ny
    sx = (np.arange(nx) + 0.5 + rng.uniform(-0.42, 0.42, (ny, nx))) * cw
    sy = (np.arange(ny)[:, None] + 0.5 + rng.uniform(-0.42, 0.42, (ny, nx))) * ch
    yy, xx = np.mgrid[0:LADO, 0:LADO].astype(np.float32)
    xx += (14 * ruido(rng, LADO, LADO, 64) + 5 * ruido(rng, LADO, LADO, 16)).astype(np.float32)
    yy += (14 * ruido(rng, LADO, LADO, 64) + 5 * ruido(rng, LADO, LADO, 16)).astype(np.float32)
    gx, gy = np.floor(xx / cw).astype(int), np.floor(yy / ch).astype(int)
    d1 = np.full((LADO, LADO), 1e9, np.float32)
    d2 = d1.copy()
    piedra = np.zeros((LADO, LADO), np.int32)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            cx, cy = (gx + i) % nx, (gy + j) % ny
            px = sx[cy, cx] + np.floor((gx + i) / nx) * LADO
            py = sy[cy, cx] + np.floor((gy + j) / ny) * LADO
            d = np.hypot(xx - px, yy - py).astype(np.float32)
            mejor = d < d1
            d2 = np.where(mejor, d1, np.minimum(d2, d))
            piedra = np.where(mejor, cy * nx + cx, piedra)
            d1 = np.where(mejor, d, d1)
    borde = (d2 - d1) * 0.5
    del d1, d2, xx, yy
    paleta = np.array([(0.66, 0.56, 0.43), (0.58, 0.50, 0.40), (0.52, 0.48, 0.43), (0.62, 0.50, 0.38),
                       (0.45, 0.40, 0.35), (0.70, 0.62, 0.50), (0.55, 0.43, 0.33)])
    tonos = paleta[rng.integers(len(paleta), size=nx * ny)] * rng.uniform(0.9, 1.1, (nx * ny, 1))
    color = tonos[piedra] * (1 + (grano - 1) * 0.9)
    junta = np.clip((7.0 + 3.0 * ruido(rng, LADO, LADO, 40) - borde) / 3.0, 0, 1)
    mortero = np.array((0.60, 0.53, 0.43)) * (1 + 0.09 * ruido(rng, LADO, LADO, 4) + 0.07 * ruido(rng, LADO, LADO, 24))[..., None]
    color = color * (1 - junta[..., None]) + mortero * junta[..., None]
    color *= (1 + 0.07 * ruido(rng, LADO, LADO, 512) + 0.04 * ruido(rng, LADO, LADO, 128))[..., None]
    relieve = 0.25 + 0.55 * np.sqrt(np.clip(borde / 26.0, 0, 1)) + 0.12 * ruido(rng, LADO, LADO, 32)
    relieve = relieve * (1 - junta) + 0.22 * junta
    return np.clip(color, 0, 1), np.clip(relieve, 0, 1)


color, relieve, _ = tf.silleria()
guardar("silleria_grande_color", color)
guardar("silleria_grande_normal", normales(relieve))
gris = color @ np.array([0.2126, 0.7152, 0.0722])
guardar("enlosado_grande_color", np.clip((color * 0.2 + gris[..., None] * 0.8) * 0.9, 0, 1))
del color, gris

rng = np.random.default_rng(23)
grano = grano_de_fotos(rng)
color, rel = mamposteria(rng, grano)
guardar("mamposteria_grande_color", color)
guardar("mamposteria_grande_normal", normales(rel))
del color, rel

manchas = 0.07 * ruido(rng, LADO, LADO, 640) + 0.05 * ruido(rng, LADO, LADO, 160) + 0.03 * ruido(rng, LADO, LADO, 32)
guardar("granito_grande_color", np.clip(tf.PIEDRA * (1 + (grano - 1) * 0.7) * (1 + manchas)[..., None], 0, 1))
cal = np.array((0.88, 0.85, 0.78)) * (1 + manchas * 0.8 + 0.025 * ruido(rng, LADO, LADO, 6))[..., None]
guardar("cal_grande_color", np.clip(cal, 0, 1))
