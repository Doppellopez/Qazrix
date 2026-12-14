using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas y vídeo de la Casa de los Ovando-Saavedra (plaza de San Juan) en la escena de Z01.</summary>
    public static class OvandoViews
    {
        static readonly Vector3 Outward = new Vector3(-0.625f, 0f, 0.781f);
        static readonly Vector3 Along = new Vector3(-0.781f, 0f, -0.625f);       // por la fachada, hacia el suroeste
        static CityBlocks city;

        static Vector3 Door()
        {
            EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
            city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
            city.Build();
            Physics.SyncTransforms();
            // La fachada mira al noroeste y queda en sombra: relleno solo para las capturas (la escena no se guarda).
            var fill = new GameObject("Relleno").AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.intensity = 0.8f;
            fill.transform.rotation = Quaternion.LookRotation(-Outward + Vector3.down * 0.45f);
            var p = new Vector3(-89.06f, 0f, -78.75f);
            p.y = city.GroundAt(p.x + Outward.x * 3f, p.z + Outward.z * 3f);
            return p;
        }

        /// <summary>-executeMethod Qazrix.EditorTools.OvandoViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch() => Run(() =>
        {
            var p = Door();
            PrototypePreview.Capture("Reports/QA/v6_ovando_fachada.png",
                p + Outward * 19f + Along * 3f + Vector3.up * 3f, p - Along * 2f + Vector3.up * 4f, 2000f);
            PrototypePreview.Capture("Reports/QA/v6_ovando_aerea.png",
                p + Outward * 34f + Along * 24f + Vector3.up * 32f, p - Outward * 6f + Vector3.up * 5f, 2000f);
        });

        /// <summary>Fotogramas en QAZRIX_FRAMES: paseo ante la fachada y arco por encima.</summary>
        public static void VideoBatch() => Run(() =>
        {
            string frames = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
            var door = Door();
            int n = 0;
            void Shot(Vector3 from, Vector3 to) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, to, 2000f);

            for (int i = 0; i < 168; i++)
            {
                float t = Mathf.SmoothStep(0f, 1f, i / 167f);
                float s = Mathf.Lerp(10f, -12f, t);                  // metros desde la puerta, por la plaza
                Vector3 eye = door + Along * s + Outward * 12f;
                eye.y = city.GroundAt(eye.x, eye.z) + 1.8f;
                Shot(eye, door + Along * (s * 0.6f) + Vector3.up * 4f);
            }
            var centre = door - Along * 2f - Outward * 6f + Vector3.up * 5f;
            for (int i = 0; i < 216; i++)
            {
                float degrees = Mathf.Lerp(-75f, 75f, i / 215f);
                Shot(centre + Quaternion.Euler(0f, degrees, 0f) * Outward * 46f + Vector3.up * 28f, centre);
            }
        });

        static void Run(Action work)
        {
            int code = 0;
            try
            {
                work();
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
