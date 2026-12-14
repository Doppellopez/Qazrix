"""Puerta de Coria o Arco del Socorro (Caceres). PROVISIONAL: sitio y vano de la planta de la muralla (plantas_plano.py,
PUERTAS[1]); arco, casa y balcon a ojo sobre dos fotos de Wikimedia Commons vistas en el navegador (ninguna descargada).
El aspecto es el actual, no el de 1229. La cima queda a la cota del adarve. El dintel recto de murallas_1229.py se quita.

Origen V6 (138.5, 190.3) = UTM29N E 726238.5, N 4372820.3. v a lo largo del muro (hacia el sureste), u hacia fuera.

blender -b --factory-startup -P herramientas/pc01_puerta.py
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
OX, OY = 138.5, 190.3                                 # origen en coordenadas V6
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
RUMBO = math.radians(31.3)
EU = Vector((math.sin(RUMBO), math.cos(RUMBO)))
EV = Vector((math.cos(RUMBO), -math.sin(RUMBO)))


def xy(v, u):
    q = EV * v + EU * u
    return q.x, q.y


def gz(v, u):
    return v6z(*xy(v, u)) - Z0


def alt(cota_v6):
    return cota_v6 - Z0


P = gz(0.0, 0.0)                                    # suelo delante de la portada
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
    "ladrillo": mat_color("ladrillo", (0.36, 0.13, 0.06)),
    "cal": mat_color("cal", (0.55, 0.45, 0.3)),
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


# ------------------------------------------------------------------ puerta (v a lo largo del muro; u > 0 hacia fuera)
R, ARRANQUE = 1.9, 2.4                    # medio vano (el de la planta: 4 m) y altura de arranque del arco
G = gz(0.0, 0.0)
base = min(gz(v, u) for v in (-3.5, 3.5) for u in (-1.15, 1.15)) - 1.2
TOP = G + 6.75                            # la cota del adarve de murallas_1229.py
D = 1.15                                  # medio grueso: cubre las caras del lienzo (1,05)

for s in (-1, 1):
    caja("muro", *sorted((s * R, s * 3.55)), -D, D, base, TOP)
# enjutas: rebanadas entre el arco y la cima
N = 16
for i in range(N):
    a, b = -R + 2 * R * i / N, -R + 2 * R * (i + 1) / N
    za, zb = (ARRANQUE + math.sqrt(max(R * R - x * x, 0.0)) + G for x in (a, b))
    solido("muro", [(a, -D, za), (b, -D, zb), (b, D, zb), (a, D, za)], [(a, -D, TOP), (b, -D, TOP), (b, D, TOP), (a, D, TOP)])
# rosca de ladrillo en las dos caras y en la boveda
for i in range(24):
    t0, t1 = math.pi * i / 24, math.pi * (i + 1) / 24 - 0.012
    p = [(R * math.cos(t), ARRANQUE + G + R * math.sin(t)) for t in (t0, t1)]
    q = [((R + 0.5) * math.cos(t), ARRANQUE + G + (R + 0.5) * math.sin(t)) for t in (t1, t0)]
    for u0, u1 in ((-D - 0.09, -D + 0.05), (D - 0.05, D + 0.09)):
        solido("ladrillo", [(v, u0, z) for v, z in p + q], [(v, u1, z) for v, z in p + q])
for cara, s in ((-D, -1), (D, 1)):
    u0, u1 = sorted((cara, cara + s * 0.14))
    # pilastras de silleria con zocalo e imposta
    for v0, v1 in ((-2.95, -2.3), (2.3, 2.95)):
        caja("sillar", v0, v1, u0, u1, base, ARRANQUE + G + 2.2)
        caja("granito", v0 - 0.08, v1 + 0.08, *sorted((cara, cara + s * 0.22)), base, G + 0.55)
    for v0, v1 in ((-3.0, -R), (R, 3.0)):
        caja("granito", v0, v1, *sorted((cara, cara + s * 0.2)), ARRANQUE + G - 0.18, ARRANQUE + G)
    # imposta corrida bajo el piso alto, alero de teja
    caja("granito", -3.55, 3.55, *sorted((cara, cara + s * 0.18)), G + 4.75, G + 4.95)
    caja("granito", -3.6, 3.6, *sorted((cara, cara + s * 0.2)), TOP - 0.22, TOP - 0.05)
    solido("teja", [(-3.65, cara - s * 0.15, TOP - 0.02), (3.65, cara - s * 0.15, TOP - 0.02),
                    (3.65, cara + s * 0.42, TOP - 0.18), (-3.65, cara + s * 0.42, TOP - 0.18)],
           [(-3.65, cara - s * 0.15, TOP + 0.1), (3.65, cara - s * 0.15, TOP + 0.1),
            (3.65, cara + s * 0.42, TOP - 0.06), (-3.65, cara + s * 0.42, TOP - 0.06)])

# fachada de fuera: balcon corrido con su puerta y barandilla; ventana a un lado
caja("granito", -2.4, 2.4, D, D + 0.62, G + 4.75, G + 4.92)
caja("granito", -0.7, 0.7, D, D + 0.08, G + 4.92, G + 6.45)
caja("madera", -0.55, 0.55, D + 0.07, D + 0.12, G + 4.92, G + 6.32)
caja("hueco", -0.02, 0.02, D + 0.11, D + 0.14, G + 4.92, G + 6.32)
for i in range(33):
    v = -2.35 + i * 4.7 / 32
    caja("hierro", v - 0.015, v + 0.015, D + 0.56, D + 0.59, G + 4.92, G + 5.82)
for u0 in (D, D + 0.56):
    for s in (-2.35, 2.35):
        caja("hierro", s - 0.015, s + 0.015, u0, u0 + 0.03, G + 4.92, G + 5.82)
caja("hierro", -2.38, 2.38, D + 0.54, D + 0.61, G + 5.82, G + 5.88)
for v in (-2.0, -0.7, 0.7, 2.0):
    caja("hierro", v - 0.04, v + 0.04, D, D + 0.5, G + 4.62, G + 4.75)
# fachada de dentro: paño encalado y ventana
caja("cal", -2.25, 2.25, -D - 0.03, -D + 0.05, G + 4.97, TOP - 0.24)
caja("granito", -0.55, 0.55, -D - 0.09, -D, G + 5.15, G + 6.4)
caja("madera", -0.42, 0.42, -D - 0.12, -D - 0.08, G + 5.27, G + 6.28)
caja("hueco", -0.02, 0.02, -D - 0.14, -D - 0.11, G + 5.27, G + 6.28)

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
        objeto("Coria_" + k, bm, k)

bm_s = bmesh.new()
pasos = [i * 2.0 for i in range(-35, 36)]
fila = [[bm_s.verts.new((x, y, v6z(x, y) - Z0 - 0.02)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Coria_suelo", bm_s, "suelo")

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
foto("pc01_fuera", (3.0, 13.0, P + 2.5), (0.0, 0.0, P + 3.4), 35)
foto("pc01_dentro", (-3.0, -13.0, P + 2.5), (0.0, 0.0, P + 3.4), 35)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "puerta_coria_v1.blend"))
