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
    /// Vídeo por todo San Jorge: vuelta aérea a la plaza y la iglesia, bajada a la plaza, paseo a pie hasta lo alto de las
    /// escaleras y la portada, subida en grúa por la fachada y vuelta alta alrededor de la iglesia (laterales y trasera).
    /// Los fotogramas van a la carpeta de QAZRIX_FRAMES.
    /// </summary>
    public static class SanJorgeTour
    {
        private const int Width = 1280, Height = 720;
        private const float Fps = 25f, Speed = 2.6f, EyeHeight = 1.7f;
        private static readonly Vector2 PlazaCentre = new Vector2(114f, -66f), Church = new Vector2(103f, -89f);

        // Paseo: (x, z) y punto al que se mira (x, z, altura sobre el suelo).
        private static readonly (Vector2 pos, Vector3 look)[] Walk =
        {
            (new Vector2(118f, -47f), new Vector3(116f, -62f, 2f)),
            (new Vector2(116f, -56f), new Vector3(106f, -70f, 5f)),
            (new Vector2(110f, -62f), new Vector3(104f, -88f, 12f)),
            (new Vector2(104f, -68f), new Vector3(103f, -89f, 14f)),
            (new Vector2(104f, -76f), new Vector3(103f, -89f, 16f)),
            (new Vector2(104f, -83f), new Vector3(103f, -89f, 14f)),
            (new Vector2(103.5f, -85.5f), new Vector3(103f, -89f, 8f)),
        };

        /// <summary>-executeMethod Qazrix.EditorTools.SanJorgeTour.VideoBatch (sin -nographics)</summary>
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

                float Floor(float x, float z)
                {
                    float best = float.NegativeInfinity;
                    foreach (RaycastHit h in Physics.RaycastAll(new Vector3(x, 80f, z), Vector3.down, 200f))
                        if (h.normal.y > 0.7f && h.point.y > best) best = h.point.y;
                    return float.IsNegativeInfinity(best) ? city.GroundAt(x, z) : best;
                }
                Vector3 At(Vector2 p, float above) => new Vector3(p.x, Floor(p.x, p.y) + above, p.y);

                var cam = new GameObject("TourCam") { hideFlags = HideFlags.HideAndDontSave }.AddComponent<Camera>();
                cam.fieldOfView = 65f;
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 4000f;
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
                float Fade(int f, int total) => Mathf.Min(1f, Mathf.Min(f / 20f, (total - 1 - f) / 25f));

                // Duración total (para el fundido de entrada y salida)
                int orbit1 = 260, crane = 110, orbit2 = 300;
                int walkFrames = 0;
                var seg = new List<int>();
                for (int i = 0; i < Walk.Length - 1; i++)
                {
                    int f = Mathf.Max(35, Mathf.RoundToInt(Vector2.Distance(Walk[i].pos, Walk[i + 1].pos) / Speed * Fps));
                    seg.Add(f);
                    walkFrames += f;
                }
                int total = orbit1 + walkFrames + crane + orbit2, done = 0;

                // 1) Vuelta aérea a la plaza y la iglesia, bajando.
                Vector3 mid = At((PlazaCentre + Church) / 2f, 8f);
                Vector3 orbitEnd = Vector3.zero;
                for (int i = 0; i < orbit1; i++)
                {
                    float u = i / (orbit1 - 1f), t = Mathf.SmoothStep(0f, 1f, u);
                    float a = Mathf.Lerp(-40f, 250f, u) * Mathf.Deg2Rad;
                    float r = Mathf.Lerp(95f, 58f, t);
                    var eye = mid + new Vector3(Mathf.Cos(a) * r, Mathf.Lerp(75f, 38f, t), Mathf.Sin(a) * r);
                    orbitEnd = eye;
                    Shoot(eye, mid, Fade(done++, total));
                }

                // 2) Paseo a pie por la plaza, las escaleras y hasta la portada (entra volando desde el final de la vuelta).
                Vector2 CR(Vector2 p0, Vector2 p1, Vector2 p2, Vector2 p3, float t) =>
                    0.5f * (2f * p1 + (-p0 + p2) * t + (2f * p0 - 5f * p1 + 4f * p2 - p3) * t * t + (-p0 + 3f * p1 - 3f * p2 + p3) * t * t * t);
                Vector3 CR3(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, float t) =>
                    0.5f * (2f * p1 + (-p0 + p2) * t + (2f * p0 - 5f * p1 + 4f * p2 - p3) * t * t + (-p0 + 3f * p1 - 3f * p2 + p3) * t * t * t);
                float eyeY = float.NaN;
                int n = Walk.Length;
                for (int i = 0; i < n - 1; i++)
                {
                    int i0 = Mathf.Max(0, i - 1), i2 = i + 1, i3 = Mathf.Min(n - 1, i + 2);
                    for (int f = 0; f < seg[i]; f++)
                    {
                        float u = f / (float)seg[i];
                        Vector2 p = CR(Walk[i0].pos, Walk[i].pos, Walk[i2].pos, Walk[i3].pos, u);
                        Vector3 l = CR3(Walk[i0].look, Walk[i].look, Walk[i2].look, Walk[i3].look, u);
                        Vector3 eye = At(p, EyeHeight);
                        if (i == 0 && f < 40) eye = Vector3.Lerp(orbitEnd, eye, Mathf.SmoothStep(0f, 1f, f / 40f));   // baja de la vuelta al suelo
                        else eyeY = float.IsNaN(eyeY) ? eye.y : Mathf.Lerp(eyeY, eye.y, 0.2f);
                        if (!float.IsNaN(eyeY) && !(i == 0 && f < 40)) eye.y = eyeY;
                        Shoot(eye, At(new Vector2(l.x, l.y), l.z), Fade(done++, total));
                    }
                }

                // 3) Grúa: sube por la fachada hasta lo alto de las torres, mirando la portada.
                Vector3 craneStart = cam.transform.position;
                Vector3 craneEnd = At(new Vector2(103f, -62f), 38f);
                for (int i = 0; i < crane; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / (crane - 1f));
                    Vector3 eye = Vector3.Lerp(craneStart, craneEnd, t);
                    Shoot(eye, At(Church, Mathf.Lerp(12f, 17f, t)), Fade(done++, total));
                }

                // 4) Vuelta alta alrededor de la iglesia (costado este, trasera, costado oeste) y de nuevo a la fachada.
                Vector3 look = At(Church, 14f);
                float a0 = Mathf.Atan2(craneEnd.z - Church.y, craneEnd.x - Church.x) * Mathf.Rad2Deg;
                for (int i = 0; i < orbit2; i++)
                {
                    float u = i / (orbit2 - 1f), t = Mathf.SmoothStep(0f, 1f, u);
                    float a = (a0 - Mathf.Lerp(0f, 330f, t)) * Mathf.Deg2Rad;
                    float r = Mathf.Lerp(42f, 58f, Mathf.Sin(t * Mathf.PI));
                    var eye = look + new Vector3(Mathf.Cos(a) * r, Mathf.Lerp(24f, 38f, Mathf.Sin(t * Mathf.PI)), Mathf.Sin(a) * r);
                    Shoot(eye, look, Fade(done++, total));
                }

                RenderTexture.active = null;
                cam.targetTexture = null;
                Debug.Log($"[Qazrix] Vídeo de San Jorge: {frame} fotogramas ({frame / Fps:0} s)");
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
