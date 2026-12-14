using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas de la iglesia de San Mateo en la escena de Z01.</summary>
    public static class SanMateoViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.SanMateoViews.VideoBatch (sin -nographics). Fotogramas en QAZRIX_FRAMES:
        /// 4 s de portada a pie de calle y 10 s de vuelta aérea completa, a 24 fotogramas por segundo.</summary>
        public static void VideoBatch()
        {
            int code = 0;
            try
            {
                string dir = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
                if (string.IsNullOrEmpty(dir)) throw new InvalidOperationException("Falta la variable QAZRIX_FRAMES");
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                float y = city.GroundAt(36f, -172f);
                const int street = 96, orbit = 240;
                for (int i = 0; i < street; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / (street - 1f));
                    PrototypePreview.Capture($"{dir}/f{i:0000}.png",
                        Vector3.Lerp(new Vector3(34f, y + 1.7f, -176f), new Vector3(36.5f, y + 1.7f, -171f), t),
                        Vector3.Lerp(new Vector3(41.2f, y + 5f, -158.8f), new Vector3(41.2f, y + 15f, -158.8f), t), 2000f);
                }
                var centre = new Vector3(45f, y + 9f, -142f);
                for (int i = 0; i < orbit; i++)
                {
                    float a = (208f + 360f * i / orbit) * Mathf.Deg2Rad;                // 208: frente a la portada
                    var eye = new Vector3(centre.x + 58f * Mathf.Sin(a), y + 40f, centre.z + 58f * Mathf.Cos(a));
                    PrototypePreview.Capture($"{dir}/f{street + i:0000}.png", eye, centre, 2000f);
                }
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.SanMateoViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                float y = city.GroundAt(36f, -172f);
                PrototypePreview.Capture("Reports/QA/v6_san_mateo_portada.png",
                    new Vector3(34.4f, y + 2f, -175.3f), new Vector3(41.2f, y + 11f, -158.8f), 2000f);
                PrototypePreview.Capture("Reports/QA/v6_san_mateo_aerea.png",
                    new Vector3(78f, y + 42f, -200f), new Vector3(45f, y + 8f, -142f), 2000f);
                PrototypePreview.Capture("Reports/QA/v6_san_mateo_oeste.png",
                    new Vector3(-8f, y + 40f, -126f), new Vector3(46f, y + 8f, -141f), 2000f);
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
