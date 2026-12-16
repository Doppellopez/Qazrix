using UnityEngine;

namespace Qazrix.Gameplay
{
    /// <summary>
    /// Llama de antorcha que se mueve: la esfera de la llama crece y se encoge y se ladea un poco, con ruido suave (cada
    /// antorcha con su propia fase). La luz depende de la llama: va pegada a ella y su intensidad, su alcance y su color
    /// salen de la altura que tiene la llama en cada momento (llama alta: más luz y más amarilla; baja: menos y más rojiza).
    /// </summary>
    public sealed class TorchFlicker : MonoBehaviour
    {
        [SerializeField] private Light _light;
        [SerializeField] private float _speed = 7f;

        public Light Light => _light;

        private Vector3 _baseScale;
        private Vector3 _basePosition;
        private float _baseIntensity;
        private float _baseRange;
        private Color _baseColor;
        private float _phase;

        /// <summary>Cuánta luz da una llama a su altura normal, y cuánta a la más baja y a la más alta.</summary>
        public const float LowLight = 0.6f, HighLight = 1.3f;
        private static readonly Color Ember = new Color(1f, 0.45f, 0.18f), Bright = new Color(1f, 0.82f, 0.5f);

        /// <summary>Luz que parpadea con la llama (puede ser nula: entonces solo se mueve la llama).</summary>
        public void Bind(Light light)
        {
            _light = light;
            Remember();
        }

        private void Remember()
        {
            if (_light == null) return;
            _baseIntensity = _light.intensity;
            _baseRange = _light.range;
            _baseColor = _light.color;
        }

        private void Awake()
        {
            _baseScale = transform.localScale;
            _basePosition = transform.localPosition;
            _phase = Random.value * 100f;
            Remember();
        }

        private void Update()
        {
            float t = Time.time * _speed + _phase;
            float tall = Mathf.PerlinNoise(t, 0.3f);                 // 0..1
            float sway = Mathf.PerlinNoise(t * 0.7f, 7.1f) - 0.5f;   // -0.5..0.5
            float sway2 = Mathf.PerlinNoise(t * 0.7f, 13.7f) - 0.5f;

            transform.localScale = new Vector3(_baseScale.x * (0.9f + 0.2f * (1f - tall)), _baseScale.y * (0.75f + 0.55f * tall), _baseScale.z * (0.9f + 0.2f * (1f - tall)));
            transform.localPosition = _basePosition + new Vector3(sway * 0.05f, (tall - 0.5f) * 0.05f, sway2 * 0.05f);
            if (_light == null) return;
            // La luz sigue a la llama y se mide por la altura que tiene ahora, no por el ruido: lo que ves es lo que alumbra.
            _light.transform.position = transform.position + Vector3.up * 0.15f;
            float height = Mathf.InverseLerp(0.75f, 1.3f, transform.localScale.y / _baseScale.y);   // 0 baja .. 1 alta
            float power = Mathf.Lerp(LowLight, HighLight, height);
            _light.intensity = _baseIntensity * power;
            _light.range = _baseRange * Mathf.Lerp(0.9f, 1.08f, height);
            _light.color = Color.Lerp(Color.Lerp(Ember, _baseColor, 0.5f), Color.Lerp(_baseColor, Bright, 0.5f), height);
        }
    }
}
