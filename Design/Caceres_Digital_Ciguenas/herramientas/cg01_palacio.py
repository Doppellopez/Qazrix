"""Palacio y torre de las Ciguenas (Caceres). PROVISIONAL: planta y alturas de la V6 (volumenes 0551-0555); fachada medida
a ojo sobre fotos de Wikimedia Commons vistas en el navegador (ninguna descargada ni usada como textura).

Mismos ejes y origen que San Mateo: v hacia la derecha mirando la fachada, u hacia el fondo (rumbo 28,2), z = cota V6 menos
el suelo V6 del origen (Z01 (38, -158) = UTM29N E 726132.0, N 4372574.0). Lados y trasera sin fotos: lisos. La bandera y las
rejas modernas del piso alto no se ponen.

blender -b --factory-startup -P herramientas/cg01_palacio.py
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


P = gz(29.8, 11.5)                                    # suelo delante de la portada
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


# ------------------------------------------------------------------ torre
TV0, TV1, TU0, TU1 = 17.2, 23.7, 12.4, 19.8
tcv, tcu = (TV0 + TV1) / 2, (TU0 + TU1) / 2
base_t = min(gz(v, u) for v in (TV0, TV1) for u in (TU0, TU1)) - 1.5
caja("muro", TV0, TV1, TU0, TU1, base_t, P + 21.8)
# esquinas de silleria, con los sillares alternados
k, z = 0, base_t
while z < P + 21.3:
    for v, sv in ((TV0, 1), (TV1, -1)):
        for u, su in ((TU0, 1), (TU1, -1)):
            largo_v, largo_u = (1.3, 0.65) if k % 2 else (0.65, 1.3)
            caja("sillar", *sorted((v - sv * 0.04, v + sv * largo_v)), *sorted((u - su * 0.04, u + su * largo_u)), z, z + 0.52)
    k, z = k + 1, z + 0.55
# canecillos, parapeto volado y almenas
for i in range(7):
    v = TV0 + 0.25 + i * (TV1 - TV0 - 0.5) / 6
    for u0, u1 in ((TU0 - 0.36, TU0), (TU1, TU1 + 0.36)):
        caja("granito", v - 0.15, v + 0.15, u0, u1, P + 21.35, P + 21.8)
for i in range(8):
    u = TU0 + 0.25 + i * (TU1 - TU0 - 0.5) / 7
    for v0, v1 in ((TV0 - 0.36, TV0), (TV1, TV1 + 0.36)):
        caja("granito", v0, v1, u - 0.15, u + 0.15, P + 21.35, P + 21.8)
V0, V1, U0, U1 = TV0 - 0.4, TV1 + 0.4, TU0 - 0.4, TU1 + 0.4
for a, b, c, d in ((V0, V1, U0, U0 + 0.55), (V0, V1, U1 - 0.55, U1), (V0, V0 + 0.55, U0, U1), (V1 - 0.55, V1, U0, U1)):
    caja("muro", a, b, c, d, P + 21.8, P + 23.4)
    caja("granito", a, b, c, d, P + 21.8, P + 22.0)
caja("muro", TV0, TV1, TU0, TU1, P + 21.6, P + 22.0)                                  # azotea
paso_v, paso_u = (V1 - V0 - 0.9) / 3, (U1 - U0 - 0.9) / 3
for i in range(4):
    v, u = V0 + i * paso_v, U0 + i * paso_u
    for c in ((v, v + 0.9, U0, U0 + 0.55), (v, v + 0.9, U1 - 0.55, U1), (V0, V0 + 0.55, u, u + 0.9), (V1 - 0.55, V1, u, u + 0.9)):
        caja("muro", *c, P + 23.4, P + 24.4)
        caja("granito", c[0] - 0.05, c[1] + 0.05, c[2] - 0.05, c[3] + 0.05, P + 24.4, P + 24.6)


def ventana_arco(v, z0, ancho, alto, cara):
    arco("granito", v, ancho + 0.55, z0 - 0.25, z0 + alto - ancho / 2, cara, -0.1)
    arco("hueco", v, ancho, z0, z0 + alto - ancho / 2, cara - 0.1, -0.05)


for v, z, a in ((20.3, 19.2, 0.7), (21.3, 11.1, 0.65), (20.5, 6.4, 0.75)):
    ventana_arco(v, P + z, a, 1.25, TU0)

# ------------------------------------------------------------------ cuerpo del palacio
PLANTA = [(23.7, 13.0), (38.0, 12.7), (37.0, 46.9), (27.6, 46.3), (27.8, 42.8), (17.0, 43.6), (17.3, 19.8), (23.7, 19.8)]
base = min(gz(v, u) for v, u in PLANTA) - 1.5
ALERO = P + 10.1
prisma("muro", PLANTA, base, ALERO)
F = 12.9                                                                              # plano de la fachada
caja("granito", 23.7, 38.25, F - 0.35, F + 0.2, ALERO - 0.35, ALERO)                  # cornisa
caja("granito", 37.8, 38.25, 12.7, 46.9, ALERO - 0.35, ALERO)
# cubierta a cuatro aguas
solido("teja", [(23.8, 13.0, ALERO), (38.3, 12.55, ALERO), (37.3, 47.1, ALERO), (17.0, 43.9, ALERO), (17.2, 19.8, ALERO), (23.8, 19.8, ALERO)],
       [(27.0, 20.0, ALERO + 2.2), (31.0, 19.0, ALERO + 2.2), (31.0, 39.0, ALERO + 2.2), (25.0, 38.0, ALERO + 2.2),
        (24.0, 27.0, ALERO + 2.2), (25.5, 22.0, ALERO + 2.2)])
# esquina derecha de silleria
k, z = 0, base
while z < ALERO - 0.6:
    largo = 1.2 if k % 2 else 0.65
    caja("sillar", 38.0 - largo, 38.08, F - 0.27, F + 0.5, z, z + 0.52)
    k, z = k + 1, z + 0.55

# ------------------------------------------------------------------ portada
C = 29.8
caja("sillar", 26.9, 32.6, F - 0.24, F, P - 0.6, ALERO - 0.35)                        # pano de silleria
for v0, v1 in ((26.55, 26.85), (32.65, 32.95)):                                       # alfiz que lo enmarca
    caja("granito", v0, v1, F - 0.42, F, P + 4.2, P + 8.3)
caja("granito", 26.55, 27.5, F - 0.42, F, P + 8.3, P + 8.55)
caja("granito", 32.0, 32.95, F - 0.42, F, P + 8.3, P + 8.55)
for v0 in (27.25, 31.95):
    caja("granito", v0, v0 + 0.3, F - 0.42, F, P + 8.3, ALERO - 0.35)
Y = F - 0.24
arco("granito", C, 5.0, P - 0.6, P + 2.85, Y, -0.1)                                   # rosca de grandes dovelas
arco("madera", C, 2.15, P - 0.6, P + 2.85, Y - 0.1, -0.05)
for i in range(1, 12):                                                                # juntas de las dovelas
    a = math.pi * i / 12
    for j in range(8):
        r = 1.18 + j * 0.17
        v, z = C + r * math.cos(a), P + 2.85 + r * math.sin(a)
        caja("hueco", v - 0.025, v + 0.025, Y - 0.108, Y - 0.1, z - 0.025, z + 0.025)
caja("hierro", C - 0.02, C + 0.02, Y - 0.17, Y - 0.14, P, P + 3.8)


def rect(v, z0, ancho, alto, cara, reja=False):
    caja("granito", v - ancho / 2 - 0.3, v + ancho / 2 + 0.3, cara - 0.12, cara, z0 - 0.3, z0 + alto + 0.35)
    caja("hueco", v - ancho / 2, v + ancho / 2, cara - 0.16, cara - 0.1, z0, z0 + alto)
    if reja:
        for i in range(1, 6):
            x = v - ancho / 2 + i * ancho / 6
            caja("hierro", x - 0.02, x + 0.02, cara - 0.21, cara - 0.18, z0, z0 + alto)
        for i in (1, 2):
            zz = z0 + i * alto / 3
            caja("hierro", v - ancho / 2, v + ancho / 2, cara - 0.21, cara - 0.18, zz - 0.02, zz + 0.02)


rect(25.1, P + 1.5, 1.35, 1.7, F, True)
rect(35.5, P + 1.5, 1.35, 1.7, F, True)
rect(C - 0.15, P + 6.6, 0.9, 1.2, Y)
for v in (27.9, 31.5):                                                                # escudos
    solido("granito", [(v - 0.1, Y - 0.14, P + 7.0), (v + 0.1, Y - 0.14, P + 7.0), (v + 0.1, Y, P + 7.0), (v - 0.1, Y, P + 7.0)],
           [(v - 0.38, Y - 0.14, P + 7.45), (v + 0.38, Y - 0.14, P + 7.45), (v + 0.38, Y, P + 7.45), (v - 0.38, Y, P + 7.45)])
    caja("granito", v - 0.38, v + 0.38, Y - 0.14, Y, P + 7.45, P + 8.1)
for v in (25.2, 34.9):                                                                # ventanas geminadas con parteluz
    caja("granito", v - 1.1, v + 1.1, F - 0.12, F, P + 6.2, P + 9.0)
    for s in (-0.38, 0.38):
        arco("hueco", v + s, 0.62, P + 6.5, P + 8.15, F - 0.12, -0.05)
    prisma("granito", ngono(v, F - 0.2, 0.08), P + 6.5, P + 8.0)
    caja("granito", v - 0.16, v + 0.16, F - 0.3, F - 0.1, P + 8.0, P + 8.18)
    caja("granito", v - 1.25, v + 1.25, F - 0.22, F, P + 7.95, P + 8.08)
    caja("granito", v - 1.25, v + 1.25, F - 0.25, F, P + 6.25, P + 6.45)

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
        objeto("Cigue_" + k, bm, k)

bm_s = bmesh.new()
pasos = [i * 2.0 for i in range(-35, 36)]
fila = [[bm_s.verts.new((x, y, v6z(x, y) - Z0 - 0.02)) for x in pasos] for y in pasos]
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Cigue_suelo", bm_s, "suelo")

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
foto("cg01_fachada", (27.0, -20.0, P + 2.0), (27.5, 13.0, P + 12.0), 30)
foto("cg01_aerea", (66.0, -18.0, P + 40.0), (27.0, 28.0, P + 8.0), 32)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "ciguenas_v1.blend"))
