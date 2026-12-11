"""Palacio de las Veletas, paso 2: fachada principal, cornisa, balaustrada con pinaculos y quoins. PROVISIONAL.

Parte de ve01 (volumetria LiDAR + aljibe). La fachada principal es el lado "v+" del rectangulo (normal hacia el ONO): es el de
menor altura de muro (10,7 m, dos plantas) y el que tiene al vecino bajo a la derecha como en las fotos de Commons
(fachada_flavivsaetius_2022, fachada_jesusccastillo_2012). Posiciones medidas sobre la foto de 2012 corrigiendo la perspectiva
(la foto es oblicua: el error es de decimetros a metros; sin planos del edificio).
Cornisa, balaustrada de cermica verde y blanca y pinaculos: ficha municipal y fotos, en los cuatro lados (sin foto de los otros
lados: provisional).

blender -b --factory-startup -P herramientas/ve02_fachada.py
"""
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
_src = (AQUI / "ve01_palacio.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("# --- luz y cámaras")], "ve01", "exec"))

# ------------------------------------------------------------------ materiales de detalle
M_PIEDRA = mat_color("granito", (0.55, 0.5, 0.43))
M_MADERA = mat_color("madera", (0.09, 0.05, 0.035))
M_HIERRO = mat_color("hierro", (0.015, 0.014, 0.013))
M_VERDE = mat_color("ceramica_verde", (0.05, 0.38, 0.27))
M_BLANCO = mat_color("ceramica_blanca", (0.8, 0.8, 0.76))
M_LADRILLO = mat_color("ladrillo", (0.45, 0.2, 0.12))
M_HUECO = mat_color("hueco", (0.01, 0.009, 0.008))
M_ESCUDO = mat_color("escudo", (0.62, 0.58, 0.5))
M_EMP = mat_color("empedrado", (0.33, 0.31, 0.27))
M_ARCO = mat_color("arco_ciego", (0.36, 0.32, 0.27))
DET = {k: bmesh.new() for k in ("piedra", "madera", "hierro", "verde", "blanco", "ladrillo", "hueco", "escudo", "emp", "arco")}
MAT_DET = {"piedra": M_PIEDRA, "madera": M_MADERA, "hierro": M_HIERRO, "verde": M_VERDE, "blanco": M_BLANCO,
           "ladrillo": M_LADRILLO, "hueco": M_HUECO, "escudo": M_ESCUDO, "emp": M_EMP, "arco": M_ARCO}


class Lado:
    """Un lado del rectangulo: s a lo largo (de izquierda a derecha visto desde fuera), d hacia fuera, z sobre el suelo."""

    def __init__(self, nombre, tangente, normal, origen_uv, largo):
        self.nombre, self.O, self.largo = nombre, origen_uv, largo
        self.T, self.N = Vector((tangente[0], tangente[1], 0.0)), Vector((normal[0], normal[1], 0.0))

    def punto(self, s, d=0.0):
        u, v = self.O
        x, y = a_local(u, v)
        return Vector((x, y, 0.0)) + self.T * s + self.N * d

    def suelo(self, s):
        p = self.punto(s)
        return zc(suelo_en(OE + p.x, ON + p.y))

    def alero(self, s):
        v = [self._alero(min(max(s + k, 0.0), self.largo)) for k in (-3, -2, -1, 0, 1, 2, 3)]
        return sum(v) / len(v)

    def _alero(self, s):
        p = self.punto(s, -0.6)
        u = p.x * CT + p.y * ST
        v = -p.x * ST + p.y * CT
        return zc(altura(u, v, False))

    def caja(self, mat, s0, s1, d0, d1, z0, z1, base=None):
        """Caja entre s0..s1, d0..d1, z0..z1 (z sobre `base`, por defecto el suelo en el centro)."""
        g = self.suelo((s0 + s1) / 2) if base is None else base
        c = self.punto((s0 + s1) / 2, (d0 + d1) / 2)
        c.z = g + (z0 + z1) / 2
        rot = Matrix(((self.T.x, self.N.x, 0, 0), (self.T.y, self.N.y, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
        bmesh.ops.create_cube(DET[mat], size=1.0, matrix=Matrix.Translation(c) @ rot @ Matrix.Diagonal((s1 - s0, d1 - d0, z1 - z0, 1)))

    def cilindro(self, mat, s, d, z0, z1, r, seg=6, base=None):
        g = self.suelo(s) if base is None else base
        c = self.punto(s, d)
        c.z = g + (z0 + z1) / 2
        bmesh.ops.create_cone(DET[mat], cap_ends=True, segments=seg, radius1=r, radius2=r, depth=z1 - z0, matrix=Matrix.Translation(c))

    def piramide(self, mat, s, d, z0, z1, r, base=None):
        g = self.suelo(s) if base is None else base
        c = self.punto(s, d)
        c.z = g + (z0 + z1) / 2
        bmesh.ops.create_cone(DET[mat], cap_ends=True, segments=4, radius1=r, radius2=0.04, depth=z1 - z0,
                              matrix=Matrix.Translation(c) @ Matrix.Rotation(math.radians(45) + math.atan2(self.T.y, self.T.x), 4, "Z"))


lados = {
    "fachada": Lado("fachada", (-CT, -ST), (-ST, CT), (u1, v1), u1 - u0),           # v+, de NE a SO (izquierda a derecha desde fuera)
    "sur": Lado("sur", (ST, -CT), (ST, -CT), (u0, v0), 0),                          # v-, para los remates
    "este": Lado("este", (CT, ST), (CT, ST), (u1, v0), 0),                          # u+
    "oeste": Lado("oeste", (-ST, CT), (-CT, -ST), (u0, v1), 0),                     # u-
}
# tangentes y normales correctas por lado (visto desde fuera: izquierda -> derecha)
lados["sur"] = Lado("sur", (CT, ST), (ST, -CT), (u0, v0), u1 - u0)
lados["este"] = Lado("este", (-ST, CT), (CT, ST), (u1, v0), v1 - v0)
lados["oeste"] = Lado("oeste", (ST, -CT), (-CT, -ST), (u0, v1), v1 - v0)
L = lados["fachada"]

# ------------------------------------------------------------------ cornisa, balaustrada y pináculos en los cuatro lados
for lado in lados.values():
    n = int(lado.largo)
    for k in range(n):
        s0, s1 = k * lado.largo / n, (k + 1) * lado.largo / n
        sm = (s0 + s1) / 2
        e, g = lado.alero(sm), lado.suelo(sm)
        z = e - g
        lado.caja("piedra", s0, s1, -0.05, 0.28, z - 0.55, z - 0.02)                 # cornisa
        lado.caja("ladrillo", s0, s1, 0.02, 0.4, z - 0.02, z + 0.12)                 # zocalo de la balaustrada
        lado.caja("piedra", s0, s1, 0.02, 0.4, z + 1.0, z + 1.12)                    # pasamanos
    # balaustres de ceramica, alternando verde y blanco
    nb = int(lado.largo / 0.42)
    for k in range(nb):
        s = (k + 0.5) * lado.largo / nb
        e, g = lado.alero(s), lado.suelo(s)
        z = e - g
        lado.cilindro("verde" if k % 2 == 0 else "blanco", s, 0.2, z + 0.12, z + 1.0, 0.075, base=g)
    # pináculos cada ~4,2 m (de ladrillo, con remate de piedra)
    npn = max(2, round(lado.largo / 4.2))
    for k in range(npn + 1):
        s = k * lado.largo / npn
        e, g = lado.alero(min(max(s, 0.3), lado.largo - 0.3)), lado.suelo(min(max(s, 0.3), lado.largo - 0.3))
        z = e - g
        lado.caja("ladrillo", s - 0.28, s + 0.28, -0.06, 0.5, z - 0.1, z + 1.25)
        lado.piramide("piedra", s, 0.22, z + 1.25, z + 2.35, 0.34)

# ------------------------------------------------------------------ quoins en las dos esquinas de la fachada
for s_e, sg in ((0.0, 1), (L.largo, -1)):
    z_alt = L.alero(min(max(s_e, 0.3), L.largo - 0.3)) - L.suelo(min(max(s_e, 0.3), L.largo - 0.3))
    k, z = 0, 0.0
    while z < z_alt - 0.5:
        h_sillar = 0.5 if k % 2 == 0 else 0.42
        a_sillar = 0.75 if k % 2 == 0 else 0.45
        L.caja("piedra", s_e - 0.02 if sg > 0 else s_e - a_sillar, s_e + a_sillar if sg > 0 else s_e + 0.02, 0.0, 0.07, z, z + h_sillar - 0.03)
        z += h_sillar
        k += 1

# ------------------------------------------------------------------ huecos de la fachada (posiciones medidas en la foto de 2012)
def ventana_alta(s):
    L.caja("piedra", s - 0.9, s + 0.9, 0.0, 0.1, 5.6, 8.7)                         # recercado
    L.caja("hueco", s - 0.65, s + 0.65, 0.0, 0.14, 5.75, 8.35)
    L.caja("madera", s - 0.62, s + 0.62, 0.0, 0.16, 5.8, 8.3)
    L.caja("hueco", s - 0.02, s + 0.02, 0.0, 0.18, 5.8, 8.3)                       # montante
    L.caja("hueco", s - 0.62, s + 0.62, 0.0, 0.18, 7.0, 7.04)                      # travesano


def balcon(s, ancho):
    L.caja("piedra", s - ancho / 2, s + ancho / 2, 0.0, 0.85, 5.15, 5.45)          # losa
    L.caja("piedra", s - ancho / 2 + 0.2, s + ancho / 2 - 0.2, 0.0, 0.5, 4.7, 5.15)  # ménsula
    for lado_s in (-1, 1):
        L.caja("hierro", s + lado_s * (ancho / 2 - 0.03) - 0.02, s + lado_s * (ancho / 2 - 0.03) + 0.02, 0.0, 0.85, 5.45, 6.45)
    L.caja("hierro", s - ancho / 2, s + ancho / 2, 0.81, 0.85, 5.45, 6.45 - 0.9)
    L.caja("hierro", s - ancho / 2, s + ancho / 2, 0.81, 0.85, 6.4, 6.46)
    nbar = int(ancho / 0.14)
    for k in range(nbar + 1):
        L.cilindro("hierro", s - ancho / 2 + k * ancho / nbar, 0.83, 5.45, 6.45, 0.015, seg=4)


def reja(s, z0, z1, ancho, L=L):
    L.caja("piedra", s - ancho / 2 - 0.15, s + ancho / 2 + 0.15, 0.0, 0.08, z0 - 0.15, z1 + 0.15)
    L.caja("hueco", s - ancho / 2, s + ancho / 2, 0.0, 0.12, z0, z1)
    nb = int(ancho / 0.12)
    for k in range(nb + 1):
        L.cilindro("hierro", s - ancho / 2 + k * ancho / nb, 0.16, z0, z1, 0.016, seg=4)
    L.caja("hierro", s - ancho / 2, s + ancho / 2, 0.14, 0.18, (z0 + z1) / 2 - 0.02, (z0 + z1) / 2 + 0.02)


def escudo(s):
    L.caja("escudo", s - 0.75, s + 0.75, 0.0, 0.16, 6.2, 8.4)                      # cartela barroca (placa lisa: sin relieve medido)
    L.caja("piedra", s - 0.45, s + 0.45, 0.14, 0.2, 6.6, 7.9)
    L.caja("piedra", s - 0.4, s + 0.4, 0.0, 0.2, 8.4, 8.7)                         # corona


def puerta(s):
    L.caja("piedra", s - 1.55, s - 1.1, 0.0, 0.14, 0.0, 4.3)                        # jambas de granito
    L.caja("piedra", s + 1.1, s + 1.55, 0.0, 0.14, 0.0, 4.3)
    L.caja("piedra", s - 1.55, s + 1.55, 0.0, 0.14, 4.3, 4.65)                      # dintel
    L.caja("hueco", s - 1.1, s + 1.1, 0.0, 0.1, 0.0, 4.3)
    L.caja("madera", s - 1.05, s + 1.05, 0.0, 0.14, 0.0, 4.1)


def puerta_garaje(s):
    L.caja("piedra", s - 1.35, s + 1.35, 0.0, 0.1, 0.0, 3.4)
    L.caja("madera", s - 1.0, s + 1.0, 0.0, 0.14, 0.0, 3.0)


ventana_alta(3.9)
ventana_alta(13.1)
ventana_alta(22.9)
balcon(3.9, 3.5)
balcon(13.1, 3.4)
balcon(22.9, 2.7)
reja(3.9, 1.0, 2.7, 1.3)
reja(19.1, 1.1, 2.5, 1.2)
escudo(8.5)
escudo(17.9)
puerta(13.1)
puerta_garaje(22.9)
for s_v in (5.7,):                                       # ventanuco del lado izquierdo
    L.caja("piedra", s_v - 0.4, s_v + 0.4, 0.0, 0.07, 3.7, 4.5)
    L.caja("hueco", s_v - 0.3, s_v + 0.3, 0.0, 0.1, 3.8, 4.4)
for s_v in (20.9,):
    L.caja("piedra", s_v - 0.3, s_v + 0.3, 0.0, 0.07, 3.5, 4.1)
    L.caja("hueco", s_v - 0.2, s_v + 0.2, 0.0, 0.1, 3.6, 4.0)
L.caja("piedra", 10.3 - 0.45, 10.3 + 0.45, 0.0, 0.05, 1.9, 2.4)                    # lápida

# ------------------------------------------------------------------ patio con galeria (ficha municipal: cuadrado, 8 columnas toscanas,
# arcos de medio punto; sin fotos del patio en Commons: proporciones propias, provisional)
ia_ = [a for a in range(nu) for b in range(nv) if hueco[a][b]]
ib_ = [b for a in range(nu) for b in range(nv) if hueco[a][b]]
pu0, pu1, pv0, pv1 = us[min(ia_)], us[max(ia_) + 1], vs[min(ib_)], vs[max(ib_) + 1]
g_piso = sum(L.suelo(k * L.largo / 8) for k in range(9)) / 9
print(f"patio {pu1 - pu0:.1f} x {pv1 - pv0:.1f} m, suelo {g_piso:.1f}")
Z_COL, Z_CAP, Z_TOP = 3.3, 3.55, 4.7


def lado_patio(p0, p1):
    a0, a1 = Vector(a_local(*p0)), Vector(a_local(*p1))
    t = (a1 - a0).normalized()
    lado = Lado("patio", (t.x, t.y), (-t.y, t.x), (0, 0), (a1 - a0).length)
    lado.o = a0
    return lado


def arco_slices(lado, sm, r, z0, z_top, d0, d1, mat, n=9):
    for k in range(n):
        xa, xb = sm - r + 2 * r * k / n, sm - r + 2 * r * (k + 1) / n
        xc = (xa + xb) / 2
        za = z0 + math.sqrt(max(r * r - (xc - sm) ** 2, 0.0))
        lado.caja(mat, xa, xb, d0, d1, za, z_top, base=g_piso if lado.nombre == "patio" else None)


def arco_abierto(lado, sm, r, z0, d0, d1, mat, n=9):
    for k in range(n):                                    # hueco de medio punto: de z0 al intrados
        xa, xb = sm - r + 2 * r * k / n, sm - r + 2 * r * (k + 1) / n
        xc = (xa + xb) / 2
        lado.caja(mat, xa, xb, d0, d1, z0, z0 + math.sqrt(max(r * r - (xc - sm) ** 2, 0.0)))


ins = 0.9
esq = [(pu0 + ins, pv0 + ins), (pu1 - ins, pv0 + ins), (pu1 - ins, pv1 - ins), (pu0 + ins, pv1 - ins)]
for i in range(4):
    lp = lado_patio(esq[i], esq[(i + 1) % 4])
    lp.punto = (lambda s, d=0.0, lp=lp: Vector((lp.o.x, lp.o.y, 0.0)) + lp.T * s + lp.N * d)
    for sx in (0.0, lp.largo / 2):
        lp.cilindro("piedra", sx, 0.0, 0.0, Z_COL, 0.22, seg=10, base=g_piso)
        lp.caja("piedra", sx - 0.3, sx + 0.3, -0.3, 0.3, 0.0, 0.2, base=g_piso)
        lp.caja("piedra", sx - 0.32, sx + 0.32, -0.32, 0.32, Z_COL, Z_CAP, base=g_piso)
    for sa, sb in ((0.0, lp.largo / 2), (lp.largo / 2, lp.largo)):
        arco_slices(lp, (sa + sb) / 2, (sb - sa) / 2 - 0.3, Z_CAP, Z_TOP, -0.3, 0.3, "piedra")
        lp.caja("piedra", sa + 0.25, sa + 0.32, -0.3, 0.3, Z_CAP, Z_TOP, base=g_piso)
    lp.caja("piedra", -0.35, lp.largo + 0.35, -0.38, 0.38, Z_TOP, Z_TOP + 0.3, base=g_piso)           # cornisa de la galeria
pc = Lado("pc", (CT, ST), (-ST, CT), (0, 0), 0)
pc.caja("emp", pu0 - 0.05, pu1 + 0.05, pv0 - 0.05, pv1 + 0.05, -0.6, 0.02, base=g_piso)

# ------------------------------------------------------------------ lados este y sur: arcos ciegos bajo la balaustrada (ficha y foto J29_150)
for nombre in ("este", "sur"):
    lado = lados[nombre]
    nA = 7
    for k in range(nA):
        s = (k + 0.5) * lado.largo / nA
        z_e = lado.alero(s) - lado.suelo(s)
        base_z = z_e - 3.5
        lado.caja("arco", s - 0.62, s + 0.62, 0.0, 0.06, base_z, base_z + 1.0)
        arco_abierto(lado, s, 0.62, base_z + 1.0, 0.0, 0.06, "arco")
    for s, z0, ancho in ((lado.largo * 0.2, 3.0, 1.0), (lado.largo * 0.55, 3.2, 1.0), (lado.largo * 0.82, 2.8, 1.1)):
        reja(s, z0, z0 + 1.2, ancho, L=lado)

for nombre, bm in DET.items():
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    objeto("Fachada_" + nombre, bm, [MAT_DET[nombre]])

# ------------------------------------------------------------------ luz, cámaras y guardado
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 4.0
so = bpy.data.objects.new("sol", sol)
so.rotation_euler = (Vector((-L.N.x * 0.7 + L.T.x * 0.3, -L.N.y * 0.7 + L.T.y * 0.3, -0.75))).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(so)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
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
g_c = L.suelo(L.largo / 2)
centro = L.punto(L.largo / 2)
# foto desde la plaza, a unos 24 m, a la altura de los ojos, algo desplazada a la izquierda como la foto de 2012
for nombre, ds, dd, hz in (("ve02_fachada_ojos", 4.0, 26.0, 1.65), ("ve02_fachada_oblicua", -8.0, 30.0, 1.7)):
    pos = L.punto(L.largo / 2 + ds, dd)
    pos.z = zc(suelo_en(OE + pos.x, ON + pos.y)) + hz
    objetivo = L.punto(L.largo / 2 - 1.0, 0)
    objetivo.z = g_c + 6.0
    foto(nombre, pos, objetivo, 30)
le = lados["este"]
pos = le.punto(le.largo / 2 + 4, 26)
pos.z = zc(suelo_en(OE + pos.x, ON + pos.y)) + 1.7
ob = le.punto(le.largo / 2, 0)
ob.z = le.suelo(le.largo / 2) + 6.0
foto("ve03_este_ojos", pos, ob, 28)
zt = zc(float(np.nanmax(cub[hay]))) - 3
cp = Vector((*a_local((pu0 + pu1) / 2, (pv0 + pv1) / 2), 0.0))
foto("ve03_patio_cenital", cp + Vector((0.01, -9, g_piso + 22)), Vector((cp.x, cp.y, g_piso + 1)), 32)
foto("ve03_patio_galeria", Vector((cp.x + 0, cp.y + 0, g_piso + 1.7)) + Vector((*a_local(-2.2, -2.0), 0.0)), Vector((cp.x, cp.y, g_piso + 2.8)) + Vector((*a_local(2.5, 3.2), 0.0)), 20)
foto("ve02_aerea_ono", L.punto(L.largo / 2, 55) + Vector((0, 0, zt + 22)), Vector((0, 0, zt - 6)), 38)
bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / "blender" / "veletas_v2.blend"))
