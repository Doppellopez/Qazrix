using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas del Palacio de Mayoralgo (plaza de Santa María) en la escena de Z01.</summary>
    public static class MayoralgoViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.MayoralgoViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                var door = new Vector3(85.1f, 0f, 3.5f);
                var outward = new Vector3(0.894f, 0f, -0.447f);
                door.y = city.GroundAt(door.x + outward.x * 2f, door.z + outward.z * 2f);
                PrototypePreview.Capture("Reports/QA/v6_mayoralgo_portada.png",
                    door + outward * 14f + Vector3.up * 2.5f, door + Vector3.up * 5.5f, 2000f);
                PrototypePreview.Capture("Reports/QA/v6_mayoralgo_aerea.png",
                    door + new Vector3(30f, 38f, -34f), door + new Vector3(-12f, 6f, 8f), 2000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Fotogramas del vídeo en la carpeta de QAZRIX_FRAMES: a lo largo de la fachada y arco por encima.</summary>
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

                var door = new Vector3(85.1f, 0f, 3.5f);
                var outward = new Vector3(0.894f, 0f, -0.447f);
                var along = new Vector3(0.447f, 0f, 0.894f);             // a lo largo de la fachada, de sur a norte
                door.y = city.GroundAt(door.x + outward.x * 2f, door.z + outward.z * 2f);

                int n = 0;
                void Shot(Vector3 from, Vector3 to) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, to, 2000f);

                for (int i = 0; i < 144; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / 143f);
                    float s = Mathf.Lerp(-9f, 11f, t);                   // metros desde la puerta
                    Shot(door + along * s + outward * 13f + Vector3.up * Mathf.Lerp(2.2f, 5f, t),
                        door + along * (s * 0.5f) + Vector3.up * 5f);
                }
                var centre = new Vector3(68f, door.y + 7f, 13f);
                float front = Mathf.Atan2(outward.z, outward.x);
                for (int i = 0; i < 240; i++)
                {
                    float a = front + Mathf.Lerp(-80f, 80f, i / 239f) * Mathf.Deg2Rad;
                    Shot(centre + new Vector3(Mathf.Cos(a) * 46f, 36f, Mathf.Sin(a) * 46f), centre);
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
