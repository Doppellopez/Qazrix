using System;
using System.Collections.Generic;
using System.IO;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Fotogramas de un recorrido aéreo por toda la muralla, a 20 m sobre el adarve (el vídeo se monta con ffmpeg).</summary>
    public static class WallFlyover
    {
        [Serializable] private sealed class P { public float x, y; }
        [Serializable] private sealed class Ring { public P[] anillo; }

        private const float Height = 20f, WalkTop = 6.75f, Speed = 40f, Fps = 30f, Step = 1f;
        private const int Width = 1280, FrameHeight = 720;

        /// <summary>-executeMethod Qazrix.EditorTools.WallFlyover.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                Physics.SyncTransforms();
                Ring ring = JsonUtility.FromJson<Ring>(File.ReadAllText("Reports/QA/murallas_1229/anillo.json"));

                // Anillo a Unity (x + 6, z - 102) y remuestreo cada metro.
                var pts = new List<Vector2>();
                for (int i = 0; i < ring.anillo.Length; i++) pts.Add(new Vector2(ring.anillo[i].x + 6f, ring.anillo[i].y - 102f));
                var path = new List<Vector2>();
                for (int i = 0; i + 1 < pts.Count; i++)
                {
                    float len = Vector2.Distance(pts[i], pts[i + 1]);
                    for (float d = 0f; d < len; d += Step) path.Add(Vector2.Lerp(pts[i], pts[i + 1], d / len));
                }
                int n = path.Count;
                // Suavizado circular (ventana de 41 m) del trazado y de la cota del suelo.
                var smooth = new Vector2[n];
                var ground = new float[n];
                for (int i = 0; i < n; i++) ground[i] = city.GroundAt(path[i].x, path[i].y);
                var gs = new float[n];
                for (int i = 0; i < n; i++)
                {
                    Vector2 sum = Vector2.zero; float g = 0f;
                    for (int k = -20; k <= 20; k++) { int j = ((i + k) % n + n) % n; sum += path[j]; g += ground[j]; }
                    smooth[i] = sum / 41f; gs[i] = g / 41f;
                }

                string dir = "Reports/QA/murallas_1229/frames";
                Directory.CreateDirectory(dir);
                foreach (string old in Directory.GetFiles(dir, "*.png")) File.Delete(old);

                int frames = Mathf.RoundToInt(n / Speed * Fps);
                var go = new GameObject("FlyoverCam") { hideFlags = HideFlags.HideAndDontSave };
                var cam = go.AddComponent<Camera>();
                cam.fieldOfView = 60f; cam.farClipPlane = 4000f;
                var rt = new RenderTexture(Width, FrameHeight, 24);
                var tex = new Texture2D(Width, FrameHeight, TextureFormat.RGB24, false);
                cam.targetTexture = rt;
                Vector3 prevLook = Vector3.zero;
                for (int f = 0; f < frames; f++)
                {
                    float s = f / Fps * Speed;
                    Vector3 Pos(float d)
                    {
                        float q = ((d % n) + n) % n; int a = (int)q, b = (a + 1) % n; float t = q - a;
                        Vector2 p = Vector2.Lerp(smooth[a], smooth[b], t);
                        return new Vector3(p.x, Mathf.Lerp(gs[a], gs[b], t) + WalkTop, p.y);
                    }
                    Vector3 here = Pos(s);
                    Vector3 ahead = Pos(s + 45f);
                    cam.transform.position = here + Vector3.up * Height;
                    Vector3 look = Vector3.Lerp(prevLook == Vector3.zero ? ahead : prevLook, ahead, 0.25f);
                    prevLook = look;
                    cam.transform.LookAt(look);
                    cam.Render();
                    if (f == 0) for (int i = 0; i < 6; i++) cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, Width, FrameHeight), 0, 0);
                    File.WriteAllBytes($"{dir}/f{f:0000}.png", tex.EncodeToPNG());
                }
                RenderTexture.active = null;
                UnityEngine.Object.DestroyImmediate(go);
                Debug.Log($"[Qazrix] Recorrido: {frames} fotogramas, {n} m de muralla");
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
