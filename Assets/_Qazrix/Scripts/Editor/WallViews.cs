using System;
using System.IO;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas de las torres albarranas de la muralla (emplazamientos de <c>Reports/QA/murallas_1229/plan.json</c>).</summary>
    public static class WallViews
    {
        [Serializable] private sealed class Site { public float[] v6; }
        [Serializable] private sealed class Plan { public Site[] albarranas; }

        /// <summary>-executeMethod Qazrix.EditorTools.WallViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                Physics.SyncTransforms();
                Plan plan = JsonUtility.FromJson<Plan>(File.ReadAllText("Reports/QA/murallas_1229/plan.json"));
                var centre = new Vector3(66f, 0f, -82f);
                for (int i = 0; i < plan.albarranas.Length; i++)
                {
                    float x = plan.albarranas[i].v6[0] + 6f, z = plan.albarranas[i].v6[1] - 102f;
                    float y = city != null ? city.GroundAt(x, z) : 20f;
                    var tower = new Vector3(x, y + 8f, z);
                    Vector3 outward = new Vector3(x - centre.x, 0f, z - centre.z).normalized;
                    Vector3 side = Quaternion.Euler(0f, 55f, 0f) * outward;
                    PrototypePreview.Capture($"Reports/QA/murallas_1229/albarrana_{i + 1}.png", tower + side * 30f + Vector3.up * 8f, tower, 3000f);
                }
                PrototypePreview.Capture("Reports/QA/murallas_1229/aerea_sur.png", new Vector3(60f, 120f, -420f), new Vector3(60f, 0f, -150f), 4000f);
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
