using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas y vídeo de la Torre del Aljibe (o Coraja), en el Baluarte de los Pozos.</summary>
    public static class AljibesViews
    {
        static readonly Vector3 Outward = new Vector3(0.864f, 0f, -0.504f);

        static Vector3 Base()
        {
            EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
            var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
            city.Build();
            Physics.SyncTransforms();
            var p = new Vector3(194.6f, 0f, -245.6f);
            p.y = city.GroundAt(p.x + Outward.x * 4f, p.z + Outward.z * 4f);
            return p;
        }

        static Vector3 Turned(float degrees) => Quaternion.Euler(0f, degrees, 0f) * Outward;

        /// <summary>-executeMethod Qazrix.EditorTools.AljibesViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch() => Run(() =>
        {
            var p = Base();
            PrototypePreview.Capture("Reports/QA/v6_aljibes_frente.png",
                p + Turned(-20f) * 34f + Vector3.up * 8f, p + Vector3.up * 7f, 2000f);
            PrototypePreview.Capture("Reports/QA/v6_aljibes_aerea.png",
                p + Turned(25f) * 36f + Vector3.up * 30f, p + Vector3.up * 5f, 2000f);
        });

        /// <summary>Fotogramas en QAZRIX_FRAMES: acercamiento desde fuera y vuelta alrededor del baluarte.</summary>
        public static void VideoBatch() => Run(() =>
        {
            string frames = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
            var p = Base();
            var look = p + Vector3.up * 7f;
            int n = 0;
            void Shot(Vector3 from) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, look, 2000f);

            for (int i = 0; i < 144; i++)
            {
                float t = Mathf.SmoothStep(0f, 1f, i / 143f);
                Shot(p + Turned(-20f) * Mathf.Lerp(62f, 30f, t) + Vector3.up * Mathf.Lerp(6f, 10f, t));
            }
            for (int i = 0; i < 240; i++)
            {
                float t = Mathf.SmoothStep(0f, 1f, i / 239f);
                float degrees = t < 0.5f ? Mathf.Lerp(-20f, -85f, t * 2f) : Mathf.Lerp(-85f, 80f, (t - 0.5f) * 2f);
                Shot(p + Turned(degrees) * 32f + Vector3.up * Mathf.Lerp(10f, 26f, t));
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
