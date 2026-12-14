"""Exporta a Unity la malla V6 de «Malla ciudad antigua» con las siete zonas del piloto.

Ejecutar con Blender 5.3 sobre el piloto (no lo guarda ni lo modifica):
  blender -b "Malla ciudad antigua/Santa Maria piloto/QAZRIX_Piloto_v6_siete_zonas.blend" -P Tools/Art/malla_v6/export_v6.py

Todo sale de las mallas tal cual: terreno y rio de V6, edificios y muralla de V6 (con los recortes y huecos del piloto)
y las siete zonas detalladas. Coordenadas Unity de Z01 = (x_v6 + 6, z_v6 - 40, y_v6 - 102).
"""
import bpy, bmesh, json, math, shutil
import numpy as np
from collections import defaultdict
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plantas_plano import PLANTAS, PIEZAS, meter_dentro, CRISTO_C, CRISTO_T, CRISTO_CORTE, RING, PUERTAS, MEDIO_VANO, FUERA_DE_PLANTA, SALIDAS
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

QAZRIX = Path(__file__).resolve().parents[3]
OBJ = QAZRIX / "Malla ciudad antigua" / "Malla V6 - completa" / "Caceres.obj"
ARTE = QAZRIX / "Assets" / "_Qazrix" / "Art" / "Environment" / "V6"
TEX = ARTE / "Textures"
DATOS = QAZRIX / "Assets" / "_Qazrix" / "Data" / "Zones" / "Z01"
DX, DY, DZ = 6.0, -102.0, -40.0                  # (este, norte, cota) de la V6 al origen de Z01
ZONAS = ("Concatedral_detallada", "SanJorge_plaza", "Arco_Estrella", "Torre_Sande",
         "Golfines_Abajo", "Golfines_Arriba", "Palacio_Carvajal")
RECORTE = (-60.0, 240.0, -72.0, 263.0)           # terreno del piloto: lo que falta ahi dentro lo quitaron las zonas
TEX.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- V6 completa
V, objetos, actual = [], {}, None
for linea in open(OBJ, encoding="utf-8"):
    p = linea.split()
    if not p:
        continue
    if p[0] == "o":
        actual = objetos[p[1]] = {"mat": "", "caras": []}
    elif p[0] == "v":
        V.append(Vector((float(p[1]), float(p[2]), float(p[3]))))
    elif p[0] == "usemtl":
        actual["mat"] = p[1]
    elif p[0] == "f":
        actual["caras"].append([int(t.split("/")[0]) - 1 for t in p[1:]])


def del_obj(nombre):
    o = objetos[nombre]
    ids = sorted({i for f in o["caras"] for i in f})
    mapa = {i: n for n, i in enumerate(ids)}
    return [V[i].copy() for i in ids], [[mapa[i] for i in f] for f in o["caras"]]


piloto = {}
for col in ("Edificios", "Muralla"):
    for o in bpy.data.collections[col].objects:
        mw = o.matrix_world
        piloto[o.name] = ([mw @ v.co for v in o.data.vertices], [list(p.vertices) for p in o.data.polygons])

volumenes, quitados = [], 0
for nombre, o in objetos.items():
    if o["mat"] in ("Terreno", "Agua"):
        continue
    if nombre in piloto:
        verts, caras = piloto[nombre]
    else:
        verts, caras = del_obj(nombre)
        cx = (min(v.x for v in verts) + max(v.x for v in verts)) / 2
        cy = (min(v.y for v in verts) + max(v.y for v in verts)) / 2
        if RECORTE[0] <= cx <= RECORTE[1] and RECORTE[2] <= cy <= RECORTE[3]:
            quitados += 1
            continue
    if nombre not in FUERA_DE_PLANTA:
        volumenes.append((nombre, o["mat"] == "Muralla", verts, caras))

# Torres ajustadas al plano: sus piezas macizas se meten dentro de la planta nueva (siguen contando para el juego).
de_torre = {pieza: PLANTAS[torre] for torre, piezas in PIEZAS.items() for pieza in piezas}
for nombre, muro, verts, caras in volumenes:
    if nombre in de_torre:
        for q in verts:
            q.x, q.y = meter_dentro(q.x, q.y, de_torre[nombre])

# ---------------------------------------------------------------- recorte bajo los edificios singulares
tv, tc = del_obj(next(n for n, o in objetos.items() if o["mat"] == "Terreno"))
suelo = BVHTree.FromPolygons(tv, tc)


def cota_suelo(x, y):
    hit = suelo.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))[0]
    return hit.z if hit else 0.0


# ---------------------------------------------------------------- cortina
# El lienzo se levanta aqui sobre el eje de plantas_plano.RING (sustituye al volumen del levantamiento), 2,1 m de grueso y de
# 0,25 m bajo el suelo a 6,75 m sobre el. Se corta en las puertas y donde la zona del Arco de la Estrella trae su muralla.
def eje_cortina(paso=1.5):
    P = [Vector(p) for p in RING[:-1]]
    pts = []
    for i, a in enumerate(P):
        b = P[(i + 1) % len(P)]
        n = max(1, int(math.ceil((b - a).length / paso)))
        pts += [a.lerp(b, k / n) for k in range(n)]
    return pts


def tramos_cortina():
    pts = eje_cortina()
    abierto = [any((q - Vector(p)).length < MEDIO_VANO for p in PUERTAS) or (136.5 < q.y < 183 and 20 < q.x < 60) for q in pts]
    inicio = next(i for i, v in enumerate(abierto) if v)
    tramos, actual = [], []
    for k in range(1, len(pts) + 1):
        i = (inicio + k) % len(pts)
        if abierto[i]:
            if len(actual) > 1:
                tramos.append(actual)
            actual = []
        else:
            actual.append(i)
    return pts, tramos


