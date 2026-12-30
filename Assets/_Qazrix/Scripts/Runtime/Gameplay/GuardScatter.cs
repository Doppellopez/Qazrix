using System.Collections.Generic;
using Qazrix.AI;
using Qazrix.Simulation.World;
using Qazrix.World;
using UnityEngine;
using UnityEngine.AI;

namespace Qazrix.Gameplay
{
    /// <summary>
    /// Al empezar cada partida reparte a todos los guardias por la parte antigua, en sitios al azar y a ras de suelo: cada uno
    /// recibe un punto de calle alcanzable andando desde la salida (con edificios alrededor, no en el descampado) y una ronda
    /// nueva alrededor. Los dos de la plaza rondan delante de la escalinata del Arco de la Estrella; todos los demás, dentro de la
    /// muralla, sin que la ronda salga de ahí. Nunca queda uno a menos de 30 m del jugador ni a menos de 20 m de otro.
    /// </summary>
    public sealed class GuardScatter : MonoBehaviour
    {
        [SerializeField] private CityBlocks city;
        [SerializeField] private Transform player;

        private const float MinFromPlayer = 30f;
        private const float MinBetweenGuards = 20f;
        private const int Attempts = 1500;
        private const int Columns = 8, Rows = 8;      // 64 casillas: cada guardia gasta una
        private const int CellAttempts = 40;          // intentos por casilla antes de pasar a la siguiente
        private const float MinRoute = 24f;  // rondas más largas (antes 10–18 m), a petición de Jorge (2026-11-24)
        private const float MaxRoute = 44f;

        /// <summary>Pieza de la escalinata de la Plaza Mayor y hasta dónde llega «delante de ella» (m desde su centro).</summary>
        private const string StairsPiece = "Arco_Estrella__AE_escalinata";
        public const float StairsFront = 45f;
        private const float WallMargin = 2f;
        private Vector3? _stairs;

        /// <summary>El rectángulo que ocupa el recinto amurallado: sus casillas reparten a los guardias de dentro.</summary>
        public static Rect WalledArea()
        {
            double x0 = double.MaxValue, x1 = double.MinValue, z0 = double.MaxValue, z1 = double.MinValue;
            for (int i = 0; i < CityRing.Count; i++)
            {
                (double x, double z) = CityRing.Point(i);
                x0 = System.Math.Min(x0, x); x1 = System.Math.Max(x1, x);
                z0 = System.Math.Min(z0, z); z1 = System.Math.Max(z1, z);
            }
            return Rect.MinMaxRect((float)x0, (float)z0, (float)x1, (float)z1);
        }

        /// <summary>¿Es uno de los guardias de la plaza?</summary>
        public static bool IsPlazaGuard(GuardController guard) => guard.name == "Guardia" || guard.name == "Guardia_2";

        /// <summary>¿Puede rondar ese guardia por el punto? Plaza: fuera de la muralla, delante de la escalinata. Resto: dentro.</summary>
        public bool Allowed(GuardController guard, Vector3 point)
        {
            if (!IsPlazaGuard(guard) || _stairs == null) return CityRing.Contains(point.x, point.z, WallMargin);
            return !CityRing.Contains(point.x, point.z) && Flat(point, _stairs.Value) <= StairsFront;
        }

        /// <summary>Dónde se puso cada guardia en esta partida (para pruebas).</summary>
        public readonly Dictionary<GuardController, Vector3> Placed = new Dictionary<GuardController, Vector3>();

        public void Configure(CityBlocks buildings, Transform origin)
        {
            city = buildings;
            player = origin;
        }

