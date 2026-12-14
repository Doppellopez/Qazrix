using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas del Monasterio de Santa María de Jesús (Jerónimas, calle del Olmo) en la escena de Z01.</summary>
    public static class JeronimasViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.JeronimasViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                var door = new Vector3(-50.7f, 0f, -217.2f);
                var outward = new Vector3(0.972f, 0f, -0.236f);
                var along = new Vector3(0.236f, 0f, 0.972f);             // por la calle, hacia el norte
                door.y = city.GroundAt(door.x + outward.x * 2f, door.z + outward.z * 2f);
                PrototypePreview.Capture("Reports/QA/v6_jeronimas_portada.png",
                    door + outward * 5.5f - along * 5f + Vector3.up * 2f, door + along * 1f + Vector3.up * 3.2f, 2000f);
                PrototypePreview.Capture("Reports/QA/v6_jeronimas_aerea.png",
                    door + new Vector3(32f, 34f, -28f), door + new Vector3(-8f, 6f, 6f), 2000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Fotogramas en QAZRIX_FRAMES: paseo por la calle del Olmo ante la portada y arco por encima.</summary>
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
                var door = new Vector3(-50.7f, 0f, -217.2f);
                var outward = new Vector3(0.972f, 0f, -0.236f);
                var along = new Vector3(0.236f, 0f, 0.972f);
                door.y = city.GroundAt(door.x + outward.x * 2f, door.z + outward.z * 2f);

                int n = 0;
                void Shot(Vector3 from, Vector3 to) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, to, 2000f);

                for (int i = 0; i < 168; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / 167f);
                    float s = Mathf.Lerp(-12f, 6f, t);                   // metros desde la puerta, por la calle
                    Vector3 eye = door + along * s + outward * 4.2f;
                    eye.y = city.GroundAt(eye.x, eye.z) + 1.8f;
                    Shot(eye, door + along * (s * 0.35f + 1f) + Vector3.up * 3.2f);
                }
                var centre = new Vector3(-58f, door.y + 7f, -214f);
                float front = Mathf.Atan2(outward.z, outward.x);
                for (int i = 0; i < 216; i++)
                {
                    float a = front + Mathf.Lerp(-80f, 80f, i / 215f) * Mathf.Deg2Rad;
                    Shot(centre + new Vector3(Mathf.Cos(a) * 42f, 34f, Mathf.Sin(a) * 42f), centre);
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
