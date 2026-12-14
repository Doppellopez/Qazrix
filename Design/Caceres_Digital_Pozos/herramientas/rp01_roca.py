"""Roquedo bajo el Baluarte de los Pozos. Forma libre a partir de la foto «Torre de los Pozos, Caceres.JPG» de Wikimedia
Commons (solo mirada); no es una medicion. La textura se genera aqui (ruido propio), no viene de ninguna foto.

Coordenadas V6; el origen del .blend es V6 (190, -135) = UTM29N E 726290, N 4372495, con z = cota V6 menos el suelo del origen.
La roca va solo por fuera del recinto del baluarte y bajo sus muros, por el este y el sur.

blender -b --factory-startup -P herramientas/rp01_roca.py
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

RAIZ = Path(__file__).resolve().parents[1]
QAZRIX = RAIZ.parents[1]
(RAIZ / "texturas").mkdir(exist_ok=True)
(RAIZ / "blender").mkdir(exist_ok=True)
OX, OY = 190.0, -135.0

# ------------------------------------------------------------------ textura sin costuras (ruido periodico)
N = 1024
gen = np.random.default_rng(1229)


def ruido(celdas):
    r = gen.random((celdas, celdas))
    x = np.arange(N) * celdas / N
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    a, b = i % celdas, (i + 1) % celdas
    fila = r[a][:, a] * (1 - f) + r[a][:, b] * f
    otra = r[b][:, a] * (1 - f) + r[b][:, b] * f
    return fila * (1 - f[:, None]) + otra * f[:, None]


base = 0.45 * ruido(6) + 0.25 * ruido(17) + 0.18 * ruido(53) + 0.12 * ruido(211)
veta = 1.0 - np.clip(np.abs(ruido(9) + 0.35 * ruido(31) - 0.68) * 14, 0, 1)         # grietas finas
oxido = np.clip((0.6 * ruido(5) + 0.4 * ruido(23) - 0.52) * 4, 0, 1)
gris, claro, ocre = np.array([0.40, 0.36, 0.31]), np.array([0.70, 0.64, 0.55]), np.array([0.62, 0.44, 0.27])
t = np.clip((base - 0.3) * 2.2, 0, 1)[..., None]
col = gris * (1 - t) + claro * t
col = col * (1 - 0.6 * oxido[..., None]) + ocre * 0.6 * oxido[..., None]
col = col * (1 - 0.18 * veta[..., None]) + (ruido(419) - 0.5)[..., None] * 0.12
col = np.clip(col, 0, 1)
img = bpy.data.images.new("roca", N, N)
img.pixels.foreach_set(np.dstack([col, np.ones((N, N))]).astype(np.float32).ravel())
img.filepath_raw = str(RAIZ / "texturas" / "roca_pozos.jpg")
img.file_format = "JPEG"
img.save()

# ------------------------------------------------------------------ suelo V6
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


def cota(x, y):
    return BVH.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))[0].z


Z0 = cota(OX, OY)

RECINTO = [(163, -129), (176.2, -138.3), (185.3, -144), (189.2, -145.8), (196, -130.2), (198.6, -126.5), (198, -123),
           (191.8, -123.5), (175.5, -116.5), (163, -122)]


def dentro(x, y):
    r = False
    for (ax, ay), (bx, by) in zip(RECINTO, RECINTO[1:] + RECINTO[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            r = not r
    return r


def lejos(x, y):
    q, m = Vector((x, y)), 1e9
    for a, b in zip(RECINTO, RECINTO[1:] + RECINTO[:1]):
        a, b = Vector(a), Vector(b)
        w = max(0.0, min(1.0, (q - a).dot(b - a) / (b - a).length_squared))
        m = min(m, (q - a - (b - a) * w).length)
    return m


ALCANCE = 9.0


def cercano(x, y):
    """Punto del recinto mas cercano."""
    q, m, p = Vector((x, y)), 1e9, None
    for a, b in zip(RECINTO, RECINTO[1:] + RECINTO[:1]):
        a, b = Vector(a), Vector(b)
        w = max(0.0, min(1.0, (q - a).dot(b - a) / (b - a).length_squared))
        c = a + (b - a) * w
        if (q - c).length < m:
            m, p = (q - c).length, c
    return m, p


def realce(x, y):
    """Metros de roca sobre el terreno; negativo = enterrada. Cortado: repisa casi a la cota del pie del muro y caida brusca."""
    d, p = cercano(x, y)
    if d > ALCANCE + 2.0 or (dentro(x, y) and d > 1.2):
        return -0.6
    pie = cota(p.x, p.y)
    n = noise.fractal(Vector((x * 0.22, y * 0.22, 0.0)), 1.0, 2.0, 3)
    borde = 5.5 + 1.8 * n
    cima = pie + 0.45 - 0.18 * min(d, borde) - 2.6 * max(0.0, d - borde)
    z = cima + 0.7 * n
    estrato = 1.25
    k = (z + 0.35 * x - 0.15 * y) / estrato                        # estratos inclinados
    z += (math.floor(k) + min(1.0, (k % 1.0) * 3.0) - k) * estrato * 0.8
    z = min(z, pie + 0.9)
    h = z - cota(x, y)
    h *= min(1.0, max(0.0, (x - 176.0) / 7.0))                     # se pierde hacia el oeste
    return h if h > 0.05 else -0.6


# ------------------------------------------------------------------ malla
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bm = bmesh.new()
PASO = 0.8
xs = [172.0 + i * PASO for i in range(int(40 / PASO) + 1)]
ys = [-158.0 + i * PASO for i in range(int(44 / PASO) + 1)]
azar = random.Random(1229)
vert, alto = {}, {}
for i, x in enumerate(xs):
    for j, y in enumerate(ys):
        px, py = x + azar.uniform(-0.2, 0.2), y + azar.uniform(-0.2, 0.2)
        h = realce(px, py)
        alto[i, j] = h
        vert[i, j] = bm.verts.new((px - OX, py - OY, cota(px, py) + h - Z0))
for i in range(len(xs) - 1):
    for j in range(len(ys) - 1):
        k = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        if max(alto[c] for c in k) > 0:
            bm.faces.new([vert[c] for c in k[:3]])
            bm.faces.new([vert[k[0]], vert[k[2]], vert[k[3]]])
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")


def penasco(x, y, r):
    m = bmesh.new()
    bmesh.ops.create_icosphere(m, subdivisions=1, radius=1.0)
    giro = Matrix.Rotation(azar.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(azar.uniform(-0.4, 0.4), 4, "X")
    esc = Vector((r * azar.uniform(0.8, 1.4), r * azar.uniform(0.7, 1.1), r * azar.uniform(0.55, 0.95)))
    centro = Vector((x - OX, y - OY, cota(x, y) + max(realce(x, y), 0.0) - r * 0.35 - Z0))
    nuevos = {}
    for v in m.verts:
        p = v.co * azar.uniform(0.72, 1.18)
        p = Vector((p.x * esc.x, p.y * esc.y, p.z * esc.z))
        nuevos[v.index] = bm.verts.new(giro @ p + centro)
    for f in m.faces:
        bm.faces.new([nuevos[v.index] for v in f.verts])
    m.free()


puestos = 0
while puestos < 22:
    x, y = azar.uniform(178, 208), azar.uniform(-156, -118)
    d = lejos(x, y)
    if dentro(x, y) or d < 2.5 or d > 8.5 or realce(x, y) <= 0.0:
        continue
    r = azar.uniform(0.7, 1.5)
    penasco(x, y, r)
    puestos += 1

me = bpy.data.meshes.new("Roca_masa")
bm.to_mesh(me)
bm.free()
mat = bpy.data.materials.new("roca")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.95
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(RAIZ / "texturas" / "roca_pozos.jpg"))
tex.projection = "BOX"
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (1 / 11.0,) * 3
co = nt.nodes.new("ShaderNodeTexCoord")
nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
me.materials.append(mat)
sc.collection.objects.link(bpy.data.objects.new("Roca_masa", me))

s = bmesh.new()
pasos = [i * 3.0 for i in range(-14, 15)]
fila = [[s.verts.new((x, y, cota(OX + x, OY + y) - Z0)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
su = bpy.data.meshes.new("Roca_suelo")
s.to_mesh(su)
s.free()
sc.collection.objects.link(bpy.data.objects.new("Roca_suelo", su))
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "roca_v1.blend"))
print("ROCA caras", len(me.polygons), "suelo origen", round(Z0, 2))
