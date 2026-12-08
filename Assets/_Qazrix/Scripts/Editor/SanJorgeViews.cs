using System;
using System.Linq;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas de la iglesia y la plaza de San Jorge en Z01, desde los cuatro puntos cardinales y a pie de plaza.</summary>
    public static class SanJorgeViews
    {
        private static readonly (string Name, Vector3 Dir)[] Sides =
        {
            ("norte", new Vector3(0f, 0f, 1f)), ("este", new Vector3(1f, 0f, 0f)),
            ("sur", new Vector3(0f, 0f, -1f)), ("oeste", new Vector3(-1f, 0f, 0f))
        };

        /// <summary>-executeMethod Qazrix.EditorTools.SanJorgeViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                Transform church = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsSortMode.None)
                    .First(t => t.parent == null && t.name == SanJorgeBuilder.RootName);
                // Entre la fachada y la plaza: 14 m delante de la fachada (el modelo mira a -Z) y 7 m sobre la terraza.
                Vector3 focus = church.TransformPoint(new Vector3(0f, 7f, -14f));
                foreach ((string name, Vector3 dir) in Sides)
                    PrototypePreview.Capture($"Reports/QA/san_jorge_{name}.png", focus + dir * 48f + Vector3.up * 26f, focus, 4000f);

                // A pie de plaza, mirando a la fachada, y desde la terraza hacia la plaza.
                Vector3 front = church.TransformPoint(new Vector3(0f, 0f, -34f));
                PrototypePreview.Capture("Reports/QA/san_jorge_fachada.png", front + Vector3.up * 1.7f, church.TransformPoint(new Vector3(0f, 9f, 0f)), 4000f);
                PrototypePreview.Capture("Reports/QA/san_jorge_desde_terraza.png", church.TransformPoint(new Vector3(0f, 1.7f, -6f)),
                    church.TransformPoint(new Vector3(0f, -3f, -40f)), 4000f);
                // Escalinata de frente y de lado, planta y estatuilla.
                PrototypePreview.Capture("Reports/QA/san_jorge_escalinata.png", church.TransformPoint(new Vector3(0f, 1.5f, -24f)),
                    church.TransformPoint(new Vector3(0f, -3.5f, -9f)), 4000f);
                PrototypePreview.Capture("Reports/QA/san_jorge_escalinata_lado.png", church.TransformPoint(new Vector3(-13f, 0f, -22f)),
                    church.TransformPoint(new Vector3(3f, -4f, -10f)), 4000f);
                PrototypePreview.Capture("Reports/QA/san_jorge_planta.png", church.TransformPoint(new Vector3(0f, 90f, -15f)),
                    church.TransformPoint(new Vector3(0f, 0f, -14f)), 4000f);
                // Vista aérea en oblicuo desde delante: toda la plaza, de los bancos a la iglesia.
                PrototypePreview.Capture("Reports/QA/san_jorge_aerea.png", church.TransformPoint(new Vector3(-34f, 52f, -72f)),
                    church.TransformPoint(new Vector3(0f, 0f, -8f)), 4000f);
                PrototypePreview.Capture("Reports/QA/san_jorge_estatuilla.png",church.TransformPoint(new Vector3(1.1f, -4.4f, -15.6f)),
                    church.TransformPoint(new Vector3(1.1f, -4.6f, -12f)), 4000f);
                // Las escaleras del borde derecho, desde la plaza.
                PrototypePreview.Capture("Reports/QA/san_jorge_cuesta.png", church.TransformPoint(new Vector3(3f, -4.5f, -33f)),
                    church.TransformPoint(new Vector3(9f, -3.5f, -10f)), 4000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.SanJorgeViews.RiberaBatch (sin -nographics): el cauce y el agua de la Ribera del Marco.</summary>
        public static void RiberaBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                Mesh mesh = AssetDatabase.LoadAssetAtPath<Mesh>(Z01RiberaBuilder.MeshPath);
                Vector3[] v = mesh.vertices;
                Vector3 Centre(int metre) => (v[metre * 2] + v[metre * 2 + 1]) * 0.5f;
                int middle = v.Length / 4;
                PrototypePreview.Capture("Reports/QA/ribera_cerca.png", Centre(middle - 25) + Vector3.up * 7f, Centre(middle + 12), 3000f);
                PrototypePreview.Capture("Reports/QA/ribera_aerea.png", new Vector3(40f, 190f, -330f), new Vector3(330f, -30f, 20f), 4000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Recorrido del vídeo, en el sistema de la iglesia: desde dónde se mira y adónde.</summary>
        private static readonly (Vector3 Eye, Vector3 Target)[] Tour =
        {
            (new Vector3(0f, 2f, -52f), new Vector3(0f, 8f, 0f)),
            (new Vector3(0f, -1f, -34f), new Vector3(0f, 4f, -4f)),
            (new Vector3(-2f, -2f, -20f), new Vector3(0f, -2.5f, -9f)),
            (new Vector3(-13f, 3f, -24f), new Vector3(0f, 4f, -4f)),
            (new Vector3(-24f, 17f, -40f), new Vector3(0f, 9f, 0f)),
            (new Vector3(-6f, 23f, -52f), new Vector3(0f, 9f, 0f)),
        };

        /// <summary>
        /// -executeMethod Qazrix.EditorTools.SanJorgeViews.VideoFramesBatch (sin -nographics): fotogramas de un recorrido de
        /// 12 s a 25 por segundo en la carpeta de la variable QAZRIX_FRAMES; el vídeo se monta fuera, con ffmpeg.
        /// </summary>
        public static void VideoFramesBatch()
        {
            const int width = 1280, height = 720, frames = 300;
            int code = 0;
            try
            {
                string folder = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
                if (string.IsNullOrEmpty(folder)) throw new InvalidOperationException("Falta la variable QAZRIX_FRAMES.");
                System.IO.Directory.CreateDirectory(folder);
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                Transform church = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsSortMode.None)
                    .First(t => t.parent == null && t.name == SanJorgeBuilder.RootName);

                var cam = new GameObject("VideoCam") { hideFlags = HideFlags.HideAndDontSave }.AddComponent<Camera>();
                cam.fieldOfView = 55f;
                cam.farClipPlane = 4000f;
                var rt = new RenderTexture(width, height, 24) { antiAliasing = 4 };
                var tex = new Texture2D(width, height, TextureFormat.RGB24, false);
                cam.targetTexture = rt;
                for (int f = 0; f < frames; f++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, f / (frames - 1f)) * 0.5f + f / (frames - 1f) * 0.5f;
                    float s = t * (Tour.Length - 1);
                    int i = Mathf.Min((int)s, Tour.Length - 2);
                    cam.transform.position = church.TransformPoint(Spline(i, s - i, k => Tour[k].Eye));
                    cam.transform.LookAt(church.TransformPoint(Spline(i, s - i, k => Tour[k].Target)));
                    cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                    System.IO.File.WriteAllBytes($"{folder}/f{f:000}.png", tex.EncodeToPNG());
                }
                RenderTexture.active = null;
                cam.targetTexture = null;
                Debug.Log($"[Qazrix] San Jorge: {frames} fotogramas en {folder}");
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Catmull-Rom entre los puntos i e i+1 del recorrido.</summary>
        private static Vector3 Spline(int i, float u, Func<int, Vector3> point)
        {
            Vector3 p0 = point(Mathf.Max(i - 1, 0)), p1 = point(i), p2 = point(i + 1), p3 = point(Mathf.Min(i + 2, Tour.Length - 1));
            return 0.5f * (2f * p1 + (p2 - p0) * u + (2f * p0 - 5f * p1 + 4f * p2 - p3) * (u * u)
                           + (3f * p1 - p0 - 3f * p2 + p3) * (u * u * u));
        }
    }
}
