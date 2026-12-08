"""Paso 3: ermita de la Paz y edificio de ladrillo de detras. Abre blender/arco_estrella_bujaco.blend.

blender -b ../blender/arco_estrella_bujaco.blend -P ae03_ermita_edificio.py
Situacion y altura aproximadas del LiDAR (a ojo); forma y vanos estimados sobre las fotos de Commons.
"""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent
TEX = RAIZ.parent / "Caceres_Digital_Santa_Maria" / "texturas" / "san_jorge"
sc = bpy.context.scene
M = bpy.data.materials
MAMP, SILL, HUECO = M["AE_mamposteria"], M["AE_silleria"], M["AE_hueco"]
PLAZA = -4.9

TEJA = M["AE_silleria"].copy()
TEJA.name = "AE_teja"
nodos = TEJA.node_tree.nodes
next(n for n in nodos if n.type == "TEX_IMAGE").image = bpy.data.images.load(str(TEX / "teja_color.png"))
next(n for n in nodos if n.type == "VECT_MATH").inputs[1].default_value = (1.25, 1.1, 1.0)
next(n for n in nodos if n.type == "MAPPING").inputs["Scale"].default_value = (0.5, 0.5, 0.5)


def liso(nombre, rgb, rug=0.8):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = rug
    return m


# ladrillo por codigo: hiladas segun Z, en fachadas orientadas a X o a Y
LADRILLO = liso("AE_ladrillo", (0.4, 0.15, 0.07))
nt = LADRILLO.node_tree
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
suma = nt.nodes.new("ShaderNodeMath")
comb = nt.nodes.new("ShaderNodeCombineXYZ")
lad = nt.nodes.new("ShaderNodeTexBrick")
nt.links.new(geo.outputs["Position"], sep.inputs[0])
nt.links.new(sep.outputs["X"], suma.inputs[0])
nt.links.new(sep.outputs["Y"], suma.inputs[1])
nt.links.new(suma.outputs[0], comb.inputs["X"])
nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
nt.links.new(comb.outputs[0], lad.inputs["Vector"])
lad.inputs["Color1"].default_value = (0.45, 0.17, 0.07, 1)
lad.inputs["Color2"].default_value = (0.33, 0.12, 0.05, 1)
lad.inputs["Mortar"].default_value = (0.45, 0.35, 0.24, 1)
lad.inputs["Scale"].default_value = 1.0
lad.inputs["Brick Width"].default_value = 0.34
lad.inputs["Row Height"].default_value = 0.11
lad.inputs["Mortar Size"].default_value = 0.014
nt.links.new(lad.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])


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


def bloque(nombre, mat, *medidas):
    b = bmesh.new()
    caja(b, *medidas)
    return objeto(nombre, b, mat)


def tejado(b, x0, x1, y0, y1, z, alto, vuelo=0.3):
    """Tejado a cuatro aguas."""
    x0, x1, y0, y1 = x0 - vuelo, x1 + vuelo, y0 - vuelo, y1 + vuelo
    base = [b.verts.new(p) for p in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))]
    d = min(x1 - x0, y1 - y0) / 2 - 0.05
    if x1 - x0 >= y1 - y0:
        a, c = b.verts.new((x0 + d, (y0 + y1) / 2, z + alto)), b.verts.new((x1 - d, (y0 + y1) / 2, z + alto))
        caras = ((0, 1, c, a), (1, 2, c), (2, 3, a, c), (3, 0, a))
    else:
        a, c = b.verts.new(((x0 + x1) / 2, y0 + d, z + alto)), b.verts.new(((x0 + x1) / 2, y1 - d, z + alto))
        caras = ((0, 1, a), (1, 2, c, a), (2, 3, c), (3, 0, a, c))
    for cara in caras:
        b.faces.new([base[i] if isinstance(i, int) else i for i in cara])
    b.faces.new(base[::-1])


def arco_pts(c, ancho, z0, zs, n=16):
    r = ancho / 2
    return ([(c - r, z0)] + [(c - r * math.cos(math.pi * k / n), zs + r * math.sin(math.pi * k / n))
                             for k in range(n + 1)] + [(c + r, z0)])


