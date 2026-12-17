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
    px = entonar(remuestrear(px, w, h), 0.95, 0.05)        # el dorado de la foto (Jorge, 2026-12-17)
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

# ---------------------------------------------------------------- resto: 32,6 x 8 m con la piedra real de la foto
PXM, W_M, H_M = 125.0, 32.6, 8.0
w, h = int(W_M * PXM), int(H_M * PXM)
# sillares enteros recortados de la foto (x0, y0, x1, y1), uno a uno (Jorge, 2026-12-17: «sacar textura de esa foto»)
SILLARES = [foto[y0:y1, x0:x1].copy() for x0, y0, x1, y1 in (
    (376, 150, 458, 198), (512, 134, 578, 178), (596, 130, 664, 174), (700, 110, 784, 164), (780, 165, 880, 210),
    (556, 190, 656, 230), (712, 236, 816, 296), (834, 233, 940, 298), (348, 214, 422, 254), (456, 200, 532, 243),
    (22, 465, 120, 512), (76, 562, 210, 636), (4, 674, 166, 764), (140, 786, 222, 874), (118, 1016, 192, 1108),
    (24, 858, 170, 936), (672, 174, 766, 230), (796, 94, 886, 150))]
MORTERO = np.array([0.74, 0.62, 0.48], dtype=np.float32)


def aparejo(w, h):
    """Hiladas de sillares de la foto sobre mortero, con los cantos irregulares y sombreados."""
    r = np.ones((h, w, 4), dtype=np.float32)
    r[:, :, :3] = MORTERO + (ruido(w, h, 3) * 0.16 + ruido(w, h, 30) * 0.10)[:, :, None]
    melladura = ruido(w, h, 9) * 7.0 + ruido(w, h, 3) * 2.5               # pixeles que entra o sale el canto
    anterior = -1
    y = 0
    while y < h:
        fila = int(azar.uniform(0.34, 0.55) * PXM)
        x = -int(azar.uniform(0.0, 0.8) * PXM)
        while x < w:
            largo = int(azar.uniform(0.38, 1.05) * PXM)
            k = int(azar.integers(len(SILLARES)))
            if k == anterior:
                k = (k + 1) % len(SILLARES)
            anterior = k
            g = SILLARES[k]
            if azar.random() < 0.5:
                g = g[:, ::-1]
            x0, x1, y1 = max(x, 0), min(x + largo, w), min(y + fila, h)
            if x1 > x0:
                p = remuestrear(g, largo, fila)[:y1 - y, x0 - x:x1 - x].copy()
                p[:, :, :3] *= np.float32(azar.uniform(0.9, 1.08))
                yy, xx = np.mgrid[0:y1 - y, x0 - x:x1 - x].astype(np.float32)
                dentro = np.minimum(np.minimum(xx, largo - 1 - xx), np.minimum(yy, fila - 1 - yy))
                # esquinas redondeadas
                esquina = 11.0
                ex = np.maximum(esquina - np.minimum(xx, largo - 1 - xx), 0)
                ey = np.maximum(esquina - np.minimum(yy, fila - 1 - yy), 0)
                dentro = np.minimum(dentro, esquina - np.hypot(ex, ey)) + melladura[y:y1, x0:x1]
                canto = np.clip((dentro - 2.0) / 9.0, 0, 1)
                luz = 1.0 + (1.0 - canto) * np.where(yy < fila / 2, 0.10, -0.30)     # arriba claro, abajo en sombra
                p[:, :, :3] *= luz[:, :, None]
                r[y:y1, x0:x1][dentro > 2.0] = p[dentro > 2.0]
            x += largo
        y += fila
    return r


def guardar_tal_cual(px, nombre, factor=0.86):
    px = px.copy()
    gris = px[:, :, :3].mean(axis=2, keepdims=True)
    px[:, :, :3] = (gris + (px[:, :, :3] - gris) * 1.15) * factor          # la foto esta a pleno sol y algo lavada
    px[:, :, 3] = 1.0
    salida = bpy.data.images.new(nombre, px.shape[1], px.shape[0], alpha=True)
    salida.pixels.foreach_set(np.ascontiguousarray(np.clip(px, 0, 1)[::-1], dtype=np.float32).ravel())
    salida.filepath_raw = str(SALIDA / nombre)
    salida.file_format = "JPEG"
    salida.save()


guardar_tal_cual(aparejo(w, h), "cristo_sillares.jpg")
guardar_tal_cual(remuestrear(SILLARES[6], 512, 512), "cristo_piedra.jpg")    # un sillar entero de la foto
print("[cristo] texturas guardadas")