def volumen_cortina(pts, indices):
    verts, caras = [], []
    for i in indices:
        q = pts[i]
        t = (pts[(i + 1) % len(pts)] - pts[i - 1]).normalized()
        n = Vector((-t.y, t.x)) * 1.05
        z = cota_suelo(q.x, q.y)
        for lado, cota in ((1, z - 0.25), (-1, z - 0.25), (-1, z + 6.75), (1, z + 6.75)):
            verts.append(Vector((q.x + n.x * lado, q.y + n.y * lado, cota)))
    for k in range(len(indices) - 1):
        a, b = 4 * k, 4 * k + 4
        for j in range(4):
            caras.append([a + j, b + j, b + (j + 1) % 4, a + (j + 1) % 4])
    u = len(verts) - 4
    caras += [[0, 1, 2, 3], [u + 3, u + 2, u + 1, u]]
    # la tapa de arriba tiene que mirar hacia arriba (de ella sale la huella)
    p = [verts[i] for i in caras[2]]
    if (p[1] - p[0]).cross(p[2] - p[0]).z < 0:
        caras = [f[::-1] for f in caras]
    return verts, caras


_pts, _tramos = tramos_cortina()
_nuevos = [("Muralla_Cortina_Hipotesis" + ("" if k == 0 else f"_{k}"), True, *volumen_cortina(_pts, tr)) for k, tr in enumerate(_tramos)]
_donde = next(i for i, v in enumerate(volumenes) if "Cortina" in v[0])
volumenes = [v for v in volumenes if "Cortina" not in v[0]]
volumenes.insert(_donde, _nuevos[0])
volumenes += _nuevos[1:]                                      # al final: no mueve los indices de los demas
print("CORTINA: tramos", len(_tramos))


def celdas_de_zonas(lado):
    """Celdas (en coordenadas V6) con algo de las zonas a mas de 2 m sobre el terreno."""
    ocupadas, piso = set(), {}
    for zona in ZONAS:
        for o in bpy.data.collections[zona].all_objects:
            if o.type != "MESH" or "hiedra" in o.name:
                continue
            mw = o.matrix_world
            o.data.calc_loop_triangles()
            W = [mw @ v.co for v in o.data.vertices]
            for t in o.data.loop_triangles:
                a, b, c = (W[i] for i in t.vertices)
                n = min(200, max(1, int(max((a - b).length, (b - c).length, (c - a).length) / (lado * 0.5))))
                for i in range(n + 1):
                    for j in range(n + 1 - i):
                        q = a + (b - a) * (i / n) + (c - a) * (j / n)
                        celda = (math.floor(q.x / lado), math.floor(q.y / lado))
                        if celda in ocupadas:
                            continue
                        if celda not in piso:
                            piso[celda] = cota_suelo((celda[0] + 0.5) * lado, (celda[1] + 0.5) * lado)
                        if q.z > piso[celda] + 2.0:
                            ocupadas.add(celda)
    return ocupadas


