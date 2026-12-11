"""Palacio de las Veletas (Caceres), paso 1: volumetria desde el LiDAR + aljibe suelto. PROVISIONAL.

Cubierta: LiDAR PNOA 2018 (clase 6, 1 m) de Design/Caceres_Digital_Santa_Maria/datos/locales/casco_lidar.npz; suelo: MDT del mismo fichero.
Sin fachadas medidas: los muros son verticales desde el alero de la cubierta hasta el suelo. Sin vanos ni balaustrada todavia.
Origen local: UTM29N E 726199.6, N 4372540.8 (coordenadas de Wikidata Q6058361, CC0); X este, Y norte, Z = cota - 400.
Aljibe: 13,40 x 9,90 m, cinco naves de 2,20 m, cuatro arquerias de cuatro arcos (12 columnas), boveda de canon (ficha municipal
sig.caceres.es/serweb/monumentos/ficha.php?id=62-casaVeletas). Su posicion bajo el palacio NO esta documentada: se deja aparte,
30 m al sur del palacio. Alturas del aljibe estimadas a ojo de las fotos (no hay cifra en las fichas).

blender -b --factory-startup -P herramientas/ve01_palacio.py
"""
import math
import sys
from collections import deque
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ.parent / "Caceres_Digital_Santa_Maria" / "datos" / "locales" / "casco_lidar.npz"
OE, ON, Z0 = 726199.6, 4372540.8, 400.0
CAJA = (726188.0, 726226.0, 4372520.0, 4372562.0)           # E min, E max, N min, N max del anillo
SEMILLA = (726192.5, 4372540.8)
SALTO = 1.2

d = np.load(DATOS)
cub, suelo = d["cubierta"].astype(float), d["suelo"].astype(float)
e0, n0, ancho, alto = d["ventana"]
cel, cel_s = d["celdas"]


def ij(e, n):
    return int((n0 + alto - n) / cel), int((e - e0) / cel)


def suelo_en(e, n):
    i, j = int((n0 + alto - n) / cel_s), int((e - e0) / cel_s)
    i, j = min(max(i, 0), suelo.shape[0] - 1), min(max(j, 0), suelo.shape[1] - 1)
    v = suelo[i, j]
    return float(v) if not np.isnan(v) else float(np.nanmedian(suelo))


# --- segmentacion del anillo
i0, j0 = ij(*SEMILLA)
ia, ja = ij(CAJA[0], CAJA[3])
ib, jb = ij(CAJA[1], CAJA[2])
hay = np.zeros(cub.shape, bool)
cola = deque([(i0, j0)])
hay[i0, j0] = True
while cola:
    i, j = cola.popleft()
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, b = i + di, j + dj
        if ia <= a <= ib and ja <= b <= jb and not hay[a, b] and not np.isnan(cub[a, b]) and abs(cub[a, b] - cub[i, j]) <= SALTO:
            hay[a, b] = True
            cola.append((a, b))
print("celdas del anillo", hay.sum(), "altura cubierta", np.nanmin(cub[hay]), np.nanmax(cub[hay]))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mat_imagen(nombre, fichero, metros, uv=False):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type not in ("OUTPUT_MATERIAL", "BSDF_PRINCIPLED"):
            nt.nodes.remove(n)
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(RAIZ / "texturas" / fichero))
    if not uv:
        tex.projection = "BOX"
        tex.projection_blend = 0.2
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / metros,) * 3
        co = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def mat_color(nombre, rgb):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    return m


M_MURO = mat_imagen("mamposteria_fachada", "mamposteria_fachada.jpg", 1.6, uv=True)
M_ALJ = mat_imagen("aljibe_piedra", "aljibe_pilar.jpg", 2.0)
M_TEJA = mat_imagen("teja", "teja.jpg", 2.4)
M_SUELO = mat_color("suelo", (0.3, 0.27, 0.22))


def objeto(nombre, bm, mats):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(o)
    return o


def xy(i, j):                       # esquina NO de la celda (i, j) en coordenadas locales
    return (e0 + j - OE, n0 + alto - i - ON)


