"""Paso 2: escalinata y Torre de Bujaco. Abre blender/arco_estrella.blend y guarda arco_estrella_bujaco.blend.

blender -b ../blender/arco_estrella.blend -P ae02_escalinata_bujaco.py
Posicion, lado y alturas de la torre y desnivel de la plaza: LiDAR PNOA 2018 (casco_lidar.npz), leidos a ojo sobre un
mapa de alturas (precision de 1-2 m). Detalles: foto Commons Research/Source/Commons/Torre de Bujaco 1 (estimados).
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent
sc = bpy.context.scene
random.seed(1173)
M = bpy.data.materials
MAMP, SILL, SUELO, HUECO = M["AE_mamposteria"], M["AE_silleria"], M["AE_suelo"], M["AE_hueco"]
PLAZA = -4.9
TX, TY, L = -24.0, -17.0, 6.5          # centro y semilado de la torre
ALERO = 12.5


def objeto(nombre, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)
    return o


def caja(b, x0, x1, y0, y1, z0, z1):
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def punta(b, x, y, z, lado, alto):
    h = lado / 2
    base = [b.verts.new((x + sx * h, y + sy * h, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    cima = b.verts.new((x, y, z + alto))
    b.faces.new(base[::-1])
    for i in range(4):
        b.faces.new((base[i], base[(i + 1) % 4], cima))


bpy.data.objects.remove(bpy.data.objects["AE_suelo"])

# --- suelos: plaza abajo y plataforma alta de la ciudad ------------------------------------------------
b = bmesh.new()
caja(b, -55, 35, -55, 30, PLAZA - 0.5, PLAZA)
objeto("AE_suelo_plaza", b, SUELO)
b = bmesh.new()
caja(b, -17.5, 12.0, -7.0, 22.0, PLAZA, -0.004)
objeto("AE_plataforma", b, MAMP)
b = bmesh.new()
caja(b, -17.45, 11.95, -6.95, 21.95, -0.1, 0.0)
objeto("AE_pavimento_alto", b, SUELO)

# --- escalinata: dos tramos de 14 peldanos con descansillo ----------------------------------------------
N, CONTRA, HUELLA, DESCANSO = 28, -PLAZA / 28, 0.36, 1.6
b = bmesh.new()
y = -7.0
for k in range(1, N):
    fondo = HUELLA + (DESCANSO if k == N // 2 else 0)
    caja(b, -6.5, 5.5, y - fondo, y, PLAZA, -k * CONTRA)
    y -= fondo
FIN = y
objeto("AE_escalinata", b, SILL)
# pretiles laterales inclinados
b = bmesh.new()
for x0, x1 in ((-7.0, -6.5), (5.5, 6.0)):
    perfil = [(-7.0, PLAZA), (-7.0, 0.55), (FIN, PLAZA + 0.75), (FIN, PLAZA)]
    ini = [b.verts.new((x0, py, pz)) for py, pz in perfil]
    fin = [b.verts.new((x1, py, pz)) for py, pz in perfil]
    b.faces.new(ini)
    b.faces.new(fin[::-1])
    for i in range(4):
        j = (i + 1) % 4
        b.faces.new((ini[i], fin[i], fin[j], ini[j]))
objeto("AE_pretiles", b, SILL)


def columna(b, x, y, z):
    for r0, r1, z0, z1 in ((0.42, 0.42, 0, 0.18), (0.36, 0.28, 0.18, 0.38), (0.27, 0.25, 0.38, 1.35),
                           (0.31, 0.31, 1.35, 1.45), (0.25, 0.26, 1.45, 1.75), (0.28, 0.4, 1.75, 1.9),
                           (0.4, 0.4, 1.9, 2.05)):
        bmesh.ops.create_cone(b, cap_ends=True, segments=20, radius1=r0, radius2=r1, depth=z1 - z0,
                              matrix=Matrix.Translation((x, y, z + (z0 + z1) / 2)))


b = bmesh.new()
for x in (-3.3, 3.3):
    columna(b, x, -6.45, 0.0)
objeto("AE_columnas", b, SILL)

# --- muralla a la izquierda del arco y union con la torre -------------------------------------------------
b = bmesh.new()
caja(b, -26.0, -11.0, 0.0, 3.2, PLAZA, 5.15)
caja(b, -28.0, -22.0, TY + L - 0.1, 3.2, PLAZA, 6.5)
caja(b, 5.2, 10.5, -0.35, 3.2, PLAZA, -0.3)
caja(b, -11.0, -3.5, 0.0, 3.2, PLAZA, -0.3)
caja(b, 3.5, 5.2, 0.0, 3.2, PLAZA, -0.3)
x = -25.3
while x < -11.2:
    caja(b, x - 0.36, x + 0.36, 0.02, 0.55, 5.1, 5.95)
    punta(b, x, 0.285, 5.95, 0.72, 0.28)
    x += 1.38
y = TY + L + 0.7
while y < -0.5:
    for x in (-27.75, -22.25):
        caja(b, x - 0.25, x + 0.25, y - 0.36, y + 0.36, 6.45, 7.3)
        punta(b, x, y, 7.3, 0.55, 0.28)
    y += 1.4
objeto("AE_muralla_norte", b, MAMP)

# --- Torre de Bujaco ----------------------------------------------------------------------------------------
b = bmesh.new()
caja(b, TX - L, TX + L, TY - L, TY + L, PLAZA, ALERO)
objeto("AE_bujaco_muros", b, MAMP)

s = bmesh.new()
# esquinales a soga y tizon
for sx in (-1, 1):
    for sy in (-1, 1):
        z, k = PLAZA, 0
        while z < ALERO - 0.05:
            alto = min(0.55, ALERO - z)
            lx, ly = (1.3, 0.75) if k % 2 == 0 else (0.75, 1.3)
            x0, x1 = sorted((TX + sx * (L + 0.04), TX + sx * (L - lx)))
            y0, y1 = sorted((TY + sy * (L + 0.04), TY + sy * (L - ly)))
            caja(s, x0, x1, y0, y1, z, z + alto - 0.025)
            z, k = z + alto, k + 1
# imposta y almenas con remate piramidal en las cuatro caras
for d in (-1, 1):
    caja(s, TX - L - 0.1, TX + L + 0.1, TY + d * L - 0.1, TY + d * L + 0.1, ALERO - 0.12, ALERO + 0.08)
    caja(s, TX + d * L - 0.1, TX + d * L + 0.1, TY - L - 0.1, TY + L + 0.1, ALERO - 0.12, ALERO + 0.08)
posiciones = [-L + 0.4 + k * (2 * L - 0.8) / 7 for k in range(8)]
sitios = {(p, d * (L - 0.28)) for p in posiciones for d in (-1, 1)}
sitios |= {(d * (L - 0.28), p) for p in posiciones[1:-1] for d in (-1, 1)}
for ox, oy in sorted(sitios):
    alto = 1.0 + (0.2 if abs(abs(ox) - L) < 0.5 and abs(abs(oy) - L) < 0.5 else 0.0)
    caja(s, TX + ox - 0.33, TX + ox + 0.33, TY + oy - 0.33, TY + oy + 0.33, ALERO, ALERO + alto)
    punta(s, TX + ox, TY + oy, ALERO + alto, 0.76, 0.55)


def matacan(ox, z, cara):
    """Balcon volado sobre mensulas; cara 'f' (hacia la plaza, -Y) o 'd' (+X)."""
    def c(a0, a1, sal0, sal1, z0, z1):
        if cara == "f":
            caja(s, TX + ox + a0, TX + ox + a1, TY - L - sal1, TY - L - sal0, z0, z1)
        else:
            caja(s, TX + L + sal0, TX + L + sal1, TY + ox + a0, TY + ox + a1, z0, z1)
    for u in (-1.0, -0.35, 0.35, 1.0):
        for k, sal in enumerate((0.75, 0.52, 0.28)):
            c(u - 0.13, u + 0.13, 0.0, sal, z - 0.24 * (k + 1), z - 0.24 * k)
    c(-1.25, 1.25, 0.0, 0.85, z, z + 0.2)
    c(-1.2, 1.2, 0.65, 0.82, z + 0.2, z + 1.05)


matacan(-3.0, ALERO - 2.0, "f")
matacan(0.0, ALERO - 2.0, "d")
matacan(3.6, 2.0, "f")
objeto("AE_bujaco_silleria", s, SILL)

h = bmesh.new()
# puerta en arco sobre el balcon bajo y saeteras
caja(h, TX + 3.1, TX + 4.1, TY - L - 0.06, TY - L + 0.02, 2.2, 3.8)
bmesh.ops.create_cone(h, cap_ends=True, segments=24, radius1=0.5, radius2=0.5, depth=0.08,
                      matrix=Matrix.Translation((TX + 3.6, TY - L - 0.02, 3.8)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
for ox, z in ((-1.5, 8.0), (2.0, 7.4)):
    caja(h, TX + ox - 0.09, TX + ox + 0.09, TY - L - 0.04, TY - L + 0.02, z, z + 0.9)
objeto("AE_bujaco_huecos", h, HUECO)

bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "arco_estrella_bujaco.blend"), relative_remap=True)

cam = sc.camera


def foto(nombre, d, h_, lente, res=(1600, 1100)):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h_) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lente
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("conjunto_plaza_mayor", (-8, -52, PLAZA + 3.0), (-11, -8, 2.6), 32)
foto("escalinata", (3.0, -31, PLAZA + 1.7), (-1.0, -4, 1.5), 28)
