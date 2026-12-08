using System;
using System.IO;
using System.Linq;
using Qazrix.Simulation.World;
using Qazrix.World;
using UnityEditor;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Iglesia de San Francisco Javier y plaza de San Jorge en Z01. El modelo (FBX y texturas) lo genera
    /// <c>Tools/Art/san_jorge/make_san_jorge.py</c>; aquí se crean los materiales, el prefab con colisionadores y se coloca
    /// en la escena, quitando de la ciudad los volúmenes del LiDAR que ocupaban ese solar (<see cref="CityBlocks.SetClearAreas"/>).
    /// </summary>
    public static class SanJorgeBuilder
    {
        public const string Folder = "Assets/_Qazrix/Art/Environment/SanJorge";
        public const string ModelPath = Folder + "/SanJorge.fbx";
        public const string TextureFolder = Folder + "/Textures";
        public const string MaterialFolder = Folder + "/Materials";
        public const string PrefabPath = Folder + "/SanJorge.prefab";
        public const string DataPath = "Assets/_Qazrix/Data/Zones/Z01/z01_san_jorge.json";
        public const string RootName = "San_Jorge";
        public const string PlazaName = "San_Jorge_Plaza";
        public const string PavingMaterialName = "SJ_granito_plaza";

        private struct Surface
        {
            public string Material;
            public string Texture; // null: color liso
            public Color Color;
            public float Smoothness, Metallic, Bump;
        }

        private static readonly Surface[] Surfaces =
        {
            new Surface { Material = "SJ_cal_blanca", Texture = "cal_color.png", Color = Color.white, Smoothness = 0.05f },
            new Surface { Material = "SJ_silleria", Texture = "silleria_color.png", Color = new Color(1.06f, 0.98f, 0.86f), Smoothness = 0.08f },
            new Surface { Material = "SJ_granito_liso", Texture = "granito_liso_color.png", Color = new Color(1.30f, 1.20f, 1.02f), Smoothness = 0.12f },
            new Surface { Material = "SJ_cipres", Color = new Color(0.11f, 0.17f, 0.08f), Smoothness = 0f },
            new Surface { Material = "SJ_cipres_claro", Color = new Color(0.18f, 0.26f, 0.12f), Smoothness = 0f },
            new Surface { Material = "SJ_mamposteria", Texture = "mamposteria_color.png", Color = new Color(1.40f, 1.26f, 1.07f), Smoothness = 0.05f },
            new Surface { Material = "SJ_teja", Texture = "teja_color.png", Color = Color.white, Smoothness = 0.15f },
            new Surface { Material = "SJ_puerta", Texture = "madera_color.png", Color = Color.white, Smoothness = 0.2f },
            new Surface { Material = PavingMaterialName, Texture = "granito_plaza_color.png", Color = new Color(1.08f, 1.04f, 0.97f), Smoothness = 0.1f },
            new Surface { Material = "SJ_chapitel", Color = new Color(0.40f, 0.35f, 0.17f), Smoothness = 0.05f },
            new Surface { Material = "SJ_vidrio_oscuro", Color = new Color(0.03f, 0.04f, 0.05f), Smoothness = 0.85f },
            new Surface { Material = "SJ_hierro", Color = new Color(0.02f, 0.02f, 0.02f), Smoothness = 0.4f, Metallic = 0.7f },
            new Surface { Material = "SJ_bronce_patina", Color = new Color(0.12f, 0.17f, 0.13f), Smoothness = 0.5f, Metallic = 0.5f },
            new Surface { Material = "SJ_bronce", Color = new Color(0.07f, 0.075f, 0.06f), Smoothness = 0.45f, Metallic = 0.45f },
        };

        /// <summary>Piezas pequeñas sin colisionador: no cambian por dónde se anda ni se trepa.</summary>
        private static bool NeedsCollider(string name) =>
            !(name.StartsWith("SJ_vidrio", StringComparison.Ordinal) || name == "SJ_campanas" || name == "SJ_santo"
              || name.StartsWith("SJ_hojas", StringComparison.Ordinal) || name.StartsWith("SJ_remates", StringComparison.Ordinal));

        [MenuItem("Qazrix/Arte/Crear prefab de San Jorge", priority = 61)]
        public static void BuildFromMenu()
        {
            EnsurePrefab();
            AssetDatabase.SaveAssets();
        }

        /// <summary>-executeMethod Qazrix.EditorTools.SanJorgeBuilder.BuildBatch</summary>
        public static void BuildBatch()
        {
            int code = 0;
            try
            {
                EnsurePrefab();
                AssetDatabase.SaveAssets();
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        public static Material EnsureMaterial(string name)
        {
            Surface s = Surfaces.Single(x => x.Material == name);
            Material material = PrototypeSceneBuilder.GetOrCreateMaterial(name, s.Color, MaterialFolder);
            if (s.Texture != null)
            {
                string path = $"{TextureFolder}/{s.Texture}";
                if (!File.Exists(path)) throw new FileNotFoundException($"Falta {path}: ejecuta Tools/Art/san_jorge/make_textures.py.");
                AssetDatabase.ImportAsset(path);
                var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                foreach (string property in new[] { "_BaseMap", "_MainTex" })
                    if (material.HasProperty(property)) material.SetTexture(property, texture);
            }
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", s.Color);
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", s.Smoothness);
            if (material.HasProperty("_Metallic")) material.SetFloat("_Metallic", s.Metallic);
            EditorUtility.SetDirty(material);
            return material;
        }

        public static GameObject EnsurePrefab()
        {
            if (!File.Exists(ModelPath)) throw new FileNotFoundException($"Falta {ModelPath}: ejecuta Tools/Art/san_jorge/make_san_jorge.py.");
            AssetDatabase.ImportAsset(ModelPath);

            var importer = (ModelImporter)AssetImporter.GetAtPath(ModelPath);
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.importAnimation = false;
            importer.animationType = ModelImporterAnimationType.None;
            importer.importCameras = false;
            importer.importLights = false;
            importer.importBlendShapes = false;
            importer.isReadable = false;
            foreach (Surface s in Surfaces)
                importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), s.Material), EnsureMaterial(s.Material));
            importer.SaveAndReimport();

            var root = new GameObject(RootName);
            try
            {
                var model = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath));
                PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                while (model.transform.childCount > 0) model.transform.GetChild(0).SetParent(root.transform, false);
                UnityEngine.Object.DestroyImmediate(model);

                int colliders = 0;
                foreach (MeshFilter filter in root.GetComponentsInChildren<MeshFilter>())
                {
                    filter.gameObject.isStatic = true;
                    if (!NeedsCollider(filter.gameObject.name)) continue;
                    filter.gameObject.AddComponent<MeshCollider>().sharedMesh = filter.sharedMesh;
                    colliders++;
                }
                PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
                Debug.Log($"[Qazrix] Prefab de San Jorge: {root.GetComponentsInChildren<MeshFilter>().Length} piezas, {colliders} colisionadores · {PrefabPath}");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(root);
            }
            return AssetDatabase.LoadAssetAtPath<GameObject>(PrefabPath);
        }

        /// <summary>
        /// Rebaja el Terrain bajo la terraza y las escaleras: el MDT de 2 m convierte el muro y la escalinata en una rampa que
        /// asomaría por encima. Solo baja, nunca sube; fuera de ahí queda el mapa de alturas tal cual.
        /// </summary>
        public static void CarveTerrain(Terrain terrain)
        {
            var asset = AssetDatabase.LoadAssetAtPath<TextAsset>(DataPath);
            if (asset == null) throw new FileNotFoundException($"Faltan los datos de San Jorge ({DataPath}).");
            SanJorgeData d = SanJorgeData.Parse(asset.text);
            SanJorgeArea area = d.ToArea();
            TerrainData data = terrain.terrainData;
            int n = data.heightmapResolution;
            float[,] heights = data.GetHeights(0, 0, n, n);
            Vector3 origin = terrain.transform.position;
            float step = data.size.x / (n - 1);
            double reach = step * Math.Sqrt(2.0); // ningún triángulo que toque una pieza tiene un vértice más lejos
            int changed = 0;
            float deepest = 0f;
            for (int iz = 0; iz < n; iz++)
                for (int ix = 0; ix < n; ix++)
                {
                    float height = origin.y + heights[iz, ix] * data.size.y;
                    Vec2 m = area.ToModel(origin.x + ix * step, origin.z + iz * step);
                    double ceiling = d.CeilingAt(m.X, m.Z, reach);
                    if (double.IsPositiveInfinity(ceiling)) continue;
                    float limit = (float)(d.terraceY + ceiling) - 0.05f;
                    if (height <= limit) continue;
                    deepest = Mathf.Max(deepest, height - limit);
                    heights[iz, ix] = Mathf.Max(0f, (limit - origin.y) / data.size.y);
                    changed++;
                }
            data.SetHeights(0, 0, heights);
            EditorUtility.SetDirty(data);
            Debug.Log($"[Qazrix] San Jorge: terreno rebajado en {changed} muestras, como mucho {deepest:0.00} m");
        }

        /// <summary>
        /// Coloca la iglesia y el pavimento en la escena abierta (bajo los objetos «San_Jorge» y «San_Jorge_Plaza», que se
        /// sustituyen) y registra cuánto difiere el terreno de Z01 del MDT con el que se midió la plaza.
        /// </summary>
        public static GameObject Place(CityBlocks city, Terrain terrain)
        {
            var data = AssetDatabase.LoadAssetAtPath<TextAsset>(DataPath);
            if (data == null) throw new FileNotFoundException($"Faltan los datos de San Jorge ({DataPath}): ejecuta Tools/Art/san_jorge/make_san_jorge.py.");
            SanJorgeData d = SanJorgeData.Parse(data.text);
            SanJorgeArea area = d.ToArea();
            GameObject prefab = EnsurePrefab();

            foreach (string name in new[] { RootName, PlazaName })
                foreach (GameObject old in UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsSortMode.None)
                             .Where(t => t.parent == null && t.name == name).Select(t => t.gameObject).ToArray())
                    UnityEngine.Object.DestroyImmediate(old);

            float groundTerrace = terrain.SampleHeight(new Vector3((float)d.localX, 0f, (float)d.localZ)) + terrain.transform.position.y;
            Vec2 stairFoot = area.ToLocal(0.0, -18.0);
            float groundFoot = terrain.SampleHeight(new Vector3((float)stairFoot.X, 0f, (float)stairFoot.Z)) + terrain.transform.position.y;
            Debug.Log($"[Qazrix] San Jorge: terraza a {d.terraceY:0.00} m (modelo) frente a {groundTerrace:0.00} m (terreno Z01); " +
                      $"pie de la escalera a {d.terraceY + d.plazaBelowTerrace:0.00} m frente a {groundFoot:0.00} m");

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            instance.name = RootName;
            instance.transform.SetPositionAndRotation(new Vector3((float)d.localX, (float)d.terraceY, (float)d.localZ),
                Quaternion.Euler(0f, (float)d.yawDegrees, 0f));

            var plaza = new GameObject(PlazaName).AddComponent<SanJorgePlaza>();
            plaza.Configure(data, terrain, EnsureMaterial(PavingMaterialName));
            plaza.Build();
            EditorUtility.SetDirty(plaza);

            Debug.Log($"[Qazrix] San Jorge colocada en ({d.localX:0.0}, {d.terraceY:0.0}, {d.localZ:0.0}), giro {d.yawDegrees:0}°; " +
                      $"{plaza.CellCount} celdas de pavimento; {city.ExcludedPartCount} volúmenes del LiDAR retirados");
            return instance;
        }
    }
}
