using System;
using System.IO;
using System.Linq;
using Qazrix.Gameplay;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Qazrix.EditorTools
{
    /// <summary>
    /// Pone a Zahra (modelo con esqueleto) en el lugar de la mujer de primitivas que entrega la llave. El maniquí sigue en la escena, oculto:
    /// lleva la animación y <see cref="ZahraModel"/> la copia. Crea también los materiales URP y el prefab de la llave de hierro.
    /// </summary>
    public static class ZahraContactBuilder
    {
        private const string Folder = "Assets/_Qazrix/Art/Characters/Zahra";
        private const string ModelPath = Folder + "/Zahra.fbx";
        private const string KeyModelPath = Folder + "/Llave_Mansabora.fbx";
        private const string KeyPrefabPath = "Assets/Resources/" + KeyProp.PrefabResource + ".prefab";
        private const string ScenePath = "Assets/_Qazrix/Scenes/Z01/Z01_Relieve.unity";

        [MenuItem("Qazrix/Personajes/Poner a Zahra en Z01", priority = 60)]
        public static void ApplyFromMenu()
        {
            if (EditorApplication.isPlaying) { Debug.LogWarning("[Qazrix] Sal del modo Play antes de poner a Zahra."); return; }
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Apply();
        }

        /// <summary>-executeMethod Qazrix.EditorTools.ZahraContactBuilder.ApplyBatch</summary>
        public static void ApplyBatch()
        {
            int code = 0;
            try { Apply(); }
            catch (Exception e) { Debug.LogException(e); code = 1; }
            EditorApplication.Exit(code);
        }

        public static void Apply()
        {
            Scene scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            var contact = UnityEngine.Object.FindFirstObjectByType<ObjectiveContact>(FindObjectsInactive.Include);
            if (contact == null) throw new InvalidOperationException("Z01_Relieve no tiene a la mujer de la llave (ObjectiveContact).");
            Attach(contact);
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene)) throw new IOException("No se ha podido guardar " + ScenePath);
            Debug.Log("[Qazrix] Zahra ya entrega la llave en Z01_Relieve.");
        }

        /// <summary>Cuelga el modelo del contacto y oculta las primitivas. Se puede repetir: sustituye al que hubiera.</summary>
        public static void Attach(ObjectiveContact contact)
        {
            PrepareAssets();
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            if (prefab == null) throw new FileNotFoundException("Falta el modelo de Zahra", ModelPath);

            var body = (GameObject)PrefabUtility.InstantiatePrefab(prefab, contact.transform);
            body.name = ZahraModel.ObjectName;
            try { Validate(contact.transform, body); }
            catch { UnityEngine.Object.DestroyImmediate(body); throw; } // la escena se queda como estaba

            foreach (ZahraModel old in contact.GetComponentsInChildren<ZahraModel>(true)) UnityEngine.Object.DestroyImmediate(old.gameObject);
            foreach (SkinnedMeshRenderer skin in body.GetComponentsInChildren<SkinnedMeshRenderer>(true)) skin.updateWhenOffscreen = true;
            body.AddComponent<ZahraModel>();

            Transform mannequin = contact.transform.Find(ContactIdleAnimator.ModelName);
            foreach (MeshRenderer r in mannequin.GetComponentsInChildren<MeshRenderer>(true)) r.enabled = false;
            EditorUtility.SetDirty(contact.gameObject);
        }

        /// <summary>Tamaño y orientación esperados: si el FBX entrara girado o a otra escala, se para antes de tocar la escena.</summary>
        private static void Validate(Transform contact, GameObject body)
        {
            Transform Bone(string name) => body.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name.EndsWith(":" + name));
            Transform head = Bone("Head"), left = Bone("LeftArm"), toe = Bone("LeftToeBase"), foot = Bone("LeftFoot");
            if (head == null || left == null || toe == null || foot == null) throw new InvalidOperationException("Al modelo de Zahra le faltan huesos.");
            Vector3 h = contact.InverseTransformPoint(head.position), l = contact.InverseTransformPoint(left.position);
            Vector3 forward = contact.InverseTransformPoint(toe.position) - contact.InverseTransformPoint(foot.position);
            if (h.y < 1.3f || h.y > 1.65f) throw new InvalidOperationException($"La cabeza de Zahra queda a {h.y:0.00} m: escala de importación inesperada.");
            if (l.x > -0.05f || forward.z < 0.02f) throw new InvalidOperationException($"Zahra entra mal orientada (brazo izquierdo en x={l.x:0.00}, pie hacia z={forward.z:0.00}).");
        }

        // ---------- Importación y materiales ----------

        private static void PrepareAssets()
        {
            Texture("Zahra_Piel_Color", 4096); Texture("Zahra_Piel_Normal", 4096, normal: true); Texture("Zahra_Piel_MetalSuavidad", 2048, data: true);
            Texture("Zahra_Tunica_Color", 4096); Texture("Zahra_Tunica_Normal", 2048, normal: true); Texture("Zahra_Tunica_MetalSuavidad", 2048, data: true);
            Texture("Zahra_Velo_Color", 2048); Texture("Zahra_Velo_Normal", 2048, normal: true); Texture("Zahra_Velo_MetalSuavidad", 2048, data: true);
            Texture("Zahra_Fajin_Color", 2048); Texture("Zahra_Fajin_MetalSuavidad", 2048, data: true);
            Texture("Zahra_Ojo_Color", 1024); Texture("Zahra_Pelo_Color", 256);

            Material[] materials =
            {
                Lit("Zahra_Piel", Color.white, 1f, 0f, "Zahra_Piel_Color", "Zahra_Piel_Normal", "Zahra_Piel_MetalSuavidad"),
                TwoSided(Lit("Zahra_Tunica", Color.white, 1f, 0f, "Zahra_Tunica_Color", "Zahra_Tunica_Normal", "Zahra_Tunica_MetalSuavidad")),
                Sheer(TwoSided(Lit("Zahra_Velo", Color.white, 1f, 0f, "Zahra_Velo_Color", "Zahra_Velo_Normal", "Zahra_Velo_MetalSuavidad"))),
                TwoSided(Lit("Zahra_Fajin", Color.white, 1f, 0f, "Zahra_Fajin_Color", null, "Zahra_Fajin_MetalSuavidad")),
                Lit("Zahra_Ojo", Color.white, 0.92f, 0f, "Zahra_Ojo_Color"),
                TwoSided(Lit("Zahra_Pelo", Color.white, 0.42f, 0f, "Zahra_Pelo_Color")),
                TwoSided(Lit("Zahra_Cejas", new Color(0.23f, 0.17f, 0.13f), 0.35f, 0f)),
                TwoSided(Lit("Zahra_Pestanas", new Color(0.11f, 0.08f, 0.07f), 0.4f, 0f)),
                Lit("Zahra_Oro", new Color(0.92f, 0.75f, 0.44f), 0.72f, 1f),
                Lit("Zahra_Granate", new Color(0.48f, 0.05f, 0.11f), 0.94f, 0f),
                Lit("Zahra_Perla", new Color(0.90f, 0.87f, 0.83f), 0.78f, 0f),
                Lit("Zahra_Calzado", new Color(0.40f, 0.21f, 0.33f), 0.45f, 0f),
                TwoSided(Lit("Zahra_Lino", new Color(0.75f, 0.71f, 0.65f), 0.12f, 0f)),
                Lit("Llave_Hierro", new Color(0.58f, 0.55f, 0.51f), 0.58f, 0.95f)
            };

            Model(ModelPath, materials);
            Model(KeyModelPath, materials);
            KeyPrefab();
        }

        private static void Model(string path, Material[] materials)
        {
            if (!(AssetImporter.GetAtPath(path) is ModelImporter importer)) throw new FileNotFoundException("Falta el modelo", path);
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.importAnimation = false;
            importer.animationType = ModelImporterAnimationType.Generic;
            importer.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
            importer.optimizeGameObjects = false; // los huesos se mueven por código
            importer.importBlendShapes = true;
            importer.importBlendShapeNormals = ModelImporterNormals.Calculate;
            importer.importCameras = importer.importLights = false;
            importer.maxBonesPerVertex = 4;
            foreach (Material m in materials) importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), m.name), m);
            importer.SaveAndReimport();
        }

        private static void Texture(string name, int maxSize, bool normal = false, bool data = false)
        {
            string path = $"{Folder}/{name}.png";
            if (!(AssetImporter.GetAtPath(path) is TextureImporter importer)) throw new FileNotFoundException("Falta la textura", path);
            TextureImporterType type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            bool srgb = !normal && !data;
            if (importer.textureType == type && importer.sRGBTexture == srgb && importer.maxTextureSize == maxSize) return;
            importer.textureType = type;
            importer.sRGBTexture = srgb;
            importer.maxTextureSize = maxSize;
            importer.mipmapEnabled = true;
            importer.anisoLevel = 4;
            importer.SaveAndReimport();
        }

        private static Material Lit(string name, Color color, float smoothness, float metallic, string baseMap = null, string normalMap = null, string metalMap = null)
        {
            Texture2D Load(string file) => file == null ? null : AssetDatabase.LoadAssetAtPath<Texture2D>($"{Folder}/{file}.png");
            Material m = PrototypeSceneBuilder.GetOrCreateMaterial(name, color, Folder);
            m.SetFloat("_Smoothness", smoothness); // con mapa de metal, multiplica al canal alfa
            m.SetFloat("_Metallic", metallic);
            if (baseMap != null)
            {
                m.SetTexture("_BaseMap", Load(baseMap));
                if (m.HasProperty("_MainTex")) m.SetTexture("_MainTex", Load(baseMap));
            }
            if (normalMap != null)
            {
                m.SetTexture("_BumpMap", Load(normalMap));
                m.EnableKeyword("_NORMALMAP");
            }
            if (metalMap != null)
            {
                m.SetTexture("_MetallicGlossMap", Load(metalMap));
                m.EnableKeyword("_METALLICSPECGLOSSMAP");
            }
            EditorUtility.SetDirty(m);
            return m;
        }

        private static Material TwoSided(Material m)
        {
            m.SetFloat("_Cull", 0f);
            m.doubleSidedGI = true;
            return m;
        }

        /// <summary>Seda fina: transparente con la opacidad de la textura, pero escribiendo profundidad para que no se vean sus propias capas del revés.</summary>
        private static Material Sheer(Material m)
        {
            m.SetOverrideTag("RenderType", "Transparent");
            m.SetFloat("_Surface", 1f);
            m.SetFloat("_Blend", 0f);
            m.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            m.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (m.HasProperty("_SrcBlendAlpha")) m.SetFloat("_SrcBlendAlpha", 1f);
            if (m.HasProperty("_DstBlendAlpha")) m.SetFloat("_DstBlendAlpha", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (m.HasProperty("_BlendModePreserveSpecular")) m.SetFloat("_BlendModePreserveSpecular", 0f);
            m.SetFloat("_ZWrite", 1f);
            if (m.HasProperty("_ZWriteControl")) m.SetFloat("_ZWriteControl", 1f); // forzado: el inspector no lo deshace
            m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            m.DisableKeyword("_ALPHAPREMULTIPLY_ON");
            m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent;
            EditorUtility.SetDirty(m);
            return m;
        }

        private static void KeyPrefab()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(KeyPrefabPath));
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(KeyModelPath));
            try { PrefabUtility.SaveAsPrefabAsset(instance, KeyPrefabPath); }
            finally { UnityEngine.Object.DestroyImmediate(instance); }
        }
    }
}