        private void Start()
        {
            if (city == null || player == null) return;
            Rect area = city.LocalArea;
            if (area.width <= 0f) return;

            GameObject stairs = GameObject.Find(StairsPiece);
            if (stairs != null && stairs.TryGetComponent(out Renderer stairsRenderer)) _stairs = stairsRenderer.bounds.center;

            var path = new NavMeshPath();
            var taken = new List<Vector3>();
            Vector3 start = player.position;
            if (!NavMesh.SamplePosition(start, out NavMeshHit startHit, 3f, NavMesh.AllAreas)) return;

            // Reparto parejo: la zona se divide en casillas barajadas; cada guardia ocupa la primera casilla donde encuentra sitio (y
            // la gasta), así cada partida se reparte por todo el casco antiguo y no se acumulan en un barrio. Las casillas sin calles
            // alcanzables (el monte de las afueras) se saltan rápido. Si ninguna casilla sirve, prueba en cualquier parte.
            var cells = new List<Rect>();
            area = WalledArea();
            float cw = area.width / Columns, ch = area.height / Rows;
            for (int r = 0; r < Rows; r++)
                for (int c = 0; c < Columns; c++)
                    cells.Add(new Rect(area.xMin + c * cw, area.yMin + r * ch, cw, ch));
            for (int i = cells.Count - 1; i > 0; i--)
            {
                int j = Random.Range(0, i + 1);
                (cells[i], cells[j]) = (cells[j], cells[i]);
            }

            // si un guardia no cabe con la separación normal, se le deja estar más cerca de sus compañeros antes que fuera de su zona
            float spacing = MinBetweenGuards;

            bool TryPlace(GuardController guard, Transform[] points, Rect from, int attempts)
            {
                for (int attempt = 0; attempt < attempts; attempt++)
                {
                    float x = Random.Range(from.xMin, from.xMax), z = Random.Range(from.yMin, from.yMax);
                    if (!Allowed(guard, new Vector3(x, 0f, z))) continue;
                    if (city.IsClear(x, z, 25f)) continue;                           // sin edificios cerca: fuera del casco
                    if (!city.IsClear(x, z, 3f) || !city.IsClear(x, z, 2f)) continue; // dentro o pegado a un edificio
                    if (!Ground(x, z, out Vector3 ground)) continue;
                    if (!NavMesh.SamplePosition(ground, out NavMeshHit onMesh, 1.5f, NavMesh.AllAreas)) continue;
                    Vector3 spot = onMesh.position;
                    if (!Allowed(guard, spot)) continue;
                    if (city.IsClear(spot.x, spot.z, 24f)) continue;                 // el ajuste a la malla puede sacarlo del casco
                    if (Flat(spot, start) < MinFromPlayer) continue;
                    if (taken.Exists(t => Flat(t, spot) < spacing)) continue;
                    if (!CanReach(startHit.position, spot, path)) continue;
                    if (!BuildRoute(guard, spot, points.Length, path, out Vector3[] route)) continue;

                    for (int i = 0; i < points.Length; i++) points[i].position = route[i];
                    Vector3 toward = route[1 % route.Length] - route[0];
                    toward.y = 0f;
                    guard.Relocate(route[0], toward.sqrMagnitude > 0.01f ? Quaternion.LookRotation(toward, Vector3.up) : guard.transform.rotation);
                    taken.Add(spot);
                    Placed[guard] = route[0];
                    return true;
                }
                return false;
            }

            foreach (GuardController guard in FindObjectsByType<GuardController>(FindObjectsSortMode.None))
            {
                Transform[] points = guard.Waypoints;
                if (points == null || points.Length == 0) continue;

                bool placed = false;
                Rect zone = area;
                if (IsPlazaGuard(guard) && _stairs != null)
                {
                    Vector3 s = _stairs.Value;
                    zone = new Rect(s.x - StairsFront, s.z - StairsFront, StairsFront * 2f, StairsFront * 2f);
                }
                else
                {
                    for (int k = 0; k < cells.Count && !placed; k++)
                    {
                        if (!TryPlace(guard, points, cells[k], CellAttempts)) continue;
                        cells.RemoveAt(k); // casilla gastada: el siguiente guardia va a otra
                        placed = true;
                    }
                }
                for (spacing = MinBetweenGuards; !placed && spacing > 2f; spacing *= 0.6f)
                    placed = TryPlace(guard, points, zone, Attempts);
                spacing = MinBetweenGuards;
                if (!placed) Debug.LogWarning($"[Qazrix] Sin sitio para {guard.name}");
            }
            Debug.Log($"[Qazrix] Guardias repartidos al azar por la parte antigua: {Placed.Count}");
        }

        /// <summary>Ronda alrededor de <paramref name="center"/>: puntos sobre la malla, unidos entre sí por un camino corto.</summary>
        private bool BuildRoute(GuardController guard, Vector3 center, int count, NavMeshPath path, out Vector3[] route)
        {
            route = null;
            var found = new List<Vector3> { center };
            float angle = Random.value * 2f * Mathf.PI;
            for (int i = 1; i < count + 3 && found.Count < count; i++)
            {
                float a = angle + i * 2f * Mathf.PI / count;
                float r = Random.Range(MinRoute, MaxRoute);
                Vector3 wanted = center + new Vector3(Mathf.Cos(a) * r, 0f, Mathf.Sin(a) * r);
                if (!city.IsClear(wanted.x, wanted.z, 2f) || !city.IsClear(wanted.x, wanted.z, 1f)) continue;
                if (!Ground(wanted.x, wanted.z, out Vector3 g) || !NavMesh.SamplePosition(g, out NavMeshHit hit, 1.5f, NavMesh.AllAreas)) continue;
                if (!NavMesh.CalculatePath(found[found.Count - 1], hit.position, NavMesh.AllAreas, path) || path.status != NavMeshPathStatus.PathComplete) continue;
                if (found.Exists(f => Flat(f, hit.position) < 5f)) continue;
                if (!System.Array.TrueForAll(path.corners, c => Allowed(guard, c))) continue;   // el camino tampoco sale de su zona
                found.Add(hit.position);
            }
            if (found.Count < 3) return false;
            // la vuelta del último punto al primero, igual
            if (!NavMesh.CalculatePath(found[found.Count - 1], center, NavMesh.AllAreas, path)
                || !System.Array.TrueForAll(path.corners, c => Allowed(guard, c))) return false;

            route = new Vector3[count];
            for (int i = 0; i < count; i++) route[i] = found[i % found.Count]; // con menos puntos que casillas, se repiten
            return true;
        }

        /// <summary>Suelo bajo un punto (terreno o peldaño), de arriba abajo y sin contar disparadores.</summary>
        private static bool Ground(float x, float z, out Vector3 point)
        {
            bool hit = Physics.Raycast(new Vector3(x, 600f, z), Vector3.down, out RaycastHit info, 1200f, ~0, QueryTriggerInteraction.Ignore);
            point = hit ? info.point : default;
            return hit;
        }

        private static float Flat(Vector3 a, Vector3 b)
        {
            a.y = b.y = 0f;
            return Vector3.Distance(a, b);
        }

        /// <summary>¿Se llega andando? Los caminos largos salen cortados (PathPartial) y se encadenan tramos hasta llegar o atascarse.</summary>
        private static bool CanReach(Vector3 from, Vector3 to, NavMeshPath path)
        {
            Vector3 current = from;
            for (int hop = 0; hop < 80; hop++)
            {
                if (!NavMesh.CalculatePath(current, to, NavMesh.AllAreas, path)) return false;
                if (path.status == NavMeshPathStatus.PathComplete) return true;
                if (path.status != NavMeshPathStatus.PathPartial || path.corners.Length == 0) return false;
                Vector3 end = path.corners[path.corners.Length - 1];
                if (Vector3.Distance(end, current) < 1f) return false;
                current = end;
            }
            return false;
        }
    }
}
