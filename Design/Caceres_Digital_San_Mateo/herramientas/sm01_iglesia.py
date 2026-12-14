"""Iglesia de San Mateo (Caceres), paso 1. PROVISIONAL: planta y alturas de la V6 (volumenes 0530-0550); detalle medido a
ojo sobre fotos de Wikimedia Commons vistas en el navegador (ninguna descargada ni usada como textura).

Ejes propios: v = hacia la derecha mirando la fachada de los pies (ESE), u = hacia la cabecera (rumbo 28,2), z = cota V6
menos el suelo V6 del origen.
Las capillas del oeste acaban en v = -3,2 (la V6 llega a -8,5): la zona Torre_Sande llega a v = -4,4 y queda libre el callejon.
Origen: Z01 (38, -158) = UTM29N E 726132.0, N 4372574.0; en el .blend X = este, Y = norte.
Lo que no sale en ninguna foto (cabecera, casi todo el lado oeste) queda liso.

blender -b --factory-startup -P herramientas/sm01_iglesia.py
"""
import math
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
RAIZ = Path(__file__).resolve().parents[1]
QAZRIX = RAIZ.parents[1]
TEXT = RAIZ / "texturas"
TEXT.mkdir(exist_ok=True)

# Texturas del proyecto. El nombre de la copia es el que export_v6.py usa para poner la version extensa.
SM = QAZRIX / "Design" / "Caceres_Digital_Santa_Maria" / "texturas"
GR = QAZRIX / "Tools" / "Art" / "malla_v6" / "texturas"
for origen, nombre in ((GR / "silleria_grande_color.jpg", "commons_sillar.jpg"),
                       (GR / "mamposteria_grande_color.jpg", "commons_mamp.jpg"),
                       (GR / "granito_grande_color.jpg", "concatedral_granito.jpg"),
                       (SM / "cubiertas" / "teja_arabe_color.png", "san_jorge_teja.png")):
    shutil.copyfile(origen, TEXT / nombre)

# ------------------------------------------------------------------ suelo V6
OX, OY = 32.0, -56.0                                 # origen en coordenadas V6
V, F, actual = [], [], None
for linea in open(QAZRIX / "Malla ciudad antigua" / "Malla V6 - completa" / "Caceres.obj", encoding="utf-8"):
    p = linea.split()
    if not p:
        continue
    if p[0] == "v":
        V.append(Vector((float(p[1]), float(p[2]), float(p[3]))))
    elif p[0] == "usemtl":
        actual = p[1]
    elif p[0] == "f" and actual == "Terreno":
        F.append([int(t.split("/")[0]) - 1 for t in p[1:]])
BVH = BVHTree.FromPolygons(V, F)


def v6z(x, y):
    hit = BVH.ray_cast(Vector((OX + x, OY + y, 500.0)), Vector((0, 0, -1)))[0]
    return hit.z


Z0 = v6z(0, 0)
RUMBO = math.radians(28.2)
EU = Vector((math.sin(RUMBO), math.cos(RUMBO)))
EV = Vector((math.cos(RUMBO), -math.sin(RUMBO)))


def xy(v, u):
    q = EV * v + EU * u
    return q.x, q.y


def gz(v, u):
    return v6z(*xy(v, u)) - Z0


def alt(cota_v6):
    return cota_v6 - Z0


P = gz(7.0, -0.5)                                    # suelo delante de la portada
print("suelo en el origen", round(Z0, 2), "portada", round(P + Z0, 2))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mat_color(nombre, rgb, rug=0.9):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rug
    return m


def mat_imagen(nombre, fichero, metros):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.92
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEXT / fichero))
    tex.projection = "BOX"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / metros,) * 3
    co = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


MATS = {
    "sillar": mat_imagen("sillar", "commons_sillar.jpg", 12.8),
    "muro": mat_imagen("mamposteria", "commons_mamp.jpg", 12.8),
    "granito": mat_imagen("granito_talla", "concatedral_granito.jpg", 12.8),
    "teja": mat_imagen("teja", "san_jorge_teja.png", 3.84),
    "madera": mat_color("madera", (0.2, 0.09, 0.035)),
    "hueco": mat_color("hueco", (0.012, 0.011, 0.01)),
    "reloj": mat_color("reloj", (0.55, 0.5, 0.4)),
    "hierro": mat_color("hierro", (0.02, 0.018, 0.016)),
    "suelo": mat_color("suelo", (0.27, 0.25, 0.22)),
}
B = {k: bmesh.new() for k in MATS}


