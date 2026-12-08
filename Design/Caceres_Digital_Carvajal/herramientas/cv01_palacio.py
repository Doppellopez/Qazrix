"""Palacio y torre de Carvajal (Caceres). Planta y alturas del LiDAR PNOA 2018 (1 m); detalles de las fotos.

blender -b --factory-startup -P cv01_palacio.py
Ejes locales: X a lo largo de la fachada de la portada (rumbo 120 grados, ESE), Y hacia el interior.
Origen: UTM29N E 726225.0, N 4372765.6.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent
DIS = RAIZ.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(DIS / "Caceres_Digital_Golfines_Abajo" / "herramientas"))
import _materiales                                      # noqa: E402

_materiales.TEX = DIS / "Caceres_Digital_Santa_Maria" / "texturas" / "san_jorge"
material = _materiales.material
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rnd = random.Random(7)

fuente = (DIS / "Caceres_Digital_Golfines_Abajo" / "herramientas" / "ga04_paredes.py").read_text(encoding="utf-8")
fuente = fuente[fuente.index("class Cara:"):fuente.index("# --- lateral izquierdo")]
M = {
    "sill": material("silleria", "silleria_color.png", (1.3, 1.08, 0.8), 3.6),
    "talla": material("talla", "silleria_color.png", (1.45, 1.22, 0.92), 8.0),
    "dovela": material("dovela", "silleria_color.png", (1.2, 1.0, 0.76), 12.0),
    "mamp": material("mamposteria", "mamposteria_color.png", (1.9, 1.45, 1.05), 2.6),
    "cal": material("cal", "cal_color.png", (1.05, 1.03, 0.98), 3.0),
    "teja": material("teja", "teja_color.png", (1.25, 1.05, 0.85), 2.0),
    "madera": material("madera", "madera_color.png", (0.8, 0.62, 0.5), 1.6),
    "suelo": material("empedrado", "mamposteria_color.png", (0.9, 0.84, 0.76), 0.9),
    "vid": material("vidrio", rgb=(0.025, 0.035, 0.05), rug=0.1),
    "neg": material("hueco", rgb=(0.012, 0.01, 0.008)),
    "hierro": material("hierro", rgb=(0.02, 0.016, 0.013), rug=0.45),
    "cesped": material("cesped", rgb=(0.06, 0.14, 0.025), rug=0.95),
    "junta": material("junta", rgb=(0.17, 0.12, 0.08)),
}
MATS = {k: k for k in M}
B = {k: bmesh.new() for k in M}
exec(compile(fuente, "ga04", "exec"))


def caja(m, x0, x1, y0, y1, z0, z1):
    bmesh.ops.create_cube(B[m], size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def barra(m, a, b_, r, seg=6):
    d = Vector(b_) - Vector(a)
    bmesh.ops.create_cone(B[m], cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length,
                          matrix=Matrix.Translation((Vector(a) + Vector(b_)) / 2)
                          @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())


def bola(m, p, r):
    bmesh.ops.create_icosphere(B[m], subdivisions=2, radius=r, matrix=Matrix.Translation(p))


def volumen(nombre, x0, x1, y0, y1, h, mat="mamp"):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, h / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, h, 1)))
    me = bpy.data.meshes.new(nombre)
    b.to_mesh(me)
    b.free()
    me.materials.append(M[mat])
    sc.collection.objects.link(bpy.data.objects.new(nombre, me))


def tejado(x0, x1, y0, y1, z, alto):
    b = B["teja"]
    m = min(x1 - x0, y1 - y0) / 2
    base = [b.verts.new(v) for v in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))]
    if x1 - x0 >= y1 - y0:
        r0, r1 = b.verts.new((x0 + m, y0 + m, z + alto)), b.verts.new((x1 - m + 0.01, y0 + m, z + alto))
        caras = ((0, 1, r1, r0), (1, 2, r1), (2, 3, r0, r1), (3, 0, r0))
    else:
        r0, r1 = b.verts.new((x0 + m, y0 + m, z + alto)), b.verts.new((x0 + m, y1 - m + 0.01, z + alto))
        caras = ((0, 1, r0), (1, 2, r1, r0), (2, 3, r1), (3, 0, r0, r1))
    for c in caras:
        b.faces.new([base[i] if isinstance(i, int) else i for i in c])
    b.faces.new(base[::-1])


def alero(c, a0, a1, z, canes=False):
    """Cornisa de granito y hilera de tejas; z = coronacion del muro."""
    c.caja("talla", a0, a1, -0.1, 0.16, z - 0.34, z - 0.14)
    c.caja("talla", a0, a1, -0.1, 0.24, z - 0.14, z + 0.04)
    for i in range(int((a1 - a0) / 0.24)):
        a = a0 + 0.03 + i * 0.24
        c.caja("teja", a, a + 0.15, -0.25, 0.4, z + 0.04, z + 0.15)
    if canes:
        for i in range(int((a1 - a0) / 0.85)):
            a = a0 + 0.35 + i * 0.85
            c.caja("talla", a, a + 0.22, -0.05, 0.2, z - 0.62, z - 0.34)


def voladizo(c, centro, ancho, z, puertas=1, apuntada=False, vuelo=0.7):
    """Balcon de forja sobre tornapuntas en voluta, como los del palacio (sin losa de piedra)."""
    w = ancho / 2
    for i in range(puertas):
        a = centro + (i - (puertas - 1) / 2) * 2.1
        if apuntada:
            def ojiva(r, alto):
                return [(a - r, z), (a - r, z + alto - r * 1.4), (a - r * 0.75, z + alto - r * 0.6), (a, z + alto),
                        (a + r * 0.75, z + alto - r * 0.6), (a + r, z + alto - r * 1.4), (a + r, z)]
            c.prisma("talla", ojiva(0.72, 2.85), -0.02, 0.05)
            c.prisma("madera", ojiva(0.5, 2.55), 0.04, 0.08)
        else:
            c.caja("sill", a - 0.74, a + 0.74, -0.02, 0.06, z, z + 2.45)
            c.caja("madera", a - 0.52, a + 0.52, 0.05, 0.08, z, z + 2.15)
            c.caja("vid", a - 0.42, a - 0.06, 0.07, 0.095, z + 0.7, z + 2.0)
            c.caja("vid", a + 0.06, a + 0.42, 0.07, 0.095, z + 0.7, z + 2.0)
        c.caja("neg", a - 0.012, a + 0.012, 0.075, 0.1, z, z + 2.1)
    c.caja("hierro", centro - w, centro + w, 0.0, vuelo, z - 0.09, z)
    n = int(ancho / 0.13)
    for i in range(n + 1):
        a = centro - w + 0.02 + (ancho - 0.04) * i / n
        c.caja("hierro", a - 0.012, a + 0.012, vuelo - 0.04, vuelo - 0.015, z, z + 1.0)
    for k in range(1, 5):
        for a in (centro - w, centro + w - 0.025):
            c.caja("hierro", a, a + 0.025, k * vuelo / 5, k * vuelo / 5 + 0.025, z, z + 1.0)
    for zz in (z + 0.08, z + 0.98):
        c.caja("hierro", centro - w, centro + w, vuelo - 0.05, vuelo - 0.005, zz, zz + 0.04)
        for a in (centro - w, centro + w - 0.04):
            c.caja("hierro", a, a + 0.04, 0.0, vuelo, zz, zz + 0.04)
    for a in (centro - w + 0.02, centro + w - 0.02):
        bola("hierro", c.p(a, vuelo - 0.03, z + 1.12), 0.09)
    k_ = max(2, int(ancho / 0.9) + 1)
    for i in range(k_):
        a = centro - w + 0.12 + (ancho - 0.24) * i / (k_ - 1)
        barra("hierro", c.p(a, 0.03, z - 0.95), c.p(a, vuelo - 0.1, z - 0.1), 0.028)
        for cz, cd, r in ((z - 0.95, 0.17, 0.14), (z - 0.3, 0.2, 0.11)):
            pts = [c.p(a, cd + r * (1 - t / 24) * math.cos(t * 0.5), cz + r * (1 - t / 24) * math.sin(t * 0.5))
                   for t in range(18)]
            for p, q in zip(pts[:-1], pts[1:]):
                barra("hierro", p, q, 0.017, 5)


# =============== volumenes (alturas LiDAR) =================================================================
volumen("ala_oeste", -4.0, 3.0, 1.0, 24.0, 11.4)
volumen("crujia_sur", 3.0, 11.0, 1.0, 5.0, 11.4)
volumen("crujia_norte", 3.0, 9.0, 14.0, 24.0, 10.2)
volumen("norte_este", 9.0, 15.0, 14.0, 19.5, 10.4)
volumen("retranqueo", 11.0, 15.3, 3.5, 5.0, 10.9)
volumen("crujia_este", 12.0, 15.0, 5.0, 14.0, 10.3)
volumen("ala_este", 15.0, 25.0, 1.5, 19.5, 10.9)
tejado(-4.2, 3.2, 0.8, 24.2, 11.45, 2.4)
tejado(2.9, 11.15, 0.8, 5.1, 11.45, 1.2)
tejado(2.9, 9.1, 13.9, 24.2, 10.25, 1.3)
tejado(8.9, 15.1, 13.9, 19.7, 10.45, 1.2)
tejado(10.9, 15.35, 3.35, 5.1, 10.95, 0.6)
tejado(11.9, 15.1, 4.9, 14.1, 10.35, 1.0)
tejado(14.9, 25.2, 1.35, 19.7, 10.95, 1.9)

# =============== fachada de la portada (silleria) ===============================================================
sur = Cara("x", 1.0, -1)
sur.caja("sill", -4.0, 11.0, -0.02, 0.05, 0.0, 11.1)
sur.caja("sill", -4.02, -1.85, -0.02, 0.12, 0.0, 0.35)
sur.caja("sill", 1.45, 11.0, -0.02, 0.12, 0.0, 0.35)
PC, ZA, R0, R1 = -0.2, 2.85, 1.0, 2.65
sur.prisma("junta", [(PC - math.cos(math.pi * i / 32) * R1, ZA + math.sin(math.pi * i / 32) * R1) for i in range(33)],
           0.04, 0.062)
for k in range(13):                                     # grandes dovelas
    t0, t1 = math.pi * k / 13 + 0.007, math.pi * (k + 1) / 13 - 0.007
    ts = [t0 + (t1 - t0) * i / 4 for i in range(5)]
    sur.prisma("dovela" if k % 3 else "sill",
               [(PC - math.cos(t) * R0, ZA + math.sin(t) * R0) for t in ts]
               + [(PC - math.cos(t) * (R1 - 0.02), ZA + math.sin(t) * (R1 - 0.02)) for t in ts[::-1]], 0.05, 0.095)
for s in (-1, 1):                                       # jambas
    for k in range(6):
        sur.caja("dovela" if k % 2 else "sill", *sorted((PC + s * R0, PC + s * (R1 - 0.1 - 0.25 * (k % 2)))),
                 0.05, 0.092, k * ZA / 6 + 0.012, (k + 1) * ZA / 6 - 0.012)
sur.prisma("neg", arco(PC, 2.0, 0.0, ZA + 1.0), 0.09, 0.105)
sur.prisma("madera", [(PC + 0.12, 0.0), (PC + 0.12, ZA + 0.98), (PC + 0.55, ZA + 0.82), (PC + 0.86, ZA + 0.5),
                      (PC + 0.97, ZA), (PC + 0.97, 0.0)], 0.1, 0.12)
for i in range(5):
    for k in range(13):
        a, z = PC + 0.24 + i * 0.16, 0.25 + k * 0.27
        if z < ZA + math.sqrt(max(0.0, 1.0 - (a - PC) ** 2)) - 0.1:
            bola("hierro", sur.p(a, 0.125, z), 0.038)

# alfiz con escudo, yelmo y leon
A0, A1 = PC - 1.45, PC + 1.15
for a in (A0, A1 - 0.16):
    sur.caja("talla", a, a + 0.16, 0.03, 0.17, 6.35, 10.2)
    for r, z in ((0.17, 6.25), (0.13, 6.08), (0.07, 5.93)):
        bola("talla", sur.p(a + 0.08, 0.12, z), r)
sur.caja("talla", A0, A1, 0.03, 0.2, 10.2, 10.38)
sur.caja("talla", A0 + 0.1, A1 - 0.1, 0.03, 0.19, 7.05, 7.2)
EC = (A0 + A1) / 2
escudo_pts = [(EC - 0.45, 8.85), (EC - 0.5, 8.1), (EC - 0.3, 7.65), (EC, 7.4), (EC + 0.3, 7.65), (EC + 0.5, 8.1),
              (EC + 0.45, 8.85), (EC, 8.75)]
sur.prisma("talla", escudo_pts, 0.04, 0.17)
for p, q in zip(escudo_pts, escudo_pts[1:] + escudo_pts[:1]):
    barra("talla", sur.p(p[0], 0.18, p[1]), sur.p(q[0], 0.18, q[1]), 0.04)
barra("talla", sur.p(EC - 0.38, 0.18, 8.68), sur.p(EC + 0.3, 0.18, 7.82), 0.07, 8)      # banda
bola("talla", sur.p(EC - 0.02, 0.16, 9.08), 0.24)                                       # yelmo
sur.caja("talla", EC - 0.2, EC + 0.2, 0.04, 0.2, 8.85, 8.95)
sur.prisma("talla", [(EC - 0.14, 9.27), (EC - 0.22, 9.72), (EC - 0.02, 9.9), (EC + 0.15, 9.65), (EC + 0.1, 9.3)],
           0.05, 0.2)                                                                  # cuerpo del leon
bola("talla", sur.p(EC + 0.08, 0.17, 9.85), 0.14)
# balcon de esquina con puerta apuntada, placas y argollas
voladizo(sur, -2.65, 2.5, 6.3, 1, True, 0.85)
sur.caja("cal", -3.65, -3.1, 0.05, 0.075, 3.35, 3.85)
sur.caja("junta", -3.6, -3.05, 0.05, 0.08, 2.15, 2.65)
sur.caja("junta", 3.3, 4.1, 0.05, 0.085, 3.45, 3.95)
for a in (-3.15, 3.6):
    bola("hierro", sur.p(a, 0.1, 1.5), 0.09)
# vanos junto a la torre (callejon)
voladizo(sur, 8.6, 1.6, 6.0, 1, False, 0.6)
alero(sur, -4.15, 11.0, 11.4)
sillares(sur, -4.0, 1, 0.35, 11.0)
ret = Cara("x", 3.5, -1)
ventanita(ret, 12.9, 0.75, 7.3, 1.25)
alero(ret, 11.0, 15.3, 10.9)
ret.caja("sill", 11.6, 14.2, 0.0, 0.7, 0.0, 0.45)
for i in range(11):
    ret.caja("hierro", 11.65 + i * 0.25, 11.68 + i * 0.25, 0.62, 0.65, 0.45, 1.35)
ret.caja("hierro", 11.6, 14.2, 0.61, 0.66, 1.35, 1.39)

# =============== calle Amargura (oeste, X = -4) =====================================================================
oeste = Cara("y", -4.0, -1)
oeste.caja("sill", 1.0, 3.2, -0.02, 0.045, 0.0, 11.05)
sillares(oeste, 24.0, -1, 0.0, 11.0)
for y in (5.3, 9.9, 14.5, 19.1):
    voladizo(oeste, y, 1.5, 6.2, 1, False, 0.55)
for y in (7.4, 15.6):
    reja(oeste, y, 1.0, 1.1, 1.9)
ventanita(oeste, 21.6, 0.55, 2.2, 0.8)
oeste.caja("cal", 2.35, 2.8, 0.045, 0.065, 3.4, 3.85)
alero(oeste, 0.85, 24.0, 11.4)

# =============== fachada del jardin (norte) =========================================================================
nor = Cara("x", 19.5, 1)
nor.caja("sill", 9.0, 25.0, -0.02, 0.05, 0.0, 1.1)
nor.caja("sill", 14.0, 18.5, -0.02, 0.045, 1.1, 2.9)
voladizo(nor, 16.3, 4.4, 5.5, 2, False, 0.85)
for x, z in ((19.1, 8.0), (13.5, 7.9)):                  # escudetes
    nor.prisma("talla", [(x - 0.25, z + 0.55), (x - 0.25, z + 0.18), (x, z), (x + 0.25, z + 0.18), (x + 0.25, z + 0.55)],
               0.0, 0.1)
ventanita(nor, 16.9, 0.5, 8.7, 0.9)
nor.caja("sill", 18.2, 19.7, -0.02, 0.07, 6.35, 8.45)    # ventana con arco conopial lobulado
nor.prisma("neg", [(18.55, 6.6), (18.55, 7.6), (18.7, 7.95), (18.95, 8.15), (19.2, 7.95), (19.35, 7.6), (19.35, 6.6)],
           0.06, 0.09)
barra("talla", nor.p(18.95, 0.1, 6.6), nor.p(18.95, 0.1, 7.8), 0.04, 8)
nor.caja("talla", 18.25, 19.65, 0.0, 0.18, 6.35, 6.5)
nor.caja("sill", 10.6, 12.2, -0.02, 0.07, 6.0, 8.4)
nor.caja("vid", 10.9, 11.9, 0.06, 0.09, 6.2, 8.1)
for x in (17.0, 14.2, 11.0, 22.8):
    reja(nor, x, 1.05, 1.5, 1.35)
nor.caja("sill", 19.6, 21.2, -0.02, 0.07, 0.0, 2.75)
nor.caja("madera", 19.9, 20.9, 0.06, 0.09, 0.0, 2.45)
alero(nor, 15.0, 25.0, 10.9, True)
alero(Cara("x", 19.5, 1), 9.0, 15.0, 10.4, True)
alero(Cara("x", 24.0, 1), -4.0, 9.0, 10.2)
este = Cara("y", 25.0, 1)
for y in (6.0, 11.0, 15.5):
    reja(este, y, 1.0, 1.4, 1.5)
    voladizo(este, y, 1.5, 5.7, 1, False, 0.5)
alero(este, 1.5, 19.5, 10.9)

# =============== torre redonda ======================================================================================
TX, TY, TR, TH = 18.7, -1.4, 3.4, 19.0
b = bmesh.new()
bmesh.ops.create_cone(b, cap_ends=False, segments=72, radius1=TR + 0.12, radius2=TR - 0.1, depth=TH,
                      matrix=Matrix.Translation((TX, TY, TH / 2)))
me = bpy.data.meshes.new("torre")
b.to_mesh(me)
b.free()
me.materials.append(M["mamp"])
sc.collection.objects.link(bpy.data.objects.new("torre", me))
bmesh.ops.create_cone(B["mamp"], cap_ends=True, segments=72, radius1=TR - 0.35, radius2=TR - 0.35, depth=0.3,
                      matrix=Matrix.Translation((TX, TY, TH - 0.5)))
for i in range(220):                                    # coronacion irregular
    t = math.tau * i / 220
    r = TR - 0.2
    bmesh.ops.create_cube(B["mamp"], size=1.0, matrix=Matrix.Translation(
        (TX + r * math.cos(t), TY + r * math.sin(t), TH + rnd.uniform(-0.08, 0.08)))
        @ Matrix.Rotation(t, 4, "Z") @ Matrix.Diagonal((0.28, 0.14, rnd.uniform(0.12, 0.34), 1)))


def vano_torre(grados, z, w, h):
    """Ventanita en arco sobre el cilindro; grados desde +X (270 = hacia el sur)."""
    t = math.radians(grados)
    r = TR + 0.12 - 0.22 * (z / TH)
    m = Matrix.Translation((TX, TY, 0)) @ Matrix.Rotation(t, 4, "Z")
    for mat, ancho, z0, z1, d in (("talla", w + 0.42, z - 0.18, z + h + 0.22, 0.02), ("neg", w, z, z + h, 0.05)):
        perfil = arco(0.0, ancho, z0, z1, 10)
        ini = [B[mat].verts.new(m @ Vector((r - 0.25, a, zz))) for a, zz in perfil]
        fin = [B[mat].verts.new(m @ Vector((r + d, a, zz))) for a, zz in perfil]
        B[mat].faces.new(ini)
        B[mat].faces.new(fin[::-1])
        for i in range(len(perfil)):
            j = (i + 1) % len(perfil)
            B[mat].faces.new((ini[i], fin[i], fin[j], ini[j]))


vano_torre(242, 8.7, 0.5, 0.85)
vano_torre(262, 16.4, 0.45, 0.8)
vano_torre(200, 13.0, 0.35, 0.6)

# =============== patio =============================================================================================
PX0, PX1, PY0, PY1 = 3.0, 12.0, 5.0, 14.0
caja("suelo", PX0, PX1, PY0, PY1, 0.0, 0.03)
for t in (-1, 0, 1):
    caja("sill", 7.5 + t * 2.2 - 0.12, 7.5 + t * 2.2 + 0.12, PY0, PY1, 0.0, 0.045)
GAL, Z1, ZP = 1.6, 4.4, 10.3
lados = ((Cara("x", PY0, 1), PX0, PX1), (Cara("x", PY1, -1), PX0, PX1),
         (Cara("y", PX0, 1), PY0, PY1), (Cara("y", PX1, -1), PY0, PY1))
for c, a0, a1 in lados:
    c.caja("cal", a0, a1, -0.02, 0.025, 0.0, ZP)
    paso = (a1 - a0 - 2 * GAL) / 2
    for i in range(2):                                  # dos arcos por lado sobre columnas
        m, r = a0 + GAL + paso * (i + 0.5), paso / 2
        n = 16
        pts = [(m - r * math.cos(math.pi * k / n), 3.0 + min(r, 1.45) * math.sin(math.pi * k / n)) for k in range(n + 1)]
        for k in range(n):
            c.prisma("sill", [pts[k], pts[k + 1], (pts[k + 1][0], Z1 + 0.35), (pts[k][0], Z1 + 0.35)],
                     GAL - 0.25, GAL + 0.05)
        c.prisma("neg", [(m - 0.55, 0.0), (m - 0.55, 2.3), (m + 0.55, 2.3), (m + 0.55, 0.0)], 0.02, 0.05)
    for i in range(3):
        a = a0 + GAL + paso * i
        p = c.p(a, GAL - 0.1, 0)
        for r0, r1, z0, z1 in ((0.3, 0.3, 0.0, 0.2), (0.26, 0.2, 0.2, 0.4), (0.2, 0.17, 0.4, 2.7), (0.17, 0.3, 2.7, 3.05)):
            bmesh.ops.create_cone(B["talla"], cap_ends=True, segments=20, radius1=r0, radius2=r1, depth=z1 - z0,
                                  matrix=Matrix.Translation((p.x, p.y, (z0 + z1) / 2)))
    c.caja("talla", a0 + GAL, a1 - GAL, GAL - 0.3, GAL + 0.12, Z1 + 0.35, Z1 + 0.55)
    c.caja("cal", a0 + GAL, a1 - GAL, GAL - 0.2, GAL, Z1 + 0.55, ZP - 0.4)
    c.caja("talla", a0 + GAL, a1 - GAL, GAL - 0.25, GAL + 0.1, 6.25, 6.4)
    am = (a0 + a1) / 2
    c.caja("sill", am - 0.8, am + 0.8, GAL - 0.05, GAL + 0.06, 6.9, 8.7)
    c.caja("madera", am - 0.5, am + 0.5, GAL + 0.05, GAL + 0.08, 7.15, 8.45)
    for dx in (-0.28, 0.05):
        c.caja("vid", am + dx, am + dx + 0.23, GAL + 0.07, GAL + 0.095, 7.3, 8.3)
    c.caja("talla", a0 + GAL, a1 - GAL, GAL - 0.25, GAL + 0.14, ZP - 0.4, ZP - 0.2)
for i in range(8):                                      # montera de vidrio: solo la estructura
    x = PX0 + (PX1 - PX0) * i / 7
    caja("hierro", x - 0.03, x + 0.03, PY0, PY1, ZP + 0.45, ZP + 0.52)
for y in (PY0 + 0.1, 9.5, PY1 - 0.1):
    caja("hierro", PX0, PX1, y - 0.04, y + 0.04, ZP + 0.4, ZP + 0.47)

# =============== suelo y jardin =====================================================================================
caja("suelo", -45, 60, -40, 60, -0.4, -0.001)
caja("cesped", 7.0, 24.0, 21.5, 34.0, 0.0, 0.04)
caja("mamp", 25.0, 25.5, 19.5, 35.0, 0.0, 3.6)
caja("mamp", 6.0, 25.5, 35.0, 35.5, 0.0, 3.6)
caja("teja", 24.9, 25.6, 19.5, 35.0, 3.6, 3.8)
caja("teja", 6.0, 25.6, 34.9, 35.6, 3.6, 3.8)

for k, bm in B.items():
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"detalle_{k}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M[k])
    sc.collection.objects.link(bpy.data.objects.new(me.name, me))
# el patio es un hueco entre las crujias; los suelos y muros interiores ya estan puestos

for nombre, energia, rx, rz in (("Sol", 3.8, 48, -28), ("Relleno", 1.3, 55, 150)):
    luz = bpy.data.objects.new(nombre, bpy.data.lights.new(nombre, "SUN"))
    luz.data.energy = energia
    luz.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    sc.collection.objects.link(luz)
luz = bpy.data.objects.new("Patio", bpy.data.lights.new("Patio", "AREA"))
luz.data.energy, luz.data.size = 220.0, 5.0              # rebote de las paredes encaladas
luz.location = (7.5, 9.5, 9.6)
sc.collection.objects.link(luz)
sc.world = bpy.data.worlds.new("Cielo")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.3, 0.52, 0.92, 1)
sc.render.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples = "CPU", 32
cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
(RAIZ / "blender").mkdir(exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "carvajal.blend"), relative_remap=True)


def foto(nombre, d, h, lente, res, shift=0.0):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.shift_y = lente, shift
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("portada", (-8.5, -9.0, 1.7), (-0.8, 1.0, 1.7), 27, (1100, 1400), 0.28)
foto("torre", (1.5, -3.6, 1.7), (17.0, -0.6, 1.7), 24, (1100, 1500), 0.36)
foto("jardin", (11.0, 34.5, 3.0), (16.0, 19.5, 3.0), 24, (1500, 1100), 0.17)
foto("patio", (5.4, 7.0, 1.7), (11.0, 12.0, 1.7), 17, (1100, 1400), 0.3)
foto("aerea", (-34, -36, 40), (9, 9, 5), 45, (1500, 1200))