# ---------------------------------------------------------------- edificios de Design/ que se suman como zonas (2026-12-11)
# Palacio de las Veletas e iglesias de San Pablo y San Mateo: se anexan de sus .blend (origen en su punto UTM, X este, Y norte).
# Quedan como zonas mas (recortan los volumenes de debajo, llevan colisionador y salen en V6_Zonas.fbx) y se apoyan en el terreno V6.
UTM_Z01 = (726094.0, 4372732.0)                     # UTM29N (E, N) del origen de Z01
EXTRAS = (
    ("Palacio_Veletas", "VE", QAZRIX / "Design" / "Caceres_Digital_Veletas", "veletas_v2.blend", (726199.6, 4372540.8),
     ("Veletas_Cubierta", "Veletas_Muros", "Fachada_arco", "Fachada_blanco", "Fachada_emp", "Fachada_escudo", "Fachada_hierro",
      "Fachada_hueco", "Fachada_ladrillo", "Fachada_madera", "Fachada_piedra", "Fachada_verde"), "Veletas_Suelo"),
    ("Iglesia_San_Pablo", "SP", QAZRIX / "Design" / "Caceres_Digital_San_Pablo", "iglesia_v1.blend", (726163.5, 4372544.0),
     ("Iglesia_bronce", "Iglesia_hueco", "Iglesia_madera", "Iglesia_muro", "Iglesia_sillar", "Iglesia_teja"), "Iglesia_suelo"),
    ("Iglesia_San_Mateo", "SM", QAZRIX / "Design" / "Caceres_Digital_San_Mateo", "san_mateo_v1.blend", (726132.0, 4372574.0),
     ("Mateo_sillar", "Mateo_muro", "Mateo_granito", "Mateo_teja", "Mateo_madera", "Mateo_hueco", "Mateo_reloj", "Mateo_hierro"),
     "Mateo_suelo"),
    ("Palacio_Ciguenas", "CG", QAZRIX / "Design" / "Caceres_Digital_Ciguenas", "ciguenas_v1.blend", (726132.0, 4372574.0),
     ("Cigue_sillar", "Cigue_muro", "Cigue_granito", "Cigue_teja", "Cigue_madera", "Cigue_hueco", "Cigue_hierro"),
     "Cigue_suelo"),
    ("Palacio_Mayoralgo", "MY", QAZRIX / "Design" / "Caceres_Digital_Mayoralgo", "mayoralgo_v1.blend", (726175.1, 4372727.5),
     ("Mayor_sillar", "Mayor_muro", "Mayor_granito", "Mayor_teja", "Mayor_madera", "Mayor_hueco", "Mayor_hierro"),
     "Mayor_suelo"),
    ("Torre_Espaderos", "TE", QAZRIX / "Design" / "Caceres_Digital_Espaderos", "espaderos_v1.blend", (726233.5, 4372811.4),
     ("Espad_sillar", "Espad_muro", "Espad_granito", "Espad_hueco"),
     "Espad_suelo"),
    ("Puerta_Coria", "PC", QAZRIX / "Design" / "Caceres_Digital_Puerta_Coria", "puerta_coria_v1.blend", (726238.5, 4372820.3),
     ("Coria_sillar", "Coria_muro", "Coria_granito", "Coria_teja", "Coria_madera", "Coria_hueco", "Coria_hierro", "Coria_ladrillo",
      "Coria_cal"),
     "Coria_suelo"),
    ("Convento_Jeronimas", "JE", QAZRIX / "Design" / "Caceres_Digital_Jeronimas", "jeronimas_v1.blend", (726040.2, 4372502.2),
     ("Jero_sillar", "Jero_muro", "Jero_granito", "Jero_teja", "Jero_madera", "Jero_hueco", "Jero_hierro"),
     "Jero_suelo"),
    ("Casa_Ovando_Saavedra", "OV", QAZRIX / "Design" / "Caceres_Digital_Ovando_Saavedra", "ovando_v1.blend", (726016.5, 4372662.5),
     ("Ovando_sillar", "Ovando_revoco", "Ovando_granito", "Ovando_teja", "Ovando_madera", "Ovando_hueco", "Ovando_hierro"),
     "Ovando_suelo"),
    ("Roca_Pozos", "RP", QAZRIX / "Design" / "Caceres_Digital_Pozos", "roca_v1.blend", (726290.0, 4372495.0),
     ("Roca_masa",), "Roca_suelo"),
)
for _zona, _pre, _carpeta, _fichero, _utm, _nombres, _suelo in EXTRAS:
    _ruta = _carpeta / "blender" / _fichero
    if not _ruta.exists():
        print("EXTRA: falta", _ruta)
        continue
    with bpy.data.libraries.load(str(_ruta), link=False) as (_o, _d):
        _d.objects = [n for n in _o.objects if n in _nombres or n == _suelo]
    col = bpy.data.collections.new(_zona)
    bpy.context.scene.collection.children.link(col)
    sx, sy = _utm[0] - UTM_Z01[0] - DX, _utm[1] - UTM_Z01[1] - DY      # punto del modelo en coordenadas V6
    mio = [o for o in _d.objects if o.name.split(".")[0] == _suelo]
    mio_suelo = BVHTree.FromPolygons([v.co.copy() for v in mio[0].data.vertices], [list(p.vertices) for p in mio[0].data.polygons])
    z_mio = mio_suelo.ray_cast(Vector((0, 0, 500.0)), Vector((0, 0, -1)))[0].z
    dz = cota_suelo(sx, sy) - z_mio
    print(f"EXTRA {_zona}: V6 ({sx:.1f}, {sy:.1f}), suelo V6 {cota_suelo(sx, sy):.2f}, suelo del modelo {z_mio:.2f}, desplazamiento {dz:.2f}")
    for o in _d.objects:
        if o.name.split(".")[0] == _suelo:
            bpy.data.objects.remove(o)
            continue
        col.objects.link(o)
        o.location = (sx, sy, dz)
        # Muros y cubierta de las Veletas son mallas abiertas con las caras en sentido mixto: Blender las dibuja por las dos caras,
        # Unity solo por una y salian huecos. Se les anade la copia con las caras vueltas (doble cara).
        if o.name.startswith(("Veletas_Cubierta", "Veletas_Muros")):
            bmd = bmesh.new()
            bmd.from_mesh(o.data)
            copia = bmesh.ops.duplicate(bmd, geom=list(bmd.faces))["geom"]
            bmesh.ops.reverse_faces(bmd, faces=[g for g in copia if isinstance(g, bmesh.types.BMFace)])
            bmd.to_mesh(o.data)
            bmd.free()
            print("EXTRA:", o.name, "a doble cara,", len(o.data.polygons), "caras")
        for m in o.data.materials:
            m.name = f"{_pre}_{m.name}"
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    n.image.filepath = str(_carpeta / "texturas" / Path(n.image.filepath).name)
    bpy.context.view_layer.update()
ZONAS = ZONAS + tuple(e[0] for e in EXTRAS if e[0] in bpy.data.collections)

LADO = 0.5
mascara = celdas_de_zonas(LADO)


def ampliar(celdas, r):
    for _ in range(r):
        celdas = celdas | {(x + i, y + j) for x, y in celdas for i in (-1, 0, 1) for j in (-1, 0, 1)}
    return celdas


# Se cierran los entrantes de hasta 6 m (entre contrafuertes) para que no queden dientes, y se deja 0,5 m de margen.
ancha = ampliar(mascara, 6)
fuera = {(x + i, y + j) for x, y in ancha for i in (-1, 0, 1) for j in (-1, 0, 1)} - ancha
mascara = (ancha - ampliar(fuera, 6)) | ampliar(mascara, 1)

