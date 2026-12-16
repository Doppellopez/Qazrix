using System.Linq;
using Qazrix.Prototype;
using UnityEditor;
using UnityEngine;

namespace Qazrix.EditorTools
{
    /// <summary>Viste al jugador con el caballero de San Jorge (Tools/Art/caballero_san_jorge) y deja oculto el modelo anterior.</summary>
    public static class CaballeroJugadorBuilder
    {
        private const string Folder = "Assets/_Qazrix/Art/Characters/CaballeroSanJorge/";
        private const float Scale = 0.96f; // 1,88 m con la capucha: a la altura de la cápsula del jugador (1,8 m)

        public static void Attach(PrototypePlayerController player)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Folder + "Caballero_SanJorge.prefab");
            var clips = AssetDatabase.LoadAllAssetsAtPath(Folder + "Caballero_SanJorge_Incognito.fbx").OfType<AnimationClip>().ToDictionary(c => c.name);
            var hidden = player.GetComponentInChildren<CharacterWalkAnimator>().transform;

            var knight = (GameObject)PrefabUtility.InstantiatePrefab(prefab, player.transform);
            knight.transform.localPosition = Vector3.zero;
            knight.transform.localRotation = Quaternion.identity;
            knight.transform.localScale = Vector3.one * Scale;
            foreach (var skin in knight.GetComponentsInChildren<SkinnedMeshRenderer>()) skin.updateWhenOffscreen = true;
            knight.AddComponent<CaballeroJugador>().Configure(
                new[] { "Andar", "Correr", "Saltar", "Agacharse", "Escalar", "Morir" }.Select(n => clips[n]).ToArray(), hidden);
            foreach (Renderer r in hidden.GetComponentsInChildren<Renderer>(true)) r.enabled = false;
            EditorUtility.SetDirty(player.gameObject);
        }
    }
}
