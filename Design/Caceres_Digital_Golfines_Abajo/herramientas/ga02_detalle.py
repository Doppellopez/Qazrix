"""Palacio de los Golfines de Abajo (Caceres): fachada principal y torre. Medidas ESTIMADAS a ojo sobre
referencias/fotos (escala: puerta de 2,2 m de ancho). Sin LiDAR ni georreferencia.

blender -b --factory-startup -P ga02_detalle.py
Ejes: X a la derecha mirando la fachada, -Y hacia la plaza, Z arriba; origen en el umbral de la puerta.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(RAIZ / "herramientas"))
import _materiales                                      # noqa: E402

_materiales.TEX = RAIZ.parent / "Caceres_Digital_Santa_Maria" / "texturas" / "san_jorge"
material = _materiales.material
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rnd = random.Random(1515)

MAMP = material("GA_mamposteria", "mamposteria_color.png", (1.9, 1.55, 1.2), 2.8)
SILL = material("GA_silleria", "silleria_color.png", (1.45, 1.27, 1.0), 4.5)
TALLA = material("GA_talla", "silleria_color.png", (1.6, 1.4, 1.08), 9.0)
TEJA = material("GA_teja", "teja_color.png", (1.2, 1.05, 0.95), 2.0)
SUELO = material("GA_empedrado", "mamposteria_color.png", (0.95, 0.9, 0.85), 0.9)
MADERA = material("GA_madera", "madera_color.png", (1.1, 0.9, 0.75), 1.6)
VIDRIO = material("GA_vidrio", rgb=(0.02, 0.03, 0.05), rug=0.12)
NEGRO = material("GA_hueco", rgb=(0.012, 0.01, 0.008))
HIERRO = material("GA_hierro", rgb=(0.018, 0.016, 0.014), rug=0.45)


def objeto(nombre, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)
    return o


sill, talla, vid, neg, hierro, tej = (bmesh.new() for _ in range(6))


def caja(b, x0, x1, y0, y1, z0, z1):
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def bloque(nombre, mat, *m):
    b = bmesh.new()
    caja(b, *m)
    return objeto(nombre, b, mat)


def prisma(b, pts, y0, y1):
    """Perfil (x, z) extruido de y0 a y1."""
    ini = [b.verts.new((x, y0, z)) for x, z in pts]
    fin = [b.verts.new((x, y1, z)) for x, z in pts]
    b.faces.new(ini)
    b.faces.new(fin[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        b.faces.new((ini[i], fin[i], fin[j], ini[j]))


def arco(c, w, z0, z1, n=20):
    r, zs = w / 2, z1 - w / 2
    return [(c - r, z0)] + [(c - r * math.cos(math.pi * k / n), zs + r * math.sin(math.pi * k / n))
                            for k in range(n + 1)] + [(c + r, z0)]


def barra(b, a, c, r, seg=8):
    d = Vector(c) - Vector(a)
    bmesh.ops.create_cone(b, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length,
                          matrix=Matrix.Translation((Vector(a) + Vector(c)) / 2)
                          @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())


def bola(b, p, r):
    bmesh.ops.create_icosphere(b, subdivisions=2, radius=r, matrix=Matrix.Translation(p))


def reja(x0, x1, z0, z1, y):
    """Ventana adintelada con recercado, vidrio, reja volada y repisa; y = plano de la fachada."""
    caja(sill, x0 - 0.22, x1 + 0.22, y - 0.07, y + 0.05, z0 - 0.1, z1 + 0.28)
    caja(vid, x0, x1, y - 0.09, y - 0.06, z0, z1)
    caja(sill, (x0 + x1) / 2 - 0.04, (x0 + x1) / 2 + 0.04, y - 0.11, y - 0.08, z0, z1)
    n = max(3, int((x1 - x0) / 0.22))
    for k in range(n + 1):
        x = x0 - 0.06 + (x1 - x0 + 0.12) * k / n
        caja(hierro, x - 0.018, x + 0.018, y - 0.33, y - 0.29, z0 - 0.05, z1 + 0.12)
    for z in (z0, z0 + (z1 - z0) * 0.35, z0 + (z1 - z0) * 0.7, z1 + 0.08):
        caja(hierro, x0 - 0.08, x1 + 0.08, y - 0.34, y - 0.28, z, z + 0.04)
        for x in (x0 - 0.08, x1 + 0.05):
            caja(hierro, x, x + 0.03, y - 0.32, y, z, z + 0.04)
    caja(talla, x0 - 0.3, x1 + 0.3, y - 0.38, y, z0 - 0.28, z0 - 0.12)
    caja(talla, x0 - 0.2, x1 + 0.2, y - 0.2, y, z0 - 0.4, z0 - 0.28)


def escudo(c, z, w, y, corona=False):
    h = w * 1.3
    prisma(talla, [(c - w / 2, z + h / 2), (c - w / 2, z - h * 0.15), (c - w * 0.3, z - h * 0.4), (c, z - h / 2),
                   (c + w * 0.3, z - h * 0.4), (c + w / 2, z - h * 0.15), (c + w / 2, z + h / 2)], y - 0.12, y)
    caja(talla, c - 0.025, c + 0.025, y - 0.15, y - 0.1, z - h * 0.35, z + h * 0.42)
    caja(talla, c - w * 0.4, c + w * 0.4, y - 0.15, y - 0.1, z + 0.02, z + 0.07)
    for dx in (-0.22, 0.22):
        for dz in (-0.18, 0.28):
            bola(talla, (c + dx * w, y - 0.12, z + dz * h), w * 0.11)
    if corona:
        caja(talla, c - w * 0.42, c + w * 0.42, y - 0.16, y, z + h / 2 + 0.05, z + h / 2 + 0.2)
        for k in range(5):
            x = c - w * 0.34 + k * w * 0.17
            caja(talla, x - 0.04, x + 0.04, y - 0.13, y, z + h / 2 + 0.2, z + h / 2 + 0.38)
            bola(talla, (x, y - 0.08, z + h / 2 + 0.42), 0.055)


def voluta(c, z, r, y, giro=1):
    pts = [(c + giro * r * (1 - t / 30) * math.cos(t * 0.45), y, z + r * (1 - t / 30) * math.sin(t * 0.45))
           for t in range(22)]
    for a, b_ in zip(pts[:-1], pts[1:]):
        barra(talla, a, b_, 0.045, 6)


def tira(b, pts, r, y, seg=6):
    """Cordon por una lista de puntos (x, z) en el plano y."""
    for p, q in zip(pts[:-1], pts[1:]):
        barra(b, (p[0], y, p[1]), (q[0], y, q[1]), r, seg)


def grifo(o, u, n, s):
    """Animal alado rampante: o = pie junto al eje, u = direccion del muro, s = lado."""
    def P(a, h, f=0.0):
        return o + u * (s * a) + n * f + Vector((0, 0, h))

    def placa(pts, g):
        ini = [talla.verts.new(P(a, h, g)) for a, h in pts]
        fin = [talla.verts.new(P(a, h, -g)) for a, h in pts]
        talla.faces.new(ini)
        talla.faces.new(fin[::-1])
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            talla.faces.new((ini[i], fin[i], fin[j], ini[j]))

    placa([(0.13, 0.2), (0.2, 0.37), (0.36, 0.32), (0.4, 0.17), (0.25, 0.12)], 0.05)       # cuerpo
    placa([(0.13, 0.3), (0.09, 0.5), (0.17, 0.52), (0.22, 0.34)], 0.04)                     # cuello
    bola(talla, P(0.12, 0.55), 0.065)
    placa([(0.1, 0.58), (0.02, 0.54), (0.1, 0.51)], 0.02)                                   # pico
    for k, (a, h) in enumerate(((0.3, 0.68), (0.39, 0.66), (0.47, 0.58), (0.51, 0.47))):    # plumas
        placa([(0.22 + k * 0.035, 0.33), (a, h), (0.29 + k * 0.045, 0.3)], 0.025 - k * 0.003)
    for a0, a1 in ((0.16, 0.07), (0.34, 0.36)):                                             # patas
        barra(talla, P(a0, 0.2), P(a1, 0.04), 0.035, 6)
    cola = [P(0.45 + 0.13 * (1 - t / 20) * math.cos(3.1 + t * 0.4), 0.2 + 0.13 * (1 - t / 20) * math.sin(3.1 + t * 0.4))
            for t in range(17)]
    for a, c in zip([P(0.36, 0.2)] + cola[:-1], cola):
        barra(talla, a, c, 0.03, 5)


def balaustre(m, alto):
    for h, r0, r1, d in ((0.0, 0.13, 0.13, 0.12), (0.12, 0.08, 0.11, 0.2), (0.32, 0.14, 0.07, 0.16),
                         (0.48, 0.07, 0.09, 0.34), (0.82, 0.13, 0.13, 0.08), (0.9, 0.05, 0.05, 0.14),
                         (1.04, 0.05, 0.13, 0.16), (1.2, 0.13, 0.04, 0.08)):
        bmesh.ops.create_cone(talla, cap_ends=True, segments=10, radius1=r0, radius2=r1, depth=d * alto,
                              matrix=Matrix.Translation(m + Vector((0, 0, (h + d / 2) * alto))))
    bola(talla, m + Vector((0, 0, 1.36 * alto)), 0.07)


def cresteria(p0, p1, z):
    """Cresteria calada: parejas de grifos afrontados a un candelero, balaustres y cornisa de ovas."""
    a, b_ = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    largo = (b_ - a).length
    u = (b_ - a) / largo
    n = Vector((u.y, -u.x, 0))
    base = a + Vector((0, 0, z))
    barra(talla, base, b_ + Vector((0, 0, z)), 0.085)
    barra(talla, base + Vector((0, 0, -0.3)), b_ + Vector((0, 0, z - 0.3)), 0.045)
    for k in range(int(largo / 0.16)):
        bola(talla, base + u * (0.08 + k * 0.16) + n * 0.07 + Vector((0, 0, -0.15)), 0.055)
    tramos = max(1, int(round(largo / 1.9)))
    t = largo / tramos
    for k in range(tramos):
        m = base + u * (k + 0.5) * t
        e = min(1.0, (t / 2 - 0.12) / 0.62)
        for s_ in (-1, 1):
            grifo(m, u * e, n, s_)
        for h, r in ((0.12, 0.09), (0.3, 0.05), (0.46, 0.08), (0.62, 0.045)):
            bola(talla, m + Vector((0, 0, h)), r)
        barra(talla, m, m + Vector((0, 0, 0.7)), 0.03)
    for k in range(tramos + 1):
        balaustre(base + u * k * t, 0.95)


def esquina(x, y, z0, z1, sx):
    """Sillares a soga y tizon en una arista vertical; sx = sentido hacia el interior del paño."""
    z, k = z0, 0
    while z < z1 - 0.1:
        largo = 0.95 if k % 2 == 0 else 0.55
        a0, a1 = sorted((x - sx * 0.025, x + sx * largo))
        caja(sill, a0, a1, y - 0.03, y + 0.3, z, min(z + 0.45, z1))
        z, k = z + 0.47, k + 1


# --- volumenes -------------------------------------------------------------------------------------------
bloque("GA_ala_izquierda", MAMP, -12.5, -7.2, 0.15, 8.0, 0.0, 13.6)
bloque("GA_cuerpo_portada", MAMP, -2.5, 5.8, 0.0, 8.0, 0.0, 13.0)
bloque("GA_torreon_bajo", MAMP, -7.2, -2.45, -1.2, 8.0, 0.0, 11.3)
bloque("GA_torreon_alto", SILL, -7.2, -2.45, -1.2, 4.0, 11.3, 15.3)
# paño de silleria del cuerpo de la portada
caja(sill, -2.45, 4.7, -0.04, 0.05, 0.0, 13.0)
caja(sill, 4.7, 5.5, -0.035, 0.05, 0.0, 8.4)
for x, sx in ((-7.2, 1), (-2.45, -1)):
    esquina(x, -1.2, 0.0, 11.3, sx)
caja(sill, -7.2, -2.45, -1.28, -1.15, 0.0, 0.85)
caja(sill, -2.45, 5.8, -0.12, 0.0, 0.0, 0.5)
# imposta del torreon y cornisas bajo las crestas
caja(talla, -7.34, -2.31, -1.34, -1.1, 11.2, 11.42)
caja(talla, -7.34, -2.31, -1.34, 4.1, 15.2, 15.42)
caja(talla, -2.45, 4.7, -0.16, 0.05, 12.8, 13.02)
caja(talla, -12.5, -7.2, -0.01, 0.2, 13.4, 13.62)
cresteria((-7.2, -1.22), (-2.45, -1.22), 15.45)
cresteria((-2.45, -1.22), (-2.45, 2.0), 15.45)
cresteria((-7.2, -1.22), (-7.2, 2.0), 15.45)
cresteria((-2.25, -0.08), (4.6, -0.08), 13.05)
cresteria((-12.4, 0.08), (-7.35, 0.08), 13.65)

# --- portada ------------------------------------------------------------------------------------------------
Y = -0.04
junta, dov = bmesh.new(), [bmesh.new(), bmesh.new(), bmesh.new()]
Rd = 2.3
semi = [(-math.cos(math.pi * i / 32) * Rd, 2.0 + math.sin(math.pi * i / 32) * Rd) for i in range(33)]
prisma(junta, semi, Y - 0.02, Y + 0.01)
for k in range(11):
    t0, t1 = math.pi * k / 11 + 0.012, math.pi * (k + 1) / 11 - 0.012
    ts = [t0 + (t1 - t0) * i / 4 for i in range(5)]
    pts = [(-math.cos(t) * 1.3, 2.0 + math.sin(t) * 1.3) for t in ts]
    pts += [(-math.cos(t) * (Rd - 0.02), 2.0 + math.sin(t) * (Rd - 0.02)) for t in ts[::-1]]
    prisma(dov[(0, 1, 0, 2)[k % 4]], pts, Y - 0.075, Y - 0.01)
objeto("GA_junta", junta, material("GA_mortero", rgb=(0.16, 0.12, 0.08)))
for i, tinte in enumerate(((1.25, 1.1, 0.88), (1.0, 0.9, 0.74), (1.45, 1.26, 0.98))):
    objeto(f"GA_dovelas{i}", dov[i], material(f"GA_dovela{i}", "silleria_color.png", tinte, 11.0))
for grueso, sal in ((0.22, 0.12), (0.12, 0.17)):        # arquivolta moldurada
    borde = arco(0.0, 2.2 + 2 * grueso, 0.0, 3.1 + grueso)
    for a, b_ in zip(borde[:-1], borde[1:]):
        barra(talla, (a[0], Y - sal, a[1]), (b_[0], Y - sal, b_[1]), 0.07)
prisma(bm_puerta := bmesh.new(), arco(0.0, 2.2, 0.0, 3.1), Y - 0.1, Y)
objeto("GA_puerta", bm_puerta, MADERA)
caja(neg, -0.012, 0.012, Y - 0.115, Y - 0.1, 0.0, 3.1)
for z in [0.25 + 0.3 * k for k in range(10)]:           # clavos
    for k in range(9):
        x = -0.92 + k * 0.23
        if z < 2.0 + math.sqrt(max(0.0, 1.0 - x * x)):
            bola(hierro, (x, Y - 0.11, z), 0.042)
# alfiz escalonado: molduras que suben estrechandose
for s in (-1, 1):
    tramos = [(2.2, 2.2, 2.3, 5.45), (2.2, 1.48, 5.45, 5.45), (1.48, 1.48, 5.45, 8.9), (1.48, 0.98, 8.9, 8.9),
              (0.98, 0.98, 8.9, 11.9)]
    for x0, x1, z0, z1 in tramos:
        barra(talla, (s * x0, Y - 0.1, z0), (s * x1, Y - 0.1, z1), 0.1)
        n = int(math.hypot(x1 - x0, z1 - z0) / 0.13)
        for i in range(n):
            f = (i + 0.5) / n
            bola(talla, (s * (x0 + (x1 - x0) * f) + 0.035 * (-1) ** i, Y - 0.2, z0 + (z1 - z0) * f), 0.04)
    bola(talla, (s * 2.2, Y - 0.14, 2.25), 0.18)
    escudo(s * 1.76, 4.75, 0.55, Y)
    caja(talla, s * 1.76 - 0.4, s * 1.76 + 0.4, Y - 0.16, Y, 5.35, 5.52)
reja(-0.9, 0.95, 5.35, 7.9, Y)
reja(3.0, 4.15, 5.8, 7.3, Y)
reja(2.85, 4.4, 1.15, 2.75, Y)
# ventana geminada con conopio y escudo
for c in (-0.3, 0.36):
    prisma(talla, arco(c, 0.66, 10.35, 11.85), Y - 0.07, Y)
    prisma(vid, arco(c, 0.5, 10.45, 11.75), Y - 0.09, Y - 0.06)
barra(talla, (0.03, Y - 0.12, 10.4), (0.03, Y - 0.12, 11.45), 0.055, 12)
caja(talla, -0.08, 0.14, Y - 0.18, Y - 0.05, 11.4, 11.52)
caja(talla, -0.85, 0.92, Y - 0.2, Y, 10.18, 10.34)
for s in (-1, 1):
    curva = [(0.03 + s * 0.98, 11.5), (0.03 + s * 0.9, 12.05), (0.03 + s * 0.45, 12.32), (0.03 + s * 0.12, 12.4),
             (0.03, 12.72)]
    for a, b_ in zip(curva[:-1], curva[1:]):
        barra(talla, (a[0], Y - 0.12, a[1]), (b_[0], Y - 0.12, b_[1]), 0.08)
    voluta(0.03 + s * 0.45, 9.65, 0.32, Y - 0.06, s)
escudo(0.03, 12.0, 0.4, Y - 0.06)
caja(talla, -0.75, 0.8, Y - 0.08, Y, 9.15, 10.15)
escudo(0.03, 9.6, 0.42, Y - 0.06)
for k in range(14):                                     # medallon circular bajo la ventana
    t, u = 2 * math.pi * k / 14, 2 * math.pi * (k + 1) / 14
    barra(talla, (0.3 * math.cos(t), Y - 0.06, 8.55 + 0.3 * math.sin(t)),
          (0.3 * math.cos(u), Y - 0.06, 8.55 + 0.3 * math.sin(u)), 0.045)

# --- escudo grande del torreon, cartela, medallones y roleos ---------------------------------------------------
C, YT = -4.82, -1.2


def hoja(x, z, ang, largo, y):
    u = Vector((math.cos(ang), 0, math.sin(ang)))
    v = Vector((-u.z, 0, u.x))
    p = Vector((x, y, z))
    a, m1, c, m2 = p, p + u * largo * 0.5 + v * largo * 0.28, p + u * largo, p + u * largo * 0.5 - v * largo * 0.28
    q = [talla.verts.new(w) for w in (a, m1, c, m2)]
    nervio = talla.verts.new(p + u * largo * 0.5 + Vector((0, -0.07, 0)))
    for i in range(4):
        talla.faces.new((q[i], q[(i + 1) % 4], nervio))
    talla.faces.new(q[::-1])


for s in (-1, 1):                                       # roleos de hojarasca
    for dx, z, r in ((0.98, 14.55, 0.4), (1.08, 13.75, 0.34), (0.55, 14.8, 0.22), (0.72, 14.05, 0.2)):
        cx = C + s * dx
        voluta(cx, z, r, YT - 0.08, s)
        for k in range(15):
            t = k * 0.46
            px, pz = cx + s * r * math.cos(t), z + r * math.sin(t)
            ang = math.atan2(pz - z, px - cx) + (0.7 if k % 2 else -0.5)
            hoja(px, pz, ang, 0.2 + 0.06 * rnd.random(), YT - 0.045 - 0.04 * rnd.random())
        bola(talla, (cx, YT - 0.09, z), 0.07)
    tira(talla, [(C + s * 0.3, 14.3), (C + s * 0.6, 14.45), (C + s * 0.75, 14.2), (C + s * 1.2, 14.15),
                 (C + s * 1.35, 13.45), (C + s * 0.95, 13.35)], 0.05, YT - 0.07)

# escudo cuartelado
borde = [(C - 0.5, 14.2), (C - 0.5, 13.35), (C - 0.42, 13.05), (C - 0.22, 12.86), (C, 12.78), (C + 0.22, 12.86),
         (C + 0.42, 13.05), (C + 0.5, 13.35), (C + 0.5, 14.2)]
prisma(talla, borde, YT - 0.12, YT)
tira(talla, borde + [borde[0]], 0.04, YT - 0.14)
tira(talla, [(C, 14.2), (C, 12.8)], 0.025, YT - 0.13)
tira(talla, [(C - 0.5, 13.52), (C + 0.5, 13.52)], 0.025, YT - 0.13)


def flor(x, z, e):
    y = YT - 0.14
    hoja(x, z - 0.02 * e, math.pi / 2, 0.24 * e, y)
    for s in (-1, 1):
        tira(talla, [(x, z - 0.04 * e), (x + s * 0.07 * e, z + 0.1 * e), (x + s * 0.14 * e, z + 0.1 * e),
                     (x + s * 0.15 * e, z + 0.03 * e)], 0.028 * e, y)
    tira(talla, [(x - 0.09 * e, z - 0.03 * e), (x + 0.09 * e, z - 0.03 * e)], 0.025, y - 0.01)
    hoja(x, z - 0.02 * e, -math.pi / 2, 0.14 * e, y)


def castillo(x, z):
    y0, y1 = YT - 0.16, YT - 0.11
    caja(talla, x - 0.17, x + 0.17, y0, y1, z - 0.19, z - 0.02)
    for dx, alto in ((-0.12, 0.16), (0.0, 0.23), (0.12, 0.16)):
        caja(talla, x + dx - 0.045, x + dx + 0.045, y0, y1, z - 0.02, z + alto)
        for m in (-0.035, 0.035):
            caja(talla, x + dx + m - 0.018, x + dx + m + 0.018, y0, y1, z + alto, z + alto + 0.04)
    prisma(neg, arco(x, 0.07, z - 0.19, z - 0.09), y0 - 0.005, y0 + 0.01)


flor(C - 0.25, 13.8, 1.15)
castillo(C + 0.25, 13.85)
castillo(C - 0.24, 13.22)
flor(C + 0.23, 13.22, 1.0)
# yelmo con penacho
caja(talla, C - 0.24, C + 0.24, YT - 0.2, YT, 14.22, 14.34)
bola(talla, (C, YT - 0.14, 14.55), 0.22)
caja(talla, C - 0.16, C + 0.16, YT - 0.34, YT - 0.2, 14.4, 14.5)
for k in range(4):
    caja(neg, C - 0.13 + k * 0.075, C - 0.095 + k * 0.075, YT - 0.352, YT - 0.34, 14.42, 14.48)
for k in range(7):
    hoja(C, 14.72, math.pi * (0.15 + 0.7 * k / 6), 0.36, YT - 0.14)

# cartela con letrero
caja(talla, C - 0.66, C + 0.66, YT - 0.09, YT, 12.0, 12.7)
caja(sill, C - 0.56, C + 0.56, YT - 0.1, YT - 0.085, 12.07, 12.63)
tira(talla, [(C - 0.57, 12.06), (C + 0.57, 12.06), (C + 0.57, 12.64), (C - 0.57, 12.64), (C - 0.57, 12.06)],
     0.028, YT - 0.11)
cu = bpy.data.curves.new("letrero", "FONT")
cu.body, cu.align_x, cu.align_y = "ESTA ES LA\nCASA DE LOS\nGOLFINES", "CENTER", "CENTER"
cu.size, cu.space_line, cu.extrude = 0.14, 1.05, 0.004
letras = bpy.data.objects.new("GA_letrero", cu)
letras.location, letras.rotation_euler = (C, YT - 0.106, 12.35), (math.pi / 2, 0, 0)
cu.materials.append(material("GA_letra", rgb=(0.07, 0.05, 0.03)))
sc.collection.objects.link(letras)
for s in (-1, 1):
    barra(talla, (C + s * 0.75, YT - 0.08, 12.05), (C + s * 0.75, YT - 0.08, 12.62), 0.055)
# trofeo bajo la cartela: media corona, rodela y lanzas cruzadas
tira(talla, [(C - 0.7 * math.cos(math.pi * k / 16), 11.98 - 0.42 * math.sin(math.pi * k / 16)) for k in range(17)],
     0.06, YT - 0.06)
for s in (-1, 1):
    barra(talla, (C - s * 0.72, YT - 0.05, 11.5), (C + s * 0.55, YT - 0.05, 11.95), 0.028)
    for k in range(5):
        hoja(C + s * (0.25 + 0.09 * k), 11.68 + 0.045 * k, -math.pi / 2 + s * 0.5, 0.17, YT - 0.05)
for r, prof in ((0.21, 0.08), (0.14, 0.12), (0.06, 0.17)):
    bmesh.ops.create_cone(talla, cap_ends=True, segments=24, radius1=r, radius2=r * 0.85, depth=prof,
                          matrix=Matrix.Translation((C, YT - prof / 2, 11.77)) @ Matrix.Rotation(math.pi / 2, 4, "X"))

# medallones con busto
for s in (-1, 1):
    mx, mz = C + s * 1.9, 14.65
    bmesh.ops.create_cone(talla, cap_ends=True, segments=28, radius1=0.38, radius2=0.38, depth=0.05,
                          matrix=Matrix.Translation((mx, YT - 0.025, mz)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    tira(talla, [(mx + 0.39 * math.cos(math.tau * k / 24), mz + 0.39 * math.sin(math.tau * k / 24))
                 for k in range(25)], 0.055, YT - 0.07)
    prisma(talla, [(mx - 0.28, mz - 0.25), (mx - 0.2, mz - 0.1), (mx, mz - 0.04), (mx + 0.2, mz - 0.1),
                   (mx + 0.28, mz - 0.25), (mx, mz - 0.34)], YT - 0.14, YT)
    barra(talla, (mx, YT - 0.11, mz - 0.1), (mx, YT - 0.13, mz + 0.04), 0.06)
    cabeza = (mx - s * 0.02, YT - 0.16, mz + 0.1)
    bola(talla, cabeza, 0.125)
    bola(talla, (cabeza[0] - s * 0.01, YT - 0.28, mz + 0.08), 0.032)
    for k in range(9):
        t = math.pi * (-0.1 + 1.2 * k / 8)
        bola(talla, (cabeza[0] + 0.12 * math.cos(t), YT - 0.14, cabeza[2] + 0.12 * math.sin(t)), 0.055)

# --- ala izquierda: huecos ---------------------------------------------------------------------------------------
reja(-10.7, -8.8, 5.2, 7.5, 0.15)
reja(-10.5, -8.65, 1.15, 2.8, 0.15)
prisma(sill, arco(-9.3, 0.7, 9.9, 11.0), 0.07, 0.16)
prisma(vid, arco(-9.3, 0.44, 10.05, 10.85), 0.05, 0.08)

# --- torre de la derecha, con galeria y matacan ------------------------------------------------------------------
TX0, TX1, TY0, TY1, TH = 5.5, 11.5, -0.35, 6.0, 22.5
torre = bloque("GA_torre", MAMP, TX0, TX1, TY0, TY1, 0.0, TH)


def cortar(obj, b):
    cortador = objeto("corte", b, NEGRO)
    mod = obj.modifiers.new("hueco", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", cortador
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cortador)


b = bmesh.new()
caja(b, TX0 + 0.55, TX1 - 0.55, TY0 + 0.55, TY1 - 0.55, TH - 2.5, TH - 0.35)
cortar(torre, b)
for c in (7.05, 9.95):
    b = bmesh.new()
    prisma(b, [(c - 1.05, TH - 2.4), (c - 1.05, TH - 1.1)]
           + [(c - 1.05 * math.cos(math.pi * k / 12), TH - 1.1 + 0.45 * math.sin(math.pi * k / 12)) for k in range(1, 12)]
           + [(c + 1.05, TH - 1.1), (c + 1.05, TH - 2.4)], TY0 - 0.3, TY1 + 0.3)
    cortar(torre, b)
for x, sx in ((TX0, 1), (TX1, -1)):
    esquina(x, TY0, 0.0, TH, sx)
caja(talla, TX0 - 0.1, TX1 + 0.1, TY0 - 0.1, TY0 + 0.1, TH - 2.55, TH - 2.4)
caja(talla, TX0 - 0.15, TX1 + 0.15, TY0 - 0.15, TY1 + 0.15, TH - 0.1, TH + 0.12)
a = [(TX0 - 0.45, TY0 - 0.45), (TX1 + 0.45, TY0 - 0.45), (TX1 + 0.45, TY1 + 0.45), (TX0 - 0.45, TY1 + 0.45)]
base = [tej.verts.new((x, y, TH + 0.12)) for x, y in a]
cima = tej.verts.new(((TX0 + TX1) / 2, (TY0 + TY1) / 2, TH + 1.5))
tej.faces.new(base[::-1])
for i in range(4):
    tej.faces.new((base[i], base[(i + 1) % 4], cima))
# matacan sobre tres canes lobulados
CM, ZM = (TX0 + TX1) / 2, 16.9
for dx in (-0.95, 0.0, 0.95):
    for j, sal in enumerate((1.05, 0.72, 0.4)):
        z1 = ZM - j * 0.48
        caja(talla, CM + dx - 0.17, CM + dx + 0.17, TY0 - sal + 0.2, TY0, z1 - 0.48, z1)
        barra(talla, (CM + dx - 0.17, TY0 - sal + 0.2, z1 - 0.24), (CM + dx + 0.17, TY0 - sal + 0.2, z1 - 0.24), 0.23, 16)
caja(talla, CM - 1.3, CM + 1.3, TY0 - 1.15, TY0, ZM, ZM + 0.18)
caja(talla, CM - 1.28, CM + 1.28, TY0 - 1.13, TY0 - 0.88, ZM + 0.18, ZM + 1.1)
for x in (CM - 1.28, CM + 1.06):
    caja(talla, x, x + 0.22, TY0 - 0.9, TY0, ZM + 0.18, ZM + 1.1)
for z0, z1 in ((ZM + 1.15, ZM + 2.05), (9.4, 10.7)):
    prisma(sill, arco(CM, 1.0, z0 - 0.12, z1 + 0.14), TY0 - 0.08, TY0)
    prisma(neg, arco(CM, 0.66, z0, z1), TY0 - 0.095, TY0 - 0.07)

# tejados traseros
for x0, x1, y0, y1, z in ((-12.5, -7.2, 0.7, 8.0, 13.6), (-2.45, 5.5, 0.6, 8.0, 13.0), (-7.2, -2.45, 4.0, 8.0, 11.3)):
    caja(tej, x0, x1, y0, y1, z, z + 0.22)

objeto("GA_silleria", sill, SILL)
objeto("GA_talla", talla, TALLA)
objeto("GA_vidrios", vid, VIDRIO)
objeto("GA_huecos", neg, NEGRO)
objeto("GA_hierros", hierro, HIERRO)
objeto("GA_tejados", tej, TEJA)
bloque("GA_banco", SILL, -2.45, -1.55, -0.55, -0.04, 0.0, 0.5)
bloque("GA_suelo", SUELO, -30, 30, -35, 12, -0.4, 0.0)

# --- luz y camaras -------------------------------------------------------------------------------------------------
sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
sol.data.energy = 4.0
sol.rotation_euler = (math.radians(50), 0, math.radians(-30))
sc.collection.objects.link(sol)
sc.world = bpy.data.worlds.new("Cielo")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.3, 0.52, 0.92, 1)
sc.render.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples = "CPU", 40
cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
(RAIZ / "blender").mkdir(exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "golfines_abajo_v2.blend"), relative_remap=True)


def foto(nombre, d, h, lente, res, shift=0.0):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.shift_y = lente, shift
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = str(RAIZ / "renders" / "v2" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("fachada", (-0.5, -33, 3.0), (-0.5, 0, 3.0), 38, (1500, 1500), 0.22)
foto("esquina", (-19, -24, 1.7), (-0.5, 0, 9.5), 34, (1600, 1300))
foto("escudo", (C, -9.5, 8.0), (C, -1.2, 13.7), 62, (1300, 1400))
foto("portada", (2.5, -11.5, 1.7), (-0.3, 0, 6.0), 28, (1200, 1500))
