# Malla ciudad antigua — QAZRIX (V6)

Esta carpeta es un módulo de recursos del proyecto existente de Jorge. Todas las rutas de este documento son relativas a esta carpeta, no a la raíz del proyecto Unity. Respetar las instrucciones y estructura del proyecto principal; no crear otro proyecto ni sobrescribir sus archivos.

## Objetivo y dirección del proyecto
Jorge dirige el desarrollo creativo y técnico de QAZRIX, un juego en Unity inspirado en la leyenda de la Mansaborá. Este paquete es el punto de partida geométrico de la ciudad monumental, no un juego completo ni una recreación histórica acabada. Priorizar una ciudad reconocible, explorable y arquitectónicamente convincente antes de implementar mecánicas complejas. Consultar a Jorge para las decisiones creativas y la época exacta.

## Empezar aquí
La versión vigente es `Malla V6 - completa/`. No rehacer desde cero ni usar V1/V3 (prototipos descartados). Desde esa carpeta, en una terminal con Blender en PATH:

```sh
blender -b --python crear_blend.py
```

Genera `QAZRIX_Caceres_v6.blend`. En Windows se puede usar la ruta completa a `blender.exe` si no está en PATH. El script borra los objetos de la escena de trabajo antes de construirla: ejecutar en una sesión nueva, nunca sobre un proyecto editado. No se ha probado con Blender en el entorno original. Alternativa: importar `Caceres.obj` con Z vertical y conservar objetos separados. El OBJ usa índices globales positivos, coordenadas en metros y materiales de `Caceres.mtl`. El script construye los objetos directamente para preservar ejes y topología. Las colecciones son Terreno, Edificios, Muralla e Hidrografia. Guardar una copia de la escena antes de editar.

## Geografía y alcance acordado
- Terreno de aproximadamente 1100 × 1100 m, basado en cartografía municipal de 2012. ETRS89 / UTM 29N (EPSG:25829), origen local (726100, 4372630, 400) m; X este, Y norte, Z arriba. No recentrar arbitrariamente ni modificar la escala. En Unity comprobar transformación de ejes con puntos de control.
- Reconstruir intramuros y únicamente la primera fila de edificios que encierra Plaza Mayor. Mantener el resto como paisaje rural, no añadir barrios modernos.
- Conservar las calles estrechas, plazas y patios reales, las medianerías y la continuidad de las manzanas. No rellenar huecos sin contrastar con cartografía y fotografías.
- La Ribera del Marco discurre al este. V6 contiene una superficie de agua independiente (`Ribera_del_Marco`) y terreno remodelado en su entorno. Longitud ~1341 m, anchura aproximada 2.2 m; trazado a partir de pares de márgenes del DXF, con interpolación de discontinuidades y sección naturalizada hipotética.

## Cómo se construyó la malla
V2 usa contornos cerrados de Edificio privado/singular, resta patios y subdivide mediante Medianería. Los sólidos tienen caras superior, inferior y laterales con índices compartidos. Las alturas de cubierta proceden de cotas de la cartografía cuando son fiables, o de estimaciones. Hay 1194 volúmenes base; no equivalen necesariamente a 1194 edificios históricos. V2 conserva ~99.997% del área proyectada de los contornos seleccionados, no del inventario completo. V4 añade una cortina hipotética trazada junto a los lienzos reales (1161 m de alineación, 2.1 m de grosor, 7 m de altura nominal). Las torres albarranas son exteriores y se conectan mediante espigones: jamás usar sus extremos ni el polígono de selección urbana como perímetro de la muralla. V5 añade 62 sólidos de fachadas de Plaza Mayor (3886 m², profundidad máxima 23 m). V6 añade la ribera y modifica el terreno, conservando el resto.

