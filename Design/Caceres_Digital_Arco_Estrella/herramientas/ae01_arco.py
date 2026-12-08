"""Arco de la Estrella (Caceres): maqueta aproximada. Medidas ESTIMADAS a ojo sobre referencias/fotos (sin LiDAR).

blender -b --factory-startup -P ae01_arco.py
Ejes: X a lo largo de la muralla (derecha mirando desde la Plaza Mayor = +X), -Y hacia la Plaza Mayor, Z arriba.
Usa las texturas por codigo de San Jorge (sin fotografias).
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent
TEX = RAIZ.parent / "Caceres_Digital_Santa_Maria" / "texturas" / "san_jorge"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
random.seed(1726)


def material(nombre, archivo=None, tinte=(1, 1, 1), escala=3.0, rgb=(0.5, 0.5, 0.5), rug=0.9):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rug
    if not archivo:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        return m
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapa = nt.nodes.new("ShaderNodeMapping")
    mapa.inputs["Scale"].default_value = (1 / escala,) * 3
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEX / archivo))
    tex.projection, tex.projection_blend = "BOX", 0.15
    mult = nt.nodes.new("ShaderNodeVectorMath")
    mult.operation = "MULTIPLY"
    mult.inputs[1].default_value = tinte
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.04
    nt.links.new(coord.outputs["Object"], mapa.inputs["Vector"])
    nt.links.new(mapa.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], mult.inputs[0])
    nt.links.new(mult.outputs["Vector"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


MAMP = material("AE_mamposteria", "mamposteria_color.png", (2.2, 1.75, 1.35), 2.6)
SILL = material("AE_silleria", "silleria_color.png", (1.55, 1.4, 1.15), 5.0)
SUELO = material("AE_suelo", "granito_plaza_color.png", (0.85, 0.8, 0.75), 2.0)
SOMBRA = material("AE_hueco", rgb=(0.03, 0.025, 0.02))
PLACA = material("AE_placa", rgb=(0.55, 0.52, 0.45), rug=0.6)

K = 0.22                    # esviaje: desplazamiento en X por metro de fondo
FONDO = 3.2                 # grosor del paso
MEDIA, ARRANQUE, FLECHA = 3.5, 2.8, 1.7


def sesgo(x, y, z):
    return Vector((x + K * y, y, z))


def objeto(nombre, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)
    return o


def prisma(b, puntos, y0, y1):
    """Poligono (x, z) extruido de y0 a y1 con el esviaje."""
    ini = [b.verts.new(sesgo(x, y0, z)) for x, z in puntos]
    fin = [b.verts.new(sesgo(x, y1, z)) for x, z in puntos]
    b.faces.new(ini)
    b.faces.new(fin[::-1])
    n = len(puntos)
    for i in range(n):
        j = (i + 1) % n
        b.faces.new((ini[i], fin[i], fin[j], ini[j]))


def caja(b, x0, x1, y0, y1, z0, z1):
    prisma(b, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1)


def intrados(n=40, ancho=0.0):
    """Arco carpanel aproximado, de izquierda a derecha; ancho desplaza hacia fuera (trasdos)."""
    pts = []
    for k in range(n + 1):
        t = -1 + 2 * k / n
        u = math.copysign(abs(math.sin(t * math.pi / 2)), t)
        z = (1 - abs(u) ** 2.4) ** 0.55
        pts.append((u * (MEDIA + ancho), ARRANQUE + z * (FLECHA + ancho)))
    return pts


def adarve(x):
    return 6.55 + 0.13 * x


# --- pano del arco ---------------------------------------------------------------------------------
b = bmesh.new()
contorno = [(-11.0, -0.3), (-11.0, adarve(-11)), (5.2, adarve(5.2)), (5.2, -0.3), (MEDIA, -0.3)]
contorno += intrados()[::-1] + [(-MEDIA, -0.3)]
prisma(b, contorno, 0.0, FONDO)
objeto("AE_muro_arco", b, MAMP)

# lienzo alto a la derecha (sube hacia la Torre de Bujaco)
b = bmesh.new()
caja(b, 5.2, 10.5, -0.35, FONDO, -0.3, 10.4)
objeto("AE_lienzo_alto", b, MAMP)

# --- dovelas (las dos caras), nervio interior y jambas de silleria ----------------------------------
b = bmesh.new()
dentro, fuera = intrados(45), intrados(45, 0.85)
for i in range(0, 45, 3):
    tramo = dentro[i:i + 4]
    arriba = fuera[i:i + 4]
    junta = 0.012
    pts = [(tramo[0][0] + junta, tramo[0][1])] + tramo[1:-1] + [(tramo[-1][0] - junta, tramo[-1][1])]
    pts += [(arriba[-1][0] - junta, arriba[-1][1])] + arriba[1:-1][::-1] + [(arriba[0][0] + junta, arriba[0][1])]
    prisma(b, pts, -0.09, 0.45)
    prisma(b, pts, FONDO - 0.45, FONDO + 0.09)
bajo = intrados(45, -0.22)
for i in range(45):
    prisma(b, [bajo[i], bajo[i + 1], dentro[i + 1], dentro[i]], 1.25, 1.85)
# sillares de las jambas, a soga y tizon, y su revestimiento dentro del paso
for lado in (-1, 1):
    z, k = -0.3, 0
    while z < ARRANQUE - 0.05:
        alto = min(0.52, ARRANQUE - z)
        largo = (1.35 if k % 2 == 0 else 1.0) if lado > 0 else (0.95 if k % 2 == 0 else 0.65)
        x0, x1 = sorted((lado * (MEDIA - 0.03), lado * (MEDIA + largo)))
        caja(b, x0, x1, -0.08, FONDO + 0.08, z, z + alto - 0.02)
        z, k = z + alto, k + 1
    x0, x1 = sorted((lado * (MEDIA - 0.16), lado * (MEDIA + 1.0)))
    caja(b, x0, x1, -0.14, FONDO + 0.14, ARRANQUE - 0.02, ARRANQUE + 0.2)      # imposta
    x0, x1 = sorted((lado * (MEDIA - 0.22), lado * MEDIA))
    caja(b, x0, x1, 1.25, 1.85, -0.3, ARRANQUE)
# sillares lisos sobre la clave, bajo el escudo (cara de la plaza)
z0 = ARRANQUE + FLECHA + 0.85
caja(b, -0.55, 0.55, -0.1, 0.1, z0 + 0.02, z0 + 0.8)
caja(b, -0.48, 0.48, -0.1, 0.1, z0 + 0.82, z0 + 1.35)
objeto("AE_silleria", b, SILL)

# --- escudo con corona (volumen simplificado) --------------------------------------------------------
b = bmesh.new()
ze = z0 + 1.37
prisma(b, [(-0.42, ze + 0.85), (-0.46, ze + 0.35), (-0.25, ze + 0.05), (0, ze - 0.03), (0.25, ze + 0.05),
           (0.46, ze + 0.35), (0.42, ze + 0.85)], -0.18, 0.15)
prisma(b, [(-0.26, ze + 0.75), (-0.28, ze + 0.4), (0, ze + 0.15), (0.28, ze + 0.4), (0.26, ze + 0.75)], -0.25, -0.17)
caja(b, -0.34, 0.34, -0.2, 0.15, ze + 0.87, ze + 1.02)
for x in (-0.28, -0.1, 0.08, 0.24):
    caja(b, x, x + 0.08, -0.18, 0.1, ze + 1.02, ze + 1.22)
objeto("AE_escudo", b, SILL)


# --- almenas con albardilla ---------------------------------------------------------------------------
def almena(b, cx, y0, y1, z):
    w = 0.72 + random.uniform(-0.04, 0.04)
    h = 0.78 + random.uniform(-0.05, 0.08)
    prisma(b, [(cx - w / 2, z - 0.15), (cx + w / 2, z - 0.15), (cx + w / 2, z + h), (cx - w / 2, z + h)], y0, y1)
    prisma(b, [(cx - w / 2 - 0.05, z + h), (cx + w / 2 + 0.05, z + h), (cx + w / 2 - 0.08, z + h + 0.18),
               (cx - w / 2 + 0.08, z + h + 0.18)], y0 - 0.04, y1 + 0.04)


b = bmesh.new()
x = -10.55
while x < 4.9:
    if abs(x) > 0.85:
        almena(b, x, 0.02, 0.55, adarve(x))
    x += 1.38
x = 5.65
while x < 10.4:
    almena(b, x, -0.33, 0.25, 10.4)
    x += 1.45
objeto("AE_almenas", b, MAMP)

# --- templete de la Virgen, hacia el interior de la ciudad ---------------------------------------------
b = bmesh.new()
z = adarve(0)
caja(b, -0.85, 0.85, FONDO - 0.9, FONDO + 0.12, z - 0.1, z + 0.25)
for s in (-1, 1):
    x0, x1 = sorted((s * 0.5, s * 0.8))
    caja(b, x0, x1, FONDO - 0.75, FONDO + 0.05, z + 0.25, z + 1.7)
caja(b, -0.5, 0.5, FONDO - 0.75, FONDO - 0.55, z + 0.25, z + 1.7)
caja(b, -0.92, 0.92, FONDO - 0.85, FONDO + 0.15, z + 1.7, z + 1.92)
prisma(b, [(-0.88, z + 1.92), (0.88, z + 1.92), (0, z + 2.55)], FONDO - 0.8, FONDO + 0.1)
caja(b, -0.05, 0.05, FONDO - 0.1, FONDO, z + 2.5, z + 3.15)
caja(b, -0.24, 0.24, FONDO - 0.1, FONDO, z + 2.88, z + 2.98)
for s in (-1, 1):
    bmesh.ops.create_icosphere(b, subdivisions=2, radius=0.16, matrix=Matrix.Translation(sesgo(s * 0.78, FONDO - 0.1, z + 2.15)))
# imagen (silueta simplificada)
bmesh.ops.create_cone(b, cap_ends=True, segments=16, radius1=0.24, radius2=0.1, depth=0.75,
                      matrix=Matrix.Translation(sesgo(0, FONDO - 0.2, z + 0.63)))
bmesh.ops.create_icosphere(b, subdivisions=2, radius=0.12, matrix=Matrix.Translation(sesgo(0, FONDO - 0.2, z + 1.1)))
objeto("AE_templete", b, SILL)

# --- lapida conmemorativa y placa a la derecha ----------------------------------------------------------
b = bmesh.new()
caja(b, 5.35, 7.25, -0.46, -0.33, 2.55, 3.65)
objeto("AE_lapida", b, PLACA)
b = bmesh.new()
for k in range(8):
    largo = 1.5 if k < 7 else 0.9
    caja(b, 6.3 - largo / 2, 6.3 + largo / 2, -0.472, -0.455, 3.45 - k * 0.11, 3.49 - k * 0.11)
objeto("AE_lapida_texto", b, SOMBRA)

# --- suelo ----------------------------------------------------------------------------------------------
b = bmesh.new()
bmesh.ops.create_grid(b, x_segments=1, y_segments=1, size=30)
objeto("AE_suelo", b, SUELO)

# --- luz, cielo, camaras ----------------------------------------------------------------------------------
sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
sol.data.energy = 3.6
sol.rotation_euler = (math.radians(52), 0, math.radians(32))
sc.collection.objects.link(sol)
sc.world = bpy.data.worlds.new("Cielo")
sc.world.use_nodes = True
fondo = sc.world.node_tree.nodes["Background"]
fondo.inputs[0].default_value = (0.35, 0.55, 0.9, 1)
sc.render.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples = "CPU", 40
cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
(RAIZ / "blender").mkdir(exist_ok=True)


def foto(nombre, d, h, lente):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lente
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("plaza_mayor", (-3.5, -13.5, 1.7), (0.6, 0, 4.2), 28)
foto("interior", (4.5, 15.5, 3.5), (0.5, FONDO, 4.2), 28)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "arco_estrella.blend"), relative_remap=True)
