using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas de la Torre de los Espaderos en la escena de Z01.</summary>
    public static class EspaderosViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.EspaderosViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                // Centro de la torre (V6 139.4, 182.6) y esquina del matacán, que mira al norte-noroeste.
                var centre = new Vector3(145.4f, 0f, 80.6f);
                centre.y = city.GroundAt(centre.x - 9f, centre.z + 9f);
                PrototypePreview.Capture("Reports/QA/v6_espaderos_esquina.png",
                    centre + new Vector3(-24f, 14f, 8f), centre + Vector3.up * 9f, 2000f);
                PrototypePreview.Capture("Reports/QA/v6_espaderos_aerea.png",
                    centre + new Vector3(-30f, 36f, 30f), centre + Vector3.up * 7f, 2000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Fotogramas del vídeo en la carpeta de QAZRIX_FRAMES: una vuelta completa alrededor de la torre.</summary>
        public static void VideoBatch()
        {
            int code = 0;
            try
            {
                string frames = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                var centre = new Vector3(145.4f, 0f, 80.6f);
                centre.y = city.GroundAt(centre.x - 9f, centre.z + 9f);
                const int count = 336;
                for (int i = 0; i < count; i++)
                {
                    // Empieza frente al matacán (oeste-noroeste) y da la vuelta entera, bajando y subiendo un poco.
                    float a = (160f + 360f * i / count) * Mathf.Deg2Rad;
                    float height = 21f + 5f * Mathf.Cos(Mathf.PI * 2f * i / count);
                    PrototypePreview.Capture($"{frames}/f{i:0000}.png",
                        centre + new Vector3(Mathf.Cos(a) * 30f, height, Mathf.Sin(a) * 30f), centre + Vector3.up * 9f, 2000f);
                }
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
