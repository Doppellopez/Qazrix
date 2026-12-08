using System;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas y fotogramas de una vuelta alrededor de la Concatedral de Santa María en Z01.</summary>
    public static class SantaMariaViews
    {
        /// <summary>
        /// -executeMethod Qazrix.EditorTools.SantaMariaViews.CaptureBatch (sin -nographics). Con la variable de entorno
        /// QAZRIX_ORBITA (carpeta) graba además una vuelta (360 fotogramas, o los de QAZRIX_FOTOGRAMAS) girando alrededor de la iglesia.
        /// </summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                Transform church = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsSortMode.None)
                    .First(t => t.parent == null && t.name == SantaMariaBuilder.RootName);
                Renderer[] renderers = church.GetComponentsInChildren<Renderer>();
                Bounds b = renderers[0].bounds;
                foreach (Renderer r in renderers) b.Encapsulate(r.bounds);
                Debug.Log($"[Qazrix] Santa María ocupa {b.min} - {b.max}");
                Vector3 focus = new Vector3(b.center.x, b.min.y + 10f, b.center.z);
                float radius = Mathf.Max(b.extents.x, b.extents.z) + 28f;

                string orbit = Environment.GetEnvironmentVariable("QAZRIX_ORBITA");
                if (string.IsNullOrEmpty(orbit))
                {
                    for (int i = 0; i < 4; i++)
                        PrototypePreview.Capture($"Reports/QA/santa_maria_{i * 90}.png", Eye(focus, b.min.y, radius, i * 90f), focus, 4000f);
                    PrototypePreview.Capture("Reports/QA/santa_maria_planta.png", focus + new Vector3(0f, 130f, -1f), focus, 4000f);
                }
                else
                {
                    int frames = int.TryParse(Environment.GetEnvironmentVariable("QAZRIX_FOTOGRAMAS"), out int n) ? n : 360;
                    for (int i = 0; i < frames; i++)
                        PrototypePreview.Capture($"{orbit}/f{i + 1:0000}.png", Eye(focus, b.min.y, radius, i * 360f / frames), focus, 4000f);
                }
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        private static Vector3 Eye(Vector3 focus, float ground, float radius, float degrees)
        {
            Vector3 dir = Quaternion.Euler(0f, degrees, 0f) * Vector3.back; // empieza al sur
            Vector3 eye = focus + dir * radius;
            eye.y = ground + 24f;
            return eye;
        }
    }
}
