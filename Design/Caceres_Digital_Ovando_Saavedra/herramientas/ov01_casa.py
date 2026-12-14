"""Casa de los Ovando-Saavedra (plaza de San Juan, Caceres). Planta y altura de la V6 (volumenes 0025 y 0030-0036);
fachada a ojo sobre dos fotos de Wikimedia Commons vistas en el navegador (ninguna descargada): una de 1902, con la fachada
entera, y otra actual. Sin el mirador acristalado ni los cables, que son posteriores.

Origen V6 (-83.5, 32.5) = UTM29N E 726016.5, N 4372662.5. v hacia el suroeste por la fachada, u hacia dentro.

blender -b --factory-startup -P herramientas/ov01_casa.py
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
OX, OY = -83.5, 32.5                                   # origen en coordenadas V6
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
RUMBO = math.radians(141.36)
EU = Vector((math.sin(RUMBO), math.cos(RUMBO)))
EV = Vector((math.cos(RUMBO), -math.sin(RUMBO)))


def xy(v, u):
    q = EV * v + EU * u
    return q.x, q.y


def gz(v, u):
    return v6z(*xy(v, u)) - Z0


def alt(cota_v6):
    return cota_v6 - Z0


P = gz(14.8, -0.6)                                    # suelo delante de la portada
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
    "revoco": mat_color("revoco", (0.55, 0.42, 0.27)),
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


# ------------------------------------------------------------------ volumenes de la V6 (0025 y 0030 a 0036): muros y tejado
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


VOL = tuple("Edificio_%04d" % k for k in (25, 30, 31, 32, 33, 34, 35, 36))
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

# Una sola cota de alero: la V6 deja una tira 0,6 m mas baja y el escalon quedaba abierto bajo la cubierta.
TOPE = max(t for t, _, _ in techos)
techos = [(TOPE, caras, lados) for _, caras, lados in techos]
bordes = [(a, b, TOPE) for a, b, _ in bordes]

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
    mat = "revoco"
    poli = [a, b, b + dentro * 0.6, a + dentro * 0.6]
    prisma(mat, [(q.x, q.y) for q in poli], base, alero)
    cornisa = [a - dentro * 0.25, b - dentro * 0.25, b + dentro * 0.2, a + dentro * 0.2]
    prisma("granito", [(q.x, q.y) for q in cornisa], alero - 0.28, alero)

# tejado: cada triangulo de la planta, partido, y subido segun lo lejos que este del CONTORNO DEL CONJUNTO. Medido volumen a
# volumen, los lindes interiores hacian de alero y la cubierta se hundia en medio del edificio.
def dentro_de(q, t):
    s = [(t[(i + 1) % len(t)] - t[i]).cross(q - t[i]) for i in range(len(t))]
    return all(x >= -1e-6 for x in s) or all(x <= 1e-6 for x in s)


def cubierto(q):
    return any(dentro_de(q, t) for _, caras, _ in techos for t in caras)


contorno = []
for a, b, _ in bordes:
    largo = (b - a).length
    trozos = max(1, int(largo / 0.5))
    for k in range(trozos):
        p0, p1 = a.lerp(b, k / trozos), a.lerp(b, (k + 1) / trozos)
        m = (p0 + p1) / 2
        d = (b - a).normalized()
        lado = Vector((-d.y, d.x)) * 0.35
        if not (cubierto(m + lado) and cubierto(m - lado)):
            contorno.append((p0, p1))
print("cotas de cubierta", sorted(round(t, 2) for t, _, _ in techos), "tramos de contorno", len(contorno))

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
            d = min(distancia(q, a, b) for a, b in contorno)
            vs.append(B["teja"].verts.new((*xy(q.x, q.y), alero + min(d, 4.5) * 0.3)))
        cara = B["teja"].faces.new(vs)
        cara.normal_update()
        if cara.normal.z < 0:
            cara.normal_flip()

# ------------------------------------------------------------------ fachada a la plaza de San Juan (u = 0, v de 0 a 25,5)
ALERO = alt(TOPE) - 0.6
C = 14.8                                               # eje de la puerta
pisos = [gz(v, -0.5) for v in (2.2, 7.2, C, 22.0)]
SUELO_ALTO = max(pisos)
ALTA = SUELO_ALTO + 4.6                                # piso de los balcones
print("suelo en la fachada", [round(q + Z0, 2) for q in pisos], "alero", round(ALERO + Z0, 2), "altura sobre la puerta", round(ALERO - P, 2))

# portada adintelada de granito y puerta de madera
caja("granito", C - 1.55, C + 1.55, -0.14, 0.05, P - 0.8, P + 3.55)
caja("madera", C - 1.05, C + 1.05, -0.18, -0.12, P - 0.8, P + 2.95)
caja("hierro", C - 0.015, C + 0.015, -0.2, -0.17, P, P + 2.95)
caja("granito", C - 1.75, C + 1.75, -0.24, 0.0, P + 3.55, P + 3.75)


def ventana(v, z0, ancho, alto, reja=True, marco=0.24):
    caja("granito", v - ancho / 2 - marco, v + ancho / 2 + marco, -0.1, 0.05, z0 - marco, z0 + alto + marco)
    caja("granito", v - ancho / 2 - marco - 0.08, v + ancho / 2 + marco + 0.08, -0.2, 0.0, z0 + alto + marco, z0 + alto + marco + 0.14)
    caja("hueco", v - ancho / 2, v + ancho / 2, -0.14, -0.08, z0, z0 + alto)
    if reja:
        for i in range(1, 6):
            x = v - ancho / 2 + i * ancho / 6
            caja("hierro", x - 0.018, x + 0.018, -0.24, -0.21, z0 - 0.05, z0 + alto + 0.05)
        for i in (1, 2):
            zz = z0 + i * alto / 3
            caja("hierro", v - ancho / 2 - 0.05, v + ancho / 2 + 0.05, -0.24, -0.21, zz - 0.018, zz + 0.018)


def balcon(v, vuelo=0.75, medio=1.05):
    ventana(v, ALTA, 1.15, 2.15, reja=False)
    caja("madera", v - 0.55, v + 0.55, -0.16, -0.12, ALTA, ALTA + 2.1)
    caja("hierro", v - 0.012, v + 0.012, -0.18, -0.15, ALTA, ALTA + 2.1)
    caja("granito", v - medio, v + medio, -vuelo, 0.0, ALTA - 0.2, ALTA - 0.02)
    caja("granito", v - medio + 0.15, v + medio - 0.15, -vuelo * 0.6, 0.0, ALTA - 0.38, ALTA - 0.2)
    z1 = ALTA + 1.0
    for x in (v - medio + 0.05, v + medio - 0.05):                                       # costados
        caja("hierro", x - 0.02, x + 0.02, -vuelo, 0.0, z1 - 0.03, z1 + 0.02)
        for k in range(1, 4):
            u = -vuelo * k / 4
            caja("hierro", x - 0.012, x + 0.012, u - 0.012, u + 0.012, ALTA - 0.02, z1)
    caja("hierro", v - medio + 0.03, v + medio - 0.03, -vuelo, -vuelo + 0.04, z1 - 0.03, z1 + 0.02)
    n = int(2 * medio / 0.14)
    for k in range(n + 1):
        x = v - medio + 0.05 + k * (2 * medio - 0.1) / n
        caja("hierro", x - 0.012, x + 0.012, -vuelo + 0.008, -vuelo + 0.032, ALTA - 0.02, z1)


for v in (2.2, 7.2, C, 22.0):
    balcon(v)
for v, ancho in ((2.2, 0.85), (7.2, 0.85), (22.0, 1.25)):
    ventana(v, max(gz(v, -0.5) + 1.4, SUELO_ALTO + 1.0), ancho, 1.45)

# dos escudos entre los balcones, a la altura de sus dinteles
for v in (12.6, 17.7):
    caja("granito", v - 0.6, v + 0.6, -0.1, 0.0, ALTA + 1.55, ALTA + 2.85)
    solido("sillar", [(v - 0.07, -0.22, ALTA + 1.65), (v + 0.07, -0.22, ALTA + 1.65), (v + 0.07, -0.1, ALTA + 1.65), (v - 0.07, -0.1, ALTA + 1.65)],
           [(v - 0.42, -0.22, ALTA + 2.0), (v + 0.42, -0.22, ALTA + 2.0), (v + 0.42, -0.1, ALTA + 2.0), (v - 0.42, -0.1, ALTA + 2.0)])
    caja("sillar", v - 0.42, v + 0.42, -0.22, -0.1, ALTA + 2.0, ALTA + 2.55)
    punta("granito", [(v - 0.35, -0.2), (v + 0.35, -0.2), (v + 0.35, -0.02), (v - 0.35, -0.02)], ALTA + 2.85, ALTA + 3.25)

# esquinas de silleria y zocalo de granito
for v0 in (0.0, 24.9):
    for k in range(20):
        z = SUELO_ALTO - 1.2 + k * 0.55
        if z + 0.53 > ALERO - 0.3:
            break
        ancho = 0.75 if k % 2 else 0.5
        a_v = v0 if v0 == 0.0 else v0 + 0.6 - ancho
        caja("granito", a_v, a_v + ancho, -0.06, 0.05, z, z + 0.53)
for v0, v1 in ((0.0, C - 1.55), (C + 1.55, 25.5)):
    paso = (v1 - v0) / 8
    for k in range(8):
        a_v = v0 + k * paso
        suelo_aqui = gz(a_v + paso / 2, -0.4)
        caja("granito", a_v, a_v + paso - 0.02, -0.05, 0.05, suelo_aqui - 0.8, suelo_aqui + 0.75)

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
        objeto("Ovando_" + k, bm, k)

bm_s = bmesh.new()
pasos = [i * 2.0 for i in range(-35, 36)]
fila = [[bm_s.verts.new((x, y, v6z(x, y) - Z0 - 0.02)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Ovando_suelo", bm_s, "suelo")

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
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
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
foto("ov01_fachada", (12.7, -26.0, P + 3.0), (12.7, 0.0, P + 4.2), 30)
foto("ov01_aerea", (45.0, -32.0, P + 36.0), (12.0, 10.0, P + 5.0), 34)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "ovando_v1.blend"))
