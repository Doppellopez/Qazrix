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
    /// Vídeo panorámico de toda la zona Z01: una vuelta alta alrededor de la ciudad, una bajada y un vuelo a 80 m sobre los
    /// monumentos, y un final en que se sube y se mira la ciudad entera (la huerta del tesoro, a 450 m, sale en la vuelta alta). Los fotogramas van a la
    /// carpeta de QAZRIX_FRAMES (el vídeo se monta fuera, con ffmpeg).
    /// </summary>
    public static class CityPanorama
    {
        private const int Width = 1280, Height = 720;
        private const float Fps = 25f, FlightSpeed = 24f, ClearAbove = 55f;

        /// <summary>Puntos de paso (x, z) del vuelo, en el orden en que se visitan.</summary>
        private static readonly Vector2[] Route =
        {
            new Vector2(-30f, -122f),   // Golfines de Arriba
            new Vector2(38f, -140f),    // Torre de Sande y San Mateo
            new Vector2(105f, -190f),   // Palacio de las Veletas
            new Vector2(104f, -88f),    // San Jorge
            new Vector2(160f, -62f),    // Golfines de Abajo
            new Vector2(121f, 8f),      // Concatedral de Santa María
            new Vector2(148f, 42f),     // Palacio de Carvajal
            new Vector2(50f, 62f),      // Arco de la Estrella y Torre de Bujaco
        };

        /// <summary>-executeMethod Qazrix.EditorTools.CityPanorama.VideoBatch (sin -nographics)</summary>
        public static void VideoBatch()
        {
            int code = 0;
            try
            {
                string folder = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
                if (string.IsNullOrEmpty(folder)) throw new InvalidOperationException("Falta la variable QAZRIX_FRAMES.");
                Directory.CreateDirectory(folder);
                foreach (string old in Directory.GetFiles(folder, "f*.png")) File.Delete(old);

                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                Physics.SyncTransforms();

                float Ground(float x, float z) => city.GroundAt(x, z);
                Vector3 At(Vector2 p, float above) => new Vector3(p.x, Ground(p.x, p.y) + above, p.y);

                var cam = new GameObject("PanoramaCam") { hideFlags = HideFlags.HideAndDontSave }.AddComponent<Camera>();
                cam.fieldOfView = 60f;
                cam.farClipPlane = 6000f;
                var rt = new RenderTexture(Width, Height, 24) { antiAliasing = 4 };
                var tex = new Texture2D(Width, Height, TextureFormat.RGB24, false);
                cam.targetTexture = rt;
                int frame = 0;
                void Shoot(Vector3 eye, Vector3 target, float fade)
                {
                    cam.transform.position = eye;
                    cam.transform.LookAt(target);
                    cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
                    if (fade < 1f)
                    {
                        Color[] px = tex.GetPixels();
                        for (int i = 0; i < px.Length; i++) px[i] *= fade;
                        tex.SetPixels(px);
                    }
                    File.WriteAllBytes($"{folder}/f{frame++:0000}.png", tex.EncodeToPNG());
                }

                // 1) Vuelta alta alrededor de toda la zona, bajando poco a poco.
                var centre = At(new Vector2(190f, 20f), 0f);
                const int orbit = 300;
                Vector3 orbitEnd = Vector3.zero;
                for (int i = 0; i < orbit; i++)
                {
                    float u = i / (orbit - 1f), t = Mathf.SmoothStep(0f, 1f, u);
                    float a = Mathf.Lerp(-150f, 150f, u) * Mathf.Deg2Rad;              // casi una vuelta entera
                    float radius = Mathf.Lerp(480f, 330f, t);
                    var eye = centre + new Vector3(Mathf.Cos(a) * radius, Mathf.Lerp(330f, 190f, t), Mathf.Sin(a) * radius);
                    orbitEnd = eye;
                    Shoot(eye, centre + Vector3.up * 10f, Mathf.Min(1f, i / 20f));
                }

                // 2) Vuelo a 80 m sobre los monumentos: spline Catmull-Rom por los puntos de paso, a velocidad constante.
                var ctrl = new List<Vector3> { orbitEnd };
                foreach (Vector2 p in Route) ctrl.Add(At(p, 80f));
                Vector3 Spline(float s, int segs, Func<int, Vector3> pt)
                {
                    int i = Mathf.Clamp((int)s, 0, segs - 1);
                    float t = s - i;
                    Vector3 p0 = pt(Mathf.Max(0, i - 1)), p1 = pt(i), p2 = pt(i + 1), p3 = pt(Mathf.Min(segs, i + 2));
                    return 0.5f * (2f * p1 + (-p0 + p2) * t + (2f * p0 - 5f * p1 + 4f * p2 - p3) * t * t + (-p0 + 3f * p1 - 3f * p2 + p3) * t * t * t);
                }
                int segments = ctrl.Count - 1;
                // Longitud aproximada para repartir los fotogramas.
                var samples = new List<Vector3>();
                for (float s = 0f; s <= segments; s += 0.02f) samples.Add(Spline(s, segments, i => ctrl[i]));
                var cumulative = new List<float> { 0f };
                for (int i = 1; i < samples.Count; i++) cumulative.Add(cumulative[i - 1] + Vector3.Distance(samples[i - 1], samples[i]));
                float total = cumulative[cumulative.Count - 1];
                int flightFrames = Mathf.RoundToInt(total / FlightSpeed * Fps);
                Vector3 Point(float d)
                {
                    d = Mathf.Clamp(d, 0f, total);
                    int k = cumulative.BinarySearch(d);
                    if (k < 0) k = ~k;
                    k = Mathf.Clamp(k, 1, samples.Count - 1);
                    float u = Mathf.InverseLerp(cumulative[k - 1], cumulative[k], d);
                    Vector3 v = Vector3.Lerp(samples[k - 1], samples[k], u);
                    v.y = Mathf.Max(v.y, Ground(v.x, v.z) + ClearAbove);
                    return v;
                }
                Vector3 look = centre;
                for (int f = 0; f < flightFrames; f++)
                {
                    float d = Mathf.SmoothStep(0f, 1f, Mathf.Min(1f, f / 40f)) * 0f + f / (float)flightFrames * total;
                    Vector3 eye = Point(d);
                    Vector3 ahead = Point(d + 70f);
                    Vector3 want = new Vector3(ahead.x, Ground(ahead.x, ahead.z) + 12f, ahead.z);
                    look = f == 0 ? Vector3.Lerp(centre, want, 0.2f) : Vector3.Lerp(look, want, 0.08f);
                    Shoot(eye, look, 1f);
                }

                // 3) Final: se sube desde la huerta mirando hacia toda la ciudad, y funde a negro.
                Vector3 last = Point(total);
                var cityLook = At(new Vector2(100f, -30f), 10f);
                const int ending = 150;
                for (int i = 0; i < ending; i++)
                {
                    float u = i / (ending - 1f), t = Mathf.SmoothStep(0f, 1f, u);
                    Vector3 eye = last + Vector3.up * (t * 120f) + new Vector3(-1f, 0f, -0.6f).normalized * (t * 240f);   // sube y se echa atrás
                    Vector3 target = Vector3.Lerp(look, cityLook, t);
                    Shoot(eye, target, Mathf.Min(1f, (ending - 1 - i) / 25f));
                }

                RenderTexture.active = null;
                cam.targetTexture = null;
                Debug.Log($"[Qazrix] Panorámica: {frame} fotogramas ({frame / Fps:0} s), vuelo de {total:0} m");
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
