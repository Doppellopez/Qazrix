"""Torre de Sande (Caceres): maqueta aproximada con hiedra. TODAS las medidas estimadas a ojo sobre
referencias/fotos (la torre no se identifico con seguridad en el LiDAR). Sin georreferencia.

blender -b --factory-startup -P ts01_torre.py
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

RAIZ = Path(__file__).resolve().parent.parent
TEX = RAIZ.parent / "Caceres_Digital_Santa_Maria" / "texturas" / "san_jorge"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rnd = random.Random(1500)
L, ALTO = 3.75, 17.5                       # semilado y altura de la torre
huecos = {"-y": [], "-x": [], "+x": []}    # rectangulos (a0, a1, z0, z1) donde no crece la hiedra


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


MAMP = material("TS_mamposteria", "mamposteria_color.png", (1.8, 1.45, 1.15), 2.6)
SILL = material("TS_silleria", "silleria_color.png", (1.35, 1.18, 0.95), 4.0)
TEJA = material("TS_teja", "teja_color.png", (1.2, 1.05, 0.95), 2.0)
SUELO = material("TS_suelo", "granito_plaza_color.png", (0.75, 0.7, 0.65), 1.2)
OCRE = material("TS_enfoscado", rgb=(0.55, 0.30, 0.09))
VIDRIO = material("TS_vidrio", rgb=(0.02, 0.03, 0.05), rug=0.12)
NEGRO = material("TS_hueco", rgb=(0.012, 0.01, 0.008))
HIERRO = material("TS_hierro", rgb=(0.015, 0.015, 0.015), rug=0.5)
HOJAS = [material(f"TS_hoja_{i}", rgb=c, rug=0.55) for i, c in
         enumerate(((0.045, 0.13, 0.012), (0.09, 0.22, 0.018), (0.17, 0.31, 0.025)))]


def objeto(nombre, bm, *mats):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)
    return o


def caja(b, x0, x1, y0, y1, z0, z1):
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def bloque(nombre, mat, *m):
    b = bmesh.new()
    caja(b, *m)
    return objeto(nombre, b, mat)


def punto(cara, a, sal, z, semi=L):
    """Punto sobre una cara de la torre: a a lo largo de la cara, sal hacia fuera."""
    if cara == "-y":
        return Vector((a, -semi - sal, z))
    if cara == "-x":
        return Vector((-semi - sal, a, z))
    return Vector((semi + sal, a, z))


def prisma_cara(b, cara, pts, sal0, sal1, semi=L):
    ini = [b.verts.new(punto(cara, a, sal0, z, semi)) for a, z in pts]
    fin = [b.verts.new(punto(cara, a, sal1, z, semi)) for a, z in pts]
    b.faces.new(ini)
    b.faces.new(fin[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        b.faces.new((ini[i], fin[i], fin[j], ini[j]))


def arco(c, w, z0, z1, n=12):
    r, zs = w / 2, z1 - w / 2
    return [(c - r, z0)] + [(c - r * math.cos(math.pi * k / n), zs + r * math.sin(math.pi * k / n))
                            for k in range(n + 1)] + [(c + r, z0)]


sill, vid, neg, hierro = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()


def ventana(cara, c, w, z0, z1, semi=L):
    prisma_cara(sill, cara, arco(c, w + 0.34, z0 - 0.17, z1 + 0.17), 0.0, 0.07, semi)
    prisma_cara(vid, cara, arco(c, w, z0, z1), 0.05, 0.09, semi)
    prisma_cara(sill, cara, [(c - 0.025, z0), (c - 0.025, z1), (c + 0.025, z1), (c + 0.025, z0)], 0.08, 0.11, semi)
    if semi == L:
        huecos[cara].append((c - w / 2 - 0.3, c + w / 2 + 0.3, z0 - 0.25, z1 + 0.35))


def geminada(cara, c, z0, z1, semi=L):
    for s in (-1, 1):
        ventana(cara, c + s * 0.43, 0.68, z0, z1, semi)
    zc = z1 - 0.5
    prisma_cara(sill, cara, [(c - 0.07, z0), (c - 0.07, zc), (c + 0.07, zc), (c + 0.07, z0)], 0.09, 0.2, semi)
    prisma_cara(sill, cara, [(c - 0.17, zc), (c - 0.17, zc + 0.16), (c + 0.17, zc + 0.16), (c + 0.17, zc)],
                0.08, 0.22, semi)
    prisma_cara(sill, cara, [(c - 1.0, z0 - 0.35), (c - 1.0, z0 - 0.17), (c + 1.0, z0 - 0.17), (c + 1.0, z0 - 0.35)],
                0.0, 0.18, semi)


# --- torre -----------------------------------------------------------------------------------------------
bloque("TS_torre", MAMP, -L, L, -L, L, 0.0, ALTO)
for sx in (-1, 1):                                  # esquinales
    for sy in (-1, 1):
        z, k = 0.0, 0
        while z < ALTO - 0.1:
            lx, ly = (0.95, 0.55) if k % 2 == 0 else (0.55, 0.95)
            x0, x1 = sorted((sx * (L + 0.025), sx * (L - lx)))
            y0, y1 = sorted((sy * (L + 0.025), sy * (L - ly)))
            caja(sill, x0, x1, y0, y1, z, min(z + 0.48, ALTO))
            z, k = z + 0.5, k + 1

geminada("-y", 0.2, 7.0, 9.1)
ventana("-y", 1.3, 0.6, 12.4, 13.6)
ventana("-x", 0.4, 0.55, 11.4, 12.7)
ventana("-x", 0.9, 0.5, 6.2, 7.5)
for cara in ("-y", "-x"):                           # mechinales
    for z in (5.6, 8.6, 10.9, 14.0):
        for a in (-2.6, -1.0, 1.9, 2.9):
            if rnd.random() < 0.6:
                prisma_cara(neg, cara, [(a, z), (a, z + 0.17), (a + 0.15, z + 0.17), (a + 0.15, z)], 0.0, 0.035)

# matacan de esquina (-x, -y), volado sobre canes
VUELO, TRAMO, ZM = 0.85, 3.3, ALTO - 1.45
a0, a1 = -L - VUELO, -L + TRAMO
for k in range(6):
    u = -L + 0.2 + k * (TRAMO - 0.4) / 5
    for j, sal in enumerate((VUELO, 0.6, 0.36, 0.18)):
        z1 = ZM - j * 0.27
        caja(sill, u - 0.12, u + 0.12, -L - sal, -L, z1 - 0.27, z1)
        caja(sill, -L - sal, -L, u - 0.12, u + 0.12, z1 - 0.27, z1)
mat = bmesh.new()
caja(mat, a0, a1, a0, -L + 0.4, ZM, ALTO + 0.15)
caja(mat, a0, -L + 0.4, -L + 0.4, a1, ZM, ALTO + 0.15)
objeto("TS_matacan", mat, MAMP)
caja(sill, a0 - 0.05, a1 + 0.05, a0 - 0.05, -L + 0.45, ALTO + 0.15, ALTO + 0.32)
caja(sill, a0 - 0.05, -L + 0.45, -L + 0.45, a1 + 0.05, ALTO + 0.15, ALTO + 0.32)

# alero de teja en el resto de la coronacion
tej = bmesh.new()
for x0, x1, y0, y1 in ((a1, L + 0.18, -L - 0.18, -L + 0.3), (L - 0.3, L + 0.18, -L, L),
                       (-L, L + 0.18, L - 0.3, L + 0.18), (-L - 0.18, -L + 0.3, a1, L)):
    caja(tej, x0, x1, y0, y1, ALTO, ALTO + 0.16)

# --- ala baja a la derecha -------------------------------------------------------------------------------
AX0, AX1, AY, AH = L, L + 6.5, -3.2, 8.6
bloque("TS_ala", MAMP, AX0 - 0.05, AX1, AY, 3.4, 0.0, AH)
v = [tej.verts.new(p) for p in ((AX0, AY - 0.4, AH), (AX1 + 0.3, AY - 0.4, AH), (AX1 + 0.3, 0.1, AH + 1.5),
                                (AX0, 0.1, AH + 1.5), (AX1 + 0.3, 3.7, AH), (AX0, 3.7, AH))]
tej.faces.new((v[0], v[1], v[2], v[3]))
tej.faces.new((v[3], v[2], v[4], v[5]))
tej.faces.new((v[1], v[4], v[2]))
for c, z0, z1 in ((6.2, 5.0, 6.9), (8.8, 5.2, 6.5)):
    if c < 7:
        geminada("-y", c, z0, z1, -AY)
    else:
        ventana("-y", c, 0.6, z0, z1, -AY)
k = 0.0
while k < 6.3:                                       # canecillos del alero
    caja(sill, AX0 + 0.2 + k, AX0 + 0.38 + k, AY - 0.28, AY, AH - 0.25, AH)
    k += 0.55

# --- tapia enfoscada con portada en arco, y anejo cubierto de hiedra a la izquierda -------------------------
bloque("TS_tapia", OCRE, 0.6, AX1, -6.2, -5.7, 0.0, 4.3)
prisma_cara(sill, "-y", arco(5.6, 2.6, 0.0, 3.55), -0.01, 0.07, 6.2)
prisma_cara(neg, "-y", arco(5.6, 2.0, 0.0, 3.25), 0.06, 0.09, 6.2)
caja(sill, 0.55, AX1 + 0.05, -6.28, -5.65, 4.3, 4.45)
bloque("TS_anejo", OCRE, -9.0, -2.4, -8.2, -3.7, 0.0, 3.9)
prisma_cara(sill, "-y", [(-5.4, 0), (-5.4, 2.75), (-3.6, 2.75), (-3.6, 0)], -0.01, 0.05, 8.2)
prisma_cara(neg, "-y", [(-5.15, 0), (-5.15, 2.5), (-3.85, 2.5), (-3.85, 0)], 0.04, 0.07, 8.2)
for k in range(9):                                                         # verja
    x = -5.15 + k * 1.3 / 8
    caja(hierro, x - 0.015, x + 0.015, -8.33, -8.3, 0.05, 2.45)
for z in (0.35, 1.9):
    caja(hierro, -5.15, -3.85, -8.34, -8.29, z, z + 0.05)
cub = [(-9.1, -8.3, 3.9), (-2.3, -8.3, 3.9), (-2.3, -3.7, 3.9), (-9.1, -3.7, 3.9), (-7.2, -6.0, 5.5), (-4.2, -6.0, 5.5)]
w = [tej.verts.new(p) for p in cub]
CUBIERTA = ((0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4))
for c in CUBIERTA:
    tej.faces.new([w[i] for i in c])

objeto("TS_silleria_detalles", sill, SILL)
objeto("TS_vidrios", vid, VIDRIO)
objeto("TS_huecos", neg, NEGRO)
objeto("TS_verja", hierro, HIERRO)
objeto("TS_tejados", tej, TEJA)
bloque("TS_suelo", SUELO, -30, 30, -30, 20, -0.4, 0.0)

# --- hiedra: hojas sueltas sobre las superficies, con manchas segun ruido --------------------------------------
hojas = bmesh.new()
FORMA = ((0.0, -1.0), (0.75, -0.35), (0.95, 0.25), (0.35, 0.35), (0.0, 1.0), (-0.35, 0.35), (-0.95, 0.25), (-0.75, -0.35))


def hoja(p, n):
    n = (n + Vector((rnd.uniform(-.55, .55), rnd.uniform(-.55, .55), rnd.uniform(-.2, .7)))).normalized()
    q = n.to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(rnd.uniform(-0.9, 0.9) + math.pi, 3, "Z")
    r = rnd.uniform(0.07, 0.13)
    cara = hojas.faces.new([hojas.verts.new(p + q @ Vector((x * r, y * r, 0))) for x, y in FORMA])
    tono = noise.noise(p * 0.45 + Vector((7, 3, 1))) + rnd.uniform(-0.25, 0.25)
    cara.material_index = 0 if tono < -0.08 else (1 if tono < 0.25 else 2)


def cubrir(origen, u, v, n, densidad, umbral, libres=(), recorte=None):
    """Siembra hojas en el paralelogramo origen + s*u + t*v. libres: huecos (a0, a1, z0, z1)."""
    area = u.cross(v).length
    for _ in range(int(area * densidad)):
        p = origen + u * rnd.random() + v * rnd.random()
        m = noise.noise(p * 0.55) + 0.5 * noise.noise(p * 1.7)
        if m < umbral(p):
            continue
        a = p.x if abs(n.y) > 0.5 else p.y
        if any(a0 < a < a1 and z0 < p.z < z1 for a0, a1, z0, z1 in libres):
            continue
        hoja(p + n * rnd.uniform(0.03, 0.2), n)


def base_irregular(z0, fijo):
    def f(p):
        return 1.0 if p.z < z0 + 1.6 * noise.noise(Vector((p.x * 0.7, p.y * 0.7, 0))) else fijo
    return f


V = Vector
cubrir(V((-L, -L, 0)), V((2 * L, 0, 0)), V((0, 0, ALTO - 0.1)), V((0, -1, 0)), 210, base_irregular(3.4, -0.28),
       huecos["-y"])
cubrir(V((-L, -L, 0)), V((0, 2 * L, 0)), V((0, 0, ALTO - 0.1)), V((-1, 0, 0)), 240, base_irregular(2.8, -0.55),
       huecos["-x"])
cubrir(V((L, -L, AH)), V((0, 2 * L, 0)), V((0, 0, ALTO - AH)), V((1, 0, 0)), 120, base_irregular(AH, -0.2))
# matacan: caras exteriores
zm = V((0, 0, ALTO + 0.25 - ZM))
cubrir(V((a0, a0, ZM)), V((a1 - a0, 0, 0)), zm, V((0, -1, 0)), 230, lambda p: -0.25)
cubrir(V((a0, a0, ZM)), V((0, a1 - a0, 0)), zm, V((-1, 0, 0)), 260, lambda p: -0.5)
cubrir(V((a0, a0, ALTO + 0.33)), V((a1 - a0, 0, 0)), V((0, VUELO + 0.4, 0)), V((0, 0, 1)), 200, lambda p: -0.2)
# anejo: tejado entero y faldones colgando
for c in CUBIERTA:
    pts = [Vector(cub[i]) for i in c]
    nor = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if nor.z < 0:
        nor = -nor
    tris = [(pts[0], pts[1], pts[2])] + ([(pts[0], pts[2], pts[3])] if len(pts) == 4 else [])
    for p0, p1, p2 in tris:
        for _ in range(int((p1 - p0).cross(p2 - p0).length / 2 * 230)):
            s, t = rnd.random(), rnd.random()
            if s + t > 1:
                s, t = 1 - s, 1 - t
            hoja(p0 + (p1 - p0) * s + (p2 - p0) * t + nor * rnd.uniform(0.03, 0.22), nor)
cubrir(V((-9.05, -8.25, 2.75)), V((6.7, 0, 0)), V((0, 0, 1.2)), V((0, -1, 0)), 200,
       lambda p: -0.3 + max(0.0, 3.6 - p.z) * 0.6)
cubrir(V((-9.05, -8.2, 2.75)), V((0, 4.5, 0)), V((0, 0, 1.2)), V((-1, 0, 0)), 200,
       lambda p: -0.3 + max(0.0, 3.6 - p.z) * 0.6)
cubrir(V((0.6, -6.25, 3.9)), V((3.4, 0, 0)), V((0, 0, 0.7)), V((0, -1, 0)), 200, lambda p: -0.15)
objeto("TS_hiedra", hojas, *HOJAS)

# --- luz y camaras ------------------------------------------------------------------------------------------
sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
sol.data.energy = 4.2
sol.rotation_euler = (math.radians(48), 0, math.radians(-28))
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
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "torre_sande.blend"), relative_remap=True)


def foto(nombre, d, h, lente):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lente
    sc.render.resolution_x, sc.render.resolution_y = 1200, 1500
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


foto("esquina", (-17, -22, 1.7), (-0.5, -2, 8.8), 35)
foto("frente", (5.0, -26, 1.7), (0.6, -2, 8.8), 36)
