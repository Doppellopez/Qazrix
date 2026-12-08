"""Eje de la Ribera del Marco en Z01, desde el DXF de hidrografia del Ayuntamiento de Caceres (vuelo 2012).

El DXF dibuja las dos margenes (capa «Canal») a trozos. Se promedian por parejas (los mismos manejadores que usa
«Malla ciudad antigua/Malla V6 - completa/add_river.py»), se unen los trozos en linea recta y se suaviza.
Escribe Assets/_Qazrix/Data/Zones/Z01/z01_ribera.json: puntos cada metro, en metros locales de Z01, de sur a norte.

Uso: python Tools/Art/agua/make_ribera.py   (Python de QGIS, con numpy)
"""
import json
from pathlib import Path

import numpy as np

QAZRIX = Path(__file__).resolve().parents[3]
DXF = QAZRIX / "Malla ciudad antigua" / "hidrografia_2012_3D(1).dxf"
SALIDA = QAZRIX / "Assets" / "_Qazrix" / "Data" / "Zones" / "Z01" / "z01_ribera.json"
ORIGEN = np.array([726094.0, 4372732.0])
PAREJAS = [("202FA", "202FC"), ("202FD", "202FE"), ("20300", "20304"), ("202BD", "202BE"), ("20336", "20337"),
           ("2032D", "2032E"), ("2032A", "2032B"), ("203EF", "203F0"), ("203EB", "203ED"), ("203E3", "203EA"),
           ("203DB", "203DC")]


def polilineas(ruta):
    """manejador -> lista de vertices (E, N) de las POLYLINE del DXF."""
    lineas = ruta.read_bytes().splitlines()
    salida, tipo, datos, actual = {}, None, {}, None
    for i in range(0, len(lineas) - 1, 2):
        codigo, valor = int(lineas[i]), lineas[i + 1].strip()
        if codigo != 0:
            datos.setdefault(codigo, valor)
            continue
        if tipo == b"POLYLINE":
            actual = salida.setdefault(datos.get(5, b"").decode(), [])
        elif tipo == b"VERTEX" and actual is not None:
            actual.append((float(datos[10]), float(datos[20])))
        elif tipo == b"SEQEND":
            actual = None
        tipo, datos = valor, {}
    return salida


def remuestrear(p, n):
    s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    t = np.linspace(0.0, s[-1], n)
    return np.column_stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]), s[-1]


todas = polilineas(DXF)
trozos = []
for pareja in PAREJAS:
    margenes = [np.array(todas[h]) - ORIGEN for h in pareja]
    margenes = [m if m[0, 1] <= m[-1, 1] else m[::-1] for m in margenes]
    n = max(3, int(max(remuestrear(m, 2)[1] for m in margenes)))
    trozos.append(sum(remuestrear(m, n)[0] for m in margenes) / 2)
trozos.sort(key=lambda t: t[:, 1].mean())
eje = np.vstack(trozos)
eje, largo = remuestrear(eje, int(remuestrear(eje, 2)[1]) + 1)
nucleo = np.exp(-0.5 * (np.arange(-6, 7) / 2.0) ** 2)
nucleo /= nucleo.sum()
eje = np.column_stack([np.convolve(np.pad(eje[:, k], 6, mode="edge"), nucleo, "valid") for k in range(2)])
eje = eje[(np.abs(eje) < 505.0).all(axis=1)]
SALIDA.write_text(json.dumps({
    "descripcion": "Ribera del Marco: eje segun hidrografia 2012 del SIG de Caceres (make_ribera.py)",
    "points": [{"x": round(float(x), 2), "z": round(float(z), 2)} for x, z in eje]}, ensure_ascii=False,
    separators=(",", ":")), encoding="utf-8")
print("puntos", len(eje), "de z", eje[0].round(), "a", eje[-1].round(), "saltos max",
      round(float(np.hypot(*np.diff(eje, axis=0).T).max()), 1))