def zc(e):                          # cota absoluta a Z local
    return e - Z0


# --- rectangulo orientado minimo del anillo (los muros salen rectos; el LiDAR da la altura)
ii, jj = np.nonzero(hay)
P = np.column_stack([e0 + jj + 0.5 - OE, n0 + alto - ii - 0.5 - ON])
mejor = None
for ang in np.arange(0, 90, 0.5):
    t = math.radians(ang)
    u = P @ np.array([math.cos(t), math.sin(t)])
    v = P @ np.array([-math.sin(t), math.cos(t)])
    area = (u.max() - u.min()) * (v.max() - v.min())
    if mejor is None or area < mejor[0]:
        mejor = (area, ang, u.min(), u.max(), v.min(), v.max())
_, ANG, u0, u1, v0, v1 = mejor
u0, u1, v0, v1 = u0 - 0.5, u1 + 0.5, v0 - 0.5, v1 + 0.5
CT, ST = math.cos(math.radians(ANG)), math.sin(math.radians(ANG))
print(f"rectangulo {u1 - u0:.1f} x {v1 - v0:.1f} m, giro {ANG:.1f} grados")
cu, cv = (u0 + u1) / 2, (v0 + v1) / 2


def a_local(u, v):
    return (u * CT - v * ST, u * ST + v * CT)


# --- cubierta en planos: un faldon plano por cada lado del anillo (el LiDAR trae chimeneas, canalones y ruido de +-0,5 m;
# el suavizado de antes lo repartia y la cubierta salia ondulada). Ajuste por minimos cuadrados con descarte de atipicos.
PU, PV = P @ np.array([1.0, 0.0]), P @ np.array([0.0, 1.0])
_u = P[:, 0] * CT + P[:, 1] * ST
_v = -P[:, 0] * ST + P[:, 1] * CT
_h = cub[ii, jj]


def _zona(u, v):                     # lado mas cercano del rectangulo: 0 u-, 1 u+, 2 v-, 3 v+
    d = (u - u0, u1 - u, v - v0, v1 - v)
    return int(np.argmin(d))


_zn = np.array([_zona(a, b) for a, b in zip(_u, _v)])
PLANOS = {}
for _k in range(4):
    _m = _zn == _k
    _A = np.column_stack([np.ones(_m.sum()), _u[_m], _v[_m]])
    _ok = np.ones(_m.sum(), bool)
    for _ in range(4):
        _c, *_r = np.linalg.lstsq(_A[_ok], _h[_m][_ok], rcond=None)
        _e = np.abs(_A @ _c - _h[_m])
        _ok = _e < max(0.6, 1.5 * np.median(_e))
    PLANOS[_k] = _c
    print("faldon", _k, "celdas", int(_m.sum()), "pendiente u %.3f v %.3f" % (_c[1], _c[2]), "error medio %.2f" % _e[_ok].mean())


def altura(u, v, suave=True):
    c = PLANOS[_zona(u, v)]
    return float(c[0] + c[1] * u + c[2] * v)


def altura_cruda(u, v):              # cubierta LiDAR en (u, v): celda valida mas cercana
    x, y = a_local(u, v)
    i, j = ij(OE + x, ON + y)
    for r in range(0, 4):
        c = [cub[a, b] for a in range(i - r, i + r + 1) for b in range(j - r, j + r + 1)
             if 0 <= a < cub.shape[0] and 0 <= b < cub.shape[1] and hay[a, b]]
        if c:
            return float(np.mean(c))
    return float(np.nanmax(cub[hay]))


def es_patio(u, v):                  # hueco central sin tejado
    x, y = a_local(u, v)
    i, j = ij(OE + x, ON + y)
    return (abs(u - cu) < 0.3 * (u1 - u0)) and (abs(v - cv) < 0.3 * (v1 - v0)) and not hay[i, j]