# Los patios y huecos interiores pequenos (< 150 m2) tambien son del edificio.
x0, x1 = min(c[0] for c in mascara) - 1, max(c[0] for c in mascara) + 1
y0, y1 = min(c[1] for c in mascara) - 1, max(c[1] for c in mascara) + 1
vistas = set()
for x in range(x0, x1 + 1):
    for y in range(y0, y1 + 1):
        if (x, y) in mascara or (x, y) in vistas:
            continue
        grupo, pila, abierto = [], [(x, y)], False
        vistas.add((x, y))
        while pila:
            a, b = pila.pop()
            grupo.append((a, b))
            for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if not (x0 <= c <= x1 and y0 <= d <= y1):
                    abierto = True
                elif (c, d) not in mascara and (c, d) not in vistas:
                    vistas.add((c, d))
                    pila.append((c, d))
        if not abierto and len(grupo) * LADO * LADO < 150.0:
            mascara.update(grupo)


def simplificar(pts, tol):
    if len(pts) < 3:
        return pts
    a, b = Vector(pts[0]), Vector(pts[-1])
    ab = b - a
    mejor, donde = -1.0, 0
    for i in range(1, len(pts) - 1):
        q = Vector(pts[i]) - a
        t = max(0.0, min(1.0, q.dot(ab) / ab.length_squared)) if ab.length_squared else 0.0
        d = (q - ab * t).length
        if d > mejor:
            mejor, donde = d, i
    if mejor <= tol:
        return [pts[0], pts[-1]]
    return simplificar(pts[:donde + 1], tol)[:-1] + simplificar(pts[donde:], tol)


def contornos(celdas):
    sig = defaultdict(list)
    for x, y in celdas:
        for vecina, a, b in (((x, y - 1), (x, y), (x + 1, y)), ((x + 1, y), (x + 1, y), (x + 1, y + 1)),
                             ((x, y + 1), (x + 1, y + 1), (x, y + 1)), ((x - 1, y), (x, y + 1), (x, y))):
            if vecina not in celdas:
                sig[a].append(b)
    lazos = []
    while sig:
        a = inicio = next(iter(sig))
        lazo = []
        while a in sig:
            lazo.append((a[0] * LADO, a[1] * LADO))
            b = sig[a].pop()
            if not sig[a]:
                del sig[a]
            a = b
            if a == inicio:
                break
        if len(lazo) < 4:
            continue
        lejos = max(range(len(lazo)), key=lambda i: (Vector(lazo[i]) - Vector(lazo[0])).length_squared)
        l = simplificar(lazo[:lejos + 1], 1.1)[:-1] + simplificar(lazo[lejos:] + lazo[:1], 1.1)[:-1]
        if len(l) >= 3:
            lazos.append(l)
    return lazos


corte = [(l, min(p[0] for p in l), max(p[0] for p in l), min(p[1] for p in l), max(p[1] for p in l))
         for l in contornos(mascara)]


def cruces(x, y, lazo):
    n = 0
    for k in range(len(lazo)):
        (ax, ay), (bx, by) = lazo[k], lazo[(k + 1) % len(lazo)]
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            n += 1
    return n


def recortar(nombre, verts, caras):
    """El volumen (un prisma) menos la huella de las zonas. None si no la toca; si la toca, los trozos que quedan."""
    xa, xb = min(v.x for v in verts), max(v.x for v in verts)
    ya, yb = min(v.y for v in verts), max(v.y for v in verts)
    cerca = [c for c in corte if c[1] <= xb and c[2] >= xa and c[3] <= yb and c[4] >= ya]
    if not cerca:
        return None
    base, cota = min(v.z for v in verts), max(v.z for v in verts)
    # Huella: aristas de borde de las caras horizontales de arriba.
    aristas = defaultdict(int)
    for f in caras:
        if all(verts[i].z > cota - 0.05 for i in f):
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                aristas[(min(a, b), max(a, b))] += 1
    borde = [((verts[a].x, verts[a].y), (verts[b].x, verts[b].y)) for (a, b), n in aristas.items() if n == 1]
    if not borde:
        return None

    def dentro_huella(x, y):
        return sum(1 for (ax, ay), (bx, by) in borde if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax)) % 2 == 1

    puntos, segmentos = [], []
    for a, b in borde:
        segmentos.append((len(puntos), len(puntos) + 1))
        puntos += [Vector(a), Vector(b)]
    for l, *_ in cerca:
        n = len(puntos)
        puntos += [Vector(q) for q in l]
        segmentos += [(n + k, n + (k + 1) % len(l)) for k in range(len(l))]
    pv, _, pf, *_ = delaunay_2d_cdt(puntos, segmentos, [], 0, 1e-4)
    quedan, quitado, total = [], 0.0, 0.0
    for f in pf:
        a, b, c = (pv[i] for i in f)
        area = (b - a).cross(c - a) * 0.5
        cx, cy = (a.x + b.x + c.x) / 3, (a.y + b.y + c.y) / 3
        if abs(area) < 1e-6 or not dentro_huella(cx, cy):
            continue
        total += abs(area)
        if sum(cruces(cx, cy, l) for l, xl, xr, yl, yr in cerca if xl <= cx <= xr and yl <= cy <= yr) % 2:
            quitado += abs(area)
        else:
            quedan.append(list(f) if area > 0 else list(f)[::-1])
    if quitado < 1.0:
        return None
    if total - quitado < 0.25 * total:
        return []
    # Trozos conexos.
    de_arista = {}
    for n, f in enumerate(quedan):
        for k in range(3):
            de_arista[(f[k], f[(k + 1) % 3])] = n
    hechos, trozos = set(), []
    for n in range(len(quedan)):
        if n in hechos:
            continue
        grupo, pila = [], [n]
        hechos.add(n)
        while pila:
            m = pila.pop()
            grupo.append(quedan[m])
            f = quedan[m]
            for k in range(3):
                otro = de_arista.get((f[(k + 1) % 3], f[k]))
                if otro is not None and otro not in hechos:
                    hechos.add(otro)
                    pila.append(otro)
        area = sum(abs((pv[f[1]] - pv[f[0]]).cross(pv[f[2]] - pv[f[0]])) * 0.5 for f in grupo)
        libres = [(f[k], f[(k + 1) % 3]) for f in grupo for k in range(3)]
        juntos = set(libres)
        libres = [(a, b) for a, b in libres if (b, a) not in juntos]
        perimetro = sum((pv[b] - pv[a]).length for a, b in libres)
        if area < 12.0 or 2 * area / perimetro < 1.2:      # esquirlas y laminas: fuera
            continue
        usados = sorted({i for f in grupo for i in f})
        mapa = {i: k for k, i in enumerate(usados)}
        m = len(usados)
        nv = [Vector((pv[i].x, pv[i].y, cota)) for i in usados] + [Vector((pv[i].x, pv[i].y, base)) for i in usados]
        nc = [[mapa[i] for i in f] for f in grupo]
        nc += [[mapa[b], mapa[a], mapa[a] + m, mapa[b] + m] for a, b in libres]
        trozos.append((nv, nc))
    return trozos


