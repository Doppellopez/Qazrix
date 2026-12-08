"""Laterales, trasera y tejados. INVENTADOS al estilo de la fachada: no hay fotos de esas caras.

blender -b ../blender/golfines_abajo_v2.blend -P ga04_paredes.py
"""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent
sc = bpy.context.scene
MATS = {"sill": "GA_silleria", "talla": "GA_talla", "vid": "GA_vidrio", "neg": "GA_hueco", "hierro": "GA_hierro",
        "teja": "GA_teja", "madera": "GA_madera", "mamp": "GA_mamposteria"}
B = {k: bmesh.new() for k in MATS}


class Cara:
    """Plano de muro: a = posicion a lo largo (X o Y), d = salida hacia fuera, z = altura."""

    def __init__(self, eje, plano, signo):
        self.eje, self.plano, self.signo = eje, plano, signo

    def p(self, a, d, z):
        f = self.plano + self.signo * d
        return Vector((a, f, z)) if self.eje == "x" else Vector((f, a, z))

    def caja(self, m, a0, a1, d0, d1, z0, z1):
        p, q = self.p(a0, d0, z0), self.p(a1, d1, z1)
        bmesh.ops.create_cube(B[m], size=1.0, matrix=Matrix.Translation((p + q) / 2)
                              @ Matrix.Diagonal((abs(q.x - p.x), abs(q.y - p.y), abs(q.z - p.z), 1)))

    def prisma(self, m, pts, d0, d1):
        b = B[m]
        ini = [b.verts.new(self.p(a, d0, z)) for a, z in pts]
        fin = [b.verts.new(self.p(a, d1, z)) for a, z in pts]
        b.faces.new(ini)
        b.faces.new(fin[::-1])
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            b.faces.new((ini[i], fin[i], fin[j], ini[j]))


def arco(c, w, z0, z1, n=16):
    r, zs = w / 2, z1 - w / 2
    return [(c - r, z0)] + [(c - r * math.cos(math.pi * k / n), zs + r * math.sin(math.pi * k / n))
                            for k in range(n + 1)] + [(c + r, z0)]


def reja(c_, c, w, z0, h):
    x0, x1, z1 = c - w / 2, c + w / 2, z0 + h
    c_.caja("sill", x0 - 0.2, x1 + 0.2, -0.03, 0.07, z0 - 0.1, z1 + 0.25)
    c_.caja("vid", x0, x1, 0.06, 0.09, z0, z1)
    c_.caja("sill", c - 0.035, c + 0.035, 0.08, 0.11, z0, z1)
    n = max(3, int(w / 0.22))
    for k in range(n + 1):
        a = x0 + w * k / n
        c_.caja("hierro", a - 0.017, a + 0.017, 0.24, 0.27, z0 - 0.04, z1 + 0.08)
    for z in (z0, z0 + h * 0.35, z0 + h * 0.7, z1 + 0.04):
        c_.caja("hierro", x0 - 0.04, x1 + 0.04, 0.23, 0.28, z, z + 0.035)
        for a in (x0 - 0.04, x1 + 0.01):
            c_.caja("hierro", a, a + 0.03, 0.0, 0.26, z, z + 0.035)
    c_.caja("talla", x0 - 0.28, x1 + 0.28, 0.0, 0.34, z0 - 0.26, z0 - 0.11)


def ventanita(c_, c, w, z0, h):
    c_.prisma("sill", arco(c, w + 0.34, z0 - 0.12, z0 + h + 0.17), -0.02, 0.08)
    c_.prisma("vid", arco(c, w, z0, z0 + h), 0.07, 0.095)
    c_.caja("talla", c - w / 2 - 0.25, c + w / 2 + 0.25, 0.0, 0.18, z0 - 0.22, z0 - 0.11)