PASO = 1.0
nu, nv = int(round((u1 - u0) / PASO)), int(round((v1 - v0) / PASO))
us = [u0 + (u1 - u0) * k / nu for k in range(nu + 1)]
vs = [v0 + (v1 - v0) * k / nv for k in range(nv + 1)]
bm_t, bm_m = bmesh.new(), bmesh.new()
hueco = [[es_patio((us[a] + us[a + 1]) / 2, (vs[b] + vs[b + 1]) / 2) for b in range(nv)] for a in range(nu)]
nucleo = [fila[:] for fila in hueco]
for a in range(nu):                  # el patio abierto es el hueco del LiDAR mas 2 m por lado (la galeria queda bajo el alero)
    for b in range(nv):
        if nucleo[a][b]:
            for da in range(-2, 3):
                for db in range(-2, 3):
                    if 0 <= a + da < nu and 0 <= b + db < nv:
                        hueco[a + da][b + db] = True
vt = {}


def vert_techo(a, b):
    if (a, b) not in vt:
        x, y = a_local(us[a], vs[b])
        vt[(a, b)] = bm_t.verts.new((x, y, zc(altura(us[a], vs[b]))))
    return vt[(a, b)]


def muro(p, q):                      # de la cubierta al suelo, entre dos vertices (a, b)
    v1, v2 = vert_techo(*p), vert_techo(*q)
    base = [zc(suelo_en(OE + v.co.x, ON + v.co.y)) - 0.4 for v in (v1, v2)]
    quad = [bm_m.verts.new((v1.co.x, v1.co.y, base[0])), bm_m.verts.new((v2.co.x, v2.co.y, base[1])),
            bm_m.verts.new(v2.co), bm_m.verts.new(v1.co)]
    cara = bm_m.faces.new(quad)
    uvl = bm_m.loops.layers.uv.verify()
    p0 = Vector((v1.co.x, v1.co.y))
    for lazo in cara.loops:
        w = lazo.vert.co
        lazo[uvl].uv = ((Vector((w.x, w.y)) - p0).length / 3.2 + (p0.x + p0.y) * 0.37, w.z / 3.2)


for a in range(nu):
    for b in range(nv):
        if hueco[a][b]:
            continue
        bm_t.faces.new([vert_techo(a, b), vert_techo(a + 1, b), vert_techo(a + 1, b + 1), vert_techo(a, b + 1)])
        for (da, db), (p, q) in (((-1, 0), ((a, b + 1), (a, b))), ((1, 0), ((a + 1, b), (a + 1, b + 1))),
                                 ((0, -1), ((a, b), (a + 1, b))), ((0, 1), ((a + 1, b + 1), (a, b + 1)))):
            na, nb = a + da, b + db
            if not (0 <= na < nu and 0 <= nb < nv) or hueco[na][nb]:
                muro(p, q)
bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
objeto("Veletas_Cubierta", bm_t, [M_TEJA])
objeto("Veletas_Muros", bm_m, [M_MURO])

# --- suelo alrededor (MDT)
bm_s = bmesh.new()
R = 140.0
pasos = np.arange(-R, R + 1, 5.0)
fila = []
for y in pasos:
    fila.append([bm_s.verts.new((x, y, zc(suelo_en(OE + x, ON + y)) - 0.45)) for x in pasos])
for a in range(len(pasos) - 1):
    for b in range(len(pasos) - 1):
        bm_s.faces.new([fila[a][b], fila[a][b + 1], fila[a + 1][b + 1], fila[a + 1][b]])
bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
objeto("Veletas_Suelo", bm_s, [M_SUELO])

# --- aljibe suelto (13,40 x 9,90; naves de 2,20; 12 columnas; arcos de herradura; boveda de canon), 30 m al sur
AX, AY, AZ = 0.0, -30.0, 0.0
bm_a = bmesh.new()
LX, LY, GR = 13.40, 9.90, 1.20
H_CAP, H_BOV = 3.0, 4.4                    # arranque y clave de la boveda: estimados de las fotos, sin cifra en las fichas


