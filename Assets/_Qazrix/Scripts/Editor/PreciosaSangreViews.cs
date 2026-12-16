using System;
using System.Linq;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas de la iglesia de la Preciosa Sangre (San Francisco Javier, plaza de San Jorge) en la escena de Z01.</summary>
    public static class PreciosaSangreViews
    {
        /// <summary>
        /// -executeMethod Qazrix.EditorTools.PreciosaSangreViews.CostadosBatch (sin -nographics): la Plaza de San Jorge entera
        /// desde sus cuatro costados, en alto para que los edificios de alrededor no la tapen.
        /// </summary>
        public static void CostadosBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                Physics.SyncTransforms();
                // A ras de suelo: desde el centro se avanza hacia cada costado hasta topar con algo y se mira de vuelta.
                float Suelo(float x, float z) =>
                    Physics.Raycast(new Vector3(x, 80f, z), Vector3.down, out RaycastHit hit, 200f) ? hit.point.y : city.GroundAt(x, z);
                var medio = new Vector2(112f, -60f);
                var centro = new Vector3(medio.x, Suelo(medio.x, medio.y) + 2.5f, medio.y);
                foreach (var (name, dir) in new[] { ("norte", Vector3.forward), ("sur", Vector3.back),
                                                     ("este", Vector3.right), ("oeste", Vector3.left) })
                {
                    float lejos = Physics.Raycast(centro, dir, out RaycastHit tope, 45f) ? tope.distance - 1f : 45f;
                    Vector3 ojo = centro + dir * lejos;
                    ojo.y = Suelo(ojo.x, ojo.z) + 3f;
                    Debug.Log($"[Qazrix] Costado {name}: a {lejos:0.0} m del centro, ojo {ojo}");
                    PrototypePreview.Capture($"Reports/QA/plaza_costado_{name}_suelo.png", ojo, centro + Vector3.up * 2f, 4000f);
                }
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.PreciosaSangreViews.CenitalBatch (sin -nographics): plaza e iglesia desde arriba, norte arriba.</summary>
        public static void CenitalBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                Physics.SyncTransforms();
                var centro = new Vector3(110f, city.GroundAt(110f, -84f), -84f);
                // El ojo, un pelo al sur de la vertical: así el norte queda arriba.
                PrototypePreview.Capture("Reports/QA/plaza_san_jorge_cenital.png", centro + new Vector3(0f, 118f, -0.1f), centro, 4000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.PreciosaSangreViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                Physics.SyncTransforms();
                const float cx = 103f, cz = -89f;                       // centro de la iglesia; la fachada mira al norte (+z)
                float g = city.GroundAt(cx, cz);
                Vector3 Eye(float dx, float dz, float up) => new Vector3(cx + dx, city.GroundAt(cx + dx, cz + dz) + up, cz + dz);
                void Shot(string name, Vector3 eye, Vector3 target) =>
                    PrototypePreview.Capture($"Reports/QA/preciosa_sangre_{name}.png", eye, target, 4000f);
                var facade = new Vector3(cx, g + 11f, cz);
                Shot("fachada", Eye(0f, 48f, 2f), facade);
                Shot("portada", Eye(0f, 26f, 3f), new Vector3(cx, g + 7f, cz));
                Shot("tres_cuartos", Eye(-36f, 42f, 20f), facade);
                Shot("torres", Eye(18f, 34f, 4f), new Vector3(cx, g + 22f, cz));
                Shot("lado_este", Eye(60f, 0f, 22f), facade);
                Shot("trasera", Eye(0f, -62f, 40f), facade);
                Shot("aerea", Eye(-40f, 55f, 70f), new Vector3(cx, g + 6f, cz + 6f));
                // Los cuatro costados de la plaza, mirando hacia el centro (a 2,5 m del suelo). Centro de la plaza: Unity (116, -58).
                Vector3 centroPlaza = new Vector3(116f, city.GroundAt(116f, -58f) + 1.5f, -58f);
                Vector3 Borde(float x, float z) => new Vector3(x, city.GroundAt(x, z) + 2.5f, z);
                Shot("plaza_sur_hacia_norte", Borde(116f, -70f), centroPlaza + new Vector3(0f, 1f, 25f));
                Shot("plaza_norte_hacia_sur", Borde(116f, -44f), new Vector3(cx + 10f, g + 6f, cz + 6f));
                Shot("plaza_oeste_hacia_este", Borde(92f, -58f), centroPlaza + new Vector3(25f, 1f, 0f));
                Shot("plaza_este_hacia_oeste", Borde(140f, -58f), centroPlaza + new Vector3(-25f, 1f, 0f));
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