# ------------------------------------------------------------------ piezas (todas cerradas)
def solido(mat, abajo, arriba):
    """Cuerpo entre dos anillos de puntos (v, u, z) con el mismo numero de vertices."""
    bm = B[mat]
    a = [bm.verts.new((*xy(v, u), z)) for v, u, z in abajo]
    b = [bm.verts.new((*xy(v, u), z)) for v, u, z in arriba]
    caras = [bm.faces.new(a), bm.faces.new(b[::-1])]
    for i in range(len(a)):
        j = (i + 1) % len(a)
        caras.append(bm.faces.new([a[j], a[i], b[i], b[j]]))
    bmesh.ops.recalc_face_normals(bm, faces=caras)


def prisma(mat, poli, z0, z1):
    solido(mat, [(v, u, z0) for v, u in poli], [(v, u, z1) for v, u in poli])


def caja(mat, v0, v1, u0, u1, z0, z1):
    prisma(mat, [(v0, u0), (v1, u0), (v1, u1), (v0, u1)], z0, z1)


def punta(mat, poli, z0, z1):
    """Piramide: casi un punto arriba, para que el solido siga cerrado."""
    cv = sum(p[0] for p in poli) / len(poli)
    cu = sum(p[1] for p in poli) / len(poli)
    solido(mat, [(v, u, z0) for v, u in poli], [(cv + (v - cv) * 0.04, cu + (u - cu) * 0.04, z1) for v, u in poli])


def ngono(v, u, r, n=8):
    return [(v + r * math.cos(math.tau * (k + 0.5) / n), u + r * math.sin(math.tau * (k + 0.5) / n)) for k in range(n)]


def pinaculo(v, u, z, alto=1.6, a=0.28):
    caja("granito", v - a, v + a, u - a, u + a, z, z + alto * 0.45)
    caja("granito", v - a - 0.07, v + a + 0.07, u - a - 0.07, u + a + 0.07, z + alto * 0.45, z + alto * 0.55)
    punta("granito", [(v - a * 0.8, u - a * 0.8), (v + a * 0.8, u - a * 0.8), (v + a * 0.8, u + a * 0.8),
                      (v - a * 0.8, u + a * 0.8)], z + alto * 0.55, z + alto)


def arco(mat, centro, ancho, z0, z_arr, cara, grueso, eje="u"):
    """Hueco o puerta de medio punto adosado a un muro. eje 'u': muro u = cara; eje 'v': muro v = cara."""
    r = ancho / 2
    perfil = [(centro - r, z0), (centro + r, z0)]
    perfil += [(centro + r * math.cos(math.pi * k / 12), z_arr + r * math.sin(math.pi * k / 12)) for k in range(13)]
    d0, d1 = cara, cara + grueso
    if eje == "u":
        solido(mat, [(s, d0, z) for s, z in perfil], [(s, d1, z) for s, z in perfil])
    else:
        solido(mat, [(d0, s, z) for s, z in perfil], [(d1, s, z) for s, z in perfil])


def disco(mat, centro, z, radio, cara, grueso, eje="u", n=24):
    perfil = [(centro + radio * math.cos(math.tau * k / n), z + radio * math.sin(math.tau * k / n)) for k in range(n)]
    if eje == "u":
        solido(mat, [(s, cara, q) for s, q in perfil], [(s, cara + grueso, q) for s, q in perfil])
    else:
        solido(mat, [(cara, s, q) for s, q in perfil], [(cara + grueso, s, q) for s, q in perfil])


# ------------------------------------------------------------------ nave
NV0, NV1, NU0, NU1 = 0.6, 13.3, 1.0, 38.6
ALERO, CUMBRE = alt(76.0), alt(79.3)
base = min(gz(v, u) for v in (NV0, NV1) for u in (NU0, NU1)) - 1.5
caja("sillar", NV0, NV1, NU0, NU1, base, ALERO)
for v0, v1, u0, u1 in ((NV0, NV1, NU0 - 0.18, NU0 + 0.35), (NV0, NV1, NU1 - 0.35, NU1 + 0.18),
                       (NV0 - 0.18, NV0 + 0.35, NU0, NU1), (NV1 - 0.35, NV1 + 0.18, NU0, NU1)):
    caja("granito", v0, v1, u0, u1, ALERO - 0.3, ALERO + 0.35)                       # cornisa y antepecho
# cubierta a cuatro aguas detras del antepecho
med = (NV0 + NV1) / 2
solido("teja", [(NV0 + 0.45, NU0 + 0.45, ALERO), (NV1 - 0.45, NU0 + 0.45, ALERO),
                (NV1 - 0.45, NU1 - 0.45, ALERO), (NV0 + 0.45, NU1 - 0.45, ALERO)],
       [(med - 0.05, NU0 + 5.5, CUMBRE), (med + 0.05, NU0 + 5.5, CUMBRE),
        (med + 0.05, NU1 - 5.5, CUMBRE), (med - 0.05, NU1 - 5.5, CUMBRE)])
