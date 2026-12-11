"""Plantas de torre tomadas de las lineas «Muralla» de la trama urbana 2012 (metros locales de la V6, antihorarias).

Las usan murallas_1229.py (forma de la torre) y export_v6.py (las piezas macizas del levantamiento, mas gruesas que el
trazo del plano, se meten dentro para que no asomen).
"""
PLANTAS = {
    "Yerba": [(-4.8, 107.6), (-1.0, 114.1), (-7.7, 118.0), (-11.5, 111.5)],
    "Horno": [(-33.8, 51.9), (-30.6, 57.1), (-36.1, 60.6), (-39.3, 55.4)],
    "Santa Ana": [(-71.0, 6.2), (-67.5, 11.0), (-71.8, 14.1), (-75.3, 9.3)],
}
PIEZAS = {
    "Yerba": ["Muralla_049_0", "Muralla_069_0", "Muralla_070_0"],
    "Horno": ["Muralla_111_0", "Muralla_124_0", "Muralla_077_0", "Muralla_078_0", "Muralla_079_0"],
    "Santa Ana": ["Muralla_110_0", "Muralla_086_0"],
}


def meter_dentro(x, y, planta, margen=0.15):
    """El punto de la planta (rectangulo) mas cercano a (x, y), 'margen' metros hacia dentro."""
    (ax, ay), (bx, by), _, (dx, dy) = planta
    ancho, fondo = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5, ((dx - ax) ** 2 + (dy - ay) ** 2) ** 0.5
    u, v = ((bx - ax) / ancho, (by - ay) / ancho), ((dx - ax) / fondo, (dy - ay) / fondo)
    a = min(max((x - ax) * u[0] + (y - ay) * u[1], margen), ancho - margen)
    b = min(max((x - ax) * v[0] + (y - ay) * v[1], margen), fondo - margen)
    return ax + u[0] * a + v[0] * b, ay + u[1] * a + v[1] * b

# Arco del Cristo (puerta del Rio): paso a traves de la muralla. Centro en la cortina, direccion a lo largo del muro y
# direccion de salida (hacia el arroyo), en metros locales de la V6. CORTE = medio hueco que se abre en el cuerpo del lienzo.
CRISTO_C, CRISTO_T, CRISTO_N, CRISTO_CORTE = (204.0, -0.2), (-0.247, -0.969), (0.969, -0.247), (-1.9, 2.2)

# Eje de la cortina (metros locales de la V6, anillo cerrado). Parte de la hipotesis de la V4 (repair_wall.py), corregida el
# 2026-12-10 con la planta de A. Almagro de mayo de 2022 (ataral.es, lamina 368_01) en el nordeste, entre las torres del Rio y de
# los Pozos y en el suroeste; el lado oeste ya coincidia. Puntos leidos sobre la lamina, con 1-2 m de error.
RING = [(-91, -94), (-84, -70), (-69, -20), (-57, -2), (-39, 29), (-27, 49), (-17, 68), (5, 103), (25, 136), (45, 168), (58, 187),
        (72, 207), (90.3, 220.5), (106, 210.5), (138.5, 190.3), (177.8, 166.8), (207, 144.4), (223, 133), (239, 119), (237, 104),
        (229, 79), (220, 52), (212, 25), (204, 0), (201.5, -8), (197, -16), (194, -34), (190.4, -47.4), (186, -64), (181.5, -78),
        (177, -94.5), (171.4, -107), (166, -119), (161.3, -127), (157, -138), (150, -153), (141, -162.5), (110, -169), (89, -170),
        (64, -171), (43, -170), (24, -167), (-6, -163.6), (-35, -160.5), (-60, -154.7), (-86.5, -147), (-99, -135), (-91, -94)]
# Puertas de Merida y de Coria: en la planta son un vano en el lienzo (de su forma no hay fuente: solo se abre el paso).
PUERTAS = [(-6.4, -163.4), (138.5, 190.3)]
MEDIO_VANO = 2.0
# Torres exteriores que la planta une al lienzo con un brazo: centro de la torre y medio lado.
BRAZOS = {"Mochada": ((89.7, -189.5), 2.0), "Rio": ((208.0, -24.0), 2.0), "Redonda": ((-117.4, -141.0), 6.0),
          "Coria": ((134.5, 221.5), 4.5),
          "Santa Ana": ((-71.0, 10.0), 2.0), "Pozos, brazo sur": ((170.5, -133.3), 0.4)}
# Panos del levantamiento que seguian el trazado antiguo entre las torres del Rio y de los Pozos (y un ramal hacia el este): la
# planta de Almagro no los dibuja como muralla y, con el lienzo corregido, quedaba una muralla doble.
FUERA_DE_PLANTA = {"Muralla_006_0", "Muralla_007_0", "Muralla_008_0", "Muralla_026_0", "Muralla_027_0"}
# La puerta de Coria daba contra el relleno de edificios: se despejan 3 m de ancho desde el vano hasta la calle de dentro.
SALIDAS = [[(137.8, 188.6), (139.4, 189.0), (144.6, 184.8)]]