def balcon(c_, c, z0):
    c_.caja("sill", c - 0.85, c + 0.85, -0.02, 0.07, z0, z0 + 2.75)
    c_.caja("madera", c - 0.65, c + 0.65, 0.06, 0.1, z0 + 0.05, z0 + 2.5)
    c_.caja("neg", c - 0.012, c + 0.012, 0.09, 0.11, z0 + 0.05, z0 + 2.5)
    c_.caja("talla", c - 1.2, c + 1.2, 0.0, 0.75, z0 - 0.18, z0)
    for a in (c - 0.9, c, c + 0.9):
        c_.prisma("talla", [(a - 0.12, z0 - 0.7), (a - 0.12, z0 - 0.18), (a + 0.12, z0 - 0.18),
                            (a + 0.12, z0 - 0.7)], 0.0, 0.3)
        c_.caja("talla", a - 0.12, a + 0.12, 0.0, 0.58, z0 - 0.4, z0 - 0.18)
    for k in range(17):
        a = c - 1.15 + 2.3 * k / 16
        c_.caja("hierro", a - 0.015, a + 0.015, 0.69, 0.72, z0, z0 + 1.0)
    c_.caja("hierro", c - 1.18, c + 1.18, 0.68, 0.73, z0 + 1.0, z0 + 1.05)
    for a in (c - 1.18, c + 1.15):
        c_.caja("hierro", a, a + 0.03, 0.0, 0.73, z0 + 1.0, z0 + 1.05)


def puerta(c_, c, w, h):
    r = w / 2
    for k in range(9):                                       # dovelas
        t0, t1 = math.pi * k / 9 + 0.015, math.pi * (k + 1) / 9 - 0.015
        pts = [(c - math.cos(t) * (r + 0.05), h - r + math.sin(t) * (r + 0.05)) for t in (t0, t1)]
        pts += [(c - math.cos(t) * (r + 0.6), h - r + math.sin(t) * (r + 0.6)) for t in (t1, t0)]
        c_.prisma("sill", pts, -0.02, 0.07)
    for s in (-1, 1):
        c_.caja("sill", c + s * r, c + s * (r + 0.4), -0.02, 0.075, 0.0, h - r)
    c_.prisma("madera", arco(c, w, 0.0, h), 0.0, 0.05)
    c_.caja("neg", c - 0.012, c + 0.012, 0.045, 0.062, 0.0, h)
    for z in (0.3 + 0.35 * k for k in range(int((h - r) / 0.35))):
        for k in range(6):
            a = c - r + 0.18 + k * (w - 0.36) / 5
            c_.caja("hierro", a - 0.035, a + 0.035, 0.05, 0.09, z, z + 0.07)
    c_.caja("sill", c - r - 0.5, c + r + 0.5, 0.0, 0.55, 0.0, 0.16)


def sillares(c_, a, sentido, z0, z1):
    """Esquina de sillares a soga y tizon; sentido = hacia dentro del paño."""
    z, k = z0, 0
    while z < z1 - 0.1:
        a0, a1 = sorted((a - sentido * 0.025, a + sentido * (0.95 if k % 2 else 0.55)))
        c_.caja("sill", a0, a1, -0.2, 0.04 if c_.eje == "x" else 0.055, z, min(z + 0.45, z1))
        z, k = z + 0.47, k + 1


def pano(c_, a0, a1, h, esquinas=(True, True), cornisa=True):
    """Zocalo, esquinas y cornisa con canecillos de un paño."""
    c_.caja("sill", a0, a1, -0.02, 0.1, 0.0, 0.75)
    if esquinas[0]:
        sillares(c_, a0, 1, 0.75, h - 0.1)
    if esquinas[1]:
        sillares(c_, a1, -1, 0.75, h - 0.1)
    if cornisa:
        c_.caja("talla", a0, a1, -0.05, 0.2, h - 0.12, h + 0.08)
        for k in range(int((a1 - a0) / 0.55)):
            a = a0 + 0.2 + k * 0.55
            c_.caja("talla", a, a + 0.18, -0.02, 0.15, h - 0.34, h - 0.12)


