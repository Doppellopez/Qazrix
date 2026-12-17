"""Completa la muralla de la V6 (Caceres, 1229): almenas en toda la cortina, torres cuadradas del lienzo y torres albarranas.

Ejecutar con Blender 5.3, sin abrir ningun .blend (no toca nada de la malla V6 ni del piloto):
  blender -b -P Tools/Art/malla_v6/murallas_1229.py

Entrada: Malla ciudad antigua/Malla V6 - completa/Caceres.obj (terreno, edificios y muralla de la V6).
Salida: Assets/_Qazrix/Art/Environment/V6/V6_Muralla_Torres.fbx (mismo sistema de coordenadas que export_v6.py:
        Unity de Z01 = (x_v6 + 6, z_v6 - 40, y_v6 - 102)) y Reports/QA/murallas_1229/plan.json con los emplazamientos.

Criterio (a revisar con Jorge): la cortina es la hipotesis de la V4 (repair_wall.py) y no se mueve. Se anaden:
  - almenas a ambos lados de toda la cortina (1 m de largo, 0,55 de grueso, 1,1 de alto);
  - torres cuadradas del lienzo cada ~32 m, salvo donde el levantamiento ya trae torre o espigon;
  - torres albarranas: exentas, a ~11 m delante del lienzo, unidas a su adarve por un puente de un arco. Se eligen donde el
    levantamiento no trae ninguna torre exterior. Los emplazamientos son hipotesis de proyecto, no un dato historico.
"""
import bpy, bmesh, json, math, random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plantas_plano import PLANTAS, CRISTO_C, CRISTO_T, CRISTO_N, RING, BRAZOS, PUERTAS
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

QAZRIX = Path(__file__).resolve().parents[3]
OBJ = QAZRIX / "Malla ciudad antigua" / "Malla V6 - completa" / "Caceres.obj"
ARTE = QAZRIX / "Assets" / "_Qazrix" / "Art" / "Environment" / "V6"
PLAN = QAZRIX / "Reports" / "QA" / "murallas_1229"
D = Vector((6.0, -102.0, -40.0))

# Cortina: eje en plantas_plano.RING (V4 corregida con la planta de Almagro), anillo cerrado, 2,1 m de grueso y 7 m de alto.
WALL_BASE, WALL_H, WALL_W = -0.25, 7.0, 2.1       # como repair_wall.py: base = suelo - 0,25
TOP = WALL_BASE + WALL_H                           # cota del adarve sobre el suelo
TOWER_STEP, TOWER_W, TOWER_OUT, TOWER_IN, TOWER_UP = 32.0, 5.6, 3.8, 1.3, 3.2
# 2026-12-09: Jorge corrigio que las torres nuevas del lienzo y las albarranas eran inventadas (emplazamiento geometrico, sin fuente).
# Solo quedan las torres del levantamiento municipal; se ponen a False/0 y no se vuelven a activar sin una fuente por torre.
TORRES_NUEVAS = False
ALB_W, ALB_GAP, ALB_UP, ALB_COUNT = 6.4, 11.0, 5.8, 0
BRIDGE_W = 2.2

# ---------------------------------------------------------------- lectura de la V6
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


def bvh(nombres):
    verts, caras = [], []
    for n in nombres:
        v, c = del_obj(n)
        caras += [[i + len(verts) for i in f] for f in c]
        verts += v
    return BVHTree.FromPolygons(verts, caras)


terreno = bvh([n for n, o in objetos.items() if o["mat"] == "Terreno"])
edificios = bvh([n for n, o in objetos.items() if o["mat"] not in ("Terreno", "Agua", "Muralla")])


def suelo(x, y):
    hit = terreno.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))[0]
    return hit.z if hit else 0.0


def ocupado(x, y):
    """Hay un edificio de la V6 en (x, y) a mas de 1 m sobre el suelo."""
    hit = edificios.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))[0]
    return bool(hit) and hit.z > suelo(x, y) + 1.0


# Torres que ya trae el levantamiento: volumenes compactos (3,5-20 m de lado) y altos (>= 10 m) de muralla que no son la cortina.
torres_dato, torres_hull = [], []
for nombre, o in objetos.items():
    if o["mat"] != "Muralla" or "Cortina" in nombre:
        continue
    v, _ = del_obj(nombre)
    dx = max(q.x for q in v) - min(q.x for q in v)
    dy = max(q.y for q in v) - min(q.y for q in v)
    alto = max(q.z for q in v) - min(q.z for q in v)
    if alto >= 10.0 and 3.5 <= min(dx, dy) and max(dx, dy) <= 20.0:
        torres_dato.append(Vector(((max(q.x for q in v) + min(q.x for q in v)) / 2, (max(q.y for q in v) + min(q.y for q in v)) / 2)))
    if alto >= 8.0 and 3.5 <= min(dx, dy) and max(dx, dy) <= 20.0:
        torres_hull.append((nombre, v))

# ---------------------------------------------------------------- recorrido de la cortina
P = [Vector(p) for p in RING]
LONG = [0.0]
for a, b in zip(P, P[1:]):
    LONG.append(LONG[-1] + (b - a).length)
TOTAL = LONG[-1]
area = sum(a.x * b.y - b.x * a.y for a, b in zip(P, P[1:]))
SENT = 1.0 if area > 0 else -1.0                  # antihorario: la normal exterior es (ty, -tx)


def en(s):
    """Punto, tangente y normal exterior de la cortina a distancia s del origen."""
    s %= TOTAL
    for k in range(len(P) - 1):
        if LONG[k + 1] >= s:
            a, b = P[k], P[k + 1]
            t = (b - a).normalized()
            return a + t * (s - LONG[k]), t, Vector((t.y, -t.x)) * SENT
    return P[-1], (P[-1] - P[-2]).normalized(), Vector((0, 0))


def distancia_a(p, puntos):
    return min((p - q).length for q in puntos) if puntos else 1e9


# ---------------------------------------------------------------- constructores de volumen
class Malla:
    def __init__(self, nombre):
        self.nombre, self.v, self.f = nombre, [], []

    def caja(self, c, t, n, z0, z1, a, dentro, fuera):
        """Caja orientada: centro c, ancho total 2a a lo largo de t, de -dentro a +fuera a lo largo de n."""
        esq = [c + t * (-a) + n * (-dentro), c + t * a + n * (-dentro), c + t * a + n * fuera, c + t * (-a) + n * fuera]
        k = len(self.v)
        self.v += [Vector((q.x, q.y, z0)) for q in esq] + [Vector((q.x, q.y, z1)) for q in esq]
        self.f += [[k, k + 1, k + 2, k + 3], [k + 4, k + 5, k + 6, k + 7], [k, k + 1, k + 5, k + 4], [k + 1, k + 2, k + 6, k + 5],
                   [k + 2, k + 3, k + 7, k + 6], [k + 3, k, k + 4, k + 7]]

    def prisma(self, perfil, ancho, origen, u, w):
        """Extruye un perfil (u, z) a lo ancho (w): origen + u*d + z; d = direccion del perfil, w = direccion transversal."""
        tri = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in perfil]])
        k, m = len(self.v), len(perfil)
        for lado in (-ancho / 2, ancho / 2):
            for pu, pz in perfil:
                q = origen + u * pu + w * lado
                self.v.append(Vector((q.x, q.y, pz)))
        self.f += [[k + a, k + b, k + c] for a, b, c in tri] + [[k + m + c, k + m + b, k + m + a] for a, b, c in tri]
        self.f += [[k + i, k + (i + 1) % m, k + m + (i + 1) % m, k + m + i] for i in range(m)]


