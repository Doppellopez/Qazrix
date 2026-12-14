using System;

namespace Qazrix.Simulation.World
{
    /// <summary>
    /// El recinto amurallado de Cáceres en 1229: el eje de la cortina (el anillo de plantas_plano.RING, en coordenadas de la
    /// V6) llevado a las de Z01 (x + 6, z - 102). Sirve para saber si un punto está dentro de la ciudad. Sin dependencias de Unity.
    /// </summary>
    public static class CityRing
    {
        // (x, y) de la V6; en Z01 son (x + 6, y - 102).
        private static readonly double[,] V6 =
        {
            { -91, -94 }, { -84, -70 }, { -69, -20 }, { -57, -2 }, { -39, 29 }, { -27, 49 }, { -17, 68 }, { 5, 103 }, { 25, 136 }, { 45, 168 }, { 58, 187 },
            { 72, 207 }, { 90.3, 220.5 }, { 106, 210.5 }, { 138.5, 190.3 }, { 177.8, 166.8 }, { 207, 144.4 }, { 223, 133 }, { 239, 119 }, { 237, 104 },
            { 229, 79 }, { 220, 52 }, { 212, 25 }, { 204, 0 }, { 201.5, -8 }, { 197, -16 }, { 194, -34 }, { 190.4, -47.4 }, { 186, -64 }, { 181.5, -78 },
            { 177, -94.5 }, { 171.4, -107 }, { 166, -119 }, { 161.3, -127 }, { 157, -138 }, { 150, -153 }, { 141, -162.5 }, { 110, -169 }, { 89, -170 },
            { 64, -171 }, { 43, -170 }, { 24, -167 }, { -6, -163.6 }, { -35, -160.5 }, { -60, -154.7 }, { -86.5, -147 }, { -99, -135 },
        };

        public const double OffsetX = 6, OffsetZ = -102;

        public static int Count => V6.GetLength(0);

        public static (double X, double Z) Point(int i) => (V6[i, 0] + OffsetX, V6[i, 1] + OffsetZ);

        /// <summary>¿Está el punto (x, z) de Z01 dentro del recinto, al menos a <paramref name="margin"/> metros de la muralla?</summary>
        public static bool Contains(double x, double z, double margin = 0.0)
        {
            bool inside = false;
            double nearest = double.MaxValue;
            int n = Count;
            for (int i = 0, j = n - 1; i < n; j = i++)
            {
                (double ax, double az) = Point(j);
                (double bx, double bz) = Point(i);
                if ((az > z) != (bz > z) && x < (bx - ax) * (z - az) / (bz - az) + ax) inside = !inside;
                nearest = Math.Min(nearest, DistanceToSegment(x, z, ax, az, bx, bz));
            }
            return inside && nearest >= margin;
        }

        private static double DistanceToSegment(double px, double pz, double ax, double az, double bx, double bz)
        {
            double dx = bx - ax, dz = bz - az, len2 = dx * dx + dz * dz;
            double t = len2 < 1e-12 ? 0 : Math.Max(0, Math.Min(1, ((px - ax) * dx + (pz - az) * dz) / len2));
            double cx = ax + t * dx - px, cz = az + t * dz - pz;
            return Math.Sqrt(cx * cx + cz * cz);
        }
    }
}
