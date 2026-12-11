"""Texturas del Arco del Cristo a partir de la foto de Wikimedia Commons «ArcodelCristo.JPG» (Caligatus, dominio publico).

  blender -b --factory-startup -P Tools/Art/malla_v6/arco_cristo_textura.py

Escala de la foto, estimada sobre el vano (unos 3,15 m): 200 px de la version de 960 x 1280 son 1 m. El eje del arco esta en
el pixel 570 y el suelo del vano en la fila 1150: la foto cubre de -2,85 a 1,95 m de ancho, que es lo que mide el bloque.

Nada se repite: la fachada es la foto tal cual (sus dos ventanas, tapadas) y el resto es silleria compuesta piedra a piedra,
cada una con un recorte de la foto, girado y matizado al azar.
"""
import bpy
import numpy as np
from pathlib import Path

QAZRIX = Path(__file__).resolve().parents[3]
FOTO = QAZRIX / "Photos" / "Albarranas_Commons" / "Cristo__ArcodelCristo.webp"
SALIDA = QAZRIX / "Assets" / "_Qazrix" / "Art" / "Environment" / "V6" / "Textures"

imagen = bpy.data.images.load(str(FOTO))
ancho, alto = imagen.size
assert (ancho, alto) == (960, 1280), (ancho, alto)
datos = np.empty(ancho * alto * 4, dtype=np.float32)
imagen.pixels.foreach_get(datos)
foto = datos.reshape(alto, ancho, 4)[::-1].copy()      # fila 0 = arriba
azar = np.random.default_rng(1229)

# Caras de sillares de la foto (x0, y0, x1, y1), sin juntas.
GRANOS = [foto[y0:y1, x0:x1].copy() for x0, y0, x1, y1 in (
    (700, 112, 780, 168), (835, 238, 935, 295), (722, 245, 815, 295), (600, 135, 690, 170), (515, 140, 575, 175),
    (60, 490, 165, 545), (25, 690, 160, 750), (90, 560, 200, 615), (800, 95, 880, 140), (380, 150, 470, 190))]


def remuestrear(px, w, h):
    ys = np.clip((np.arange(h) + 0.5) * px.shape[0] / h - 0.5, 0, px.shape[0] - 1)
    xs = np.clip((np.arange(w) + 0.5) * px.shape[1] / w - 0.5, 0, px.shape[1] - 1)
    y0, x0 = ys.astype(int), xs.astype(int)
    y1, x1 = np.minimum(y0 + 1, px.shape[0] - 1), np.minimum(x0 + 1, px.shape[1] - 1)
    fy, fx = (ys - y0)[:, None, None].astype(np.float32), (xs - x0)[None, :, None].astype(np.float32)
    return (px[y0][:, x0] * (1 - fx) + px[y0][:, x1] * fx) * (1 - fy) + (px[y1][:, x0] * (1 - fx) + px[y1][:, x1] * fx) * fy