def prisma(b, pts, p0, p1, eje):
    """eje 'y': perfil (x, z) extruido en Y; eje 'x': perfil (y, z) extruido en X."""
    P = (lambda a, p, z: (a, p, z)) if eje == "y" else (lambda a, p, z: (p, a, z))
    ini = [b.verts.new(P(a, p0, z)) for a, z in pts]
    fin = [b.verts.new(P(a, p1, z)) for a, z in pts]
    b.faces.new(ini)
    b.faces.new(fin[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        b.faces.new((ini[i], fin[i], fin[j], ini[j]))


def cortar(obj, bm):
    cortador = objeto("corte", bm, HUECO)
    mod = obj.modifiers.new("hueco", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", cortador
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cortador)


def rosca(b, c, ancho, zs, p0, p1, eje, grueso=0.32):
    dentro = arco_pts(c, ancho, zs, zs)[1:-1]
    fuera = arco_pts(c, ancho + 2 * grueso, zs, zs)[1:-1]
    for i in range(len(dentro) - 1):
        prisma(b, [dentro[i], fuera[i], fuera[i + 1], dentro[i + 1]], p0, p1, eje)


# --- ermita de la Paz: portico, nave y cabecera escalonados ---------------------------------------------
X0, X1 = -17.45, -7.05
Z1, Z2, Z3 = PLAZA + 4.3, PLAZA + 6.4, PLAZA + 7.8
portico = bloque("AE_ermita_portico", MAMP, X0, X1, -20.0, -15.5, PLAZA, Z1)
b = bmesh.new()
caja(b, X0 + 0.5, X1 - 0.5, -19.5, -16.0, PLAZA + 0.15, Z1 - 0.35)
cortar(portico, b)
FRENTE = [X0 + 1.9 + k * (X1 - X0 - 3.8) / 2 for k in range(3)]
ZS = PLAZA + 2.35
for c in FRENTE:
    b = bmesh.new()
    prisma(b, arco_pts(c, 2.4, PLAZA + 0.15, ZS), -20.4, -19.2, "y")
    cortar(portico, b)
b = bmesh.new()
prisma(b, arco_pts(-17.75, 2.4, PLAZA + 0.15, ZS), X1 - 0.8, X1 + 0.4, "x")
cortar(portico, b)

s, hierro = bmesh.new(), bmesh.new()
for c in FRENTE:
    rosca(s, c, 2.4, ZS, -20.09, -19.95, "y")
    for lado in (-1, 1):
        x = c + lado * 1.36
        caja(s, x - 0.17, x + 0.17, -20.1, -19.95, PLAZA, ZS - 0.12)
        caja(s, x - 0.24, x + 0.24, -20.14, -19.95, ZS - 0.12, ZS + 0.08)
    for k in range(11):                                                   # rejas
        x = c - 1.1 + k * 0.22
        alto = ZS + math.sqrt(max(0.0, 1.2 ** 2 - (x - c) ** 2))
        caja(hierro, x - 0.018, x + 0.018, -19.8, -19.76, PLAZA + 0.15, alto)
    for z in (PLAZA + 1.1, ZS):
        caja(hierro, c - 1.2, c + 1.2, -19.81, -19.75, z, z + 0.05)
rosca(s, -17.75, 2.4, ZS, X1 - 0.05, X1 + 0.09, "x")
for k in range(11):
    y = -18.85 + k * 0.22
    caja(hierro, X1 - 0.24, X1 - 0.2, y - 0.018, y + 0.018, PLAZA + 0.15, ZS + math.sqrt(max(0.0, 1.44 - (y + 17.75) ** 2)))

bloque("AE_ermita_nave", MAMP, X0, X1 - 0.35, -15.5, -9.0, PLAZA, Z2)
bloque("AE_ermita_cabecera", MAMP, X0 + 0.9, X1 - 1.3, -9.0, -0.05, PLAZA, Z3)
t = bmesh.new()
tejado(t, X0, X1, -20.0, -15.5, Z1, 1.1)
tejado(t, X0, X1 - 0.35, -15.5, -9.0, Z2, 1.4)
tejado(t, X0 + 0.9, X1 - 1.3, -9.0, -0.6, Z3, 1.4)
# cornisas, esquinales y ventanas del costado
for (x0, x1, y0, y1, z) in ((X0, X1, -20.0, -15.5, Z1), (X0, X1 - 0.35, -15.5, -9.0, Z2),
                            (X0 + 0.9, X1 - 1.3, -9.0, -0.6, Z3)):
    caja(s, x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, z - 0.2, z)
for x, y, z in ((X1 - 0.35, -15.45, Z2), (X1 - 1.3, -8.95, Z3)):
    zz, k = PLAZA, 0
    while zz < z - 0.5:
        largo = 0.75 if k % 2 == 0 else 0.45
        caja(s, x - largo, x + 0.05, y - 0.1, y + 0.3, zz, zz + 0.46)
        zz, k = zz + 0.48, k + 1
h = bmesh.new()
for x, y in ((X1 - 0.35, -12.5), (X1 - 1.3, -5.5)):
    caja(s, x - 0.02, x + 0.08, y - 0.55, y + 0.55, PLAZA + 3.6, PLAZA + 5.1)
    caja(h, x + 0.05, x + 0.1, y - 0.38, y + 0.38, PLAZA + 3.78, PLAZA + 4.92)
# espadana con campana
ey, ez, ex = -4.8, Z3 + 0.7, (X0 + X1) / 2 - 0.2
for lado in (-1, 1):
    caja(s, ex + lado * 0.62 - 0.2, ex + lado * 0.62 + 0.2, ey - 0.25, ey + 0.25, ez, ez + 2.0)
caja(s, ex - 0.95, ex + 0.95, ey - 0.32, ey + 0.32, ez - 0.2, ez + 0.5)
caja(s, ex - 0.92, ex + 0.92, ey - 0.3, ey + 0.3, ez + 2.0, ez + 2.25)
prisma(s, [(ex - 0.9, ez + 2.25), (ex + 0.9, ez + 2.25), (ex, ez + 2.8)], ey - 0.28, ey + 0.28, "y")
bmesh.ops.create_cone(hierro, cap_ends=True, segments=20, radius1=0.33, radius2=0.12, depth=0.55,
                      matrix=Matrix.Translation((ex, ey, ez + 1.3)))
objeto("AE_ermita_silleria", s, SILL)
objeto("AE_ermita_rejas", hierro, HUECO)
objeto("AE_ermita_ventanas", h, HUECO)
objeto("AE_ermita_tejados", t, TEJA)

# --- edificio de detras: torreon de ladrillo sobre mamposteria y ala hacia el norte -----------------------
BX0, BX1, BY0, BY1 = -9.5, 0.2, 6.0, 15.0
ZL, ZT = 11.6, 16.2
bloque("AE_palacio_bajo", MAMP, BX0, BX1, BY0, BY1, PLAZA, ZL)
bloque("AE_palacio_ladrillo", LADRILLO, BX0, BX1, BY0, BY1, ZL, ZT)
bloque("AE_palacio_ala", MAMP, -22.0, BX0, 6.8, 14.0, PLAZA, 10.6)
s, h, t = bmesh.new(), bmesh.new(), bmesh.new()
tejado(t, BX0, BX1, BY0, BY1, ZT, 1.5, 0.45)
tejado(t, -22.0, BX0 - 0.15, 6.8, 14.0, 10.6, 1.4)
caja(s, BX0 - 0.15, BX1 + 0.15, BY0 - 0.15, BY1 + 0.15, ZT - 0.2, ZT)
roscas = bmesh.new()
for c in (-7.3, -4.65, -2.0):                       # tres ventanas en arco hacia la plaza
    prisma(h, arco_pts(c, 1.7, 13.0, 14.35), BY0 - 0.05, BY0 + 0.02, "y")
    rosca(roscas, c, 1.7, 14.35, BY0 - 0.09, BY0, "y", 0.22)
    caja(s, c - 1.0, c + 1.0, BY0 - 0.12, BY0, 12.82, 13.0)
    caja(s, c - 0.025, c + 0.025, BY0 - 0.07, BY0 - 0.04, 13.0, 15.15)
    caja(s, c - 0.85, c + 0.85, BY0 - 0.07, BY0 - 0.04, 14.3, 14.36)
for c in (8.4, 12.2):                               # dos en el costado
    prisma(h, arco_pts(c, 1.6, 13.0, 14.35), BX1 - 0.02, BX1 + 0.05, "x")
    rosca(roscas, c, 1.6, 14.35, BX1, BX1 + 0.09, "x", 0.22)
    caja(s, BX1, BX1 + 0.12, c - 0.95, c + 0.95, 12.82, 13.0)
caja(s, -5.4, -3.8, BY0 - 0.1, BY0 + 0.05, 7.3, 9.6)             # ventana con recercado
caja(h, -5.15, -4.05, BY0 - 0.13, BY0 - 0.08, 7.55, 9.35)
z, k = PLAZA, 0
while z < ZT - 0.5:                                  # esquinales del torreon
    largo = 0.9 if k % 2 == 0 else 0.55
    caja(s, BX1 - largo, BX1 + 0.05, BY0 - 0.05, BY0 + 0.3, z, z + 0.5)
    z, k = z + 0.53, k + 1
objeto("AE_palacio_silleria", s, SILL)
objeto("AE_palacio_roscas", roscas, LADRILLO)
objeto("AE_palacio_vidrios", h, M.get("AE_vidrio") or liso("AE_vidrio", (0.03, 0.05, 0.07), 0.12))
objeto("AE_palacio_tejados", t, TEJA)

bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "arco_estrella_conjunto.blend"), relative_remap=True)

cam = sc.camera


def foto(nombre, d, h_, lente):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h_) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lente
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("completo_plaza_mayor", (-4, -62, -0.5), (-11.5, -8, 4.5), 36)
foto("completo_arco", (4.0, -33, PLAZA + 1.7), (-4.5, -2, 4.5), 30)
