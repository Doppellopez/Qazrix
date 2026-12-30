"""Caballero de la Orden de San Jorge, de incógnito. Modelo propio generado por código.

    blender -b --factory-startup -P Tools/Art/caballero_san_jorge/caballero.py -- [carpeta_de_render]

Disfraz de caminante: capa negra con capucha, embozo sobre boca y nariz. Debajo, loriga, sobreveste blanca con la
cruz roja (se ve por la abertura de la capa) y espada al cinto.
Frente del modelo: -Y de Blender (+Z en Unity). Pies en el origen. Unos 1,8 m.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parents[3]
FBX = RAIZ / "Assets" / "_Qazrix" / "Art" / "Characters" / "CaballeroSanJorge" / "Caballero_SanJorge_Incognito.fbx"
random.seed(1229)

bpy.ops.wm.read_factory_settings(use_empty=True)
ESCENA = bpy.context.scene


def material(nombre, rgb, rugoso=0.85, metal=0.0):
    m = bpy.data.materials.new("Cab_" + nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    lineal = tuple(c ** 2.2 for c in rgb) + (1.0,)
    b.inputs["Base Color"].default_value = lineal
    b.inputs["Roughness"].default_value = rugoso
    b.inputs["Metallic"].default_value = metal
    m.diffuse_color = lineal
    return m


CAPA = material("Capa", (0.018, 0.017, 0.019), 0.95)
EMBOZO = material("Embozo", (0.20, 0.17, 0.13), 0.95)
BLANCO = material("Sobreveste", (0.82, 0.79, 0.70), 0.9)
ROJO = material("Cruz", (0.62, 0.06, 0.05), 0.85)
MALLA = material("Loriga", (0.42, 0.43, 0.45), 0.45, 0.85)
ACERO = material("Acero", (0.66, 0.67, 0.70), 0.28, 1.0)
CUERO = material("Cuero", (0.23, 0.13, 0.07), 0.6)
CUERO_NEGRO = material("CueroOscuro", (0.11, 0.08, 0.06), 0.6)
LATON = material("Laton", (0.72, 0.55, 0.24), 0.35, 1.0)
PIEL = material("Piel", (0.66, 0.46, 0.34), 0.7)
PELO = material("Pelo", (0.13, 0.08, 0.05), 0.9)
SACO = material("Arpillera", (0.52, 0.43, 0.27), 0.98)
MADERA = material("Madera", (0.30, 0.19, 0.10), 0.8)

PIEZAS = []


def objeto(nombre, verts, caras, mat, suave=True, grueso=0.0):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], caras)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nombre, me)
    ESCENA.collection.objects.link(o)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = suave
    if grueso:                                           # paños: con grueso, para que Unity los vea por las dos caras
        s = o.modifiers.new("grueso", "SOLIDIFY")
        s.thickness = grueso
        s.offset = 0.0
    PIEZAS.append(o)
    return o


def manto(nombre, anillos, mat, seg=48, arco=None, pliegues=0.0, grueso=0.012, n_pliegues=11):
    """Superficie de anillos elípticos. anillos: (z, rx, ry, cy, abertura_grados). La abertura queda delante (-Y)."""
    verts, caras = [], []
    total = len(anillos)
    for k, (z, rx, ry, cy, abertura) in enumerate(anillos):
        media = math.radians(abertura) / 2
        for i in range(seg + 1):
            t = i / seg
            a = -math.pi / 2 + media + t * (2 * math.pi - 2 * media)
            caida = k / max(1, total - 1)
            onda = 1 + pliegues * caida * (math.sin(a * n_pliegues) + 0.5 * math.sin(a * 5 + 1.7))
            verts.append((rx * onda * math.cos(a), cy + ry * onda * math.sin(a), z))
    for k in range(total - 1):
        for i in range(seg):
            a, b = k * (seg + 1) + i, (k + 1) * (seg + 1) + i
            caras.append((a, a + 1, b + 1, b))
    return objeto(nombre, verts, caras, mat, True, grueso)


def tubo(nombre, puntos, radios, mat, seg=20, tapas=True):
    """Tubo que sigue una línea de puntos, con un radio en cada uno."""
    pts = [Vector(p) for p in puntos]
    verts, caras = [], []
    ref = Vector((0, 1, 0))
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        u = t.cross(ref)
        if u.length < 1e-4:
            u = t.cross(Vector((1, 0, 0)))
        u.normalize()
        v = t.cross(u)
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append(p + (u * math.cos(a) + v * math.sin(a)) * radios[k])
    for k in range(len(pts) - 1):
        for i in range(seg):
            a, b, c = k * seg + i, k * seg + (i + 1) % seg, (k + 1) * seg + (i + 1) % seg
            caras.append((a, b, c, (k + 1) * seg + i))
    if tapas:
        caras.append(tuple(range(seg)))
        caras.append(tuple(range((len(pts) - 1) * seg, len(pts) * seg)))
    return objeto(nombre, verts, caras, mat)


def elipsoide(nombre, centro, radios, mat, seg=28, anillos=18):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=anillos, radius=1.0)
    verts = [(centro[0] + v.co.x * radios[0], centro[1] + v.co.y * radios[1], centro[2] + v.co.z * radios[2]) for v in bm.verts]
    bm.verts.index_update()
    caras = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return objeto(nombre, verts, caras, mat)


def caja(nombre, centro, tam, mat, giro=None, bisel=0.006):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=tam, verts=bm.verts)
    if bisel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bisel, min(tam) * 0.3), segments=2, affect="EDGES", profile=0.5)
    bm.verts.index_update()
    r = giro or Matrix.Identity(3)
    verts = [Vector(centro) + r @ v.co for v in bm.verts]
    caras = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return objeto(nombre, verts, caras, mat, False)


# ---------------------------------------------------------------- piernas y botas
for s, lado in ((-1, "der"), (1, "izq")):
    x = 0.11 * s
    tubo(f"Pierna_{lado}", [(x * 0.9, 0, 0.98), (x, 0, 0.74), (x * 1.08, -0.01, 0.52), (x * 1.12, 0, 0.36)], [0.098, 0.083, 0.064, 0.064], MALLA)
    tubo(f"Bota_{lado}", [(x * 1.12, 0, 0.46), (x * 1.13, 0.004, 0.30), (x * 1.16, 0.008, 0.10), (x * 1.16, 0.006, 0.05)], [0.074, 0.066, 0.056, 0.060], CUERO)
    tubo(f"Vuelta_{lado}", [(x * 1.12, 0, 0.47), (x * 1.12, 0, 0.42)], [0.083, 0.080], CUERO_NEGRO)
    elipsoide(f"Pie_{lado}", (x * 1.18, -0.045, 0.048), (0.066, 0.135, 0.048), CUERO)
    caja(f"Suela_{lado}", (x * 1.18, -0.04, 0.012), (0.12, 0.25, 0.024), CUERO_NEGRO, bisel=0.01)

# ---------------------------------------------------------------- cuerpo: loriga y sobreveste
manto("Loriga_torso", [(0.92, 0.165, 0.115, 0, 0), (1.10, 0.155, 0.105, 0, 0), (1.34, 0.195, 0.125, 0, 0),
                       (1.47, 0.205, 0.115, 0.005, 0), (1.53, 0.12, 0.085, 0.005, 0), (1.56, 0.065, 0.065, 0, 0)], MALLA, grueso=0.0)
manto("Loriga_faldon", [(1.00, 0.170, 0.118, 0, 0), (0.80, 0.198, 0.145, 0, 0), (0.62, 0.213, 0.158, 0, 0)], MALLA, pliegues=0.025, grueso=0.008)
SOBREVESTE = [(0.52, 0.246, 0.188), (0.72, 0.228, 0.172), (0.95, 0.188, 0.135), (1.07, 0.172, 0.122),
              (1.20, 0.188, 0.130), (1.34, 0.210, 0.142), (1.46, 0.216, 0.130), (1.52, 0.150, 0.102)]
manto("Sobreveste", [(z, rx, ry, 0, 0) for z, rx, ry in SOBREVESTE], BLANCO, seg=64, grueso=0.008)


def frente(x, z):
    """Cara delantera de la sobreveste en (x, z), un poco por fuera: la cruz va pintada sobre ella."""
    for (z0, rx0, ry0), (z1, rx1, ry1) in zip(SOBREVESTE, SOBREVESTE[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            rx, ry = rx0 + (rx1 - rx0) * t, ry0 + (ry1 - ry0) * t
            return -ry * math.sqrt(max(0.0, 1 - (x / rx) ** 2)) - 0.009
    return -0.14


def parche(nombre, x0, x1, z0, z1, mat, nx=8, nz=16):
    verts, caras = [], []
    for j in range(nz + 1):
        z = z0 + (z1 - z0) * j / nz
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            verts.append((x, frente(x, z), z))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            caras.append((a, a + 1, a + nx + 2, a + nx + 1))
    return objeto(nombre, verts, caras, mat, True, 0.004)


parche("Cruz_palo", -0.030, 0.030, 1.10, 1.45, ROJO, 6, 24)
parche("Cruz_brazo", -0.112, 0.112, 1.29, 1.35, ROJO, 16, 4)
for v in PIEZAS[-1].data.vertices:
    v.co.y -= 0.0015                                    # por delante del palo, sin parpadeo en el cruce

manto("Cinturon", [(1.035, 0.186, 0.138, 0, 0), (1.095, 0.183, 0.135, 0, 0)], CUERO, seg=64, grueso=0.014)
caja("Hebilla", (0, -0.150, 1.065), (0.065, 0.016, 0.055), LATON)
caja("Bolsa", (-0.135, -0.135, 0.975), (0.095, 0.06, 0.115), CUERO, Matrix.Rotation(math.radians(-30), 3, "Z"), 0.02)

# ---------------------------------------------------------------- espada al cinto (cadera izquierda, bajo la capa: la mano cae por fuera)
eje = Vector((0.13, 0.08, -1.0)).normalized()
boca = Vector((0.150, -0.082, 1.03))
tubo("Vaina", [boca, boca + eje * 0.45, boca + eje * 0.80, boca + eje * 0.84], [0.030, 0.026, 0.020, 0.006], CUERO_NEGRO, seg=8)
tubo("Contera", [boca + eje * 0.74, boca + eje * 0.83], [0.024, 0.014], LATON, seg=8)
tubo("Puno", [boca, boca - eje * 0.14], [0.018, 0.017], CUERO, seg=10)
tubo("Arriaz", [boca + Vector((-0.062, 0, -0.008)), boca + Vector((0.062, 0, 0.008))], [0.013, 0.013], ACERO, seg=10)
elipsoide("Pomo", boca - eje * 0.168, (0.033, 0.021, 0.033), ACERO)
tubo("Tahali", [(0.105, -0.118, 1.09), boca + eje * 0.14], [0.016, 0.016], CUERO, seg=8)

# ---------------------------------------------------------------- brazos (caídos, en A)
BRAZOS = {"der": [(-0.20, 0.01, 1.455), (-0.285, 0.015, 1.19), (-0.315, -0.015, 0.94)],
          "izq": [(0.20, 0.01, 1.455), (0.285, 0.015, 1.19), (0.315, -0.015, 0.94)]}
for lado, (hombro, codo, mano) in BRAZOS.items():
    h, c, m = Vector(hombro), Vector(codo), Vector(mano)
    tubo(f"Brazo_{lado}", [h, h.lerp(c, 0.5), c, c.lerp(m, 0.55), m], [0.072, 0.060, 0.050, 0.043, 0.034], MALLA)
    tubo(f"Manga_{lado}", [h, h.lerp(c, 0.55), c], [0.084, 0.072, 0.064], CAPA)
    d = (m - c).normalized()
    tubo(f"Guantelete_{lado}", [m - d * 0.085, m - d * 0.02, m + d * 0.005], [0.052, 0.040, 0.036], CUERO)
    elipsoide(f"Mano_{lado}", tuple(m + d * 0.038), (0.038, 0.040, 0.052), CUERO)
# ---------------------------------------------------------------- cabeza embozada
tubo("Cuello", [(0, 0.005, 1.50), (0, -0.002, 1.62)], [0.056, 0.052], PIEL)
elipsoide("Cabeza", (0, -0.012, 1.675), (0.088, 0.100, 0.118), PIEL)
elipsoide("Nariz", (0, -0.110, 1.668), (0.017, 0.022, 0.030), PIEL)
for s, lado in ((-1, "der"), (1, "izq")):
    elipsoide(f"Ojo_{lado}", (0.032 * s, -0.106, 1.692), (0.014, 0.006, 0.007), PELO)
    caja(f"Ceja_{lado}", (0.034 * s, -0.110, 1.712), (0.046, 0.012, 0.011), PELO, Matrix.Rotation(math.radians(9 * s), 3, "Y"))
manto("Cofia", [(1.60, 0.100, 0.112, -0.008, 150), (1.70, 0.100, 0.115, -0.006, 130), (1.76, 0.085, 0.102, -0.008, 90),
                (1.795, 0.055, 0.068, -0.008, 0), (1.806, 0.008, 0.01, -0.008, 0)], MALLA, grueso=0.006)
# Embozo: tapa boca y nariz y cae sobre el pecho.
def embozo(mat, seg=96, filas=40):
    """El embozo con caída: ceñido sobre la nariz, arrugado en rollos en el cuello y con un pico de tela sobre el pecho."""
    base = [(1.50, 0.125, 0.135, -0.004), (1.57, 0.092, 0.118, -0.010), (1.625, 0.096, 0.126, -0.012), (1.668, 0.095, 0.131, -0.012)]
    verts, caras = [], []
    for k in range(filas + 1):
        z = 1.50 + (1.668 - 1.50) * k / filas
        n = next(i for i in range(len(base) - 1) if z <= base[i + 1][0] + 1e-9)
        t = (z - base[n][0]) / (base[n + 1][0] - base[n][0])
        rx, ry, cy = (base[n][c] + t * (base[n + 1][c] - base[n][c]) for c in (1, 2, 3))
        alto = k / filas
        for i in range(seg + 1):
            a = math.pi / 2 + i / seg * 2 * math.pi             # la costura, en la nuca
            frente = max(0.0, -math.sin(a))                       # 1 delante, 0 a los lados y detrás
            # rollos de tela que bajan en V hacia delante; se alisan al llegar a la nariz
            fase = 2 * math.pi * (z + 0.030 * frente ** 2 + 0.006 * math.sin(3 * a + 0.8)) / 0.043
            fuerza = 0.010 * min(1.0, (1 - alto) * 1.9) * (0.75 + 0.25 * math.sin(5 * a + 2.0))
            rollo = fuerza * (0.5 + 0.5 * math.sin(fase)) ** 1.6
            menudas = 0.0016 * (1 - alto) * (0.5 + 0.5 * math.sin(17 * a + 55 * z))
            pico = max(0.0, 1 - alto / 0.3) * frente ** 6          # la punta que cae sobre el pecho
            fuera = rollo + menudas + 0.026 * pico
            verts.append(((rx + fuera) * math.cos(a), cy + (ry + fuera) * math.sin(a), z - 0.055 * pico))
    for k in range(filas):
        for i in range(seg):
            a, b = k * (seg + 1) + i, (k + 1) * (seg + 1) + i
            caras.append((a, a + 1, b + 1, b))
    return objeto("Embozo", verts, caras, mat, True, 0.006)


embozo(EMBOZO)

# ---------------------------------------------------------------- capucha, esclavina y capa
manto("Capucha", [(1.53, 0.165, 0.155, 0.018, 75), (1.62, 0.136, 0.158, 0.012, 108), (1.71, 0.138, 0.165, 0.004, 112),
                  (1.775, 0.128, 0.162, -0.004, 100), (1.825, 0.102, 0.140, -0.002, 72), (1.86, 0.062, 0.100, 0.022, 0),
                  (1.875, 0.012, 0.022, 0.060, 0)], CAPA, seg=56, grueso=0.016)
manto("Esclavina", [(1.565, 0.130, 0.130, 0.012, 16), (1.50, 0.262, 0.170, 0.012, 16), (1.42, 0.312, 0.190, 0.014, 14),
                    (1.31, 0.325, 0.202, 0.016, 18)], CAPA, seg=64, pliegues=0.035, grueso=0.012)
manto("Capa", [(1.50, 0.200, 0.150, 0.015, 46), (1.30, 0.285, 0.185, 0.035, 24), (1.05, 0.300, 0.215, 0.045, 26),
               (0.75, 0.335, 0.250, 0.055, 32), (0.45, 0.370, 0.285, 0.070, 38), (0.17, 0.400, 0.315, 0.085, 44)],
      CAPA, seg=96, pliegues=0.055, grueso=0.012, n_pliegues=13)
# ---------------------------------------------------------------- esqueleto humanoide: pesos de cada pieza
LADOS = {"der": ("Right", -1), "izq": ("Left", 1)}           # la izquierda del caballero es +X


def tramo(z, z0, z1):
    """0 en z0 (o por debajo) y 1 en z1 (o por encima), suave."""
    t = max(0.0, min(1.0, (z - z0) / (z1 - z0)))
    return t * t * (3 - 2 * t)


def mezcla(a, b, t):
    r = {}
    for d, f in ((a, 1 - t), (b, t)):
        for k, v in d.items():
            r[k] = r.get(k, 0.0) + v * f
    return r


def torso(v):
    r = mezcla({"Hips": 1}, {"Spine": 1}, tramo(v.z, 1.00, 1.14))
    r = mezcla(r, {"Chest": 1}, tramo(v.z, 1.18, 1.32))
    return r


def pano(cuanto, rodilla=-0.45):
    """Faldones y capa: por debajo de la cadera siguen en parte a la pierna de su lado."""
    def f(v):
        if v.z >= 0.95:
            return torso(v)
        pierna = cuanto * tramo(-v.z, -0.95, rodilla)
        izq = tramo(v.x, -0.10, 0.10)
        return {"Hips": 1 - pierna, "LeftUpperLeg": pierna * izq, "RightUpperLeg": pierna * (1 - izq)}
    return f


CADENA = [(0.94, 0.265, 0.68, 0.315), (0.68, 0.315, 0.42, 0.360), (0.42, 0.360, 0.17, 0.400)]   # (z, y) de arriba y de abajo


def capa(v):
    """Como un paño, pero de rodilla abajo sigue sobre todo a la espinilla: el borde no se hunde al agacharse."""
    # los delanteros siguen a la pierna casi tanto como la sobreveste (si no, esta los atraviesa); la espalda, menos
    base = mezcla(pano(0.55)(v), pano(0.98, -0.70)(v), tramo(-v.y, -0.06, 0.12))
    abajo = tramo(-v.z, -0.62, -0.30) * 0.8
    izq = tramo(v.x, -0.14, 0.14)
    r = mezcla(base, {"LeftLowerLeg": izq, "RightLowerLeg": 1 - izq}, abajo)
    # la mitad baja de la espalda de la capa va con su propia cadena: la mueve el viento (CapaViento en Unity)
    detras = tramo(v.y, 0.02, 0.18) * tramo(-v.z, -0.98, -0.76) * 0.95
    if detras <= 0:
        return r
    a_2 = tramo(-v.z, -0.76, -0.60)
    a_3 = tramo(-v.z, -0.50, -0.34)
    cadena = mezcla(mezcla({"Capa_1": 1}, {"Capa_2": 1}, a_2), {"Capa_3": 1}, a_3)
    return mezcla(r, cadena, detras)


def brazo(lado):
    nombre, _ = LADOS[lado]
    h, c, m = (Vector(p) for p in BRAZOS[lado])

    def f(v):
        d1, d2 = (c - h).normalized(), (m - c).normalized()
        corte = (d1 + d2).normalized()                        # plano del codo
        t = tramo((v - c).dot(corte), -0.06, 0.06)
        r = {f"{nombre}UpperArm": 1 - t, f"{nombre}LowerArm": t}
        hombro = 1 - tramo((v - h).dot(d1), -0.02, 0.10)
        return mezcla(r, {f"{nombre}Shoulder": 1}, hombro * 0.6)
    return f


def pierna(lado):
    nombre, _ = LADOS[lado]

    def f(v):
        r = mezcla({f"{nombre}LowerLeg": 1}, {f"{nombre}UpperLeg": 1}, tramo(v.z, 0.47, 0.57))
        return mezcla(r, {"Hips": 1}, tramo(v.z, 0.90, 1.00))
    return f


def fijo(hueso):
    return lambda v: {hueso: 1.0}


def regla(n):
    lado = n.split("_")[-1]
    if lado in LADOS:
        nombre, _ = LADOS[lado]
        base = n[:-len(lado) - 1]
        if base == "Pierna":
            return pierna(lado)
        if base in ("Bota", "Vuelta"):
            return fijo(f"{nombre}LowerLeg")
        if base in ("Pie", "Suela"):
            return fijo(f"{nombre}Foot")
        if base in ("Brazo", "Manga"):
            return brazo(lado)
        if base == "Guantelete":
            return fijo(f"{nombre}LowerArm")
        if base == "Mano":
            return fijo(f"{nombre}Hand")
        if base == "Ojo" or base == "Ceja":
            return fijo("Head")
    if n.startswith(("Loriga_torso", "Cruz")):
        return torso
    if n == "Loriga_faldon":
        return pano(0.97, -0.72)
    if n == "Sobreveste":
        return pano(0.97, -0.70)
    if n == "Capa":
        return capa
    if n in ("Cinturon", "Hebilla", "Bolsa", "Vaina", "Contera", "Puno", "Arriaz", "Pomo", "Tahali"):
        return fijo("Hips")
    if n == "Esclavina":
        def esclavina(v):
            fuera = tramo(abs(v.x), 0.17, 0.32) * 0.55
            return mezcla({"Chest": 1}, {("LeftUpperArm" if v.x > 0 else "RightUpperArm"): 1}, fuera)
        return esclavina
    if n in ("Capucha", "Embozo"):
        return lambda v: mezcla({"Chest": 1}, {"Head": 1}, tramo(v.z, 1.53, 1.66))
    if n == "Cuello":
        return lambda v: mezcla({"Chest": 1}, {"Neck": 1}, tramo(v.z, 1.50, 1.57))
    if n in ("Cabeza", "Nariz", "Cofia"):
        return fijo("Head")
    raise ValueError("Pieza sin hueso: " + n)


# ---------------------------------------------------------------- un solo objeto, con su grueso aplicado, y a FBX
dg = bpy.context.evaluated_depsgraph_get()
for o in PIEZAS:
    nueva = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = nueva
    nombre_pieza = o.name
    f = regla(nombre_pieza)
    for v in o.data.vertices:
        for hueso, peso in f(v.co).items():
            if peso > 0.001:
                (o.vertex_groups.get(hueso) or o.vertex_groups.new(name=hueso)).add([v.index], peso, "REPLACE")
bpy.ops.object.select_all(action="DESELECT")
for o in PIEZAS:
    o.select_set(True)
bpy.context.view_layer.objects.active = PIEZAS[0]
bpy.ops.object.join()
modelo = bpy.context.view_layer.objects.active
modelo.name = modelo.data.name = "Caballero_SanJorge_Incognito"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(island_margin=0.005)
bpy.ops.object.mode_set(mode="OBJECT")

# El embozo lleva textura propia (textura_embozo.py): una vuelta a la cabeza en u, del pecho a la nariz en v.
ranura = modelo.data.materials.find(EMBOZO.name)
uvs = modelo.data.uv_layers.active.data
mundo_modelo = modelo.matrix_world
for cara in modelo.data.polygons:
    if cara.material_index != ranura:
        continue
    puntos = [mundo_modelo @ modelo.data.vertices[i].co for i in cara.vertices]
    us = [0.5 + math.atan2(p.x, -p.y) / (2 * math.pi) for p in puntos]
    if max(us) - min(us) > 0.5:                              # la costura, detrás
        us = [t + 1 if t < 0.5 else t for t in us]
    for bucle, p, t in zip(cara.loop_indices, puntos, us):
        uvs[bucle].uv = (t, (p.z - 1.445) / 0.223)
nodos = EMBOZO.node_tree
imagen = nodos.nodes.new("ShaderNodeTexImage")
imagen.image = bpy.data.images.load(str(FBX.parent / "Caballero_Embozo.png"))
nodos.links.new(imagen.outputs["Color"], nodos.nodes["Principled BSDF"].inputs["Base Color"])
nodos.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1)

HUESOS = [("Hips", None, (0, 0.005, 0.97), (0, 0.005, 1.08)),
          ("Spine", "Hips", (0, 0.005, 1.08), (0, 0.005, 1.25)),
          ("Chest", "Spine", (0, 0.005, 1.25), (0, 0.005, 1.50)),
          ("Neck", "Chest", (0, 0.003, 1.50), (0, -0.004, 1.60)),
          ("Head", "Neck", (0, -0.004, 1.60), (0, -0.010, 1.79))]
for lado, (nombre, s_) in LADOS.items():
    hombro, codo, mano = (Vector(p) for p in BRAZOS[lado])
    punta = mano + (mano - codo).normalized() * 0.085
    x = 0.11 * s_
    HUESOS += [(f"{nombre}Shoulder", "Chest", (0.045 * s_, 0.008, 1.45), tuple(hombro)),
               (f"{nombre}UpperArm", f"{nombre}Shoulder", tuple(hombro), tuple(codo)),
               (f"{nombre}LowerArm", f"{nombre}UpperArm", tuple(codo), tuple(mano)),
               (f"{nombre}Hand", f"{nombre}LowerArm", tuple(mano), tuple(punta)),
               (f"{nombre}UpperLeg", "Hips", (x * 0.9, 0, 0.95), (x * 1.08, -0.012, 0.52)),
               (f"{nombre}LowerLeg", f"{nombre}UpperLeg", (x * 1.08, -0.012, 0.52), (x * 1.16, 0.008, 0.09)),
               (f"{nombre}Foot", f"{nombre}LowerLeg", (x * 1.16, 0.008, 0.09), (x * 1.19, -0.14, 0.03))]

for i, (z0, y0, z1, y1) in enumerate(CADENA):
    HUESOS.append((f"Capa_{i + 1}", "Chest" if i == 0 else f"Capa_{i}", (0, y0, z0), (0, y1, z1)))

datos = bpy.data.armatures.new("Esqueleto")
esqueleto = bpy.data.objects.new("Esqueleto", datos)
ESCENA.collection.objects.link(esqueleto)
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = esqueleto
esqueleto.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for nombre, padre, cabeza, cola in HUESOS:
    h = datos.edit_bones.new(nombre)
    h.head, h.tail = cabeza, cola
    if padre:
        h.parent = datos.edit_bones[padre]
bpy.ops.object.mode_set(mode="OBJECT")
modelo.parent = esqueleto
modelo.modifiers.new("esqueleto", "ARMATURE").object = esqueleto
sin = sum(1 for v in modelo.data.vertices if not v.groups)
print(f"ESQUELETO: {len(datos.bones)} huesos, vertices sin peso {sin}")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animaciones
ACCIONES = animaciones.crear(esqueleto)
print("ANIMACIONES:", ", ".join(ACCIONES))

FBX.parent.mkdir(parents=True, exist_ok=True)
modelo.select_set(True)
esqueleto.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(FBX), use_selection=True, object_types={"MESH", "ARMATURE"}, axis_forward="-Z", axis_up="Y",
                         apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=True,
                         bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0.0)
alto = max(v.co.z for v in modelo.data.vertices) - min(v.co.z for v in modelo.data.vertices)
modelo.data.calc_loop_triangles()
print(f"CABALLERO: {len(modelo.data.loop_triangles)} triangulos, {alto:.2f} m, {len(modelo.data.materials)} materiales, {FBX}")

# ---------------------------------------------------------------- render de comprobación: tres vistas y la cara
argumentos = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if argumentos:
    salida = Path(argumentos[0])
    for x, giro in ((-1.15, 0), (0.0, -40), (1.15, 180)):
        copia = modelo.copy()
        ESCENA.collection.objects.link(copia)
        copia.location.x = x
        copia.rotation_euler.z = math.radians(giro)
    modelo.hide_render = True
    mundo = bpy.data.worlds.new("m")
    ESCENA.world = mundo
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.22, 0.26, 1)
    mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    bpy.ops.mesh.primitive_plane_add(size=20)
    bpy.context.object.data.materials.append(material("SueloRender", (0.45, 0.43, 0.40)))
    for rot, fuerza in (((50, 0, -30), 3.0), ((65, 0, 60), 1.0), ((55, 0, 170), 1.2)):
        sol = bpy.data.lights.new("sol", "SUN")
        sol.energy = fuerza
        sol.angle = math.radians(8)
        o = bpy.data.objects.new("sol", sol)
        ESCENA.collection.objects.link(o)
        o.rotation_euler = [math.radians(a) for a in rot]
    cam = bpy.data.cameras.new("cam")
    camara = bpy.data.objects.new("cam", cam)
    ESCENA.collection.objects.link(camara)
    ESCENA.camera = camara
    ESCENA.render.engine = "CYCLES"
    ESCENA.cycles.samples = 48
    ESCENA.cycles.use_denoising = True

    def foto(fichero, ojo, mira, lente, ancho, alto_px):
        camara.location = ojo
        camara.rotation_euler = (Vector(mira) - Vector(ojo)).to_track_quat("-Z", "Y").to_euler()
        cam.lens = lente
        ESCENA.render.resolution_x, ESCENA.render.resolution_y = ancho, alto_px
        ESCENA.render.filepath = str(salida / fichero)
        bpy.ops.render.render(write_still=True)

    foto("caballero_vistas.png", (0, -6.2, 1.45), (0, 0, 0.95), 70, 1600, 1000)
    foto("caballero_cara.png", (-1.55, -1.45, 1.66), (-1.15, 0, 1.53), 80, 900, 900)


    # Vídeo de las animaciones: fotogramas en <salida>/anim.
    for o in list(ESCENA.collection.objects):
        if o.type == "MESH" and o != modelo and o.name.startswith("Caballero"):
            bpy.data.objects.remove(o)
    modelo.hide_render = False
    (salida / "anim").mkdir(exist_ok=True)
    print("FOTOGRAMAS:", animaciones.video(ESCENA, esqueleto, ACCIONES, camara, salida / "anim"))
