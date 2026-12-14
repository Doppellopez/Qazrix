using UnityEngine;

namespace Qazrix.World
{
    /// <summary>
    /// Marca una superficie escalable que no es un edificio de <see cref="CityBlocks"/> (los monumentos de las zonas detalladas).
    /// La trepada (PlayerWallClimb) la reconoce por este componente en los padres del collider golpeado.
    /// </summary>
    public sealed class ClimbableSurface : MonoBehaviour
    {
    }
}