# contrafuertes del lado este, con pinaculo, y los dos de la cabecera
for u in (9.75, 18.2, 26.25, 35.2):
    caja("sillar", NV1, NV1 + 1.45, u - 0.75, u + 0.75, base, ALERO - 1.6)
    solido("granito", [(NV1, u - 0.8, ALERO - 1.6), (NV1 + 1.5, u - 0.8, ALERO - 1.6),
                       (NV1 + 1.5, u + 0.8, ALERO - 1.6), (NV1, u + 0.8, ALERO - 1.6)],
           [(NV1, u - 0.45, ALERO + 0.1), (NV1 + 0.5, u - 0.45, ALERO + 0.1),
            (NV1 + 0.5, u + 0.45, ALERO + 0.1), (NV1, u + 0.45, ALERO + 0.1)])
    pinaculo(NV1 + 0.1, u, ALERO + 0.1, 2.3, 0.3)
for v in (NV0 + 0.8, NV1 - 0.8):
    caja("sillar", v - 0.75, v + 0.75, NU1, NU1 + 1.1, base, ALERO - 1.2)
    pinaculo(v, NU1 - 0.1, ALERO + 0.35, 2.0)

# ------------------------------------------------------------------ torre del reloj (izquierda de la fachada)
TV0, TV1, TU0, TU1 = -6.4, 0.9, 0.85, 7.6
base_t = min(gz(v, u) for v in (TV0, TV1) for u in (TU0, TU1)) - 1.5
caja("sillar", TV0, TV1, TU0, TU1, base_t, P + 18.0)
caja("sillar", TV0 - 0.25, TV1 - 1.4, TU0 - 0.3, TU1, base_t, P + 7.3)                  # zocalo mas grueso
caja("granito", TV0 - 0.4, TV1 - 1.3, TU0 - 0.45, TU1, P + 7.3, P + 7.6)
caja("granito", TV0 - 0.22, TV1 + 0.22, TU0 - 0.22, TU1 + 0.22, P + 17.85, P + 18.2)
caja("muro", TV0 + 0.1, TV1 - 0.1, TU0 + 0.1, TU1 - 0.1, P + 18.2, P + 21.2)             # cuerpo de campanas
caja("granito", TV0 - 0.15, TV1 + 0.15, TU0 - 0.15, TU1 + 0.15, P + 21.2, P + 21.55)
tcv, tcu = (TV0 + TV1) / 2, (TU0 + TU1) / 2
for cara, g in ((TU0 + 0.1, -0.06), (TU1 - 0.1, 0.06)):                                   # vanos sur y norte
    arco("hueco", tcv, 1.25, P + 18.6, P + 19.8, cara, g)
for cara, g in ((TV0 + 0.1, -0.06), (TV1 - 0.1, 0.06)):                                   # vanos oeste y este
    arco("hueco", tcu, 1.25, P + 18.6, P + 19.8, cara, g, "v")
for v in (TV0 + 0.15, TV1 - 0.15):
    for u in (TU0 + 0.15, TU1 - 0.15):
        pinaculo(v, u, P + 21.55, 1.3, 0.25)
prisma("granito", ngono(tcv, tcu, 2.5), P + 21.55, P + 22.2)                              # chapitel octogonal
punta("granito", ngono(tcv, tcu, 2.35), P + 22.2, alt(84.6))
prisma("granito", ngono(tcv, tcu, 0.35), alt(84.3), alt(84.9))
caja("hierro", tcv - 0.04, tcv + 0.04, tcu - 0.04, tcu + 0.04, alt(84.9), alt(86.4))      # veleta
caja("hierro", tcv - 0.45, tcv + 0.45, tcu - 0.03, tcu + 0.03, alt(85.7), alt(85.78))
disco("granito", -1.7, P + 16.2, 1.3, TU0, -0.14)                                          # reloj
disco("reloj", -1.7, P + 16.2, 1.05, TU0 - 0.14, -0.05)
caja("hierro", -1.73, -1.67, TU0 - 0.23, TU0 - 0.19, P + 16.2, P + 16.95)
caja("hierro", -1.7, -1.15, TU0 - 0.23, TU0 - 0.19, P + 16.17, P + 16.23)
for v, z in ((-1.9, 10.4), (-3.4, 8.8), (-4.2, 3.4)):                                      # ventanucos
    u = TU0 - 0.3 if z < 7 else TU0
    caja("granito", v - 0.5, v + 0.5, u - 0.12, u, P + z - 0.15, P + z + 0.95)
    caja("hueco", v - 0.32, v + 0.32, u - 0.16, u - 0.1, P + z, P + z + 0.75)

