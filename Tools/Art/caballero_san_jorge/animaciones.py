"""Animaciones del caballero: andar, correr, saltar, agacharse, escalar y morir (30 fps, sin desplazamiento: lo pone el juego).

Ángulos en grados sobre los ejes del mundo (frente = -Y). En X: negativo lleva una pierna o un brazo hacia delante y
positivo dobla la rodilla o inclina el tronco. En Y (abrir brazos): negativo el izquierdo, positivo el derecho.
"""
import math

import bpy
from mathutils import Matrix, Vector

FPS = 30
PIES = ("LeftFoot", "RightFoot")


def suave(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def extremidades(lado, muslo=0.0, rodilla=0.0, pie=0.0, brazo=0.0, codo=0.0, abre=0.0):
    n = "Left" if lado == "izq" else "Right"
    return {f"{n}UpperLeg": (muslo, 0), f"{n}LowerLeg": (rodilla, 0), f"{n}Foot": (pie, 0),
            f"{n}UpperArm": (brazo, -abre if lado == "izq" else abre), f"{n}LowerArm": (codo, 0)}


def tronco(columna=0.0, pecho=0.0, cabeza=0.0):
    return {"Spine": (columna, 0), "Chest": (pecho, 0), "Head": (cabeza, 0)}


def andar(p):
    r = tronco(4, 1, -4)
    for lado, f in (("izq", p), ("der", p + 0.5)):
        s, c = math.sin(2 * math.pi * f), math.cos(2 * math.pi * f)
        muslo, rodilla = -27 * s, 6 + 48 * max(0.0, c) ** 2
        r.update(extremidades(lado, muslo, rodilla, -(muslo + rodilla) * 0.75, 22 * s, -12 - 14 * max(0.0, -s)))
    return r, None


def correr(p):
    r = tronco(14, 4, -14)
    for lado, f in (("izq", p), ("der", p + 0.5)):
        s, c = math.sin(2 * math.pi * f), math.cos(2 * math.pi * f)
        muslo, rodilla = -44 * s - 8, 18 + 88 * max(0.0, c) ** 1.5
        r.update(extremidades(lado, muslo, rodilla, -(muslo + rodilla) * 0.55, 46 * s, -72 - 12 * max(0.0, -s), 6))
    return r, 0.07 * abs(math.sin(2 * math.pi * p)) ** 1.5      # los dos pies en el aire entre zancada y zancada


def postura(muslo=0.0, rodilla=0.0, pie=0.0, brazo=0.0, codo=-8.0, abre=0.0, columna=0.0, pecho=0.0, cabeza=0.0):
    r = tronco(columna, pecho, cabeza)
    for lado in ("izq", "der"):
        r.update(extremidades(lado, muslo, rodilla, pie, brazo, codo, abre))
    return r


DE_PIE = postura()
AGACHADO = postura(muslo=-78, rodilla=112, pie=-34, brazo=-22, codo=-48, abre=8, columna=30, pecho=10, cabeza=-30)
IMPULSO = postura(muslo=-48, rodilla=72, pie=-24, brazo=38, codo=-25, columna=24, cabeza=-14)
DESPEGUE = postura(muslo=4, rodilla=4, pie=34, brazo=-125, codo=-20, abre=10, columna=-4, cabeza=-6)
EN_EL_AIRE = postura(muslo=-55, rodilla=85, pie=10, brazo=-70, codo=-40, abre=22, columna=10, cabeza=-6)
CAIDA = postura(muslo=-20, rodilla=20, pie=14, brazo=-50, codo=-30, abre=30, columna=6, cabeza=-2)


def entre(claves, fotograma):
    """Pose interpolada entre (fotograma, postura)."""
    for (f0, a), (f1, b) in zip(claves, claves[1:]):
        if f0 <= fotograma <= f1:
            t = suave((fotograma - f0) / (f1 - f0))
            return {k: tuple(x + (y - x) * t for x, y in zip(a[k], b[k])) for k in a}
    return claves[-1][1]


def saltar(p):
    return entre([(0, DE_PIE), (6, IMPULSO), (10, DESPEGUE), (17, EN_EL_AIRE), (24, CAIDA), (28, IMPULSO), (36, DE_PIE)], p * 36), None


def agacharse(p):
    r = entre([(0, DE_PIE), (12, AGACHADO), (36, AGACHADO)], p * 36)
    if p * 36 > 12:                                            # agachado, respirando
        aliento = 1.6 * math.sin((p * 36 - 12) / 24 * 2 * math.pi)
        r = dict(r, Chest=(r["Chest"][0] + aliento, 0))
    return r, None


def escalar(p):
    r = tronco(6, -2, -22)
    a = 0.5 + 0.5 * math.sin(2 * math.pi * p)                  # 1: brazo izquierdo y pierna derecha arriba
    for lado, alto_brazo, alto_pierna in (("izq", a, 1 - a), ("der", 1 - a, a)):
        muslo, rodilla = -18 - 66 * alto_pierna, 24 + 80 * alto_pierna
        r.update(extremidades(lado, muslo, rodilla, -(muslo + rodilla) * 0.5 + 10, -108 - 55 * alto_brazo, -62 + 50 * alto_brazo, 14))
    return r, 0.05 * math.sin(4 * math.pi * p)


def muerte(cadera=0.0, izq=(), der=(), columna=0.0, pecho=0.0, cabeza=0.0):
    """izq y der: (muslo, rodilla, pie, brazo, codo, abre)."""
    r = tronco(columna, pecho, cabeza)
    r["Hips"] = (cadera, 0)
    r.update(extremidades("izq", *izq))
    r.update(extremidades("der", *der))
    return r


EN_PIE = muerte(izq=(0, 0, 0, 0, -8, 0), der=(0, 0, 0, 0, -8, 0))
GOLPE = muerte(-4, (-6, 12, 0, -35, -45, 30), (8, 20, 0, -20, -55, 35), columna=-14, pecho=-8, cabeza=-22)
DE_RODILLAS = muerte(8, (-12, 108, -10, -8, -20, 12), (-4, 100, -8, -5, -15, 10), columna=14, pecho=8, cabeza=26)
# boca abajo (cadera girada 86 grados): un brazo queda hacia delante y el otro pegado al cuerpo
EN_EL_SUELO = muerte(86, (-2, 6, 30, -168, -10, 6), (4, 22, 30, -2, -12, 6), columna=2, pecho=0, cabeza=-6)


def morir(p):
    return entre([(0, EN_PIE), (6, GOLPE), (18, DE_RODILLAS), (24, DE_RODILLAS), (38, EN_EL_SUELO), (48, EN_EL_SUELO)], p * 48), None


# nombre: (función de la fase 0..1, fotogramas, en bucle, pisa el suelo)
CLIPS = {"Andar": (andar, 32, True, True), "Correr": (correr, 20, True, True), "Saltar": (saltar, 36, False, False),
         "Agacharse": (agacharse, 36, False, True), "Escalar": (escalar, 40, True, False), "Morir": (morir, 48, False, False)}


def _orden(esqueleto):
    return sorted(esqueleto.pose.bones, key=lambda b: len(b.parent_recursive))


def _gira(pb, matriz):
    bpy.context.view_layer.update()
    p = pb.head.copy()
    pb.matrix = Matrix.Translation(p) @ matriz @ Matrix.Translation(-p) @ pb.matrix


def _suelo(esqueleto):
    bpy.context.view_layer.update()
    return min(min(esqueleto.pose.bones[n].head.z - 0.09, esqueleto.pose.bones[n].tail.z - 0.03) for n in PIES)


def _bajo(esqueleto):
    """Cota del punto más bajo de la malla en la pose actual."""
    dg = bpy.context.evaluated_depsgraph_get()
    malla = next(o for o in esqueleto.children if o.type == "MESH").evaluated_get(dg)
    return min(v.co.z for v in malla.data.vertices)


def posar(esqueleto, pose):
    for pb in _orden(esqueleto):
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix.Identity(4)
    for pb in _orden(esqueleto):
        x, y = pose.get(pb.name, (0, 0))
        if x or y:
            _gira(pb, Matrix.Rotation(math.radians(x), 4, "X") @ Matrix.Rotation(math.radians(y), 4, "Y"))


def _sube(esqueleto, cuanto):
    cadera = esqueleto.pose.bones["Hips"]
    bpy.context.view_layer.update()
    cadera.matrix = Matrix.Translation(Vector((0, 0, cuanto))) @ cadera.matrix


def crear(esqueleto):
    """Una acción por clip, con todos los huesos clavados en cada fotograma."""
    esqueleto.animation_data_create()
    bpy.context.scene.render.fps = FPS
    acciones = {}
    for nombre, (funcion, largo, bucle, pisa) in CLIPS.items():
        accion = bpy.data.actions.new(nombre)
        accion.use_fake_user = True
        esqueleto.animation_data.action = accion
        anterior = {}
        for f in range(largo + 1):
            fase = f / largo
            pose, alza = funcion(fase % 1.0 if bucle else fase)
            posar(esqueleto, pose)
            if nombre == "Saltar":
                # en el sitio: agachado, los pies siguen en el suelo; en el aire la altura la pone el juego
                alza = -_suelo(esqueleto) if f <= 10 or f >= 26 else (-_suelo(esqueleto)) * (1 - suave((f - 10) / 5)) if f < 18 else (-_suelo(esqueleto)) * suave((f - 18) / 8)
            elif nombre == "Morir":
                alza = -_bajo(esqueleto)
            elif pisa:
                alza = -_suelo(esqueleto) + (alza or 0.0)
            _sube(esqueleto, alza or 0.0)
            bpy.context.view_layer.update()
            for pb in esqueleto.pose.bones:
                q = pb.rotation_quaternion.copy()
                if pb.name in anterior:
                    q.make_compatible(anterior[pb.name])
                    pb.rotation_quaternion = q
                anterior[pb.name] = q
                pb.keyframe_insert("rotation_quaternion", frame=f)
                if pb.name == "Hips":
                    pb.keyframe_insert("location", frame=f)
        acciones[nombre] = accion
    esqueleto.animation_data.action = None
    posar(esqueleto, {})
    return acciones


def video(escena, esqueleto, acciones, camara, carpeta):
    """Fotogramas de todos los clips seguidos, para revisarlos (motor rápido, con el nombre de cada uno)."""
    escena.render.engine = "BLENDER_WORKBENCH"
    escena.display.shading.light = "STUDIO"
    escena.display.shading.color_type = "MATERIAL"
    escena.display.shading.show_shadows = True
    escena.render.film_transparent = False
    escena.render.resolution_x, escena.render.resolution_y = 960, 720
    letras = bpy.data.curves.new("rotulo", "FONT")
    letras.size = 0.17
    letras.align_x = "CENTER"
    rotulo = bpy.data.objects.new("rotulo", letras)
    escena.collection.objects.link(rotulo)
    rotulo.location = (0, 0, 2.32)
    rotulo.rotation_euler = (math.radians(90), 0, math.radians(58))
    pared = None
    camara.location = (4.3, -2.7, 1.45)
    camara.rotation_euler = (Vector((0, 0, 1.12)) - camara.location).to_track_quat("-Z", "Y").to_euler()
    camara.data.lens = 55
    n = 0
    for nombre, accion in acciones.items():
        funcion, largo, bucle, _ = CLIPS[nombre]
        letras.body = nombre
        if nombre == "Escalar" and pared is None:
            bpy.ops.mesh.primitive_cube_add(location=(0, -0.62, 1.5))
            pared = bpy.context.object
            pared.scale = (0.9, 0.05, 1.5)
            piedra = bpy.data.materials.new("pared")
            piedra.diffuse_color = (0.22, 0.20, 0.17, 1)
            pared.data.materials.append(piedra)
        if pared is not None:
            pared.hide_render = nombre != "Escalar"
        # escalando se mira desde detrás: por delante taparía la pared
        camara.location = (3.0, 3.9, 1.6) if nombre == "Escalar" else (4.3, -2.7, 1.45)
        camara.rotation_euler = (Vector((0, 0, 1.12)) - camara.location).to_track_quat("-Z", "Y").to_euler()
        rotulo.rotation_euler.z = math.radians(142 if nombre == "Escalar" else 58)
        esqueleto.animation_data.action = accion
        if accion.slots:
            esqueleto.animation_data.action_slot = accion.slots[0]
        veces = 3 if bucle else (1 if nombre == "Morir" else 2)
        for _ in range(veces):
            for f in range(largo):
                escena.frame_set(f)
                # solo en el vídeo: se levanta al saltar para que se entienda
                t = (f - 10) / 16
                esqueleto.location.z = 0.55 * 4 * t * (1 - t) if nombre == "Saltar" and 0 < t < 1 else 0.0
                escena.render.filepath = str(carpeta / f"f{n:04d}.png")
                bpy.ops.render.render(write_still=True)
                n += 1
    esqueleto.location.z = 0.0
    return n
