"""Iglesia de San Francisco Javier y plaza de San Jorge (Caceres) para Qazrix, hechas de nuevo desde cero (2026-12-07).

Escribe:
  Assets/_Qazrix/Art/Environment/SanJorge/SanJorge.fbx            iglesia, terraza, escaleras, balaustrada y plaza
  Assets/_Qazrix/Data/Zones/Z01/z01_san_jorge.json                 colocacion, techos del terreno y pavimento
  Assets/_Qazrix/Data/Zones/Z01/z01_san_jorge_entorno.json         zona sin edificios alrededor

No parte de ninguna malla: cada pieza se construye aqui. La FACHADA se midio sobre la foto de Commons
«Cáceres - Iglesia de San Francisco Javier 01.jpg» (Zarateman, CC0) enderezada con las esquinas de las torres
(21,3 x 28,2 m). Precision aproximada: +-0,3 m. Chapiteles: «Cáceres - Towers of San Francisco Javier.jpg»
(Benjamin Smith, CC BY-SA 4.0). Escalinata, balaustrada, bancos: fotos de referencias/fuentes.md. No se copian pixeles.
TERRAZA, ESCALERAS, MUROS Y PLAZA: planta y cotas leidas de los DXF «relieve» y «trama urbana» 3D del vuelo 2012 del
SIG del Ayuntamiento de Caceres (no de las mallas OBJ). Antes de publicar, comprobar sus condiciones de reutilizacion.
De trabajos anteriores se conservan solo: la posicion y el giro en Z01, el ancho y alto de la fachada, las alturas de
la nave, las texturas (make_textures.py) y la estatuilla (sj13_estatua.py). Sin interior.

La iglesia se exporta en su propio sistema (fachada en y=0 mirando a -Y; terraza z=0; +X al oeste).

Uso (desde la raiz de Qazrix):
    "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --factory-startup -P Tools/Art/san_jorge/make_san_jorge.py
"""
import json
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sj13_estatua  # noqa: E402

QAZRIX = Path(__file__).resolve().parents[3]
ARTE = QAZRIX / "Assets" / "_Qazrix" / "Art" / "Environment" / "SanJorge"
ZONA = QAZRIX / "Assets" / "_Qazrix" / "Data" / "Zones" / "Z01"
TEX = ARTE / "Textures"

# --- situacion en Z01 -----------------------------------------------------------------------------------
ORIGEN_E, ORIGEN_N = 726094.0, 4372732.0     # origen local de Z01
E_FACHADA, N_FACHADA, COTA_TERRAZA = 726198.05, 4372640.76, 450.8
ROT = math.radians(150.0)
MDT = np.fromfile(QAZRIX / "Research" / "Derived" / "Z01" / "z01_mdt_513.bin", "<f4").reshape(513, 513).astype(float)


def mdt(x, y):
    """Cota del terreno de Z01 (0 = terraza) en un punto del modelo; misma interpolacion que el Terrain."""
    c, s = math.cos(ROT), math.sin(ROT)
    e, n = E_FACHADA + c * x - s * y, N_FACHADA + s * x + c * y
    f, k = (512.0 - (n - 4372732.0)) / 2.0, ((e - 726094.0) + 512.0) / 2.0
    i, j = int(f), int(k)
    u, v = k - j, f - i
    z = ((MDT[i, j] * (1 - u) + MDT[i, j + 1] * u) * (1 - v) + (MDT[i + 1, j] * (1 - u) + MDT[i + 1, j + 1] * u) * v)
    return float(z) - COTA_TERRAZA


PLAZA = -7.2                   # suelo de la plaza al pie de la escalinata (DXF)

bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene


# --- materiales (los nombres los espera SanJorgeBuilder) ------------------------------------------------
def liso(nombre, rgb, rug=0.9, metal=0.0):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    return m


def con_textura(nombre, archivo, metros, tinte=(1, 1, 1), rug=0.9):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rug
    uv = nt.nodes.new("ShaderNodeUVMap")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEX / archivo))
    mult = nt.nodes.new("ShaderNodeVectorMath")
    mult.operation = "MULTIPLY"
    mult.inputs[1].default_value = tinte
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], mult.inputs[0])
    nt.links.new(mult.outputs["Vector"], b.inputs["Base Color"])
    m["metros"] = metros
    return m


M = {
    "cal": None,                                          # sin cal: piedra al desnudo (peticion de Jorge, 2026-12-15); se enlaza abajo
    "piedra": con_textura("SJ_silleria", "silleria_color.png", 3.0, (1.35, 1.2, 0.95)),
    "mamp": con_textura("SJ_mamposteria", "mamposteria_color.png", 6.0, (1.7, 1.45, 1.15)),
    "liso": con_textura("SJ_granito_liso", "granito_liso_color.png", 1.6, (1.45, 1.3, 1.02)),
    "cipres": liso("SJ_cipres", (0.012, 0.025, 0.008), 1.0),
    "hoja": liso("SJ_cipres_claro", (0.028, 0.055, 0.015), 1.0),
    "teja": con_textura("SJ_teja", "teja_color.png", 2.0),
    "madera": con_textura("SJ_puerta", "madera_color.png", 2.0),
    "suelo": con_textura("SJ_granito_plaza", "granito_plaza_color.png", 3.0, (1.1, 1.05, 0.95)),
    "musgo": liso("SJ_chapitel", (0.16, 0.13, 0.04), 0.95),
    "vidrio": liso("SJ_vidrio_oscuro", (0.02, 0.025, 0.03), 0.15),
    "hierro": liso("SJ_hierro", (0.02, 0.02, 0.02), 0.5, 0.8),
    "bronce": liso("SJ_bronce", (0.07, 0.075, 0.06), 0.5, 0.45),
    "patina": sj13_estatua.material_patina(),
}
M["cal"] = con_textura("SJ_mamposteria_iglesia", "mamposteria_color.png", 6.0, (2.15, 1.85, 1.45))   # mamposteria vista, mas clara que la de los muros


# --- piezas: un bmesh por (grupo, material) -------------------------------------------------------------
CAPAS = {}


TALLA = {"portada", "balaustrada", "santo", "cruz_pinon"}   # piezas labradas: granito sin juntas de sillar


def capa(grupo, mat):
    if mat == "piedra" and grupo in TALLA:
        mat = "liso"
    if (grupo, mat) not in CAPAS:
        CAPAS[(grupo, mat)] = bmesh.new()
    return CAPAS[(grupo, mat)]


