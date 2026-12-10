# ART-20: torres de la muralla con fotos e inventario (2026-12-10)

## Hecho
- Horno, Yerba, Pozos, Redonda y Mochada rehechas mirando 9 fotos de Wikimedia Commons (COM-009 a COM-017). Yerba pasa a 6 almenas por cara y Horno a 5, como en las fotos.
- Santa Ana, Aver, Entrada del Olivar, Olivar, Río, Aire y Socorro según el inventario de Ataral (DATA-007). La planta sitúa las torres de control con 1-2 m de error.
- Textura de tapial generada por código (GEN-008). Vídeo `Reports/QA/murallas_1229/recorrido_torres.mp4` (19 torres).

## Suposiciones
- Altura de Aire y Socorro (el levantamiento no trae su volumen).
- Almenas de Olivar, Entrada del Olivar, Aire y Socorro y posición de las troneras (pedidas por Jorge).
- Medidas de huecos y almenas, a ojo. Pozos y Mochada muestran un estado posterior a 1229.

## Sin comprobar
- Licencia del inventario de Ataral y sus dibujos.
- Sin jugar a mano.

## Pruebas
EditMode 384 de 384. PlayMode 67: 62 pasan, 4 omitidas y 1 falló al azar (reparto de guardias: el ajuste a la malla de navegación podía sacar a uno del casco). Corregido en `GuardScatter.cs` y repetida solo esa prueba, que pasa.