def casco(pts):
    """Casco convexo antihorario (Andrew) de una lista de Vector 2D."""
    p = sorted({(round(q.x, 3), round(q.y, 3)) for q in pts})
    if len(p) < 3:
        return []
    cruz = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    bajo, alto_ = [], []
    for q in p:
        while len(bajo) >= 2 and cruz(bajo[-2], bajo[-1], q) <= 0:
            bajo.pop()
        bajo.append(q)
    for q in reversed(p):
        while len(alto_) >= 2 and cruz(alto_[-2], alto_[-1], q) <= 0:
            alto_.pop()
        alto_.append(q)
    return [Vector(q) for q in bajo[:-1] + alto_[:-1]]


def poligono_puntos(h, crece):
    n = len(h)
    pts = []
    for i in range(n):
        a, b, c = h[i - 1], h[i], h[(i + 1) % n]
        n1 = Vector(((b - a).y, -(b - a).x)).normalized()
        n2 = Vector(((c - b).y, -(c - b).x)).normalized()
        bis = n1 + n2
        q = b + bis * (crece / max(0.3, bis.length_squared / 2.0))
        pts.append([round(q.x, 2), round(q.y, 2)])
    return pts


def poligono(m, h, z0, z1, crece=0.0):
    """Prisma sobre el casco h (antihorario), con tapa y fondo; crece = desplazamiento hacia fuera de las caras."""
    n = len(h)
    pts = []
    for i in range(n):
        a, b, c = h[i - 1], h[i], h[(i + 1) % n]
        n1 = Vector(((b - a).y, -(b - a).x)).normalized()
        n2 = Vector(((c - b).y, -(c - b).x)).normalized()
        bis = (n1 + n2)
        pts.append(b + bis * (crece / max(0.3, bis.length_squared / 2.0)) if crece else b)
    k = len(m.v)
    m.v += [Vector((q.x, q.y, z0)) for q in pts] + [Vector((q.x, q.y, z1)) for q in pts]
    m.f += [[k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i] for i in range(n)]
    m.f += [[k + n + i for i in range(n)], [k + i for i in reversed(range(n))]]


def almenas_en_rectangulo(m, c, t, n, z, a, dentro, fuera, paso=1.7, retranqueo=0.3):
    """Almenas sobre el borde de una torre (centro c, mitad de ancho a, de -dentro a +fuera), retranqueadas del borde."""
    aa, di, fu = a - retranqueo, dentro - retranqueo, fuera - retranqueo
    lados = [(c + n * fu, t, n, aa), (c - n * di, t, n, aa),                    # frente y trasera
             (c + t * aa + n * ((fu - di) / 2), n, t, (fu + di) / 2), (c - t * aa + n * ((fu - di) / 2), n, t, (fu + di) / 2)]
    for centro, along, perp, medio in lados:
        cuantas = max(2, int(2 * medio / paso))
        for i in range(cuantas):
            q = centro + along * (-medio + (i + 0.5) * 2 * medio / cuantas)
            m.caja(q, along, perp, z - 0.2, z + 1.1, 0.5, 0.27, 0.27)


def saetera(c, t, n, z0, _):
    """Saetera: ranura oscura de 0,18 x 1,2 m saliente 5 cm de la cara cuya normal exterior es n (centro c sobre la cara)."""
    saeteras.caja(c, t, n, z0, z0 + 1.2, 0.09, 0.1, 0.05)


# ---------------------------------------------------------------- emplazamientos
albarranas, torres, muerto = [], [], []   # (s, centro, t, n)


def libre_exterior(c, t, n, a, fuera, dentro=0.0):
    for i in (-1, 0, 1):
        for j in (0.0, 0.5, 1.0):
            q = c + t * (a * i) + n * (fuera * j - dentro * (1 - j))
            if ocupado(q.x, q.y):
                return False
    return True


# Albarranas: los puntos del anillo mas lejos de cualquier torre del levantamiento, con sitio libre y separadas entre si.
cand = []
s = 0.0
while s < TOTAL:
    c, t, n = en(s)
    centro = c + n * ALB_GAP
    if libre_exterior(centro, t, n, ALB_W / 2, ALB_W / 2 + 0.5, ALB_W / 2 + 0.5) and not ocupado(c.x, c.y):
        cand.append((distancia_a(c, torres_dato), s))
    s += 2.0
cand.sort(reverse=True)
for d, s in cand:
    if len(albarranas) >= ALB_COUNT or d < 28.0:
        break
    c, t, n = en(s)
    if all(min(abs(s - q[0]), TOTAL - abs(s - q[0])) > 85.0 for q in albarranas):
        albarranas.append((s, c, t, n))

# Torres del lienzo: una cada ~32 m donde no haya torre del levantamiento (20 m) ni albarrana (puente, 14 m).
s = 5.0
while TORRES_NUEVAS and s < TOTAL - 8.0:
    for desvio in (0.0, 4.0, -4.0, 8.0, -8.0):
        c, t, n = en(s + desvio)
        if distancia_a(c, torres_dato) < 20.0 or any(abs((s + desvio) - q[0]) < 14.0 for q in albarranas):
            continue
        if not libre_exterior(c + n * ((TOWER_OUT - TOWER_IN) / 2), t, n, TOWER_W / 2, TOWER_OUT + 0.4, 0.0):
            continue
        torres.append((s + desvio, c, t, n))
        break
    s += TOWER_STEP

# ---------------------------------------------------------------- geometria
huellas_torres = []     # huellas (V6, antihorarias) de todas las torres, 0,3 m mas grandes: export_v6.py recorta los edificios bajo ellas
muro = Malla("Muralla_Torres")
almenas = Malla("Muralla_Almenas")
remates = Malla("Muralla_Remates")
sillar = Malla("Muralla_Sillar")
del_arco = Malla("Muralla_Arco")
tapial = Malla("Muralla_Tapial")
alb = Malla("Muralla_Albarranas")
saeteras = Malla("Muralla_Saeteras")
puentes = Malla("Muralla_Puentes")
cristo_muro = Malla("Muralla_Cristo")                # el arco del Cristo, con la silleria dorada de su foto
juntas = Malla("Muralla_Cristo_Juntas")
dovelas = [Malla(f"Muralla_Cristo_Piedra_{k}") for k in range(3)]
puerta_madera = [Malla(f"Muralla_Cristo_Puerta_{l}") for l in ("Izq", "Der")]      # cada hoja aparte: se abren en el juego
puerta_hierro = [Malla(f"Muralla_Cristo_Herrajes_{l}") for l in ("Izq", "Der")]
en_torre = [(q[0], 3.6) for q in torres] + [(q[0], 3.9) for q in albarranas]

# Cuerpo real del lienzo: el de V6_Muralla.fbx (export_v6.py), con los huecos de las zonas. Sin cuerpo no hay almenas ni capas.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(ARTE / "V6_Muralla.fbx"))
_v, _f = [], []
for o in bpy.data.objects:
    if o.type == "MESH" and "Cortina" in o.name:
        k = len(_v)
        _v += [o.matrix_world @ q.co - D for q in o.data.vertices]
        _f += [[k + i for i in poli.vertices] for poli in o.data.polygons]
cuerpo = BVHTree.FromPolygons(_v, _f)


def con_cuerpo(c):
    return cuerpo.ray_cast(Vector((c.x, c.y, 500.0)), Vector((0, 0, -1)))[0] is not None


def coronacion(c):
    return cuerpo.ray_cast(Vector((c.x, c.y, 500.0)), Vector((0, 0, -1)))[0].z


# Tres epocas a la vista (Jorge, 2026-12-17): abajo sillares romanos, en medio tapial almohade y arriba, hasta las
# almenas, mamposteria cristiana (el cuerpo de siempre).
CRISTIANA = 1.6                                     # metros de mamposteria bajo la coronacion