def caja(x0, x1, y0, y1, z0, z1):
    bmesh.ops.create_cube(bm_a, size=1.0, matrix=Matrix.Translation((AX + (x0 + x1) / 2, AY + (y0 + y1) / 2, AZ + (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))


def cilindro(x, y, z0, z1, r, seg=12):
    bmesh.ops.create_cone(bm_a, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=z1 - z0,
                          matrix=Matrix.Translation((AX + x, AY + y, AZ + (z0 + z1) / 2)))


ix, iy = LX / 2 - GR, LY / 2 - GR          # semi-dimensiones interiores
caja(-LX / 2, -ix, -LY / 2, LY / 2, -0.3, H_BOV + 1.0)          # muros de 1,2 m
caja(ix, LX / 2, -LY / 2, LY / 2, -0.3, H_BOV + 1.0)
caja(-ix, ix, -LY / 2, -iy, -0.3, H_BOV + 1.0)
caja(-ix, ix, iy, LY / 2, -0.3, H_BOV + 1.0)
caja(-ix, ix, -iy, iy, -0.3, 0.0)                                   # suelo (30 cm de argamasa)
filas_x = [-3.3, -1.1, 1.1, 3.3]
cols_y = [-iy / 2, 0.0, iy / 2]
for fx in filas_x:
    for cy in cols_y:
        cilindro(fx, cy, 0.0, H_CAP, 0.28)
        caja(fx - 0.38, fx + 0.38, cy - 0.38, cy + 0.38, H_CAP, H_CAP + 0.3)      # capitel-imposta
    # arquería: pilares-pared en los extremos y dintel con intradós de herradura aproximado (tres cuerpos escalonados)
    for tramo in ((-iy, cols_y[0]), (cols_y[0], cols_y[1]), (cols_y[1], cols_y[2]), (cols_y[2], iy)):
        y0, y1 = tramo
        n = 14
        for k in range(n):                                          # arco en segmentos: de medio punto peraltado
            t0, t1 = k / n, (k + 1) / n
            def rz(t):
                return H_CAP + 0.3 + 0.55 * math.sin(t * math.pi)
            ya, yb = y0 + (y1 - y0) * t0, y0 + (y1 - y0) * t1
            za = rz((t0 + t1) / 2)
            caja(fx - 0.3, fx + 0.3, ya, yb, za, H_BOV + 0.2)
# bovedas de canon sobre cada nave (eje a lo largo de Y), de 2,20 m
for cx in (-4.4, -2.2, 0.0, 2.2, 4.4):
    n = 10
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        x0, x1 = cx - 1.1 * math.cos(a0), cx - 1.1 * math.cos(a1)
        z0, z1 = H_CAP + 0.3 + 1.1 * math.sin(a0) * 0.9, H_CAP + 0.3 + 1.1 * math.sin(a1) * 0.9
        caja(min(x0, x1), max(x0, x1), -iy, iy, min(z0, z1), H_BOV + 0.2)
bmesh.ops.recalc_face_normals(bm_a, faces=bm_a.faces)
objeto("Aljibe_provisional", bm_a, [M_ALJ])

# --- luz y cámaras, y guardado
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 3.5
so = bpy.data.objects.new("sol", sol)
so.rotation_euler = (math.radians(50), 0, math.radians(35))
sc.collection.objects.link(so)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
sc.render.resolution_x, sc.render.resolution_y = 1280, 800
sc.render.engine = "BLENDER_EEVEE"


def foto(nombre, pos, mira, lente=35):
    cam = bpy.data.objects.new(nombre, bpy.data.cameras.new(nombre))
    cam.data.lens = lente
    cam.data.clip_end = 600
    cam.location = pos
    cam.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)


(RAIZ / "renders").mkdir(exist_ok=True)
(RAIZ / "blender").mkdir(exist_ok=True)
zt = zc(float(np.nanmax(cub[hay]))) - 3
foto("ve01_aerea_sur", (-5, -75, zt + 38), (0, 0, zt - 4), 40)
foto("ve01_aerea_noroeste", (-70, 60, zt + 35), (0, 0, zt - 4), 40)
foto("ve01_aljibe", (4.9, -30 - 3.3, 1.7), (-2.5, -30 + 2.0, 2.4), 16)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "veletas_v1.blend"))
