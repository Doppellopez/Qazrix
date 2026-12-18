using UnityEngine;

namespace Qazrix.Prototype
{
    /// <summary>
    /// Brújula del juego, en la esquina inferior izquierda: una rosa que gira con la cámara para que el norte (+Z, como en el mapa)
    /// quede siempre en su sitio, con N, E, S y O en pie y una marca fija arriba que señala hacia dónde se mira. Es solo un
    /// dibujo: no recoge toques ni teclas.
    /// </summary>
    public static class CompassDial
    {
        public const float Margin = 16f;
        public static readonly string[] Letters = { "N", "E", "S", "O" };

        /// <summary>Rumbo (grados, 0 = norte, 90 = este) de un vector horizontal del mundo.</summary>
        public static float Heading(Vector3 forward)
        {
            float degrees = Mathf.Atan2(forward.x, forward.z) * Mathf.Rad2Deg;
            return (degrees % 360f + 360f) % 360f;
        }

        /// <summary>Radio de la brújula en una pantalla de esa altura.</summary>
        public static float Radius(float screenHeight) => Mathf.Clamp(screenHeight * 0.075f, 44f, 90f);

        /// <summary>Centro de la brújula (y hacia abajo): pegada a la esquina inferior izquierda.</summary>
        public static Vector2 Centre(float screenHeight)
        {
            float r = Radius(screenHeight);
            return new Vector2(Margin + r, screenHeight - Margin - r);
        }

        /// <summary>Dónde cae, respecto al centro y con la y hacia abajo, el rumbo <paramref name="bearing"/> cuando se mira hacia <paramref name="heading"/>.</summary>
        public static Vector2 Offset(float bearing, float heading, float radius)
        {
            float angle = (bearing - heading) * Mathf.Deg2Rad;
            return new Vector2(Mathf.Sin(angle), -Mathf.Cos(angle)) * radius;
        }

        private static Texture2D _rose, _mark;
        private static GUIStyle _letter;

        public static void Draw(float heading)
        {
            float height = Screen.height;
            float radius = Radius(height);
            Vector2 centre = Centre(height);
            if (_rose == null) _rose = MakeRose();
            if (_mark == null) _mark = MakeMark();
            var square = new Rect(centre.x - radius, centre.y - radius, radius * 2f, radius * 2f);

            Matrix4x4 saved = GUI.matrix;
            GUIUtility.RotateAroundPivot(-heading, centre);
            GUI.DrawTexture(square, _rose);
            GUI.matrix = saved;

            float mark = radius * 0.2f;
            GUI.DrawTexture(new Rect(centre.x - mark, centre.y - radius - mark * 0.35f, mark * 2f, mark), _mark); // hacia dónde se mira

            if (_letter == null) _letter = new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontStyle = FontStyle.Bold };
            _letter.fontSize = Mathf.RoundToInt(radius * 0.3f);
            for (int i = 0; i < Letters.Length; i++)
            {
                Vector2 at = centre + Offset(i * 90f, heading, radius * 0.74f);
                var box = new Rect(at.x - radius * 0.3f, at.y - radius * 0.3f, radius * 0.6f, radius * 0.6f);
                _letter.normal.textColor = new Color(0f, 0f, 0f, 0.85f);
                GUI.Label(new Rect(box.x + 1f, box.y + 1f, box.width, box.height), Letters[i], _letter);
                _letter.normal.textColor = i == 0 ? new Color(1f, 0.35f, 0.28f) : new Color(0.95f, 0.92f, 0.82f);
                GUI.Label(box, Letters[i], _letter);
            }
        }

        // ---- texturas, dibujadas una vez con bordes suaves ----

        private const int Size = 256;

        private static Texture2D MakeRose()
        {
            var pixels = new Color[Size * Size];
            float half = Size * 0.5f;
            for (int y = 0; y < Size; y++)
                for (int x = 0; x < Size; x++)
                {
                    // coordenadas de -1 a 1, con y hacia arriba (la fila 0 de la textura es la de abajo)
                    Vector2 p = new Vector2((x + 0.5f - half) / half, (y + 0.5f - half) / half);
                    pixels[y * Size + x] = RosePixel(p);
                }
            return Build(pixels);
        }

        private static Color RosePixel(Vector2 p)
        {
            float r = p.magnitude;
            float edge = 1f / Size * 2f;
            float disc = Mathf.Clamp01((0.985f - r) / edge);
            if (disc <= 0f) return Color.clear;
            Color colour = new Color(0.05f, 0.05f, 0.06f, 0.55f);
            float ring = Mathf.Clamp01(1f - Mathf.Abs(r - 0.955f) / 0.022f);
            colour = Over(colour, new Color(0.93f, 0.86f, 0.66f, 0.95f * ring));

            // marcas cada 45°: más largas en los cuatro puntos cardinales
            float bearing = (Mathf.Atan2(p.x, p.y) * Mathf.Rad2Deg + 360f) % 360f;
            float step = bearing % 45f;
            float away = Mathf.Min(step, 45f - step) * Mathf.Deg2Rad * r; // distancia lateral a la marca
            bool cardinal = Mathf.Min(bearing % 90f, 90f - bearing % 90f) < 4f;
            if (r > (cardinal ? 0.86f : 0.9f) && r < 0.935f && away < 0.018f) colour = Over(colour, new Color(0.93f, 0.86f, 0.66f, 0.9f));

            // la aguja: rombo largo, rojo hacia el norte y claro hacia el sur
            float width = 0.16f * (1f - Mathf.Abs(p.y) / 0.5f);
            if (Mathf.Abs(p.y) < 0.5f && Mathf.Abs(p.x) < width)
                colour = Over(colour, p.y > 0f ? new Color(0.82f, 0.16f, 0.12f, 1f) : new Color(0.92f, 0.9f, 0.82f, 1f));
            if (r < 0.035f) colour = Over(colour, new Color(0.15f, 0.12f, 0.08f, 1f));
            colour.a *= disc;
            return colour;
        }

        private static Texture2D MakeMark()
        {
            const int w = 64, h = 32;
            var pixels = new Color[w * h];
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    // triángulo con la punta hacia abajo (fila 0 = abajo)
                    float t = (y + 0.5f) / h;                 // 0 punta, 1 base
                    float reach = t * 0.5f * w;
                    float inside = Mathf.Clamp01(reach - Mathf.Abs(x + 0.5f - w * 0.5f) + 0.5f);
                    pixels[y * w + x] = new Color(0.98f, 0.95f, 0.85f, inside);
                }
            var texture = new Texture2D(w, h, TextureFormat.RGBA32, false) { hideFlags = HideFlags.HideAndDontSave, filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            texture.SetPixels(pixels);
            texture.Apply();
            return texture;
        }

        private static Texture2D Build(Color[] pixels)
        {
            var texture = new Texture2D(Size, Size, TextureFormat.RGBA32, true) { hideFlags = HideFlags.HideAndDontSave, filterMode = FilterMode.Trilinear, wrapMode = TextureWrapMode.Clamp };
            texture.SetPixels(pixels);
            texture.Apply();
            return texture;
        }

        private static Color Over(Color below, Color above)
        {
            float a = above.a + below.a * (1f - above.a);
            if (a <= 0f) return Color.clear;
            Color c = (above * above.a + below * below.a * (1f - above.a)) / a;
            c.a = a;
            return c;
        }
    }
}
