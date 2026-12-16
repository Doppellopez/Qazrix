"""Losas de granito para el suelo de la Plaza de San Jorge (12,8 x 12,8 m, 4096 px).

Hiladas de losas rectangulares grises, de 0,55-0,75 m de alto y 0,8-1,6 m de largo, a tizon, con juntas finas y oscuras
(fotos de la plaza: granito gris liso, no el adoquin pequeno). Mismo grano de fotos que el resto de texturas extensas.

  blender -b --factory-startup -P Tools/Art/malla_v6/losas_granito.py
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
PX = silleria.PX
LADO = int(LADO_M * PX)
ruido = silleria.ruido
rng = np.random.default_rng(41)


def guardar(nombre, datos, calidad):
    img = bpy.data.images.new(nombre, LADO, LADO, alpha=False)
    rgba = np.ones((LADO, LADO, 4), np.float32)
    rgba[..., :3] = datos[::-1]
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(SALIDA / f"{nombre}.jpg")
    img.file_format = "JPEG"
    img.save(quality=calidad)
    bpy.data.images.remove(img)
    print("TEXTURA", nombre)


def cortes(total, minimo, maximo):
    """Longitudes al azar que suman justo 'total'."""
    n = max(2, int(round(total / ((minimo + maximo) / 2))))
    l = rng.uniform(minimo, maximo, n)
    return l * total / l.sum()


# Hiladas y losas (metros -> pixeles)
alto_hilada = cortes(LADO_M, 0.55, 0.75)
borde_y = np.concatenate(([0.0], np.cumsum(alto_hilada))) * PX
fila = np.zeros((LADO, LADO), np.int32)       # numero de losa en cada pixel
dist = np.zeros((LADO, LADO), np.float32)     # distancia (px) al borde de su losa
yy = np.arange(LADO, dtype=np.float32)[:, None]
xx = np.arange(LADO, dtype=np.float32)[None, :]
numero = 0
for h in range(len(alto_hilada)):
    y0, y1 = int(round(borde_y[h])), int(round(borde_y[h + 1]))
    largos = cortes(LADO_M, 0.8, 1.6)
    desde = rng.uniform(0, 1.0) * largos[0]        # tizon: cada hilada empieza en un punto distinto
    bordes_x = (np.concatenate(([0.0], np.cumsum(largos))) - desde) * PX
    bordes_x = np.concatenate((bordes_x, bordes_x + LADO))
    idx = np.searchsorted(bordes_x, np.arange(LADO) + 0.5) - 1
    ids = numero + (idx % len(largos))
    izq = bordes_x[idx]
    der = bordes_x[idx + 1]
    px = np.arange(LADO, dtype=np.float32)
    dx = np.minimum(px - izq, der - px)
    dy = np.minimum(yy[y0:y1] - y0, y1 - 1 - yy[y0:y1])
    fila[y0:y1] = ids[None, :]
    dist[y0:y1] = np.minimum(dx[None, :], dy)
    numero += len(largos)

# La junta no es recta del todo: se curva un poco con ruido
dist = dist + (2.2 * ruido(rng, LADO, LADO, 48) + 0.9 * ruido(rng, LADO, LADO, 12)).astype(np.float32)

paleta = np.array([(0.55, 0.54, 0.52), (0.52, 0.52, 0.51), (0.57, 0.55, 0.51), (0.50, 0.50, 0.50),
                   (0.56, 0.53, 0.49), (0.53, 0.53, 0.54)])
tonos = paleta[rng.integers(len(paleta), size=numero)] * rng.uniform(0.93, 1.07, (numero, 1))
color = tonos[fila]
grano = tf_grano = None
foto = tf.cargar("20261125_184935.jpg")
piedras = [tf.detalle(r, foto, 5, 22) for r in tf.SILLARES]
celda = 128
g = np.zeros((LADO, LADO, 3), np.float32)
for y in range(0, LADO, celda):
    for x in range(0, LADO, celda):
        g[y:y + celda, x:x + celda] = tf.parche(rng, piedras[rng.integers(len(piedras))], celda, celda)
color = color * (1 + (g - 1) * 0.85)
color *= (1 + 0.06 * ruido(rng, LADO, LADO, 256) + 0.05 * ruido(rng, LADO, LADO, 40))[..., None]
# Manchas de uso: mas oscuras en el centro de algunas losas y huellas de ruedas muy suaves
color *= (1 - 0.05 * np.clip(ruido(rng, LADO, LADO, 600), 0, None))[..., None]

junta = np.clip((5.5 - dist) / 3.0, 0, 1)                    # ~1,7 cm de junta
mortero = np.array((0.30, 0.29, 0.27)) * (1 + 0.15 * ruido(rng, LADO, LADO, 6))[..., None]
color = color * (1 - junta[..., None]) + mortero * junta[..., None]
# Canto desgastado: se aclara un poco la arista
canto = np.clip(1 - np.abs(dist - 9.0) / 6.0, 0, 1) * 0.05
color = np.clip(color + canto[..., None], 0, 1)

relieve = 0.62 + 0.20 * np.clip((dist - 3) / 14.0, 0, 1) + 0.05 * ruido(rng, LADO, LADO, 90)
relieve = relieve * (1 - junta) + 0.15 * junta
guardar("losas_granito_color", color, 92)
guardar("losas_granito_normal", silleria.normales(relieve[::-1])[::-1], 95)
