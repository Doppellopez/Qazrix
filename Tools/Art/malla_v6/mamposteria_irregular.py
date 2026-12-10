"""Textura extensa (12,8 x 12,8 m, 4096 px) de mamposteria irregular de piedra clara.

Despiece generado por codigo (Voronoi repetible, como en texturas_grandes.py), con el grano de las fotos propias
de Jorge y tonos fijados a mano. No usa ningun pixel de imagenes de catalogo.

Dos variantes: mamposteria_irregular (clara, por defecto) y mamposteria_irregular_dorada (piedra grande).

  blender -b --factory-startup -P Tools/Art/malla_v6/mamposteria_irregular.py
"""
import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
QAZRIX = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(QAZRIX / "Design" / "Caceres_Digital_Santa_Maria" / "herramientas"))
import silleria  # noqa: E402
import texturas_foto as tf  # noqa: E402

SALIDA = Path(__file__).resolve().parent / "texturas"
LADO_M = 12.8
LADO = int(LADO_M * silleria.PX)
ruido = silleria.ruido

def desenfocar(a, r):
    for eje in (0, 1):
        ancho = [(0, 0)] * a.ndim
        ancho[eje] = (r + 1, r)
        s = np.cumsum(np.pad(a, ancho, mode="reflect"), axis=eje, dtype=np.float64)
        n = a.shape[eje]
        a = ((np.take(s, range(2 * r + 1, 2 * r + 1 + n), eje) - np.take(s, range(n), eje)) / (2 * r + 1))
    return a.astype(np.float32)


def hoja(rng, detalles, lado=384, trozo=48):
    """Grano relativo (media 1) repetible: trozos de los recortes al azar fundidos entre si, sin espejos."""
    suma = np.zeros((lado, lado, 3), np.float32)
    peso = np.zeros((lado, lado, 1), np.float32)
    rampa = np.sin(np.pi * (np.arange(trozo) + 0.5) / trozo).astype(np.float32)
    ventana = np.outer(rampa, rampa)[..., None]
    paso = trozo // 2
    for y in range(0, lado, paso):
        for x in range(0, lado, paso):
            d = detalles[rng.integers(len(detalles))]
            oy, ox = rng.integers(d.shape[0] - trozo), rng.integers(d.shape[1] - trozo)
            donde = np.ix_((y + np.arange(trozo)) % lado, (x + np.arange(trozo)) % lado)
            suma[donde] += (d[oy:oy + trozo, ox:ox + trozo] - 1) * ventana
            peso[donde] += ventana ** 2
    return 1 + suma / np.sqrt(peso)


def guardar(nombre, datos):
    img = bpy.data.images.new(nombre, LADO, LADO, alpha=False)
    rgba = np.ones((LADO, LADO, 4), np.float32)
    rgba[..., :3] = datos[::-1]
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(SALIDA / f"{nombre}.jpg")
    img.file_format = "JPEG"
    img.save(quality=95 if nombre.endswith("normal") else 92)
    bpy.data.images.remove(img)
    print("TEXTURA", nombre)


# nombre: (piedra ancho, alto en metros; tonos de las piedras; tono del mortero; semiancho de la junta en px)
VARIANTES = {
    "mamposteria_irregular_dorada": ((0.58, 0.46), [(0.68, 0.55, 0.34), (0.62, 0.49, 0.29), (0.72, 0.60, 0.40),
                              (0.57, 0.48, 0.34), (0.66, 0.51, 0.28)], (0.74, 0.69, 0.56), 11.0),
    "mamposteria_irregular": ((0.43, 0.37), [(0.83, 0.78, 0.69), (0.79, 0.74, 0.65), (0.86, 0.81, 0.72),
                                (0.76, 0.71, 0.62), (0.81, 0.75, 0.64)], (0.66, 0.60, 0.50), 9.0),
}
NOMBRE = sys.argv[-1] if sys.argv[-1] in VARIANTES else "mamposteria_irregular"
(PIEDRA_W, PIEDRA_H), TONOS, MORTERO, JUNTA = VARIANTES[NOMBRE]

