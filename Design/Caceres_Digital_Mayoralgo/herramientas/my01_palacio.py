"""Palacio de Mayoralgo (Caceres). PROVISIONAL: planta y alturas de la V6 (volumenes 0012-0015); fachada a ojo sobre fotos de
Wikimedia Commons vistas en el navegador (ninguna descargada ni usada como textura). Los demas lados, lisos.

v a lo largo de la fachada (de sur a norte), u hacia dentro; z = cota V6 menos el suelo V6 del origen.
Origen V6 (75.1, 97.5) = UTM29N E 726175.1, N 4372727.5.

blender -b --factory-startup -P herramientas/my01_palacio.py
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
OX, OY = 75.1, 97.5                                 # origen en coordenadas V6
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
RUMBO = math.radians(-63.43)
EU = Vector((math.sin(RUMBO), math.cos(RUMBO)))
EV = Vector((math.cos(RUMBO), -math.sin(RUMBO)))


def xy(v, u):
    q = EV * v + EU * u
    return q.x, q.y


def gz(v, u):
    return v6z(*xy(v, u)) - Z0


def alt(cota_v6):
    return cota_v6 - Z0


P = gz(9.0, -0.6)                                    # suelo delante de la portada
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


# ------------------------------------------------------------------ volumenes de la V6 (0012 a 0015): muros y tejado
from collections import Counter
O, nombre = {}, None
for linea in open(QAZRIX / "Malla ciudad antigua" / "Malla V6 - completa" / "Caceres.obj", encoding="utf-8"):
    p = linea.split()
    if not p:
        continue
    if p[0] == "o":
        nombre = p[1]
        O[nombre] = []
    elif p[0] == "f" and nombre:
        O[nombre].append([int(t.split("/")[0]) - 1 for t in p[1:]])
TODOS, actual = [], None
for linea in open(QAZRIX / "Malla ciudad antigua" / "Malla V6 - completa" / "Caceres.obj", encoding="utf-8"):
    if linea.startswith("v "):
        TODOS.append(Vector(tuple(map(float, linea.split()[1:4]))))


def vu(p):
    d = Vector((p.x - OX, p.y - OY))
    return d.dot(EV), d.dot(EU)


def distancia(q, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (q - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (q - a - ab * t).length


VOL = ("Edificio_0012", "Edificio_0013", "Edificio_0014", "Edificio_0015")
techos, bordes = [], []
for n in VOL:
    top = max(TODOS[i].z for f in O[n] for i in f)
    caras = [f for f in O[n] if all(abs(TODOS[i].z - top) < 0.05 for i in f)]
    cuenta, dirigidas = Counter(), []
    for f in caras:
        for a, b in zip(f, f[1:] + f[:1]):
            cuenta[frozenset((a, b))] += 1
            dirigidas.append((a, b))
    lados = [(Vector(vu(TODOS[a])), Vector(vu(TODOS[b]))) for a, b in dirigidas if cuenta[frozenset((a, b))] == 1]
    techos.append((top, [[Vector(vu(TODOS[i])) for i in f] for f in caras], lados))
    bordes += [(a, b, top) for a, b in lados]

for a, b, top in bordes:
    if (b - a).length < 0.15:
        continue
    d = (b - a).normalized()
    dentro = Vector((-d.y, d.x))                                                     # el anillo va a izquierdas en (x, y)
    if EV.x * EU.y - EV.y * EU.x < 0:
        dentro = -dentro
    base = min(gz(a.x, a.y), gz(b.x, b.y)) - 1.5
    alero = alt(top) - 0.6
    fachada = abs(a.y) < 0.8 and abs(b.y) < 0.8
    mat = "sillar" if fachada else "muro"
    poli = [a, b, b + dentro * 0.6, a + dentro * 0.6]
    prisma(mat, [(q.x, q.y) for q in poli], base, alero)
    cornisa = [a - dentro * 0.25, b - dentro * 0.25, b + dentro * 0.2, a + dentro * 0.2]
    prisma("granito", [(q.x, q.y) for q in cornisa], alero - 0.28, alero)

# tejado: cada triangulo de la planta, partido, y subido segun lo lejos que este del alero
for top, caras, lados in techos:
    alero = alt(top) - 0.6
    tri = [(f[0], f[i], f[i + 1]) for f in caras for i in range(1, len(f) - 1)]
    for _ in range(9):
        nuevo = []
        for t in tri:
            largo = max(range(3), key=lambda i: (t[(i + 1) % 3] - t[i]).length)
            a, b, c = t[largo], t[(largo + 1) % 3], t[(largo + 2) % 3]
            if (b - a).length < 1.6:
                nuevo.append(t)
                continue
            m = (a + b) / 2
            nuevo += [(a, m, c), (m, b, c)]
        tri = nuevo
    for t in tri:
        vs = []
        for q in t:
            d = min(distancia(q, a, b) for a, b in lados)
            vs.append(B["teja"].verts.new((*xy(q.x, q.y), alero + min(d, 4.5) * 0.3)))
        cara = B["teja"].faces.new(vs)
        cara.normal_update()
        if cara.normal.z < 0:
            cara.normal_flip()

# ------------------------------------------------------------------ fachada a la plaza de Santa Maria (u = 0)
ALERO = alt(53.1) - 0.6
C = 9.0
P = gz(C, -0.6)


def rect(v, z0, ancho, alto, reja=False, marco=0.22):
    caja("granito", v - ancho / 2 - marco, v + ancho / 2 + marco, -0.1, 0.05, z0 - marco, z0 + alto + marco)
    caja("madera", v - ancho / 2, v + ancho / 2, -0.14, -0.08, z0, z0 + alto)
    if reja:
        for i in range(1, 5):
            x = v - ancho / 2 + i * ancho / 5
            caja("hierro", x - 0.02, x + 0.02, -0.19, -0.16, z0, z0 + alto)
        caja("hierro", v - ancho / 2, v + ancho / 2, -0.19, -0.16, z0 + alto / 2 - 0.02, z0 + alto / 2 + 0.02)


# portada: rosca de grandes dovelas y puerta de madera de medio punto
arco("granito", C, 4.6, P - 0.8, P + 2.7, 0.0, -0.1)
arco("madera", C, 2.3, P - 0.8, P + 2.7, -0.1, -0.05)
for i in range(1, 10):
    a = math.pi * i / 10
    for j in range(9):
        r = 1.28 + j * 0.12
        v, z = C + r * math.cos(a), P + 2.7 + r * math.sin(a)
        caja("hueco", v - 0.022, v + 0.022, -0.108, -0.1, z - 0.022, z + 0.022)
caja("hierro", C - 0.02, C + 0.02, -0.17, -0.14, P, P + 3.7)

# baquetones colgados que dividen la fachada, con su mensula
for v in (5.1, 8.05, 10.55, 14.2):
    z0 = P + (3.6 if v in (5.1, 14.2) else 8.4)
    caja("granito", v - 0.09, v + 0.09, -0.18, 0.0, z0, ALERO - 0.28)
    punta("granito", [(v - 0.2, -0.24), (v + 0.2, -0.24), (v + 0.2, 0.0), (v - 0.2, 0.0)], z0, z0 - 0.45)

# ventanas geminadas con parteluz y celosia
for v in (6.6, 12.2):
    z = P + 5.6
    caja("granito", v - 1.2, v + 1.2, -0.1, 0.05, z - 0.1, z + 2.85)
    for s in (-0.5, 0.5):
        arco("madera", v + s, 0.82, z, z + 2.0, -0.1, -0.05)
        for i in range(1, 4):
            x = v + s - 0.41 + i * 0.205
            caja("hueco", x - 0.015, x + 0.015, -0.165, -0.15, z, z + 2.0)
        for i in range(1, 8):
            caja("hueco", v + s - 0.41, v + s + 0.41, -0.165, -0.15, z + i * 0.25 - 0.015, z + i * 0.25 + 0.015)
    prisma("granito", ngono(v, -0.2, 0.09), z, z + 1.9)
    caja("granito", v - 0.18, v + 0.18, -0.32, -0.08, z + 1.9, z + 2.12)
    caja("granito", v - 1.35, v + 1.35, -0.3, 0.0, z - 0.28, z - 0.08)
    for dv in (-1.25, 1.25):
        caja("granito", v + dv - 0.08, v + dv + 0.08, -0.2, 0.0, z - 0.1, z + 2.75)
    # escudo pequeno bajo cada ventana
    ve = v - 0.9 if v < 9 else v + 0.9
    solido("granito", [(ve - 0.06, -0.14, z - 1.25), (ve + 0.06, -0.14, z - 1.25), (ve + 0.06, 0, z - 1.25), (ve - 0.06, 0, z - 1.25)],
           [(ve - 0.3, -0.14, z - 0.85), (ve + 0.3, -0.14, z - 0.85), (ve + 0.3, 0, z - 0.85), (ve - 0.3, 0, z - 0.85)])
    caja("granito", ve - 0.3, ve + 0.3, -0.14, 0.0, z - 0.85, z - 0.35)

# gran escudo entre las ventanas: marco, lambrequines, escudo y yelmo
z = P + 6.6
caja("granito", 8.15, 10.45, -0.14, 0.0, z - 0.1, z + 1.75)
for v, zz, r in ((8.55, z + 0.4, 0.33), (10.05, z + 0.4, 0.33), (8.55, z + 1.15, 0.3), (10.05, z + 1.15, 0.3)):
    disco("granito", v, zz, r, -0.14, -0.06)
    disco("sillar", v, zz, r * 0.5, -0.2, -0.04)
solido("sillar", [(9.2, -0.28, z + 0.05), (9.4, -0.28, z + 0.05), (9.4, -0.14, z + 0.05), (9.2, -0.14, z + 0.05)],
       [(8.88, -0.28, z + 0.55), (9.72, -0.28, z + 0.55), (9.72, -0.14, z + 0.55), (8.88, -0.14, z + 0.55)])
caja("sillar", 8.88, 9.72, -0.28, -0.14, z + 0.55, z + 1.3)
caja("granito", 9.1, 9.5, -0.3, -0.14, z + 1.3, z + 1.7)
punta("granito", [(9.14, -0.28), (9.46, -0.28), (9.46, -0.16), (9.14, -0.16)], z + 1.7, z + 2.15)

# balcones de los extremos y ventanas pequenas
for v in (1.9, 18.3):
    rect(v, P + 6.0, 1.3, 2.1)
    caja("granito", v - 1.0, v + 1.0, -0.32, 0.0, P + 5.6, P + 5.78)
rect(1.9, P + 3.7, 0.6, 0.9, True)
rect(4.0, P + 3.3, 0.7, 1.0, True)
rect(1.6, P + 1.3, 0.45, 0.5, True, 0.15)

# esquinas de silleria
for v in (0.0, 23.26):
    k, z = 0, min(gz(0.0, 0.0), gz(23.0, 0.0)) - 0.5
    while z < ALERO - 0.6:
        largo = 1.15 if k % 2 else 0.65
        v0, v1 = (v - 0.06, v + largo) if v == 0 else (v - largo, v + 0.06)
        caja("granito", v0, v1, -0.06, 0.45, z, z + 0.5)
        k, z = k + 1, z + 0.53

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
        objeto("Mayor_" + k, bm, k)

bm_s = bmesh.new()
pasos = [i * 2.0 for i in range(-35, 36)]
fila = [[bm_s.verts.new((x, y, v6z(x, y) - Z0 - 0.02)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Mayor_suelo", bm_s, "suelo")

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
foto("my01_fachada", (10.0, -24.0, P + 3.0), (11.0, 0.0, P + 5.0), 30)
foto("my01_aerea", (-14.0, -30.0, P + 40.0), (12.0, 14.0, P + 6.0), 32)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "mayoralgo_v1.blend"))
