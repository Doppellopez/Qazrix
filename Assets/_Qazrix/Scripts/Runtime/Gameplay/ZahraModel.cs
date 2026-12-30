using System.Collections.Generic;
using Qazrix.Simulation.Movement;
using UnityEngine;

namespace Qazrix.Gameplay
{
    /// <summary>
    /// El cuerpo que se ve de Zahra (modelo con esqueleto de <c>Art/Characters/Zahra</c>). No decide nada: sigue al maniquí de primitivas
    /// (<see cref="ContactIdleAnimator"/>), que queda oculto y lleva la espera, el viento y la entrega de la llave. Así no cambian ni el
    /// contacto, ni el mapa, ni las pruebas. La ropa usa dos formas simuladas («Reposo» y «Ofrecer») que acompañan a las dos posturas.
    /// </summary>
    public sealed class ZahraModel : MonoBehaviour
    {
        public const string ObjectName = "Zahra_modelo";

        private const float VeilFollow = 0.7f; // el velo nuevo es más largo que el antiguo: se mueve algo menos

        private readonly List<Transform> _bones = new List<Transform>();
        private readonly List<Quaternion> _relax = new List<Quaternion>(), _offer = new List<Quaternion>();
        private readonly Dictionary<string, Transform> _byName = new Dictionary<string, Transform>();
        private readonly List<Shape> _relaxShapes = new List<Shape>(), _offerShapes = new List<Shape>(), _blinkShapes = new List<Shape>();
        private ContactIdleAnimator _driver;
        private Transform _driverModel;
        private Vector3 _spineRest;
        private Quaternion _baseRotation;
        private Vector3 _basePosition;

        /// <summary>Palma de la mano derecha, donde descansa la llave.</summary>
        public Transform Palm { get; private set; }

        private struct Shape
        {
            public SkinnedMeshRenderer Renderer;
            public int Index;
        }

        private void Awake()
        {
            _basePosition = transform.localPosition;
            _baseRotation = transform.localRotation;
            foreach (Transform t in GetComponentsInChildren<Transform>(true))
            {
                string bone = BoneName(t.name);
                if (bone != null) _byName[bone] = t;
            }

            // Giro de cada hueso en reposo, visto desde el modelo: las posturas se guardan como giros sobre ese reposo.
            var bones = new List<KeyValuePair<Transform, int>>();
            var rest = new List<Quaternion>();
            Quaternion toRoot = Quaternion.Inverse(transform.rotation);
            foreach (Transform t in GetComponentsInChildren<Transform>(true)) // siempre el padre antes que el hijo
            {
                string bone = BoneName(t.name);
                int index = bone == null ? -1 : System.Array.IndexOf(ZahraPoses.Bones, bone);
                if (index < 0) continue;
                bones.Add(new KeyValuePair<Transform, int>(t, index));
                rest.Add(toRoot * t.rotation);
                _bones.Add(t);
            }

            Transform hand = Bone("RightHand");
            if (hand != null)
            {
                Palm = new GameObject("Palma").transform;
                Palm.SetParent(hand, false);
                Palm.position = transform.TransformPoint(ZahraPoses.PalmAtRest);
            }

            Bake(bones, rest, ZahraPoses.Offer, _offer);
            Bake(bones, rest, ZahraPoses.Relax, _relax); // al final: el modelo se queda en la postura de espera
            Transform chest = Bone("Spine1");
            if (chest != null) _spineRest = chest.localPosition;

            foreach (SkinnedMeshRenderer skin in GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                skin.quality = SkinQuality.Bone4; // la ropa necesita cuatro huesos por vértice aunque la calidad del proyecto sea menor
                Mesh mesh = skin.sharedMesh;
                for (int i = 0; mesh != null && i < mesh.blendShapeCount; i++)
                {
                    string shape = mesh.GetBlendShapeName(i);
                    var entry = new Shape { Renderer = skin, Index = i };
                    if (shape.EndsWith("Reposo")) _relaxShapes.Add(entry);
                    else if (shape.EndsWith("Ofrecer")) _offerShapes.Add(entry);
                    else if (shape.EndsWith("Parpadeo")) _blinkShapes.Add(entry);
                }
            }
            Set(_relaxShapes, 100f);
        }

        private void Bake(List<KeyValuePair<Transform, int>> bones, List<Quaternion> rest, float[] pose, List<Quaternion> result)
        {
            for (int i = 0; i < bones.Count; i++)
            {
                int k = bones[i].Value * 4;
                var delta = new Quaternion(pose[k], pose[k + 1], pose[k + 2], pose[k + 3]);
                bones[i].Key.rotation = transform.rotation * delta * rest[i];
                result.Add(bones[i].Key.localRotation);
            }
        }

        private void LateUpdate()
        {
            if (_driver == null)
            {
                _driver = GetComponentInParent<ContactIdleAnimator>();
                if (_driver == null) return;
                _driverModel = _driver.transform.Find(ContactIdleAnimator.ModelName);
                _driver.HandOverride = Palm;
            }

            // Cambio de peso: el mismo desplazamiento que el maniquí.
            if (_driverModel != null)
            {
                transform.localPosition = _driverModel.localPosition + _basePosition;
                transform.localRotation = _driverModel.localRotation * _baseRotation;
            }

            float offer = Mathf.Clamp01(_driver.OfferWeight);
            for (int i = 0; i < _bones.Count; i++) _bones[i].localRotation = Quaternion.Slerp(_relax[i], _offer[i], offer);

            ContactIdlePose pose = _driver.Pose;
            Transform chest = Bone("Spine1");
            if (chest != null)
            {
                chest.localPosition = _spineRest;
                chest.position += transform.up * pose.BreathLift; // respiración
            }
            Turn("Neck", Quaternion.Euler(pose.HeadPitch * 0.35f, pose.HeadYaw * 0.35f, pose.HeadRoll * 0.35f));
            Turn("Head", Quaternion.Euler(pose.HeadPitch * 0.65f, pose.HeadYaw * 0.65f, pose.HeadRoll * 0.65f));
            Turn("TelaVelo", Quaternion.Euler(_driver.VeilAngles.x * VeilFollow, 0f, _driver.VeilAngles.y * VeilFollow));
            Turn("TelaFalda", Quaternion.Euler(_driver.SkirtAngles.x, 0f, _driver.SkirtAngles.y));

            Set(_relaxShapes, 100f * (1f - offer));
            Set(_offerShapes, 100f * offer);
            Set(_blinkShapes, 100f * pose.Blink);
        }

        /// <summary>Gira un hueso alrededor de los ejes del cuerpo (X derecha, Y arriba, Z delante), sea cual sea la orientación del hueso.</summary>
        private void Turn(string bone, Quaternion delta)
        {
            Transform t = Bone(bone);
            if (t != null) t.rotation = transform.rotation * delta * Quaternion.Inverse(transform.rotation) * t.rotation;
        }

        private Transform Bone(string name) => _byName.TryGetValue(name, out Transform t) ? t : null;

        private static void Set(List<Shape> shapes, float weight)
        {
            foreach (Shape s in shapes) s.Renderer.SetBlendShapeWeight(s.Index, weight);
        }

        /// <summary>Nombre del hueso sin prefijo («mixamorig:Head» → «Head»), o null si no es un hueso.</summary>
        private static string BoneName(string name)
        {
            int colon = name.LastIndexOf(':');
            return colon < 0 ? null : name.Substring(colon + 1);
        }
    }
}
