"""Cara de la torre que da a la plaza de San Jorge y ala larga, segun referencias/otras (o11, o15, o17, o19).

Sustituye el lado derecho inventado de ga04. Medidas estimadas sobre las fotos.
blender -b ../blender/golfines_abajo_v2.blend -P ga05_lado_san_jorge.py
"""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

AQUI = Path(__file__).resolve().parent
codigo = (AQUI / "ga04_paredes.py").read_text(encoding="utf-8")
# se reutiliza ga04 sin su lado derecho de la torre y sin guardar todavia
i, j = codigo.index("t_der = Cara("), codigo.index("t_izq = Cara(")
codigo = codigo[:i] + codigo[j:]
codigo = codigo.replace("(t_tras, 5.5, 11.5), (t_der, -0.35, 6.0), ", "(t_tras, 5.5, 11.5), ")
codigo = codigo.replace("golfines_abajo_v3.blend", "golfines_abajo_v4.blend")
guardar = codigo[codigo.index("bpy.ops.wm.save_as_mainfile"):]
exec(compile(codigo.replace(guardar, ""), "ga04", "exec"))

B = {k: bmesh.new() for k in MATS}                  # noqa: F821  (definido por ga04)
Y0, Y1, X = -0.35, 6.0, 11.5
t = Cara("y", X, 1)                                  # noqa: F821
yy = lambda f: Y0 + (Y1 - Y0) * f                    # fraccion del ancho -> Y

# galeria tambien en los costados de la torre
torre = bpy.data.objects["GA_torre"]
for f in (0.285, 0.70):
    c, TH = yy(f), 22.5
    perfil = [(c - 1.05, TH - 2.4), (c - 1.05, TH - 1.1)]
    perfil += [(c - 1.05 * math.cos(math.pi * k / 12), TH - 1.1 + 0.45 * math.sin(math.pi * k / 12)) for k in range(1, 12)]
    perfil += [(c + 1.05, TH - 1.1), (c + 1.05, TH - 2.4)]
    b = bmesh.new()
    ini = [b.verts.new((5.0, y, z)) for y, z in perfil]
    fin = [b.verts.new((12.2, y, z)) for y, z in perfil]
    b.faces.new(ini)
    b.faces.new(fin[::-1])
    for k in range(len(perfil)):
        n = (k + 1) % len(perfil)
        b.faces.new((ini[k], fin[k], fin[n], ini[n]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    me = bpy.data.meshes.new("corte")
    b.to_mesh(me)
    b.free()
    me.materials.append(bpy.data.materials["GA_hueco"])
    corte = bpy.data.objects.new("corte", me)
    sc.collection.objects.link(corte)                # noqa: F821
    mod = torre.modifiers.new("hueco", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", corte
    bpy.context.view_layer.objects.active = torre
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(corte)

pano(t, Y0, Y1, 22.5, cornisa=False)                 # noqa: F821
t.caja("talla", Y0, Y1, -0.02, 0.09, 19.95, 20.1)
ventanita(t, yy(0.43), 0.6, 17.35, 0.95)             # noqa: F821
ventanita(t, yy(0.47), 0.6, 9.5, 1.3)                # noqa: F821
# matacan sobre tres canes
c = yy(0.52)
t.caja("talla", c - 1.15, c + 1.15, 0.0, 1.05, 16.35, 17.25)
for a in (c - 0.95, c, c + 0.95):
    for k, sal in enumerate((0.9, 0.65, 0.4, 0.2)):
        t.caja("talla", a - 0.14, a + 0.14, 0.0, sal, 16.35 - (k + 1) * 0.47, 16.35 - k * 0.47)
balcon(t, yy(0.4), 5.4)                              # noqa: F821
reja(t, yy(0.4), 1.8, 0.75, 2.5)                     # noqa: F821

# ala larga de dos plantas con balcones
ala = Cara("y", 11.42, 1)                            # noqa: F821
LARGO, ALERO = 24.0, 10.0
cuerpo = bmesh.new()
bmesh.ops.create_cube(cuerpo, size=1.0, matrix=Matrix.Translation(((5.82 + 11.42) / 2, (Y1 + LARGO) / 2, ALERO / 2))
                      @ Matrix.Diagonal((11.42 - 5.82, LARGO - Y1, ALERO, 1)))
me = bpy.data.meshes.new("GA_ala_san_jorge")
cuerpo.to_mesh(me)
cuerpo.free()
enlucido = bpy.data.materials["GA_silleria"].copy()
enlucido.name = "GA_enlucido"
for nodo in enlucido.node_tree.nodes:
    if nodo.type == "VECT_MATH" and nodo.operation == "MULTIPLY" and nodo.inputs[0].is_linked \
            and nodo.inputs[0].links[0].from_node.type == "TEX_IMAGE":
        nodo.inputs[1].default_value = (1.18, 0.98, 0.76)
me.materials.append(enlucido)
sc.collection.objects.link(bpy.data.objects.new(me.name, me))   # noqa: F821

for y in (8.6, 14.4, 21.0):
    balcon(ala, y, 5.4)                              # noqa: F821
    reja(ala, y, 1.4, 0.75, 2.4)                     # noqa: F821
ala.caja("sill", Y1, LARGO, -0.02, 0.07, 0.0, 0.5)
ala.caja("talla", Y1, LARGO, -0.02, 0.22, ALERO - 0.18, ALERO + 0.05)
ala.caja("hierro", 11.55, 11.69, 0.05, 0.17, 0.2, ALERO - 0.2)          # bajante
# trasera y lado interior del ala
fin_ala = Cara("x", LARGO, 1)                        # noqa: F821
reja(fin_ala, 8.6, 1.2, 1.2, 1.6)                    # noqa: F821
reja(fin_ala, 8.6, 1.2, 5.8, 1.8)                    # noqa: F821
interior = Cara("y", 5.82, -1)                       # noqa: F821
for y in (11.0, 16.0, 21.0):
    reja(interior, y, 1.1, 1.3, 1.5)                 # noqa: F821
    reja(interior, y, 1.2, 5.8, 1.8)                 # noqa: F821
tejado(5.65, 11.8, Y1 + 0.02, LARGO + 0.3, ALERO + 0.05, 1.6)           # noqa: F821
for k in range(int((LARGO - Y1) / 0.3)):             # cobijas del alero
    ala.caja("teja", Y1 + 0.08 + k * 0.3, Y1 + 0.23 + k * 0.3, -0.2, 0.42, ALERO + 0.05, ALERO + 0.16)

for k, bm in B.items():
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"GA_sanjorge_{k}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials[MATS[k]])            # noqa: F821
    sc.collection.objects.link(bpy.data.objects.new(me.name, me))   # noqa: F821

exec(compile(guardar, "guardar", "exec"))
