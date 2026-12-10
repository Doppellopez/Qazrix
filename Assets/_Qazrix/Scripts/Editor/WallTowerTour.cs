using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Fotogramas de un recorrido de torre en torre por las torres de la muralla (todas, con rótulo)
    /// (posición de <c>Tools/Art/malla_v6/murallas_1229.py</c>: coordenadas oficiales del Ayuntamiento emparejadas con el levantamiento).
    /// Escribe también los tiempos de cada rótulo para montarlos con ffmpeg.
    /// </summary>
    public static class WallTowerTour
    {
        private static readonly (string Name, float X, float Y)[] Towers =
        {
            // Centro de la torre en metros locales de la V6: las que tienen nombre y despues el resto del levantamiento.
            ("Torre de Bujaco", 37f, 180f),
            ("Torre de los Púlpitos", 24.7f, 136.7f),
            ("Torre de la Yerba", -6.6f, 111f),
            ("Torre del Horno", -34f, 57f),
            ("Torre del Postigo de Santa Ana", -71f, 10f),
            ("Torre del Aver", -98f, -69f),
            ("Torre Redonda", -117.4f, -141f),
            ("Torre Mochada", 89.7f, -189.5f),
            ("Torre a la entrada del Olivar", 147f, -170f),
            ("Torre del Olivar", 160f, -140f),
            ("Torre de los Pozos", 195f, -126f),
            ("Torre del Río", 208f, -25f),
            ("Torre del Arco del Cristo", 205f, 0f),
            ("Torre del Aire", 218f, 155f),
            ("Torre del Socorro", 163f, 198f),
            ("Torre sin nombre en las fuentes", 240.3f, 118.2f),
            ("Torre sin nombre en las fuentes", -79.6f, -50.1f),
            ("Torre sin nombre en las fuentes", 135.1f, 221f),
            ("Torre sin nombre en las fuentes", 231f, 71.5f),
        };

        private const float Fps = 30f, Dwell = 2.6f, Transit = 1.6f, Radius = 34f, Lift = 17f;
        private const int Width = 1280, Height = 720;

        private struct Pose { public Vector3 Eye, Look; }

        /// <summary>-executeMethod Qazrix.EditorTools.WallTowerTour.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                Physics.SyncTransforms();
                var centre = new Vector2(66f, -82f);

                // Orden por ángulo alrededor de la ciudad, empezando por Bujaco.
                var list = Towers.Select(t => new { t.Name, P = new Vector2(t.X + 6f, t.Y - 102f) }).ToList();
                float Angle(Vector2 p) => Mathf.Atan2(p.y - centre.y, p.x - centre.x) * Mathf.Rad2Deg;
                float start = Angle(list[0].P);
                list = list.OrderBy(t => (start - Angle(t.P) + 720f) % 360f).ToList();

                var poses = new List<(string Name, Pose A, Pose B, Vector3 Target)>();
                foreach (var t in list)
                {
                    float ground = city.GroundAt(t.P.x, t.P.y);
                    var target = new Vector3(t.P.x, ground + 9f, t.P.y);
                    Vector2 outward = (t.P - centre).normalized;
                    float baseAngle = Mathf.Atan2(outward.y, outward.x) * Mathf.Rad2Deg;
                    Pose At(float a)
                    {
                        float r = a * Mathf.Deg2Rad;
                        var eye = new Vector3(t.P.x + Mathf.Cos(r) * Radius, ground + Lift, t.P.y + Mathf.Sin(r) * Radius);
                        return new Pose { Eye = eye, Look = target };
                    }
                    poses.Add((t.Name, At(baseAngle + 35f), At(baseAngle - 35f), target));
                }

                string dir = "Reports/QA/murallas_1229/tour";
                Directory.CreateDirectory(dir);
                foreach (string old in Directory.GetFiles(dir, "*.png")) File.Delete(old);

                var go = new GameObject("TourCam") { hideFlags = HideFlags.HideAndDontSave };
                var cam = go.AddComponent<Camera>();
                cam.fieldOfView = 55f; cam.farClipPlane = 4000f;
                var rt = new RenderTexture(Width, Height, 24);
                var tex = new Texture2D(Width, Height, TextureFormat.RGB24, false);
                cam.targetTexture = rt;

                var times = new List<string>();
                int frame = 0;
                void Shoot(Pose p)
                {
                    cam.transform.position = p.Eye;
                    cam.transform.LookAt(p.Look);
                    cam.Render();
                    if (frame == 0) for (int i = 0; i < 6; i++) cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
                    File.WriteAllBytes($"{dir}/f{frame:00000}.png", tex.EncodeToPNG());
                    frame++;
                }

                for (int k = 0; k < poses.Count; k++)
                {
                    var cur = poses[k];
                    int n = Mathf.RoundToInt(Dwell * Fps);
                    float t0 = frame / Fps;
                    for (int i = 0; i < n; i++)
                    {
                        float u = Mathf.SmoothStep(0f, 1f, i / (float)(n - 1));
                        Shoot(new Pose { Eye = Vector3.Lerp(cur.A.Eye, cur.B.Eye, u), Look = cur.Target });
                    }
                    times.Add($"{t0:0.00}\t{frame / Fps:0.00}\t{cur.Name}");
                    if (k + 1 < poses.Count)
                    {
                        var next = poses[k + 1];
                        int m = Mathf.RoundToInt(Transit * Fps);
                        for (int i = 0; i < m; i++)
                        {
                            float u = Mathf.SmoothStep(0f, 1f, (i + 1) / (float)(m + 1));
                            Vector3 eye = Vector3.Lerp(cur.B.Eye, next.A.Eye, u);
                            eye.y += Mathf.Sin(u * Mathf.PI) * 22f;
                            Shoot(new Pose { Eye = eye, Look = Vector3.Lerp(cur.Target, next.Target, u) });
                        }
                    }
                }
                File.WriteAllLines("Reports/QA/murallas_1229/tour_tiempos.txt", times);
                RenderTexture.active = null;
                UnityEngine.Object.DestroyImmediate(go);
                Debug.Log($"[Qazrix] Recorrido de torres: {frame} fotogramas, {poses.Count} torres");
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
