using Qazrix.Simulation.Movement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace Qazrix.Prototype
{
    /// <summary>
    /// El caballero de San Jorge como cuerpo del jugador. La lógica sigue siendo la de <see cref="CharacterWalkAnimator"/>
    /// (que mueve el modelo anterior, oculto): de ella y del controlador sale qué está haciendo el personaje. Aquí se
    /// mezclan sus clips según eso, y los gestos que no tienen clip (la llave, el salto de fe) se copian encima, en los brazos.
    /// </summary>
    [DefaultExecutionOrder(50)] // después del animador de siempre y antes de la capa
    public sealed class CaballeroJugador : MonoBehaviour
    {
        private const int Idle = 0, Walk = 1, Run = 2, Jump = 3, Crouch = 4, Climb = 5, Death = 6, Count = 7;
        private const float WalkStride = 1.6f, RunStride = 3.2f, ClimbStride = 0.9f; // metros por ciclo
        private const float CrouchDown = 0.4f;                                         // segundos de «Agacharse» hasta abajo

        [SerializeField] private AnimationClip walk, run, jump, crouch, climb, death;
        [SerializeField] private Transform previousModel; // el modelo al que sustituye

        private readonly AnimationClipPlayable[] _clips = new AnimationClipPlayable[Count];
        private readonly float[] _weights = new float[Count];
        private PlayableGraph _graph;
        private AnimationMixerPlayable _mixer;
        private PrototypePlayerController _player;
        private CharacterWalkAnimator _logic;
        private Animator _animator;
        private Vector3 _last;
        private float _stride, _climbed, _crouched, _landing = 10f;
        private bool _wasAir;

        /// <summary>Peso actual de cada clip, por su nombre (para pruebas).</summary>
        public float WeightOf(AnimationClip clip) => clip == walk ? _weights[Walk] : clip == run ? _weights[Run] : clip == jump ? _weights[Jump]
            : clip == crouch ? _weights[Crouch] : clip == climb ? _weights[Climb] : clip == death ? _weights[Death] : 0f;

        public AnimationClip WalkClip => walk;
        public AnimationClip RunClip => run;
        public AnimationClip CrouchClip => crouch;
        public AnimationClip DeathClip => death;

        public void Configure(AnimationClip[] clips, Transform hiddenModel)
        {
            walk = clips[0]; run = clips[1]; jump = clips[2]; crouch = clips[3]; climb = clips[4]; death = clips[5];
            previousModel = hiddenModel;
        }

        private void Start()
        {
            _player = GetComponentInParent<PrototypePlayerController>();
            _logic = _player != null ? _player.GetComponentInChildren<CharacterWalkAnimator>() : null;
            _animator = GetComponent<Animator>();
            if (previousModel != null)
                foreach (Renderer r in previousModel.GetComponentsInChildren<Renderer>(true)) r.enabled = false;
            if (_animator == null || _logic == null) { enabled = false; return; }

            _animator.applyRootMotion = false;
            _animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            _graph = PlayableGraph.Create("Caballero");
            _graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            _mixer = AnimationMixerPlayable.Create(_graph, Count);
            AnimationClip[] all = { crouch, walk, run, jump, crouch, climb, death }; // parado = primer instante de «Agacharse»
            for (int i = 0; i < Count; i++)
            {
                _clips[i] = AnimationClipPlayable.Create(_graph, all[i]);
                _clips[i].SetApplyFootIK(false);
                _graph.Connect(_clips[i], 0, _mixer, i);
            }
            AnimationPlayableOutput.Create(_graph, "cuerpo", _animator).SetSourcePlayable(_mixer);
            _weights[Idle] = 1f;
            _last = _player.transform.position;
            Transform hand = _animator.GetBoneTransform(HumanBodyBones.RightHand);
            if (hand != null) _logic.OverrideRightHand(hand);
        }

        private void OnDestroy()
        {
            if (_graph.IsValid()) _graph.Destroy();
        }

        private void LateUpdate()
        {
            if (!_graph.IsValid() || Time.deltaTime <= 0f) return;
            float dt = Time.deltaTime;
            Vector3 position = _player.transform.position, moved = position - _last;
            _last = position;
            if (moved.magnitude > 60f * dt) moved = Vector3.zero; // teletransporte
            float flat = new Vector2(moved.x, moved.z).magnitude, speed = flat / dt;

            bool dead = _player.DeathSeconds >= 0f, climbing = _player.IsClimbing;
            bool air = !climbing && (_logic.IsAirPose || _player.IsInParkour);
            if (_wasAir && !air) _landing = 0f;
            _wasAir = air;
            _landing += dt;
            bool picking = _logic.IsPickingUp;
            _crouched = Mathf.MoveTowards(_crouched, _player.IsCrouching ? 1f : 0f, dt * 5f);

            // Qué clip toca y en qué instante va cada uno.
            int main = Idle;
            float running = 0f;
            if (dead) main = Death;
            else if (climbing) main = Climb;
            else if (picking || _player.IsCrouching) main = Crouch;
            else if (air || _landing < 0.25f) main = Jump;
            else if (speed > 0.2f) { main = Walk; running = RunCycle.Blend(speed); }

            _stride = Mathf.Repeat(_stride + flat / Mathf.Lerp(WalkStride, RunStride, running), 1f);
            _climbed = Mathf.Repeat(_climbed + moved.magnitude / ClimbStride, 1f);
            _clips[Idle].SetTime(0f);
            _clips[Walk].SetTime(_stride * walk.length);
            _clips[Run].SetTime(_stride * run.length);
            _clips[Climb].SetTime(_climbed * climb.length);
            _clips[Death].SetTime(dead ? Mathf.Min(_player.DeathSeconds, death.length - 0.01f) : 0f);
            _clips[Crouch].SetTime(CrouchDown * (picking ? PickupCycle.Weight(_logic.PickupSeconds) : _crouched));
            // Saltar: de 0,33 s (despegue) a 0,8 s (caída) según suba o baje; al tocar suelo, el resto del clip.
            float inAir = Mathf.Lerp(0.33f, 0.8f, Mathf.InverseLerp(4f, -6f, _logic.VerticalSpeed));
            _clips[Jump].SetTime(air ? inAir : Mathf.Lerp(0.8f, jump.length - 0.01f, _landing / 0.25f));

            float total = 0f;
            for (int i = 0; i < Count; i++)
            {
                float target = i == main ? 1f : 0f;
                if (main == Walk && i == Walk) target = 1f - running;
                if (main == Walk && i == Run) target = running;
                _weights[i] = Mathf.MoveTowards(_weights[i], target, dt * 8f);
                total += _weights[i];
            }
            for (int i = 0; i < Count; i++) _mixer.SetInputWeight(i, total > 0f ? _weights[i] / total : (i == Idle ? 1f : 0f));
            _graph.Evaluate(dt);

            if (dead) return;
            // Lo que no tiene clip: se copian los ángulos del animador de siempre.
            if (_player.IsCrouching && speed > 0.2f)
            {
                Swing(HumanBodyBones.LeftUpperLeg, _logic.LeftLegAngle * 0.6f);
                Swing(HumanBodyBones.RightUpperLeg, _logic.RightLegAngle * 0.6f);
            }
            if (_logic.IsReceivingKey || _logic.IsGivingKey)
            {
                float elbow = _logic.IsReceivingKey ? KeyHandoverCycle.HeroElbow(_logic.KeySeconds) : KeyGiveCycle.HeroElbow(_logic.GiveSeconds);
                Swing(HumanBodyBones.RightUpperArm, _logic.RightArmAngle);
                Swing(HumanBodyBones.RightLowerArm, elbow);
            }
            else if (picking) Swing(HumanBodyBones.RightUpperArm, _logic.RightArmAngle * 0.5f);
            else if (_player.IsLeaping)
            {
                Swing(HumanBodyBones.LeftUpperArm, _logic.LeftArmAngle);
                Swing(HumanBodyBones.RightUpperArm, _logic.RightArmAngle);
            }
        }

        /// <summary>Lleva un hueso hacia delante esos grados (negativo: hacia atrás), sobre el eje lateral del personaje.</summary>
        private void Swing(HumanBodyBones bone, float forwardDegrees)
        {
            Transform t = _animator.GetBoneTransform(bone);
            if (t != null) t.rotation = Quaternion.AngleAxis(-forwardDegrees, transform.right) * t.rotation;
        }
    }
}
