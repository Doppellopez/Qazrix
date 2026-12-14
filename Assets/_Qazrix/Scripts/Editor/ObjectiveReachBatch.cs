using System;
using System.Linq;
using Qazrix.Simulation.World;
using Qazrix.World;
using Unity.AI.Navigation;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.AI;

namespace Qazrix.EditorTools
{
    /// <summary>Mide qué parte de los puntos posibles de la X del mapa se alcanza a pie desde la salida (malla de navegación de Z01).</summary>
    public static class ObjectiveReachBatch
    {
        /// <summary>-executeMethod Qazrix.EditorTools.ObjectiveReachBatch.Run</summary>
        public static void Run()
        {
            int code = 0;
            try
            {
                EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
                foreach (NavMeshSurface s in UnityEngine.Object.FindObjectsByType<NavMeshSurface>(FindObjectsSortMode.None))
                    if (s.navMeshData != null) NavMesh.AddNavMeshData(s.navMeshData);
                CityBlocks city = UnityEngine.Object.FindObjectsByType<CityBlocks>(FindObjectsSortMode.None).First(c => c.name != "Escalinata");
                if (city.Parts == null) city.Build();
                var player = GameObject.FindGameObjectWithTag("Player");
                Vector3 spawn = player != null ? player.transform.position : new Vector3(20f, 0f, 75f);
                spawn.y = city.GroundAt(spawn.x, spawn.z);
                int noStart = 0, noEnd = 0, partial = 0;
                var rng = new System.Random(7);
                int tried = 0, inside = 0, valid = 0, reach = 0;
                for (int i = 0; i < 4000; i++)
                {
                    double rad = rng.NextDouble() * 2 * Math.PI, dist = 110 + rng.NextDouble() * 80;
                    float x = spawn.x + (float)(Math.Sin(rad) * dist), z = spawn.z + (float)(Math.Cos(rad) * dist);
                    tried++;
                    if (!CityRing.Contains(x, z, 10)) continue;
                    inside++;
                    if (city.IsClear(x, z, 18f)) continue;
                    Vector2 open = city.FindOpen(x, z, 3f, 20f);
                    if (!CityRing.Contains(open.x, open.y, 5) || !city.IsClear(open.x, open.y, 3f) || !city.IsClear(open.x, open.y, 2f)) continue;
                    valid++;
                    var path = new NavMeshPath();
                    if (!NavMesh.SamplePosition(spawn, out NavMeshHit a, 8f, NavMesh.AllAreas)) { noStart++; continue; }
                    if (!NavMesh.SamplePosition(new Vector3(open.x, city.GroundAt(open.x, open.y), open.y), out NavMeshHit b, 8f, NavMesh.AllAreas)) { noEnd++; continue; }
                    if (NavMesh.CalculatePath(a.position, b.position, NavMesh.AllAreas, path) && path.status == NavMeshPathStatus.PathComplete) reach++;
                    else partial++;
                }
                Debug.Log($"[Qazrix] Objetivo: salida {spawn}; {tried} intentos, {inside} dentro de la muralla, {valid} validos, {reach} alcanzables por la malla de navegacion; sin malla en la salida {noStart}, sin malla en el destino {noEnd}, camino incompleto {partial}; triangulos de la malla {NavMesh.CalculateTriangulation().indices.Length / 3}");
            }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }
    }
}