# --- lateral izquierdo (x = -12.5) ---------------------------------------------------------------------------
izq = Cara("y", -12.5, -1)
pano(izq, 0.15, 8.0, 13.6)
for y in (2.4, 5.7):
    reja(izq, y, 1.15, 1.3, 1.55)
    reja(izq, y, 1.35, 5.3, 2.1)
    ventanita(izq, y, 0.55, 9.9, 0.95)

# --- trasera -------------------------------------------------------------------------------------------------
tras = Cara("x", 8.0, 1)
pano(tras, -12.5, -7.2, 13.6, (True, False))
pano(tras, -7.2, -2.45, 11.3, (False, False))
pano(tras, -2.45, 5.8, 13.0, (False, True))
reja(tras, -9.85, 1.3, 1.3, 1.7)
balcon(tras, -9.85, 5.2)
ventanita(tras, -9.85, 0.6, 10.1, 1.0)
reja(tras, -4.8, 1.2, 1.4, 1.5)
reja(tras, -4.8, 1.3, 5.4, 1.9)
ventanita(tras, -4.8, 0.5, 9.1, 0.8)
puerta(tras, 0.0, 1.8, 2.9)
reja(tras, 3.6, 1.1, 1.3, 1.5)
for x in (-0.1, 3.5):
    reja(tras, x, 1.25, 5.4, 2.0)
    ventanita(tras, x, 0.6, 9.8, 1.1)
tras.caja("talla", -12.5, 5.8, -0.02, 0.1, 4.35, 4.55)                  # imposta

# --- torre: trasera (y = 6), derecha (x = 11.5) e izquierda (x = 5.5) -------------------------------------------
t_tras = Cara("x", 6.0, 1)
pano(t_tras, 5.8, 11.5, 22.5, (False, True), cornisa=False)
for z in (6.0, 11.5, 16.5):
    ventanita(t_tras, 8.7, 0.65, z, 1.2)
t_der = Cara("y", 11.5, 1)
pano(t_der, -0.35, 6.0, 22.5, cornisa=False)
reja(t_der, 2.8, 1.1, 1.4, 1.6)
reja(t_der, 2.8, 1.2, 6.0, 1.9)
balcon(t_der, 2.8, 11.2)
ventanita(t_der, 2.8, 0.6, 16.4, 1.1)
t_izq = Cara("y", 5.5, -1)
ventanita(t_izq, 2.6, 0.6, 16.0, 1.1)
for c_, a0, a1 in ((t_tras, 5.5, 11.5), (t_der, -0.35, 6.0), (t_izq, -0.35, 6.0)):
    c_.caja("talla", a0 - 0.05, a1 + 0.05, -0.05, 0.1, 19.95, 20.1)
Cara("y", 5.8, 1).caja("sill", 6.0, 8.0, -0.02, 0.04, 0.0, 0.75)


# --- tejados a cuatro aguas ----------------------------------------------------------------------------------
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
    for k in range(int((x1 - x0) / 0.28)):                  # cobijas en el alero trasero
        Cara("x", y1, 1).caja("teja", x0 + 0.06 + k * 0.28, x0 + 0.2 + k * 0.28, -0.25, 0.08, z, z + 0.09)


tejado(-12.65, -7.2, 0.9, 8.3, 13.75, 1.5)
tejado(-7.2, -2.45, 4.1, 8.3, 11.45, 1.2)
tejado(-2.45, 5.65, 0.9, 8.3, 13.15, 1.7)

for k, bm in B.items():
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"GA_paredes_{k}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials[MATS[k]])
    sc.collection.objects.link(bpy.data.objects.new(me.name, me))

# los volumenes originales se solapaban en el mismo plano trasero y salia una raya negra
for nombre in ("GA_torreon_bajo", "GA_torreon_alto"):
    for v in bpy.data.objects[nombre].data.vertices:
        if v.co.y > 3.9:
            v.co.y -= 0.012

bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "golfines_abajo_v3.blend"), relative_remap=True)