# Torres de la muralla (murallas_1229.py): los edificios tambien se recortan bajo ellas.
TORRES = QAZRIX / "Reports" / "QA" / "murallas_1229" / "huellas_torres.json"
if TORRES.exists():
    for lazo in json.load(open(TORRES)):
        corte.append(([tuple(q) for q in lazo], min(q[0] for q in lazo), max(q[0] for q in lazo),
                      min(q[1] for q in lazo), max(q[1] for q in lazo)))
    print("TORRES: huellas de torre anadidas al recorte:", len(corte))

# Salidas de las puertas hasta la calle.
for linea in SALIDAS:
    for a, b in zip(linea, linea[1:]):
        a, b = Vector(a), Vector(b)
        t = (b - a).normalized()
        n = Vector((-t.y, t.x)) * 1.5
        lazo = [tuple(q) for q in (a - t * 1.2 + n, a - t * 1.2 - n, b + t * 1.2 - n, b + t * 1.2 + n)]
        corte.append((lazo, min(q[0] for q in lazo), max(q[0] for q in lazo), min(q[1] for q in lazo), max(q[1] for q in lazo)))

# Tampoco puede haber edificios atravesados por el lienzo.
_eje = eje_cortina(4.0)
for i, a in enumerate(_eje):
    b = _eje[(i + 1) % len(_eje)]
    t = (b - a).normalized()
    n = Vector((-t.y, t.x)) * 1.5
    lazo = [tuple(q) for q in (a - t * 0.3 + n, a - t * 0.3 - n, b + t * 0.3 - n, b + t * 0.3 + n)]
    corte.append((lazo, min(q[0] for q in lazo), max(q[0] for q in lazo), min(q[1] for q in lazo), max(q[1] for q in lazo)))

cerca3, cerca8 = ampliar(mascara, 6), ampliar(mascara, 16)

# Recinto de cada zona (suelo incluido): dentro, cualquier volumen diminuto sobra.
recintos = []
for zona in ZONAS:
    W = [o.matrix_world @ v.co for o in bpy.data.collections[zona].all_objects if o.type == "MESH" for v in o.data.vertices]
    recintos.append((min(v.x for v in W), max(v.x for v in W), min(v.y for v in W), max(v.y for v in W)))


def resto(verts, caras):
    """Laminas y migajas que dejaron recortes anteriores junto a los edificios singulares."""
    area, aristas = 0.0, defaultdict(int)
    for f in caras:
        p = [verts[i] for i in f]
        n = Vector((0, 0, 0))
        for k in range(len(p)):
            n += p[k].cross(p[(k + 1) % len(p)])
        if n.length > 1e-9 and n.z / n.length > 0.99:
            area += n.z * 0.5
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                aristas[(min(a, b), max(a, b))] += 1
    perimetro = sum((verts[a].xy - verts[b].xy).length for (a, b), n in aristas.items() if n == 1)
    celdas = [(math.floor(v.x / LADO), math.floor(v.y / LADO)) for v in verts]
    fino = area < 12.0 or (perimetro > 0 and 2 * area / perimetro < 1.2)
    suelta = area < 8.0 and any(xa <= v.x <= xb and ya <= v.y <= yb for v in verts for xa, xb, ya, yb in recintos)
    return suelta or (fino and any(c in cerca3 for c in celdas)) or (area < 12.0 and any(c in cerca8 for c in celdas))


# Fuera los edificios que chocan con la muralla (lienzo, torres o brazos) o quedan fuera del recinto (peticion de Jorge,
# 2026-12-10). Se mira la planta original, antes de recortar: no vale quedarse con el trozo de dentro.
_lienzo = [(Vector(a), Vector(b)) for a, b in zip(RING, RING[1:])]
_torres = [[tuple(q) for q in lazo] for lazo in json.load(open(TORRES))] if TORRES.exists() else []


def _en_poligono(x, y, lazo):
    dentro = False
    for i, (ax, ay) in enumerate(lazo):
        bx, by = lazo[(i + 1) % len(lazo)]
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            dentro = not dentro
    return dentro


def _sobra(verts, caras):
    for f in caras:
        for k in range(len(f)):
            a, b = verts[f[k]].xy, verts[f[(k + 1) % len(f)]].xy
            n = max(1, int((b - a).length / 0.4))
            for i in range(n):
                q = a.lerp(b, i / n)
                if not _en_poligono(q.x, q.y, RING[:-1]) or any(_en_poligono(q.x, q.y, t) for t in _torres):
                    return True
                for u, v in _lienzo:
                    uv = v - u
                    w = max(0.0, min(1.0, (q - u).dot(uv) / uv.length_squared))
                    if (q - u - uv * w).length < 1.05:
                        return True
    return False


