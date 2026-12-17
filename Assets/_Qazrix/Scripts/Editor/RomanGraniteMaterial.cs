using System.IO;
using UnityEditor;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Material `Ciudad_Sillar_Romano` del basamento de la muralla: sillares grandes de granito, en hiladas de 55 cm.
    /// La textura se genera por código (producción propia): 24 m de lado, sin copiar píxeles de ninguna foto.
    /// </summary>
    public static class RomanGraniteMaterial
    {
        public const string TexturePath = TapialMaterial.Folder + "/ciudad_sillar_romano.png";
        public const string MaterialName = "Ciudad_Sillar_Romano";

        private const int Size = 2048;
        private const float Metres = 24f, Course = 0.55f, Joint = 0.025f;

        public static Material Ensure()
        {
            Directory.CreateDirectory(TapialMaterial.Folder);
            var pixels = new Color[Size * Size];
            var random = new System.Random(1229);
            var mortar = new Color(0.30f, 0.27f, 0.22f);
            int courses = Mathf.RoundToInt(Metres / Course);

            // Cada hilada: sus juntas verticales (en metros) y el tono de cada sillar.
            var cuts = new float[courses][];
            var tones = new Color[courses][];
            for (int c = 0; c < courses; c++)
            {
                var list = new System.Collections.Generic.List<float> { 0f };
                while (list[list.Count - 1] < Metres - 1.7f) list.Add(list[list.Count - 1] + 0.75f + (float)random.NextDouble() * 0.9f);
                list.Add(Metres);
                cuts[c] = list.ToArray();
                tones[c] = new Color[list.Count - 1];
                for (int i = 0; i < tones[c].Length; i++)
                {
                    float light = 0.50f + (float)random.NextDouble() * 0.20f, warm = (float)random.NextDouble() * 0.07f;
                    tones[c][i] = new Color(light + warm, light + warm * 0.5f, light - 0.02f);
                }
            }

            for (int y = 0; y < Size; y++)
            {
                float height = (y + 0.5f) / Size * Metres;
                int course = Mathf.Min(courses - 1, (int)(height / (Metres / courses)));
                float inCourse = height - course * (Metres / courses);
                int block = 0;
                for (int x = 0; x < Size; x++)
                {
                    float along = (x + 0.5f) / Size * Metres;
                    while (along > cuts[course][block + 1]) block++;
                    // Distancia al borde del sillar, con el canto algo mellado.
                    float chip = (Mathf.PerlinNoise(x * 0.11f, y * 0.11f) - 0.5f) * 0.05f;
                    float edge = Mathf.Min(Mathf.Min(inCourse, Metres / courses - inCourse),
                        Mathf.Min(along - cuts[course][block], cuts[course][block + 1] - along)) + chip;
                    Color color = mortar;
                    if (edge > Joint)
                    {
                        // Grano del granito: motas de mica oscura y feldespato claro, y manchas anchas.
                        float grain = (float)random.NextDouble();
                        float shade = 0.90f + 0.20f * Mathf.PerlinNoise(x * 0.035f, y * 0.035f) + 0.10f * (Mathf.PerlinNoise(x * 0.3f, y * 0.3f) - 0.5f);
                        if (grain < 0.07f) shade *= 0.62f;
                        else if (grain > 0.95f) shade *= 1.22f;
                        shade *= Mathf.Lerp(0.78f, 1f, Mathf.Clamp01((edge - Joint) / 0.06f));   // canto redondeado
                        color = tones[course][block] * shade;
                        color.a = 1f;
                    }
                    pixels[y * Size + x] = color;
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
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", 0.06f);
            EditorUtility.SetDirty(material);
            return material;
        }
    }
}
