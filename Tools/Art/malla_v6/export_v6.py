"""Exporta a Unity la malla V6 de «Malla ciudad antigua» con las siete zonas del piloto.

Ejecutar con Blender 5.3 sobre el piloto (no lo guarda ni lo modifica):
  blender -b "Malla ciudad antigua/Santa Maria piloto/QAZRIX_Piloto_v6_siete_zonas.blend" -P Tools/Art/malla_v6/export_v6.py

Todo sale de las mallas tal cual: terreno y rio de V6, edificios y muralla de V6 (con los recortes y huecos del piloto)
y las siete zonas detalladas. Coordenadas Unity de Z01 = (x_v6 + 6, z_v6 - 40, y_v6 - 102).
"""
import bpy, json, math, shutil
from collections import defaultdict
from pathlib import Path
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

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
    volumenes.append((nombre, o["mat"] == "Muralla", verts, caras))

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


tv, tc = del_obj(next(n for n, o in objetos.items() if o["mat"] == "Terreno"))
exportar([malla("V6_terreno", tv, tc, material_v6("V6_terreno"))], "V6_Terreno.fbx")
av, ac = del_obj(next(n for n, o in objetos.items() if o["mat"] == "Agua"))
exportar([malla("V6_agua", av, ac, material_v6("V6_agua"))], "V6_Agua.fbx")

mat_ed, mat_mu = material_v6("V6_edificio"), material_v6("V6_muralla")
exportar([malla(n, v, c, mat_ed) for n, muro, v, c in volumenes if not muro], "V6_Edificios.fbx")
exportar([malla(n, v, c, mat_mu) for n, muro, v, c in volumenes if muro], "V6_Muralla.fbx")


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

# Zonas detalladas: celdas de 1 m ocupadas por algo que levanta mas de 2 m sobre el terreno.
suelo = BVHTree.FromPolygons(tv, tc)


def cota_suelo(x, y):
    hit = suelo.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))[0]
    return hit.z if hit else 0.0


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
            n = max(1, int(max((a - b).length, (b - c).length, (c - a).length) / 0.5))
            n = min(n, 200)
            for i in range(n + 1):
                for j in range(n + 1 - i):
                    q = a + (b - a) * (i / n) + (c - a) * (j / n)
                    celda = (math.floor(q.x + DX), math.floor(q.y + DY))
                    if celda in ocupadas:
                        continue
                    if celda not in piso:
                        piso[celda] = cota_suelo(celda[0] + 0.5 - DX, celda[1] + 0.5 - DY)
                    if q.z > piso[celda] + 2.0:
                        ocupadas.add(celda)

xs = [v.x + DX for v in tv]
zs = [v.y + DY for v in tv]
json.dump({"westX": min(xs), "southZ": min(zs), "width": max(xs) - min(xs), "depth": max(zs) - min(zs),
           "parts": partes, "zoneCells": [c for celda in sorted(ocupadas) for c in celda]},
          open(DATOS / "z01_v6_huellas.json", "w"), separators=(",", ":"))


# ---------------------------------------------------------------- zonas detalladas
def srgb(c):
    return [round(12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055, 4) for x in c[:3]]


materiales, copiadas = {}, {}


def describir(m):
    if m.name in materiales:
        return materiales[m.name]
    d = {"name": m.name, "texture": "", "color": [1, 1, 1], "box": 0.0, "smooth": 0.08}
    nodos = m.node_tree.nodes if m.use_nodes else []
    bsdf = next((n for n in nodos if n.type == "BSDF_PRINCIPLED"), None)
    img = next((n for n in nodos if n.type == "TEX_IMAGE" and n.image), None)
    if img:
        ruta = Path(bpy.path.abspath(img.image.filepath)).resolve()
        if ruta.exists():
            if ruta not in copiadas:
                copiadas[ruta] = f"{ruta.parent.name}_{ruta.name}"
                shutil.copyfile(ruta, TEX / copiadas[ruta])
            d["texture"] = copiadas[ruta]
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
                    uv.data[li].uv = (co[i] * d["box"], co[j] * d["box"])
        mw = o.matrix_world.copy()
        me.transform(Matrix.Translation(D) @ mw)
        if mw.determinant() < 0:
            me.flip_normals()
        nuevo = bpy.data.objects.new(f"{zona}__{o.name}", me)
        salida.objects.link(nuevo)
        zonas.append(nuevo)
exportar(zonas, "V6_Zonas.fbx")
json.dump({"materials": list(materiales.values())}, open(ARTE / "v6_materiales.json", "w"), indent=1)

print("V6 EXPORTADA: edificios", sum(not v[1] for v in volumenes), "muralla", sum(v[1] for v in volumenes),
      "quitados por zonas", quitados, "huellas", len(partes), "celdas de zonas", len(ocupadas),
      "piezas de zonas", len(zonas), "materiales", len(materiales), "texturas", len(copiadas))
