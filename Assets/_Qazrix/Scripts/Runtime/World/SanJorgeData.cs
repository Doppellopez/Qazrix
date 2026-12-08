using System;
using Qazrix.Simulation.World;
using UnityEngine;

namespace Qazrix.World
{
    /// <summary>Datos de <c>z01_san_jorge.json</c> (los escribe <c>Tools/Art/san_jorge/make_san_jorge.py</c>).</summary>
    [Serializable]
    public sealed class SanJorgeData
    {
        [Serializable] public sealed class RectData { public string name; public double x0, x1, y0, y1; }
        [Serializable] public sealed class CeilingData { public double x0, x1, y0, y1, top; }
        [Serializable] public sealed class RowData { public int y; public int[] runs; }
        [Serializable] public sealed class PavingData { public double cell; public int x0, y0; public RowData[] rows; }

        public double localX, localZ, terraceY, yawDegrees, plazaBelowTerrace;
        public RectData[] clearRects;
        public CeilingData[] ceilings;
        public PavingData paving;

        public static SanJorgeData Parse(string json)
        {
            var data = JsonUtility.FromJson<SanJorgeData>(json);
            if (data == null || data.paving == null || data.clearRects == null)
                throw new InvalidOperationException("z01_san_jorge.json está incompleto.");
            return data;
        }

        /// <summary>Cota máxima (0 = terraza) que puede tener el terreno en un punto del modelo; infinito si no hay pieza cerca.</summary>
        public double CeilingAt(double x, double y, double reach)
        {
            double ceiling = double.PositiveInfinity;
            if (ceilings == null) return ceiling;
            foreach (CeilingData c in ceilings)
            {
                double dx = Math.Max(0.0, Math.Max(c.x0 - x, x - c.x1)), dy = Math.Max(0.0, Math.Max(c.y0 - y, y - c.y1));
                if (dx * dx + dy * dy <= reach * reach) ceiling = Math.Min(ceiling, c.top);
            }
            return ceiling;
        }

        public SanJorgeArea ToArea()
        {
            var rects = new double[clearRects.Length * 4];
            for (int i = 0; i < clearRects.Length; i++)
            {
                rects[i * 4] = clearRects[i].x0;
                rects[i * 4 + 1] = clearRects[i].x1;
                rects[i * 4 + 2] = clearRects[i].y0;
                rects[i * 4 + 3] = clearRects[i].y1;
            }

            int width = 0, height = 0;
            foreach (RowData row in paving.rows)
            {
                if (row.y + 1 > height) height = row.y + 1;
                for (int k = 1; k < row.runs.Length; k += 2) if (row.runs[k] + 1 > width) width = row.runs[k] + 1;
            }
            var pave = new bool[height, width];
            foreach (RowData row in paving.rows)
                for (int k = 0; k + 1 < row.runs.Length; k += 2)
                    for (int x = row.runs[k]; x <= row.runs[k + 1]; x++) pave[row.y, x] = true;
            return new SanJorgeArea(localX, localZ, yawDegrees, rects, paving.cell, paving.x0, paving.y0, pave);
        }
    }
}
