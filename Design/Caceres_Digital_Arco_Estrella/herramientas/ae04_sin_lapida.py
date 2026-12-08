"""Paso 4 (pedido por Jorge): quita la lapida a la derecha del arco, que parecia una rejilla.

blender -b ../blender/arco_estrella_conjunto.blend -P ae04_sin_lapida.py
"""
from pathlib import Path
import bpy
from mathutils import Vector

RAIZ = Path(__file__).resolve().parent.parent
for nombre in ("AE_lapida", "AE_lapida_texto"):
    if nombre in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[nombre])
bpy.ops.wm.save_mainfile()
sc = bpy.context.scene
cam = sc.camera
for nombre, d, h, lente in (("completo_plaza_mayor", (-4, -62, -0.5), (-11.5, -8, 4.5), 36),
                            ("completo_arco", (4.0, -33, -3.2), (-4.5, -2, 4.5), 30)):
    cam.location = Vector(d)
    cam.rotation_euler = (Vector(h) - Vector(d)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lente
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    sc.render.filepath = str(RAIZ / "renders" / f"{nombre}.png")
    bpy.ops.render.render(write_still=True)
