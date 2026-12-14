using System;
using System.Reflection;
using Qazrix.Gameplay;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Capturas de la entrada al pasadizo (la puerta del antiguo alcázar) en la escena de Z01.</summary>
    public static class PasadizoViews
    {
        /// <summary>-executeMethod Qazrix.EditorTools.PasadizoViews.CaptureBatch (sin -nographics)</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                // El pasadizo se monta al empezar a jugar; aquí se monta a mano, solo para la foto (la escena no se guarda).
                var passage = UnityEngine.Object.FindFirstObjectByType<PassageTunnel>();
                typeof(PassageTunnel).GetMethod("Build", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(passage, null);
                Physics.SyncTransforms();

                var d = city.Doors[0];
                var door = new Vector3((float)d.X, (float)d.GroundY, (float)d.Z);
                var outward = new Vector3((float)d.NormalX, 0f, (float)d.NormalZ);
                Vector3 side = Vector3.Cross(Vector3.up, outward);
                Debug.Log($"[Qazrix] Puerta del pasadizo en {door}, normal {outward}");
                Debug.Log($"[Qazrix] DIAG trampilla {passage.AlcazarTrapdoor}");
                foreach (var h in Physics.RaycastAll(door + outward * 3f + Vector3.up * 1f, -outward, 9f, ~0, QueryTriggerInteraction.Ignore))
                    Debug.Log($"[Qazrix] DIAG hacia dentro: {h.distance - 3f:0.00} m tras la puerta, {h.collider.name}");
                foreach (var h in Physics.RaycastAll(new Vector3(passage.AlcazarTrapdoor.x, 600f, passage.AlcazarTrapdoor.z), Vector3.down, 1200f, ~0, QueryTriggerInteraction.Ignore))
                    if (h.point.y > -60f) Debug.Log($"[Qazrix] DIAG en vertical: y {h.point.y:0.00}, {h.collider.name} ({h.collider.GetType().Name})");
                PrototypePreview.Capture("Reports/QA/pasadizo_cerca.png",
                    door + outward * 7f + side * 2f + Vector3.up * 2.2f, door + Vector3.up * 1.8f, 2000f);
                PrototypePreview.Capture("Reports/QA/pasadizo_lejos.png",
                    door + outward * 22f + side * 8f + Vector3.up * 7f, door + Vector3.up * 2f, 2000f);
                PrototypePreview.Capture("Reports/QA/pasadizo_trampilla.png",
                    passage.AlcazarTrapdoor + outward * 3.2f + side * 1.2f + Vector3.up * 2.6f, passage.AlcazarTrapdoor, 2000f);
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
