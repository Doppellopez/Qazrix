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
                // Recinto de la puerta visto desde un lado y desde arriba, y la caseta de la huerta.
                PrototypePreview.Capture("Reports/QA/pasadizo_zaguan.png",
                    door + outward * 9f + side * 9f + Vector3.up * 7f, door - outward * 3f + Vector3.up * 1.5f, 2000f);
                var orchard = passage.OrchardTrapdoor;
                PrototypePreview.Capture("Reports/QA/pasadizo_caseta.png",
                    orchard + new Vector3(8f, 5f, -8f), orchard + Vector3.up * 1.2f, 2000f);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.PasadizoViews.VideoBatch (sin -nographics): fotogramas en QAZRIX_FRAMES.
        /// Baja desde el aire hasta la calle, avanza hasta la puerta del alcázar y entra a la trampilla.</summary>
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
                var passage = UnityEngine.Object.FindFirstObjectByType<PassageTunnel>();
                typeof(PassageTunnel).GetMethod("Build", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(passage, null);
                Physics.SyncTransforms();

                var d = city.Doors[0];
                var door = new Vector3((float)d.X, (float)d.GroundY, (float)d.Z);
                var outward = new Vector3((float)d.NormalX, 0f, (float)d.NormalZ);
                Vector3 side = Vector3.Cross(Vector3.up, outward);
                Vector3 trap = passage.AlcazarTrapdoor;
                int n = 0;
                void Shot(Vector3 from, Vector3 to) => PrototypePreview.Capture($"{frames}/f{n++:0000}.png", from, to, 2000f);

                // 1) Aproximación: de 70 m y 45 m de altura a 7 m de la puerta, a la altura de los ojos.
                for (int i = 0; i < 288; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / 287f);
                    float dist = Mathf.Lerp(70f, 7f, t);
                    float high = Mathf.Lerp(45f, 2.2f, t * t);
                    Shot(door + outward * dist + side * Mathf.Lerp(14f, 2f, t) + Vector3.up * high, door + Vector3.up * Mathf.Lerp(4f, 1.8f, t));
                }
                // 2) Hasta la puerta y la trampilla de dentro.
                for (int i = 0; i < 120; i++)
                {
                    float t = Mathf.SmoothStep(0f, 1f, i / 119f);
                    Vector3 from = Vector3.Lerp(door + outward * 7f + side * 2f + Vector3.up * 2.2f,
                        trap + outward * 3.2f + side * 1.2f + Vector3.up * 2.6f, t);
                    Shot(from, Vector3.Lerp(door + Vector3.up * 1.8f, trap, t));
                }
                // 3) Vuelta lenta sobre la trampilla.
                for (int i = 0; i < 72; i++)
                {
                    float t = i / 71f;
                    Vector3 from = trap + Quaternion.AngleAxis(Mathf.Lerp(0f, -70f, t), Vector3.up) * (outward * 3.2f + side * 1.2f) + Vector3.up * 2.6f;
                    Shot(from, trap);
                }
                Debug.Log($"[Qazrix] Fotogramas del pasadizo: {n}");
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// <summary>-executeMethod Qazrix.EditorTools.PasadizoViews.CheckBatch: ¿se puede andar de la calle a la trampilla?</summary>
        public static void CheckBatch()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
                city.Build();
                Physics.SyncTransforms();
                var passage = UnityEngine.Object.FindFirstObjectByType<PassageTunnel>();
                typeof(PassageTunnel).GetMethod("Build", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(passage, null);
                Physics.SyncTransforms();
                // Puerta abierta (la hoja se desactiva con la llave) y sin los colliders que Destroy deja un fotograma en el editor.
                foreach (var c in UnityEngine.Object.FindObjectsByType<Collider>(FindObjectsSortMode.None))
                    if (c.name == "Hoja") c.enabled = false;
                    else if (c.name == "Umbral" || c.name == "Brocal") c.enabled = false;
                Physics.SyncTransforms();
                var d = city.Doors[0];
                var door = new Vector3((float)d.X, (float)d.GroundY, (float)d.Z);
                var outward = new Vector3((float)d.NormalX, 0f, (float)d.NormalZ);
                Vector3 trap = passage.AlcazarTrapdoor;
                Debug.Log($"[Qazrix] CHECK puerta {door} normal {outward} ancho {d.Width:0.0} alto {d.Height:0.0}; trampilla {trap} ({Vector3.Distance(new Vector3(door.x,0,door.z), new Vector3(trap.x,0,trap.z)):0.0} m de la puerta en horizontal, {trap.y - door.y:0.0} m de desnivel)");
                for (float dist = 6f; dist >= -8f; dist -= 1f)
                {
                    Vector3 c = door + outward * dist + Vector3.up * 0.2f;
                    bool free = !Physics.CheckCapsule(c + Vector3.up * 0.35f, c + Vector3.up * 1.45f, 0.35f, ~0, QueryTriggerInteraction.Ignore);
                    var hit = Physics.OverlapCapsule(c + Vector3.up * 0.35f, c + Vector3.up * 1.45f, 0.35f, ~0, QueryTriggerInteraction.Ignore);
                    Debug.Log($"[Qazrix] CHECK a {dist,4:0} m de la puerta: {(free ? "libre" : "BLOQUEADO por " + hit[0].name + " " + hit[0].GetType().Name + " enabled=" + hit[0].enabled + " bounds " + hit[0].bounds)}");
                }
                Vector3 a = door + outward * 4f + Vector3.up * 0.35f, b = trap + Vector3.up * 0.35f;
                bool blocked = Physics.CapsuleCast(a, a + Vector3.up * 1.1f, 0.35f, (b - a).normalized, out RaycastHit h, Vector3.Distance(a, b), ~0, QueryTriggerInteraction.Ignore);
                Debug.Log($"[Qazrix] CHECK barrido calle->trampilla: {(blocked ? "choca con " + h.collider.name + " a " + h.distance.ToString("0.0") + " m" : "libre")}");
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
