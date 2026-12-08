"""Palacio de los Golfines de Arriba (Caceres). Medidas estimadas sobre referencias/fotos (puerta = 2 m).

blender -b --factory-startup -P gr01_palacio.py
-Y = fachada principal; +X = cara del gran matacan. La union entre ambas caras es una suposicion.
"""
import math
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

# utilidades de muro (Cara, reja, ventanita, puerta, sillares, tejado) de la maqueta de Abajo
fuente = (DIS / "Caceres_Digital_Golfines_Abajo" / "herramientas" / "ga04_paredes.py").read_text(encoding="utf-8")
fuente = fuente[fuente.index("class Cara:"):fuente.index("# --- lateral izquierdo")] \
    + fuente[fuente.index("def tejado("):fuente.index("tejado(-12.65")]
MATS = {"sill": "silleria", "talla": "talla", "vid": "vidrio", "neg": "hueco", "hierro": "hierro", "teja": "teja",
        "madera": "madera", "mamp": "mamposteria", "ladr": "ladrillo", "cortina": "cortina", "oscura": "pizarra"}
B = {k: bmesh.new() for k in MATS}
exec(compile(fuente, "ga04", "exec"))

M = {
    "silleria": material("silleria", "silleria_color.png", (1.3, 1.1, 0.84), 4.0),
    "talla": material("talla", "silleria_color.png", (1.5, 1.28, 0.97), 9.0),
    "mamposteria": material("mamposteria", "mamposteria_color.png", (2.15, 1.6, 1.12), 2.5),
    "teja": material("teja", "teja_color.png", (1.2, 1.0, 0.85), 2.0),
    "madera": material("madera", "madera_color.png", (0.95, 0.75, 0.62), 1.6),
    "vidrio": material("vidrio", rgb=(0.03, 0.04, 0.06), rug=0.1),
    "cortina": material("cortina", rgb=(0.55, 0.55, 0.52), rug=0.3),
    "hueco": material("hueco", rgb=(0.012, 0.01, 0.008)),
    "hierro": material("hierro", rgb=(0.025, 0.018, 0.014), rug=0.45),
    "ladrillo": material("ladrillo", rgb=(0.36, 0.14, 0.07)),
    "pizarra": material("pizarra", rgb=(0.09, 0.1, 0.12)),
}


def bloque(nombre, x0, x1, y0, y1, z0, z1, mat="mamposteria"):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    me = bpy.data.meshes.new(nombre)
    b.to_mesh(me)
    b.free()
    me.materials.append(M[mat])
    sc.collection.objects.link(bpy.data.objects.new(nombre, me))


def escudo(c_, c, z0, w, h, cuarteles=True):
    c_.prisma("talla", [(c - w / 2, z0 + h), (c - w / 2, z0 + h * 0.3), (c - w * 0.25, z0 + h * 0.07), (c, z0),
                        (c + w * 0.25, z0 + h * 0.07), (c + w / 2, z0 + h * 0.3), (c + w / 2, z0 + h)], 0.0, 0.07)
    if cuarteles:
        c_.caja("talla", c - 0.012, c + 0.012, 0.06, 0.095, z0 + h * 0.08, z0 + h * 0.95)
        c_.caja("talla", c - w * 0.45, c + w * 0.45, 0.06, 0.095, z0 + h * 0.52, z0 + h * 0.56)
    for dx, dz in ((-0.24, 0.76), (0.24, 0.76), (-0.2, 0.33), (0.2, 0.33)):
        x, z = c + dx * w, z0 + dz * h
        c_.prisma("talla", [(x, z + h * 0.15), (x - w * 0.09, z), (x, z - h * 0.11), (x + w * 0.09, z)], 0.06, 0.11)


def balcon_f(c_, c, ancho, z0, vuelo_ancho, alto=1.9, cortina=True):
    """Hueco con recercado de granito, puerta vidriera, losa moldurada y barandilla."""
    w = ancho / 2
    c_.caja("sill", c - w - 0.24, c + w + 0.24, -0.02, 0.06, z0, z0 + alto + 0.34)
    c_.caja("madera", c - w, c + w, 0.05, 0.08, z0 + 0.02, z0 + alto)
    for s in (-1, 1):
        for k in range(3):
            c_.caja("cortina" if cortina else "vid", *sorted((c + s * 0.07, c + s * (w - 0.08))), 0.07, 0.09,
                    z0 + 0.35 + k * (alto - 0.4) / 3, z0 + 0.31 + (k + 1) * (alto - 0.4) / 3)
    v = vuelo_ancho / 2
    for k, (dz, enc, sal) in enumerate(((0.1, 0.0, 0.55), (0.1, 0.1, 0.46), (0.12, 0.22, 0.32), (0.18, 0.34, 0.18))):
        zt = z0 - sum((0.1, 0.1, 0.12, 0.18)[:k])
        c_.caja("talla", c - v + enc, c + v - enc, 0.0, sal, zt - dz, zt)
    n = int(vuelo_ancho / 0.14)
    for i in range(n + 1):
        a = c - v + 0.05 + (vuelo_ancho - 0.1) * i / n
        c_.caja("hierro", a - 0.012, a + 0.012, 0.49, 0.515, z0, z0 + 0.88)
        c_.caja("hierro", a - 0.025, a + 0.025, 0.478, 0.527, z0 + 0.42, z0 + 0.5)
    for z in (z0 + 0.06, z0 + 0.86):
        c_.caja("hierro", c - v + 0.03, c + v - 0.03, 0.48, 0.525, z, z + 0.035)
        for a in (c - v + 0.03, c + v - 0.06):
            c_.caja("hierro", a, a + 0.03, 0.0, 0.52, z, z + 0.035)