# ------------------------------------------------------------------ portada plateresca y ventana
C, Y = 6.3, NU0                                      # eje de la portada y plano de la fachada
arco("granito", C, 3.3, P - 0.6, P + 3.6, Y, -0.16)                                       # arquivolta
arco("madera", C, 2.35, P - 0.6, P + 3.6, Y - 0.16, -0.05)
caja("hierro", C - 0.02, C + 0.02, Y - 0.23, Y - 0.2, P, P + 4.6)
for s in (-1, 1):
    v = C + s * 2.0
    caja("granito", v - 0.34, v + 0.34, Y - 0.5, Y, P - 0.6, P + 1.3)                     # pedestales
    prisma("granito", ngono(v, Y - 0.27, 0.19, 10), P + 1.3, P + 5.3)                     # columnas
    caja("granito", v - 0.3, v + 0.3, Y - 0.48, Y, P + 5.3, P + 5.6)
    pinaculo(v, Y - 0.25, P + 6.85, 1.2, 0.2)
caja("granito", C - 2.4, C + 2.4, Y - 0.46, Y, P + 5.6, P + 6.35)                          # entablamento
caja("granito", C - 2.55, C + 2.55, Y - 0.62, Y, P + 6.35, P + 6.6)
caja("granito", C - 2.4, C + 2.4, Y - 0.3, Y, P + 6.6, P + 6.85)
for v in (C - 1.55, C, C + 1.55):
    disco("granito", v, P + 5.97, 0.27, Y - 0.46, -0.08)                                  # medallones
arco("granito", 5.7, 1.75, P + 10.0, P + 11.9, Y, -0.14)                                  # ventana alta
arco("hueco", 5.7, 1.15, P + 10.3, P + 11.9, Y - 0.14, -0.05)

# ------------------------------------------------------------------ torrecilla poligonal y esquina derecha
tv, tu = 11.0, 0.35
b = min(gz(tv - 1.9, tu - 1.9), gz(tv + 1.9, tu - 1.9)) - 1.2
prisma("sillar", ngono(tv, tu, 2.05), b, P + 9.6)
prisma("granito", ngono(tv, tu, 2.3), P + 9.6, P + 10.0)
punta("granito", ngono(tv, tu, 2.15), P + 10.0, P + 12.7)
pinaculo(tv, tu, P + 12.35, 0.8, 0.14)
for dv, z in ((-0.6, 7.4), (0.5, 4.0), (-0.3, 2.2)):
    caja("hueco", tv + dv - 0.16, tv + dv + 0.16, tu - 1.94, tu - 1.85, P + z, P + z + 0.5)
caja("sillar", NV1 - 1.0, NV1 + 0.5, NU0 - 0.9, NU0 + 0.9, base, ALERO - 0.6)              # contrafuerte de esquina
pinaculo(NV1 - 0.25, NU0, ALERO + 0.35, 1.8)

# ------------------------------------------------------------------ espadana (dos cuerpos con vano)
ev = 9.4
for z0, z1, semi, hueco in ((ALERO + 0.35, ALERO + 2.7, 1.05, 1.0), (ALERO + 2.7, ALERO + 4.6, 0.8, 0.7)):
    caja("sillar", ev - semi, ev + semi, NU0 - 0.1, NU0 + 0.75, z0, z1)
    caja("granito", ev - semi - 0.18, ev + semi + 0.18, NU0 - 0.25, NU0 + 0.9, z1 - 0.18, z1 + 0.05)
    for cara, g in ((NU0 - 0.1, -0.05), (NU0 + 0.75, 0.05)):
        arco("hueco", ev, hueco, z0 + 0.35, z1 - 0.45 - hueco / 2, cara, g)
    caja("hierro", ev - 0.18, ev + 0.18, NU0 - 0.19, NU0 - 0.16, z0 + 0.55, z0 + 1.0)      # campana
solido("granito", [(ev - 0.85, NU0 - 0.15, ALERO + 4.65), (ev + 0.85, NU0 - 0.15, ALERO + 4.65),
                   (ev + 0.85, NU0 + 0.8, ALERO + 4.65), (ev - 0.85, NU0 + 0.8, ALERO + 4.65)],
       [(ev - 0.05, NU0 - 0.15, ALERO + 5.4), (ev + 0.05, NU0 - 0.15, ALERO + 5.4),
        (ev + 0.05, NU0 + 0.8, ALERO + 5.4), (ev - 0.05, NU0 + 0.8, ALERO + 5.4)])
