using System;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Material `Ciudad_Tapial` de las torres de tierra apisonada (Horno, Yerba, Pozos y Mochada). La textura se genera por
    /// código (GEN-008, producción propia): 24 m de lado, tongadas de 85 cm, manchas y grano; colores mirados a ojo en fotos,
    /// sin copiar píxeles.
    /// </summary>
    public static class TapialMaterial
    {
        public const string Folder = "Assets/_Qazrix/Art/Environment/Generated";
        public const string TexturePath = Folder + "/ciudad_tapial.png";
        public const string MaterialName = "Ciudad_Tapial";

        private const int Size = 2048;
        private const float Metres = 24f, Lift = Metres / 28f;

        public static Material Ensure()
        {
            Directory.CreateDirectory(Folder);
            var pixels = new Color[Size * Size];
            var earth = new Color(0.70f, 0.47f, 0.29f);
            var pale = new Color(0.76f, 0.56f, 0.38f);
            var dark = new Color(0.58f, 0.39f, 0.25f);
            for (int y = 0; y < Size; y++)
            {
                float v = (y + 0.5f) / Size;
                for (int x = 0; x < Size; x++)
                {
                    float u = (x + 0.5f) / Size;
                    // Parches de enlucido perdido (claros) y veladuras oscuras, más estiradas en horizontal.
                    float patch = Noise(u, v, 11, 11, 1) * 0.65f + Noise(u, v, 41, 41, 2) * 0.35f;
                    float stain = Noise(u, v, 9, 37, 3);
                    Color c = Color.Lerp(earth, pale, Mathf.SmoothStep(0f, 1f, (patch - 0.52f) * 5f));
                    c = Color.Lerp(c, dark, Mathf.Clamp01((stain - 0.6f) * 2.5f));
                    // Junta entre tongadas, algo irregular.
                    float height = v * Metres + (Noise(u, v, 60, 60, 4) - 0.5f) * 0.12f;
                    float joint = Mathf.Abs(Mathf.Repeat(height, Lift) - Lift * 0.5f);
                    float shade = joint > Lift * 0.5f - 0.025f ? 0.82f : 1f;
                    shade *= 0.88f + 0.16f * Noise(u, v, 180, 180, 5) + 0.12f * Noise(u, v, 700, 700, 6);
                    pixels[y * Size + x] = new Color(c.r * shade, c.g * shade, c.b * shade);
                }
            }

            var generated = new Texture2D(Size, Size, TextureFormat.RGB24, false);
            generated.SetPixels(pixels);
            generated.Apply();
            File.WriteAllBytes(TexturePath, generated.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(generated);

            AssetDatabase.ImportAsset(TexturePath, ImportAssetOptions.ForceUpdate);
            var importer = (TextureImporter)AssetImporter.GetAtPath(TexturePath);
            if (importer.anisoLevel < 8)
            {
                importer.anisoLevel = 8;
                importer.SaveAndReimport();
            }

            Material material = PrototypeSceneBuilder.GetOrCreateMaterial(MaterialName, Color.white);
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturePath);
            foreach (string property in new[] { "_BaseMap", "_MainTex" })
                if (material.HasProperty(property)) material.SetTexture(property, texture);
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", Color.white);
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", 0.04f);
            EditorUtility.SetDirty(material);
            Debug.Log($"[Qazrix] Textura de tapial generada ({TexturePath}, GEN-008)");
            return material;
        }

        /// <summary>Ruido de valor que se repite sin costura: fx × fy celdas en toda la textura.</summary>
        private static float Noise(float u, float v, int fx, int fy, int seed)
        {
            float x = u * fx, y = v * fy;
            int x0 = (int)Math.Floor(x), y0 = (int)Math.Floor(y);
            float tx = Mathf.SmoothStep(0f, 1f, x - x0), ty = Mathf.SmoothStep(0f, 1f, y - y0);
            float Cell(int i, int j)
            {
                unchecked
                {
                    uint h = (uint)(((i % fx + fx) % fx) * 374761393 + ((j % fy + fy) % fy) * 668265263 + seed * 1442695041);
                    h = (h ^ (h >> 13)) * 1274126177u;
                    return (h ^ (h >> 16)) / (float)uint.MaxValue;
                }
            }
            return Mathf.Lerp(Mathf.Lerp(Cell(x0, y0), Cell(x0 + 1, y0), tx), Mathf.Lerp(Cell(x0, y0 + 1), Cell(x0 + 1, y0 + 1), tx), ty);
        }
    }
}
