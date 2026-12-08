"""Vuelta de 360 grados a 20 m de los muros, camara a media altura mirando al palacio.

blender -b ../blender/golfines_abajo_v4.blend -P ga06_video_v4.py -- prueba | todo
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

RAIZ = Path(__file__).resolve().parent.parent
modo = sys.argv[sys.argv.index("--") + 1]
sc = bpy.context.scene
X0, X1, Y0, Y1 = -12.5, 11.5, -1.2, 24.0         # planta del palacio
D, ALTURA, N = 20.0, 11.0, 360                    # distancia a los muros, altura, fotogramas (15 s a 24 fps)
OBJ = Vector(((X0 + X1) / 2, (Y0 + Y1) / 2, 11.0))

# recorrido: paralelo a la planta a distancia D, con las esquinas redondeadas
cuarto = math.pi * D / 2
tramos = [("r", (OBJ.x, Y0 - D), (X1, Y0 - D)), ("a", (X1, Y0), -90), ("r", (X1 + D, Y0), (X1 + D, Y1)),
          ("a", (X1, Y1), 0), ("r", (X1, Y1 + D), (X0, Y1 + D)), ("a", (X0, Y1), 90),
          ("r", (X0 - D, Y1), (X0 - D, Y0)), ("a", (X0, Y0), 180), ("r", (X0, Y0 - D), (OBJ.x, Y0 - D))]
largos = [math.dist(t[1], t[2]) if t[0] == "r" else cuarto for t in tramos]


def punto(s):
    for t, largo in zip(tramos, largos):
        if s <= largo:
            f = s / largo
            if t[0] == "r":
                return t[1][0] + (t[2][0] - t[1][0]) * f, t[1][1] + (t[2][1] - t[1][1]) * f
            a = math.radians(t[2] + 90 * f)
            return t[1][0] + D * math.cos(a), t[1][1] + D * math.sin(a)
        s -= largo
    return tramos[-1][2]


suelo = bpy.data.objects["GA_suelo"]
suelo.scale = (5, 5, 1)                            # el empedrado original no llegaba a todo el recorrido
suelo.location.z = 0
relleno = bpy.data.objects.new("Relleno", bpy.data.lights.new("Relleno", "SUN"))
relleno.data.energy = 1.2                          # para que la trasera no quede a oscuras
relleno.rotation_euler = (math.radians(55), 0, math.radians(140))
sc.collection.objects.link(relleno)

cam = sc.camera
cam.data.lens, cam.data.shift_y = 19, 0
cam.rotation_mode = "QUATERNION"
previo = None
sc.frame_start, sc.frame_end = 1, N
for i in range(N):
    x, y = punto(sum(largos) * i / N)
    cam.location = (x, y, ALTURA)
    q = (OBJ - Vector((x, y, ALTURA))).to_track_quat("-Z", "Y")
    if previo:
        q.make_compatible(previo)
    previo = q
    cam.rotation_quaternion = q
    cam.keyframe_insert("location", frame=i + 1)
    cam.keyframe_insert("rotation_quaternion", frame=i + 1)

sc.render.engine = "CYCLES"                        # EEVEE no compila sus shaders en este equipo
sc.cycles.device, sc.cycles.samples = "CPU", 12
sc.cycles.use_denoising = True
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 960
sc.render.fps = 24
sc.render.image_settings.file_format = "PNG"

cuadros = Path(sys.argv[sys.argv.index("--") + 2])
if modo == "prueba":
    for f in (1, 91, 181, 271):
        sc.frame_set(f)
        sc.render.filepath = str(cuadros / f"p{f:03d}.png")
        bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = str(cuadros / "f")
    bpy.ops.render.render(animation=True)