caja("hierro", ev - 0.04, ev + 0.04, NU0 + 0.28, NU0 + 0.36, ALERO + 5.4, ALERO + 6.4)
caja("hierro", ev - 0.32, ev + 0.32, NU0 + 0.29, NU0 + 0.35, ALERO + 6.0, ALERO + 6.08)

# ------------------------------------------------------------------ capillas y dependencias del lado oeste
for poli, cota, mat in (
        ([(-3.2, 10.6), (0.8, 10.6), (0.8, 17.3), (-3.2, 17.3)], 68.8, "muro"),
        ([(-3.2, 17.3), (0.8, 17.3), (0.8, 27.2), (-3.2, 27.2)], 71.2, "sillar"),     # capilla de los Sande
        ([(-5.8, 27.2), (0.8, 27.2), (0.8, 36.0), (-5.8, 36.0)], 68.3, "muro"),
        ([(-5.6, 36.0), (0.8, 36.0), (0.8, 39.6), (-5.6, 39.6)], 63.3, "muro"),
        ([(-4.0, 7.6), (0.8, 7.6), (0.8, 10.6), (-4.0, 10.6)], 74.0, "muro")):        # paso a la torre
    z0 = min(gz(v, u) for v, u in poli) - 1.5
    techo = alt(cota)
    prisma(mat, poli, z0, techo - 1.0)
    (a, c), (d, e) = poli[0], poli[2]
    caja("granito", a - 0.15, d, c - 0.1, e + 0.1, techo - 1.0, techo - 0.7)
    solido("teja", [(a, c, techo - 0.7), (d, c, techo - 0.7), (d, e, techo - 0.7), (a, e, techo - 0.7)],
           [(a, c, techo - 0.6), (d, c, techo + 0.6), (d, e, techo + 0.6), (a, e, techo - 0.6)])
# exterior de la capilla de los Sande: pilastras, ventana, escudo y dos medallones
sv, zs = -3.2, gz(-3.2, 22.2)
for u in (17.55, 26.95):
    caja("granito", sv - 0.3, sv, u - 0.35, u + 0.35, zs - 0.8, alt(71.2) - 1.0)
    pinaculo(sv - 0.05, u, alt(71.2) - 0.7, 1.6, 0.25)
arco("granito", 22.25, 2.0, zs + 6.2, zs + 8.6, sv, -0.14, "v")
arco("hueco", 22.25, 1.3, zs + 6.5, zs + 8.6, sv - 0.14, -0.05, "v")
prisma("granito", [(sv - 0.2, 21.4), (sv, 21.4), (sv, 23.1), (sv - 0.2, 23.1)], zs + 4.4, zs + 5.8)
for u in (19.8, 24.7):
    disco("granito", u, zs + 8.9, 0.5, sv, -0.12, "v")


# ------------------------------------------------------------------ objetos
def objeto(nombre, bm, mat):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS[mat])
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)


for k, bm in B.items():
    if bm.faces:
        objeto("Mateo_" + k, bm, k)

bm_s = bmesh.new()
pasos = [i * 2.0 for i in range(-35, 36)]
fila = [[bm_s.verts.new((x, y, v6z(x, y) - Z0 - 0.02)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Mateo_suelo", bm_s, "suelo")

# ------------------------------------------------------------------ luz y camaras
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 4.0
so = bpy.data.objects.new("sol", sol)
so.rotation_euler = Vector((0.25, 0.75, -0.6)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(so)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.1
sc.render.resolution_x, sc.render.resolution_y = 1100, 1200
sc.render.engine = "BLENDER_EEVEE"


def foto(nombre, pos, mira, lente):
    cam = bpy.data.objects.new(nombre, bpy.data.cameras.new(nombre))
    cam.data.lens = lente
    cam.data.clip_end = 600
    cam.location = (*xy(pos[0], pos[1]), pos[2])
    cam.rotation_euler = (Vector((*xy(mira[0], mira[1]), mira[2])) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


(RAIZ / "renders").mkdir(exist_ok=True)
(RAIZ / "blender").mkdir(exist_ok=True)
foto("sm01_fachada", (6.0, -30.0, P + 2.0), (3.5, 1.0, P + 11.0), 30)
foto("sm01_aerea_este", (48.0, -16.0, P + 36.0), (3.0, 19.0, P + 8.0), 32)
foto("sm01_aerea_oeste", (-46.0, 8.0, P + 34.0), (2.0, 20.0, P + 8.0), 32)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "san_mateo_v1.blend"))
