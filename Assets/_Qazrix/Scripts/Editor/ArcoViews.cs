using System;
using System.Linq;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas del Arco de la Estrella y del palacio y la ermita de al lado (Reports/QA/arco_*.png).</summary>
    public static class ArcoViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.ArcoViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First();
                if (city.Parts == null) city.Build();
                Physics.SyncTransforms();
                // El arco, en V6 (40,6, 151): Unity = V6 + (6, -102).
                var arch = new Vector3(46.6f, 0f, 49f);
                arch.y = city.GroundAt(arch.x, arch.z);
                Vector3 Eye(float dx, float dz, float up) => new Vector3(arch.x + dx, city.GroundAt(arch.x + dx, arch.z + dz) + up, arch.z + dz);
                void Shot(string name, Vector3 eye, Vector3 target) =>
                    PrototypePreview.Capture($"Reports/QA/arco_{name}.png", eye, target, 4000f);
                Shot("desde_la_plaza", Eye(-16f, -12f, 4f), arch + Vector3.up * 5f);
                Shot("desde_el_sur", Eye(2f, -22f, 6f), arch + Vector3.up * 5f);
                Shot("por_dentro", Eye(14f, -6f, 3f), arch + Vector3.up * 4f);
                Shot("aerea", Eye(-10f, -34f, 36f), arch + new Vector3(8f, 3f, 4f));
                Shot("aerea_norte", Eye(-6f, 30f, 38f), arch + new Vector3(6f, 3f, -2f));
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
