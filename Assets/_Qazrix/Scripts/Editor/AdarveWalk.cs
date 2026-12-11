using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Qazrix.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Vídeo a pie de calle por el interior de la muralla, dando la vuelta entera al recinto. La ruta se busca (A*) sobre una
    /// rejilla de 1 m con las colisiones de la escena: sigue la línea a 5 m por dentro de la cortina y, donde un edificio la
    /// corta, rodea por las calles vecinas hasta recuperarla.
    /// </summary>
    public static class AdarveWalk
    {
        // Cortina en metros locales de la V6 (la misma que plantas_plano.RING).
        private static readonly float[] Ring =
        {
            -91, -94, -84, -70, -69, -20, -57, -2, -39, 29, -27, 49, -17, 68, 5, 103, 25, 136, 45, 168, 58, 187, 72, 207, 90.3f, 220.5f,
            106, 210.5f, 138.5f, 190.3f, 177.8f, 166.8f, 207, 144.4f, 223, 133, 239, 119, 237, 104, 229, 79, 220, 52, 212, 25, 204, 0,
            201.5f, -8, 197, -16, 194, -34, 190.4f, -47.4f, 186, -64, 181.5f, -78, 177, -94.5f, 171.4f, -107, 166, -119, 161.3f, -127,
            157, -138, 150, -153, 141, -162.5f, 110, -169, 89, -170, 64, -171, 43, -170, 24, -167, -6, -163.6f, -35, -160.5f,
            -60, -154.7f, -86.5f, -147, -99, -135, -91, -94,
        };

        private static readonly (string Name, float X, float Y)[] Places =
        {
            ("Torre de Bujaco", 37, 180), ("Arco de la Estrella", 42, 152), ("Torre de los Púlpitos", 25, 137), ("Torre de la Yerba", -7, 111),
            ("Torre del Horno", -34, 57), ("Torre del Postigo de Santa Ana", -71, 10), ("Torre del Aver", -98, -69), ("Torre Redonda", -117, -141),
            ("Torre Mochada", 90, -190), ("Torre a la entrada del Olivar", 147, -170), ("Torre del Olivar", 160, -140), ("Torre de los Pozos", 195, -126),
            ("Torre del Río", 208, -25), ("Arco del Cristo", 205, 0), ("Torre del Aire", 218, 155), ("Torre del Socorro", 163, 198),
        };

        private const float MinX = -150, MinY = -215, Cell = 1f, Inset = 5f, Speed = 6.5f, Fps = 24f, EyeHeight = 1.65f;
        private const int Cols = 420, Rows = 470, Width = 1280, Height = 720;

        private static Vector2 ToUnity(Vector2 v6) => new Vector2(v6.x + 6f, v6.y - 102f);
        private static Vector2 Centre(int i) => new Vector2(MinX + (i % Cols + 0.5f) * Cell, MinY + (i / Cols + 0.5f) * Cell);

        /// <summary>-executeMethod Qazrix.EditorTools.AdarveWalk.CaptureBatch (sin -nographics). Fotogramas en QAZRIX_FRAMES.</summary>
        public static void CaptureBatch()
        {
            int code = 0;
            try
            {
                Run();
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        private static void Run()
        {
            string dir = Environment.GetEnvironmentVariable("QAZRIX_FRAMES");
            if (string.IsNullOrEmpty(dir)) throw new InvalidOperationException("Falta la variable QAZRIX_FRAMES");
            Directory.CreateDirectory(dir);

            EditorSceneManager.OpenScene(Z01GeoBuilder.ScenePath, OpenSceneMode.Single);
            var city = UnityEngine.Object.FindFirstObjectByType<CityBlocks>();
            city.Build();
            Physics.SyncTransforms();

            var ring = new List<Vector2>();
            for (int i = 0; i + 1 < Ring.Length; i += 2) ring.Add(new Vector2(Ring[i], Ring[i + 1]));
            float area = 0f;
            for (int i = 0; i + 1 < ring.Count; i++) area += ring[i].x * ring[i + 1].y - ring[i + 1].x * ring[i].y;

            // Rejilla: suelo de cada casilla y si cabe una persona.
            var floor = new float[Cols * Rows];
            var free = new bool[Cols * Rows];
            var toWall = new float[Cols * Rows];
            var inside = new bool[Cols * Rows];
            for (int i = 0; i < free.Length; i++)
            {
                Vector2 v = Centre(i), u = ToUnity(v);
                float best = float.MaxValue;
                bool isIn = false;
                for (int k = 0; k + 1 < ring.Count; k++)
                {
                    Vector2 a = ring[k], b = ring[k + 1];
                    float t = Mathf.Clamp01(Vector2.Dot(v - a, b - a) / (b - a).sqrMagnitude);
                    best = Mathf.Min(best, Vector2.Distance(v, a + (b - a) * t));
                    if (a.y > v.y != b.y > v.y && v.x < a.x + (v.y - a.y) / (b.y - a.y) * (b.x - a.x)) isIn = !isIn;
                }
                toWall[i] = best;
                inside[i] = isIn;
                if (!isIn || best > 110f) continue;   // solo intramuros
                float ground = city.GroundAt(u.x, u.y);
                float y = ground;
                if (Physics.Raycast(new Vector3(u.x, ground + 3f, u.y), Vector3.down, out RaycastHit hit, 8f, ~0, QueryTriggerInteraction.Ignore))
                    y = hit.point.y;
                floor[i] = y;
                // A cielo abierto: si algo tapa la casilla desde arriba (tejado, torre, muralla) no es calle.
                bool covered = Physics.Raycast(new Vector3(u.x, y + 90f, u.y), Vector3.down, out RaycastHit roof, 90f, ~0, QueryTriggerInteraction.Ignore)
                               && roof.point.y > y + 2f;
                free[i] = !covered && city.IsClear(u.x, u.y, 0.3f) &&
                          !Physics.CheckCapsule(new Vector3(u.x, y + 0.9f, u.y), new Vector3(u.x, y + 1.7f, u.y), 0.28f, ~0, QueryTriggerInteraction.Ignore);
            }

            // La zona libre más grande: las bolsas cerradas (patios, interiores) quedan fuera.
            var component = new int[free.Length];
            int biggest = 0, biggestSize = 0, count = 0;
            for (int i = 0; i < free.Length; i++)
            {
                if (!free[i] || component[i] != 0) continue;
                int size = 0;
                var stack = new Stack<int>();
                stack.Push(i);
                component[i] = ++count;
                while (stack.Count > 0)
                {
                    int c = stack.Pop();
                    size++;
                    foreach (int n in Neighbours(c, free, floor))
                        if (component[n] == 0) { component[n] = count; stack.Push(n); }
                }
                if (size > biggestSize) { biggestSize = size; biggest = count; }
            }

            var map = new System.Text.StringBuilder();
            for (int i = 0; i < free.Length; i++)
                if (inside[i]) map.AppendLine($"{i % Cols} {i / Cols} {(free[i] ? (component[i] == biggest ? 2 : 1) : 0)}");
            File.WriteAllText($"{dir}/mapa.txt", map.ToString());
            Debug.Log($"[Qazrix] Adarve: {count} zonas libres, la mayor de {biggestSize} casillas");

            // Hitos cada 8 m sobre la línea interior, empezando junto a Bujaco y en el sentido de la cortina.
            var line = new List<Vector2>();
            for (int k = 0; k + 1 < ring.Count; k++)
            {
                Vector2 a = ring[k], b = ring[k + 1], t = (b - a).normalized;
                Vector2 inward = area > 0f ? new Vector2(-t.y, t.x) : new Vector2(t.y, -t.x);
                for (float s = 0f; s < (b - a).magnitude; s += 8f) line.Add(a + t * s + inward * Inset);
            }
            int first = Enumerable.Range(0, line.Count).OrderBy(k => Vector2.Distance(line[k], new Vector2(45, 168))).First();
            line = line.Skip(first).Concat(line.Take(first)).ToList();

            var marks = new List<int>();
            foreach (Vector2 p in line)
            {
                int found = -1;
                float best = 7f;
                int px = Mathf.FloorToInt((p.x - MinX) / Cell), py = Mathf.FloorToInt((p.y - MinY) / Cell);
                for (int dy = -7; dy <= 7; dy++)
                    for (int dx = -7; dx <= 7; dx++)
                    {
                        int x = px + dx, y = py + dy;
                        if (x < 0 || y < 0 || x >= Cols || y >= Rows) continue;
                        int i = y * Cols + x;
                        float d = Vector2.Distance(Centre(i), p);
                        if (component[i] == biggest && d < best) { best = d; found = i; }
                    }
                if (found >= 0 && (marks.Count == 0 || marks[marks.Count - 1] != found)) marks.Add(found);
            }
            if (marks.Count < 10) throw new InvalidOperationException($"Solo {marks.Count} hitos alcanzables");
            marks.Add(marks[0]);   // cerrar la vuelta

            var path = new List<int> { marks[0] };
            for (int k = 1; k < marks.Count; k++) path.AddRange(Route(path[path.Count - 1], marks[k], free, floor, toWall).Skip(1));

            // Posiciones cada Speed/Fps metros, suavizadas.
            var raw = path.Select(i => new Vector3(Centre(i).x, floor[i], Centre(i).y)).ToList();
            var smooth = Average(raw, 2);
            var samples = new List<Vector3> { smooth[0] };
            float step = Speed / Fps, carry = 0f;
            for (int k = 1; k < smooth.Count; k++)
            {
                Vector3 a = smooth[k - 1], b = smooth[k];
                float length = new Vector2(b.x - a.x, b.z - a.z).magnitude;
                float at = step - carry;
                while (at <= length) { samples.Add(Vector3.Lerp(a, b, at / length)); at += step; }
                carry = length - (at - step);
            }
            samples = Average(samples, 8);

            if (Environment.GetEnvironmentVariable("QAZRIX_SOLO_RUTA") == "1")
            {
                File.WriteAllLines($"{dir}/ruta.txt", samples.Select(s => string.Format(CultureInfo.InvariantCulture, "{0:0.00}	{1:0.00}	{2:0.00}", s.x, s.z, s.y)));
                Debug.Log($"[Qazrix] Adarve: solo ruta, {samples.Count * step:0} m, {marks.Count} hitos de {line.Count}");
                return;
            }

            var go = new GameObject("AdarveCam") { hideFlags = HideFlags.HideAndDontSave };
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = 68f; cam.nearClipPlane = 0.1f; cam.farClipPlane = 4000f;
            var rt = new RenderTexture(Width, Height, 24);
            var tex = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            cam.targetTexture = rt;

            Vector3 At(Vector3 v) { Vector2 u = ToUnity(new Vector2(v.x, v.z)); return new Vector3(u.x, v.y, u.y); }
            var labels = new List<string>();
            string current = null;
            Vector3 heading = Vector3.zero;
            int ahead = Mathf.RoundToInt(7f / step);
            for (int f = 0; f < samples.Count; f++)
            {
                Vector3 here = At(samples[f]), there = At(samples[(f + ahead) % samples.Count]);
                Vector3 wanted = there - here;
                wanted.y = Mathf.Clamp(wanted.y, -1.5f, 1.5f);
                wanted.Normalize();
                heading = f == 0 ? wanted : Vector3.Slerp(heading, wanted, 0.08f).normalized;
                cam.transform.position = here + Vector3.up * EyeHeight;
                cam.transform.rotation = Quaternion.LookRotation(heading + Vector3.up * 0.08f, Vector3.up);
                cam.Render();
                if (f == 0) for (int i = 0; i < 6; i++) cam.Render();
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
                File.WriteAllBytes($"{dir}/f{f:00000}.jpg", tex.EncodeToJPG(90));

                var v6 = new Vector2(samples[f].x, samples[f].z);
                var near = Places.OrderBy(p => Vector2.Distance(v6, new Vector2(p.X, p.Y))).First();
                int cellIndex = Mathf.Clamp((int)((v6.y - MinY) / Cell), 0, Rows - 1) * Cols + Mathf.Clamp((int)((v6.x - MinX) / Cell), 0, Cols - 1);
                string label = Vector2.Distance(v6, new Vector2(near.X, near.Y)) < 22f ? near.Name
                    : toWall[cellIndex] > 13f ? "Rodeo por las calles vecinas" : "Por el adarve";
                if (label != current)
                {
                    labels.Add($"{f / Fps:0.00}\t{label}");
                    current = label;
                }
            }
            labels.Add($"{samples.Count / Fps:0.00}\tfin");
            File.WriteAllLines($"{dir}/rotulos.txt", labels);
            File.WriteAllLines($"{dir}/ruta.txt", samples.Select(s => string.Format(CultureInfo.InvariantCulture, "{0:0.00}\t{1:0.00}\t{2:0.00}", s.x, s.z, s.y)));
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(go);
            Debug.Log($"[Qazrix] Adarve: {samples.Count} fotogramas, {samples.Count * step:0} m, {marks.Count} hitos, {biggestSize} casillas libres");
        }

        private static IEnumerable<int> Neighbours(int c, bool[] free, float[] floor)
        {
            int x = c % Cols, y = c / Cols;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    if ((dx == 0 && dy == 0) || x + dx < 0 || y + dy < 0 || x + dx >= Cols || y + dy >= Rows) continue;
                    int n = (y + dy) * Cols + x + dx;
                    if (!free[n] || Mathf.Abs(floor[n] - floor[c]) > 0.9f) continue;
                    if (dx != 0 && dy != 0 && (!free[y * Cols + x + dx] || !free[(y + dy) * Cols + x])) continue; // sin cortar esquinas
                    yield return n;
                }
        }

        /// <summary>A* que prefiere ir pegado a la muralla: cada metro lejos de la línea interior encarece el paso.</summary>
        private static List<int> Route(int from, int to, bool[] free, float[] floor, float[] toWall)
        {
            var cost = new Dictionary<int, float> { [from] = 0f };
            var parent = new Dictionary<int, int>();
            var open = new SortedSet<(float, int)> { (0f, from) };
            while (open.Count > 0)
            {
                (float, int) top = open.Min;
                open.Remove(top);
                int c = top.Item2;
                if (c == to) break;
                foreach (int n in Neighbours(c, free, floor))
                {
                    float walk = Vector2.Distance(Centre(c), Centre(n)) * (1f + 0.18f * Mathf.Max(0f, toWall[n] - Inset - 2f));
                    float total = cost[c] + walk;
                    if (cost.TryGetValue(n, out float old) && old <= total) continue;
                    cost[n] = total;
                    parent[n] = c;
                    open.Add((total + Vector2.Distance(Centre(n), Centre(to)), n));
                }
            }
            var result = new List<int> { to };
            while (result[result.Count - 1] != from)
            {
                if (!parent.TryGetValue(result[result.Count - 1], out int p)) throw new InvalidOperationException("Hito sin camino");
                result.Add(p);
            }
            result.Reverse();
            return result;
        }

        private static List<Vector3> Average(List<Vector3> points, int half)
        {
            var result = new List<Vector3>(points.Count);
            for (int i = 0; i < points.Count; i++)
            {
                int reach = Mathf.Min(half, Mathf.Min(i, points.Count - 1 - i));
                Vector3 sum = Vector3.zero;
                for (int k = i - reach; k <= i + reach; k++) sum += points[k];
                result.Add(sum / (2 * reach + 1));
            }
            return result;
        }
    }
}
