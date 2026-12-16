using Qazrix.Prototype;
using UnityEngine;

namespace Qazrix.Gameplay
{
    /// <summary>
    /// Un extremo del pasadizo: una trampilla o una escalera. Con la tecla de interactuar se hace un fundido a negro y el jugador
    /// aparece en el otro extremo, mirando hacia donde sigue el camino.
    /// </summary>
    public sealed class PassageStairs : Interactable
    {
        private Vector3 _destination;
        private Quaternion _facing = Quaternion.identity;
        private PassageStairs _other;
        private string _checkpoint = string.Empty;

        /// <summary>Hacia dónde lleva (para pruebas).</summary>
        public Vector3 Destination => _destination;

        /// <summary>Nombre del punto de reaparición que fija al llegar (vacío: no cambia el que tenía).</summary>
        public string Checkpoint => _checkpoint;

        public void Configure(string prompt, Vector3 destination, Quaternion facing, string checkpoint = null)
        {
            SetPrompt(prompt);
            _destination = destination;
            _facing = facing;
            _checkpoint = checkpoint ?? string.Empty;
        }

        public override bool CanInteract => base.CanInteract && !ScreenFade.Instance.Busy;

        public override void Interact(PlayerInteractor actor)
        {
            PrototypePlayerController body = actor != null ? actor.GetComponent<PrototypePlayerController>() : null;
            if (body == null) return;
            ScreenFade.Run(() =>
            {
                body.TeleportTo(_destination, _facing);
                // Al llegar al otro extremo, si el jugador muere reaparece aquí y no al principio del juego.
                if (_checkpoint.Length > 0) body.SetCheckpoint(_destination, _facing, _checkpoint);
            });
        }
    }
}
