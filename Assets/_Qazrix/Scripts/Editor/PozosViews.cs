using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas del Baluarte de los Pozos (torre y lienzo del este) en la escena de Z01.</summary>
    public static class PozosViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.PozosViews.VideoBatch (sin -nographics). Fotogramas en QAZRIX_FRAMES:
        /// 5 s pasando por delante del roquedo y 10 s en arco aéreo por fuera de la muralla, a 24 fotogramas por segundo.</summary>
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
                float y = city.GroundAt(215f, -228f);
                const int pass = 120, orbit = 240;
                for (int i = 0; i < pass; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / (pass - 1f));
                    PrototypePreview.Capture($"{dir}/f{i:0000}.png",
                        Vector3.Lerp(new Vector3(226f, y + 7f, -274f), new Vector3(238f, y + 3f, -224f), t),
                        new Vector3(196f, y + 7f, -237f), 2000f);
                }
                var centre = new Vector3(196f, y + 5f, -236f);
                for (int i = 0; i < orbit; i++)
                {
                    float a = Mathf.Lerp(30f, 165f, Mathf.SmoothStep(0f, 1f, i / (orbit - 1f))) * Mathf.Deg2Rad;   // solo por fuera
                    var eye = new Vector3(centre.x + 55f * Mathf.Sin(a), y + 32f, centre.z + 55f * Mathf.Cos(a));
                    PrototypePreview.Capture($"{dir}/f{pass + i:0000}.png", eye, centre, 2000f);
                }
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.PozosViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                // La torre esta en (195, -126) de la V6, o sea (201, -228) en Unity.
                float y = city.GroundAt(215f, -228f);
                var tower = new Vector3(198f, y + 9f, -230f);
                PrototypePreview.Capture("Reports/QA/v6_pozos_este.png", new Vector3(236f, y + 1f, -238f), new Vector3(197f, y + 7f, -236f), 2000f);
                PrototypePreview.Capture("Reports/QA/v6_pozos_sur.png", new Vector3(228f, y + 8f, -266f), new Vector3(194f, y + 6f, -238f), 2000f);
                PrototypePreview.Capture("Reports/QA/v6_pozos_aerea.png", new Vector3(245f, y + 45f, -270f), new Vector3(195f, y + 4f, -234f), 2000f);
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
