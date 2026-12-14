"""Torre de los Espaderos (Caceres). PROVISIONAL: planta y altura de la V6 (volumenes 0249-0257, coinciden con la planta de
OpenStreetMap); huecos y matacan a ojo sobre fotos de Wikimedia Commons vistas en el navegador (ninguna descargada).
El matacan se pone en la esquina norte, la que mira a la puerta de Coria.

Origen V6 (133.5, 181.4) = UTM29N E 726233.5, N 4372811.4. v hacia el sureste, u hacia el nordeste.

blender -b --factory-startup -P herramientas/te01_torre.py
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
OX, OY = 133.5, 181.4                                 # origen en coordenadas V6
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
RUMBO = math.radians(34.4)
EU = Vector((math.sin(RUMBO), math.cos(RUMBO)))
EV = Vector((math.cos(RUMBO), -math.sin(RUMBO)))


def xy(v, u):
    q = EV * v + EU * u
    return q.x, q.y


def gz(v, u):
    return v6z(*xy(v, u)) - Z0


def alt(cota_v6):
    return cota_v6 - Z0


P = gz(-1.0, 4.0)                                    # suelo delante de la portada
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


# ------------------------------------------------------------------ torre (v 0..8.5, u 0..8.7)
AV, AU = 8.5, 8.7
base = min(gz(v, u) for v in (0, AV) for u in (0, AU)) - 1.5
TOP = alt(55.7)
ANTE = TOP - 1.2                                                                        # arranque del remate desmochado
caja("muro", 0, AV, 0, AU, base, ANTE)
# remate desmochado: muretes de alturas distintas, sin almenas
for i, h in enumerate((1.15, 0.8, 1.2, 0.55, 0.95, 0.7, 1.05, 0.6)):
    a, b = i * AV / 8, (i + 1) * AV / 8
    caja("muro", a, b, 0, 0.7, ANTE, ANTE + h)
    caja("muro", a, b, AU - 0.7, AU, ANTE, ANTE + (1.75 - h))
for i, h in enumerate((0.9, 1.2, 0.65, 1.0, 0.5, 1.1, 0.75, 1.2)):
    a, b = i * AU / 8, (i + 1) * AU / 8
    caja("muro", 0, 0.7, a, b, ANTE, ANTE + h)
    caja("muro", AV - 0.7, AV, a, b, ANTE, ANTE + (1.7 - h))
# esquinas de silleria
k, z = 0, base
while z < ANTE - 0.3:
    for v, sv in ((0, 1), (AV, -1)):
        for u, su in ((0, 1), (AU, -1)):
            lv, lu = (1.35, 0.65) if k % 2 else (0.65, 1.35)
            caja("sillar", *sorted((v - sv * 0.05, v + sv * lv)), *sorted((u - su * 0.05, u + su * lu)), z, z + 0.52)
    k, z = k + 1, z + 0.55

# matacan de la esquina norte (v = 0, u = AU), sobre canecillos en tres escalones
M0, M1, VUELO = TOP - 3.9, TOP - 1.7, 1.15
LARGO = 3.6
for i in range(5):
    t = 0.2 + i * (LARGO - 0.4) / 4
    for j, sal in enumerate((0.4, 0.75, VUELO)):
        z0 = M0 - 1.05 + j * 0.35
        caja("granito", -sal, 0.05, AU - t - 0.13, AU - t + 0.13, z0, z0 + 0.35)         # cara oeste
        caja("granito", t - 0.13, t + 0.13, AU - 0.05, AU + sal, z0, z0 + 0.35)          # cara norte
for j, sal in enumerate((0.35, 0.65, VUELO)):                                            # canecillos en diagonal
    z0 = M0 - 1.05 + j * 0.35
    solido("granito", [(-sal - 0.12, AU + sal - 0.12, z0), (-sal + 0.12, AU + sal + 0.12, z0), (0.18, AU + 0.06, z0), (-0.06, AU - 0.18, z0)],
           [(-sal - 0.12, AU + sal - 0.12, z0 + 0.35), (-sal + 0.12, AU + sal + 0.12, z0 + 0.35), (0.18, AU + 0.06, z0 + 0.35),
            (-0.06, AU - 0.18, z0 + 0.35)])
for c in ((-VUELO, 0.05, AU - LARGO, AU + VUELO), (-0.05, LARGO, AU - 0.05, AU + VUELO)):
    caja("granito", *c, M0, M0 + 0.22)                                                    # losa
for c in ((-VUELO, -VUELO + 0.25, AU - LARGO, AU + VUELO), (-VUELO, LARGO, AU + VUELO - 0.25, AU + VUELO),
          (-VUELO, 0.05, AU - LARGO, AU - LARGO + 0.25), (LARGO - 0.25, LARGO, AU - 0.05, AU + VUELO)):
    caja("sillar", *c, M0 + 0.22, M1)
    caja("granito", *c, M1, M1 + 0.16)


def vano_v(u, z, ancho, alto, marco=0.22):
    """Ventana adintelada en la cara oeste (v = 0)."""
    caja("granito", -0.1, 0.05, u - ancho / 2 - marco, u + ancho / 2 + marco, z - marco, z + alto + marco)
    caja("hueco", -0.14, -0.08, u - ancho / 2, u + ancho / 2, z, z + alto)


suelo_o = gz(-1.0, 4.0)
vano_v(3.0, suelo_o + 5.4, 0.85, 1.25, 0.28)
vano_v(3.0, suelo_o + 3.6, 0.45, 0.6)
vano_v(5.6, suelo_o + 8.6, 0.35, 0.75, 0.16)
vano_v(2.2, suelo_o + 10.2, 0.3, 0.5, 0.14)
for u in (3.0, 3.75):                                                                    # ventana geminada de arriba
    arco("granito", u, 0.72, TOP - 3.5, TOP - 2.55, 0.0, -0.1, eje="v")
    arco("hueco", u, 0.46, TOP - 3.35, TOP - 2.58, -0.1, -0.05, eje="v")
for v, z in ((3.2, 6.0), (5.4, 9.4)):                                                    # saeteras de la cara norte
    caja("granito", v - 0.22, v + 0.22, AU - 0.05, AU + 0.1, suelo_o + z - 0.15, suelo_o + z + 1.0)
    caja("hueco", v - 0.07, v + 0.07, AU + 0.08, AU + 0.14, suelo_o + z, suelo_o + z + 0.85)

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
        objeto("Espad_" + k, bm, k)

bm_s = bmesh.new()
pasos = [i * 2.0 for i in range(-35, 36)]
fila = [[bm_s.verts.new((x, y, v6z(x, y) - Z0 - 0.02)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Espad_suelo", bm_s, "suelo")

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
foto("te01_esquina", (-24.0, 9.0, P + 2.0), (1.0, 7.0, P + 8.0), 32)
foto("te01_aerea", (-24.0, -8.0, P + 30.0), (4.0, 4.5, P + 9.0), 45)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "espaderos_v1.blend"))
