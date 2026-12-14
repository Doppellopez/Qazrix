using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas del Palacio y Torre de las Cigüeñas en la escena de Z01.</summary>
    public static class CiguenasViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.CiguenasViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                float y = city.GroundAt(58f, -176f);
                PrototypePreview.Capture("Reports/QA/v6_ciguenas_portada.png",
                    new Vector3(52f, y + 2f, -187f), new Vector3(63f, y + 11f, -159f), 2000f);
                PrototypePreview.Capture("Reports/QA/v6_ciguenas_aerea.png",
                    new Vector3(96f, y + 45f, -200f), new Vector3(63f, y + 8f, -148f), 2000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Fotogramas del vídeo en la carpeta de QAZRIX_FRAMES: llegada a la portada y arco por encima, del lado de la plaza.</summary>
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

                var door = new Vector3(70.4f, 0f, -160.6f);
                door.y = city.GroundAt(door.x, door.z - 2f);
                var outward = new Vector3(-0.473f, 0f, -0.881f);
                var target = new Vector3(66f, door.y + 10f, -156f);
                int n = 0;
                void Shot(Vector3 from, Vector3 to) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, to, 2000f);

                for (int i = 0; i < 120; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / 119f);
                    // Desde lo alto, por encima de las casas de enfrente, hasta delante de la portada.
                    Shot(door + outward * Mathf.Lerp(48f, 9f, t) + Vector3.up * Mathf.Lerp(34f, 8f, t),
                        Vector3.Lerp(target, door + Vector3.up * 7f, t));
                }
                var centre = new Vector3(72f, door.y + 9f, -150f);
                float front = Mathf.Atan2(outward.z, outward.x);
                for (int i = 0; i < 240; i++)
                {
                    float a = front + Mathf.Lerp(-75f, 75f, i / 239f) * Mathf.Deg2Rad;
                    Shot(centre + new Vector3(Mathf.Cos(a) * 52f, 30f, Mathf.Sin(a) * 52f), centre);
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