def ruido(w, h, celda):
    base = azar.random((h // celda + 2, w // celda + 2, 1)).astype(np.float32)
    return remuestrear(base, w, h)[:, :, 0] - 0.5


def piedra_suelta(w, h):
    g = GRANOS[azar.integers(len(GRANOS))]
    if azar.random() < 0.5:
        g = g[:, ::-1]
    if azar.random() < 0.5:
        g = g[::-1]
    p = remuestrear(g, w, h)
    p[:, :, :3] *= (azar.uniform(0.86, 1.1) * azar.uniform(0.97, 1.03, 3)).astype(np.float32)
    return p


def mortero(w, h):
    m = np.ones((h, w, 4), dtype=np.float32)
    m[:, :, :3] = np.array([0.70, 0.60, 0.49], dtype=np.float32) + (ruido(w, h, 3) * 0.14 + ruido(w, h, 40) * 0.10)[:, :, None]
    return m


def silleria(w, h, pxm):
    """Hiladas de sillares de alto y largo variables; pxm = pixeles por metro."""
    r = mortero(w, h)
    junta = max(2, int(0.022 * pxm))
    y = 0
    while y < h:
        fila = int(azar.uniform(0.30, 0.52) * pxm)
        x = -int(azar.uniform(0.0, 0.6) * pxm)
        while x < w:
            largo = int(azar.uniform(0.35, 1.05) * pxm)
            p = piedra_suelta(largo - junta, fila - junta)
            x0, x1, y1 = max(x, 0), min(x + largo - junta, w), min(y + fila - junta, h)
            if x1 > x0 and y1 > y:
                r[y:y1, x0:x1] = p[:y1 - y, x0 - x:x1 - x]
            x += largo
        y += fila
    return r


def quebrar(r, pxm):
    """Juntas irregulares: desplaza cada pixel un poco segun un ruido suave."""
    h, w = r.shape[:2]
    celda = max(4, int(0.12 * pxm))
    dx, dy = ruido(w, h, celda) * 0.05 * pxm, ruido(w, h, celda) * 0.05 * pxm
    ys, xs = np.mgrid[0:h, 0:w]
    return r[np.clip((ys + dy).astype(int), 0, h - 1), np.clip((xs + dx).astype(int), 0, w - 1)]


def entonar(px, factor, gris=0.25):
    """Baja el brillo y acerca el tono al gris del muro: el arco salia 1,6 veces mas claro y amarillo que la mamposteria (2026-12-11)."""
    px = px.copy()
    luz = px[:, :, :3].mean(axis=2, keepdims=True)
    px[:, :, :3] = (px[:, :, :3] * (1 - gris) + luz * gris) * factor
    return px


def guardar(px, nombre, w, h):
    px = entonar(remuestrear(px, w, h), 0.78 if "sillares" in nombre else 0.86)
    salida = bpy.data.images.new(nombre, w, h, alpha=True)
    salida.pixels.foreach_set(np.ascontiguousarray(np.clip(remuestrear(px, w, h), 0, 1)[::-1], dtype=np.float32).ravel())
    salida.filepath_raw = str(SALIDA / nombre)
    salida.file_format = "JPEG"
    salida.save()


# ---------------------------------------------------------------- fachada: la foto, con ventanas y pavimento tapados
fachada = np.concatenate([foto[:1150], np.zeros((200, ancho, 4), dtype=np.float32)], axis=0)
relleno = quebrar(silleria(ancho, 1350, 200), 200)
fachada[1150:] = relleno[1150:]                                          # bajo el suelo


def tapar(x0, y0, x1, y1, borde=18):
    trozo = relleno[y0:y1, x0:x1].copy()
    alrededor = foto[max(y0 - 30, 0):y1 + 30, max(x0 - 30, 0):x1 + 30, :3].reshape(-1, 3)
    trozo[:, :, :3] += np.median(alrededor, axis=0) - np.median(trozo[:, :, :3].reshape(-1, 3), axis=0)
    h, w = y1 - y0, x1 - x0
    rampa = lambda n, ini: np.minimum(np.clip(np.arange(n) / borde, 0, 1) if ini else np.ones(n),
                                      np.clip((n - 1 - np.arange(n)) / borde, 0, 1))
    peso = (rampa(h, y0 > 0)[:, None] * rampa(w, x0 > 0)[None, :])[:, :, None].astype(np.float32)
    fachada[y0:y1, x0:x1] = fachada[y0:y1, x0:x1] * (1 - peso) + trozo * peso


tapar(398, 0, 556, 100)          # ventana alta, sobre el arco
tapar(0, 192, 160, 466)          # ventana de reja de la izquierda
tapar(0, 1085, 300, 1170)        # pavimento al pie de la jamba izquierda
guardar(fachada, "cristo_fachada.jpg", 1024, 2048)

# ---------------------------------------------------------------- resto: 32,6 x 8 m sin repeticiones
PXM, W_M, H_M = 125.0, 32.6, 8.0
w, h = int(W_M * PXM), int(H_M * PXM)
atlas = silleria(w, h, PXM)
# En los primeros 4,8 m (la cara de dentro) va la rosca del arco interior: eje a 2,85 m, arranque a 3,95 m sobre la base.
ys, xs = np.mgrid[0:h, 0:w]
dx, dz = xs / PXM - 2.85, (h - 1 - ys) / PXM - 3.95
radio, angulo = np.hypot(dx, dz), np.arctan2(dz, dx)
rosca = (dz >= 0) & (radio >= 1.38) & (radio <= 1.95) & (np.abs(dx) <= 1.95)
atlas[rosca] = mortero(w, h)[rosca]
DOVELAS = 15
for i in range(DOVELAS):
    a0, a1 = np.pi * i / DOVELAS, np.pi * (i + 1) / DOVELAS
    sel = rosca & (angulo >= a0) & (angulo < a1) & (np.minimum(angulo - a0, a1 - angulo) * radio > 0.011)
    p = piedra_suelta(int(0.6 * PXM), int(0.45 * PXM))
    u = np.clip(((radio[sel] - 1.38) * PXM).astype(int), 0, p.shape[1] - 1)
    v = np.clip(((angulo[sel] - a0) * radio[sel] * PXM).astype(int), 0, p.shape[0] - 1)
    atlas[sel] = p[v, u]
guardar(quebrar(atlas, PXM), "cristo_sillares.jpg", 4096, 1024)
print("[cristo] texturas guardadas")