def alero(c_, a0, a1, z):
    for k, (sal, mat) in enumerate(((0.07, "ladr"), (0.13, "teja"), (0.19, "ladr"))):
        c_.caja(mat, a0, a1, -0.1, sal, z + k * 0.09, z + (k + 1) * 0.09)
    for i in range(int((a1 - a0) / 0.24)):
        c_.caja("teja", a0 + 0.04 + i * 0.24, a0 + 0.18 + i * 0.24, -0.1, 0.34, z + 0.27, z + 0.4)


# --- cuerpo principal --------------------------------------------------------------------------------------
bloque("cuerpo", -5.4, 3.4, 0.0, 8.0, 0.0, 7.65)
fr = Cara("x", 0.0, -1)
# portada adintelada
for a0, a1 in ((-1.44, -0.97), (1.03, 1.63)):
    fr.caja("sill", a0, a1, -0.02, 0.09, 0.0, 3.16)
    fr.caja("sill", a0 - 0.05, a1 + 0.05, -0.02, 0.14, 0.0, 0.26)
fr.caja("sill", -1.46, 1.65, -0.02, 0.1, 3.16, 3.6)
fr.caja("sill", -0.97, 1.03, 0.0, 0.16, 0.0, 0.2)
fr.caja("madera", -0.97, 1.03, 0.0, 0.03, 0.2, 3.16)
for x0, x1 in ((-0.88, -0.02), (0.08, 0.94)):
    fr.caja("neg", x0, x1, 0.025, 0.04, 0.3, 1.75)
    for k, m in enumerate((0.08, 0.17, 0.26)):
        fr.caja("madera", x0 + m, x1 - m, 0.02, 0.05 + 0.015 * k, 1.9 + m, 3.1 - m)
fr.caja("madera", -0.03, 0.09, 0.02, 0.06, 0.2, 3.16)
# balcones, reja, escudos, lapida
balcon_f(fr, -0.22, 1.04, 4.69, 2.62)
balcon_f(fr, -4.12, 1.0, 4.62, 1.65)
reja(fr, -4.27, 1.1, 1.66, 1.45)
escudo(fr, -0.29, 7.0, 0.52, 0.66)
for s in (-1, 1):
    for z in (7.12, 7.34, 7.58):
        fr.caja("talla", *sorted((-0.29 + s * 0.2, -0.29 + s * 0.34)), 0.0, 0.1, z, z + 0.09)
for i, x in enumerate((-0.86, -0.55, -0.22, 0.12, 0.44)):
    fr.caja("oscura", x - 0.13, x + 0.13, -0.01, 0.025, 6.72, 6.86)
fr.caja("sill", -0.47, 0.25, -0.02, 0.04, 3.66, 4.1)
escudo(Cara("x", -0.04, -1), -0.28, 3.69, 0.29, 0.37, False)
escudo(Cara("x", -0.04, -1), 0.06, 3.69, 0.29, 0.37)
fr.caja("talla", -2.83, -2.0, -0.02, 0.05, 3.48, 4.07)
for k, largo in enumerate((0.62, 0.45, 0.68, 0.6, 0.4, 0.66)):
    fr.caja("sill", -2.415 - largo / 2, -2.415 + largo / 2, 0.045, 0.058, 3.93 - k * 0.075, 3.96 - k * 0.075)
fr.caja("talla", 2.2, 2.55, -0.02, 0.03, 0.55, 1.15)
alero(fr, -5.4, 3.4, 7.65)
sillares(Cara("x", 0.0, -1), -5.4, 1, 0.0, 7.6)
tejado(-5.5, 3.45, 0.05, 8.05, 7.95, 1.5)

# --- torre almenada, retranqueada ------------------------------------------------------------------------------
bloque("torre", -4.3, 0.2, 7.0, 11.5, 0.0, 15.2)
for c_, a0, a1 in ((Cara("x", 7.0, -1), -4.3, 0.2), (Cara("x", 11.5, 1), -4.3, 0.2),
                   (Cara("y", -4.3, -1), 7.0, 11.5), (Cara("y", 0.2, 1), 7.0, 11.5)):
    c_.caja("sill", a0, a1, -0.05, 0.14, 14.05, 14.25)
    c_.caja("mamp", a0, a1, -0.4, 0.12, 15.0, 15.45)
    for i in range(5):
        a = a0 + 0.04 + i * (a1 - a0 - 0.6) / 4
        c_.caja("mamp", a, a + 0.52, -0.3, 0.12, 15.45, 16.1)
        c_.caja("sill", a - 0.04, a + 0.56, -0.34, 0.16, 16.1, 16.2)
    for a in (a0 + 1.2, a1 - 1.2):                          # gargolas
        c_.caja("talla", a - 0.09, a + 0.09, 0.0, 0.65, 14.05, 14.22)
    sillares(c_, a0, 1, 8.0, 14.0)
    sillares(c_, a1, -1, 8.0, 14.0)
    ventanita(c_, (a0 + a1) / 2, 0.42, 12.2, 0.7)

