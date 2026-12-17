using UnityEngine;

namespace Qazrix.Gameplay
{
    /// <summary>
    /// La puerta del Arco del Cristo: dos hojas que se abren hacia la ciudad con la tecla de interactuar y se cierran solas cuando
    /// el jugador ha pasado al otro lado. Mientras se mueven no son sólidas, para no arrastrar ni dejar metido a nadie.
    /// </summary>
    public sealed class CityGate : Interactable
    {
        public const float OpenDegrees = 90f, MoveSeconds = 1.2f;
        /// <summary>Metros más allá de la puerta a partir de los que se da por pasada: las hojas (1,6 m) ya no le alcanzan.</summary>
        public const float PassedDistance = 2.1f;

        [SerializeField] private Transform[] hinges;   // un pivote por hoja: la madera y sus herrajes cuelgan de él
        [SerializeField] private float[] signs;        // sentido del giro de cada hoja
        [SerializeField] private Vector3 inward;       // horizontal, hacia la ciudad

        private PlayerInteractor _player;
        private float _open;        // 0 cerrada, 1 abierta
        private bool _opening;
        private float _openedSide;  // de qué lado estaba el jugador al abrir

        public float Openness => _open;
        public bool Closed => !_opening && _open <= 0f;

        public override bool CanInteract => base.CanInteract && Closed;

        /// <summary>
        /// Monta la puerta con las mallas de un modelo: «*_Puerta_Izq/Der» y «*_Herrajes_Izq/Der»; <paramref name="wall"/> es el muro
        /// del arco, que dice hacia qué lado queda la ciudad. Devuelve null si el modelo no trae puerta.
        /// </summary>
        public static CityGate Build(Transform model, string prefix, Transform parent)
        {
            Renderer left = Find(model, prefix + "_Puerta_Izq"), right = Find(model, prefix + "_Puerta_Der"), wall = Find(model, prefix);
            if (left == null || right == null || wall == null) return null;

            Vector3 axis = right.bounds.center - left.bounds.center;
            axis.y = 0f;
            axis.Normalize();
            Vector3 centre = (left.bounds.center + right.bounds.center) * 0.5f;
            Vector3 city = Vector3.Cross(Vector3.up, axis);
            if (Vector3.Dot(city, wall.bounds.center - centre) < 0f) city = -city;

            var host = new GameObject("Puerta_Cristo") { hideFlags = HideFlags.DontSave };
            host.transform.SetParent(parent, false);
            host.transform.SetPositionAndRotation(centre, Quaternion.LookRotation(city, Vector3.up));
            var reach = host.AddComponent<BoxCollider>(); // disparador: para que la tecla de interactuar la encuentre desde los dos lados
            reach.isTrigger = true;
            reach.size = new Vector3(3f, 3f, 1.6f);

            var gate = host.AddComponent<CityGate>();
            gate.SetPrompt("Abrir la puerta");
            gate.inward = city;
            gate.hinges = new Transform[2];
            gate.signs = new float[2];
            string[] sides = { "_Izq", "_Der" };
            for (int i = 0; i < 2; i++)
            {
                Renderer leaf = i == 0 ? left : right;
                Vector3 outer = i == 0 ? -axis : axis;       // hacia la jamba de la que cuelga
                float half = 0f;
                foreach (Vector3 v in leaf.GetComponent<MeshFilter>().sharedMesh.vertices)
                    half = Mathf.Max(half, Vector3.Dot(leaf.transform.TransformPoint(v) - leaf.bounds.center, outer));
                var hinge = new GameObject("Quicio" + sides[i]) { hideFlags = HideFlags.DontSave }.transform;
                hinge.SetParent(host.transform, false);
                hinge.position = leaf.bounds.center + outer * half;
                foreach (Renderer part in new[] { leaf, Find(model, prefix + "_Herrajes" + sides[i]) })
                {
                    if (part == null) continue;
                    part.gameObject.isStatic = false;
                    part.transform.SetParent(hinge, true);
                }
                gate.hinges[i] = hinge;
                // la punta de la hoja (desde el quicio hacia el centro) debe acabar mirando a la ciudad
                gate.signs[i] = Vector3.Dot(Vector3.Cross(-outer, city), Vector3.up) >= 0f ? 1f : -1f;
            }
            return gate;
        }

        private static Renderer Find(Transform model, string name)
        {
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>(true))
                if (r.gameObject.name == name) return r;
            return null;
        }

        public override void Interact(PlayerInteractor actor)
        {
            if (!Closed || actor == null) return;
            _player = actor;
            _openedSide = Mathf.Sign(Depth(actor.transform.position));
            _opening = true;
            SetSolid(false);
        }

        private float Depth(Vector3 position) => Vector3.Dot(position - transform.position, inward);

        private void Update()
        {
            if (Closed)
            {
                // si al acabar de cerrarse estaba dentro del hueco, se vuelve sólida en cuanto sale
                if (!Solid() && !PlayerInTheWay()) SetSolid(true);
                return;
            }
            if (_opening && _player != null)
            {
                float depth = Depth(_player.transform.position);
                if (_open >= 1f && depth * _openedSide < 0f && Mathf.Abs(depth) > PassedDistance) _opening = false;
            }
            _open = Mathf.MoveTowards(_open, _opening ? 1f : 0f, Time.deltaTime / MoveSeconds);
            float angle = OpenDegrees * _open * _open * (3f - 2f * _open);
            for (int i = 0; i < hinges.Length; i++) hinges[i].localRotation = Quaternion.Euler(0f, signs[i] * angle, 0f);
            if (_opening && _open >= 1f && !Solid() && !PlayerInTheWay()) SetSolid(true);
            else if (!_opening) SetSolid(false);
        }

        private bool Solid()
        {
            var leaf = hinges[0].GetComponentInChildren<Collider>();
            return leaf == null || leaf.enabled;
        }

        private void SetSolid(bool solid)
        {
            foreach (Transform hinge in hinges)
                foreach (Collider c in hinge.GetComponentsInChildren<Collider>())
                    c.enabled = solid;
        }

        private bool PlayerInTheWay()
        {
            var body = _player != null ? _player.GetComponent<CharacterController>() : null;
            if (body == null) return false;
            foreach (Transform hinge in hinges)
                foreach (Renderer r in hinge.GetComponentsInChildren<Renderer>())
                    if (body.bounds.Intersects(r.bounds)) return true;
            return false;
        }
    }
}