_antes = len(volumenes)
volumenes = [v for v in volumenes if v[1] or not _sobra(v[2], v[3])]
print("FUERA O EN COLISION: edificios quitados", _antes - len(volumenes))

recortados, eliminados, resultado = 0, 0, []
for nombre, muro, verts, caras in volumenes:
    if not muro and resto(verts, caras):
        eliminados += 1
        continue
    trozos = None if muro else recortar(nombre, verts, caras)
    if trozos is None:
        resultado.append((nombre, muro, verts, caras))
    elif not trozos:
        eliminados += 1
    else:
        recortados += 1
        for k, (v, c) in enumerate(trozos):
            resultado.append((nombre if k == 0 else f"{nombre}_{k}", muro, v, c))


def planta(verts, caras):
    """Superficie en planta y aristas (en 2D) de un volumen."""
    area, lados = 0.0, []
    for f in caras:
        p = [verts[i].xy for i in f]
        a = sum(p[k].cross(p[(k + 1) % len(p)]) for k in range(len(p))) * 0.5
        if a > 0 and max(verts[i].z for i in f) - min(verts[i].z for i in f) < 0.05:
            area += a
        lados += [(p[k], p[(k + 1) % len(p)]) for k in range(len(p))]
    return area, lados


def separacion(puntos, lados):
    mejor = 1e9
    for q in puntos:
        for a, b in lados:
            ab = b - a
            t = max(0.0, min(1.0, (q - a).dot(ab) / ab.length_squared)) if ab.length_squared else 0.0
            mejor = min(mejor, (q - a - ab * t).length)
    return mejor


# Casetas sueltas en mitad de una zona (plazas y patios): sobran.
plantas = [(planta(v, c), (min(q.x for q in v), max(q.x for q in v), min(q.y for q in v), max(q.y for q in v)))
           for _, _, v, c in resultado]
sueltas = set()
for n, (nombre, muro, verts, caras) in enumerate(resultado):
    (area, _), (x0v, x1v, y0v, y1v) = plantas[n]
    if muro or area >= 40.0 or not any(xa <= x0v and x1v <= xb and ya <= y0v and y1v <= yb for xa, xb, ya, yb in recintos):
        continue
    puntos = [v.xy for v in verts]
    if all(separacion(puntos, plantas[m][0][1]) > 2.0 for m, (_, (a, b, c, d)) in enumerate(plantas)
           if m != n and a < x1v + 2 and b > x0v - 2 and c < y1v + 2 and d > y0v - 2):
        sueltas.add(n)
volumenes = [v for n, v in enumerate(resultado) if n not in sueltas]
print("SUELTAS fuera:", len(sueltas), [resultado[n][0] for n in sorted(sueltas)])
print("RECORTE: volumenes recortados", recortados, "eliminados", eliminados)

salida = bpy.data.collections.new("SALIDA")
bpy.context.scene.collection.children.link(salida)
D = Vector((DX, DY, DZ))


def malla(nombre, verts, caras, material):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([v + D for v in verts], [], caras)
    me.update()
    o = bpy.data.objects.new(nombre, me)
    o.name = nombre
    me.materials.append(material)
    salida.objects.link(o)
    return o


def material_v6(nombre):
    return bpy.data.materials.get(nombre) or bpy.data.materials.new(nombre)


def exportar(objs, fichero):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(ARTE / fichero), use_selection=True, object_types={"MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", global_scale=1.0,
        axis_forward="-Z", axis_up="Y", use_space_transform=True, bake_space_transform=True,
        mesh_smooth_type="FACE", use_tspace=False, path_mode="STRIP", embed_textures=False,
        add_leaf_bones=False, bake_anim=False, use_custom_props=False)


exportar([malla("V6_terreno", tv, tc, material_v6("V6_terreno"))], "V6_Terreno.fbx")
av, ac = del_obj(next(n for n, o in objetos.items() if o["mat"] == "Agua"))
exportar([malla("V6_agua", av, ac, material_v6("V6_agua"))], "V6_Agua.fbx")