# --- cuerpo intermedio con balcon (cara +X) -----------------------------------------------------------------------
bloque("intermedio", -2.0, 3.4, 8.0, 11.0, 0.0, 9.87)
im = Cara("y", 3.4, 1)
balcon_f(im, 9.5, 1.15, 5.0, 1.9, cortina=False)
reja(im, 9.5, 1.1, 1.1, 2.0)
alero(im, 8.0, 11.0, 9.55)
tejado(-2.05, 3.45, 7.9, 11.05, 9.85, 0.9)

# --- torreon del matacan --------------------------------------------------------------------------------------------
bloque("torreon", -2.0, 5.2, 11.0, 19.0, 0.0, 14.2)
mt = Cara("y", 5.2, 1)
sillares(mt, 11.0, 1, 0.0, 14.2)
sillares(mt, 19.0, -1, 0.0, 14.2)
for c_, a0, a1 in ((Cara("x", 11.0, -1), -2.0, 5.2), (Cara("x", 19.0, 1), -2.0, 5.2)):
    sillares(c_, a1, -1, 0.0, 14.2)
    sillares(c_, a0, 1, 9.8, 14.2)
# matacan sobre ocho canes (la izquierda, mirando la cara, es -Y)
y0m, y1m = 11.7, 16.1
mt.caja("sill", y0m, y1m, 0.0, 1.0, 12.4, 13.55)
mt.caja("talla", y0m - 0.06, y1m + 0.06, 0.0, 1.08, 13.55, 13.7)
for i in range(8):
    a = y0m + 0.1 + i * (y1m - y0m - 0.46) / 7
    for k, sal in enumerate((0.95, 0.72, 0.5, 0.28)):
        mt.caja("talla", a, a + 0.26, 0.0, sal, 12.4 - (k + 1) * 0.36, 12.4 - k * 0.36)
# puerta adintelada de madera
mt.caja("sill", 13.6, 16.5, -0.02, 0.08, 0.0, 3.35)
mt.caja("madera", 14.05, 16.05, 0.06, 0.1, 0.0, 2.75)
for y in (14.55, 15.05, 15.55):
    mt.caja("neg", y - 0.008, y + 0.008, 0.09, 0.11, 0.0, 2.75)
mt.caja("talla", 15.4, 16.4, -0.02, 0.05, 7.4, 8.7)
reja(Cara("x", 19.0, 1), 1.5, 1.2, 1.4, 1.7)
balcon_f(Cara("x", 19.0, 1), 1.5, 1.15, 5.4, 1.9, cortina=False)
tejado(-2.1, 5.1, 11.1, 18.9, 14.2, 0.7)

# --- caras sin foto: inventadas con moderacion ------------------------------------------------------------------------
iz = Cara("y", -5.4, -1)
for y in (2.2, 5.8):
    reja(iz, y, 1.0, 1.5, 1.4)
    balcon_f(iz, y, 1.0, 4.65, 1.6, cortina=False)
alero(iz, 0.0, 8.0, 7.65)
de = Cara("y", 3.4, 1)
for y in (2.4, 5.8):
    reja(de, y, 1.0, 1.5, 1.4)
    balcon_f(de, y, 1.0, 4.65, 1.6, cortina=False)
alero(de, 0.0, 8.0, 7.65)

for k, bm in B.items():
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"detalle_{k}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M[MATS[k]])
    sc.collection.objects.link(bpy.data.objects.new(me.name, me))
bloque("suelo", -80, 80, -70, 90, -0.4, 0.0, "mamposteria")
M["empedrado"] = material("empedrado", "mamposteria_color.png", (0.95, 0.88, 0.8), 0.9)
bpy.data.objects["suelo"].data.materials[0] = M["empedrado"]

for nombre, energia, giro in (("Sol", 3.8, 25), ("Relleno", 1.2, 200)):
    luz = bpy.data.objects.new(nombre, bpy.data.lights.new(nombre, "SUN"))
    luz.data.energy = energia
    luz.rotation_euler = (math.radians(50), 0, math.radians(giro))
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
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "golfines_arriba.blend"), relative_remap=True)


def foto(nombre, d, h, lente, res, shift=0.0):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.shift_y = lente, shift
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("fachada", (-0.9, -12.5, 1.7), (-0.9, 0, 1.7), 34, (1200, 1350), 0.3)
foto("matacan", (21, 15.0, 1.7), (3, 11.5, 1.7), 28, (1200, 1400), 0.36)
foto("conjunto", (30, -24, 17), (-0.5, 8, 6), 40, (1500, 1200))
