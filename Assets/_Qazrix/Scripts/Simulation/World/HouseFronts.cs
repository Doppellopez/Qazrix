using System;
using System.Collections.Generic;

namespace Qazrix.Simulation.World
{
    /// <summary>Un trozo de pared que da a la calle: de A a B (el edificio queda a la izquierda).</summary>
    public struct FrontPiece
    {
        public Vec2 A, B;
        public BuildingPart Part;

        public double Length => Math.Sqrt((B.X - A.X) * (B.X - A.X) + (B.Z - A.Z) * (B.Z - A.Z));
    }

    /// <summary>Una casa: los trozos de frente que ocupa, en orden.</summary>
    public sealed class HouseFront
    {
        public readonly List<FrontPiece> Pieces = new List<FrontPiece>();
        public double Length;
    }

    /// <summary>
    /// Reparte los frentes del caserío (los volúmenes del LiDAR, sin puertas ni ventanas) en casas humildes de 7 a 12 m de
    /// fachada. Solo mira qué paredes dan a un sitio libre y las encadena; no cambia la geometría de los edificios.
    /// </summary>
    public static class HouseFronts
    {
        public const double MinLength = 7.0, TargetLength = 9.5, MaxLength = 12.0;
        private const double Step = 0.25, Outside = 0.35, Join = 0.7;

        public static List<HouseFront> Build(List<BuildingPart> buildings, Func<double, double, bool> occupied, int seed = 1229)
            => Build(Edges(buildings), occupied, seed);

        /// <summary>Igual, partiendo de las paredes ya conocidas (de A a B, con el edificio a la izquierda).</summary>
        public static List<HouseFront> Build(List<FrontPiece> walls, Func<double, double, bool> occupied, int seed = 1229)
        {
            var random = new Random(seed);
            var houses = new List<HouseFront>();
            foreach (List<FrontPiece> chain in Chains(Exposed(walls, occupied))) Cut(chain, random, houses);
            return houses;
        }

        /// <summary>Los tramos de contorno con sitio libre delante.</summary>
        public static List<FrontPiece> Exposed(List<BuildingPart> buildings, Func<double, double, bool> occupied)
            => Exposed(Edges(buildings), occupied);

        private static List<FrontPiece> Edges(List<BuildingPart> buildings)
        {
            var edges = new List<FrontPiece>();
            foreach (BuildingPart part in buildings)
                foreach (Vec2[] loop in part.Loops)
                    for (int i = 0; i < loop.Length; i++)
                        edges.Add(new FrontPiece { A = loop[i], B = loop[(i + 1) % loop.Length], Part = part });
            return edges;
        }

        private static List<FrontPiece> Exposed(List<FrontPiece> walls, Func<double, double, bool> occupied)
        {
            var pieces = new List<FrontPiece>();
            foreach (FrontPiece wall in walls)
                    {
                        Vec2 a = wall.A, b = wall.B;
                        BuildingPart part = wall.Part;
                        double dx = b.X - a.X, dz = b.Z - a.Z, length = Math.Sqrt(dx * dx + dz * dz);
                        if (length < 0.05) continue;
                        double nx = dz / length, nz = -dx / length;
                        int samples = Math.Max(1, (int)Math.Ceiling(length / Step));
                        int from = -1;
                        for (int k = 0; k <= samples; k++)
                        {
                            bool free = false;
                            if (k < samples)
                            {
                                double t = (k + 0.5) / samples;
                                free = !occupied(a.X + dx * t + nx * Outside, a.Z + dz * t + nz * Outside);
                            }
                            if (free && from < 0) from = k;
                            if (free || from < 0) continue;
                            double t0 = (double)from / samples, t1 = (double)k / samples;
                            pieces.Add(new FrontPiece { A = new Vec2(a.X + dx * t0, a.Z + dz * t0), B = new Vec2(a.X + dx * t1, a.Z + dz * t1), Part = part });
                            from = -1;
                        }
                    }
            return pieces;
        }

