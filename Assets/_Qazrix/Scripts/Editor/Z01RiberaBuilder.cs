using System;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// La Ribera del Marco en Z01: excava un cauce somero en el Terrain y coloca encima la lámina de agua. El eje sale de la
    /// hidrografía municipal de 2012 (<c>Tools/Art/agua/make_ribera.py</c>); anchura, hondura y cota del agua son
    /// supuestas. Sin colisionador: se anda por el fondo y no cambia la navegación.
    /// </summary>
    public static class Z01RiberaBuilder
    {
        public const string DataPath = "Assets/_Qazrix/Data/Zones/Z01/z01_ribera.json";
        public const string MeshPath = "Assets/_Qazrix/Scenes/Z01/Z01_Ribera.asset";
        public const string RootName = "Ribera_del_Marco";
        private const float HalfWidth = 1.7f, BedHalfWidth = 2.4f, BankReach = 6f, Depth = 0.35f;

        [Serializable] private struct Point { public float x, z; }
        [Serializable] private sealed class Data { public Point[] points; }

        /// <summary>Rebaja el Terrain a lo largo del eje y devuelve la lámina de agua (aún sin colocar en la escena).</summary>
        public static Mesh CarveTerrain(Terrain terrain)
        {
            var asset = AssetDatabase.LoadAssetAtPath<TextAsset>(DataPath);
            if (asset == null) throw new FileNotFoundException($"Falta {DataPath}: ejecuta Tools/Art/agua/make_ribera.py.");
            Point[] p = JsonUtility.FromJson<Data>(asset.text).points;
            int count = p.Length;
            Vector3 origin = terrain.transform.position;

            // Cota del agua: el terreno junto al eje, suavizado y siempre cuesta abajo hacia donde corre.
            var ground = new float[count];
            for (int i = 0; i < count; i++) ground[i] = terrain.SampleHeight(new Vector3(p[i].x, 0f, p[i].z)) + origin.y;
            bool northward = ground[count - 1] < ground[0];
            var level = new float[count];
            for (int i = 0; i < count; i++)
            {
                float sum = 0f;
                int from = Mathf.Max(0, i - 12), to = Mathf.Min(count - 1, i + 12);
                for (int k = from; k <= to; k++) sum += ground[k];
                level[i] = sum / (to - from + 1) - 0.4f;
            }
            for (int n = 1; n < count; n++)
            {
                int i = northward ? n : count - 1 - n, previous = northward ? i - 1 : i + 1;
                level[i] = Mathf.Min(level[i], level[previous]);
            }

            TerrainData data = terrain.terrainData;
            int size = data.heightmapResolution;
            float[,] heights = data.GetHeights(0, 0, size, size);
            float step = data.size.x / (size - 1);
            var nearest = new float[size, size];
            var water = new float[size, size];
            for (int iz = 0; iz < size; iz++)
                for (int ix = 0; ix < size; ix++) nearest[iz, ix] = float.MaxValue;
            int reach = Mathf.CeilToInt(BankReach / step);
            for (int i = 0; i < count; i++)
            {
                int cx = Mathf.RoundToInt((p[i].x - origin.x) / step), cz = Mathf.RoundToInt((p[i].z - origin.z) / step);
                for (int iz = Mathf.Max(0, cz - reach); iz <= Mathf.Min(size - 1, cz + reach); iz++)
                    for (int ix = Mathf.Max(0, cx - reach); ix <= Mathf.Min(size - 1, cx + reach); ix++)
                    {
                        float distance = Vector2.Distance(new Vector2(origin.x + ix * step, origin.z + iz * step), new Vector2(p[i].x, p[i].z));
                        if (distance >= nearest[iz, ix]) continue;
                        nearest[iz, ix] = distance;
                        water[iz, ix] = level[i];
                    }
            }
            int changed = 0;
            float deepest = 0f;
            for (int iz = 0; iz < size; iz++)
                for (int ix = 0; ix < size; ix++)
                {
                    float distance = nearest[iz, ix];
                    if (distance > BankReach) continue;
                    float limit = distance <= BedHalfWidth
                        ? water[iz, ix] - Depth
                        : water[iz, ix] + 0.25f + (distance - BedHalfWidth) * 0.7f;
                    float height = origin.y + heights[iz, ix] * data.size.y;
                    if (height <= limit) continue;
                    deepest = Mathf.Max(deepest, height - limit);
                    heights[iz, ix] = Mathf.Max(0f, (limit - origin.y) / data.size.y);
                    changed++;
                }
            data.SetHeights(0, 0, heights);
            EditorUtility.SetDirty(data);
            Debug.Log($"[Qazrix] Ribera del Marco: {count} m de cauce, corre hacia el {(northward ? "norte" : "sur")}; " +
                      $"terreno rebajado en {changed} muestras, como mucho {deepest:0.00} m");

            var vertices = new Vector3[count * 2];
            var uv = new Vector2[count * 2];
            var triangles = new int[(count - 1) * 6];
            for (int i = 0; i < count; i++)
            {
                Point a = p[Mathf.Max(0, i - 1)], b = p[Mathf.Min(count - 1, i + 1)];
                Vector2 along = new Vector2(b.x - a.x, b.z - a.z).normalized;
                var side = new Vector3(-along.y, 0f, along.x) * HalfWidth;
                var centre = new Vector3(p[i].x, level[i], p[i].z);
                vertices[i * 2] = centre + side;      // izquierda, mirando hacia donde avanza el eje
                vertices[i * 2 + 1] = centre - side;  // derecha
                uv[i * 2] = new Vector2(0f, i / 3f);
                uv[i * 2 + 1] = new Vector2(1f, i / 3f);
                if (i == count - 1) continue;
                int v = i * 2, t = i * 6;
                triangles[t] = v; triangles[t + 1] = v + 2; triangles[t + 2] = v + 1;
                triangles[t + 3] = v + 1; triangles[t + 4] = v + 2; triangles[t + 5] = v + 3;
            }
            var mesh = new Mesh { name = RootName, vertices = vertices, uv = uv, triangles = triangles };
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        /// <summary>Guarda la lámina de agua y la pone en la escena abierta.</summary>
        public static void Place(Mesh mesh)
        {
            AssetDatabase.DeleteAsset(MeshPath);
            AssetDatabase.CreateAsset(mesh, MeshPath);

            Material material = PrototypeSceneBuilder.GetOrCreateMaterial("Z01_agua", new Color(0.10f, 0.25f, 0.27f));
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", 0.92f);
            EditorUtility.SetDirty(material);

            var water = new GameObject(RootName);
            water.AddComponent<MeshFilter>().sharedMesh = mesh;
            water.AddComponent<MeshRenderer>().sharedMaterial = material;
        }
    }
}