rng = np.random.default_rng(31)
foto = tf.cargar("20261125_184935.jpg")
detalles = [tf.detalle(r, foto, 5, 22) for r in tf.SILLARES]
# Cada hoja mezcla trozos de dos recortes, para que haya piedras mas lisas y mas picadas.
hojas = [hoja(rng, [detalles[k], detalles[(k + 1) % len(detalles)]]) for k in range(len(detalles))]
tonos_base = np.array(TONOS)
mortero_tono = np.array(MORTERO)

# Despiece: piedras de lados casi rectos.
nx, ny = int(round(LADO_M / PIEDRA_W)), int(round(LADO_M / PIEDRA_H))
cw, ch = LADO / nx, LADO / ny
sx = (np.arange(nx) + 0.5 + rng.uniform(-0.40, 0.40, (ny, nx))) * cw
sy = (np.arange(ny)[:, None] + 0.5 + rng.uniform(-0.40, 0.40, (ny, nx))) * ch
yy, xx = np.mgrid[0:LADO, 0:LADO].astype(np.float32)
xx += (7 * ruido(rng, LADO, LADO, 64) + 3 * ruido(rng, LADO, LADO, 16)).astype(np.float32)
yy += (7 * ruido(rng, LADO, LADO, 64) + 3 * ruido(rng, LADO, LADO, 16)).astype(np.float32)
gx, gy = np.floor(xx / cw).astype(np.int32), np.floor(yy / ch).astype(np.int32)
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
del d1, d2, gx, gy

n = nx * ny
cual = rng.integers(len(hojas), size=n)
desfase = rng.integers(0, 4096, size=(n, 2))
filas, columnas = np.mgrid[0:LADO, 0:LADO].astype(np.int32)
grano = np.empty((LADO, LADO, 3), np.float32)
indice = cual[piedra]
for k, h in enumerate(hojas):
    m = indice == k
    p = piedra[m]
    grano[m] = h[(filas[m] + desfase[p, 0]) % h.shape[0], (columnas[m] + desfase[p, 1]) % h.shape[1]]
del filas, columnas, indice

tonos = tonos_base[rng.integers(len(tonos_base), size=n)] * rng.uniform(0.94, 1.05, (n, 1))
color = (tonos[piedra] * (1 + (grano - 1) * 0.55)).astype(np.float32)
detalle = (grano.mean(axis=2) - 1).astype(np.float32)
del grano

junta = np.clip((JUNTA + 4.0 * ruido(rng, LADO, LADO, 40) - borde) / 2.5, 0, 1).astype(np.float32)
mortero = (mortero_tono * (1 + 0.10 * ruido(rng, LADO, LADO, 4) + 0.05 * ruido(rng, LADO, LADO, 24))[..., None]).astype(np.float32)
color = color * (1 - junta[..., None]) + mortero * junta[..., None]
del mortero
color *= (1 + 0.04 * ruido(rng, LADO, LADO, 512) + 0.025 * ruido(rng, LADO, LADO, 128))[..., None]

# Cada piedra sobresale con el canto biselado y una cara algo inclinada.
inclina = rng.uniform(-0.0012, 0.0012, (n, 2))
cara = ((xx - sx.ravel()[piedra]) * inclina[piedra, 0] + (yy - sy.ravel()[piedra]) * inclina[piedra, 1])
cara[np.abs(cara) > 0.2] = 0
del xx, yy
relieve = 0.30 + 0.45 * np.sqrt(np.clip((borde - JUNTA) / 16.0, 0, 1)) + cara + 0.4 * detalle + 0.08 * ruido(rng, LADO, LADO, 32)
relieve = np.clip(relieve * (1 - junta) + (0.22 + 0.25 * detalle) * junta, 0, 1)

# Sombra de la junta, como en la muestra: la luz viene de arriba a la izquierda.
sombra = np.clip(np.roll(relieve, (9, 7), (0, 1)) - relieve - 0.08, 0, 0.4)
color_final = np.clip(color * (1 - 0.55 * desenfocar(sombra, 2))[..., None], 0, 1)

SALIDA.mkdir(exist_ok=True)
guardar(f"{NOMBRE}_color", color_final)
guardar(f"{NOMBRE}_normal", silleria.normales(relieve[::-1])[::-1])
