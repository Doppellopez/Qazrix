using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Qazrix.Input;
using Qazrix.AI;
using Qazrix.Gameplay;
using Qazrix.Prototype;
using Qazrix.Simulation.Movement;
using Qazrix.Simulation.World;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// F0-B (spec §14.3): escena de prueba geoespacial de Z01. Importa el relieve MDT02 en metros
    /// locales, coloca un poste en cada punto de control y un volumen simple junto a él, y deja al
    /// jugador del prototipo en el origen para recorrerlo. Idempotente: se puede regenerar siempre,
    /// porque todo sale de los datos derivados y nada se edita a mano.
    /// </summary>
    public static class Z01GeoBuilder
    {
        public const string ScenePath = "Assets/_Qazrix/Scenes/Z01/Z01_Relieve.unity";
        public const string TerrainDataPath = "Assets/_Qazrix/Scenes/Z01/Z01_TerrainData.asset";
        public const string TerrainName = "Z01_Relieve";
        public const string NavMeshPath = "Assets/_Qazrix/Scenes/Z01/Z01_NavMesh.asset";

        /// <summary>Lado (m) del cuadrado alrededor del origen que recibe malla de navegación.</summary>
        public const float PlayAreaSide = 160f;
        public const string ControlPointsRoot = "Puntos_de_control";

        /// <summary>Lado de la ventana (m) donde se mide la altura de cada volumen.</summary>
        public const double VolumeWindow = 12.0;

        [MenuItem("Qazrix/Mapa/Crear escena Z01 (relieve CNIG)", priority = 40)]
        public static void BuildFromMenu()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Build();
        }

        /// <summary>-executeMethod Qazrix.EditorTools.Z01GeoBuilder.BuildBatch</summary>
        public static void BuildBatch()
        {
            int code = 0;
            try { Build(); }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }

        public static void Build()
        {
            Z01GeoData.Meta meta = Z01GeoData.LoadMeta();
            HeightGrid terrainGrid = Z01GeoData.LoadGrid(meta, meta.terrainFile);
            HeightGrid surfaceGrid = Z01GeoData.LoadGrid(meta, meta.surfaceFile);
            List<Z01GeoData.ControlPoint> points = Z01GeoData.LoadControlPoints().Where(p => p.IsControl).ToList();

            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var sun = new GameObject("Sol").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.shadows = LightShadows.Soft;
            sun.color = new Color(1f, 0.96f, 0.88f);
            sun.transform.rotation = Quaternion.Euler(45f, -35f, 0f);

            Material pole = PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Ruta", new Color(0.78f, 0.52f, 0.24f));
            Material block = PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Obstaculo", new Color(0.62f, 0.60f, 0.56f));
            Material body = PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Jugador", new Color(0.86f, 0.84f, 0.78f));

            // Soporte de todo: la malla V6 de «Malla ciudad antigua» (terreno, río, edificios y muralla) con las siete zonas
            // detalladas del piloto. Ya no se usa nada sacado del mapa de alturas (Jorge, 2026-12-08).
            CityBlocks city = V6CityBuilder.Create();
            float Ground(float x, float z) => city.GroundAt(x, z);

            Transform root = new GameObject(ControlPointsRoot).transform;
            foreach (Z01GeoData.ControlPoint p in points)
            {
                if (!terrainGrid.Contains(p.LocalX, p.LocalZ))
                {
                    Debug.LogWarning($"[Qazrix] {p.Id} queda fuera de Z01 y no se coloca.");
                    continue;
                }
                CreateControlPoint(root, p, meta.Origin, pole);
            }

            // --- Zona de juego de prueba en la Plaza Mayor (no es geometría de Cáceres) ---
            // Se busca un claro de 12 m de radio cerca del punto deseado para no nacer dentro de un edificio.
            Vector2 spawn = city.FindOpen(SpawnHint.x, SpawnHint.y, 12f);
            float sx = spawn.x, sz = spawn.y;

            // Un obstáculo de parkour hundido en el relieve, para que la pendiente no deje huecos: un murete de 0,5 m
            // para saltar. La plataforma naranja de 1 m para trepar se quitó a petición de Jorge (2026-11-24).
            Transform play = new GameObject("Zona_de_juego").transform;
            const float sunk = 2f;
            float wallTop = Ground(sx, sz + 6f) + 0.5f;
            PrototypeSceneBuilder.Box("Murete", play, block, new Vector3(sx, wallTop - (0.5f + sunk) * 0.5f, sz + 6f), new Vector3(3f, 0.5f + sunk, 0.4f))
                .gameObject.AddComponent<ParkourMarker>().Configure(ParkourKind.Vault);

            // Malla de navegación de todo el casco antiguo (la rejilla de tejados entera): los guardias patrullan por toda la ciudad.
            var navigation = new GameObject("Navegacion");
            Bounds cityBounds = CityBounds(city);
            UnityEngine.AI.NavMeshData navData = PrototypeSceneBuilder.BakeNavMesh(navigation, cityBounds, NavMeshPath, NavVoxelSize, NavAgentRadius);
            // En el editor la malla recién calculada no está cargada hasta que se añade: sin esto las consultas de alcance no ven nada.
            UnityEngine.AI.NavMeshDataInstance navInstance = UnityEngine.AI.NavMesh.AddNavMeshData(navData);
            Debug.Log($"[Qazrix] Malla de navegación sobre {cityBounds.size.x:0}×{cityBounds.size.z:0} m");

            // El jugador nace en el claro, medio metro por encima del relieve.
            float groundY = Ground(sx, sz);
            QazrixInput input = PrototypeSceneBuilder.CreateInput();
            PrototypePlayerController player = PrototypeSceneBuilder.CreatePlayer(body, pole);
            player.transform.position = new Vector3(sx, groundY + 0.5f, sz);
            Transform cameraRig = PrototypeSceneBuilder.CreateCamera(player.transform, input);
            cameraRig.position = player.transform.position + new Vector3(0f, 2.9f, -4.3f);
            cameraRig.GetComponent<Camera>().farClipPlane = 3000f;
            player.Configure(cameraRig, player.transform.Find("Visual"), input);
            EditorUtility.SetDirty(player);
            CaballeroJugadorBuilder.Attach(player); // el cuerpo que se ve: el caballero de San Jorge

            // Una sola carta (más abajo), al azar en cada partida; checkpoint al otro lado del murete.

            // Lo que dice la carta: un punto en el interior de la ciudad, que se ve con una cruz roja en el mapa.
            Vector3 meeting = ChooseMeetingPoint(city, new Vector2(sx, sz), new Vector3(sx, groundY, sz), Ground);
            Debug.Log($"[Qazrix] La carta señala el punto ({meeting.x:0.0}, {meeting.z:0.0}), a {Vector2.Distance(new Vector2(sx, sz), new Vector2(meeting.x, meeting.z)):0} m de la salida");
            // La carta: cambia de sitio en cada ejecución, en la zona exterior de la plaza (RandomLetterPlacer).
            LetterPickup randomLetter = PrototypeSceneBuilder.CreateLetter(play,
                PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Carta", new Color(0.97f, 0.93f, 0.76f)), // pergamino claro: se ve sobre el empedrado
                new Vector3(sx + 20f, groundY + 0.03f, sz));
            randomLetter.name = "Carta_Azar";
            randomLetter.SetMark(meeting);
            randomLetter.gameObject.AddComponent<RandomLetterPlacer>().Configure(randomLetter, city, player.transform);
            EditorUtility.SetDirty(randomLetter);
            // La mujer del velo violeta que espera en la X del mapa: desactivada hasta que el mapa elige el punto (D72).
            ObjectiveContact contact = ContactModelBuilder.Build(play);
            ZahraContactBuilder.Attach(contact); // el cuerpo que se ve: Zahra; las primitivas quedan ocultas y llevan la animación
            EditorUtility.SetDirty(contact);
            PrototypeSceneBuilder.CreateCheckpoint(play, "tras el murete", new Vector3(sx, Ground(sx, sz + 9f) + 1f, sz + 9f), new Vector3(4f, 2.4f, 2f));

            // Atalaya en la Torre de Bujaco con salto de fe a un pajar en la calle (F2-04, D55).
            Material hayMaterial = PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Pajar", new Color(0.83f, 0.68f, 0.28f));
            try { Debug.Log($"[Qazrix] Atalaya de Bujaco: {Z01AtalayaBuilder.Place(play, city, new Vector2(sx, sz), pole, hayMaterial)}"); }
            catch (InvalidOperationException e) { Debug.LogWarning($"[Qazrix] Sin atalaya de Bujaco: {e.Message}"); }

            var hud = new GameObject("HUD").AddComponent<PrototypeHud>();
            hud.Configure(player, input);

            // Guardia que da la vuelta a un cuadrado de 40 m alrededor del punto de salida.
            Material guardBody = PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Guardia", new Color(0.45f, 0.20f, 0.18f));
            Material signal = PrototypeSceneBuilder.GetOrCreateMaterial("Proto_Senal", Color.white);
            // Cada esquina se lleva al punto despejado más cercano, para que ninguna caiga dentro de un edificio.
            var corners = new[] { new Vector2(20f, 20f), new Vector2(-20f, 20f), new Vector2(-20f, -20f), new Vector2(20f, -20f) };
            Vector3[] route = corners
                .Select(c => city.FindOpen(sx + c.x, sz + c.y, 1.5f))
                .Select(c => new Vector3(c.x, Ground(c.x, c.y) + 0.1f, c.y))
                .ToArray();
            GuardController guard = PrototypeSceneBuilder.CreateGuard("Guardia", guardBody, signal, player.GetComponent<StealthTarget>(), route);
            hud.ShowGuard(guard);
            EditorUtility.SetDirty(hud);

            // Segundo guardia de la Plaza Mayor: rectángulo ancho en sentido contrario, que cruza la ronda del primero.
            // Se crea después del primero: los tests y el HUD toman el primero que encuentran.
            var corners2 = new[] { new Vector2(30f, -8f), new Vector2(30f, 10f), new Vector2(-30f, 10f), new Vector2(-30f, -8f) };
            // Cada esquina se comprueba contra la malla de navegación: un punto sin edificio puede estar en una zona
            // cerrada y desconectada de la plaza, y el guardia se quedaría parado en la primera.
            var spawnOnMesh = new Vector3(sx, groundY, sz);
            Vector3[] route2 = corners2
                .Select(c => ReachableOpenPoint(city, new Vector2(sx + c.x, sz + c.y), spawnOnMesh, Ground))
                .ToArray();
            PrototypeSceneBuilder.CreateGuard("Guardia_2", guardBody, signal, player.GetComponent<StealthTarget>(), route2);

            // Guardias de ronda por toda la parte antigua: una ronda por cada zona del casco, lejos de la plaza (D73).
            CreateCityPatrols(city, cityBounds, new Vector2(sx, sz), spawnOnMesh, Ground, guardBody, signal, player.GetComponent<StealthTarget>());
            UnityEngine.AI.NavMesh.RemoveNavMeshData(navInstance);

            // Al jugar, todos los guardias se reparten por la parte antigua en sitios al azar (D76): las rondas de arriba son el respaldo.
            var scatter = new GameObject("Dispersion_guardias").AddComponent<GuardScatter>();
            scatter.Configure(city, player.transform);
            EditorUtility.SetDirty(scatter);

            // Gárgolas bajo las cornisas (D79): decorativas, sin colisionador.
            Z01GargoylePlacer.Place(city, new Vector2(sx, sz));

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new InvalidOperationException($"No se pudo guardar la escena en {ScenePath}");

            AddToBuildSettings();
            AssetDatabase.SaveAssets();
            Debug.Log($"[Qazrix] Escena Z01 creada: {ScenePath} · malla V6 · {points.Count} puntos de control");
            Debug.Log($"[Qazrix] Ciudad: {city.BuiltCells} m² construidos, {city.ChunkCount} trozos, {city.TriangleCount} triángulos, {city.BuildSeconds:0.00} s · salida en ({sx:0.0}, {sz:0.0})");
        }

        /// <summary>Vóxel de la malla de navegación de toda la ciudad (m): más grueso que el de la plaza sola para que el cálculo sea viable.</summary>
        public const float NavVoxelSize = 0.1f;

        /// <summary>Radio del agente en la malla de la ciudad: las calles son de 1 a 2 m y con 0,4 m quedaban cerradas (el cuerpo del guardia mide 0,3 m).</summary>
        public const float NavAgentRadius = 0.3f;

        /// <summary>Caja de la navegación: lo que ocupan los edificios y la muralla de la V6, con margen.</summary>
        private static Bounds CityBounds(CityBlocks city)
        {
            var bounds = new Bounds(new Vector3((float)city.Parts[0].Centre.X, city.Parts[0].RoofHeight, (float)city.Parts[0].Centre.Z), Vector3.zero);
            foreach (BuildingPart part in city.Parts)
                bounds.Encapsulate(new Vector3((float)part.Centre.X, part.RoofHeight, (float)part.Centre.Z));
            bounds.Encapsulate(new Vector3(Qazrix.Gameplay.MapPoints.TreasureOrchard.x, bounds.center.y, Qazrix.Gameplay.MapPoints.TreasureOrchard.y));
            bounds.Expand(new Vector3(60f, 120f, 60f));
            return bounds;
        }

        /// <summary>Distancia mínima a la salida para que una zona del casco tenga ronda propia (la plaza ya tiene dos guardias).</summary>
        private const float PatrolMinDistance = 80f;
        private const float PatrolCell = 40f;
        /// <summary>Distancia mínima entre los centros de dos rondas, para repartirlas y no acumular guardias en un barrio.</summary>
        private const float PatrolSpacing = 50f;
        private const int PatrolMaxGuards = 18; // 2 en la plaza + 18 rondas = 20 guardias (a petición de Jorge, 2026-11-24)
        private const float PatrolRadius = 45f; // rondas más largas (antes 28 m)
        private const int PatrolPoints = 5;

        /// <summary>
        /// Una ronda de cinco puntos alrededor del centro de cada celda de 110 m con edificios, lejos de la plaza. Cada punto se
        /// lleva a un claro alcanzable andando desde la salida: así ningún guardia se queda parado en una zona cerrada.
        /// </summary>
        private static void CreateCityPatrols(CityBlocks city, Bounds area, Vector2 spawn, Vector3 spawnOnMesh,
            Func<float, float, float> ground, Material body, Material signal, StealthTarget target)
        {
            var path = new UnityEngine.AI.NavMeshPath();
            int created = 0;
            var centers = new List<Vector2>();
            for (float cz = area.min.z + PatrolCell * 0.5f; cz < area.max.z; cz += PatrolCell)
            {
                for (float cx = area.min.x + PatrolCell * 0.5f; cx < area.max.x; cx += PatrolCell)
                {
                    if (Vector2.Distance(new Vector2(cx, cz), spawn) < PatrolMinDistance) continue;
                    if (city.IsClear(cx, cz, 30f)) continue; // sin edificios cerca: fuera del casco
                    if (created >= PatrolMaxGuards || centers.Any(c => Vector2.Distance(c, new Vector2(cx, cz)) < PatrolSpacing)) continue;

                    var route = new List<Vector3>();
                    for (int i = 0; i < PatrolPoints; i++)
                    {
                        float angle = 2f * Mathf.PI * i / PatrolPoints + created * 0.9f; // cada ronda gira distinto
                        Vector3 p = ReachableOpenPoint(city, new Vector2(cx + Mathf.Cos(angle) * PatrolRadius, cz + Mathf.Sin(angle) * PatrolRadius), spawnOnMesh, ground);
                        if (!UnityEngine.AI.NavMesh.SamplePosition(p, out UnityEngine.AI.NavMeshHit onMesh, 1.5f, UnityEngine.AI.NavMesh.AllAreas)) continue;
                        if (!CanReach(spawnOnMesh, onMesh.position, path)) continue;
                        if (route.Any(q => Vector3.Distance(q, onMesh.position) < 8f)) continue;
                        route.Add(onMesh.position);
                    }
                    if (route.Count < 3) continue; // zona cerrada o sin calles alcanzables: otra celda cercana lo cubrirá

                    created++;
                    centers.Add(new Vector2(cx, cz));
                    PrototypeSceneBuilder.CreateGuard($"Guardia_Ciudad_{created}", body, signal, target, route.ToArray());
                }
            }
            Debug.Log($"[Qazrix] Guardias de ronda por la ciudad: {created}");
        }

        /// <summary>
        /// ¿Se llega andando de un punto a otro? Un camino largo se devuelve cortado (PathPartial) por el límite de nodos de Unity:
        /// se encadenan tramos, cada uno desde donde acabó el anterior, hasta llegar o quedarse atascado.
        /// </summary>
        private static bool CanReach(Vector3 from, Vector3 to, UnityEngine.AI.NavMeshPath path)
        {
            Vector3 current = from;
            for (int hop = 0; hop < 80; hop++)
            {
                if (!UnityEngine.AI.NavMesh.CalculatePath(current, to, UnityEngine.AI.NavMesh.AllAreas, path)) return false;
                if (path.status == UnityEngine.AI.NavMeshPathStatus.PathComplete) return true;
                if (path.status != UnityEngine.AI.NavMeshPathStatus.PathPartial || path.corners.Length == 0) return false;
                Vector3 end = path.corners[path.corners.Length - 1];
                if (Vector3.Distance(end, current) < 1f) return false; // no sale del sitio: zona cerrada
                current = end;
            }
            return false;
        }

        /// <summary>
        /// Punto despejado, sobre la malla de navegación y alcanzable andando desde <paramref name="from"/>, lo más
        /// cerca posible del deseado. Si no hay ninguno en 24 m, devuelve el despejado más cercano.
        /// </summary>
        private static Vector3 ReachableOpenPoint(CityBlocks city, Vector2 wanted, Vector3 from, Func<float, float, float> ground)
        {
            var path = new UnityEngine.AI.NavMeshPath();
            bool hasStart = UnityEngine.AI.NavMesh.SamplePosition(from, out UnityEngine.AI.NavMeshHit start, 3f, UnityEngine.AI.NavMesh.AllAreas);
            for (float ring = 0f; ring <= 24f; ring += 4f)
            {
                int steps = ring == 0f ? 1 : 8;
                for (int s = 0; s < steps; s++)
                {
                    float angle = 2f * Mathf.PI * s / steps;
                    // 3 m libres alrededor: pegado a una fachada la malla llega más cerca de la pared que el cuerpo del guardia.
                    Vector2 c = city.FindOpen(wanted.x + Mathf.Cos(angle) * ring, wanted.y + Mathf.Sin(angle) * ring, 3f);
                    var point = new Vector3(c.x, ground(c.x, c.y) + 0.1f, c.y);
                    if (!hasStart) return point;
                    if (!UnityEngine.AI.NavMesh.SamplePosition(point, out UnityEngine.AI.NavMeshHit onMesh, 1.5f, UnityEngine.AI.NavMesh.AllAreas)) continue;
                    if (CanReach(start.position, onMesh.position, path))
                        return onMesh.position + Vector3.up * 0.1f; // a la altura de la malla: sobre peldaños, el terreno queda más bajo
                }
            }
            Vector2 fallback = city.FindOpen(wanted.x, wanted.y, 1.5f);
            Debug.LogWarning($"[Qazrix] Sin punto alcanzable cerca de ({wanted.x:0}, {wanted.y:0}): se usa el despejado más cercano.");
            return new Vector3(fallback.x, ground(fallback.x, fallback.y) + 0.1f, fallback.y);
        }

        /// <summary>
        /// Punto de encuentro que señala la carta: un claro alcanzable andando, a una distancia razonable de la salida
        /// y en el interior del casco (con edificios a menos de 20 m, no en un descampado de las afueras).
        /// </summary>
        private static Vector3 ChooseMeetingPoint(CityBlocks city, Vector2 spawn, Vector3 from, Func<float, float, float> ground)
        {
            var offsets = new[]
            {
                new Vector2(45f, -30f), new Vector2(-45f, -30f), new Vector2(40f, 40f), new Vector2(-40f, 40f), new Vector2(0f, -55f)
            };
            foreach (Vector2 offset in offsets)
            {
                Vector3 p = ReachableOpenPoint(city, spawn + offset, from, ground);
                float d = Vector2.Distance(spawn, new Vector2(p.x, p.z));
                if (d < 30f || city.IsClear(p.x, p.z, 20f)) continue; // muy cerca, o sin edificios alrededor
                return p;
            }
            Debug.LogWarning("[Qazrix] Ningún punto de encuentro cumple todo: se usa el primero alcanzable.");
            return ReachableOpenPoint(city, spawn + offsets[0], from, ground);
        }

        /// <summary>Punto deseado de salida del jugador: centro aproximado de la Plaza Mayor, en metros locales.</summary>
        private static readonly Vector2 SpawnHint = new Vector2(11f, 73f);

        public const string RoofsPath = "Assets/_Qazrix/Data/Zones/Z01/z01_tejados_1m.bytes";
        public const string RoofsMetaPath = "Assets/_Qazrix/Data/Zones/Z01/z01_tejados_1m.json";
        public const string CityName = "Ciudad";

        /// <summary>
        /// Chaflán de las esquinas salientes de los edificios: la diagonal une dos puntos a esta distancia (m) de la
        /// esquina por cada lado; 0 las deja rectas.
        /// </summary>
        public const int CityCornerRounding = 2;

        /// <summary>Metros que se endereza cada pared de un edificio al pasar de la rejilla del LiDAR a polígonos.</summary>
        public const float CityFootprintTolerance = 1.5f;

        /// <summary>Metros de corte en diagonal de cada esquina de un edificio.</summary>
        public const float CityFootprintChamfer = 2f;

        /// <summary>
        /// Edificios de la ciudad que son muralla: infranqueables y sin escalar (a petición de Jorge, 2026-11-24). Son los números del plano
        /// <c>Reports/QA/plano_muralla</c> (índice en <c>Research/Survey/city_parts.json</c>, que escribe <c>CityPlanExport</c>); solo valen
        /// mientras no cambien los datos de tejados ni las opciones de huellas.
        /// </summary>
        public static readonly int[] CityWallParts = { 148, 170, 315, 344 };

        /// <summary>La muralla bajo la que pasa el pasadizo del alcázar a la huerta: la 170, la más cercana a la huerta.</summary>
        public const int PassageWall = 170;

        public const string StairsName = "Escalinata";

        private static void CreateControlPoint(Transform root, Z01GeoData.ControlPoint p, GeoOrigin origin, Material material)
        {
            // La posición se calcula aquí desde las coordenadas fuente, no se copia de las columnas local_*:
            // así el informe puede comparar la conversión de C# con la del script GIS.
            Vector3 position = origin.ToUnity(p.Easting, p.Northing, p.TerrainHeight);

            var marker = new GameObject($"{p.Id} {p.Name}");
            marker.transform.SetParent(root, false);
            marker.transform.position = position;

            // Sin poste dibujado: las barras naranjas se quitaron a petición de Jorge (2026-12-08).
        }

        /// <summary>
        /// Volumen indicativo: base fija de <see cref="VolumeWindow"/> m (NO es la huella real) y altura
        /// igual a la mayor diferencia MDS02 − MDT02 dentro de esa ventana. Es una estimación etiquetada
        /// (spec §5.6), no una medida del edificio.
        /// </summary>
        private static void CreateVolume(Transform root, Z01GeoData.ControlPoint p, HeightGrid terrain, HeightGrid surface,
            Z01GeoData.Meta meta, Material material)
        {
            MeasureVolume(p, terrain, surface, out double baseHeight, out double height);
            double sizeX = VolumeWindow, sizeZ = VolumeWindow;
            if (p.BuiltHeight > 0 && p.SizeEastWest > 0 && p.SizeNorthSouth > 0)
            {
                // Punto sacado del LiDAR: caja envolvente y altura maxima del cuerpo medido (no es la huella real).
                sizeX = p.SizeEastWest;
                sizeZ = p.SizeNorthSouth;
                height = p.BuiltHeight;
                baseHeight = p.TerrainHeight;
            }
            if (height < 0.5) return; // en ese punto no hay nada construido que representar

            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = $"Volumen {p.Id} ({height:0.0} m)";
            box.isStatic = true;
            box.transform.SetParent(root, false);
            box.transform.position = new Vector3((float)p.LocalX, (float)(baseHeight - meta.originHeight + height * 0.5), (float)p.LocalZ);
            box.transform.localScale = new Vector3((float)sizeX, (float)height, (float)sizeZ);
            box.GetComponent<MeshRenderer>().sharedMaterial = material;
        }

        public static void MeasureVolume(Z01GeoData.ControlPoint p, HeightGrid terrain, HeightGrid surface,
            out double baseHeight, out double height)
        {
            double half = VolumeWindow * 0.5;
            int x0 = terrain.NearestIndex(p.LocalX - half), x1 = terrain.NearestIndex(p.LocalX + half);
            int z0 = terrain.NearestIndex(p.LocalZ - half), z1 = terrain.NearestIndex(p.LocalZ + half);

            baseHeight = double.MaxValue;
            height = 0;
            for (int z = z0; z <= z1; z++)
            {
                for (int x = x0; x <= x1; x++)
                {
                    baseHeight = Math.Min(baseHeight, terrain.At(x, z));
                    height = Math.Max(height, surface.At(x, z) - terrain.At(x, z));
                }
            }
        }

        private static void AddToBuildSettings()
        {
            BuildSceneOrder.Apply(); // Z01 es la escena inicial del juego (D50)
        }
    }
}
