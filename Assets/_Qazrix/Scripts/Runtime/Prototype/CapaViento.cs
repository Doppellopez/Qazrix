using Qazrix.Simulation.Movement;
using Qazrix.Simulation.World;
using UnityEngine;

namespace Qazrix.Prototype
{
    /// <summary>
    /// Capa con esqueleto (huesos «Capa_1…3» de un modelo importado) movida por el viento de la escena y por el avance del
    /// personaje. Usa la misma simulación que la capa del hidalgo (<see cref="CapeSim"/>) y agrupa sus tramos en los huesos
    /// que haya. Se aplica encima de la animación, desde la postura de reposo de cada hueso. La capa no entra en el cuerpo:
    /// nunca se va hacia delante de su caída, se aparta lo que haga falta para que las piernas no la traspasen, se balancea
    /// de lado al ritmo de las ráfagas y, con el personaje tumbado, se queda quieta.
    /// </summary>
    [DefaultExecutionOrder(100)] // encima de lo que ya haya puesto la animación
    public sealed class CapaViento : MonoBehaviour
    {
        public const int Bones = 3;

        /// <summary>Lo que la capa puede llegar a separarse y a irse de lado, en grados.</summary>
        public const float MaxLift = 60f, MaxSway = 26f;

        /// <summary>Vaivén propio de la tela, en grados por hueso con la brisa media, y lo que dura una ida y vuelta.</summary>
        private const float Flutter = 6f, FlutterPeriod = 2.4f;

        private const float LegMargin = 0.09f; // grueso de la pierna y la bota por detrás de su hueso

        [SerializeField] private float strength = 1.4f;      // separación hacia atrás, respecto a la capa corta del hidalgo
        [SerializeField] private float swayStrength = 1.1f;  // balanceo de lado de la simulación
        [SerializeField] private float maxSpeed = 60f;   // descarta teletransportes y reapariciones

        private readonly CapeSim _sim = new CapeSim();
        private readonly Transform[] _bones = new Transform[Bones];
        private readonly Quaternion[] _rest = new Quaternion[Bones];
        private readonly Transform[] _legs = new Transform[4];   // rodillas y tobillos
        private Transform _hips, _head;
        private Vector3 _last;
        private bool _hasLast, _ready;

        /// <summary>Grados que se separa ahora mismo del reposo cada hueso, hacia atrás.</summary>
        public float Lift(int bone) => Group(bone, false);

        public float Sway(int bone) => Group(bone, true);

        private void Awake() => Bind();

        /// <summary>Busca los huesos de la capa entre los hijos.</summary>
        public bool Bind()
        {
            if (_ready) return true;
            foreach (Transform t in GetComponentsInChildren<Transform>(true))
                for (int i = 0; i < Bones; i++)
                    if (t.name == "Capa_" + (i + 1)) { _bones[i] = t; _rest[i] = t.localRotation; }
            _ready = _bones[0] != null && _bones[1] != null && _bones[2] != null;
            var animator = GetComponent<Animator>();
            if (animator != null && animator.isHuman)
            {
                _legs[0] = animator.GetBoneTransform(HumanBodyBones.LeftLowerLeg);
                _legs[1] = animator.GetBoneTransform(HumanBodyBones.RightLowerLeg);
                _legs[2] = animator.GetBoneTransform(HumanBodyBones.LeftFoot);
                _legs[3] = animator.GetBoneTransform(HumanBodyBones.RightFoot);
                _hips = animator.GetBoneTransform(HumanBodyBones.Hips);
                _head = animator.GetBoneTransform(HumanBodyBones.Head);
            }
            return _ready;
        }

        private float Group(int bone, bool sway)
        {
            int size = CapeSim.Segments / Bones, from = bone * size, to = bone == Bones - 1 ? CapeSim.Segments : from + size;
            float sum = 0f;
            for (int i = from; i < to; i++) sum += sway ? _sim.Sway(i) : _sim.Lift(i) - CapeSim.RestLift;
            return sum * (sway ? swayStrength : strength);
        }

        /// <summary>Grados que hay que separar la capa del arranque para que quede por detrás de rodillas y talones.</summary>
        private float LegsBehind()
        {
            Vector3 top = transform.InverseTransformPoint(_bones[0].position);
            Vector3 low = transform.InverseTransformPoint(_bones[Bones - 1].position);
            float hang = Mathf.Atan2(top.z - low.z, Mathf.Max(0.01f, top.y - low.y)); // caída en reposo, hacia atrás
            float needed = 0f;
            foreach (Transform leg in _legs)
            {
                if (leg == null) continue;
                Vector3 p = transform.InverseTransformPoint(leg.position);
                float down = top.y - p.y, back = top.z - p.z + LegMargin;
                if (down < 0.05f) continue;
                needed = Mathf.Max(needed, (Mathf.Atan2(back, down) - hang) * Mathf.Rad2Deg);
            }
            return needed;
        }

        private void LateUpdate()
        {
            if (Time.deltaTime > 0f) Step(Time.deltaTime, Time.time);
        }

        /// <summary>Un paso de la simulación en el instante dado (lo llama LateUpdate; suelto sirve para probarla).</summary>
        public void Step(float deltaTime, float time)
        {
            if (!Bind()) return;
            Vector3 position = transform.position;
            Vector3 velocity = _hasLast ? (position - _last) / deltaTime : Vector3.zero;
            _last = position;
            _hasLast = true;
            if (velocity.magnitude > maxSpeed) { _sim.Reset(); velocity = Vector3.zero; }

            Vector3 local = transform.InverseTransformDirection(velocity);
            Wind.RelativeToBody(time, transform.eulerAngles.y, out float windForward, out float windRight);
            _sim.Step(deltaTime, local.z - windForward, velocity.y, local.x - windRight);

            for (int i = 0; i < Bones; i++) _bones[i].localRotation = _rest[i];
            // Tumbado no hay viento que valga: girarla la metería en la espalda o en el suelo.
            float standing = 1f;
            if (_hips != null && _head != null) standing = Mathf.Clamp01(((_head.position - _hips.position).normalized.y - 0.4f) / 0.4f);
            float legs = LegsBehind() * standing;

            float gust = Wind.Speed(time) / Wind.MeanSpeed;
            // Los giros van sobre los ejes del personaje: los huesos importados traen los suyos propios.
            float lifted = 0f, swayed = 0f;
            for (int i = 0; i < Bones; i++)
            {
                float lift = Mathf.Max(0f, Lift(i)) * standing;               // hacia delante, nunca: ahí está el cuerpo
                if (i == 0) lift = Mathf.Max(lift, legs);
                lift = Mathf.Min(lift, MaxLift - lifted);
                lifted += lift;
                // Cada hueso va un poco detrás del anterior: la tela ondea en vez de girar como una tabla.
                float wave = Flutter * gust * Mathf.Sin(2f * Mathf.PI * time / FlutterPeriod - i * 0.9f);
                float sway = Mathf.Clamp((Sway(i) + wave) * standing, -MaxSway - swayed, MaxSway - swayed);
                swayed += sway;
                Quaternion turn = Quaternion.AngleAxis(lift, transform.right) * Quaternion.AngleAxis(sway, transform.forward);
                _bones[i].rotation = turn * _bones[i].rotation;
            }
        }
    }
}
