"""Video orbital de 10 s alrededor del la iglesia del Convento de San Pablo (Blender, EEVEE). Abre blender/iglesia_v1.blend.

blender -b --factory-startup -P herramientas/sp03_video.py        -> fotogramas en la carpeta FOTOGRAMAS (variable de entorno)
y despues ffmpeg -framerate 24 -i f%04d.png -c:v libx264 -pix_fmt yuv420p san_pablo_10s.mp4
"""
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
RAIZ = Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(RAIZ / "blender" / "iglesia_v1.blend"))
sc = bpy.context.scene
FPS, SEG = 24, 10
N = FPS * SEG
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.image_settings.file_format = "PNG"
try:
    sc.eevee.taa_render_samples = 24
except Exception:
    pass
cam = bpy.data.objects.new("orbita", bpy.data.cameras.new("orbita"))
cam.data.lens = 34
cam.data.clip_end = 800
sc.collection.objects.link(cam)
sc.camera = cam
for w in sc.world.node_tree.nodes:
    if w.type == "BACKGROUND":
        w.inputs["Strength"].default_value = 1.4
# la orbita empieza frente a la portada (lado oeste) y da una vuelta completa
a0 = math.radians(180.0)
radio, alto = 50.0, 20.0
objetivo = Vector((0.0, 6.0, 8.0))                 # centro de la iglesia; la portada (oeste) queda al comienzo
carpeta = Path(os.environ["FOTOGRAMAS"])
carpeta.mkdir(parents=True, exist_ok=True)
for f in range(N):
    a = a0 - 2 * math.pi * f / N                      # sentido horario visto desde arriba
    cam.location = (objetivo.x + radio * math.cos(a), objetivo.y + radio * math.sin(a), objetivo.z + alto + 4.0 * math.sin(2 * math.pi * f / N))
    cam.rotation_euler = (objetivo - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(carpeta / f"f{f:04d}.png")
    bpy.ops.render.render(write_still=True)
print("fotogramas", N)
