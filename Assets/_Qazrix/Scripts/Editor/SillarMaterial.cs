using System.IO;
using UnityEditor;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Material `Ciudad_Sillar` del basamento romano de la muralla. La textura se genera por código (GEN-009, producción
    /// propia): 24 m de lado, hiladas de 55 cm, sillares de granito de 80 a 160 cm con juntas hundidas.
    /// </summary>
    public static class SillarMaterial
    {
        private const string Folder = "Assets/_Qazrix/Art/Environment/Generated";
        private const string TexturePath = Folder + "/ciudad_sillar.png";
        private const int Size = 2048, Courses = 44;
        private const float Metres = 24f;

        public static Material Ensure()
        {
            Directory.CreateDirectory(Folder);
            var pixels = new Color[Size * Size];
            var random = new System.Random(1229);
            float course = Metres / Courses, perPixel = Metres / Size;
            var joints = new float[Courses][];
            var tones = new float[Courses][];
            for (int row = 0; row < Courses; row++)
            {
                var list = new System.Collections.Generic.List<float> { 0f };
                float at = 0f;
                while (true)
                {
                    at += 0.8f + 0.8f * (float)random.NextDouble();
                    if (at > Metres - 0.8f) break;
                    list.Add(at);
                }
                joints[row] = list.ToArray();
                tones[row] = new float[list.Count];
                for (int i = 0; i < list.Count; i++) tones[row][i] = (float)random.NextDouble();
            }

            var cold = new Color(0.56f, 0.54f, 0.49f);
            var warm = new Color(0.68f, 0.60f, 0.47f);
            for (int y = 0; y < Size; y++)
            {
                float height = (y + 0.5f) * perPixel;
                int row = Mathf.Min(Courses - 1, (int)(height / course));
                float inRow = height - row * course;
                int block = 0;
                for (int x = 0; x < Size; x++)
                {
                    float along = (x + 0.5f) * perPixel;
                    while (block + 1 < joints[row].Length && along >= joints[row][block + 1]) block++;
                    float end = block + 1 < joints[row].Length ? joints[row][block + 1] : Metres;
                    float edge = Mathf.Min(Mathf.Min(inRow, course - inRow), Mathf.Min(along - joints[row][block], end - along));
                    float grain = Mathf.PerlinNoise(along * 9f, height * 9f) * 0.2f + Mathf.PerlinNoise(along * 37f, height * 37f) * 0.16f;
                    Color c = Color.Lerp(cold, warm, tones[row][block]);
                    float shade = 0.82f + grain;
                    if (edge < 0.022f) shade *= 0.55f;                  // junta
                    else if (edge < 0.07f) shade *= 0.88f;              // arista gastada
                    pixels[y * Size + x] = new Color(c.r * shade, c.g * shade, c.b * shade);
                }
            }

            var generated = new Texture2D(Size, Size, TextureFormat.RGB24, false);
            generated.SetPixels(pixels);
            generated.Apply();
            File.WriteAllBytes(TexturePath, generated.EncodeToPNG());
            Object.DestroyImmediate(generated);

            AssetDatabase.ImportAsset(TexturePath, ImportAssetOptions.ForceUpdate);
            var importer = (TextureImporter)AssetImporter.GetAtPath(TexturePath);
            if (importer.anisoLevel < 8)
            {
                importer.anisoLevel = 8;
                importer.SaveAndReimport();
            }

            Material material = PrototypeSceneBuilder.GetOrCreateMaterial("Ciudad_Sillar", Color.white);
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturePath);
            foreach (string property in new[] { "_BaseMap", "_MainTex" })
                if (material.HasProperty(property)) material.SetTexture(property, texture);
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", Color.white);
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", 0.05f);
            EditorUtility.SetDirty(material);
            Debug.Log($"[Qazrix] Textura de sillar generada ({TexturePath}, GEN-009)");
            return material;
        }
    }
}