        /// <summary>Encadena los tramos que se tocan (el final de uno con el principio del siguiente).</summary>
        private static IEnumerable<List<FrontPiece>> Chains(List<FrontPiece> pieces)
        {
            var starts = new Dictionary<(int, int), List<int>>();
            (int, int) Cell(Vec2 p) => ((int)Math.Floor(p.X), (int)Math.Floor(p.Z));
            for (int i = 0; i < pieces.Count; i++)
            {
                if (!starts.TryGetValue(Cell(pieces[i].A), out List<int> list)) starts[Cell(pieces[i].A)] = list = new List<int>();
                list.Add(i);
            }

            var next = new int[pieces.Count];
            var hasPrevious = new bool[pieces.Count];
            for (int i = 0; i < pieces.Count; i++)
            {
                next[i] = -1;
                Vec2 end = pieces[i].B;
                (int cx, int cz) = Cell(end);
                double best = Join * Join;
                for (int x = cx - 1; x <= cx + 1; x++)
                    for (int z = cz - 1; z <= cz + 1; z++)
                    {
                        if (!starts.TryGetValue((x, z), out List<int> list)) continue;
                        foreach (int j in list)
                        {
                            if (j == i || hasPrevious[j]) continue;
                            double d = (pieces[j].A.X - end.X) * (pieces[j].A.X - end.X) + (pieces[j].A.Z - end.Z) * (pieces[j].A.Z - end.Z);
                            if (d > best) continue;
                            best = d;
                            next[i] = j;
                        }
                    }
                if (next[i] >= 0) hasPrevious[next[i]] = true;
            }

            var used = new bool[pieces.Count];
            // primero las cadenas abiertas, desde su principio; lo que quede son anillos
            for (int pass = 0; pass < 2; pass++)
                for (int i = 0; i < pieces.Count; i++)
                {
                    if (used[i] || (pass == 0 && hasPrevious[i])) continue;
                    var chain = new List<FrontPiece>();
                    for (int j = i; j >= 0 && !used[j]; j = next[j])
                    {
                        used[j] = true;
                        chain.Add(pieces[j]);
                    }
                    yield return chain;
                }
        }

        /// <summary>Cuántas casas caben en un frente de esa longitud.</summary>
        public static int Count(double length)
        {
            int n = Math.Max(1, (int)Math.Round(length / TargetLength));
            return Math.Max(n, (int)Math.Ceiling(length / MaxLength - 1e-6));
        }

        private static void Cut(List<FrontPiece> chain, Random random, List<HouseFront> houses)
        {
            double total = 0.0;
            foreach (FrontPiece p in chain) total += p.Length;
            if (total < 2.0) return; // un resalte suelto no es una casa
            int n = Count(total);
            double even = total / n;
            // cada medianera se mueve un poco, sin que ninguna casa se salga de 7 a 12 m
            double slack = Math.Max(0.0, Math.Min(even - MinLength, MaxLength - even)) * 0.5;
            var cuts = new double[n];
            for (int i = 0; i < n - 1; i++) cuts[i] = even * (i + 1) + (random.NextDouble() * 2.0 - 1.0) * slack;
            cuts[n - 1] = total;

            var house = new HouseFront();
            double walked = 0.0;
            int index = 0;
            foreach (FrontPiece piece in chain)
            {
                FrontPiece rest = piece;
                while (index < n - 1 && walked + rest.Length > cuts[index] + 1e-6)
                {
                    double t = (cuts[index] - walked) / rest.Length;
                    var mid = new Vec2(rest.A.X + (rest.B.X - rest.A.X) * t, rest.A.Z + (rest.B.Z - rest.A.Z) * t);
                    Add(house, new FrontPiece { A = rest.A, B = mid, Part = rest.Part });
                    houses.Add(house);
                    house = new HouseFront();
                    walked = cuts[index++];
                    rest.A = mid;
                }
                Add(house, rest);
                walked += rest.Length;
            }
            if (house.Pieces.Count > 0) houses.Add(house);
        }

        private static void Add(HouseFront house, FrontPiece piece)
        {
            double length = piece.Length;
            if (length < 1e-4) return;
            house.Pieces.Add(piece);
            house.Length += length;
        }
    }
}