mat_ed, mat_mu = material_v6("V6_edificio"), material_v6("V6_muralla")
exportar([malla(n, v, c, mat_ed) for n, muro, v, c in volumenes if not muro], "V6_Edificios.fbx")
def abrir_cristo(verts, caras):
    """El cuerpo del lienzo sin el tramo del Arco del Cristo (el paso lo levanta murallas_1229.py). Las huellas no cambian."""
    c, t = Vector((CRISTO_C[0], CRISTO_C[1], 0.0)), Vector((CRISTO_T[0], CRISTO_T[1], 0.0)).normalized()
    cerca = lambda q: (q.xy - c.xy).length < 9.0
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in verts]
    for f in caras:
        bm.faces.new([bv[i] for i in f])
    for lado in CRISTO_CORTE:
        geom = [f for f in bm.faces if any(cerca(v.co) for v in f.verts)]
        geom += list({e for f in geom for e in f.edges}) + list({v for f in geom for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=c + t * lado, plane_no=t)
    fuera = [f for f in bm.faces if cerca(f.calc_center_median()) and CRISTO_CORTE[0] < (f.calc_center_median() - c).dot(t) < CRISTO_CORTE[1]]
    bmesh.ops.delete(bm, geom=fuera, context="FACES")
    bm.verts.index_update()
    nv, nc = [v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces]
    print("CRISTO: caras quitadas del lienzo", len(fuera))
    bm.free()
    return nv, nc


# Muralla_127_1 es el bloque que tapaba el Arco del Cristo.
exportar([malla(n, *(abrir_cristo(v, c) if "Cortina" in n else (v, c)), mat_mu)
          for n, muro, v, c in volumenes if muro and n != "Muralla_127_1"], "V6_Muralla.fbx")


# ---------------------------------------------------------------- huellas (para la logica del juego)
def huella(verts, caras, minimo_z):
    """Contornos y triangulos de las caras de arriba, en (x, z) de Unity; exterior antihorario."""
    arriba, cota = [], -1e9
    for f in caras:
        p = [verts[i] for i in f]
        n = Vector((0, 0, 0))
        for k in range(len(p)):
            n += p[k].cross(p[(k + 1) % len(p)])
        if n.length > 1e-9 and n.z / n.length > minimo_z:
            arriba.append(f)
            cota = max(cota, max(q.z for q in p))
    if not arriba:
        return None
    bordes = defaultdict(int)
    for f in arriba:
        for k in range(len(f)):
            bordes[(f[k], f[(k + 1) % len(f)])] += 1
    siguiente = defaultdict(list)
    for (a, b), _ in list(bordes.items()):
        if (b, a) not in bordes:
            siguiente[a].append(b)
    lazos = []
    while siguiente:
        a = inicio = next(iter(siguiente))
        lazo = []
        while a in siguiente:
            lazo.append(a)
            b = siguiente[a].pop()
            if not siguiente[a]:
                del siguiente[a]
            a = b
            if a == inicio:
                break
        if len(lazo) >= 3:
            lazos.append([(verts[i].x + DX, verts[i].y + DY) for i in lazo])
    if not lazos:
        return None

    def area(l):
        return 0.5 * sum(l[k][0] * l[(k + 1) % len(l)][1] - l[(k + 1) % len(l)][0] * l[k][1] for k in range(len(l)))

    lazos.sort(key=lambda l: -abs(area(l)))
    if area(lazos[0]) < 0:
        lazos[0].reverse()
    for l in lazos[1:]:
        if area(l) > 0:
            l.reverse()
    me = bpy.data.meshes.new("tmp")
    me.from_pydata(verts, [], arriba)
    me.calc_loop_triangles()
    xz = [c for v in me.vertices for c in (round(v.co.x + DX, 3), round(v.co.y + DY, 3))]
    tris = [i for t in me.loop_triangles for i in t.vertices]
    bpy.data.meshes.remove(me)
    ex = lazos[0]
    return {
        "roof": round(cota + DZ, 3), "area": round(sum(abs(area(l)) * (1 if k == 0 else -1) for k, l in enumerate(lazos)), 2),
        "cx": round(sum(p[0] for p in ex) / len(ex), 3), "cz": round(sum(p[1] for p in ex) / len(ex), 3),
        "loops": [{"p": [round(c, 3) for q in l for c in q]} for l in lazos], "xz": xz, "tris": tris,
    }


partes = []
for nombre, muro, verts, caras in volumenes:
    h = huella(verts, caras, 0.3 if muro else 0.99)
    if h:
        h.update(name=nombre, wall=muro)
        partes.append(h)

# Zonas detalladas: celdas de 1 m (en coordenadas Unity) ocupadas por algo que levanta mas de 2 m sobre el terreno.
ocupadas = {(math.floor((x + 0.5) * LADO + DX), math.floor((y + 0.5) * LADO + DY)) for x, y in celdas_de_zonas(LADO)}

xs = [v.x + DX for v in tv]
zs = [v.y + DY for v in tv]
json.dump({"westX": min(xs), "southZ": min(zs), "width": max(xs) - min(xs), "depth": max(zs) - min(zs),
           "parts": partes, "zoneCells": [c for celda in sorted(ocupadas) for c in celda]},
          open(DATOS / "z01_v6_huellas.json", "w"), separators=(",", ":"))


# ---------------------------------------------------------------- zonas detalladas
def srgb(c):
    return [round(12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055, 4) for x in c[:3]]


materiales, copiadas, escalas, escalas_uv = {}, {}, {}, {}


# Texturas extensas (texturas_grandes.py): metros que cubre cada una. La teja es la buena de Santa Maria.
GRANDES = Path(__file__).resolve().parent / "texturas"
CUBIERTAS = QAZRIX / "Design" / "Caceres_Digital_Santa_Maria" / "texturas" / "cubiertas"
SUSTITUTAS = {"silleria": (GRANDES / "silleria_grande", 12.8, 12.8), "mamposteria": (GRANDES / "mamposteria_grande", 12.8, 12.8),
              "granito": (GRANDES / "granito_grande", 12.8, 12.8), "enlosado": (GRANDES / "enlosado_grande", 12.8, 12.8),
              "cal": (GRANDES / "cal_grande", 12.8, 12.8), "teja": (CUBIERTAS / "teja_arabe", 3.84, 3.6)}
medias = {}


def sustituta(material, textura):
    if "talla" in material or "dovela" in material:
        return "granito"                              # piezas sueltas: sin juntas
    for clave, nombre in (("san_jorge_mamposteria", "mamposteria"), ("commons_mamp", "mamposteria"),
                          ("commons_torre", "mamposteria"), ("san_jorge_silleria", "silleria"),
                          ("commons_sillar", "silleria"), ("concatedral_silleria", "silleria"),
                          ("concatedral_granito", "granito"), ("san_jorge_granito_plaza", "enlosado"),
                          ("san_jorge_cal", "cal"), ("san_jorge_teja", "teja")):
        if clave in textura:
            return nombre
    return None


def media(ruta):
    if ruta not in medias:
        img = bpy.data.images.load(str(ruta), check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        medias[ruta] = px.reshape(-1, 4)[::7, :3].mean(axis=0)
    return medias[ruta]


def copiar(ruta):
    if ruta not in copiadas:
        copiadas[ruta] = f"{ruta.parent.name}_{ruta.name}"
        shutil.copyfile(ruta, TEX / copiadas[ruta])
    return copiadas[ruta]


def describir(m):
    if m.name in materiales:
        return materiales[m.name]
    d = {"name": m.name, "texture": "", "color": [1, 1, 1], "box": 0.0, "smooth": 0.08, "normal": ""}
    original = None
    nodos = m.node_tree.nodes if m.use_nodes else []
    bsdf = next((n for n in nodos if n.type == "BSDF_PRINCIPLED"), None)
    img = next((n for n in nodos if n.type == "TEX_IMAGE" and n.image), None)
    if img:
        ruta = Path(bpy.path.abspath(img.image.filepath)).resolve()
        if ruta.exists():
            original = ruta
            d["texture"] = f"{ruta.parent.name}_{ruta.name}"
        if img.projection == "BOX":
            mp = next((n for n in nodos if n.type == "MAPPING"), None)
            d["box"] = mp.inputs["Scale"].default_value[0] if mp else 1.0
        tinte = next((n for n in nodos if n.type == "VECT_MATH" and n.operation == "MULTIPLY"), None)
        if tinte:
            fijo = next((s for s in tinte.inputs[:2] if not s.is_linked), None)
            if fijo:
                d["color"] = [round(max(x, 0.0) ** (1 / 2.2), 4) for x in fijo.default_value[:3]]
    if not d["texture"]:
        base = bsdf.inputs["Base Color"] if bsdf else None
        if base and not base.is_linked:
            d["color"] = srgb(base.default_value)
        elif m.name == "SJ_bronce_patina":
            d["color"] = [0.38, 0.45, 0.39]
        elif base and any(abs(x - 0.8) > 0.01 for x in base.default_value[:3]):
            d["color"] = srgb(base.default_value)
        else:
            d["color"] = srgb(m.diffuse_color)
    if original:
        clave = sustituta(m.name, d["texture"])
        if clave:
            base, ancho, alto = SUSTITUTAS[clave]
            nueva = next(base.parent.glob(f"{base.name}_color.*"))
            # El tinte se recalcula para que cada edificio conserve su tono.
            d["color"] = [round(float(min(1.15, max(0.45, a * t / b))), 4)
                          for a, t, b in zip(media(original), d["color"], media(nueva))]
            d["texture"] = copiar(nueva)
            normal = next(base.parent.glob(f"{base.name}_normal.*"), None)
            if normal:
                d["normal"] = copiar(normal)
            if d["box"]:
                escalas[m.name] = (1.0 / ancho, 1.0 / alto)
            elif "concatedral_silleria" in original.name or original.name == "silleria_foto_color.png":
                escalas_uv[m.name] = (6.4 / ancho, 3.2 / alto)
            elif original.name == "granito_foto_color.png":
                escalas_uv[m.name] = (3.2 / ancho, 3.2 / alto)
        else:
            d["texture"] = copiar(original)
    materiales[m.name] = d
    return d


zonas = []
for zona in ZONAS:
    for o in list(bpy.data.collections[zona].all_objects):
        if o.type != "MESH" or not o.data.polygons:
            continue
        me = o.data.copy()
        mats = [describir(m) if m else None for m in me.materials]
        if any(d and d["box"] for d in mats):
            uv = me.uv_layers.active or me.uv_layers.new(name="UVMap")
            for p in me.polygons:
                d = mats[p.material_index] if p.material_index < len(mats) else None
                if not d or not d["box"]:
                    continue
                ax = max(range(3), key=lambda k: abs(p.normal[k]))
                i, j = ((1, 2), (0, 2), (0, 1))[ax]
                for li in p.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    su, sv = escalas.get(d["name"], (d["box"], d["box"]))
                    uv.data[li].uv = (co[i] * su, co[j] * sv)
        if me.uv_layers.active:
            for p in me.polygons:
                d = mats[p.material_index] if p.material_index < len(mats) else None
                if d and d["name"] in escalas_uv:
                    su, sv = escalas_uv[d["name"]]
                    for li in p.loop_indices:
                        c = me.uv_layers.active.data[li]
                        c.uv = (c.uv[0] * su, c.uv[1] * sv)
        mw = o.matrix_world.copy()
        me.transform(Matrix.Translation(D) @ mw)
        if mw.determinant() < 0:
            me.flip_normals()
        # Un solido cerrado con las caras hacia dentro (volumen negativo) Unity lo dibuja hueco: se le da la vuelta.
        bm = bmesh.new()
        bm.from_mesh(me)
        if bm.faces and all(len(e.link_faces) == 2 for e in bm.edges) and bm.calc_volume(signed=True) < -0.01:
            me.flip_normals()
            print("DEL REVES", zona, o.name)
        bm.free()
        nuevo = bpy.data.objects.new(f"{zona}__{o.name}", me)
        salida.objects.link(nuevo)
        zonas.append(nuevo)
exportar(zonas, "V6_Zonas.fbx")
json.dump({"materials": list(materiales.values())}, open(ARTE / "v6_materiales.json", "w"), indent=1)

print("V6 EXPORTADA: edificios", sum(not v[1] for v in volumenes), "muralla", sum(v[1] for v in volumenes),
      "quitados por zonas", quitados, "huellas", len(partes), "celdas de zonas", len(ocupadas),
      "piezas de zonas", len(zonas), "materiales", len(materiales), "texturas", len(copiadas))
