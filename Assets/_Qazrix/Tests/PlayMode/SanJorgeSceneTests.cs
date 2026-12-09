using System.Collections;
using NUnit.Framework;
using Qazrix.Simulation.World;
using Qazrix.World;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Qazrix.Tests.PlayMode
{
    /// <summary>La plaza de San Jorge frente al mapa de alturas: el terreno no asoma y las escaleras llevan a la terraza.</summary>
    public sealed class SanJorgeSceneTests : InputTestFixture
    {
        private const string ScenePath = "Assets/_Qazrix/Scenes/Z01/Z01_Relieve.unity";
        private const string DataPath = "Assets/_Qazrix/Data/Zones/Z01/z01_san_jorge.json";

        [UnityTest]
        public IEnumerator TerrainStaysBelowThePlazaAndStairsReachTheTerrace()
        {
            SceneManager.LoadScene(ScenePath, LoadSceneMode.Single);
            for (int i = 0; i < 10; i++) yield return null;
            Physics.SyncTransforms();
            if (GameObject.Find("SJ_san_jorge_estatuilla") == null) Assert.Ignore("San Jorge se retiró de Z01 por decisión de Jorge (archivado en Design/…/qazrix_integracion); el test vuelve cuando se reintegre.");

#if UNITY_EDITOR
            SanJorgeData data = SanJorgeData.Parse(UnityEditor.AssetDatabase.LoadAssetAtPath<TextAsset>(DataPath).text);
            SanJorgeArea area = data.ToArea();
            Terrain terrain = Terrain.activeTerrain;
            float Ground(Vec2 p) => terrain.SampleHeight(new Vector3((float)p.X, 0f, (float)p.Z)) + terrain.transform.position.y;

            float worst = float.NegativeInfinity;
            foreach (SanJorgeData.CeilingData c in data.ceilings)
                for (double y = c.y0; y <= c.y1; y += 0.25)
                    for (double x = c.x0; x <= c.x1; x += 0.25)
                        worst = Mathf.Max(worst, Ground(area.ToLocal(x, y)) - (float)(data.terraceY + c.top));
            Assert.LessOrEqual(worst, 0.001f, "el terreno asoma sobre la terraza o las escaleras");

            Vector3 At(double x, double y, double height)
            {
                Vec2 p = area.ToLocal(x, y);
                return new Vector3((float)p.X, (float)(data.terraceY + height), (float)p.Z);
            }

            Vec2 foot = area.ToLocal(0.0, -18.0);
            Assert.IsTrue(NavMesh.SamplePosition(new Vector3((float)foot.X, Ground(foot), (float)foot.Z), out NavMeshHit from, 1f, NavMesh.AllAreas), "sin malla al pie");
            Assert.IsTrue(NavMesh.SamplePosition(At(0.0, -4.0, 0.0), out NavMeshHit to, 1f, NavMesh.AllAreas), "sin malla en la terraza");
            var path = new NavMeshPath();
            NavMesh.CalculatePath(from.position, to.position, NavMesh.AllAreas, path);
            Assert.AreEqual(NavMeshPathStatus.PathComplete, path.status, "no se sube andando de la plaza a la terraza");
            Debug.Log($"[Qazrix] San Jorge: camino del pie a la terraza con {path.corners.Length} puntos; terreno como mucho a {worst:0.00} m de las piezas");

            // La estatuilla está dentro de su hornacina.
            Renderer statue = GameObject.Find("SJ_san_jorge_estatuilla").GetComponent<Renderer>();
            Assert.Less(Vector3.Distance(statue.bounds.center, At(1.1, -12.15, -4.6)), 1f, "estatuilla fuera de la hornacina");
#endif
        }
    }
}
