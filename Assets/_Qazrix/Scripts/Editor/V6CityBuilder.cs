using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Qazrix.Gameplay;
using Qazrix.Simulation.World;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Monta en Z01 la malla V6 de «Malla ciudad antigua» (terreno, río, edificios y muralla) y las siete zonas detalladas
    /// del piloto, exportadas por <c>Tools/Art/malla_v6/export_v6.py</c>.
    /// </summary>
    public static class V6CityBuilder
    {
        public const string Folder = "Assets/_Qazrix/Art/Environment/V6";
        public const string FootprintsPath = "Assets/_Qazrix/Data/Zones/Z01/z01_v6_huellas.json";
        public const string TerrainName = "V6_Terreno";
        public const string WaterName = "V6_Agua";
        public const string ZonesName = "V6_Zonas";

        [Serializable] private sealed class MaterialData
        {
            public string name, texture, normal;
            public float[] color;
            public float smooth;
        }
        [Serializable] private sealed class Materials { public MaterialData[] materials; }

        public static CityBlocks Create()
        {
            // Terreno y río con los colores del propio script de la V6; edificios blancos como en el piloto.
            Material ground = Flat("V6_terreno", new Color(0.62f, 0.63f, 0.55f), 0.02f);
            Material water = Flat("V6_agua", new Color(0.19f, 0.39f, 0.39f), 0.85f);
            Material building = Flat("V6_edificio", new Color(0.84f, 0.83f, 0.81f), 0.05f);
            Material wall = Flat("V6_muralla", new Color(0.74f, 0.70f, 0.62f), 0.05f);

            GameObject terrainModel = Import("V6_Terreno.fbx", ("V6_terreno", ground));
            GameObject terrain = Place(terrainModel, TerrainName);
            MeshFilter groundFilter = terrain.GetComponentInChildren<MeshFilter>();
            var groundCollider = groundFilter.gameObject.AddComponent<MeshCollider>();
            groundCollider.sharedMesh = groundFilter.sharedMesh;
            Place(Import("V6_Agua.fbx", ("V6_agua", water)), WaterName); // sin colisionador

            Materials list = JsonUtility.FromJson<Materials>(File.ReadAllText($"{Folder}/v6_materiales.json"));
            (string, Material)[] zoneMaterials = list.materials.Select(m => (m.name, ZoneMaterial(m))).ToArray();
            GameObject zones = Place(Import("V6_Zonas.fbx", zoneMaterials), ZonesName);
            // La plaza de San Jorge y la iglesia de la Preciosa Sangre son modelos aparte, colgados de las zonas.
            foreach (var (file, name) in new[] { ("V6_PlazaSanJorge.fbx", "Plaza_San_Jorge"), ("V6_PreciosaSangre.fbx", "Iglesia_Preciosa_Sangre") })
                Place(Import(file, zoneMaterials), name).transform.SetParent(zones.transform, true);
            int colliders = 0;
            foreach (MeshFilter filter in zones.GetComponentsInChildren<MeshFilter>())
            {
                string name = filter.gameObject.name;
                if (name.Contains("hiedra") || name.Contains("vidrio") || name.Contains("hoja")) continue;
                filter.gameObject.AddComponent<MeshCollider>().sharedMesh = filter.sharedMesh;
                MakeClimbable(filter.gameObject);
                colliders++;
            }
            Physics.SyncTransforms();
            AddStairFoot(zones, groundCollider);
            Physics.SyncTransforms();

            GameObject buildings = Import("V6_Edificios.fbx", ("V6_edificio", building));
            GameObject walls = Import("V6_Muralla.fbx", ("V6_muralla", CityWallMaterial.Ensure()));
            GameObject wallTowers = ImportWallTowers();
            var city = new GameObject(Z01GeoBuilder.CityName).AddComponent<CityBlocks>();
            city.ConfigureModel(buildings, walls, AssetDatabase.LoadAssetAtPath<TextAsset>(FootprintsPath), groundCollider, building, wallTowers);
            city.SetDoors(new[] { MapPoints.OldAlcazar });
            city.Build();
            EditorUtility.SetDirty(city);

            int crossed = PassageWall(city);
            var passage = new GameObject("Pasadizo").AddComponent<PassageTunnel>();
            passage.Configure(city, CityWallMaterial.Ensure(), crossed, MapPoints.TreasureOrchard);
            EditorUtility.SetDirty(passage);

            foreach (string zone in new[] { "Concatedral_detallada", "SanJorge_plaza", "PreciosaSangre", "Arco_Estrella" })
            {
                Bounds b = zones.GetComponentsInChildren<Renderer>().Where(r => r.name.StartsWith(zone, StringComparison.Ordinal))
                    .Select(r => r.bounds).Aggregate((a, c) => { a.Encapsulate(c); return a; });
                Debug.Log($"[Qazrix] Zona {zone}: x {b.min.x:0}..{b.max.x:0}, z {b.min.z:0}..{b.max.z:0}, y {b.min.y:0.0}..{b.max.y:0.0}, " +
                          $"suelo en su centro {city.GroundAt(b.center.x, b.center.z):0.0}");
            }
            Debug.Log($"[Qazrix] Malla V6: {city.Parts.Count} volúmenes ({city.WallPartCount} de muralla), {city.Doors.Count} puertas, " +
                      $"muralla del pasadizo {crossed}; zonas: {zones.GetComponentsInChildren<MeshFilter>().Length} piezas, {colliders} colisionadores");
            return city;
        }

        private static GameObject ImportWallTowers() =>
            Import("V6_Muralla_Torres.fbx", ("V6_muralla", CityWallMaterial.Ensure()),
                // el Arco del Cristo, con la piedra dorada de su foto (arco_cristo_textura.py)
                ("V6_cristo_dorado", Tinted("V6_cristo_dorado", "cristo_sillares.jpg", Color.white)),
                ("V6_cristo_madera", Tinted("V6_cristo_madera", "Textures_madera_color.png", new Color(0.8f, 0.72f, 0.62f))),
                ("V6_cristo_hierro", Flat("V6_cristo_hierro", new Color(0.12f, 0.11f, 0.10f), 0.25f)),
                ("V6_cristo_junta", Flat("V6_cristo_junta", new Color(0.50f, 0.42f, 0.31f), 0.02f)),
                ("V6_cristo_piedra_0", Tinted("V6_cristo_piedra_0", "cristo_piedra.jpg", new Color(1f, 1f, 1f))),
                ("V6_cristo_piedra_1", Tinted("V6_cristo_piedra_1", "cristo_piedra.jpg", new Color(0.9f, 0.89f, 0.87f))),
                ("V6_cristo_piedra_2", Tinted("V6_cristo_piedra_2", "cristo_piedra.jpg", new Color(1f, 0.93f, 0.82f))),
                ("V6_saetera", Flat("V6_saetera", new Color(0.06f, 0.05f, 0.05f), 0.02f)),
                ("V6_tapial", TapialMaterial.Ensure()),
                ("V6_sillar", Tinted("V6_cristo_dorado", "cristo_sillares.jpg", Color.white)),   // basamento romano, con la piedra del arco
                // los lienzos que entran en el Arco de la Estrella, con la misma piedra que su muro
                ("V6_arco", WallStone("V6Z_AE_mamposteria", 12.8f, 12.8f)));

        /// <summary>
        /// -executeMethod Qazrix.EditorTools.V6CityBuilder.TowersBatch (sin -nographics): reimporta las torres sin rehacer la
        /// escena y captura las cinco torres hechas con fotos.
        /// </summary>
        public static void TowersBatch()
        {
            int code = 0;
            try
            {
                ImportWallTowers();
                AssetDatabase.SaveAssets();
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                city.Build();
                // Coordenadas de la V6 (x, y en planta; z cota) pasadas a Z01.
                static Vector3 At(float x, float y, float z) => new Vector3(x + 6f, z - 40f, y - 102f);
                foreach (var (name, x, y, z, dx, dy, back) in new[]
                         {
                             ("horno", -34f, 57f, 57f, 1f, 0.9f, 30f), ("yerba", -6.6f, 111f, 48f, -0.83f, 0.55f, 30f),
                             ("pozos", 194.5f, -126f, 37f, 1f, -0.45f, 34f), ("redonda", -117.4f, -141f, 55f, -0.2f, 1f, 24f),
                             ("mochada", 89.7f, -189.5f, 45f, 0.1f, -1f, 28f),
                             ("santa_ana", -71f, 10f, 63f, -0.85f, 0.4f, 28f), ("aver", -98f, -69f, 62f, -1f, 0.1f, 30f),
                             ("entrada_olivar", 147f, -170f, 38f, 0.5f, -0.85f, 26f), ("olivar", 160f, -140f, 40f, 0.9f, -0.4f, 28f),
                             ("rio", 208f, -24f, 31f, 1f, -0.1f, 28f), ("aire", 218f, 155f, 40f, 0.8f, 0.7f, 30f),
                             ("socorro", 163f, 198f, 40f, 0.5f, 0.9f, 30f),
                             ("estrella_pulpitos", 33f, 147f, 43f, -0.85f, 0.5f, 34f),
                             ("capas_olivar", 170f, -137f, 31f, 0.9f, -0.4f, 26f), ("capas_aire", 214f, 143f, 33f, 0.85f, 0.45f, 30f),
                             ("capas_rio", 206f, -40f, 27f, 1f, 0f, 30f),
                             ("bujaco", 39f, 171f, 43f, -0.97f, 0.05f, 46f),
                             ("bujaco_cerca", 34f, 178f, 39f, -0.98f, 0.18f, 28f),
                             ("arco", 41f, 151f, 43f, -0.82f, 0.57f, 30f), ("arco_dentro", 41f, 151f, 43f, 0.82f, -0.57f, 28f),
                         })
                {
                    Vector3 target = At(x, y, z), dir = new Vector3(dx, 0f, dy).normalized;
                    PrototypePreview.Capture($"Reports/QA/torres_{name}.png", target + dir * back + Vector3.up * 8f, target, 4000f);
                }
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>El tramo de muralla que menos desvía el camino del alcázar a la huerta: bajo él pasa el pasadizo.</summary>
        private static int PassageWall(CityBlocks city)
        {
            return city.WallPartIds
                .OrderBy(id =>
                {
                    var centre = new Vector2((float)city.Parts[id].Centre.X, (float)city.Parts[id].Centre.Z);
                    return Vector2.Distance(MapPoints.OldAlcazar, centre) + Vector2.Distance(centre, MapPoints.TreasureOrchard);
                })
                .DefaultIfEmpty(-1).First();
        }

        private static Material Flat(string name, Color color, float smoothness)
        {
            Material material = PrototypeSceneBuilder.GetOrCreateMaterial(name, color, Folder + "/Materials");
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", color);
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", smoothness);
            EditorUtility.SetDirty(material);
            return material;
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.EntrancesBatch: la piedra de las entradas pasa a la de la muralla, sin rehacer la escena.</summary>
        public static void EntrancesBatch()
        {
            int code = 0;
            try
            {
                WallStone("V6Z_AE_mamposteria", 12.8f, 12.8f);
                WallStone("V6Z_AE_silleria", 12.8f, 12.8f);
                WallStone("V6_cristo_sillares", 32.6f, 8f);
                WallStone("V6_cristo_fachada", 4.8f, 6.75f);
                AssetDatabase.SaveAssets();
                Debug.Log("[Qazrix] Entradas (Arco de la Estrella y del Cristo) con la textura de la muralla");
            }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }

        public const string StairsPiece = "Arco_Estrella__AE_escalinata";
        public const string StairFootName = "Arco_Estrella__AE_escalinata_arranque";
        private const string StairFootMeshPath = Folder + "/V6_escalinata_arranque.asset";

        [MenuItem("Qazrix/Mapa/Arreglar el arranque de la escalinata del Arco de la Estrella", priority = 41)]
        public static void StairFootFromMenu()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            ApplyStairFoot();
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.StairFootBatch: añade el arranque a la escena Z01 sin rehacerla.</summary>
        public static void StairFootBatch()
        {
            int code = 0;
            try { ApplyStairFoot(); }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }

        private static void ApplyStairFoot()
        {
            EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
            GameObject zones = GameObject.Find(ZonesName);
            GameObject terrain = GameObject.Find(TerrainName);
            if (zones == null || terrain == null) throw new InvalidOperationException("La escena Z01 no tiene V6_Zonas o V6_Terreno");
            Collider ground = terrain.GetComponentInChildren<MeshCollider>();
            Physics.SyncTransforms();
            AddStairFoot(zones, ground);
            EditorSceneManager.MarkSceneDirty(zones.scene);
            EditorSceneManager.SaveOpenScenes();
        }

        /// <summary>
        /// La escalinata del Arco de la Estrella se modeló con la plaza a -4,9 m (leída a ojo, 1-2 m de precisión) y en la V6 el
        /// terreno real de la Plaza Mayor queda entre 0,4 y 1,3 m más abajo: el primer peldaño era un escalón de casi un metro y el
        /// jugador (paso de 0,35 m) no podía subir. Prolonga la escalinata hacia la plaza con peldaños iguales (misma huella,
        /// contrahuella y anchura) hasta que el último quede a menos de 0,3 m del suelo, y rellena bajo los peldaños originales
        /// para que no quede hueco a la vista. Se puede repetir: quita el arranque anterior antes de crear el nuevo.
        /// </summary>
        private static int AddStairFoot(GameObject zones, Collider ground)
        {
            foreach (MeshFilter old in zones.GetComponentsInChildren<MeshFilter>(true).Where(f => f.name == StairFootName).ToArray())
                UnityEngine.Object.DestroyImmediate(old.gameObject);
            MeshFilter stairs = zones.GetComponentsInChildren<MeshFilter>(true).FirstOrDefault(f => f.name == StairsPiece);
            if (stairs == null || ground == null)
            {
                Debug.LogWarning("[Qazrix] Sin escalinata del Arco de la Estrella o sin terreno: no se añade el arranque");
                return 0;
            }

            Vector3[] world = stairs.sharedMesh.vertices.Select(v => stairs.transform.TransformPoint(v)).ToArray();
            float[] levels = world.Select(p => Mathf.Round(p.y * 100f) / 100f).Distinct().OrderBy(y => y).ToArray();
            if (levels.Length < 4) throw new InvalidOperationException($"{StairsPiece}: {levels.Length} alturas, se esperaban peldaños");
            float baseY = levels[0], lowTop = levels[1], topY = levels[levels.Length - 1], riser = (topY - lowTop) / (levels.Length - 2);
            Vector3[] AtLevel(float y) => world.Where(p => Mathf.Abs(p.y - y) < 0.02f).ToArray();
            Vector3 Centre(Vector3[] ps) => ps.Aggregate(Vector3.zero, (a, b) => a + b) / ps.Length;

            Vector3[] lowStep = AtLevel(lowTop);
            Vector3 down = Vector3.ProjectOnPlane(Centre(lowStep) - Centre(AtLevel(topY)), Vector3.up).normalized; // hacia la plaza
            Vector3 side = Vector3.Cross(Vector3.up, down).normalized;
            float front = lowStep.Max(p => Vector3.Dot(p, down));
            float tread = front - lowStep.Min(p => Vector3.Dot(p, down));
            float back = world.Min(p => Vector3.Dot(p, down));
            float w0 = lowStep.Min(p => Vector3.Dot(p, side)), w1 = lowStep.Max(p => Vector3.Dot(p, side));
            Vector3 At(float along, float across, float y) => down * along + side * across + Vector3.up * y;

            float GroundAt(float along, float across)
            {
                var ray = new Ray(At(along, across, topY + 50f), Vector3.down);
                return ground.Raycast(ray, out RaycastHit hit, 200f) ? hit.point.y : float.NaN;
            }

            var steps = new List<(float a0, float a1, float top)>();
            float lowestGround = baseY, stepTop = lowTop;
            for (int i = 1; i <= 24; i++)
            {
                float a0 = front + (i - 1) * tread, a1 = front + i * tread, lowest = float.MaxValue;
                foreach (float a in new[] { a0, a1, a1 + 0.4f })
                    for (int k = 0; k <= 4; k++)
                    {
                        float g = GroundAt(a, Mathf.Lerp(w0, w1, k / 4f));
                        if (!float.IsNaN(g)) lowest = Mathf.Min(lowest, g);
                    }
                if (lowest == float.MaxValue || stepTop - lowest <= 0.3f) break; // desde el suelo ya se sube al último peldaño
                stepTop -= riser;
                steps.Add((a0, a1, stepTop));
                lowestGround = Mathf.Min(lowestGround, lowest);
            }

            float bottom = lowestGround - 0.5f;
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            void Box(float a0, float a1, float b0, float b1, float y0, float y1)
            {
                Vector3 P(int i) => At((i & 1) == 0 ? a0 : a1, (i & 2) == 0 ? b0 : b1, (i & 4) == 0 ? y0 : y1);
                Quad(P(4), P(5), P(7), P(6), Vector3.up);
                Quad(P(0), P(2), P(3), P(1), Vector3.down);
                Quad(P(1), P(3), P(7), P(5), down);
                Quad(P(0), P(4), P(6), P(2), -down);
                Quad(P(2), P(6), P(7), P(3), side);
                Quad(P(0), P(1), P(5), P(4), -side);
            }
            void Quad(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, Vector3 normal)
            {
                int first = vertices.Count;
                foreach (Vector3 p in new[] { p0, p1, p2, p3 })
                {
                    vertices.Add(p);
                    // la sillería del arco tiene 12,8 m por vuelta de UV
                    Vector2 uv = Mathf.Abs(normal.y) > 0.5f ? new Vector2(Vector3.Dot(p, side), Vector3.Dot(p, down))
                        : new Vector2(Mathf.Abs(Vector3.Dot(normal, down)) > 0.5f ? Vector3.Dot(p, side) : Vector3.Dot(p, down), p.y);
                    uvs.Add(uv / 12.8f);
                }
                bool clockwise = Vector3.Dot(Vector3.Cross(p1 - p0, p2 - p0), normal) > 0f; // Unity: la cara visible gira en horario
                triangles.AddRange(clockwise ? new[] { 0, 1, 2, 0, 2, 3 } : new[] { 0, 2, 1, 0, 3, 2 });
                for (int t = triangles.Count - 6; t < triangles.Count; t++) triangles[t] += first;
            }

            foreach ((float a0, float a1, float top) in steps) Box(a0, a1, w0, w1, bottom, top);
            Box(back, front, w0 - 0.5f, w1 + 0.5f, bottom, baseY); // bajo los peldaños originales y sus pretiles

            var piece = new GameObject(StairFootName) { layer = stairs.gameObject.layer };
            piece.transform.SetParent(stairs.transform.parent, false);
            GameObjectUtility.SetStaticEditorFlags(piece, GameObjectUtility.GetStaticEditorFlags(stairs.gameObject));
            var mesh = new Mesh { name = StairFootName };
            mesh.SetVertices(vertices.Select(v => piece.transform.InverseTransformPoint(v)).ToList());
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(triangles, 0);
            mesh.RecalculateNormals();
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            AssetDatabase.DeleteAsset(StairFootMeshPath);
            AssetDatabase.CreateAsset(mesh, StairFootMeshPath);
            piece.AddComponent<MeshFilter>().sharedMesh = mesh;
            piece.AddComponent<MeshRenderer>().sharedMaterials = stairs.GetComponent<MeshRenderer>().sharedMaterials.Take(1).ToArray();
            piece.AddComponent<MeshCollider>().sharedMesh = mesh;
            Debug.Log($"[Qazrix] Escalinata del Arco de la Estrella: {steps.Count} peldaños de arranque ({riser:0.000} x {tread:0.00} m), " +
                      $"el último a {stepTop:0.00} m; suelo más bajo bajo ellos {lowestGround:0.00} m");
            return steps.Count;
        }

        /// <summary>
        /// La textura de la muralla (Ciudad_Muro, 3 m por vuelta) para piezas cuyas UV abarcan <paramref name="uMeters"/> x
        /// <paramref name="vMeters"/> metros por unidad: una copia con el mosaico ajustado, para que la piedra tenga el mismo tamaño.
        /// </summary>
        /// <summary>Los monumentos se escalan, salvo el Arco de la Estrella, que es un hueco de la muralla (y la muralla no se escala);
        /// de ese conjunto solo se escala la Torre de Bujaco, la atalaya.</summary>
        private static void MakeClimbable(GameObject piece)
        {
            if (piece.name.StartsWith("Arco_Estrella", StringComparison.Ordinal) && !piece.name.StartsWith("Arco_Estrella__AE_bujaco", StringComparison.Ordinal)) return;
            if (piece.GetComponent<Qazrix.World.ClimbableSurface>() == null) piece.AddComponent<Qazrix.World.ClimbableSurface>();
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.ClimbableBatch: marca los monumentos de Z01 como escalables sin rehacer la escena.</summary>
        public static void ClimbableBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                GameObject zones = GameObject.Find(ZonesName);
                int marked = 0;
                foreach (MeshCollider collider in zones.GetComponentsInChildren<MeshCollider>(true))
                {
                    MakeClimbable(collider.gameObject);
                    marked++;
                }
                int total = zones.GetComponentsInChildren<Qazrix.World.ClimbableSurface>(true).Length;
                EditorSceneManager.MarkSceneDirty(zones.scene);
                EditorSceneManager.SaveOpenScenes();
                Debug.Log($"[Qazrix] Monumentos escalables: {total} de {marked} piezas con colisionador");
            }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }

        private static Material WallStone(string name, float uMeters, float vMeters)
        {
            Material source = CityWallMaterial.Ensure();
            string path = $"{Folder}/Materials/{name}.mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null)
            {
                material = new Material(source);
                AssetDatabase.CreateAsset(material, path);
            }
            else material.CopyPropertiesFromMaterial(source);
            var tiling = new Vector2(uMeters / 3f, vMeters / 3f);
            foreach (string property in new[] { "_BaseMap", "_MainTex", "_BumpMap" })
                if (material.HasProperty(property)) material.SetTextureScale(property, tiling);
            EditorUtility.SetDirty(material);
            return material;
        }

        private static Material Photo(string name, string file)
        {
            Material material = Flat(name, Color.white, 0.03f);
            Texture2D texture = ZoneTexture(file, false);
            foreach (string property in new[] { "_BaseMap", "_MainTex" })
                if (material.HasProperty(property)) material.SetTexture(property, texture);
            EditorUtility.SetDirty(material);
            return material;
        }

        private static Material Tinted(string name, string file, Color tint)
        {
            Material material = Photo(name, file);
            foreach (string property in new[] { "_BaseColor", "_Color" })
                if (material.HasProperty(property)) material.SetColor(property, tint);
            EditorUtility.SetDirty(material);
            return material;
        }

        private static Material ZoneMaterial(MaterialData data)
        {
            var color = new Color(data.color[0], data.color[1], data.color[2]);
            string id = "V6Z_" + data.name.Replace('.', '_');
            // piedra de las entradas (Arco de la Estrella): la misma textura que la muralla; sus UV son de 12,8 m por vuelta
            if (id == "V6Z_AE_mamposteria" || id == "V6Z_AE_silleria") return WallStone(id, 12.8f, 12.8f);
            Material material = Flat(id, color, data.smooth);
            if (!string.IsNullOrEmpty(data.texture))
            {
                Texture2D texture = ZoneTexture(data.texture, false);
                foreach (string property in new[] { "_BaseMap", "_MainTex" })
                    if (material.HasProperty(property)) material.SetTexture(property, texture);
                EditorUtility.SetDirty(material);
            }
            if (material.HasProperty("_BumpMap"))
            {
                bool relief = !string.IsNullOrEmpty(data.normal);
                material.SetTexture("_BumpMap", relief ? ZoneTexture(data.normal, true) : null);
                if (relief) material.EnableKeyword("_NORMALMAP");
                else material.DisableKeyword("_NORMALMAP");
                EditorUtility.SetDirty(material);
            }
            return material;
        }

        private static Texture2D ZoneTexture(string file, bool normal)
        {
            string path = $"{Folder}/Textures/{file}";
            AssetDatabase.ImportAsset(path);
            var importer = (TextureImporter)AssetImporter.GetAtPath(path);
            TextureImporterType type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (importer.textureType != type || importer.maxTextureSize < 4096 || importer.anisoLevel < 8)
            {
                importer.textureType = type;
                importer.maxTextureSize = 4096; // 12,8 m por textura: con 2k se vería borrosa de cerca
                importer.anisoLevel = 8;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        private static GameObject Import(string file, params (string Name, Material Material)[] materials)
        {
            string path = $"{Folder}/{file}";
            if (!File.Exists(path)) throw new FileNotFoundException($"Falta {path}: ejecuta Tools/Art/malla_v6/export_v6.py.");
            AssetDatabase.ImportAsset(path);
            var importer = (ModelImporter)AssetImporter.GetAtPath(path);
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.importAnimation = false;
            importer.animationType = ModelImporterAnimationType.None;
            importer.importCameras = false;
            importer.importLights = false;
            importer.importBlendShapes = false;
            importer.isReadable = true; // los colisionadores de la ciudad se crean al jugar
            importer.preserveHierarchy = true;
            foreach ((string name, Material material) in materials)
                importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), name), material);
            importer.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<GameObject>(path);
        }

        private static GameObject Place(GameObject model, string name)
        {
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
            instance.name = name;
            instance.transform.rotation = CityBlocks.ModelTurn * instance.transform.rotation;
            foreach (Transform t in instance.GetComponentsInChildren<Transform>()) t.gameObject.isStatic = true;
            return instance;
        }

        /// <summary>Edificios clave en orden de visita: centro (x, z), rumbo desde el que se llega (0 = este, 90 = norte) y distancia.</summary>
        private static readonly (float X, float Z, float Angle, float Radius)[] Visits =
        {
            (50f, 60f, 150f, 62f),     // Arco de la Estrella y Torre de Bujaco
            (121f, 8f, 200f, 62f),     // Concatedral de Santa María
            (148f, 42f, 30f, 55f),     // Palacio de Carvajal
            (160f, -62f, -40f, 55f),   // Golfines de Abajo
            (104f, -88f, 80f, 68f),    // San Jorge
            (33f, -136f, 200f, 45f),   // Torre de Sande
            (-28f, -120f, 150f, 45f),  // Golfines de Arriba
        };

        private const int SandeVisit = 5;

        /// <summary>
        /// -executeMethod Qazrix.EditorTools.V6CityBuilder.VideoBatch (sin -nographics): fotogramas a 25 por segundo en la
        /// carpeta de la variable QAZRIX_FRAMES. A cada edificio se acerca en 7 s, desde el rumbo en que mejor se ve, y vuela
        /// 2 s hasta el siguiente.
        /// </summary>
        public static void VideoBatch()
        {
            const int width = 1280, height = 720, approach = 175, flight = 50;
            int code = 0;
            try
            {
                string folder = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
                if (string.IsNullOrEmpty(folder)) throw new InvalidOperationException("Falta la variable QAZRIX_FRAMES.");
                Directory.CreateDirectory(folder);
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                Physics.SyncTransforms();
                Transform zones = GameObject.Find(ZonesName).transform;

                Vector3 Target(int i) => new Vector3(Visits[i].X, city.GroundAt(Visits[i].X, Visits[i].Z) + 8f, Visits[i].Z);

                // u = 0: lejos y alto; u = 1: cerca. Gira 40° mientras se acerca.
                Vector3 Eye(int i, float heading, float u)
                {
                    float t = Mathf.SmoothStep(0f, 1f, u);
                    float angle = (heading - 40f * (1f - t)) * Mathf.Deg2Rad;
                    float radius = Visits[i].Radius * Mathf.Lerp(2.4f, 0.8f, t);
                    float rise = radius * Mathf.Lerp(0.62f, 0.48f, t) * (i == SandeVisit ? 1.6f : 1f); // entre casas altas
                    return Target(i) + new Vector3(Mathf.Cos(angle) * radius, rise, Mathf.Sin(angle) * radius);
                }

                // Parte del edificio que se ve desde el recorrido: rayos a una rejilla de puntos que no tapen otros volúmenes.
                float Visibility(int i, float heading)
                {
                    float seen = 0f, total = 0f;
                    foreach (float u in new[] { 0.35f, 0.65f, 0.85f, 1f })
                    {
                        Vector3 eye = Eye(i, heading, u), target = Target(i);
                        Vector3 side = Vector3.Cross(Vector3.up, target - eye).normalized;
                        for (int x = -2; x <= 2; x++)
                            for (int y = -1; y <= 2; y++)
                            {
                                Vector3 to = target + side * (x * 5f) + Vector3.up * (y * 4f) - eye;
                                float weight = u > 0.8f ? 2f : 1f;
                                total += weight;
                                if (!Physics.Raycast(eye, to.normalized, out RaycastHit hit, to.magnitude, ~0, QueryTriggerInteraction.Ignore)
                                    || hit.transform.IsChildOf(zones))
                                    seen += weight;
                            }
                    }
                    return seen / total;
                }

                var headings = new float[Visits.Length];
                for (int i = 0; i < Visits.Length; i++)
                {
                    float best = -1f;
                    for (int d = 0; d < 360; d += 10)
                    {
                        // La Torre de Sande, siempre por la fachada de la hiedra y las ventanas.
                        if (i == SandeVisit && Mathf.Abs(Mathf.DeltaAngle(d, 250f)) > 30f) continue;
                        // A igualdad de visión, el rumbo más parecido al previsto.
                        float score = Visibility(i, d) - 0.0003f * Mathf.Abs(Mathf.DeltaAngle(d, Visits[i].Angle));
                        if (score > best) { best = score; headings[i] = d; }
                    }
                    Debug.Log($"[Qazrix] Vídeo: edificio {i} desde {headings[i]:0}° (visible {best:0.00})");
                }

                var cam = new GameObject("VideoCam") { hideFlags = HideFlags.HideAndDontSave }.AddComponent<Camera>();
                cam.fieldOfView = 50f;
                cam.farClipPlane = 4000f;
                var rt = new RenderTexture(width, height, 24) { antiAliasing = 4 };
                var tex = new Texture2D(width, height, TextureFormat.RGB24, false);
                cam.targetTexture = rt;
                int frame = 0;
                void Shoot(Vector3 eye, Vector3 target)
                {
                    cam.transform.position = eye;
                    cam.transform.LookAt(target);
                    cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                    File.WriteAllBytes($"{folder}/f{frame++:0000}.png", tex.EncodeToPNG());
                }

                for (int i = 0; i < Visits.Length; i++)
                {
                    for (int f = 0; f < approach; f++)
                        Shoot(Eye(i, headings[i], Mathf.Min(1f, f / (approach - 26f))), Target(i)); // acaba parado 1 s
                    if (i == Visits.Length - 1) break;
                    Vector3 from = Eye(i, headings[i], 1f), to = Eye(i + 1, headings[i + 1], 0f);
                    for (int f = 1; f <= flight; f++)
                    {
                        float u = Mathf.SmoothStep(0f, 1f, f / (flight + 1f));
                        Vector3 lift = Vector3.up * (Mathf.Sin(u * Mathf.PI) * 25f);
                        Shoot(Vector3.Lerp(from, to, u) + lift, Vector3.Lerp(Target(i), Target(i + 1), u));
                    }
                }
                RenderTexture.active = null;
                cam.targetTexture = null;
                Debug.Log($"[Qazrix] Vídeo: {frame} fotogramas en {folder}");
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.CristoBatch (sin -nographics): el Arco del Cristo por fuera, por dentro y de cerca.</summary>
        public static void CristoBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                void Shot(string name, Vector3 eye, Vector3 target) =>
                    PrototypePreview.Capture($"Reports/QA/v6_{name}.png", eye, target, 4000f);
                float x = 210f, z = -102.2f;                           // CRISTO_C de plantas_plano.py (V6) + (6, -102)
                var c = new Vector3(x, city.GroundAt(x, z) + 3.5f, z);
                var n = new Vector3(0.969f, 0f, -0.247f);
                Shot("cristo_fuera", c + n * 15f + Vector3.up * 3f, c);
                Shot("cristo_dentro", c - n * 15f + Vector3.up * 3f, c);
                Shot("cristo_cerca", c + n * 7f + Vector3.up * 1.5f, c + Vector3.up * 1f);
                Shot("cristo_oblicua", c + n * 12f + new Vector3(-0.247f, 0f, -0.969f) * 12f + Vector3.up * 5f, c);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.NuevosBatch (sin -nographics): Palacio de las Veletas e iglesia de San Pablo.</summary>
        public static void NuevosBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                void Shot(string name, Vector3 eye, Vector3 target) =>
                    PrototypePreview.Capture($"Reports/QA/v6_{name}.png", eye, target, 4000f);
                var veletas = new Vector3(105.6f, city.GroundAt(105.6f, -191.2f) + 9f, -191.2f);
                var sanPablo = new Vector3(69.5f, city.GroundAt(69.5f, -188f) + 8f, -188f);
                Shot("veletas_fachada", veletas + new Vector3(-38f, 16f, 18f), veletas);
                Shot("veletas_aerea", veletas + new Vector3(30f, 45f, -45f), veletas);
                Shot("san_pablo_portada", sanPablo + new Vector3(-30f, 10f, 4f), sanPablo + new Vector3(0f, 2f, 6f));
                Shot("san_pablo_aerea", sanPablo + new Vector3(-35f, 35f, -30f), sanPablo);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.EntradasBatch (sin -nographics no sirve): una foto de cada entrada a la muralla, desde fuera.</summary>
        public static void EntradasBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                // centro y salida (hacia fuera de la ciudad); coordenadas de Unity = V6 + (6, -102)
                var gates = new (string Name, float X, float Z, Vector2 Out)[]
                {
                    ("cristo", 210f, -102.2f, new Vector2(0.969f, -0.247f)),
                    ("arco_estrella", 41f, 151f, new Vector2(-0.82f, 0.57f)),
                    ("puerta_merida", -0.4f, -265.4f, new Vector2(-80f, -225f).normalized),
                    ("puerta_coria", 144.5f, 88.3f, new Vector2(64f, 128f).normalized),
                };
                Bounds ab = UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None)
                    .Where(r => r.name.StartsWith("Arco_Estrella", StringComparison.Ordinal))
                    .Select(r => r.bounds).Aggregate((a, c) => { a.Encapsulate(c); return a; });
                Debug.Log($"[Qazrix] Arco_Estrella bounds {ab.min} {ab.max}");
                foreach (var (side, dir) in new[] { ("e", Vector3.right), ("o", Vector3.left), ("n", Vector3.forward), ("s", Vector3.back) })
                {
                    var t = new Vector3(ab.center.x, ab.min.y + 4f, ab.center.z);
                    var e = t + dir * 28f; e.y = Mathf.Max(city.GroundAt(e.x, e.z), ab.min.y) + 4f;
                    PrototypePreview.Capture($"Reports/QA/entrada_arco_estrella_{side}.png", e, t, 4000f);
                }
                foreach (var g in gates)
                {
                    var target = new Vector3(g.X, city.GroundAt(g.X, g.Z) + 3.5f, g.Z);
                    var eye = target + new Vector3(g.Out.x, 0f, g.Out.y) * 16f + Vector3.up * 2.5f;
                    PrototypePreview.Capture($"Reports/QA/entrada_{g.Name}.png", eye, target, 4000f);
                }
            }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.V6CityBuilder.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                void Shot(string name, Vector3 eye, Vector3 target) =>
                    PrototypePreview.Capture($"Reports/QA/v6_{name}.png", eye, target, 4000f);
                var santaMaria = new Vector3(121f, city.GroundAt(121f, 9f) + 8f, 9f);
                var sanJorge = new Vector3(104f, city.GroundAt(104f, -91f) + 8f, -91f);
                var plaza = new Vector3(20f, city.GroundAt(20f, 75f) + 4f, 75f);
                Shot("conjunto", new Vector3(-260f, 280f, -380f), new Vector3(60f, 20f, -20f));
                Shot("santa_maria", santaMaria + new Vector3(-55f, 45f, -55f), santaMaria);
                Shot("san_jorge", sanJorge + new Vector3(-30f, 35f, 55f), sanJorge);
                Shot("plaza_mayor", plaza + new Vector3(-50f, 25f, 15f), plaza);
                // Vistas generales de la parte antigua, desde cuatro lados y en planta.
                var old_ = new Vector3(80f, city.GroundAt(80f, -40f), -40f);
                Shot("antigua_sur", old_ + new Vector3(0f, 220f, -330f), old_);
                Shot("antigua_norte", old_ + new Vector3(0f, 220f, 330f), old_);
                Shot("antigua_este", old_ + new Vector3(330f, 220f, 0f), old_);
                Shot("antigua_oeste", old_ + new Vector3(-330f, 220f, 0f), old_);
                Shot("antigua_planta", old_ + new Vector3(0f, 520f, -1f), old_);
                // Primeros planos de los edificios singulares (texturas y volúmenes de debajo).
                string[] names = { "arco", "santa_maria_cerca", "carvajal", "golfines_abajo", "san_jorge_cerca", "sande", "golfines_arriba" };
                for (int i = 0; i < Visits.Length; i++)
                {
                    var v = Visits[i];
                    var target = new Vector3(v.X, city.GroundAt(v.X, v.Z) + 7f, v.Z);
                    float angle = (v.Angle + 50f) * Mathf.Deg2Rad, r = v.Radius * 0.7f;
                    Shot(names[i], target + new Vector3(Mathf.Cos(angle) * r, r * 0.55f, Mathf.Sin(angle) * r), target);
                }
                // Santa María y San Jorge desde los cuatro costados (norte = +z, este = +x).
                foreach (var (building, x, z, back, up) in new[] { ("santa_maria", 121f, 9f, 58f, 52f), ("san_jorge", 102f, -87f, 82f, 74f) })
                {
                    var target = new Vector3(x, city.GroundAt(x, z) + 9f, z);
                    foreach (var (side, dir) in new[] { ("norte", Vector3.forward), ("este", Vector3.right), ("sur", Vector3.back), ("oeste", Vector3.left) })
                        Shot($"{building}_lado_{side}", target + dir * back + Vector3.up * up, target);
                }
                var player = UnityEngine.Object.FindFirstObjectByType<Qazrix.Prototype.PrototypePlayerController>();
                Vector3 at = player.transform.position;
                Shot("salida", at + new Vector3(-4f, 2.5f, -7f), at + new Vector3(10f, 2f, 8f));
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }
    }
}