## Limitaciones que no se deben ocultar
- Es un blocking basado en la ciudad de 2012, no evidencia de la configuración medieval. Las cubiertas son planas y simplificadas; falta detalle de fachadas y tejados.
- Santa María está representada esquemáticamente; no hay identificación semántica fiable de todos sus objetos. Priorizar la concatedral y su plaza como sector piloto. Confirmar sus límites con planos y fotografías antes de retocar.
- Los dos espacios abiertos intramuros (este y sur) aparecen en los contornos de origen seleccionados; su identificación y extensión real no están definitivamente verificadas. No inventar edificios sin contrastarlos.
- La cortina V4 es provisional, especialmente al norte y sur. Los paños originales se conservan; pueden solaparse con añadidos. Faltan puertas históricas, almenas y refinamiento de torres.
- Plaza Mayor: traseras aproximadas y divisiones occidentales provisionales; faltan soportales.
- Agua y terreno son superficies abiertas por diseño; el cauce y la altura del agua son aproximaciones, no una simulación hidráulica. No aplicar indiscriminadamente requisitos de sólidos cerrados a estas superficies.
- Las comprobaciones de V2 y de los añadidos posteriores no equivalen a validar todas las intersecciones, geometría histórica o importación final en Unity. Los renders son de la malla real con VTK, no de Blender.

## Prioridades sugeridas para Jorge y Claude
1. Crear el .blend, comprobar unidades/ejes, inspeccionar a vista de calle y verificar que los objetos editables se conservan. Hacer una escena piloto explorable en Unity.
2. Identificar monumentos y bloques con nombres estables y coordenadas; mejorar Santa María, torres y puertas con Referencias verificadas.
3. Refinar cubiertas, fachadas, soportales, pavimento, materiales y patios; mantener las huellas y las cotas topográficas.
4. Refinar muralla siguiendo lienzos, espigones y torres, y revisar el cauce con perfiles y Referencias históricas.
5. Añadir vegetación, caminos y paisaje rural históricamente plausible. Preparar colisiones, LOD, iluminación y navegación en Unity. Mantener una fuente editable en Blender y exportar FBX/glTF según el flujo decidido por Jorge.

Antes y después de cada cambio, generar vistas en planta y oblicuas comparables. Validar pérdida de huella, aristas no manifold en sólidos, caras degeneradas y cambios involuntarios en coordenadas. Trabajar por versiones y no sobrescribir la base V6.

## Datos y reproducibilidad
Fuente: SIG del Ayuntamiento de Cáceres, vuelo 2012, escala 1:500: https://sig.caceres.es/cartografia/vuelo-2012/ . Los DWG originales están en `Fuentes cartograficas/DWG/`; los DXF de relieve/trama están comprimidos en `Fuentes cartograficas/DXF/relieve_trama.zip`, y el DXF de hidrografía se encuentra en la raíz con su nombre original (requerido por add_river.py). Conversión anterior: ODA File Converter, AutoCAD 2000 ASCII DXF. Los datos se incluyen para trabajo de reconstrucción; verificar condiciones de reutilización y atribución antes de distribuir públicamente el juego o los recursos.

Los directorios `Malla V2 - base urbana`, `Malla V4 - muralla`, `Malla V5 - Plaza Mayor`, `Malla V6 - completa` mantienen las dependencias relativas originales, con sus scripts y caches. Los pickles contienen datos internos Python; cargar solamente copias de confianza. Para editar no hace falta regenerar la cartografía.

Para regenerar (Python externo a Blender, no probado de nuevo en el paquete): instalar numpy, scipy, shapely>=2.1, ezdxf, matplotlib y vtk (para renders). Descomprimir `Fuentes cartograficas/DXF/relieve_trama.zip` en `Fuentes cartograficas/DXF/relieve_trama/`. Desde la raíz:

```sh
python "Malla V2 - base urbana/extract.py" "Fuentes cartograficas/DXF/relieve_trama"
python "Malla V2 - base urbana/build.py"
python "Malla V2 - base urbana/verify.py"
python "Malla V4 - muralla/repair_wall.py"
python "Malla V5 - Plaza Mayor/add_plaza.py"
python "Malla V6 - completa/add_river.py"
python "Malla V6 - completa/render.py"
```

Los scripts son herramientas de prototipado; dependen de capas, índices de selección manual y handles DXF concretos. No son un importador GIS genérico. Preservar el orden de entidades y los archivos originales. Las estadísticas y planos por etapa están junto a cada script. La carpeta `Referencias/` reúne imágenes auxiliares; usar las de V6 como referencia visual vigente. V1 y V3 se excluyen deliberadamente porque introducían huecos artificiales y una muralla exterior incorrecta.