def caja(g, mat, x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    bmesh.ops.create_cube(capa(g, mat), size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def cono(g, mat, x, y, z0, z1, r0, r1, lados=16, giro=0.0):
    nuevos = bmesh.ops.create_cone(capa(g, mat), cap_ends=True, cap_tris=False, segments=lados, radius1=r0, radius2=r1,
                                   depth=z1 - z0, matrix=Matrix.Translation((x, y, (z0 + z1) / 2))
                                   @ Matrix.Rotation(giro, 4, "Z"))["verts"]
    if lados >= 12:
        for f in {f for v in nuevos for f in v.link_faces}:
            f.smooth = len(f.verts) == 4


def bola(g, mat, x, y, z, r, detalle=2):
    nuevos = bmesh.ops.create_icosphere(capa(g, mat), subdivisions=detalle + 1 if detalle >= 2 else detalle, radius=r,
                                        matrix=Matrix.Translation((x, y, z)))["verts"]
    if detalle >= 2:
        for f in {f for v in nuevos for f in v.link_faces}:
            f.smooth = True


def prisma(g, mat, perfil, p0, p1, eje="y"):
    """Extruye un poligono (u, z) entre p0 y p1 a lo largo de Y (u = x) o de X (u = y)."""
    b = capa(g, mat)

    def P(u, z, p):
        return (u, p, z) if eje == "y" else (p, u, z)

    a = [b.verts.new(P(u, z, p0)) for u, z in perfil]
    c = [b.verts.new(P(u, z, p1)) for u, z in perfil]
    caras = [b.faces.new(a), b.faces.new(c[::-1])]
    for i in range(len(perfil)):
        j = (i + 1) % len(perfil)
        caras.append(b.faces.new((a[i], c[i], c[j], a[j])))
    bmesh.ops.recalc_face_normals(b, faces=caras)


def barra(g, mat, a, c, r, lados=5):
    a, c = Vector(a), Vector(c)
    d = c - a
    bmesh.ops.create_cone(capa(g, mat), cap_ends=True, segments=lados, radius1=r, radius2=r, depth=d.length,
                          matrix=Matrix.Translation((a + c) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())


def perfil_arco(cx, ancho, z0, arranque, n=20):
    r = ancho / 2
    return [(cx - r, z0)] + [(cx - r * math.cos(math.pi * k / n), arranque + r * math.sin(math.pi * k / n))
                             for k in range(n + 1)] + [(cx + r, z0)]


def rosca(g, mat, cx, arranque, r0, r1, y0, y1, dovelas=13):
    """Arco de dovelas (con junta) entre los radios r0 y r1."""
    for k in range(dovelas):
        t0, t1 = math.pi * k / dovelas + 0.006, math.pi * (k + 1) / dovelas - 0.006
        tm = (t0 + t1) / 2
        prisma(g, mat, [(cx - r * math.cos(t), arranque + r * math.sin(t))
                        for r, t in ((r0, t0), (r0, tm), (r0, t1), (r1, t1), (r1, tm), (r1, t0))], y0, y1)


def columna(g, x, y, z0, z1, r):
    """Basa, fuste con entasis y capitel de hojas."""
    caja(g, "piedra", x - r * 1.5, x + r * 1.5, y - r * 1.5, y + r * 1.5, z0, z0 + r * 0.5)
    cono(g, "piedra", x, y, z0 + r * 0.5, z0 + r * 0.9, r * 1.4, r * 1.15)
    fuste = z1 - z0 - r * 3.0
    za = z0 + r * 0.9
    cono(g, "piedra", x, y, za, za + fuste / 3, r, r * 1.02)
    cono(g, "piedra", x, y, za + fuste / 3, za + fuste, r * 1.02, r * 0.85)
    zc = za + fuste
    cono(g, "piedra", x, y, zc, zc + r * 0.25, r * 1.05, r * 1.05)
    cono(g, "piedra", x, y, zc + r * 0.25, z1 - r * 0.35, r * 0.9, r * 1.35, 12)
    for k in range(8):                                                           # hojas del capitel
        t = math.tau * k / 8
        bola(g, "piedra", x + math.cos(t) * r, y + math.sin(t) * r, zc + r * 0.65, r * 0.28, 1)
    caja(g, "piedra", x - r * 1.5, x + r * 1.5, y - r * 1.5, y + r * 1.5, z1 - r * 0.35, z1)


def cruz(g, x, y, z, alto, brazo, grueso, mat):
    caja(g, mat, x - grueso, x + grueso, y - grueso, y + grueso, z, z + alto)
    caja(g, mat, x - brazo, x + brazo, y - grueso, y + grueso, z + alto * 0.62, z + alto * 0.62 + grueso * 2)
    for px, pz in ((x - brazo, z + alto * 0.62 + grueso), (x + brazo, z + alto * 0.62 + grueso), (x, z + alto)):
        bola(g, mat, px, y, pz, grueso * 1.6, 1)


def vano_pequeno(g, x, z):
    """Ventanilla de torre con marco de granito en la cara y = 0."""
    caja("vidrio", "vidrio", x - 0.18, x + 0.18, -0.02, 0.1, z - 0.35, z + 0.35)
    for s in (-1, 1):
        caja(g, "piedra", x + s * 0.18, x + s * 0.45, -0.09, 0.1, z - 0.55, z + 0.55)
    caja(g, "piedra", x - 0.18, x + 0.18, -0.09, 0.1, z + 0.35, z + 0.55)
    caja(g, "piedra", x - 0.18, x + 0.18, -0.09, 0.1, z - 0.55, z - 0.35)


def objeto(nombre, bm, mat):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M[mat])
    o = bpy.data.objects.new(nombre, me)
    escena.collection.objects.link(o)
    return o


def hueco(obj, perfil, p0, p1, eje="y"):
    """Resta de obj un prisma de ese perfil."""
    prisma("_corte", "cal", perfil, p0, p1, eje)
    corte = objeto("corte", CAPAS.pop(("_corte", "cal")), "cal")
    mod = obj.modifiers.new("hueco", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", corte
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    me = corte.data
    bpy.data.objects.remove(corte)
    bpy.data.meshes.remove(me)


def bloque(nombre, mat, x0, x1, y0, y1, z0, z1):
    caja("_bloque", mat, x0, x1, y0, y1, z0, z1)
    return objeto(nombre, CAPAS.pop(("_bloque", mat)), mat)


# =========================================================================================================
# TORRES
# =========================================================================================================
T_DENTRO, T_FUERA, T_PROF = 4.85, 10.85, 6.0
Z_CAMPANAS, Z_TORRE = 23.5, 28.2
ANCHO_VANO, Z_ANTEPECHO, Z_ARRANQUE = 1.15, 24.7, 26.55

for s, lado in ((-1, "E"), (1, "O")):
    x0, x1 = sorted((s * T_DENTRO, s * T_FUERA))
    cx, cy = (x0 + x1) / 2, T_PROF / 2
    cuerpo = bloque(f"SJ_torre_{lado}", "cal", x0, x1, 0.0, T_PROF, -9.0, Z_TORRE)
    hueco(cuerpo, [(x0 + 0.8, Z_CAMPANAS + 0.4), (x1 - 0.8, Z_CAMPANAS + 0.4), (x1 - 0.8, Z_TORRE - 0.5),
                   (x0 + 0.8, Z_TORRE - 0.5)], 0.8, T_PROF - 0.8)
    hueco(cuerpo, perfil_arco(cx, ANCHO_VANO, Z_ANTEPECHO, Z_ARRANQUE), -0.2, T_PROF + 0.2)
    # En las caras laterales el campanario tiene dos arcos gemelos (foto de la cubierta, Juntaex 2025); en la fachada, uno.
    for dy in (-1.25, 1.25):
        hueco(cuerpo, perfil_arco(cy + dy, ANCHO_VANO * 0.72, Z_ANTEPECHO, Z_ARRANQUE - 0.1), x0 - 0.2, x1 + 0.2, "x")

    g = f"torre_{lado}"
    cono("campana", "bronce", cx, cy, 25.0, 25.9, 0.5, 0.22, 20)
    bola("campana", "bronce", cx, cy, 25.9, 0.23)
    caja("campana", "madera", cx - 0.65, cx + 0.65, cy - 0.12, cy + 0.12, 26.05, 26.3)
    # cornisas: la de arranque del campanario y la del remate
    for z, vuelo, grueso in ((Z_CAMPANAS - 0.25, 0.18, 0.25), (Z_TORRE - 0.35, 0.22, 0.18), (Z_TORRE - 0.17, 0.35, 0.17)):
        caja(g, "piedra", x0 - vuelo, x1 + vuelo, -vuelo, T_PROF + vuelo, z, z + grueso)
    # pilastras encaladas y antepechos del campanario
    xf = s * T_FUERA
    for dx in (-1.1, 1.1):
        caja(g, "cal", cx + dx - 0.16, cx + dx + 0.16, -0.1, 0.02, Z_CAMPANAS, Z_TORRE - 0.35)
    caja(g, "cal", xf - s * 0.02, xf + s * 0.1, cy - 0.3, cy + 0.3, Z_CAMPANAS, Z_TORRE - 0.35)   # pilar entre los arcos gemelos
    caja(g, "piedra", cx - 0.75, cx + 0.75, -0.14, 0.1, Z_ANTEPECHO - 0.2, Z_ANTEPECHO)
    for x in (x0, x1):
        for dy in (-1.25, 1.25):
            caja(g, "piedra", x - 0.14, x + 0.14, cy + dy - 0.55, cy + dy + 0.55, Z_ANTEPECHO - 0.2, Z_ANTEPECHO)
    for k in range(-2, 3):                                           # rejilla del vano
        barra("rejas_torres", "hierro", (cx + k * 0.22, 0.12, Z_ANTEPECHO), (cx + k * 0.22, 0.12, Z_ARRANQUE + 0.45), 0.015)
    # esquinales de granito: sillares alternos largo/corto en las cuatro aristas
    paso = 0.55
    for xe, hx in ((x0, 1), (x1, -1)):
        for ye, hy in ((0.0, 1), (T_PROF, -1)):
            for k in range(int((Z_TORRE - 0.4) / paso)):
                z = k * paso
                lx, ly = (1.1, 0.65) if k % 2 == 0 else (0.65, 1.1)
                if z < 3.8 and xe == xf:
                    lx += 0.8                                        # zocalo de silleria de la esquina exterior
                caja(g, "piedra", xe - hx * 0.07, xe + hx * lx, ye - hy * 0.07, ye + hy * 0.1, z + 0.02, z + paso - 0.02)
                caja(g, "piedra", xe - hx * 0.07, xe + hx * 0.1, ye - hy * 0.07, ye + hy * ly, z + 0.02, z + paso - 0.02)
    for z in (13.5, 17.2, 20.8):                                     # tres ventanillas, hacia la esquina exterior
        vano_pequeno(g, s * 9.15, z)
    # chapitel: piramide enfoscada con musgo, bola, cruz de hierro y bastidores de las cigüeñas
    punta = Z_TORRE + 4.2
    cono(f"chapitel_{lado}", "musgo", cx, cy, Z_TORRE, punta, (T_FUERA - T_DENTRO - 0.5) / math.sqrt(2), 0.12, 4,
         math.pi / 4)
    bola(g, "piedra", cx, cy, punta + 0.12, 0.2)
    cruz("cruces_torres", cx, cy, punta + 0.25, 1.5, 0.38, 0.035, "hierro")
    for xe in (x0, x1):
        esquinas = [(xe - 0.45, -0.25), (xe + 0.45, -0.25), (xe + 0.45, 0.65), (xe - 0.45, 0.65)]
        for (ax, ay), (bx, by) in zip(esquinas, esquinas[1:] + esquinas[:1]):
            barra("rejas_torres", "hierro", (ax, ay, Z_TORRE + 0.75), (bx, by, Z_TORRE + 0.75), 0.02)
            barra("rejas_torres", "hierro", (ax, ay, Z_TORRE), (ax, ay, Z_TORRE + 0.75), 0.02)

# =========================================================================================================
# CUERPO CENTRAL Y PORTADA
# =========================================================================================================
YM = 0.25                       # paño central, algo retranqueado respecto a las torres
Z_CORNISA, Z_PINON = 20.5, 23.6
muro = bloque("SJ_fachada_central", "piedra", -T_DENTRO, T_DENTRO, YM, 2.2, -9.0, Z_CORNISA)
hueco(muro, perfil_arco(0.0, 3.2, -0.1, 4.7), YM - 0.2, YM + 0.9)
hueco(muro, [(-0.6, 16.55), (0.6, 16.55), (0.6, 18.75), (-0.6, 18.75)], YM - 0.2, YM + 0.4)


def circulo(cz, r, n=24):
    return [(r * math.cos(math.tau * k / n), cz + r * math.sin(math.tau * k / n)) for k in range(n)]


prisma("_pinon", "piedra", [(-4.85, Z_CORNISA), (4.85, Z_CORNISA), (0.0, Z_PINON)], YM, 1.2)
pinon = objeto("SJ_pinon", CAPAS.pop(("_pinon", "piedra")), "piedra")
hueco(pinon, circulo(21.75, 0.45), YM - 0.2, 1.4)

g = "portada"
for k in range(24):                                                              # moldura del ojo de buey
    t0, t1 = math.tau * k / 24, math.tau * (k + 1) / 24
    prisma(g, "piedra", [(r * math.cos(t), 21.75 + r * math.sin(t)) for r, t in
                         ((0.45, t0), (0.45, t1), (0.68, t1), (0.68, t0))], YM - 0.12, YM + 0.05)
prisma("vidrio", "vidrio", circulo(21.75, 0.46), 0.9, 0.95)
# cornisa del frontispicio y molduras inclinadas del piñon
for z, vuelo, grueso in ((Z_CORNISA - 0.2, 0.15, 0.2), (Z_CORNISA, 0.3, 0.18)):
    caja(g, "piedra", -4.95, 4.95, YM - vuelo, YM + 0.1, z, z + grueso)
for s in (-1, 1):
    prisma(g, "piedra", [(s * 5.0, Z_CORNISA + 0.18), (0.0, Z_PINON + 0.12), (0.0, Z_PINON + 0.45),
                         (s * 5.0, Z_CORNISA + 0.5)], YM - 0.32, 1.35)
caja(g, "piedra", -0.35, 0.35, YM - 0.15, YM + 0.55, Z_PINON + 0.2, Z_PINON + 1.0)
caja(g, "piedra", -0.45, 0.45, YM - 0.25, YM + 0.65, Z_PINON + 1.0, Z_PINON + 1.15)
cruz("cruz_pinon", 0.0, YM + 0.2, Z_PINON + 1.15, 2.0, 0.75, 0.09, "piedra")

# puerta: dos hojas con cuarterones, jambas, impostas y arco de dovelas
prisma("puerta", "madera", perfil_arco(0.0, 3.2, 0.0, 4.7), YM + 0.55, YM + 0.65)
caja("puerta", "madera", -0.04, 0.04, YM + 0.5, YM + 0.56, 0.0, 6.2)
for s in (-1, 1):
    for k in range(8):
        for dx in (0.42, 1.15):
            z = 0.35 + k * 0.62
            if z < (4.4 if dx > 1.0 else 5.3):
                caja("puerta", "madera", s * dx - 0.27, s * dx + 0.27, YM + 0.51, YM + 0.56, z, z + 0.45)
    caja(g, "piedra", s * 1.6, s * 2.15, YM - 0.22, YM + 0.6, 0.0, 4.45)
    caja(g, "piedra", s * 1.52, s * 2.28, YM - 0.32, YM + 0.6, 4.45, 4.75)       # imposta
    for dx, z, r in ((1.9, 6.7, 0.28), (1.45, 7.0, 0.2), (2.05, 6.15, 0.16), (1.0, 7.15, 0.13)):   # enjutas talladas
        bola(g, "piedra", s * dx, YM, z, r, 1)
rosca(g, "piedra", 0.0, 4.7, 1.6, 2.0, YM - 0.22, YM + 0.2)
rosca(g, "piedra", 0.0, 4.7, 2.0, 2.2, YM - 0.3, YM + 0.2, 21)
prisma(g, "piedra", [(-0.2, 6.15), (0.2, 6.15), (0.32, 7.05), (-0.32, 7.05)], YM - 0.42, YM)           # clave

# primer cuerpo: pedestales, parejas de columnas y entablamento resaltado
for s in (-1, 1):
    caja(g, "piedra", s * 2.3, s * 4.2, YM - 1.0, YM + 0.1, 0.0, 0.3)
    caja(g, "piedra", s * 2.38, s * 4.12, YM - 0.9, YM + 0.1, 0.3, 1.95)
    caja(g, "piedra", s * 2.28, s * 4.22, YM - 1.02, YM + 0.1, 1.95, 2.25)
    for x in (2.75, 3.7):
        columna(g, s * x, YM - 0.6, 2.25, 7.75, 0.29)
        caja(g, "piedra", s * x - 0.2, s * x + 0.2, YM - 0.08, YM + 0.1, 2.25, 7.75)      # retropilastra
    caja(g, "piedra", s * 2.35, s * 4.15, YM - 0.95, YM + 0.1, 7.75, 8.15)                # arquitrabe
    caja(g, "piedra", s * 2.4, s * 4.1, YM - 0.88, YM + 0.1, 8.15, 8.95)                  # friso
    caja(g, "piedra", s * 2.2, s * 4.35, YM - 1.15, YM + 0.1, 8.95, 9.15)
    caja(g, "piedra", s * 2.1, s * 4.45, YM - 1.28, YM + 0.1, 9.15, 9.4)
caja(g, "piedra", -2.35, 2.35, YM - 0.28, YM + 0.1, 7.75, 8.15)
caja(g, "piedra", -2.35, 2.35, YM - 0.2, YM + 0.1, 8.15, 8.95)
caja(g, "piedra", -2.3, 2.3, YM - 0.45, YM + 0.1, 9.1, 9.4)
for k in range(-11, 12):                                                                  # dentellones
    caja(g, "piedra", k * 0.2 - 0.06, k * 0.2 + 0.06, YM - 0.38, YM, 8.93, 9.1)
caja(g, "piedra", -0.8, 0.8, YM - 0.27, YM, 8.2, 8.85)

# segundo cuerpo: bolas sobre pedestales, columnas, tableros tallados y frontones partidos
for s in (-1, 1):
    caja(g, "piedra", s * 3.27, s * 4.03, YM - 1.0, YM - 0.25, 9.4, 10.45)
    caja(g, "piedra", s * 3.2, s * 4.1, YM - 1.07, YM - 0.18, 10.45, 10.62)
    bola(g, "piedra", s * 3.65, YM - 0.62, 10.98, 0.38)
    caja(g, "piedra", s * 2.35, s * 3.15, YM - 0.78, YM + 0.1, 9.4, 10.5)
    columna(g, s * 2.75, YM - 0.45, 10.5, 15.1, 0.23)
    caja(g, "piedra", s * 2.58, s * 2.92, YM - 0.08, YM + 0.1, 10.5, 15.1)
    caja(g, "piedra", s * 2.3, s * 3.2, YM - 0.75, YM + 0.1, 15.1, 15.55)
    caja(g, "piedra", s * 2.1, s * 3.45, YM - 0.9, YM + 0.1, 15.75, 16.0)
    caja(g, "piedra", s * 1.3, s * 2.15, YM - 0.07, YM, 10.0, 14.9)
    for k in range(13):                                                                   # roleos del tablero
        bola(g, "piedra", s * (1.72 + 0.16 * math.sin(k * 1.9)), YM - 0.07, 10.35 + k * 0.35, 0.13, 1)
    prisma(g, "piedra", [(s * 3.5, 16.0), (s * 3.5, 16.18), (s * 2.7, 16.75), (s * 2.7, 16.0)], YM - 0.85, YM)
    prisma(g, "piedra", [(s * 2.7, 16.0), (s * 2.7, 16.45), (s * 1.15, 17.35), (s * 1.15, 17.0), (s * 2.0, 16.0)],
           YM - 0.5, YM)
    prisma(g, "piedra", [(s * 3.55, 16.18), (s * 3.6, 16.34), (s * 2.7, 16.98), (s * 2.7, 16.75)], YM - 0.95, YM)
caja(g, "piedra", -2.3, 2.3, YM - 0.35, YM + 0.1, 15.1, 15.55)
caja(g, "piedra", -2.3, 2.3, YM - 0.28, YM + 0.1, 15.55, 15.75)
caja(g, "piedra", -2.1, 2.1, YM - 0.5, YM + 0.1, 15.75, 16.0)
# hornacina avenerada con la imagen
for s in (-1, 1):
    caja(g, "piedra", s * 0.5, s * 0.95, YM - 0.25, YM, 9.4, 11.55)
rosca(g, "piedra", 0.0, 10.7, 0.48, 0.68, YM - 0.25, YM, 9)
caja(g, "piedra", -1.0, 1.0, YM - 0.36, YM, 11.55, 11.9)
caja(g, "piedra", -0.62, 0.62, YM - 0.5, YM, 9.4, 9.55)
for k in range(7):                                                               # venera
    t = math.pi * (k + 0.5) / 7
    barra(g, "piedra", (0.0, YM - 0.06, 10.65), (0.45 * math.cos(t), YM - 0.06, 10.65 + 0.45 * math.sin(t)), 0.05)
cono("santo", "piedra", 0.0, YM - 0.27, 9.55, 10.7, 0.3, 0.17, 12)
bola("santo", "piedra", 0.0, YM - 0.27, 10.85, 0.17)
caja("santo", "piedra", -0.24, 0.24, YM - 0.5, YM - 0.35, 10.1, 10.35)
# escudo con corona y lambrequines
prisma(g, "piedra", [(-0.62, 13.8), (0.62, 13.8), (0.62, 12.75), (0.35, 12.3), (0.0, 12.15), (-0.35, 12.3),
                     (-0.62, 12.75)], YM - 0.28, YM)
caja(g, "piedra", -0.04, 0.04, YM - 0.34, YM - 0.26, 12.3, 13.7)
caja(g, "piedra", -0.55, 0.55, YM - 0.34, YM - 0.26, 13.0, 13.08)
for s in (-1, 1):
    for dx, z, r in ((0.75, 13.7, 0.2), (0.85, 13.25, 0.17), (0.8, 12.8, 0.19), (0.65, 12.35, 0.15), (0.42, 12.1, 0.12)):
        bola(g, "piedra", s * dx, YM - 0.1, z, r, 1)
    caja("vidrio", "vidrio", s * 1.25 - 0.09, s * 1.25 + 0.09, YM - 0.09, YM, 13.6, 13.82)   # mechinales
caja(g, "piedra", -0.5, 0.5, YM - 0.3, YM, 14.05, 14.35)
for k in range(5):
    cono(g, "piedra", -0.4 + k * 0.2, YM - 0.15, 14.35, 14.75, 0.09, 0.02, 8)
    bola(g, "piedra", -0.4 + k * 0.2, YM - 0.15, 14.78, 0.06, 1)

# ventana del coro con marco y reja
caja("vidrio", "vidrio", -0.6, 0.6, YM + 0.3, YM + 0.38, 16.55, 18.75)
for s in (-1, 1):
    caja(g, "piedra", s * 0.6, s * 0.86, YM - 0.14, YM + 0.1, 16.35, 18.75)
caja(g, "piedra", -0.95, 0.95, YM - 0.2, YM + 0.1, 18.75, 19.05)
caja(g, "piedra", -0.95, 0.95, YM - 0.2, YM + 0.1, 16.2, 16.55)
for k in range(-2, 3):
    barra("rejas_fachada", "hierro", (k * 0.2, YM + 0.05, 16.55), (k * 0.2, YM + 0.05, 18.75), 0.016)
for k in range(1, 6):
    barra("rejas_fachada", "hierro", (-0.6, YM + 0.05, 16.55 + k * 0.37), (0.6, YM + 0.05, 16.55 + k * 0.37), 0.016)

# =========================================================================================================
# NAVE, CRUCERO Y LINTERNA
# =========================================================================================================
NAVE_L, NAVE_ALTO, CUMBRERA = 38.0, 18.7, 20.8
bloque("SJ_nave", "cal", -T_FUERA, T_FUERA, T_PROF, NAVE_L, -9.0, NAVE_ALTO)
caja("nave", "cal", -T_DENTRO, T_DENTRO, 2.2, T_PROF, -9.0, NAVE_ALTO)
prisma("nave_tejado", "teja", [(-T_FUERA - 0.35, NAVE_ALTO), (T_FUERA + 0.35, NAVE_ALTO), (0.0, CUMBRERA)],
       T_PROF + 0.02, NAVE_L + 0.35)
prisma("nave_tejado", "teja", [(-T_DENTRO, NAVE_ALTO), (T_DENTRO, NAVE_ALTO), (0.0, CUMBRERA)], 1.2, T_PROF + 0.02)
for s in (-1, 1):
    caja("nave", "piedra", s * T_FUERA - 0.2, s * T_FUERA + 0.2, T_PROF, NAVE_L, NAVE_ALTO - 0.35, NAVE_ALTO)
    for y in (11.0, 18.0, 25.0, 32.0):
        caja("vidrio", "vidrio", s * (T_FUERA + 0.02), s * (T_FUERA - 0.1), y - 0.4, y + 0.4, 13.0, 14.6)
        caja("nave", "piedra", s * T_FUERA - 0.12, s * T_FUERA + 0.12, y - 0.6, y + 0.6, 14.6, 14.85)
        caja("nave", "piedra", s * T_FUERA - 0.12, s * T_FUERA + 0.12, y - 0.6, y + 0.6, 12.75, 13.0)
YCR = 22.0
cono("crucero", "cal", 0.0, YCR, NAVE_ALTO, 24.2, 6.2, 6.2, 8, math.pi / 8)
cono("crucero", "teja", 0.0, YCR, 24.2, 25.9, 6.6, 1.9, 8, math.pi / 8)
cono("crucero", "cal", 0.0, YCR, 25.8, 27.4, 1.5, 1.5, 8, math.pi / 8)
cono("crucero", "teja", 0.0, YCR, 27.4, 28.6, 1.8, 0.1, 8, math.pi / 8)

# =========================================================================================================
# TERRAZA, ESCALINATAS Y CUESTA, segun los DXF del Ayuntamiento (vuelo 2012, capas Escalera y Muro)
# Coordenadas del modelo (m); cota 0 = 450,8 m. Plano leido el 2026-12-07; precision del dibujo, unos 0,1-0,2 m.
# =========================================================================================================
SUELO = -9.6                    # hasta donde bajan los cuerpos macizos
TERRAZA = -0.4
TECHOS_DXF = []                 # (x0, x1, y0, y1, cota) para rebajar el terreno


def losa(g, mat, planta, z0, tops):
    """Prisma de planta cualquiera; tops es la cota de arriba (una, o una por vertice)."""
    if isinstance(tops, (int, float)):
        tops = [tops] * len(planta)
    b = capa(g, mat)
    abajo = [b.verts.new((x, y, z0)) for x, y in planta]
    arriba = [b.verts.new((x, y, z)) for (x, y), z in zip(planta, tops)]
    caras = [b.faces.new(abajo[::-1]), b.faces.new(arriba)]
    for i in range(len(planta)):
        j = (i + 1) % len(planta)
        caras.append(b.faces.new((abajo[i], abajo[j], arriba[j], arriba[i])))
    bmesh.ops.recalc_face_normals(b, faces=caras)


def techo(planta, z):
    xs, ys = [p[0] for p in planta], [p[1] for p in planta]
    TECHOS_DXF.append((min(xs), max(xs), min(ys), max(ys), z))


def peldano(g, planta, z, base=SUELO):
    """Cuerpo de mamposteria y huella de granito."""
    losa(g, "mamp", planta, base, z - 0.08)
    losa(g, "piedra", planta, z - 0.08, z)
    techo(planta, z - 0.1)


def lerp2(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def tramo_recto(g, abajo, arriba, z0, z1, n):
    """n peldaños entre la arista de abajo y la de arriba (cada una, dos puntos)."""
    for k in range(n):
        a, b = k / n, (k + 1) / n
        planta = [lerp2(abajo[0], arriba[0], a), lerp2(abajo[0], arriba[0], b),
                  lerp2(abajo[1], arriba[1], b), lerp2(abajo[1], arriba[1], a)]
        peldano(g, planta, z0 + (z1 - z0) * b)


def anillos(g, fuera, dentro, z0, z1, n, base):
    """Escalinata en U: n plantas cada vez menores, una sobre otra."""
    for k in range(n):
        planta = [lerp2(f, d, k / (n - 1)) for f, d in zip(fuera, dentro)]
        z = z0 + (z1 - z0) * (k + 1) / n
        losa(g, "suelo", planta, base, z - 0.06)
        losa(g, "piedra", planta, z - 0.06, z)
        techo(planta, z - 0.08)


def muro(g, puntos, grueso=0.3, base=SUELO, mat="mamp", albardilla=True):
    """Muro por una linea de puntos (x, y, cota de coronacion), con albardilla de granito."""
    for (xa, ya, za), (xb, yb, zb) in zip(puntos[:-1], puntos[1:]):
        d = Vector((xb - xa, yb - ya)).normalized()
        n = Vector((-d.y, d.x)) * (grueso / 2)
        planta = [(xa - n.x, ya - n.y), (xb - n.x, yb - n.y), (xb + n.x, yb + n.y), (xa + n.x, ya + n.y)]
        losa(g, mat, planta, base, [za - 0.14, zb - 0.14, zb - 0.14, za - 0.14])
        if albardilla:
            m = Vector((-d.y, d.x)) * (grueso / 2 + 0.06)
            ancha = [(xa - m.x, ya - m.y), (xb - m.x, yb - m.y), (xb + m.x, yb + m.y), (xa + m.x, ya + m.y)]
            b = capa(g, "piedra")
            va = [b.verts.new((x, y, z - 0.14)) for (x, y), z in zip(ancha, (za, zb, zb, za))]
            vb = [b.verts.new((x, y, z)) for (x, y), z in zip(ancha, (za, zb, zb, za))]
            caras = [b.faces.new(va[::-1]), b.faces.new(vb)]
            caras += [b.faces.new((va[i], va[(i + 1) % 4], vb[(i + 1) % 4], vb[i])) for i in range(4)]
            bmesh.ops.recalc_face_normals(b, faces=caras)


# --- 1. escalinata baja en U, de la plaza al primer rellano ----------------------------------------------
anillos("escalinata", [(-4.2, -14.9), (-4.0, -17.1), (6.6, -16.7), (6.5, -14.4)],
        [(-2.2, -14.8), (-2.2, -15.2), (4.6, -14.9), (4.6, -14.5)], PLAZA, -5.8, 7, SUELO)
peldano("rellanos", [(-2.0, -14.8), (4.2, -14.5), (4.1, -12.0), (-1.9, -12.3)], -5.8)
# --- 2. dos tramos hacia los lados (de -5,8 a -3,6) y rellanos de las esquinas ---------------------------
tramo_recto("tramos", [(-2.0, -14.5), (-1.9, -12.3)], [(-6.3, -14.8), (-6.3, -12.5)], -5.8, -3.6, 11)
tramo_recto("tramos", [(4.2, -14.4), (4.1, -12.0)], [(8.4, -14.2), (8.4, -11.8)], -5.8, -3.6, 11)
peldano("rellanos", [(-8.6, -15.0), (-6.3, -14.8), (-6.1, -10.1), (-8.8, -10.2)], -3.6)
peldano("rellanos", [(8.4, -14.2), (10.9, -14.1), (11.0, -9.3), (8.1, -9.5)], -3.6)
# --- 3. dos tramos de vuelta al centro (de -3,6 a -1,7) y rellano alto -----------------------------------
tramo_recto("tramos", [(-6.2, -10.1), (-6.1, -12.3)], [(-2.5, -9.9), (-2.4, -12.1)], -3.6, -1.7, 10)
tramo_recto("tramos", [(8.1, -9.5), (8.1, -11.6)], [(4.5, -9.7), (4.6, -11.7)], -3.6, -1.7, 10)
peldano("rellanos", [(-2.5, -12.1), (4.6, -11.9), (4.5, -9.7), (-2.5, -9.9)], -1.7)
# --- 4. ultimo tramo central a la terraza ----------------------------------------------------------------
tramo_recto("tramos", [(-2.2, -9.9), (4.1, -9.7)], [(-2.3, -7.4), (4.0, -7.2)], -1.7, TERRAZA, 7)

# --- terraza, escalones de la puerta, escalera lateral izquierda y escalerilla derecha -------------------
for planta in ([(-9.6, -9.75), (-2.4, -9.75), (-2.4, 0.6), (-9.6, 0.6)],
               [(-2.4, -7.4), (4.15, -7.4), (4.15, 0.6), (-2.4, 0.6)],
               [(4.15, -9.35), (8.4, -9.2), (8.4, 0.6), (4.15, 0.6)],
               [(8.4, -9.2), (10.7, -9.1), (10.4, -1.2), (8.4, -1.2)]):
    losa("terraza", "suelo", planta, SUELO, TERRAZA)
    techo(planta, TERRAZA - 0.05)
anillos("umbral", [(-4.7, -0.2), (-4.4, -4.3), (5.7, -3.8), (5.5, 0.4)],
        [(-2.4, -0.2), (-2.4, -1.6), (3.0, -1.4), (3.0, 0.4)], TERRAZA, 0.0, 3, TERRAZA - 0.2)
tramo_recto("escalera_colegio", [(-4.9, -8.6), (-5.0, -0.3)], [(-8.8, -8.6), (-8.8, -0.3)], TERRAZA, 1.4, 9)
peldano("escalera_colegio", [(-9.7, -8.6), (-8.8, -8.6), (-8.8, -0.3), (-9.7, -0.3)], 1.4)
tramo_recto("escalerilla", [(10.6, 0.4), (10.6, -1.1)], [(8.4, 0.4), (8.4, -1.1)], -1.5, TERRAZA, 6)

# --- 5. escaleras del borde derecho (Cuesta de la Compañia): cada linea del plano, (x dentro, y, x fuera, y, cota)
CUESTA = [(8.4, -23.2, 11.8, -23.3, -7.3), (8.4, -22.9, 11.8, -23.0, -7.05), (8.8, -22.4, 11.8, -22.4, -6.8),
          (9.0, -21.8, 11.8, -21.9, -6.5), (9.0, -21.3, 11.9, -21.3, -6.25), (9.0, -20.9, 12.0, -20.9, -6.0),
          (9.7, -18.9, 12.6, -19.3, -5.75), (10.5, -16.7, 13.3, -17.0, -5.3), (11.3, -14.1, 14.1, -14.4, -4.9),
          (11.2, -11.5, 14.9, -11.9, -4.4), (11.15, -9.0, 15.8, -8.9, -3.95), (11.15, -8.7, 15.9, -8.5, -3.7),
          (11.15, -8.2, 16.1, -8.0, -3.4), (11.15, -7.7, 16.3, -7.5, -3.15), (11.15, -7.2, 16.4, -7.0, -2.9),
          (11.1, -6.7, 16.6, -6.5, -2.6), (11.1, -6.2, 16.8, -6.0, -2.35), (11.05, -5.7, 16.9, -5.5, -2.1),
          (10.9, -2.3, 18.0, -2.0, -1.9), (10.75, 0.5, 17.1, 1.3, -1.5), (10.6, 3.0, 16.5, 3.8, -1.05),
          (10.5, 5.4, 15.9, 6.2, -0.65), (10.4, 7.9, 15.4, 8.5, -0.25), (10.2, 11.5, 14.8, 11.0, 0.25),
          (10.2, 13.0, 14.3, 13.5, 0.7), (10.2, 15.0, 14.2, 15.3, 0.7)]
for (ax, ay, bx, by, za), (cx, cy, dx, dy, zb) in zip(CUESTA[:-1], CUESTA[1:]):
    planta = [(ax, ay), (bx, by), (dx, dy), (cx, cy)]
    if cy - ay > 1.0:            # huellas largas: en pendiente, como el empedrado
        losa("cuesta", "suelo", planta, SUELO, [za, za, zb, zb])
        losa("cuesta_bordes", "piedra", [(ax, ay), (bx, by), lerp2((bx, by), (dx, dy), 0.12), lerp2((ax, ay), (cx, cy), 0.12)],
             za - 0.1, za + 0.02)
        techo(planta, za - 0.1)
    else:
        peldano("cuesta", planta, zb)
muro("pretil_cuesta", [(8.6, -22.4, -5.9), (10.0, -17.5, -4.55), (10.95, -14.3, -3.6)], 0.55)

# --- muros de contencion ---------------------------------------------------------------------------------
muro("frente_bajo", [(-8.6, -15.05, -3.6), (-6.3, -14.9, -3.6), (-2.0, -14.75, -5.8)])
muro("frente_bajo", [(4.2, -14.5, -5.8), (8.4, -14.3, -3.6), (11.1, -14.2, -3.6)])
muro("costado_izq", [(-8.7, -15.0, -3.6), (-8.9, -10.2, -3.6)])
for pts in ([(-6.2, -12.4, -3.6), (-2.45, -12.2, -1.7)], [(4.55, -12.0, -1.7), (8.35, -11.8, -3.6)]):
    muro("muro_tramos", pts)
muro_n = bloque("SJ_muro_hornacina", "mamp", -2.45, 4.55, -12.25, -11.9, SUELO, -1.84)
caja("muro_tramos", "piedra", -2.5, 4.6, -12.32, -11.86, -1.84, -1.7)
NX, NY, NZ = 1.1, -12.25, -5.8
hueco(muro_n, [(NX - 0.62, NZ + 0.5), (NX + 0.62, NZ + 0.5), (NX + 0.62, NZ + 2.3), (NX - 0.62, NZ + 2.3)], NY - 0.3, NY + 0.3)
muro("muro_terraza", [(-9.6, -9.85, TERRAZA), (-2.4, -9.75, TERRAZA), (-2.45, -7.5, TERRAZA)])
muro("muro_terraza", [(4.15, -7.35, TERRAZA), (4.3, -9.4, TERRAZA), (10.85, -9.15, TERRAZA)])
muro("costado_terraza", [(10.85, -9.15, TERRAZA), (10.55, -1.25, TERRAZA), (8.45, -1.3, TERRAZA)])
muro("costado_terraza", [(11.1, -14.2, -3.6), (10.95, -9.2, -3.6)])


def pilar(x, y, z):
    """Pilar de granito con capitel y bola."""
    caja("balaustrada", "piedra", x - 0.17, x + 0.17, y - 0.17, y + 0.17, z - 0.2, z + 1.2)
    caja("balaustrada", "piedra", x - 0.22, x + 0.22, y - 0.22, y + 0.22, z + 1.2, z + 1.31)
    cono("balaustrada", "piedra", x, y, z + 1.31, z + 1.45, 0.17, 0.08, 12)
    bola("balaustrada", "piedra", x, y, z + 1.6, 0.18)


def tramo(a, c):
    """Reja entre dos pilares: dos pletinas y barrotes verticales; sigue la pendiente."""
    a, c = Vector(a), Vector(c)
    for alto in (0.18, 1.05):
        barra("reja", "hierro", a + Vector((0, 0, alto)), c + Vector((0, 0, alto)), 0.028, 4)
    n = max(2, int((c - a).to_2d().length / 0.15))
    for k in range(1, n):
        p = a.lerp(c, k / n)
        barra("reja", "hierro", p + Vector((0, 0, 0.05)), p + Vector((0, 0, 1.12)), 0.013, 4)


def balaustrada(puntos):
    for p in puntos:
        pilar(*p)
    for a, c in zip(puntos[:-1], puntos[1:]):
        tramo(a, c)


balaustrada([(-9.45, -9.85, TERRAZA), (-7.1, -9.82, TERRAZA), (-4.8, -9.79, TERRAZA), (-2.5, -9.75, TERRAZA),
             (-2.53, -7.55, TERRAZA)])
balaustrada([(4.22, -7.4, TERRAZA), (4.35, -9.4, TERRAZA), (6.5, -9.32, TERRAZA), (8.7, -9.23, TERRAZA),
             (10.82, -9.15, TERRAZA), (10.68, -5.2, TERRAZA), (10.55, -1.3, TERRAZA)])
balaustrada([(-2.45, -12.1, -1.7), (-0.15, -12.1, -1.7), (2.15, -12.1, -1.7), (4.55, -12.0, -1.7)])
balaustrada([(-6.15, -12.4, -3.6), (-2.45, -12.1, -1.7)])
balaustrada([(4.55, -12.0, -1.7), (8.35, -11.8, -3.6)])
balaustrada([(-8.6, -15.05, -3.6), (-6.3, -14.9, -3.6), (-2.05, -14.75, -5.8)])
balaustrada([(4.25, -14.5, -5.8), (8.4, -14.3, -3.6), (11.05, -14.2, -3.6), (10.98, -11.7, -3.6), (10.9, -9.35, -3.6)])

# --- hornacina de San Jorge: marco de grandes sillares, fondo, repisa, cornisa, faroles y la estatuilla --
for s in (-1, 1):
    for k in range(5):
        largo = 1.1 if k % 2 == 0 else 0.8
        caja("hornacina", "piedra", NX + s * 0.62, NX + s * (0.62 + largo), NY - 0.2, NY + 0.1, NZ + 0.02 + k * 0.54,
             NZ + 0.53 + k * 0.54)
caja("hornacina", "piedra", NX - 1.8, NX + 1.8, NY - 0.26, NY + 0.1, NZ + 2.72, NZ + 3.05)
caja("hornacina", "piedra", NX - 0.62, NX + 0.62, NY - 0.2, NY + 0.1, NZ + 2.3, NZ + 2.72)
caja("hornacina", "piedra", NX - 0.62, NX + 0.62, NY - 0.2, NY + 0.1, NZ + 0.02, NZ + 0.5)
caja("hornacina", "piedra", NX - 0.7, NX + 0.7, NY - 0.34, NY + 0.3, NZ + 0.48, NZ + 0.6)
caja("hornacina_fondo", "suelo", NX - 0.62, NX + 0.62, NY + 0.3, NY + 0.34, NZ + 0.5, NZ + 2.3)
for s in (-1, 1):                                                                # faroles
    x, z = NX + s * 2.3, NZ + 2.2
    barra("faroles", "hierro", (x, NY + 0.05, z + 0.55), (x, NY - 0.3, z + 0.55), 0.025)
    cono("faroles", "hierro", x, NY - 0.3, z + 0.32, z + 0.52, 0.2, 0.05, 6)
    cono("vidrio", "vidrio", x, NY - 0.3, z - 0.1, z + 0.32, 0.11, 0.17, 6)
    cono("faroles", "hierro", x, NY - 0.3, z - 0.2, z - 0.1, 0.04, 0.12, 6)
sj13_estatua.construir(escena, Vector((NX, NY + 0.1, NZ + 0.6)), M["patina"], M["hierro"])


# =========================================================================================================
# PLAZA: poyos del lado izquierdo, pretil con barandilla al fondo, escalerilla a la calle y cipres
# =========================================================================================================
def borde_izq(y):                       # fachada del edificio de la izquierda (no se construye)
    return -8.4 + 2.0 * (-15.1 - y) / 23.5


for (y_ini, fuera, z) in ((-19.5, (-7.1, -5.8), -7.2), (-22.8, (-6.6, -5.5), -7.4), (-28.0, (-5.8, -5.2), -7.6),
                          (-32.3, (-5.2, -4.65), -7.8)):
    losa("poyos", "suelo", [(borde_izq(y_ini), y_ini), (borde_izq(-38.4), -38.4), (fuera[1], -38.2), (fuera[0], y_ini)],
         SUELO, z)
PRETIL = [(-6.4, -38.6), (-2.4, -38.4), (1.5, -38.25), (5.3, -38.1), (9.4, -37.8)]
muro("pretil_fondo", [(x, y, -7.75) for x, y in PRETIL], 0.45, base=-11.0)
balaustrada([(x, y, -7.75) for x, y in PRETIL])
CALLE = [(-34.9, -7.9), (-35.25, -8.1), (-35.6, -8.3), (-35.95, -8.45), (-36.3, -8.6), (-37.8, -8.8)]
for (ya, za), (yb, zb) in zip(CALLE[:-1], CALLE[1:]):
    losa("bajada", "piedra", [(9.4, ya), (13.0, ya + 0.75), (13.1, yb + 0.75), (9.4, yb)], -11.0, zb)
z = PLAZA
cono("cipres", "madera", 9.3, -15.7, z - 0.3, z + 1.0, 0.14, 0.12, 8)


def radio_cipres(h):
    """Huso: ancho maximo a un tercio de la altura y punta fina."""
    return 0.62 * math.sin(math.pi * min(1.0, 0.16 + 0.84 * h)) ** 0.8 * (1.0 - 0.25 * h) + 0.03


CX, CY, ALTO_COPA, Z_COPA = 9.3, -15.7, 4.6, z + 0.55
azar = np.random.default_rng(7)
copa = capa("copa", "cipres")
aros = []
for k in range(29):
    h = k / 28
    aros.append([copa.verts.new((CX + math.cos(t) * r, CY + math.sin(t) * r, Z_COPA + h * ALTO_COPA))
                 for t, r in ((math.tau * i / 20, radio_cipres(h) * 0.86 * azar.uniform(0.88, 1.1)) for i in range(20))])
for a, b in zip(aros[:-1], aros[1:]):
    for i in range(20):
        copa.faces.new((a[i], a[(i + 1) % 20], b[(i + 1) % 20], b[i])).smooth = True
copa.faces.new(aros[0][::-1])
copa.faces.new(aros[-1])
for k in range(2000):                                                   # ramillas que rompen la silueta
    h = azar.uniform(0.0, 0.99)
    t = azar.uniform(0.0, math.tau)
    r = radio_cipres(h) * azar.uniform(0.8, 0.98)
    base = Vector((CX + math.cos(t) * r, CY + math.sin(t) * r, Z_COPA + h * ALTO_COPA))
    punta = base + Vector((math.cos(t) * 0.09, math.sin(t) * 0.09, azar.uniform(0.16, 0.34)))
    d = punta - base
    bmesh.ops.create_cone(capa("hojas", "hoja" if k % 3 else "cipres"), cap_ends=False, segments=3,
                          radius1=azar.uniform(0.045, 0.08), radius2=0.0, depth=d.length,
                          matrix=Matrix.Translation((base + punta) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())

# --- salida de las piezas agrupadas --------------------------------------------------------------------
for (grupo, mat), malla in sorted(CAPAS.items()):
    bmesh.ops.recalc_face_normals(malla, faces=malla.faces)
    if grupo == "campana":
        nombre = "SJ_campanas" if mat == "bronce" else "SJ_yugos"
    elif grupo == "santo":
        nombre = "SJ_santo"
    elif mat == "vidrio":
        nombre = f"SJ_vidrio_{grupo}"
    else:
        nombre = f"SJ_{grupo}_{mat}"
    objeto(nombre, malla, mat)
CAPAS.clear()

# --- UV por proyeccion de caja (metros) ----------------------------------------------------------------
bpy.context.view_layer.update()
meshes = [o for o in escena.objects if o.type == "MESH"]
for o in meshes:
    me = o.data
    escala = me.materials[0].get("metros", 1.0) if me.materials else 1.0
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uv = me.uv_layers.new(name="UVMap")
    mw = o.matrix_world
    for p in me.polygons:
        n = mw.to_3x3() @ p.normal
        eje = max(range(3), key=lambda k: abs(n[k]))
        for li in p.loop_indices:
            c = mw @ me.vertices[me.loops[li].vertex_index].co
            u, v = ((c.y, c.z), (c.x, c.z), (c.x, c.y))[eje]
            uv.data[li].uv = (u / escala, v / escala)

if os.environ.get("SJ_BLEND"):          # copia para revisar en Blender, antes de girar para Unity
    bpy.ops.wm.save_as_mainfile(filepath=os.environ["SJ_BLEND"])

# Solo la iglesia (sin terraza, escaleras, plaza ni cipres), para sustituir la de la malla V6 en Z01 (export_v6.py).
# Uso: SJ_IGLESIA=ruta.blend blender -b --factory-startup -P make_san_jorge.py
if os.environ.get("SJ_IGLESIA"):
    IGLESIA = {"SJ_campanas", "SJ_yugos", "SJ_chapitel_E_musgo", "SJ_chapitel_O_musgo", "SJ_crucero_cal", "SJ_crucero_teja",
               "SJ_cruces_torres_hierro", "SJ_cruz_pinon_liso", "SJ_fachada_central", "SJ_nave", "SJ_nave_cal", "SJ_nave_piedra",
               "SJ_nave_tejado_teja", "SJ_pinon", "SJ_portada_liso", "SJ_puerta_madera", "SJ_rejas_fachada_hierro",
               "SJ_rejas_torres_hierro", "SJ_santo", "SJ_torre_E", "SJ_torre_E_cal", "SJ_torre_E_piedra", "SJ_torre_O",
               "SJ_torre_O_cal", "SJ_torre_O_piedra", "SJ_vidrio_vidrio"}
    for o in list(escena.objects):
        if o.name not in IGLESIA:
            bpy.data.objects.remove(o)
    vidrio = escena.objects["SJ_vidrio_vidrio"]                   # sin los cristales de los faroles de la hornacina (y < -5)
    bmv = bmesh.new()
    bmv.from_mesh(vidrio.data)
    bmesh.ops.delete(bmv, geom=[f for f in bmv.faces if all(v.co.y < -5.0 for v in f.verts)], context="FACES")
    bmv.to_mesh(vidrio.data)
    bmv.free()
    bpy.ops.wm.save_as_mainfile(filepath=os.environ["SJ_IGLESIA"])
    print("OK IGLESIA", os.environ["SJ_IGLESIA"], len(escena.objects), "objetos")
    sys.exit(0)

# --- FBX -------------------------------------------------------------------------------------------------
ARTE.mkdir(parents=True, exist_ok=True)
for o in escena.objects:
    o.select_set(o.type == "MESH")
bpy.context.view_layer.objects.active = meshes[0]
media_vuelta = Matrix.Rotation(math.pi, 4, "Z")           # medido en Unity 6000.3: sin esto entra girado 180 grados
for o in meshes:
    o.matrix_world = media_vuelta @ o.matrix_world
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.export_scene.fbx(
    filepath=str(ARTE / "SanJorge.fbx"), use_selection=True, object_types={"MESH"},
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", global_scale=1.0,
    axis_forward="-Z", axis_up="Y", use_space_transform=True, bake_space_transform=True,
    mesh_smooth_type="FACE", use_tspace=False, path_mode="STRIP", embed_textures=False,
    add_leaf_bones=False, bake_anim=False, use_custom_props=False)

# --- datos de colocacion ---------------------------------------------------------------------------------
# el terreno no asoma sobre las piezas ni sobre el suelo de la plaza, que baja de -7,2 a -8,0 hacia el fondo
TECHOS = list(TECHOS_DXF)
TECHOS += [(-8.0, 8.0, -23.0, -14.9, PLAZA - 0.05), (-4.6, 9.0, -29.0, -23.0, -7.4), (-4.6, 9.0, -34.0, -29.0, -7.65),
           (-4.6, 9.0, -38.0, -34.0, -7.9)]

# pavimento: la planta de la plaza entre los edificios, segun sus fachadas en el DXF
PX0, PY0 = -60, -75
filas = []
for y in range(PY0, 46):
    if -39 <= y < -15:
        x0 = int(math.floor(borde_izq(y)))
        x1 = 9 if -23 <= y else 11
        filas.append({"y": y - PY0, "runs": [x0 - PX0, x1 - PX0]})
datos = {
    "descripcion": "Iglesia de San Francisco Javier y plaza de San Jorge: colocacion en Z01 (make_san_jorge.py)",
    "localX": round(E_FACHADA - ORIGEN_E, 3), "localZ": round(N_FACHADA - ORIGEN_N, 3),
    "terraceY": round(COTA_TERRAZA - 440.0, 3), "yawDegrees": -150.0, "plazaBelowTerrace": PLAZA,
    "ceilings": [{"x0": round(a, 3), "x1": round(b, 3), "y0": round(c, 3), "y1": round(d, 3), "top": round(e, 3)}
                 for a, b, c, d, e in TECHOS],
    "clearRects": [
        {"name": "iglesia", "x0": -11.5, "x1": 11.5, "y0": -1.0, "y1": 40.0},
        {"name": "terraza", "x0": -25.0, "x1": 25.0, "y0": -9.5, "y1": 3.5},
        {"name": "escaleras", "x0": -22.0, "x1": 22.0, "y0": -17.5, "y1": -9.0},
    ],
    "paving": {"cell": 1.0, "x0": PX0, "y0": PY0, "rows": filas},
    "triangulos_aprox": sum(len(o.data.polygons) for o in meshes),
}
(ZONA / "z01_san_jorge.json").write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
# sin edificios alrededor, a peticion de Jorge (2026-12-07)
entorno = dict(datos, descripcion="Zona sin edificios alrededor de la plaza de San Jorge", ceilings=[],
               paving={"cell": 1.0, "x0": PX0, "y0": PY0, "rows": []},
               clearRects=datos["clearRects"] + [{"name": "entorno", "x0": -60.0, "x1": 60.0, "y0": -75.0, "y1": 46.0}])
(ZONA / "z01_san_jorge_entorno.json").write_text(json.dumps(entorno, ensure_ascii=False, separators=(",", ":")),
                                                  encoding="utf-8")
print("OK FBX", ARTE / "SanJorge.fbx", "mallas", len(meshes), "caras", datos["triangulos_aprox"])
