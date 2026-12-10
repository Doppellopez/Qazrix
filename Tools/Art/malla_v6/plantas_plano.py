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
