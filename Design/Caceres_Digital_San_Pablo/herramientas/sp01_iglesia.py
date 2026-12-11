"""Iglesia del Convento de San Pablo (Caceres), paso 1. PROVISIONAL: planta a ojo de las fotos, ajustada a la franja del LiDAR.

Solo la iglesia (Jorge, 2026-12-11): nave de dos tramos, capilla mayor ochavada, portada abocinada con alfil en el lado del
evangelio (oeste) y espadana de dos vanos sobre ella (es.wikipedia «Convento de San Pablo (Caceres)»). Claustro y dependencias NO
se modelan. Fotos: referencias/commons (COM-026 a COM-029). Cubierta y suelo: LiDAR PNOA 2018 de Santa Maria/datos/locales.

Origen local: Z01 (69.5, -188.0) = UTM29N E 726163.5, N 4372544.0; X este, Y norte, Z = cota - suelo del centro (0 = plaza).
Nave 11,5 x 22 m, ochavo de 5,75 m de apotema (el ancho de la nave): longitud total ~30 m, como la franja LiDAR (z -172..-200).
Alero a la cota 26,0 (LiDAR) y cumbrera a 28,2; espadana hasta 30 (LiDAR). Portada en el muro oeste a y=7 (el LiDAR da la espadana en
z -178..-181 del Z01, y = z + 188).

blender -b --factory-startup -P herramientas/sp01_iglesia.py
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ.parent / "Caceres_Digital_Santa_Maria" / "datos" / "locales" / "casco_lidar.npz"
OE, ON = 726094.0 + 69.5, 4372732.0 - 188.0

d = np.load(DATOS)
suelo = d["suelo"].astype(float)
e0, n0, ancho_v, alto_v = d["ventana"]
cel_s = d["celdas"][1]


def suelo_abs(x, y):
    i, j = int((n0 + alto_v - (ON + y)) / cel_s), int((OE + x - e0) / cel_s)
    i, j = min(max(i, 0), suelo.shape[0] - 1), min(max(j, 0), suelo.shape[1] - 1)
    v = suelo[i, j]
    return float(v) if not np.isnan(v) else float(np.nanmedian(suelo))


G0 = suelo_abs(-12.0, 7.0)               # plaza delante de la portada = cota 0
print("cota de la plaza", round(G0, 2))


def gz(x, y):
    return suelo_abs(x, y) - G0


EAVE, RIDGE, ESPADANA = 26.0 - G0, 28.2 - G0, 30.0 - G0
A = 5.75                                   # semiancho de la nave y apotema del ochavo
YN = 11.0                                  # fin de la nave (empieza la capilla mayor)
CY = YN + A * math.tan(math.radians(22.5))  # centro del ochavo
LADO = 2 * A * math.tan(math.radians(22.5))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mat_color(nombre, rgb, rug=0.9):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rug
    return m


def mat_imagen(nombre, fichero, metros):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.92
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(RAIZ / "texturas" / fichero))
    tex.projection = "BOX"
    tex.projection_blend = 0.15
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / metros,) * 3
    co = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


MATS = {
    "muro": mat_imagen("mamposteria", "mamposteria_iglesia.jpg", 3.2),
    "sillar": mat_imagen("sillares_granito", "sillares_granito.jpg", 3.2),
    "teja": mat_imagen("teja", "teja.jpg", 2.4),
    "madera": mat_color("madera", (0.18, 0.1, 0.05)),
    "hueco": mat_color("hueco", (0.012, 0.011, 0.01)),
    "hierro": mat_color("hierro", (0.02, 0.018, 0.016)),
    "suelo": mat_color("suelo", (0.27, 0.25, 0.22)),
    "bronce": mat_color("bronce", (0.3, 0.17, 0.06), 0.5),
}
B = {k: bmesh.new() for k in MATS}


def caja(mat, x0, x1, y0, y1, z0, z1):
    bmesh.ops.create_cube(B[mat], size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def prisma(mat, poligono, z0, z1):
    """Prisma vertical sobre un poligono de (x, y) en sentido antihorario."""
    bm = B[mat]
    base = [bm.verts.new((x, y, z0)) for x, y in poligono]
    tope = [bm.verts.new((x, y, z1)) for x, y in poligono]
    bm.faces.new(base[::-1])
    bm.faces.new(tope)
    for i in range(len(poligono)):
        j = (i + 1) % len(poligono)
        bm.faces.new([base[i], base[j], tope[j], tope[i]])


def piramide(mat, poligono, z0, apice):
    bm = B[mat]
    base = [bm.verts.new((x, y, z0)) for x, y in poligono]
    ap = bm.verts.new(apice)
    bm.faces.new(base[::-1])
    for i in range(len(poligono)):
        bm.faces.new([base[i], base[(i + 1) % len(poligono)], ap])


# ------------------------------------------------------------------ planta
# ochavo: cinco lados (E, NE, N, NO, O); los dos laterales son la prolongacion de los muros de la nave
R_OCH = A / math.cos(math.radians(22.5))
och = [(R_OCH * math.cos(math.radians(22.5 + 45 * k)), CY + R_OCH * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
# vertices por angulo 22.5, 67.5, ... 337.5: el lado E es entre 337.5 y 22.5; tomamos del 337.5 (sur-este) hacia el norte hasta 202.5
ap_poli = [(A, YN), (och[0][0], och[0][1]), (och[1][0], och[1][1]), (och[2][0], och[2][1]), (och[3][0], och[3][1]),
           (och[4][0], och[4][1]), (-A, YN)]
# el ochavo completo gira desde (A, CY - LADO/2) ...: se rehace explicitamente para que los lados O/E sean paralelos a la nave
pts_ap = [(A, YN), (A, YN + LADO), (LADO / 2, CY + A), (-LADO / 2, CY + A), (-A, YN + LADO), (-A, YN)]
planta = [(-A, -11.0), (A, -11.0), (A, YN)] + pts_ap[1:-1] + [(-A, YN)]
print("longitud total", round(CY + A + 11.0, 1), "m")

zmin = min(gz(x, y) for x, y in planta for _ in (0,)) - 1.2
# --- muros: un prisma sobre la planta completa, desde bajo el suelo hasta el alero
prisma("muro", planta, zmin, EAVE)
# cornisa de piedra bajo el alero (resalte de 0,3 m)
for i in range(len(planta)):
    p, q = Vector(planta[i]), Vector(planta[(i + 1) % len(planta)])
    t = (q - p).normalized()
    n = Vector((t.y, -t.x))                                      # hacia fuera (planta antihoraria)
    poli = [tuple(p), tuple(q), tuple(q + n * 0.32), tuple(p + n * 0.32)]
    prisma("sillar", poli, EAVE - 0.35, EAVE + 0.1)

# --- cubiertas
# nave a dos aguas (cumbrera N-S) con 0,35 m de alero
H = A + 0.35
nave_y0, nave_y1 = -11.35, CY
bm = B["teja"]
v = [bm.verts.new(c) for c in (
    (-H, nave_y0, EAVE - 0.1), (H, nave_y0, EAVE - 0.1), (H, nave_y1, EAVE - 0.1), (-H, nave_y1, EAVE - 0.1),
    (0, nave_y0, RIDGE), (0, nave_y1, RIDGE))]
bm.faces.new([v[0], v[4], v[5], v[3]][::-1])
bm.faces.new([v[1], v[2], v[5], v[4]][::-1])
bm.faces.new([v[0], v[1], v[4]])
bm.faces.new([v[1], v[2], v[5], v[4]]) if False else None
# faldon trasero queda dentro del ochavo
# piramide del ochavo (tejado a ocho aguas bajo la cumbrera), con alero
och_alero = []
cx_, cy_ = 0.0, CY
for x, y in pts_ap:
    dx, dy = x - cx_, y - cy_
    r = math.hypot(dx, dy)
    och_alero.append((x + dx / r * 0.35, y + dy / r * 0.35)) if r > 0 else och_alero.append((x, y))
poli_teja = [(A + 0.35, YN), (A + 0.35, YN + LADO), (LADO / 2 + 0.3, CY + A + 0.35), (-LADO / 2 - 0.3, CY + A + 0.35),
             (-A - 0.35, YN + LADO), (-A - 0.35, YN)]
piramide("teja", poli_teja, EAVE - 0.1, (0.0, CY, RIDGE - 0.8))

# hastial sur (muro hasta la cumbrera, sin tejado visible)
prisma("muro", [(-A, -11.0), (A, -11.0), (0, -11.0)], EAVE, RIDGE - 0.15) if False else None

# ------------------------------------------------------------------ pilastras de sillares (contrafuertes)
def contrafuerte(x, y, ancho, fuera_x, fuera_y):
    caja("sillar", x - ancho / 2 * (1 if fuera_y else 0) - (0.65 if fuera_x else 0) * (1 if fuera_x > 0 else 1) * 0 if False else x - 0.5,
         x + 0.5, y - 0.5, y + 0.5, zmin, EAVE - 0.2)


# oeste: junto a la portada, hacia el ochavo; y en la esquina oeste del ochavo
caja("sillar", -A - 0.7, -A, YN - 0.9, YN + 0.4, zmin, EAVE - 0.25)             # contrafuerte oeste (fotos 1 y 3)
caja("sillar", A, A + 0.7, YN - 0.9, YN + 0.4, zmin, EAVE - 0.25)               # simetrico en el lado este (supuesto)
for sx in (-1, 1):                                                              # pilastras de las esquinas del ochavo
    px, py = sx * LADO / 2, CY + A
    caja("sillar", px - 0.4, px + 0.4, py - 0.1, py + 0.5, zmin, EAVE - 0.25)

# ------------------------------------------------------------------ portada del lado oeste, a y = 7
YP = 7.0
XM = -A                                    # plano del muro


def perfil(r, dy, z0):
    """Cota del intrados apuntado de radio r a distancia dy del eje (None fuera del arco)."""
    u = abs(dy) / r
    return None if u >= 1.0 else z0 + 1.55 * r * (1 - u ** 1.7)


Z_ARR = 2.2                                 # arranque del arco sobre la plaza
gp = gz(XM - 0.5, YP)
# alfiz: marco rectangular de sillares (resalte 0,2), con el fondo hundido
caja("sillar", XM - 0.2, XM, YP - 2.0, YP - 1.8, gp, gp + 5.9)
caja("sillar", XM - 0.2, XM, YP + 1.8, YP + 2.0, gp, gp + 5.9)
caja("sillar", XM - 0.2, XM, YP - 2.0, YP + 2.0, gp + 5.7, gp + 5.9)
# arquivoltas abocinadas: tres anillos escalonados (r interior, r exterior, resalte); cada columna = jamba + dovela
N = 24
for r_i, r_o, rel in ((1.35, 1.6, 0.2), (1.1, 1.35, 0.14), (0.85, 1.1, 0.08)):
    for k in range(N):
        ya, yb = YP - r_o + 2 * r_o * k / N, YP - r_o + 2 * r_o * (k + 1) / N
        dy = ((ya + yb) / 2) - YP
        zo = perfil(r_o, dy, gp + Z_ARR)
        zi = perfil(r_i, dy, gp + Z_ARR)
        caja("sillar", XM - rel, XM, ya, yb, gp if zi is None else zi, zo if zo is not None else gp + Z_ARR)
# puerta de madera dentro del anillo interior
for k in range(N):
    ya, yb = YP - 0.85 + 1.7 * k / N, YP - 0.85 + 1.7 * (k + 1) / N
    caja("madera", XM, XM + 0.08, ya, yb, gp, perfil(0.85, ((ya + yb) / 2) - YP, gp + Z_ARR))
caja("bronce", XM - 0.04, XM, YP - 0.45, YP - 0.35, gp + 1.1, gp + 1.2)           # tiradores
caja("bronce", XM - 0.04, XM, YP + 0.35, YP + 0.45, gp + 1.1, gp + 1.2)
# ventanuco rectangular sobre el arco (en la foto: un pequeno hueco con reja)
caja("sillar", XM - 0.1, XM, YP - 0.4, YP + 0.4, gp + 6.4, gp + 7.1)
caja("hueco", XM - 0.12, XM + 0.05, YP - 0.28, YP + 0.28, gp + 6.5, gp + 7.0)

# ------------------------------------------------------------------ espadana sobre la portada (cuerpo de sillares, dos vanos, frontón)
EY0, EY1 = YP - 1.6, YP + 1.6
X0, X1 = -A - 0.1, -A + 0.95
Zb = EAVE - 2.2                              # arranca bajo el alero, sobre el muro
Z1 = EAVE + 2.55
caja("sillar", X0, X1, EY0, EY1, Zb, Z1)
caja("sillar", X0 - 0.12, X1 + 0.12, EY0 - 0.12, EY1 + 0.12, EAVE + 2.45, EAVE + 2.7)            # imposta del frontón
for sy in (YP - 0.78, YP + 0.78):                                                              # dos vanos de medio punto
    caja("hueco", X0 - 0.02, X1 + 0.02, sy - 0.42, sy + 0.42, EAVE + 0.45, EAVE + 1.65)
    n = 8
    for k in range(n):
        ya, yb = sy - 0.42 + 0.84 * k / n, sy - 0.42 + 0.84 * (k + 1) / n
        zt = EAVE + 1.65 + math.sqrt(max(0.42 ** 2 - (((ya + yb) / 2) - sy) ** 2, 0.0))
        caja("hueco", X0 - 0.02, X1 + 0.02, ya, yb, EAVE + 1.65, zt)
    caja("bronce", X0 + 0.3, X0 + 0.62, sy - 0.17, sy + 0.17, EAVE + 0.55, EAVE + 1.1)           # campanas
# frontón triangular con vano circular
fr = [(X0 - 0.12, EY0 - 0.12), (X1 + 0.12, EY0 - 0.12), (X1 + 0.12, EY1 + 0.12), (X0 - 0.12, EY1 + 0.12)]
bmf = B["sillar"]
tri = [(EY0 - 0.2, EAVE + 2.7), (EY1 + 0.2, EAVE + 2.7), (YP, ESPADANA - 0.25)]
a0 = [bmf.verts.new((X0 - 0.12, y, z)) for y, z in tri]
a1 = [bmf.verts.new((X1 + 0.12, y, z)) for y, z in tri]
bmf.faces.new(a0[::-1])
bmf.faces.new(a1)
for i in range(3):
    j = (i + 1) % 3
    bmf.faces.new([a0[i], a0[j], a1[j], a1[i]])
caja("hueco", X0 - 0.14, X0, YP - 0.22, YP + 0.22, EAVE + 3.0, EAVE + 3.45)
# cruz y bolas
caja("sillar", X0 + 0.3, X0 + 0.5, YP - 0.06, YP + 0.06, ESPADANA - 0.25, ESPADANA + 0.55)
caja("sillar", X0 + 0.3, X0 + 0.5, YP - 0.28, YP + 0.28, ESPADANA + 0.2, ESPADANA + 0.32)
for sy in (EY0 - 0.05, EY1 + 0.05):
    caja("sillar", X0 + 0.15, X0 + 0.6, sy - 0.15, sy + 0.15, EAVE + 2.7, EAVE + 3.15)           # bolas (cubicas, provisional)

# ------------------------------------------------------------------ oculo de cuatrifolio en el lado oeste del ochavo
YO, ZO = YN + LADO / 2, EAVE - 3.3
caja("sillar", -A - 0.14, -A, YO - 1.15, YO + 1.15, ZO - 1.15, ZO + 1.15)
caja("hueco", -A - 0.16, -A + 0.05, YO - 0.85, YO + 0.85, ZO - 0.85, ZO + 0.85)
caja("sillar", -A - 0.18, -A - 0.05, YO - 0.08, YO + 0.08, ZO - 0.85, ZO + 0.85)               # cruz del calado
caja("sillar", -A - 0.18, -A - 0.05, YO - 0.85, YO + 0.85, ZO - 0.08, ZO + 0.08)
# ventanas pequenas con reja en la nave (supuestas en el lado este, sin foto): omitidas, para no inventar

# ------------------------------------------------------------------ objetos
def objeto(nombre, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS[mat])
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)


for k, bm in B.items():
    if bm.faces:
        objeto("Iglesia_" + k, bm, k)

# suelo (MDT) alrededor
bm_s = bmesh.new()
R = 90.0
pasos = np.arange(-R, R + 1, 3.0)
fila = [[bm_s.verts.new((x, y, gz(x, y) - 0.45)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Iglesia_suelo", bm_s, "suelo")

# ------------------------------------------------------------------ luz y camaras
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 4.0
so = bpy.data.objects.new("sol", sol)
so.rotation_euler = Vector((0.55, -0.35, -0.7)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(so)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.3
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
sc.render.engine = "BLENDER_EEVEE"


def foto(nombre, pos, mira, lente=30):
    cam = bpy.data.objects.new(nombre, bpy.data.cameras.new(nombre))
    cam.data.lens = lente
    cam.data.clip_end = 600
    cam.location = pos
    cam.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


def a_pie(x, y, h=1.65):
    return Vector((x, y, gz(x, y) + h))


(RAIZ / "renders").mkdir(exist_ok=True)
(RAIZ / "blender").mkdir(exist_ok=True)
foto("sp01_oeste_ojos", a_pie(-19.0, 4.0), Vector((0, 8.0, 6.0)), 26)              # como la foto de Zarateman: abside a la izquierda, portada a la derecha
foto("sp01_noroeste", a_pie(-17.0, 24.0), Vector((0, 8.0, 5.0)), 24)
foto("sp01_aerea", Vector((-30.0, -34.0, 30.0)), Vector((0, 4.0, 4.0)), 32)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "iglesia_v1.blend"))
