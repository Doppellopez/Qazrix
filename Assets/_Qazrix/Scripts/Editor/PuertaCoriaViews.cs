using System;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas y vídeo de la Puerta de Coria (Arco del Socorro) en la escena de Z01.</summary>
    public static class PuertaCoriaViews
    {
        private static readonly Vector3 Along = new Vector3(0.854f, 0f, -0.519f);    // a lo largo del muro
        private static readonly Vector3 Out = new Vector3(0.519f, 0f, 0.854f);       // hacia fuera del recinto

        private static Vector3 Open()
        {
            EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
            var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
            city.Build();
            Physics.SyncTransforms();
            var gate = new Vector3(144.5f, 0f, 88.3f);
            gate.y = city.GroundAt(gate.x + Out.x * 3f, gate.z + Out.z * 3f);
            return gate;
        }

        /// <summary>-executeMethod Qazrix.EditorTools.PuertaCoriaViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                Vector3 gate = Open();
                // El paso: rayos de fuera adentro por el vano, a la altura de la rodilla, el pecho y la cabeza.
                foreach (float v in new[] { -1.4f, -0.8f, 0f })
                    foreach (float h in new[] { 0.6f, 1.2f, 1.8f })
                    {
                        Vector3 from = gate + Along * v + Out * 5f + Vector3.up * h;
                        bool hit = Physics.Raycast(from, -Out, out RaycastHit r, 9f, ~0, QueryTriggerInteraction.Ignore);
                        Debug.Log($"[Qazrix] DIAG paso v={v} h={h}: {(hit ? r.collider.name + " a " + r.distance.ToString("0.0") + " m" : "libre")}");
                    }
                PrototypePreview.Capture("Reports/QA/v6_coria_fuera.png",
                    gate + Out * 11f + Along * -1f + Vector3.up * 3f, gate + Vector3.up * 3.6f, 2000f);
                PrototypePreview.Capture("Reports/QA/v6_coria_dentro.png",
                    gate - Out * 9f + Along * -1.2f + Vector3.up * 2.5f, gate + Vector3.up * 3.4f, 2000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Fotogramas en QAZRIX_FRAMES: llegada desde fuera, cruce del arco, mirada atrás y subida por fuera.</summary>
        public static void VideoBatch()
        {
            int code = 0;
            try
            {
                string frames = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
                Vector3 gate = Open();
                int n = 0;
                void Shot(Vector3 from, Vector3 to) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, to, 2000f);
                Vector3 At(float v, float u, float h) => gate + Along * v + Out * u + Vector3.up * h;
                float Ease(int i, int count) => Mathf.SmoothStep(0f, 1f, i / (count - 1f));

                for (int i = 0; i < 96; i++)                                     // llegada
                {
                    float u = Mathf.Lerp(19f, 6f, Ease(i, 96));
                    Shot(At(-0.7f, u, 2f), At(0f, 0f, 3.4f));
                }
                for (int i = 0; i < 120; i++)                                    // cruce
                {
                    float t = Ease(i, 120);
                    float u = Mathf.Lerp(6f, -8f, t);
                    Shot(At(-0.8f, u, 2f), At(Mathf.Lerp(0f, -0.8f, t), u - 8f, Mathf.Lerp(3.2f, 2.2f, t)));
                }
                for (int i = 0; i < 72; i++)                                     // media vuelta hacia el arco
                {
                    float a = Mathf.PI * Ease(i, 72);
                    Vector3 dir = -Out * Mathf.Cos(a) + Along * Mathf.Sin(a) * -1f;
                    Vector3 eye = At(-0.8f, -8f, 2f);
                    Shot(eye, eye + dir * 8f + Vector3.up * Mathf.Lerp(0.2f, 1.2f, Ease(i, 72)));
                }
                for (int i = 0; i < 96; i++)                                     // subida por fuera
                {
                    float t = Ease(i, 96);
                    Shot(At(Mathf.Lerp(-1f, -4f, t), Mathf.Lerp(12f, 24f, t), Mathf.Lerp(3f, 19f, t)), At(1f, 0f, Mathf.Lerp(3.5f, 6f, t)));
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
