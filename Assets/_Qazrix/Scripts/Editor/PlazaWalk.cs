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
    /// Recorrido a pie (cámara a 1,7 m del suelo) por la plaza de San Jorge: entra por el callejón del norte, cruza la plaza,
    /// mira las fachadas laterales y la iglesia desde la base de las escaleras, y sale por el este. Los fotogramas van a la
    /// carpeta de QAZRIX_FRAMES (el vídeo se monta con ffmpeg).
    /// </summary>
    public static class PlazaWalk
    {
        private const int Width = 1280, Height = 720;
        private const float Fps = 25f, Speed = 2.6f, EyeHeight = 1.7f;

        // (posición x, z) y punto al que se mira (x, z, altura sobre el suelo).
        private static readonly (Vector2 pos, Vector3 look)[] Keys =
        {
            (new Vector2(118f, -47f), new Vector3(116f, -62f, 2f)),
            (new Vector2(116f, -55f), new Vector3(110f, -70f, 5f)),
            (new Vector2(111f, -61f), new Vector3(104f, -88f, 12f)),
            (new Vector2(103f, -63f), new Vector3(96f, -60f, 5f)),
            (new Vector2(97f, -62f), new Vector3(88f, -52f, 4f)),
            (new Vector2(100f, -67f), new Vector3(104f, -88f, 13f)),
            (new Vector2(105f, -70f), new Vector3(104f, -88f, 20f)),
            (new Vector2(110f, -66f), new Vector3(104f, -88f, 15f)),
            (new Vector2(116f, -61f), new Vector3(128f, -56f, 4f)),
            (new Vector2(122f, -57f), new Vector3(122f, -45f, 3f)),
        };

        /// <summary>-executeMethod Qazrix.EditorTools.PlazaWalk.VideoBatch (sin -nographics)</summary>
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

                // Suelo: el punto más alto de superficie casi horizontal bajo el punto (en la plaza abierta no hay nada encima).
                float Floor(float x, float z)
                {
                    float best = float.NegativeInfinity;
                    foreach (RaycastHit h in Physics.RaycastAll(new Vector3(x, 80f, z), Vector3.down, 200f))
                        if (h.normal.y > 0.7f && h.point.y > best) best = h.point.y;
                    return float.IsNegativeInfinity(best) ? city.GroundAt(x, z) : best;
                }
                Vector3 Eye(Vector2 p) => new Vector3(p.x, Floor(p.x, p.y) + EyeHeight, p.y);
                Vector3 Look(Vector3 l) => new Vector3(l.x, Floor(l.x, l.y) + l.z, l.y);

                var cam = new GameObject("PlazaCam") { hideFlags = HideFlags.HideAndDontSave }.AddComponent<Camera>();
                cam.fieldOfView = 70f;
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 3000f;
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

                Vector2 CR(Vector2 p0, Vector2 p1, Vector2 p2, Vector2 p3, float t) =>
                    0.5f * (2f * p1 + (-p0 + p2) * t + (2f * p0 - 5f * p1 + 4f * p2 - p3) * t * t + (-p0 + 3f * p1 - 3f * p2 + p3) * t * t * t);
                Vector3 CR3(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, float t) =>
                    0.5f * (2f * p1 + (-p0 + p2) * t + (2f * p0 - 5f * p1 + 4f * p2 - p3) * t * t + (-p0 + 3f * p1 - 3f * p2 + p3) * t * t * t);

                int n = Keys.Length;
                var segFrames = new List<int>();
                int total = 0;
                for (int i = 0; i < n - 1; i++)
                {
                    int f = Mathf.Max(35, Mathf.RoundToInt(Vector2.Distance(Keys[i].pos, Keys[i + 1].pos) / Speed * Fps));
                    segFrames.Add(f);
                    total += f;
                }
                float eyeY = float.NaN;
                int done = 0;
                for (int i = 0; i < n - 1; i++)
                {
                    int i0 = Mathf.Max(0, i - 1), i2 = i + 1, i3 = Mathf.Min(n - 1, i + 2);
                    for (int f = 0; f < segFrames[i]; f++)
                    {
                        float u = f / (float)segFrames[i];
                        Vector2 p = CR(Keys[i0].pos, Keys[i].pos, Keys[i2].pos, Keys[i3].pos, u);
                        Vector3 l = CR3(Keys[i0].look, Keys[i].look, Keys[i2].look, Keys[i3].look, u);
                        Vector3 eye = Eye(p);
                        eyeY = float.IsNaN(eyeY) ? eye.y : Mathf.Lerp(eyeY, eye.y, 0.2f);   // las escaleras no dan sacudidas
                        eye.y = eyeY;
                        float fade = Mathf.Min(1f, Mathf.Min(done / 20f, (total - 1 - done) / 25f));
                        Shoot(eye, Look(l), fade);
                        done++;
                    }
                }
                RenderTexture.active = null;
                cam.targetTexture = null;
                Debug.Log($"[Qazrix] Recorrido de la plaza: {frame} fotogramas ({frame / Fps:0} s)");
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
