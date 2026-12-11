"""Video orbital de 10 s alrededor del palacio de las Veletas (Blender, EEVEE). Abre blender/veletas_v2.blend.

blender -b --factory-startup -P herramientas/ve05_video.py        -> fotogramas en la carpeta FOTOGRAMAS (variable de entorno)
y despues ffmpeg -framerate 24 -i f%04d.png -c:v libx264 -pix_fmt yuv420p veletas_10s.mp4
"""
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
RAIZ = Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(RAIZ / "blender" / "veletas_v2.blend"))
sc = bpy.context.scene
FPS, SEG = 24, 10
N = FPS * SEG
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.image_settings.file_format = "PNG"
try:
    sc.eevee.taa_render_samples = 24
except Exception:
    pass
centro = None
for o in bpy.data.objects:
    if o.name == "Veletas_Cubierta":
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        centro = sum(vs, Vector()) / len(vs)
cam = bpy.data.objects.new("orbita", bpy.data.cameras.new("orbita"))
cam.data.lens = 34
cam.data.clip_end = 800
sc.collection.objects.link(cam)
sc.camera = cam
for w in sc.world.node_tree.nodes:
    if w.type == "BACKGROUND":
        w.inputs["Strength"].default_value = 1.4
# la orbita empieza frente a la fachada (normal hacia 154 grados: direccion local (cos, sin)) y da una vuelta completa
a0 = math.radians(154.0)
radio, alto = 72.0, 30.0
objetivo = Vector((centro.x, centro.y, centro.z - 9.0))
carpeta = Path(os.environ["FOTOGRAMAS"])
carpeta.mkdir(parents=True, exist_ok=True)
for f in range(N):
    a = a0 - 2 * math.pi * f / N                      # sentido horario visto desde arriba
    cam.location = (objetivo.x + radio * math.cos(a), objetivo.y + radio * math.sin(a), objetivo.z + alto + 4.0 * math.sin(2 * math.pi * f / N))
    cam.rotation_euler = (objetivo - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(carpeta / f"f{f:04d}.png")
    bpy.ops.render.render(write_still=True)
print("fotogramas", N)
