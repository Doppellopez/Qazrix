using System.Collections;
using System.IO;
using System.Linq;
using NUnit.Framework;
using Qazrix.Gameplay;
using Qazrix.Simulation.Movement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Qazrix.Tests.PlayMode
{
    /// <summary>Zahra (modelo con esqueleto) en lugar de la mujer de primitivas: se ve, sigue la espera y ofrece la llave con su mano.</summary>
    public sealed class ZahraModelTests : InputTestFixture
    {
        private const string ScenePath = "Assets/_Qazrix/Scenes/Z01/Z01_Relieve.unity";

        [UnityTest]
        public IEnumerator SheReplacesTheMannequin_AndOffersTheKeyWithHerOwnHand()
        {
            InputSystem.AddDevice<Keyboard>();
            SceneManager.LoadScene(ScenePath, LoadSceneMode.Single);
            yield return null;
            yield return null;

            var contact = Object.FindFirstObjectByType<ObjectiveContact>(FindObjectsInactive.Include);
            Assert.IsNotNull(contact, "la escena tiene a la mujer de la llave");
            contact.PlaceAt(contact.transform.position, contact.transform.position + Vector3.forward);
            yield return null;
            yield return null;

            var zahra = contact.GetComponentInChildren<ZahraModel>();
            Assert.IsNotNull(zahra, "falta el modelo: menú Qazrix → Personajes → Poner a Zahra en Z01");
            Assert.IsFalse(contact.transform.Find(ContactIdleAnimator.ModelName).GetComponentsInChildren<MeshRenderer>().Any(r => r.enabled), "el maniquí no se ve");
            Assert.Greater(zahra.GetComponentsInChildren<SkinnedMeshRenderer>().Count(r => r.enabled), 8, "el modelo sí");

            var idle = contact.GetComponent<ContactIdleAnimator>();
            Assert.AreSame(zahra.Palm, idle.RightHand, "la llave sale de su mano");
            Vector3 rest = contact.transform.InverseTransformPoint(zahra.Palm.position);
            Assert.Less(rest.y, 0.95f, $"en espera, la mano cae junto al cuerpo ({rest.y:0.00} m)");
            Assert.Greater(rest.x, 0.1f, "es la mano derecha");
            yield return Capture(contact.transform, "play_zahra_espera.png");

            idle.OfferWeight = 1f;
            yield return null;
            yield return null;
            Vector3 offered = contact.transform.InverseTransformPoint(zahra.Palm.position);
            Assert.Greater(offered.z, 0.35f, $"alarga la mano hacia delante ({offered.z:0.00} m)");
            Assert.Greater(offered.y, rest.y + 0.15f, "y la levanta");
            yield return Capture(contact.transform, "play_zahra_ofrece.png");
        }

        private static IEnumerator Capture(Transform target, string file)
        {
            Camera camera = Camera.main;
            foreach (MonoBehaviour b in camera.GetComponents<MonoBehaviour>())
                if (b.GetType().Namespace != null && b.GetType().Namespace.StartsWith("Qazrix")) b.enabled = false; // que no la mueva el seguimiento del jugador
            camera.transform.position = target.TransformPoint(new Vector3(1.0f, 1.45f, 2.6f));
            camera.transform.LookAt(target.position + Vector3.up * 0.9f);
            Directory.CreateDirectory("Reports/QA");
            yield return new WaitForEndOfFrame();
            ScreenCapture.CaptureScreenshot("Reports/QA/" + file);
            yield return null;
        }
    }
}