def zocalo_romano(piso, azar):
    return piso + 0.55 * azar.choice((3, 3, 4))


# Basamento de sillares romanos en todo el lienzo (idea de Jorge, 2026-12-10).
PASO, PIEL = 1.0, 1.09
s = PASO / 2
while s < TOTAL:
    c, t, n = en(s)
    en_el_paso = (c - Vector(CRISTO_C)).length < 5.0 and abs((c - Vector(CRISTO_C)).dot(Vector(CRISTO_T).normalized())) < 2.3
    if con_cuerpo(c) and not en_el_paso:
        piso = suelo(c.x, c.y)
        azar = random.Random(1229 + int(s // 3.0))                       # tramos de 3 m: bordes quebrados, no una raya
        romano = zocalo_romano(piso, azar)
        remate = coronacion(c) - CRISTIANA + 0.3 * azar.choice((-1, 0, 1))
        sillar.caja(c, t, n, piso - 0.8, min(romano, coronacion(c) - 0.6), PASO / 2 + 0.05, PIEL + 0.05, PIEL + 0.05)
        if remate > romano + 0.5:
            tapial.caja(c, t, n, romano, remate, PASO / 2 + 0.05, PIEL + 0.02, PIEL + 0.02)
    s += PASO

# almenas en la cortina (dos hileras a 0,78 m del eje)
s = 0.4
while s < TOTAL:
    if not any(min(abs(s - e), TOTAL - abs(s - e)) < r for e, r in en_torre):
        c, t, n = en(s)
        if not con_cuerpo(c):
            s += 1.9
            continue
        z = suelo(c.x, c.y) + TOP
        for lado in (-1, 1):
            almenas.caja(c + n * (0.78 * lado), t, n, z - 0.25, z + 1.1, 0.5, 0.27, 0.27)
    s += 1.9

# torres del lienzo: cuerpo, losa volada y almenas
for s, c, t, n in torres:
    esq = [c + t * i * TOWER_W / 2 + n * j for i in (-1, 1) for j in (-TOWER_IN, TOWER_OUT)]
    base = min(suelo(q.x, q.y) for q in esq + [c]) - 1.5
    cima = suelo(c.x, c.y) + TOP + TOWER_UP
    muro.caja(c, t, n, base, cima, TOWER_W / 2, TOWER_IN, TOWER_OUT)
    huellas_torres.append([[round(q.x, 2), round(q.y, 2)] for q in
                           (c + t * (-TOWER_W / 2 - 0.3) + n * (-TOWER_IN - 0.3), c + t * (TOWER_W / 2 + 0.3) + n * (-TOWER_IN - 0.3),
                            c + t * (TOWER_W / 2 + 0.3) + n * (TOWER_OUT + 0.3), c + t * (-TOWER_W / 2 - 0.3) + n * (TOWER_OUT + 0.3))])
    muro.caja(c, t, n, cima, cima + 0.55, TOWER_W / 2 + 0.3, TOWER_IN + 0.3, TOWER_OUT + 0.3)
    almenas_en_rectangulo(almenas, c, t, n, cima + 0.55, TOWER_W / 2 + 0.05, TOWER_IN + 0.05, TOWER_OUT + 0.05)
    z0 = suelo(c.x, c.y) + TOP + 0.9
    saetera(c + n * TOWER_OUT, t, n, z0, 0.0)                                       # al frente
    for sg in (-1, 1):                                                              # y a los lados
        saetera(c + t * (sg * TOWER_W / 2) + n * ((TOWER_OUT - TOWER_IN) / 2), n, t * sg, z0, 0.0)

# Torres con regla propia sin foto. Posicion: coordenadas oficiales de turismo.caceres.es pasadas a UTM 29N local de la V6.
#   Arco del Cristo: cubica, 4 almenas por cara.
NOMBRADAS = []     # el Arco del Cristo ya no lleva torre
nombres_usados = []
ganadora = {}           # para cada nombre, la huella mas cercana a su coordenada (las demas piezas del conjunto no llevan su regla)
previas = []
for nombre, v in torres_hull:
    hh = casco([Vector((q.x, q.y)) for q in v])
    if len(hh) >= 3:
        cc = sum(hh, Vector((0, 0))) / len(hh)
        if any((cc - o).length < 3.0 for o in previas):      # misma deduplicacion que el bucle de abajo
            continue
        previas.append(cc)
        for q in NOMBRADAS:
            d = (cc - Vector(q[1])).length
            if d < 8.0 and d < ganadora.get(q[0], (9e9, None))[0]:
                ganadora[q[0]] = (d, nombre)


def nombrada(cen):
    mejor = min(NOMBRADAS, key=lambda q: (cen - Vector(q[1])).length, default=None)
    return mejor if mejor and (cen - Vector(mejor[1])).length < 8.0 else None


# ---------------------------------------------------------------- torres rehechas con fotos de Wikimedia Commons
# Fotos y autores en Photos/Albarranas_Commons/fuentes.md; solo se miran formas, no se copian pixeles. Se ven en las fotos: numero de
# almenas por cara, remate, ventanas, arco y puerta, mechinales y tipo de fabrica. Plantas y alturas: volumenes del levantamiento.
# Las medidas de huecos y almenas son estimadas a ojo. Pozos y Mochada muestran su estado posterior (sin almenas), no el de 1229.
azar = random.Random(1229)


def puntos_de(piezas):
    return [Vector((q.x, q.y)) for n in piezas for q in del_obj(n)[0]]


def planta(piezas, lados):
    """Poligono antihorario de 4 u 8 lados que envuelve las piezas, orientado segun el lado mas largo de la primera."""
    base = casco(puntos_de(piezas[:1]))
    arista = max((base[(i + 1) % len(base)] - base[i] for i in range(len(base))), key=lambda e: e.length)
    giro = math.atan2(arista.y, arista.x) - math.pi / 2
    normales = [Vector((math.cos(giro + k * math.tau / lados), math.sin(giro + k * math.tau / lados))) for k in range(lados)]
    pts = puntos_de(piezas)
    d = [max(q.dot(nk) for q in pts) + 0.04 for nk in normales]
    vert = []
    for k in range(lados):
        n1, n2 = normales[k], normales[(k + 1) % lados]
        det = n1.x * n2.y - n1.y * n2.x
        vert.append(Vector(((d[k] * n2.y - d[(k + 1) % lados] * n1.y) / det, (n1.x * d[(k + 1) % lados] - n2.x * d[k]) / det)))
    return vert


def crecido(h, crece):
    return [Vector(q) for q in poligono_puntos(h, crece)]


def tronco(m, h, z0, z1, crece0, crece1=0.0):
    """Cuerpo en talud: la planta crece crece0 abajo y crece1 arriba."""
    n, k = len(h), len(m.v)
    m.v += [Vector((q.x, q.y, z0)) for q in crecido(h, crece0)] + [Vector((q.x, q.y, z1)) for q in crecido(h, crece1)]
    m.f += [[k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i] for i in range(n)]
    m.f += [[k + n + i for i in range(n)], [k + i for i in reversed(range(n))]]


def caras(h):
    for i in range(len(h)):
        a, b = h[i], h[(i + 1) % len(h)]
        largo = (b - a).length
        t = (b - a) / largo
        yield i, a, t, Vector((t.y, -t.x)), largo


def cara_hacia(h, direccion):
    return max(caras(h), key=lambda c: c[3].dot(Vector(direccion).normalized()))


def merlones(m, h, z, por_cara):
    """por_cara almenas a ras de cada cara, con las de los extremos en la esquina, como en las fotos."""
    for i, a, t, no, largo in caras(h):
        ancho = largo / (2 * por_cara - 1)
        for j in range(por_cara):
            q = a + t * ((2 * j + 0.5) * ancho)
            m.caja(q, t, no, z - 0.05, z + 1.0 + 0.004 * (i % 2), ancho / 2, 0.45, 0.0)


def mechinales(h, z0, z1, talud, alto):
    """Hileras de agujas del tapial; talud(z) = cuanto sobresale la cara a la cota z."""
    z = z0
    while z < z1:
        for _, a, t, no, largo in caras(h):
            u = 0.7
            while u < largo - 0.6:
                if azar.random() > 0.4:
                    q = a + t * (u + azar.uniform(-0.15, 0.15)) + no * talud(z)
                    saeteras.caja(q, t, no, z, z + alto, 0.07, 0.1, 0.02)
                u += 1.35
        z += 1.7


def arco(c, t, n, z0, medio, arranque, talud=0.0):
    """Hueco oscuro de medio punto sobre la cara de normal n; c = punto de la cara en el eje del hueco."""
    perfil = [(-medio, z0), (medio, z0)]
    for g in range(0, 181, 20):
        perfil.append((medio * math.cos(math.radians(g)), z0 + arranque + medio * math.sin(math.radians(g))))
    saeteras.prisma(perfil, 0.14, c + n * (talud - 0.01), t, n)


def troneras(h, pie, zmax, sale, zocalo=0.0):
    """Saeteras de 0,18 x 1,2 m en dos alturas de cada cara (en 1229 no hay artilleria: son para arqueros)."""
    for _, a, t, no, largo in caras(h):
        if largo < 3.0:
            continue
        for z in (zmax - 3.0, zmax - 6.2):
            if z < pie + 1.5:
                continue
            fuera = sale(z) + (0.11 if z < pie + zocalo else 0.0)
            saeteras.caja(a + t * (largo / 2) + no * fuera, t, no, z, z + 1.2, 0.09, 0.1, 0.06)


# Pedido por Jorge el 2026-12-10 para las torres del inventario: almenas tambien donde las laminas no las muestran, y troneras.
ATARAL = {"Santa Ana", "Aver", "Entrada del Olivar", "Olivar", "Rio"}

# nombre: piezas del levantamiento, lados, fabrica, talud, almenas por cara, zocalo de piedra (m)
FOTOGRAFIADAS = {
    "Horno": (["Muralla_111_0", "Muralla_124_0"], 4, tapial, 0.35, 5, 2.4),
    "Yerba": (["Muralla_049_0", "Muralla_069_0"], 4, tapial, 0.55, 6, 0.0),
    "Pozos": (["Muralla_040_0"], 4, tapial, 0.25, 0, 2.0),
    "Redonda": (["Muralla_131_0"], 8, remates, 0.20, 3, 0.0),
    "Mochada": (["Muralla_129_0"], 8, tapial, 0.35, 0, 0.0),
    # Inventario de ataral.es/inventario.php?id=recinto-caceres (planta de A. Almagro y laminas 368_06 a 368_16): situadas con la
    # planta (error de 1-2 m en las cinco torres de control); almenas y altura del zocalo medidas a ojo sobre las laminas.
    "Santa Ana": (["Muralla_110_0"], 4, tapial, 0.2, 4, 0.0),
    "Aver": (["Muralla_112_0"], 4, tapial, 0.1, 4, 3.9),
    "Entrada del Olivar": (["Muralla_038_0"], 4, tapial, 0.0, 0, 2.6),
    "Olivar": (["Muralla_032_0", "Muralla_030_0"], 4, tapial, 0.0, 0, 5.0),
    "Rio": (["Muralla_128_0"], 4, tapial, 0.1, 0, 0.0),
}
rehechas = set()
for nombre, (piezas, lados, fabrica, talud, por_cara, zocalo) in FOTOGRAFIADAS.items():
    # el levantamiento repite algunas torres en dos volumenes: la planta nueva tiene que envolver los dos
    centro_de = lambda pieza: sum(casco(puntos_de([pieza])), Vector((0, 0))) / len(casco(puntos_de([pieza])))
    piezas = piezas + [n for n, _ in torres_hull if n not in piezas and (centro_de(n) - centro_de(piezas[0])).length < 3.0]
    # y las chapas que el levantamiento pega a sus caras: centro dentro de la planta (con 1 m de margen) y misma coronacion
    borde = crecido(planta(piezas, lados), 1.0)
    cima = max(q.z for n in piezas for q in del_obj(n)[0])
    for otra, o in objetos.items():
        if o["mat"] != "Muralla" or "Cortina" in otra or otra in piezas:
            continue
        v_otra = del_obj(otra)[0]
        co = sum((Vector((q.x, q.y)) for q in v_otra), Vector((0, 0))) / len(v_otra)
        dentro = all((borde[(i + 1) % len(borde)] - borde[i]).cross(co - borde[i]) >= 0 for i in range(len(borde)))
        if dentro and abs(max(q.z for q in v_otra) - cima) < 1.0:
            piezas.append(otra)
    print("[torre]", nombre, piezas)
    h = [Vector(q) for q in PLANTAS[nombre]] if nombre in PLANTAS else planta(piezas, lados)
    zmax = max(q.z for n in piezas for q in del_obj(n)[0]) + 0.05
    suelos = [suelo(q.x, q.y) for q in h]
    z0, pie = min(suelos) - 1.0, sum(suelos) / len(suelos)
    sale = lambda z, z0=z0, zmax=zmax, talud=talud: talud * (zmax - z) / (zmax - z0)
    tronco(fabrica, h, z0, zmax, talud)
    if fabrica is remates and zmax - CRISTIANA - 0.6 > pie + max(zocalo, 3.0) + 1.0:   # las tres epocas tambien en estas
        base = pie + max(zocalo, 3.0)
        tronco(sillar, h, z0, base, talud + 0.07, sale(base) + 0.07)
        tronco(tapial, h, base, zmax - CRISTIANA - 0.6, sale(base) + 0.04, sale(zmax - CRISTIANA - 0.6) + 0.04)
    rehechas.update(piezas)
    huellas_torres.append(poligono_puntos(h, 0.3 + talud))
    if zocalo:
        tronco(remates, h, z0, pie + zocalo, talud + 0.1, sale(pie + zocalo) + 0.1)
    if por_cara:
        merlones(almenas if fabrica is remates else tapial, h, zmax, por_cara)
    if fabrica is tapial:
        mechinales(h, pie + max(zocalo, 1.5) + 0.8, zmax - 1.6, sale, 0.16)
    if nombre in ATARAL:
        troneras(h, pie, zmax, (lambda z: 0.04 + sale(z)) if nombre == "Rio" else sale, zocalo)
    if nombre in ("Entrada del Olivar", "Olivar"):
        merlones(tapial, h, zmax, 4)
    if nombre == "Rio":                         # mitad alta de mamposteria, almenada
        medio = pie + 0.55 * (zmax - pie)
        tronco(remates, h, medio, zmax + 0.02, sale(medio) + 0.04, 0.04)
        merlones(almenas, crecido(h, 0.04), zmax, 4)
    if nombre == "Horno":                       # ventana cuadrada en la cara NE (plaza de las Pinuelas)
        _, a, t, no, largo = cara_hacia(h, (1, 1))
        z = pie + 0.8 * (zmax - pie)
        saeteras.caja(a + t * (largo / 2) + no * sale(z), t, no, z, z + 0.8, 0.45, 0.2, 0.05)
    if nombre == "Yerba":                       # ventanita con marco en la cara NO, hacia la plaza Mayor
        _, a, t, no, largo = cara_hacia(h, (-0.83, 0.55))
        z = pie + 0.8 * (zmax - pie)
        c = a + t * (largo / 2) + no * sale(z)
        remates.caja(c, t, no, z - 0.2, z + 0.85, 0.55, 0.2, 0.05)
        saeteras.caja(c, t, no, z, z + 0.65, 0.33, 0.2, 0.08)
    if nombre == "Redonda":                     # puerta en arco a la altura del adarve, en la cara norte, libre del muro
        _, a, t, no, largo = cara_hacia(h, (-0.2, 1))
        z = pie + TOP
        arco(a + t * (largo / 2), t, no, z, 0.7, 1.9, sale(z))
    if nombre == "Mochada":                     # faja volada bajo la coronacion desmochada
        tronco(tapial, h, zmax - 1.1, zmax + 0.15, 0.28, 0.28)

# lienzos que unen Horno y Yerba con la cortina: el del Horno, con el postigo en arco; el de la Yerba, almenado
for piezas, almenado, con_arco in ((["Muralla_084_0", "Muralla_080_0"], 0, True), (["Muralla_071_0", "Muralla_072_0"], 7, False)):
    h = planta(piezas, 4)
    zmax = max(q.z for n in piezas for q in del_obj(n)[0]) + 0.03
    z0 = min(suelo(q.x, q.y) for q in h) - 1.0
    tronco(tapial, h, z0, zmax, 0.0)
    rehechas.update(piezas)
    huellas_torres.append(poligono_puntos(h, 0.3))
    if con_arco:
        _, a, t, no, largo = cara_hacia(h, (1, 1))
        c = a + t * (largo / 2)
        arco(c, t, no, suelo(*(c + no * 0.5)) + 1.6, 0.8, 3.6)
    if almenado:
        for _, a, t, no, largo in caras(h):
            if largo > 6.0:
                ancho = largo / (2 * almenado)
                for j in range(almenado):
                    tapial.caja(a + t * ((2 * j + 1.0) * ancho), t, no, zmax - 0.05, zmax + 0.95, ancho / 2, 0.4, 0.0)

# Torres del Aire y del Socorro: salen en la planta de Almagro pero el levantamiento de la V6 no trae su volumen.
# Planta (lado) medida sobre la planta y la lamina 368_18; la ALTURA es estimada. Sin tejado ni huecos actuales (posteriores).
for nombre, centro, lado, fabrica in (("Aire", (218.0, 155.4), 8.0, tapial), ("Socorro", (162.8, 198.2), 7.5, remates)):
    c = Vector(centro)
    s_min = min((i * 0.5 for i in range(int(TOTAL * 2))), key=lambda q: (en(q)[0] - c).length)
    pc, t, _ = en(s_min)
    hacia = (c - pc).normalized()
    t = Vector((-hacia.y, hacia.x))
    a = lado / 2
    h = [c - t * a - hacia * a, c + t * a - hacia * a, c + t * a + hacia * a, c - t * a + hacia * a]
    if sum(h[i - 1].x * h[i].y - h[i].x * h[i - 1].y for i in range(4)) < 0:
        h.reverse()
    zmax = suelo(pc.x, pc.y) + TOP + TOWER_UP
    z0 = min(suelo(q.x, q.y) for q in h) - 1.0
    tronco(fabrica, h, z0, zmax, 0.0)
    huellas_torres.append(poligono_puntos(h, 0.3))
    merlones(tapial if fabrica is tapial else almenas, h, zmax, 4)
    troneras(h, sum(suelo(q.x, q.y) for q in h) / 4, zmax, lambda z: 0.0)
    largo = (c - pc).length - a
    if largo > 0.5:                             # muro que la une a la cortina
        medio = pc + hacia * (largo / 2)
        z1 = suelo(pc.x, pc.y) + TOP
        fabrica.caja(medio, t, hacia, min(suelo(pc.x, pc.y), suelo(c.x, c.y)) - 1.0, z1, 1.2, largo / 2 + 0.1, largo / 2 + 0.1)
        huellas_torres.append([[round(q.x, 2), round(q.y, 2)] for q in
                               (pc - t * 1.5, pc + t * 1.5, pc + t * 1.5 + hacia * largo, pc - t * 1.5 + hacia * largo)])

# brazos de las torres exteriores hasta el lienzo, segun la planta de Almagro (almenados, a la altura del adarve)
for nombre, (centro, medio_lado) in BRAZOS.items():
    c = Vector(centro)
    pc = en(min((i * 0.5 for i in range(int(TOTAL * 2))), key=lambda q: (en(q)[0] - c).length))[0]
    hacia = (c - pc).normalized()
    t = Vector((-hacia.y, hacia.x))
    desde, hasta = pc + hacia * 0.9, c - hacia * (medio_lado - 0.4)
    largo = (hasta - desde).dot(hacia)
    if largo <= 0.5:
        continue
    medio = desde + hacia * (largo / 2)
    z1 = suelo(pc.x, pc.y) + TOP
    z0 = min(suelo(pc.x, pc.y), suelo(c.x, c.y), suelo(medio.x, medio.y)) - 1.0
    remates.caja(medio, t, hacia, z0, z1, 1.2, largo / 2, largo / 2)
    for j in range(int(largo / 1.9)):
        q = desde + hacia * (0.95 + j * 1.9)
        for lado in (-1, 1):
            almenas.caja(q + t * (0.93 * lado), hacia, t, z1 - 0.05, z1 + 1.1, 0.5, 0.27, 0.27)
    huellas_torres.append([[round(q.x, 2), round(q.y, 2)] for q in
                           (desde - t * 1.5, desde + t * 1.5, hasta + t * 1.5, hasta - t * 1.5)])
    print(f"[brazo] {nombre}: {largo:.1f} m")

# puertas de Merida y de Coria: el muro sigue por encima del vano (dintel recto; de su forma no hay fuente) y debajo se pasa
for puerta in PUERTAS[:1]:          # la de Coria (PUERTAS[1]) la pone entera su zona: Design/Caceres_Digital_Puerta_Coria
    c = Vector(puerta)
    s = min((i * 0.25 for i in range(int(TOTAL * 4))), key=lambda q: (en(q)[0] - c).length)
    pc, t = en(s)[0], en(s)[1]
    nrm = Vector((-t.y, t.x))
    z0, z1 = suelo(pc.x, pc.y) + 3.6, suelo(pc.x, pc.y) + TOP
    remates.caja(pc, t, nrm, z0, z1, 3.5, 1.05, 1.05)
    for j in (-1.9, 0.0, 1.9):
        for lado in (-1, 1):
            almenas.caja(pc + t * j + nrm * (0.78 * lado), t, nrm, z1 - 0.05, z1 + 1.1, 0.5, 0.27, 0.27)

# Baluarte de los Pozos: el lienzo del frente, entre la torrecilla y la torre, esta almenado (foto de Wikimedia Commons
# «Torre de los Pozos, Caceres.JPG», solo mirada). Borde exterior y cota tomados de Muralla_011_0.
_a, _b = Vector((189.0, -142.2)), Vector((196.0, -130.2))
_t = (_b - _a).normalized()
_n = Vector((-_t.y, _t.x))                                   # hacia dentro del baluarte
for _j in range(int((_b - _a).length / 1.9)):
    almenas.caja(_a + _t * (0.95 + _j * 1.9) + _n * 0.3, _t, _n, 36.43, 37.55, 0.5, 0.27, 0.27)

# Torre del Aljibe (o Coraja), en el otro extremo del frente del baluarte. Desaparecida: su sitio (al otro lado de la torre de los
# Pozos, junto al Olivar de la juderia), la fabrica (tapial almohade) y la altura (unos 12 m) salen de «Evolucion historica de la
# muralla de Caceres», Revista de Estudios Extremenos, 2016. La planta (5,5 m de lado, sobre el retranqueo que la V6 tiene ahi),
# las almenas y las troneras son estimadas.
_c = Vector((188.6, -143.6))
h = [_c + _t * i * 2.75 + _n * j * 2.75 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
if sum(h[i - 1].x * h[i].y - h[i].x * h[i - 1].y for i in range(4)) < 0:
    h.reverse()
_suelos = [suelo(q.x, q.y) for q in h]
_pie = sum(_suelos) / 4
_zmax = _pie + 12.0
tronco(tapial, h, min(_suelos) - 1.0, _zmax, 0.15)
huellas_torres.append(poligono_puntos(h, 0.45))
merlones(tapial, h, _zmax, 3)
_sale = lambda z, z0=min(_suelos) - 1.0, z1=_zmax: 0.15 * (z1 - z) / (z1 - z0)
mechinales(h, _pie + 2.3, _zmax - 1.6, _sale, 0.16)
troneras(h, _pie, _zmax, _sale)
print(f"[aljibe] pie {_pie:.2f} coronacion {_zmax:.2f}")

# piezas del levantamiento que no llevan almenas porque en las fotos no las hay
SIN_CORONA = {"Muralla_035_0", "Muralla_085_0", "Muralla_009_0", "Muralla_028_0", "Muralla_029_0"}

# La torre de Bujaco (con matacanes, balcon, esquinas de silleria y almenas en piramide) la pone la zona del Arco de la
# Estrella. La extrusion de esta pieza del levantamiento la tapaba por delante con una carcasa lisa.
DE_LA_ZONA = {"Muralla_135_0"}

# El Arco de la Estrella es un hueco EN la muralla (correccion de Jorge, 2026-12-10). Las extrusiones de estas piezas metian el
# lienzo sur en el vano y rellenaban en triangulo los recodos del norte: en su lugar van lienzos rectos que entran en el muro
# del arco (zona) a ras de su cara. El vano va de 141,3 a 148,8 m medidos a lo largo del muro, que ocupa de 49,7 a 52,9 m.
DE_LA_ZONA |= {"Muralla_046_0", "Muralla_115_0", "Muralla_116_0", "Muralla_117_0", "Muralla_123_0"}
for desde, hasta, grueso, cima in (((27.8, 137.5), (37.4, 145.55), 3.0, 46.9),      # Pulpitos -> jamba sur del arco
                                   ((45.4, 157.4), (49.8, 171.6), 3.0, 46.9),       # muro del arco -> recodo norte
                                   ((49.8, 171.4), (41.4, 176.3), 2.4, 45.4),       # recodo -> Bujaco
                                   ((49.8, 171.4), (55.6, 181.4), 2.4, 45.4)):      # recodo -> lienzo norte
    a, z_ = Vector(desde), Vector(hasta)
    t = (z_ - a).normalized()
    no = Vector((-t.y, t.x))
    largo = (z_ - a).length
    medio = (a + z_) / 2
    pie = min(suelo(a.x, a.y), suelo(z_.x, z_.y))
    del_arco.caja(medio, t, no, pie - 1.0, cima, largo / 2, grueso / 2, grueso / 2)
    sillar.caja(medio, t, no, pie - 1.0, pie + 3.0, largo / 2, grueso / 2 + 0.07, grueso / 2 + 0.07)
    tapial.caja(medio, t, no, pie + 3.0, cima - CRISTIANA, largo / 2, grueso / 2 + 0.04, grueso / 2 + 0.04)
    cuantas = max(1, int(largo / 1.9))
    for j in range(cuantas):
        c = a + t * ((j + 0.5) * largo / cuantas)
        for lado in (-1, 1):
            del_arco.caja(c + no * ((grueso / 2 - 0.27) * lado), t, no, cima - 0.05, cima + 1.1, 0.5, 0.27, 0.27)

# ---------------------------------------------------------------- Arco del Cristo (puerta del Rio)
# Puerta romana en sillares: dos arcos de medio punto que hacen un tunel en la muralla (es.wikipedia «Arco del Cristo»).
# Medidas de vanos calcadas de ArcodelCristo.JPG (Caligatus, Wikimedia Commons, dominio publico); escala: 200 px = 1 m.
# A ras de la muralla y sin torre encima, toda la puerta en sillar romano (Jorge, 2026-12-17): antes sobresalia 4,4 m
# de un lienzo de 2 m de grueso. Encima solo quedan el remate de mamposteria y las almenas, como en el resto.
A_EXT, B_EXT, S_EXT = 1.575, 1.4, 2.5               # arco exterior: semiancho, flecha y arranque sobre el suelo
A_INT, B_INT, S_INT = 1.4, 1.4, 2.95                # arco interior (arranque sobre el suelo exterior)
A_BOV, B_BOV, S_BOV = 1.75, 1.6, 3.0                # boveda entre los dos
DOVELA, HOJA = 0.6, 0.7                            # canto de las dovelas y fondo de cada arco


def arco_del_cristo():
    c0, t, n0 = Vector(CRISTO_C), Vector(CRISTO_T).normalized(), Vector(CRISTO_N).normalized()
    w0 = -t                                          # derecha de quien mira la puerta desde fuera
    # el eje del lienzo en este tramo, medido sobre V6_Muralla: algo girado respecto a la puerta
    c = c0 - n0 * 0.05
    w = (w0 + n0 * 0.062).normalized()
    n = Vector((-w.y, w.x))
    if n.dot(n0) < 0:
        n = -n
    fondo = PIEL + 0.04                              # medio grueso: a ras del forro de sillar de los lienzos
    izq, der = 2.85, 2.4
    zf = suelo(*(c + n * fondo))                     # suelo de la boca exterior; la calle sube hacia dentro
    base = zf - 1.0
    zt = (coronacion(c - w * 3.5) + coronacion(c + w * 3.5)) / 2      # la coronacion de los lienzos vecinos
    zr = zt                                          # silleria hasta la coronacion, como en la foto
    # Fondo medido sobre la foto (Jorge, 2026-12-17) por la perspectiva entre el arco de fuera (unos 620 px de ancho) y el de
    # dentro (unos 365 px), con focal de compacta supuesta: unos 4 m (+-1). A ras por fuera; lo que sobra del muro, hacia la ciudad.
    dentro = 4.0 - fondo
    zb = suelo(*(c - n * dentro))                    # la calle sube hacia dentro: el arco interior sube con ella
    s_int = max(S_INT, zb - zf + 2.0)
    s_bov = max(S_BOV, s_int + B_INT + 0.25 - B_BOV)
    zd = min(max(zf + s_bov + B_BOV, zf + s_int + B_INT + DOVELA + 0.1) + 0.35, zt)    # cubierta de la parte que entra
    elipse = lambda a, b, z, g: (a * math.cos(math.radians(g)), z + b * math.sin(math.radians(g)))

    def tramo(u0, u1, a, b, arranque, techo):
        centro = c + n * ((u0 + u1) / 2)
        medio = (u1 - u0) / 2
        for s0, s1 in ((-izq, -a), (a, der)):
            cristo_muro.caja(centro + w * ((s0 + s1) / 2), w, n, base, arranque, (s1 - s0) / 2, medio, medio)
        perfil = [(-izq, arranque)] + [elipse(a, b, arranque, g) for g in range(180, -1, -10)] + [(der, arranque), (der, techo), (-izq, techo)]
        cristo_muro.prisma(perfil, u1 - u0, centro, w, n)

    tramo(fondo - HOJA, fondo, A_EXT, B_EXT, zf + S_EXT, zr)
    tramo(-fondo, fondo - HOJA, A_BOV, B_BOV, zf + s_bov, zr)          # boveda, bajo la muralla
    tramo(-dentro + HOJA, -fondo, A_BOV, B_BOV, zf + s_bov, zd)        # boveda, ya dentro de la ciudad
    tramo(-dentro, -dentro + HOJA, A_INT, B_INT, zf + s_int, zd)

    # como en la foto: dovelas anchas y desiguales, clave saliente y jambas de grandes bloques
    azar = random.Random(1229)
    for cara, a, b, arranque, cota in ((1, A_EXT, B_EXT, zf + S_EXT, fondo), (-1, A_INT, B_INT, zf + s_int, dentro)):
        juntas.prisma([elipse(a, b, arranque, g) for g in range(180, -1, -10)]
                      + [elipse(a + DOVELA, b + DOVELA, arranque, g) for g in range(0, 181, 10)],
                      0.02, c + n * (cara * (cota + 0.005)), w, n)
        paso = 180 / 13
        for k in range(13):
            g0, g1 = k * paso + 0.45, (k + 1) * paso - 0.45
            canto = DOVELA + azar.uniform(-0.05, 0.12)
            dovelas[azar.randrange(3)].prisma([elipse(a, b, arranque, g1), elipse(a, b, arranque, g0),
                                               elipse(a + canto, b + canto, arranque, g0), elipse(a + canto, b + canto, arranque, g1)],
                                              azar.uniform(0.08, 0.13), c + n * (cara * cota), w, n)
        for lado in (-1, 1):
            z = suelo(*(c + w * (lado * (a + 0.3)) + n * (cara * (cota + 0.3)))) - 0.5
            largo = lado > 0
            while z < arranque - 0.02:
                alto = azar.uniform(0.42, 0.62)
                if arranque - z - alto < 0.3:
                    alto = arranque - z
                ancho = azar.uniform(0.75, 0.95) if largo else azar.uniform(0.45, 0.6)
                vuelo = azar.uniform(0.05, 0.1)
                eje = c + w * (lado * (a + ancho / 2)) + n * (cara * cota)
                juntas.caja(c + w * (lado * (a + ancho / 2)) + n * (cara * (cota + 0.005)), w, n, z, z + alto, ancho / 2, 0.01, 0.01)
                dovelas[azar.randrange(3)].caja(eje, w, n, z + 0.012, z + alto - 0.012, ancho / 2 - 0.012, vuelo, vuelo)
                z += alto
                largo = not largo
        clave = arranque + b
        dovelas[1].caja(c + n * (cara * cota), w, n, clave + 0.02, clave + 0.27, 0.17, 0.2, 0.2)

    # Puerta (Jorge, 2026-12-17): dos hojas de tablones con herrajes, cerradas tras el arco exterior.
    hueco = A_EXT + 0.07                             # quicio, por detras de la jamba
    largo = hueco - 0.002
    giro = 0.0                                       # cerrada (Jorge)
    for hoja, lado in enumerate((-1, 1)):
        madera, hierro = puerta_madera[hoja], puerta_hierro[hoja]
        quicio = c + w * (lado * hueco) + n * (fondo - HOJA - 0.07)
        d = w * (-lado * math.cos(giro)) - n * math.sin(giro)
        m = Vector((-d.y, d.x))

        def alto(s):                                 # cerrada, la hoja sigue el medio punto de fuera
            x = min(abs(hueco - s), A_EXT)
            return zf + S_EXT + B_EXT * math.sqrt(max(0.0, 1 - (x / A_EXT) ** 2)) + 0.04

        paso_t = largo / 6
        for k in range(6):
            s0, s1 = k * paso_t, (k + 1) * paso_t - 0.003
            madera.prisma([(s0, zf - 0.1), (s1, zf - 0.1), (s1, alto(s1)), ((s0 + s1) / 2, alto((s0 + s1) / 2)), (s0, alto(s0))],
                                 0.09, quicio, d, m)
        for z in (0.45, 1.55, 2.6):
            hierro.caja(quicio + d * (largo / 2), d, m, zf + z, zf + z + 0.11, largo / 2 - 0.02, 0.058, 0.058)
            for k in range(6):
                hierro.caja(quicio + d * ((k + 0.5) * paso_t), d, m, zf + z + 0.025, zf + z + 0.085, 0.032, 0.08, 0.08)
        hierro.caja(quicio + d * (largo - 0.2), d, m, zf + 1.15, zf + 1.33, 0.07, 0.085, 0.085)    # llamador

    # remate y almenas como en el lienzo
    centro = c + w * ((der - izq) / 2)
    sm = -izq + 0.65
    while sm < der - 0.4:
        for lado in (-1, 1):
            almenas.caja(c + w * sm + n * (0.78 * lado), w, n, zt - 0.25, zt + 1.1, 0.5, 0.27, 0.27)
        sm += 1.9

    h = [c + w * (-izq) + n * (-dentro), c + w * der + n * (-dentro), c + w * der + n * fondo, c + w * (-izq) + n * fondo]
    if sum(h[i - 1].x * h[i].y - h[i].x * h[i - 1].y for i in range(4)) < 0:
        h.reverse()
    huellas_torres.append(poligono_puntos(h, 0.3))
    print(f"[cristo] suelo exterior {zf:.2f}, interior {zb:.2f}, coronacion {zt - zf:.1f} m, fondo {fondo + dentro:.1f} m")

arco_del_cristo()
DE_LA_ZONA |= {"Muralla_127_1"}

# torres del levantamiento: se cierran (casco extruido 3 cm hacia fuera hasta la cima y tapa), se coronan y llevan saeteras
# las piezas duplicadas de una torre rehecha no se vuelven a extruir (taparian la fabrica nueva)
hechas = []
for pieza in rehechas:
    hh = casco(puntos_de([pieza]))
    hechas.append(sum(hh, Vector((0, 0))) / len(hh))
cerradas_antes = len(hechas)
for nombre, v in torres_hull:
    h = casco([Vector((q.x, q.y)) for q in v])
    if nombre in rehechas or nombre in DE_LA_ZONA:
        continue
    if len(h) < 3:
        continue
    cen = sum(h, Vector((0, 0))) / len(h)
    if any((cen - o).length < 3.0 for o in hechas):
        continue
    hechas.append(cen)
    zmax = max(q.z for q in v)
    zmin = min(min(q.z for q in v), min(suelo(p.x, p.y) for p in h)) - 1.0
    poligono(remates, h, zmin, zmax + 0.02, 0.03)
    romano = sum(suelo(p.x, p.y) for p in h) / len(h) + 3.0
    if romano < zmax - 1.5:
        poligono(sillar, h, zmin, romano, 0.07)
    if zmax - CRISTIANA - 0.6 > romano + 1.0:
        poligono(tapial, h, romano, zmax - CRISTIANA - 0.6, 0.05)
    huellas_torres.append(poligono_puntos(h, 0.3))
    nom = nombrada(cen)
    if nom and ganadora.get(nom[0], (0, None))[1] != nombre:
        nom = None
    corona = nom[3] if nom else nombre not in SIN_CORONA
    por_cara = nom[2] if nom else 0
    if nom:
        nombres_usados.append(nom[0])
    if corona:
        poligono(remates, h, zmax, zmax + 0.55, 0.28)                   # losa volada
    for i in range(len(h)):
        a, b = h[i], h[(i + 1) % len(h)]
        e = b - a
        largo = e.length
        if largo < 1.2:
            continue
        t = e / largo
        no = Vector((t.y, -t.x))
        cuantas = por_cara if por_cara else max(2, int((largo - 0.6) / 1.7))
        for j in range(cuantas if corona else 0):
            q = a + t * (0.3 + (j + 0.5) * (largo - 0.6) / cuantas) - no * 0.05
            almenas.caja(q, t, no, zmax + 0.35, zmax + 1.65, 0.5 if not por_cara else min(0.5, (largo - 0.6) / cuantas * 0.5), 0.27, 0.27)
        if largo >= 2.5 and nombre not in SIN_CORONA:
            mid = a + t * (largo / 2) + no * 0.03
            for zq in ([zmax - 3.3] + ([zmax - 6.6] if zmax - zmin > 11.0 else [])):
                saeteras.caja(mid, t, no, zq, zq + 1.2, 0.09, 0.1, 0.05)

# albarranas: torre exenta mas alta y puente de un arco hasta el adarve
for s, c, t, n in albarranas:
    centro = c + n * ALB_GAP
    a = ALB_W / 2
    esq = [centro + t * i * a + n * j * a for i in (-1, 1) for j in (-1, 1)]
    base = min(suelo(q.x, q.y) for q in esq + [centro]) - 1.5
    cima = suelo(c.x, c.y) + TOP + ALB_UP
    alb.caja(centro, t, n, base, cima, a, a, a)
    huellas_torres.append([[round(q.x, 2), round(q.y, 2)] for q in
                           (centro + t * (-a - 0.4) + n * (-a - 0.4), centro + t * (a + 0.4) + n * (-a - 0.4),
                            centro + t * (a + 0.4) + n * (a + 0.4), centro + t * (-a - 0.4) + n * (a + 0.4))])
    alb.caja(centro, t, n, cima, cima + 0.7, a + 0.4, a + 0.4, a + 0.4)             # losa volada (matacanes)
    almenas_en_rectangulo(almenas, centro, t, n, cima + 0.7, a + 0.15, a + 0.15, a + 0.15)
    for zq in (suelo(c.x, c.y) + TOP + 0.9, suelo(c.x, c.y) + TOP + 3.3):
        for off in (-1.3, 1.3):
            saetera(centro + n * a + t * off, t, n, zq, 0.0)
        for sg in (-1, 1):
            saetera(centro + t * (sg * a), n, t * sg, zq, 0.0)
        saetera(centro - n * a + t * 1.3, t, -n, zq, 0.0)
        saetera(centro - n * a - t * 1.3, t, -n, zq, 0.0)
    # puente: del paramento exterior de la cortina (u = 0) a la cara de la torre (u = largo)
    u0 = WALL_W / 2 - 0.3
    largo = ALB_GAP - a - u0
    z_adarve = suelo(c.x, c.y) + TOP
    z_base = min(suelo(*(c + n * (u0 + x)).xy) for x in (0.0, largo / 2, largo)) - 1.2
    z_arranque = z_adarve - 2.5
    z_base = min(z_base, z_arranque - 0.4)
    ax, bz = (largo - 2.0) / 2, 1.5
    perfil = [(0.0, z_base), (0.0, z_adarve), (largo, z_adarve), (largo, z_base), (largo - 1.0, z_base), (largo - 1.0, z_arranque)]
    for g in range(15, 180, 15):                   # intrados del arco, de derecha a izquierda
        ang = math.radians(g)
        perfil.append((largo / 2 + ax * math.cos(ang), z_arranque + bz * math.sin(ang)))
    perfil += [(1.0, z_arranque), (1.0, z_base)]
    puentes.prisma(perfil, BRIDGE_W, c + n * u0, n, t)
    # antepechos del puente
    for lado in (-1, 1):
        almenas.caja(c + n * (u0 + largo / 2) + t * (BRIDGE_W / 2 - 0.2) * lado, n, t, z_adarve - 0.1, z_adarve + 0.9, largo / 2, 0.2, 0.2)

# ---------------------------------------------------------------- escena y FBX
bpy.ops.wm.read_factory_settings(use_empty=True)
mat = bpy.data.materials.new("V6_muralla")
mat_saetera = bpy.data.materials.new("V6_saetera")
mat_tapial = bpy.data.materials.new("V6_tapial")
mat_sillar = bpy.data.materials.new("V6_sillar")
mat_arco = bpy.data.materials.new("V6_arco")
salida = bpy.data.collections.new("Muralla_1229")
bpy.context.scene.collection.children.link(salida)
objs = []
for m in (muro, almenas, alb, puentes, saeteras, remates, tapial, sillar, del_arco, cristo_muro, juntas, *dovelas, *puerta_madera, *puerta_hierro):
    if not m.f:
        continue
    me = bpy.data.meshes.new(m.nombre)
    me.from_pydata([v + D for v in m.v], [], m.f)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # UV de proyeccion triplanar en metros del mundo: 3 m por repeticion en la piedra y 24 m en el tapial (sin mosaico visible)
    metros = 24.0 if m is tapial or m is sillar else 12.8 if m is del_arco else 3.0
    uv = bm.loops.layers.uv.new("UVMap")
    for cara in bm.faces:
        nx, ny, nz = abs(cara.normal.x), abs(cara.normal.y), abs(cara.normal.z)
        for lazo in cara.loops:
            p = lazo.vert.co + D
            u, v = (p.y, p.z) if nx >= ny and nx >= nz else (p.x, p.z) if ny >= nz else (p.x, p.y)
            mu, mv = (32.6, 8.0) if m is cristo_muro or m is sillar else (1.1, 1.1) if m in dovelas else (metros, metros)
            lazo[uv].uv = (u / mu, v / mv)
    bm.to_mesh(me)
    bm.free()
    nombre_mat = ("V6_cristo_dorado" if m is cristo_muro else "V6_cristo_junta" if m is juntas else
                  f"V6_cristo_piedra_{dovelas.index(m)}" if m in dovelas else
                  "V6_cristo_madera" if m in puerta_madera else "V6_cristo_hierro" if m in puerta_hierro else None)
    me.materials.append((bpy.data.materials.get(nombre_mat) or bpy.data.materials.new(nombre_mat)) if nombre_mat else mat_saetera if m is saeteras else mat_tapial if m is tapial else mat_sillar if m is sillar else mat_arco if m is del_arco else mat)
    o = bpy.data.objects.new(m.nombre, me)
    salida.objects.link(o)
    objs.append(o)
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.fbx(
    filepath=str(ARTE / "V6_Muralla_Torres.fbx"), use_selection=True, object_types={"MESH"},
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", global_scale=1.0,
    axis_forward="-Z", axis_up="Y", use_space_transform=True, bake_space_transform=True,
    mesh_smooth_type="FACE", use_tspace=False, path_mode="STRIP", embed_textures=False,
    add_leaf_bones=False, bake_anim=False, use_custom_props=False)

PLAN.mkdir(parents=True, exist_ok=True)
json.dump(huellas_torres, open(PLAN / "huellas_torres.json", "w"))
unity = lambda q: [round(q.x + D.x, 1), round(q.y + D.y, 1)]      # (x_v6 + 6, y_v6 - 102) = (x, z) de Unity antes del giro del modelo
json.dump({
    "cortina_m": round(TOTAL, 1),
    "torres_del_levantamiento": [[round(q.x, 1), round(q.y, 1)] for q in torres_dato],
    "torres_del_lienzo": [{"s": round(s, 1), "v6": [round(c.x, 1), round(c.y, 1)]} for s, c, t, n in torres],
    "albarranas": [{"s": round(s, 1), "v6": [round((c + n * ALB_GAP).x, 1), round((c + n * ALB_GAP).y, 1)]} for s, c, t, n in albarranas],
}, open(PLAN / "plan.json", "w"), indent=1)
print(f"[murallas_1229] cortina {TOTAL:.0f} m; torres del levantamiento {len(torres_dato)}; torres nuevas del lienzo {len(torres)}; "
      f"albarranas nuevas {len(albarranas)}; almenas {len(almenas.f) // 6}; vertices {sum(len(m.v) for m in (muro, almenas, alb, puentes, saeteras, remates, tapial))}; rehechas con foto o lamina {sorted(FOTOGRAFIADAS)}; nuevas por planta Aire y Socorro; torres cerradas {len(hechas) - cerradas_antes}; con nombre {sorted(nombres_usados)}")
