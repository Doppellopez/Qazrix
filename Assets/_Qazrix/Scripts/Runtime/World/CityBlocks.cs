using System;
using System.Collections.Generic;
using Qazrix.Gameplay;
using Qazrix.Simulation.World;
using UnityEngine;
using UnityEngine.Rendering;

namespace Qazrix.World
{
    /// <summary>
    /// Volumetría de los edificios de una zona, levantada a partir de la rejilla de tejados que genera
    /// <c>Tools/GIS/make_city_blocks.py</c>. Las mallas se crean al activarse (en el editor y en el juego)
    /// y no se guardan en la escena: el repositorio solo lleva el archivo de datos, de 1 MB.
    /// La geometría la decide <see cref="BlockMesher"/>; aquí solo se convierte a mallas de Unity.
    /// </summary>
    [ExecuteAlways]
    public sealed class CityBlocks : MonoBehaviour
    {
        [Serializable]
        private sealed class Meta
        {
            public int columns;
            public int rows;
            public float cellSize;
            public string rowOrder;
            public float localWestX;
            public float localNorthZ;
        }

        [SerializeField] private TextAsset roofs;
        [SerializeField] private TextAsset meta;
        [SerializeField] private Terrain terrain;
        [SerializeField] private Material roofMaterial;
        [SerializeField] private Material wallMaterial;
        [SerializeField] private float sinkBelowGround = 1.5f; // el muro baja bajo el terreno para no dejar huecos en pendiente
        [SerializeField] private int chunkCells = 48;
        [SerializeField] private bool withColliders = true;
        // Salto de cota (m) que separa dos volúmenes pegados: cada edificio conserva su tejado y entre
        // ambos hay muro. En una escalinata es menor que la contrahuella.
        [SerializeField] private float roofStep = 0.5f;
        [SerializeField] private bool climbable = true;
        // Esquinas redondeadas: cuántas celdas se recortan en cada esquina saliente (0 = esquinas rectas).
        // Se aplica a la rejilla antes de levantar nada, así que muros, colisiones, ventanas y la
        // navegación ven el mismo edificio redondeado.
        [SerializeField, Range(0, Qazrix.Simulation.World.CornerRounding.MaxPasses)] private int cornerRounding;
        // Huellas poligonales (en vez de la rejilla de 1 m): cada edificio es un polígono de lados rectos, también en
        // diagonal, con las esquinas cortadas. Sustituye al recorte de esquinas por celdas.
        [SerializeField] private bool useFootprints;
        [SerializeField] private float footprintTolerance = 1.5f;   // m que se endereza cada pared
        [SerializeField] private float footprintChamfer = 2f;     // m de corte en diagonal de cada esquina
        [SerializeField] private bool withMachicolations;         // unos pocos matacanes en torres y edificios altos
        // Metros de muro que cubre una repetición de la textura.
        [SerializeField] private float textureMeters = 3f;
        // Ventanas y saeteras dibujadas sobre las fachadas; sin material no se ponen (escalinatas).
        // La textura lleva la ventana en la mitad izquierda y la saetera en la derecha.
        [SerializeField] private Material openingMaterial;

        /// <summary>Foto de un edificio concreto, usada como textura de todas sus paredes (punto en metros locales dentro de él).</summary>
        [Serializable]
        public sealed class FacadePhoto
        {
            public string name;
            public Vector2 point;
            public Material material; // su textura es la foto, ya recortada y con repetición activada
        }

        [SerializeField] private FacadePhoto[] facadePhotos = Array.Empty<FacadePhoto>();

        /// <summary>Fotos de edificios (solo con huellas poligonales); hay que llamar a <see cref="Build"/> después.</summary>
        public void SetFacadePhotos(FacadePhoto[] photos) => facadePhotos = photos ?? Array.Empty<FacadePhoto>();

        [SerializeField] private int[] wallParts = new int[0];

        [SerializeField] private Vector2[] doorPoints = new Vector2[0];
        private readonly List<DoorPlacement> _doors = new List<DoorPlacement>();

        /// <summary>
        /// Puertas: en cada punto (metros locales, dentro de un edificio) se abre un hueco en la pared más cercana que dé a un espacio
        /// libre y se pone una puerta con llave (<see cref="DoorPortal"/>). Solo con huellas poligonales; hay que llamar a <see cref="Build"/> después.
        /// </summary>
        public void SetDoors(Vector2[] points) => doorPoints = points ?? new Vector2[0];

        /// <summary>Puertas colocadas en la última construcción.</summary>
        public IReadOnlyList<DoorPlacement> Doors => _doors;

        /// <summary>
        /// Edificios (índices de <c>Research/Survey/city_parts.json</c>) que son muralla: infranqueables y sin escalar. Solo con huellas
        /// poligonales; hay que llamar a <see cref="Build"/> después.
        /// </summary>
        public void SetWallParts(int[] ids) => wallParts = ids ?? new int[0];

        /// <summary>Murallas levantadas en la última construcción.</summary>
        public int WallPartCount { get; private set; }

        /// <summary>Edificios cuyas paredes llevan una foto en la última construcción.</summary>
        public int FacadePhotoCount { get; private set; }

        /// <summary>Tamaño del recuadro de cada hueco, en metros (ancho, alto).</summary>
        public static readonly Vector2 WindowSize = new Vector2(0.9f, 1.6f);
        public static readonly Vector2 ArrowSlitSize = new Vector2(0.5f, 1.5f);

        public int WindowCount { get; private set; }
        public int ArrowSlitCount { get; private set; }

        /// <summary>Activa las ventanas y saeteras con ese material; hay que llamar a <see cref="Build"/> después.</summary>
        public void SetOpenings(Material material) => openingMaterial = material;

        /// <summary>
        /// Datos de solares con modelo propio (<c>z01_san_jorge.json</c>): los volúmenes del LiDAR cuyo centro cae en ellos no se
        /// levantan y sus rectángulos cuentan como edificio para no colocar nada dentro. La numeración de edificios no cambia.
        /// </summary>
        public void SetClearAreas(params TextAsset[] data) => clearAreaData = data ?? new TextAsset[0];

        /// <summary>Volúmenes del LiDAR retirados por <see cref="SetClearAreas"/> en la última construcción.</summary>
        public int ExcludedPartCount { get; private set; }

        [SerializeField] private TextAsset[] clearAreaData = new TextAsset[0];
        private List<SanJorgeArea> _clearAreas;

        /// <summary>
        /// Solares sin pavimento propio (un edificio exento, como la Concatedral): además se recortan de la rejilla, porque
        /// los volúmenes grandes con el centro fuera se meterían dentro de sus muros. Solo se rehacen los volúmenes que
        /// cambian; <see cref="Parts"/> conserva su numeración.
        /// </summary>
        private List<BuildingPart> CarveSolidModels(List<BuildingPart> active, List<SanJorgeArea> clears, FootprintOptions options)
        {
            List<SanJorgeArea> solid = clears.FindAll(a => a.PavedCellCount == 0);
            if (solid.Count == 0) return active;
            var carved = (float[])_roofs.Clone();
            var original = new FootprintIndex(_parts);
            var touched = new HashSet<BuildingPart>();
            for (int cell = 0; cell < carved.Length; cell++)
            {
                if (float.IsNaN(carved[cell])) continue;
                double x = _meta.localWestX + (cell % _meta.columns + 0.5) * _meta.cellSize;
                double z = _meta.localNorthZ - (cell / _meta.columns + 0.5) * _meta.cellSize;
                if (!solid.Exists(a => a.InRects(x, z))) continue;
                carved[cell] = float.NaN;
                BuildingPart hit = original.At(x, z);
                if (hit != null) touched.Add(hit);
            }
            var same = new HashSet<(double, double, double)>();
            foreach (BuildingPart p in _parts) same.Add((p.Centre.X, p.Centre.Z, p.Area));
            List<BuildingPart> result = active.FindAll(p => !touched.Contains(p));
            foreach (BuildingPart p in BuildingFootprints.Extract(carved, _meta.columns, _meta.rows, _meta.cellSize, _meta.localWestX, _meta.localNorthZ, options))
                if (!same.Contains((p.Centre.X, p.Centre.Z, p.Area)) && !solid.Exists(a => a.InRects(p.Centre.X, p.Centre.Z))) result.Add(p);
            return result;
        }

        private bool InClearRects(float x, float z)
        {
            if (clearAreaData == null || clearAreaData.Length == 0) return false;
            if (_clearAreas == null)
            {
                _clearAreas = new List<SanJorgeArea>();
                foreach (TextAsset asset in clearAreaData) if (asset != null) _clearAreas.Add(SanJorgeData.Parse(asset.text).ToArea());
            }
            foreach (SanJorgeArea area in _clearAreas) if (area.InRects(x, z)) return true;
            return false;
        }

        /// <summary>¿Puede el jugador trepar por estos muros? Los edificios sí; los peldaños no.</summary>
        public bool Climbable
        {
            get => climbable;
            set => climbable = value;
        }

        private readonly List<Mesh> _meshes = new List<Mesh>();
        private List<BuildingPart> _parts;      // huellas poligonales (null si se usa la rejilla)
        private List<Machicolation> _machicolations;
        private FootprintIndex _index;
        private float[] _roofs;
        private float[] _openingRoofs;   // _roofs sin las celdas partidas por una diagonal: ahí no hay muro recto para una ventana
        private byte[] _cuts;            // celdas cortadas en diagonal (null si las esquinas son rectas)
        private Meta _meta;

        /// <summary>Usa huellas poligonales en vez de la rejilla; hay que llamar a <see cref="Build"/> después.</summary>
        public bool UseFootprints
        {
            get => useFootprints;
            set => useFootprints = value;
        }

        /// <summary>Metros que se endereza cada pared al simplificar el contorno (con huellas poligonales).</summary>
        public float FootprintTolerance
        {
            get => footprintTolerance;
            set => footprintTolerance = Mathf.Max(0f, value);
        }

        /// <summary>Metros de corte en diagonal de cada esquina (con huellas poligonales; 0 = esquinas vivas).</summary>
        public float FootprintChamfer
        {
            get => footprintChamfer;
            set => footprintChamfer = Mathf.Max(0f, value);
        }

        /// <summary>Pone unos pocos matacanes (balcones volados bajo la cornisa) en torres y edificios altos; con huellas poligonales.</summary>
        public bool WithMachicolations
        {
            get => withMachicolations;
            set => withMachicolations = value;
        }

        /// <summary>Cuántos matacanes se han puesto.</summary>
        public int MachicolationCount { get; private set; }

        /// <summary>Matacanes puestos (vacío si no hay o la ciudad es por celdas).</summary>
        public IReadOnlyList<Machicolation> Machicolations => _machicolations;

        /// <summary>Edificios como polígonos (null si la ciudad se levanta por celdas).</summary>
        public IReadOnlyList<BuildingPart> Parts => _parts;

        /// <summary>Volúmenes que de verdad se levantan: sin los retirados ni los recortados por <see cref="SetClearAreas"/>.</summary>
        public ICollection<BuildingPart> BuiltParts => _built;
        private HashSet<BuildingPart> _built;

        /// <summary>Celdas que se recortan en cada esquina saliente; hay que llamar a <see cref="Build"/> después.</summary>
        public int CornerRoundingPasses
        {
            get => cornerRounding;
            set => cornerRounding = Mathf.Clamp(value, 0, Qazrix.Simulation.World.CornerRounding.MaxPasses);
        }

        public int ChunkCount { get; private set; }
        public int TriangleCount { get; private set; }
        public int BuiltCells { get; private set; }

        /// <summary>Celdas (m²) que el redondeo de esquinas ha quitado a los edificios.</summary>
        public int CellsRemovedByRounding { get; private set; }

        /// <summary>Celdas que la diagonal de una esquina saliente deja a medias (triángulo).</summary>
        public int CutCells { get; private set; }

        /// <summary>Celdas vacías que se rellenan a medias (triángulo) en un rincón entrante.</summary>
        public int FilledCells { get; private set; }
        public float BuildSeconds { get; private set; }
        public bool IsReady => _roofs != null;

        /// <summary>Rectángulo de la rejilla en metros locales (x = oeste, y = sur; ancho en X y fondo en Z). Vacío si aún no hay datos.</summary>
        public Rect LocalArea => _meta == null ? new Rect() :
            new Rect(_meta.localWestX, _meta.localNorthZ - _meta.rows * _meta.cellSize, _meta.columns * _meta.cellSize, _meta.rows * _meta.cellSize);

        public void Configure(TextAsset roofData, TextAsset roofMeta, Terrain ground, Material roof, Material wall,
            float stepBetweenVolumes = 0.5f)
        {
            roofStep = stepBetweenVolumes;
            roofs = roofData;
            meta = roofMeta;
            terrain = ground;
            roofMaterial = roof;
            wallMaterial = wall;
        }

        // --- Malla V6 («Malla ciudad antigua»): la geometría son sus mallas tal cual; las huellas solo sirven a la lógica. ---
        [SerializeField] private GameObject buildingModel;
        [SerializeField] private GameObject wallModel;
        [SerializeField] private GameObject wallTowersModel;
        [SerializeField] private TextAsset footprintData;
        [SerializeField] private MeshCollider groundCollider;

        [Serializable] private sealed class LoopData { public float[] p; }
        [Serializable] private sealed class PartData
        {
            public string name;
            public bool wall;
            public float roof, area, cx, cz;
            public LoopData[] loops;
            public float[] xz;
            public int[] tris;
        }
        [Serializable] private sealed class ModelData
        {
            public float westX, southZ, width, depth;
            public PartData[] parts;
            public int[] zoneCells;
        }

        private HashSet<(int, int)> _zoneCells;
        private readonly List<int> _wallIds = new List<int>();

        /// <summary>Índices de <see cref="Parts"/> que son muralla (solo con la malla V6).</summary>
        public IReadOnlyList<int> WallPartIds => _wallIds;

        public void ConfigureModel(GameObject buildings, GameObject walls, TextAsset data, MeshCollider ground, Material wall,
            GameObject wallTowers = null)
        {
            buildingModel = buildings;
            wallModel = walls;
            wallTowersModel = wallTowers;
            footprintData = data;
            groundCollider = ground;
            wallMaterial = wall;
            roofMaterial = wall;
        }

        /// <summary>Los FBX de la V6 entran girados media vuelta respecto a las coordenadas de Z01.</summary>
        public static readonly Quaternion ModelTurn = Quaternion.Euler(0f, 180f, 0f);

        /// <summary>Cota del suelo en un punto local.</summary>
        public float GroundAt(float x, float z)
        {
            if (groundCollider != null)
                return groundCollider.Raycast(new Ray(new Vector3(x, 1000f, z), Vector3.down), out RaycastHit hit, 2000f)
                    ? hit.point.y : groundCollider.bounds.min.y;
            return terrain != null ? terrain.SampleHeight(new Vector3(x, 0f, z)) + terrain.transform.position.y : 0f;
        }

        private void OnEnable()
        {
            if ((buildingModel != null || (roofs != null && meta != null)) && ChunkCount == 0) Build();
        }

        private void BuildModel(float start)
        {
            var data = JsonUtility.FromJson<ModelData>(footprintData.text);
            _meta = new Meta
            {
                cellSize = 1f, localWestX = data.westX, localNorthZ = data.southZ + data.depth,
                columns = Mathf.RoundToInt(data.width), rows = Mathf.RoundToInt(data.depth), rowOrder = "north-to-south"
            };
            _roofs = _openingRoofs = new float[0];
            _cuts = null;
            _parts = new List<BuildingPart>();
            _wallIds.Clear();
            var names = new Dictionary<BuildingPart, string>();
            var walls = new List<BuildingPart>();
            double area = 0;
            foreach (PartData d in data.parts)
            {
                var part = new BuildingPart
                {
                    RoofHeight = d.roof, Area = d.area, VolumeArea = d.area, Centre = new Vec2(d.cx, d.cz),
                    RoofXZ = d.xz, RoofTriangles = d.tris, RawVertexCount = d.loops[0].p.Length / 2
                };
                foreach (LoopData loop in d.loops)
                {
                    var points = new Vec2[loop.p.Length / 2];
                    for (int i = 0; i < points.Length; i++) points[i] = new Vec2(loop.p[i * 2], loop.p[i * 2 + 1]);
                    part.Loops.Add(points);
                }
                if (d.wall) { _wallIds.Add(_parts.Count); walls.Add(part); }
                _parts.Add(part);
                names[part] = d.name;
                area += d.area;
            }
            BuiltCells = (int)area;
            ExcludedPartCount = 0;
            WallPartCount = walls.Count;
            _built = new HashSet<BuildingPart>(_parts);
            _index = new FootprintIndex(_parts);
            _zoneCells = new HashSet<(int, int)>();
            for (int i = 0; i + 1 < data.zoneCells.Length; i += 2) _zoneCells.Add((data.zoneCells[i], data.zoneCells[i + 1]));
            _machicolations = new List<Machicolation>();
            MachicolationCount = 0;

            GameObject buildings = AddModel(buildingModel, "V6_Edificios", transform);
            var wallRoot = new GameObject("Ciudad_Muralla") { hideFlags = HideFlags.DontSave, isStatic = true };
            wallRoot.transform.SetParent(transform, false);
            wallRoot.AddComponent<UnbreachableWall>();
            if (wallModel != null) AddModel(wallModel, "V6_Muralla", wallRoot.transform, 3f);
            // Almenas, torres del lienzo y torres albarranas (Tools/Art/malla_v6/murallas_1229.py): mismo trato que la muralla.
            if (wallTowersModel != null)
            {
                GameObject towers = AddModel(wallTowersModel, "V6_Muralla_Torres", wallRoot.transform);
                CityGate.Build(towers.transform, "Muralla_Cristo", wallRoot.transform);   // el Arco del Cristo tiene puerta
            }
            if (withColliders) AddBarrier(walls, wallRoot.transform);

            Func<double, double, float> ground = (x, z) => GroundAt((float)x, (float)z);
            _doors.Clear();
            var facades = new List<MeshFilter>();
            foreach (Vector2 point in doorPoints)
            {
                DoorPlacement door = FindFreeDoor(point, walls, ground);
                if (door == null)
                {
                    Debug.LogWarning($"[Qazrix] No hay pared libre donde abrir la puerta de ({point.x:0.0}, {point.y:0.0}).");
                    continue;
                }
                _doors.Add(door);
                // El edificio de la puerta se levanta desde su huella, que es la misma, para poder abrirle el hueco.
                foreach (Transform t in buildings.GetComponentsInChildren<Transform>(true))
                    if (t.name == names[door.Part]) t.gameObject.SetActive(false);
                foreach (FootprintChunk chunk in FootprintMesher.Build(new List<BuildingPart> { door.Part }, ground, sinkBelowGround,
                             chunkCells, 3f, 3.0, new Dictionary<BuildingPart, int>(), new List<double>(), _doors))
                {
                    var vertices = new float[chunk.Vertices.Length];
                    Array.Copy(chunk.Vertices, vertices, vertices.Length);
                    var triangles = new List<int>(chunk.RoofTriangles);
                    triangles.AddRange(chunk.WallTriangles);
                    Mesh mesh = MeshOf("V6_Edificio_con_puerta", vertices, chunk.Uvs, triangles.ToArray());
                    var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                    go.transform.SetParent(transform, false);
                    var doorFilter = go.AddComponent<MeshFilter>();
                    doorFilter.sharedMesh = mesh;
                    go.AddComponent<MeshRenderer>().sharedMaterial = wallMaterial;
                    if (withColliders) go.AddComponent<MeshCollider>().sharedMesh = mesh;
                    facades.Add(doorFilter);
                }
                BuildDoor(door);
            }

            foreach (MeshFilter filter in buildings.GetComponentsInChildren<MeshFilter>()) facades.Add(filter);
            AddFacadeUvs(facades);

            ChunkCount = GetComponentsInChildren<MeshFilter>().Length;
            int total = 0;
            foreach (MeshFilter filter in GetComponentsInChildren<MeshFilter>())
                if (filter.sharedMesh != null) total += (int)(filter.sharedMesh.GetIndexCount(0) / 3);
            TriangleCount = total;
            // Va después de las cuentas: son solo adorno, sin colisionador.
            BuildHouseFronts(facades, buildings.GetComponentInChildren<MeshRenderer>());
            BuildSeconds = Time.realtimeSinceStartup - start;
        }

        /// <summary>Casas humildes construidas en los frentes del caserío.</summary>
        public int HouseCount { get; private set; }

        /// <summary>
        /// El caserío de la V6 son volúmenes lisos: sus frentes se reparten en casas de 7 a 12 m (<see cref="HouseFronts"/>), cada una
        /// con su tono de revoco, una puerta baja, un ventanuco y una junta con la vecina. Son láminas pegadas al muro, sin
        /// colisionador: no cambian alturas, trepadas ni navegación.
        /// </summary>
        /// <summary>Los paños verticales de las mallas, cada uno como un tramo de A a B (el edificio a la izquierda) con su altura.</summary>
        private List<FrontPiece> ModelWalls(List<MeshFilter> facades)
        {
            var result = new List<FrontPiece>();
            var planes = new Dictionary<(int, int), List<(double From, double To, float Top, Vector3 N, float Offset)>>();
            foreach (MeshFilter filter in facades)
            {
                if (filter == null || filter.sharedMesh == null || !filter.gameObject.activeInHierarchy) continue;
                Vector3[] vertices = filter.sharedMesh.vertices;
                for (int i = 0; i < vertices.Length; i++) vertices[i] = transform.InverseTransformPoint(filter.transform.TransformPoint(vertices[i]));
                planes.Clear();
                for (int sub = 0; sub < filter.sharedMesh.subMeshCount; sub++)
                {
                    int[] triangles = filter.sharedMesh.GetTriangles(sub);
                    for (int i = 0; i + 2 < triangles.Length; i += 3)
                    {
                        Vector3 a = vertices[triangles[i]], b = vertices[triangles[i + 1]], c = vertices[triangles[i + 2]];
                        Vector3 n = Vector3.Cross(b - a, c - a).normalized;
                        if (Mathf.Abs(n.y) > 0.2f) continue;
                        n.y = 0f;
                        n.Normalize();
                        float offset = Vector3.Dot(n, a);
                        var key = (Mathf.RoundToInt(Mathf.Atan2(n.x, n.z) * Mathf.Rad2Deg / 2f), Mathf.RoundToInt(offset * 10f));
                        if (!planes.TryGetValue(key, out var list)) planes[key] = list = new List<(double, double, float, Vector3, float)>();
                        var along = new Vector3(-n.z, 0f, n.x);
                        float s0 = Vector3.Dot(along, a), s1 = Vector3.Dot(along, b), s2 = Vector3.Dot(along, c);
                        list.Add((Mathf.Min(s0, Mathf.Min(s1, s2)), Mathf.Max(s0, Mathf.Max(s1, s2)), Mathf.Max(a.y, Mathf.Max(b.y, c.y)), n, offset));
                    }
                }
                foreach (var list in planes.Values)
                {
                    list.Sort((p, q) => p.From.CompareTo(q.From));
                    var run = list[0];
                    for (int i = 1; i <= list.Count; i++)
                    {
                        if (i < list.Count && list[i].From <= run.To + 0.05 && Mathf.Abs(list[i].Top - run.Top) < 0.5f)
                        {
                            run.To = Math.Max(run.To, list[i].To);
                            continue;
                        }
                        if (run.To - run.From > 0.3)
                        {
                            var along = new Vector3(-run.N.z, 0f, run.N.x);
                            Vector3 a = run.N * run.Offset + along * (float)run.From, b = run.N * run.Offset + along * (float)run.To;
                            result.Add(new FrontPiece
                            {
                                A = new Vec2(a.x, a.z), B = new Vec2(b.x, b.z), Part = new BuildingPart { RoofHeight = run.Top }
                            });
                        }
                        if (i < list.Count) run = list[i];
                    }
                }
            }
            return result;
        }

        private void BuildHouseFronts(List<MeshFilter> facades, MeshRenderer sample)
        {
            HouseCount = 0;
            Physics.SyncTransforms(); // las comprobaciones de muro van contra los colisionadores recién puestos
            if (sample == null || sample.sharedMaterial == null) return;
            // Las paredes se sacan de las mallas del caserío (las que se ven), no del contorno de las azoteas: así ninguna calle
            // se queda sin casas. «Ocupado» es cualquier cosa levantada delante, también un monumento.
            bool Occupied(double x, double z)
            {
                var from = transform.TransformPoint(new Vector3((float)x, 300f, (float)z));
                return Physics.Raycast(from, Vector3.down, out RaycastHit hit, 600f, ~0, QueryTriggerInteraction.Ignore)
                       && transform.InverseTransformPoint(hit.point).y > GroundAt((float)x, (float)z) + 2f;
            }
            List<HouseFront> houses = HouseFronts.Build(ModelWalls(facades), Occupied);

            Color[] tones = { new Color(1f, 1f, 1f), new Color(1.12f, 1.0f, 0.82f), new Color(0.80f, 0.70f, 0.62f), new Color(1.18f, 1.17f, 1.12f) };
            // puertas y ventanas: madera, dos piedras de sillar, hierro y el fondo oscuro de los huecos
            const int Wood = 4, Stone = 5, Stone2 = 6, Iron = 7, Dark = 8;
            var batches = new (List<Vector3> V, List<Vector2> U, List<int> T)[9];
            for (int i = 0; i < batches.Length; i++) batches[i] = (new List<Vector3>(), new List<Vector2>(), new List<int>());

            void Quad(int batch, Vec2 a, Vec2 b, float bottomA, float bottomB, float top, float out_, float u0, float ground)
            {
                var along = new Vector3((float)(b.X - a.X), 0f, (float)(b.Z - a.Z));
                float length = along.magnitude;
                if (length < 0.02f) return;
                Vector3 n = new Vector3(along.z, 0f, -along.x) / length;
                var (v, u, t) = batches[batch];
                int k = v.Count;
                v.Add(new Vector3((float)a.X, bottomA, (float)a.Z) + n * out_);
                v.Add(new Vector3((float)a.X, top, (float)a.Z) + n * out_);
                v.Add(new Vector3((float)b.X, top, (float)b.Z) + n * out_);
                v.Add(new Vector3((float)b.X, bottomB, (float)b.Z) + n * out_);
                u.Add(new Vector2(u0 / FacadeWidth, (bottomA - ground + FacadeBelowGround) / FacadeHeight));
                u.Add(new Vector2(u0 / FacadeWidth, (top - ground + FacadeBelowGround) / FacadeHeight));
                u.Add(new Vector2((u0 + length) / FacadeWidth, (top - ground + FacadeBelowGround) / FacadeHeight));
                u.Add(new Vector2((u0 + length) / FacadeWidth, (bottomB - ground + FacadeBelowGround) / FacadeHeight));
                t.Add(k); t.Add(k + 1); t.Add(k + 2);
                t.Add(k); t.Add(k + 2); t.Add(k + 3);
            }

            // Una pieza con volumen pegada al paño a-b: de s0 a s1 metros desde a, de la cota y0 a y1 y de d0 a d1 metros por delante
            // del muro. Se dibujan el frente y los cuatro cantos (la espalda va contra la pared); UV en metros.
            void Block(int batch, Vec2 a, Vec2 b, double s0, double s1, float y0, float y1, float d0, float d1)
            {
                var along = new Vector3((float)(b.X - a.X), 0f, (float)(b.Z - a.Z)).normalized;
                var out_ = new Vector3(along.z, 0f, -along.x);
                var origin = new Vector3((float)a.X, 0f, (float)a.Z);
                Vector3 P(double s_, float y, float d) => origin + along * (float)s_ + Vector3.up * y + out_ * d;
                var (v, u, t) = batches[batch];
                const float Tile = 1.2f;
                void Face(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, float wide, float high)
                {
                    int k = v.Count;
                    v.Add(p0); v.Add(p1); v.Add(p2); v.Add(p3);
                    var shift = new Vector2((float)s0 * 0.37f, y0 * 0.29f); // cada sillar coge un trozo distinto de la piedra
                    u.Add(shift); u.Add(shift + new Vector2(0f, high / Tile));
                    u.Add(shift + new Vector2(wide / Tile, high / Tile)); u.Add(shift + new Vector2(wide / Tile, 0f));
                    t.Add(k); t.Add(k + 1); t.Add(k + 2);
                    t.Add(k); t.Add(k + 2); t.Add(k + 3);
                }
                float w = (float)(s1 - s0), h_ = y1 - y0, deep = d1 - d0;
                Face(P(s0, y0, d1), P(s0, y1, d1), P(s1, y1, d1), P(s1, y0, d1), w, h_);
                Face(P(s0, y0, d0), P(s0, y1, d0), P(s0, y1, d1), P(s0, y0, d1), deep, h_);
                Face(P(s1, y0, d1), P(s1, y1, d1), P(s1, y1, d0), P(s1, y0, d0), deep, h_);
                Face(P(s0, y1, d1), P(s0, y1, d0), P(s1, y1, d0), P(s1, y1, d1), deep, w);
                Face(P(s0, y0, d0), P(s0, y0, d1), P(s1, y0, d1), P(s1, y0, d0), deep, w);
            }

            // Puerta de 0,9 x 1,75 m: jambas de sillares alternos, dintel de una pieza, umbral, tablones con flejes, clavos y aldaba.
            void Door(Vec2 a, Vec2 b, double at, float ground, int variant)
            {
                double left = at - 0.45, right = at + 0.45;
                float top = ground + 1.75f;
                Block(Dark, a, b, left, right, ground - 0.1f, top, 0.03f, 0.038f);
                for (int plank = 0; plank < 5; plank++)
                    Block(Wood, a, b, left + plank * 0.18 + 0.004, left + (plank + 1) * 0.18 - 0.004, ground - 0.05f, top, 0.038f,
                        0.062f + ((plank + variant) % 3) * 0.004f);
                foreach (float z in new[] { 0.28f, 1.32f })
                {
                    Block(Iron, a, b, left + 0.03, right - 0.14, ground + z, ground + z + 0.055f, 0.06f, 0.08f);
                    for (int nail = 0; nail < 5; nail++)
                        Block(Iron, a, b, left + 0.08 + nail * 0.15, left + 0.11 + nail * 0.15, ground + z + 0.012f, ground + z + 0.043f, 0.08f, 0.095f);
                }
                Block(Iron, a, b, right - 0.2, right - 0.12, ground + 0.96f, ground + 1.06f, 0.06f, 0.09f);   // chapa de la aldaba
                Block(Iron, a, b, right - 0.175, right - 0.145, ground + 0.87f, ground + 0.98f, 0.085f, 0.105f);
                double[] widths = variant % 2 == 0 ? new[] { 0.26, 0.19, 0.25, 0.18 } : new[] { 0.19, 0.27, 0.18, 0.24 };
                for (int side = -1; side <= 1; side += 2)
                {
                    float y = ground - 0.15f;
                    for (int k = 0; k < 4; k++)
                    {
                        float next = k == 3 ? top : ground + 0.44f * (k + 1);
                        double w = widths[(k + (side > 0 ? 2 : 0)) % 4];
                        Block((k + variant) % 2 == 0 ? Stone : Stone2, a, b, side < 0 ? left - w : right, side < 0 ? left : right + w,
                            y + 0.008f, next - 0.008f, 0.02f, 0.1f);
                        y = next;
                    }
                }
                Block(Stone, a, b, left - 0.24, right + 0.24, top, top + 0.24f, 0.02f, 0.12f);                 // dintel
                Block(Stone2, a, b, left - 0.14, right + 0.14, ground - 0.35f, ground + 0.07f, 0.02f, 0.24f);  // umbral
            }

            // Ventanuco de 0,42 x 0,48 m con alféizar, jambas y dintel; unas veces con reja y otras con la contraventana echada.
            void Window(Vec2 a, Vec2 b, double at, float ground, int variant)
            {
                double left = at - 0.21, right = at + 0.21;
                float low = ground + 1.62f, high = low + 0.48f;
                Block(Dark, a, b, left, right, low, high, 0.03f, 0.038f);
                Block(Stone2, a, b, left - 0.17, right + 0.17, low - 0.13f, low, 0.02f, 0.15f);       // alféizar
                Block(Stone, a, b, left - 0.18, right + 0.18, high, high + 0.16f, 0.02f, 0.11f);      // dintel
                Block(Stone, a, b, left - 0.13, left, low, high, 0.02f, 0.09f);
                Block(Stone, a, b, right, right + 0.13, low, high, 0.02f, 0.09f);
                if (variant % 2 == 0)
                {
                    foreach (double bar in new[] { at - 0.075, at + 0.075 })
                        Block(Iron, a, b, bar - 0.012, bar + 0.012, low, high, 0.062f, 0.082f);
                    Block(Iron, a, b, left, right, low + 0.23f, low + 0.255f, 0.07f, 0.09f);
                }
                else
                {
                    for (int plank = 0; plank < 3; plank++)
                        Block(Wood, a, b, left + plank * 0.14 + 0.004, left + (plank + 1) * 0.14 - 0.004, low + 0.005f, high - 0.005f, 0.04f, 0.06f);
                    Block(Iron, a, b, left + 0.02, right - 0.1, low + 0.36f, low + 0.385f, 0.058f, 0.072f);
                }
            }

            // ¿hay calle delante? (no un monumento ni otra pieza pegada)
            bool Clear_(Vec2 a, Vec2 b, double at, float y)
            {
                double dx = b.X - a.X, dz = b.Z - a.Z, length = Math.Sqrt(dx * dx + dz * dz);
                var from = new Vector3((float)(a.X + dx * at / length), y, (float)(a.Z + dz * at / length));
                var n = new Vector3((float)(dz / length), 0f, (float)(-dx / length));
                // en los dos sentidos: de dentro de un volumen no se ven sus caras
                return !Physics.Raycast(transform.TransformPoint(from + n * 0.08f), transform.TransformDirection(n), 0.9f, ~0, QueryTriggerInteraction.Ignore)
                       && !Physics.Raycast(transform.TransformPoint(from + n * 0.9f), transform.TransformDirection(-n), 0.82f, ~0, QueryTriggerInteraction.Ignore);
            }

            // ¿hay muro detrás, a paño? El contorno sale de las azoteas y no siempre coincide con las paredes del modelo.
            bool Backed(Vec2 a, Vec2 b, double at, float y)
            {
                double dx = b.X - a.X, dz = b.Z - a.Z, length = Math.Sqrt(dx * dx + dz * dz);
                var from = new Vector3((float)(a.X + dx * at / length), y, (float)(a.Z + dz * at / length));
                var n = new Vector3((float)(dz / length), 0f, (float)(-dx / length));
                return Physics.Raycast(transform.TransformPoint(from + n * 0.12f), transform.TransformDirection(-n), out RaycastHit hit, 0.3f, ~0,
                    QueryTriggerInteraction.Ignore) && hit.distance > 0.06f;
            }

            // sitio para un hueco de medio ancho <half>: muro detrás en los dos lados y calle delante
            bool Fits(Vec2 a, Vec2 b, double at, double half, float y) =>
                Backed(a, b, at - half, y) && Backed(a, b, at + half, y) && Clear_(a, b, at - half, y) && Clear_(a, b, at + half, y);

            bool NearKeyDoor(Vec2 p)
            {
                foreach (DoorPlacement door in _doors)
                    if ((p.X - door.X) * (p.X - door.X) + (p.Z - door.Z) * (p.Z - door.Z) < 6.25) return true;
                return false;
            }

            // Las paredes que ya tienen ventanas propias (los edificios de la plaza de San Jorge, «…Fachadas…») se dejan como están.
            var glazed = new HashSet<(int, int)>();
            foreach (MeshFilter filter in FindObjectsByType<MeshFilter>(FindObjectsSortMode.None))
            {
                if (filter.sharedMesh == null || !filter.sharedMesh.isReadable || !filter.name.Contains("Fachadas")) continue;
                foreach (Vector3 vertex in filter.sharedMesh.vertices)
                {
                    Vector3 p = transform.InverseTransformPoint(filter.transform.TransformPoint(vertex));
                    glazed.Add((Mathf.RoundToInt(p.x), Mathf.RoundToInt(p.z)));
                }
            }
            bool HasWindows(FrontPiece piece)
            {
                if (glazed.Count == 0) return false;
                for (double at = 0.0; at <= piece.Length + 0.5; at += 0.5)
                {
                    double t = piece.Length > 0 ? Math.Min(1.0, at / piece.Length) : 0.0;
                    if (glazed.Contains((Mathf.RoundToInt((float)(piece.A.X + (piece.B.X - piece.A.X) * t)),
                                         Mathf.RoundToInt((float)(piece.A.Z + (piece.B.Z - piece.A.Z) * t))))) return true;
                }
                return false;
            }

            Material Find(string piece)
            {
                foreach (MeshRenderer renderer in GetComponentsInChildren<MeshRenderer>(true))
                    if (renderer.name == piece) return renderer.sharedMaterial;
                return null;
            }

            const float FloorHeight = 3f;
            int doorCount = 0, windowCount = 0, upperCount = 0;
            for (int h = 0; h < houses.Count; h++)
            {
                HouseFront house = houses[h];
                int tone = h % tones.Length;
                float u = 0f;
                var runs = new List<(Vec2 A, Vec2 B, float Roof)>(); // paños rectos, para las puertas y ventanas
                foreach (FrontPiece piece in house.Pieces)
                {
                    float ga = GroundAt((float)piece.A.X, (float)piece.A.Z), gb = GroundAt((float)piece.B.X, (float)piece.B.Z);
                    float roof = piece.Part.RoofHeight, ground = 0.5f * (ga + gb);
                    if (roof > ground + 0.4f && !HasWindows(piece) && !NearKeyDoor(piece.A) && !NearKeyDoor(piece.B))
                    {
                        // sin muro detrás, la lámina quedaría flotando
                        if (!Backed(piece.A, piece.B, piece.Length * 0.5, Mathf.Min(ground + 1f, roof - 0.2f))) { u += (float)piece.Length; continue; }
                        Quad(tone, piece.A, piece.B, ga - 0.5f, gb - 0.5f, roof, 0.03f, u, ground);
                        int last = runs.Count - 1;
                        if (last >= 0 && Straight(runs[last].A, runs[last].B, piece.A, piece.B))
                            runs[last] = (runs[last].A, piece.B, Mathf.Min(runs[last].Roof, roof));
                        else runs.Add((piece.A, piece.B, roof));
                    }
                    u += (float)piece.Length;
                }
                if (runs.Count == 0) continue;
                HouseCount++;

                // la junta con la casa anterior: una hilera estrecha de piedra
                var first = runs[0];
                double firstLength = new FrontPiece { A = first.A, B = first.B }.Length;
                if (firstLength > 0.2)
                {
                    float gj = GroundAt((float)first.A.X, (float)first.A.Z);
                    Block(Stone, first.A, first.B, 0.0, 0.18, gj - 0.5f, first.Roof + 0.02f, 0.02f, 0.07f);
                }

                runs.Sort((p, q) => new FrontPiece { A = q.A, B = q.B }.Length.CompareTo(new FrontPiece { A = p.A, B = p.B }.Length));
                bool door_ = false, window = false;
                foreach (var run in runs)
                {
                    double length = new FrontPiece { A = run.A, B = run.B }.Length;
                    if (length < 0.9) break;
                    foreach (double share in new[] { 0.5, 0.25, 0.75 })
                    {
                        double at = length * share;
                        var p = new Vec2(run.A.X + (run.B.X - run.A.X) * share, run.A.Z + (run.B.Z - run.A.Z) * share);
                        float ground = GroundAt((float)p.X, (float)p.Z);
                        if (!door_ && length >= 1.55 && at >= 0.76 && length - at >= 0.76 && run.Roof - ground >= 2.2f && Fits(run.A, run.B, at, 0.65, ground + 1.2f))
                        {
                            Door(run.A, run.B, at, ground, h);
                            doorCount++;
                            door_ = true;
                            // el ventanuco, en el mismo paño si cabe
                            double side = at + 1.6 <= length - 0.45 ? at + 1.6 : at - 1.6 >= 0.45 ? at - 1.6 : -1.0;
                            if (!window && side > 0 && run.Roof - ground >= 2.6f && Fits(run.A, run.B, side, 0.36, ground + 1.85f))
                            {
                                Window(run.A, run.B, side, ground, h);
                                window = true;
                                windowCount++;
                            }
                            break;
                        }
                        if (door_ && !window && run.Roof - ground >= 2.6f && Fits(run.A, run.B, at, 0.36, ground + 1.85f))
                        {
                            Window(run.A, run.B, at, ground, h);
                            window = true;
                            windowCount++;
                            break;
                        }
                    }
                    if (door_ && window) break;
                }

                // Plantas de arriba: una fila de ventanas cada 3 m de altura, en columnas cada 3 m de fachada, mientras quepan
                // bajo el tejado y haya muro detrás.
                foreach (var run in runs)
                {
                    double length = new FrontPiece { A = run.A, B = run.B }.Length;
                    if (length < 1.2) continue;
                    int columns = Math.Max(1, (int)(length / 3.0));
                    for (int column = 0; column < columns; column++)
                    {
                        double at = length * (column + 0.5) / columns;
                        float ground = GroundAt((float)(run.A.X + (run.B.X - run.A.X) * at / length), (float)(run.A.Z + (run.B.Z - run.A.Z) * at / length));
                        for (int floor = 1; ground + 1.62f + floor * FloorHeight + 0.68f <= run.Roof; floor++)
                        {
                            float lift = floor * FloorHeight;
                            if (!Fits(run.A, run.B, at, 0.36, ground + lift + 1.85f)) continue;
                            Window(run.A, run.B, at, ground + lift, h + column + floor);
                            upperCount++;
                        }
                    }
                }
            }

            Debug.Log($"[Qazrix] Casas: {HouseCount}, con puerta {doorCount}, con ventana {windowCount}, ventanas en plantas altas {upperCount}");

            var root = new GameObject("Casas") { hideFlags = HideFlags.DontSave, isStatic = true };
            root.transform.SetParent(transform, false);
            for (int i = 0; i < batches.Length; i++)
            {
                var (v, u, t) = batches[i];
                if (v.Count == 0) continue;
                var mesh = new Mesh { name = "Casas_" + i, hideFlags = HideFlags.DontSave, indexFormat = IndexFormat.UInt32 };
                mesh.SetVertices(v);
                mesh.SetUVs(0, u);
                mesh.SetTriangles(t, 0);
                mesh.RecalculateNormals();
                mesh.RecalculateTangents();
                mesh.RecalculateBounds();
                _meshes.Add(mesh);
                // La madera, el hierro y la piedra, los mismos materiales con textura de la puerta y el Arco del Cristo.
                Material shared = i == Wood ? Find("Muralla_Cristo_Puerta_Izq") : i == Iron ? Find("Muralla_Cristo_Herrajes_Izq")
                    : i == Stone ? Find("Muralla_Cristo_Piedra_0") : i == Stone2 ? Find("Muralla_Cristo_Piedra_1") : null;
                var material = shared != null ? shared
                    : new Material(sample.sharedMaterial) { name = "Casas_" + i, hideFlags = HideFlags.DontSave };
                if (shared == null)
                {
                    Color color = material.HasProperty("_BaseColor") ? material.GetColor("_BaseColor") : material.color;
                    if (i < tones.Length) color *= tones[i];
                    else
                    {
                        color = i == Wood ? new Color(0.20f, 0.12f, 0.07f) : i == Iron ? new Color(0.12f, 0.11f, 0.10f)
                            : i == Dark ? new Color(0.03f, 0.025f, 0.02f) : new Color(0.42f, 0.38f, 0.32f);
                        foreach (string property in new[] { "_BaseMap", "_MainTex", "_BaseColorMap", "_BumpMap" })
                            if (material.HasProperty(property)) material.SetTexture(property, null);
                    }
                    foreach (string property in new[] { "_BaseColor", "_Color" })
                        if (material.HasProperty(property)) material.SetColor(property, color);
                }
                var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                go.transform.SetParent(root.transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                go.AddComponent<MeshRenderer>().sharedMaterial = material;
            }
        }

        private static bool Straight(Vec2 a, Vec2 b, Vec2 c, Vec2 d)
        {
            double ux = b.X - a.X, uz = b.Z - a.Z, vx = d.X - c.X, vz = d.Z - c.Z;
            double lu = Math.Sqrt(ux * ux + uz * uz), lv = Math.Sqrt(vx * vx + vz * vz);
            bool touching = (c.X - b.X) * (c.X - b.X) + (c.Z - b.Z) * (c.Z - b.Z) < 0.04;
            return touching && lu > 1e-4 && lv > 1e-4 && (ux * vx + uz * vz) / (lu * lv) > 0.996;
        }

        /// <summary>La puerta más cercana al punto con el paso libre delante: en la V6 hay volúmenes pegados o solapados.</summary>
        private DoorPlacement FindFreeDoor(Vector2 point, List<BuildingPart> walls, Func<double, double, float> ground)
        {
            for (float ring = 0f; ring <= 30f; ring += 2f)
                for (float angle = 0f; angle < 360f; angle += ring < 1f ? 360f : 30f)
                {
                    DoorPlacement door = DoorPlanner.Place(_index, point.x + ring * Mathf.Cos(angle * Mathf.Deg2Rad),
                        point.y + ring * Mathf.Sin(angle * Mathf.Deg2Rad), ground);
                    if (door == null || walls.Contains(door.Part)) continue;
                    bool free = true;
                    for (float ahead = 0.2f; free && ahead <= 2.4f; ahead += 0.2f)
                        for (float side = -0.8f; free && side <= 0.8f; side += 0.4f)
                            free = !_index.Contains(door.X + door.NormalX * ahead - door.NormalZ * side,
                                door.Z + door.NormalZ * ahead + door.NormalX * side);
                    // Tampoco puede asomar otro volumen por dentro del hueco (en la V6 algunos se solapan).
                    for (float inside = 0.2f; free && inside <= 1f; inside += 0.2f)
                        for (float side = -0.8f; free && side <= 0.8f; side += 0.4f)
                            free = !OtherPartAt(door.Part, door.X - door.NormalX * inside - door.NormalZ * side,
                                door.Z - door.NormalZ * inside + door.NormalX * side);
                    if (free) return door;
                }
            return null;
        }

        private bool OtherPartAt(BuildingPart own, double x, double z)
        {
            foreach (BuildingPart part in Parts)
            {
                if (part == own) continue;
                Vec2[] loop = part.Loops[0];
                bool inside = false;
                for (int i = 0, j = loop.Length - 1; i < loop.Length; j = i++)
                    if (loop[i].Z > z != loop[j].Z > z && x < loop[i].X + (z - loop[i].Z) / (loop[j].Z - loop[i].Z) * (loop[j].X - loop[i].X))
                        inside = !inside;
                if (inside) return true;
            }
            return false;
        }

        private GameObject AddModel(GameObject source, string name, Transform parent, float uvMetres = 0f)
        {
            GameObject copy = Instantiate(source, parent, false);
            if (uvMetres > 0f) AddTriplanarUvs(copy, uvMetres);
            copy.name = name;
            copy.transform.localRotation = ModelTurn * copy.transform.localRotation;
            foreach (Transform t in copy.GetComponentsInChildren<Transform>(true))
            {
                t.gameObject.hideFlags = HideFlags.DontSave;
                t.gameObject.isStatic = true;
                var filter = t.GetComponent<MeshFilter>();
                if (withColliders && filter != null) t.gameObject.AddComponent<MeshCollider>().sharedMesh = filter.sharedMesh;
            }
            return copy;
        }

        /// <summary>
        /// Los FBX de la muralla de la V6 no traen UV: se copia cada malla con una proyección triplanar (la cara decide el plano)
        /// a <paramref name="metres"/> metros por repetición de la textura, para que lleve la misma piedra que el resto.
        /// </summary>
        private void AddTriplanarUvs(GameObject root, float metres)
        {
            foreach (MeshFilter filter in root.GetComponentsInChildren<MeshFilter>(true))
            {
                Mesh source = filter.sharedMesh;
                if (source == null || !source.isReadable) continue;
                // Cada triángulo con sus tres vértices propios y la normal de su cara: así el plano de proyección es el mismo en los tres
                // y las normales suavizadas de la importación no deforman la textura.
                Vector3[] sv = source.vertices;
                var vertices = new List<Vector3>();
                var uvs = new List<Vector2>();
                var mesh = new Mesh { name = source.name + "_uv", hideFlags = HideFlags.DontSave, indexFormat = IndexFormat.UInt32 };
                mesh.subMeshCount = source.subMeshCount;
                var triangles = new List<int>[source.subMeshCount];
                for (int sm = 0; sm < source.subMeshCount; sm++)
                {
                    int[] tri = source.GetTriangles(sm);
                    triangles[sm] = new List<int>(tri.Length);
                    for (int t = 0; t + 2 < tri.Length; t += 3)
                    {
                        Vector3 p0 = sv[tri[t]], p1 = sv[tri[t + 1]], p2 = sv[tri[t + 2]];
                        Vector3 n = Vector3.Cross(p1 - p0, p2 - p0);
                        float ax = Mathf.Abs(n.x), ay = Mathf.Abs(n.y), az = Mathf.Abs(n.z);
                        foreach (Vector3 p in new[] { p0, p1, p2 })
                        {
                            triangles[sm].Add(vertices.Count);
                            vertices.Add(p);
                            uvs.Add(ay >= ax && ay >= az ? new Vector2(p.x, p.z) / metres
                                  : ax >= az ? new Vector2(p.z, p.y) / metres : new Vector2(p.x, p.y) / metres);
                        }
                    }
                }
                mesh.SetVertices(vertices);
                mesh.SetUVs(0, uvs);
                for (int sm = 0; sm < triangles.Length; sm++) mesh.SetTriangles(triangles[sm], sm);
                mesh.RecalculateNormals();
                mesh.RecalculateTangents();
                mesh.RecalculateBounds();
                _meshes.Add(mesh);
                filter.sharedMesh = mesh;
            }
        }

        /// <summary>
        /// Textura de fachada: 8,1 x 30 m, se repite a lo ancho y no a lo alto. El suelo está a 6 m del borde de abajo.
        /// </summary>
        private const float FacadeWidth = 8.1f, FacadeHeight = 30f, FacadeBelowGround = 6f;

        private sealed class FacadeFace
        {
            public Vector3 Normal, Right, A, B; // A y B: extremos izquierdo y derecho
            public float Ground;
            public bool Done;
            public Vector3[] City;
            public Vector2[] Uvs;
            public readonly List<int> Corners = new List<int>();
        }

        /// <summary>
        /// UV de fachada de los edificios. Los tramos seguidos en una misma línea, aunque sean de volúmenes distintos,
        /// comparten origen a lo ancho y cota (se escalona si el suelo cambia más de 1,2 m). Las azoteas usan la zona lisa.
        /// </summary>
        private void AddFacadeUvs(List<MeshFilter> filters)
        {
            var walls = new List<FacadeFace>();
            var meshes = new List<(MeshFilter Filter, Vector3[] Vertices, Vector2[] Uvs)>();
            foreach (MeshFilter filter in filters)
            {
                Mesh source = filter.sharedMesh;
                if (source == null || !source.isReadable) continue;
                Vector3[] sv = source.vertices;
                int[] tri = source.triangles;
                var vertices = new Vector3[tri.Length];
                var city = new Vector3[tri.Length];
                var uvs = new Vector2[tri.Length];
                float south = float.MaxValue;
                for (int i = 0; i < tri.Length; i++)
                {
                    vertices[i] = sv[tri[i]];
                    city[i] = transform.InverseTransformPoint(filter.transform.TransformPoint(vertices[i]));
                    south = Mathf.Min(south, city[i].z);
                }
                var planes = new Dictionary<(int, int, int), FacadeFace>();
                for (int i = 0; i + 2 < tri.Length; i += 3)
                {
                    Vector3 n = Vector3.Cross(city[i + 1] - city[i], city[i + 2] - city[i]).normalized;
                    if (Mathf.Abs(n.y) > 0.7f)
                    {
                        for (int k = i; k < i + 3; k++)
                            uvs[k] = new Vector2(city[k].x / FacadeWidth, 0.45f + (city[k].z - south) / FacadeHeight);
                        continue;
                    }
                    var key = (Mathf.RoundToInt(n.x * 100f), Mathf.RoundToInt(n.z * 100f), Mathf.RoundToInt(Vector3.Dot(n, city[i]) * 4f));
                    if (!planes.TryGetValue(key, out FacadeFace wall))
                    {
                        var flat = new Vector3(n.x, 0f, n.z).normalized;
                        planes[key] = wall = new FacadeFace
                        {
                            Normal = flat, Right = Vector3.Cross(Vector3.up, -flat), City = city, Uvs = uvs, A = city[i], B = city[i]
                        };
                    }
                    for (int k = i; k < i + 3; k++)
                    {
                        wall.Corners.Add(k);
                        if (Vector3.Dot(city[k], wall.Right) < Vector3.Dot(wall.A, wall.Right)) wall.A = city[k];
                        if (Vector3.Dot(city[k], wall.Right) > Vector3.Dot(wall.B, wall.Right)) wall.B = city[k];
                    }
                }
                foreach (FacadeFace wall in planes.Values)
                {
                    wall.Ground = 0.5f * (GroundAt(wall.A.x, wall.A.z) + GroundAt(wall.B.x, wall.B.z));
                    walls.Add(wall);
                }
                meshes.Add((filter, vertices, uvs));
            }

            // De la pared más larga a la más corta, cada una arrastra a las que la continúan en su misma línea.
            walls.Sort((p, q) => (q.B - q.A).sqrMagnitude.CompareTo((p.B - p.A).sqrMagnitude));
            foreach (FacadeFace seed in walls)
            {
                if (seed.Done) continue;
                seed.Done = true;
                var line = new List<FacadeFace> { seed };
                float from = Vector3.Dot(seed.A, seed.Right), to = Vector3.Dot(seed.B, seed.Right);
                for (bool grown = true; grown;)
                {
                    grown = false;
                    foreach (FacadeFace wall in walls)
                    {
                        if (wall.Done || Vector3.Dot(wall.Normal, seed.Normal) < 0.995f) continue;
                        if (Mathf.Abs(Vector3.Dot(wall.A - seed.A, seed.Normal)) > 0.6f ||
                            Mathf.Abs(Vector3.Dot(wall.B - seed.A, seed.Normal)) > 0.6f) continue;
                        float a = Vector3.Dot(wall.A, seed.Right), b = Vector3.Dot(wall.B, seed.Right);
                        if (a > to + 1f || b < from - 1f) continue;
                        from = Mathf.Min(from, a);
                        to = Mathf.Max(to, b);
                        wall.Done = grown = true;
                        line.Add(wall);
                    }
                }

                line.Sort((p, q) => Vector3.Dot(p.A + p.B, seed.Right).CompareTo(Vector3.Dot(q.A + q.B, seed.Right)));
                for (int first = 0; first < line.Count;)
                {
                    float low = line[first].Ground, high = low;
                    int end = first + 1;
                    while (end < line.Count && Mathf.Max(high, line[end].Ground) - Mathf.Min(low, line[end].Ground) <= 1.2f)
                    {
                        low = Mathf.Min(low, line[end].Ground);
                        high = Mathf.Max(high, line[end].Ground);
                        end++;
                    }
                    for (; first < end; first++)
                    {
                        FacadeFace wall = line[first];
                        foreach (int k in wall.Corners)
                            wall.Uvs[k] = new Vector2((Vector3.Dot(wall.City[k], seed.Right) - from) / FacadeWidth,
                                (wall.City[k].y - 0.5f * (low + high) + FacadeBelowGround) / FacadeHeight);
                    }
                }
            }

            foreach ((MeshFilter filter, Vector3[] vertices, Vector2[] uvs) in meshes)
            {
                var triangles = new int[vertices.Length];
                for (int i = 0; i < triangles.Length; i++) triangles[i] = i;
                var mesh = new Mesh { name = filter.sharedMesh.name + "_fachada", hideFlags = HideFlags.DontSave, indexFormat = IndexFormat.UInt32 };
                mesh.vertices = vertices;
                mesh.uv = uvs;
                mesh.triangles = triangles;
                mesh.RecalculateNormals();
                mesh.RecalculateTangents();
                mesh.RecalculateBounds();
                _meshes.Add(mesh);
                filter.sharedMesh = mesh;
            }
        }

        private void AddBarrier(List<BuildingPart> walls, Transform parent)
        {
            if (walls.Count == 0) return;
            WallBarrierMesh barrier = WallBarrier.Build(walls);
            if (barrier.VertexCount == 0) return;
            var vertices = new Vector3[barrier.VertexCount];
            for (int v = 0; v < vertices.Length; v++)
                vertices[v] = new Vector3(barrier.Vertices[v * 3], barrier.Vertices[v * 3 + 1], barrier.Vertices[v * 3 + 2]);
            var mesh = new Mesh { name = "Muralla_Barrera", hideFlags = HideFlags.DontSave };
            if (vertices.Length > 65000) mesh.indexFormat = IndexFormat.UInt32;
            mesh.vertices = vertices;
            mesh.SetTriangles(barrier.Triangles, 0);
            mesh.RecalculateBounds();
            _meshes.Add(mesh);
            var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshCollider>().sharedMesh = mesh;
        }

        private void OnDisable()
        {
            Clear();
        }

        public void Build()
        {
            Clear();
            if (buildingModel != null)
            {
                BuildModel(Time.realtimeSinceStartup);
                return;
            }
            if (roofs == null || meta == null) throw new InvalidOperationException("CityBlocks sin datos de tejados asignados.");
            float start = Time.realtimeSinceStartup;

            _meta = JsonUtility.FromJson<Meta>(meta.text);
            if (_meta.rowOrder != "north-to-south") throw new InvalidOperationException($"Orden de filas no soportado: {_meta.rowOrder}");
            byte[] bytes = roofs.bytes;
            int cells = _meta.columns * _meta.rows;
            if (bytes.Length != cells * sizeof(float)) throw new InvalidOperationException("El archivo de tejados no cuadra con sus metadatos.");
            _roofs = new float[cells];
            Buffer.BlockCopy(bytes, 0, _roofs, 0, bytes.Length);
            if (useFootprints)
            {
                BuildFootprints(start);
                return;
            }
            int builtBeforeRounding = 0;
            foreach (float h in _roofs) if (!float.IsNaN(h)) builtBeforeRounding++;
            _cuts = null;
            _openingRoofs = _roofs;
            if (cornerRounding > 0)
            {
                // Chaflán diagonal en cada esquina saliente: se quitan las celdas que caen detrás de la diagonal y
                // las que ella parte por la mitad se levantan como triángulo. Las ventanas se dibujan sobre
                // los muros rectos, así que para ellas esas celdas partidas cuentan como vacías.
                ChamferResult chamfer = Qazrix.Simulation.World.CornerRounding.Chamfer(_roofs, _meta.columns, _meta.rows, cornerRounding,
                    roofStep > 0f ? roofStep : float.PositiveInfinity);
                _roofs = chamfer.Roofs;
                _cuts = chamfer.Cuts;
                _openingRoofs = (float[])_roofs.Clone();
                for (int i = 0; i < _cuts.Length; i++) if (_cuts[i] != 0) _openingRoofs[i] = float.NaN;
                CutCells = chamfer.CutCells;
                FilledCells = chamfer.FilledCells;
            }
            else
            {
                CutCells = 0;
                FilledCells = 0;
            }

            int built = 0;
            float lowest = float.MaxValue;
            foreach (float h in _roofs)
            {
                if (float.IsNaN(h)) continue;
                built++;
                if (h < lowest) lowest = h;
            }
            BuiltCells = built;
            // Una celda partida por la diagonal pierde la mitad de su superficie. Las celdas vacías rellenadas
            // en un rincón cuentan como construidas en `built` pero no estaban: no son celdas quitadas.
            CellsRemovedByRounding = builtBeforeRounding - (built - FilledCells) + CutCells / 2;

            // Pie de muro en cada esquina: el terreno bajo ella, algo hundido.
            int stride = _meta.columns + 1;
            var bases = new float[stride * (_meta.rows + 1)];
            var grounds = new float[bases.Length];
            for (int j = 0; j <= _meta.rows; j++)
            {
                for (int i = 0; i <= _meta.columns; i++)
                {
                    float x = _meta.localWestX + i * _meta.cellSize;
                    float z = _meta.localNorthZ - j * _meta.cellSize;
                    float ground = terrain != null
                        ? terrain.SampleHeight(new Vector3(x, 0f, z)) + terrain.transform.position.y
                        : lowest - 20f;
                    grounds[j * stride + i] = ground;
                    bases[j * stride + i] = ground - sinkBelowGround;
                }
            }

            List<BlockMeshChunk> chunks = BlockMesher.Build(_roofs, _meta.columns, _meta.rows, _meta.cellSize,
                _meta.localWestX, _meta.localNorthZ, bases, chunkCells, roofStep > 0f ? roofStep : float.PositiveInfinity, _cuts);

            int triangles = 0;
            for (int n = 0; n < chunks.Count; n++)
            {
                BlockMeshChunk chunk = chunks[n];
                var vertices = new Vector3[chunk.VertexCount];
                for (int v = 0; v < vertices.Length; v++)
                    vertices[v] = new Vector3(chunk.Vertices[v * 3], chunk.Vertices[v * 3 + 1], chunk.Vertices[v * 3 + 2]);

                var mesh = new Mesh { name = $"Ciudad_{n:000}", hideFlags = HideFlags.DontSave };
                if (vertices.Length > 65000) mesh.indexFormat = IndexFormat.UInt32;
                mesh.vertices = vertices;
                mesh.subMeshCount = 2;
                mesh.SetTriangles(chunk.RoofTriangles, 0);
                mesh.SetTriangles(chunk.WallTriangles, 1);

                float[] flatUvs = BlockMesher.Uvs(chunk, textureMeters > 0f ? textureMeters : 3f);
                var uvs = new Vector2[vertices.Length];
                for (int v = 0; v < uvs.Length; v++) uvs[v] = new Vector2(flatUvs[v * 2], flatUvs[v * 2 + 1]);
                mesh.uv = uvs;

                mesh.RecalculateNormals();
                mesh.RecalculateTangents(); // el mapa de relieve del muro las necesita
                mesh.RecalculateBounds();
                _meshes.Add(mesh);
                triangles += (chunk.RoofTriangles.Length + chunk.WallTriangles.Length) / 3;

                var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                go.AddComponent<MeshRenderer>().sharedMaterials = new[] { roofMaterial, wallMaterial };
                if (withColliders) go.AddComponent<MeshCollider>().sharedMesh = mesh;
            }

            if (openingMaterial != null && terrain != null) triangles += BuildOpenings(grounds);

            ChunkCount = chunks.Count;
            TriangleCount = triangles;
            BuildSeconds = Time.realtimeSinceStartup - start;
        }

        /// <summary>
        /// Levanta cada edificio como un polígono de lados rectos (<see cref="BuildingFootprints"/>): paredes que pueden ir
        /// en diagonal, esquinas cortadas y tejado plano. Colisiones y huecos salen de esas mismas paredes.
        /// </summary>
        private void BuildFootprints(float start)
        {
            int built = 0;
            float lowest = float.MaxValue;
            foreach (float h in _roofs)
            {
                if (float.IsNaN(h)) continue;
                built++;
                if (h < lowest) lowest = h;
            }
            BuiltCells = built;
            CellsRemovedByRounding = 0;
            CutCells = 0;
            FilledCells = 0;
            _cuts = null;
            _openingRoofs = _roofs;

            var options = new FootprintOptions
            {
                Tolerance = footprintTolerance,
                ChamferSize = footprintChamfer,
                Step = roofStep > 0f ? roofStep : float.PositiveInfinity
            };
            _parts = BuildingFootprints.Extract(_roofs, _meta.columns, _meta.rows, _meta.cellSize, _meta.localWestX, _meta.localNorthZ, options);
            _clearAreas = null;
            List<BuildingPart> active = _parts; // los volúmenes que se levantan (la lista completa conserva su numeración)
            if (clearAreaData != null && clearAreaData.Length > 0)
            {
                var clears = new List<SanJorgeArea>();
                foreach (TextAsset asset in clearAreaData) if (asset != null) clears.Add(SanJorgeData.Parse(asset.text).ToArea());
                active = _parts.FindAll(p => !clears.Exists(c => c.Contains(p.Centre.X, p.Centre.Z)));
                active = CarveSolidModels(active, clears, options);
            }
            ExcludedPartCount = _parts.Count - active.Count;
            _built = new HashSet<BuildingPart>(active);
            _index = new FootprintIndex(active);

            float fallback = lowest - 20f;
            Func<double, double, float> ground = (x, z) => terrain != null
                ? terrain.SampleHeight(new Vector3((float)x, 0f, (float)z)) + terrain.transform.position.y
                : fallback;

            // Edificios con foto: sus paredes usan la imagen como material, sin deformarla (se repite a lo ancho).
            var photoParts = new Dictionary<BuildingPart, int>();
            var photoAspects = new List<double>();
            var photoMaterials = new List<Material>();
            foreach (FacadePhoto photo in facadePhotos)
            {
                if (photo == null || photo.material == null || photo.material.mainTexture == null) continue;
                BuildingPart target = _index.At(photo.point.x, photo.point.y);
                if (target == null)
                {
                    Debug.LogWarning($"[Qazrix] No hay edificio en ({photo.point.x:0.0}, {photo.point.y:0.0}) para la foto «{photo.name}».");
                    continue;
                }
                if (photoParts.ContainsKey(target)) continue;
                photoParts[target] = photoAspects.Count;
                photoAspects.Add((double)photo.material.mainTexture.width / photo.material.mainTexture.height);
                photoMaterials.Add(photo.material);
            }
            FacadePhotoCount = photoParts.Count;
            var wallMaterials = new List<Material> { roofMaterial, wallMaterial };
            wallMaterials.AddRange(photoMaterials);

            // Murallas (índices de edificio de city_parts.json): van aparte, con su propio collider, para que ni se escalen ni se salven.
            var wallList = new List<BuildingPart>();
            foreach (int id in wallParts)
                if (id >= 0 && id < _parts.Count && !wallList.Contains(_parts[id])
                    && !InClearRects((float)_parts[id].Centre.X, (float)_parts[id].Centre.Z)) wallList.Add(_parts[id]); // lo despejado no se levanta
            WallPartCount = wallList.Count;
            var wallSet = new HashSet<BuildingPart>(wallList);
            List<BuildingPart> mainParts = wallSet.Count == 0 ? active : active.FindAll(p => !wallSet.Contains(p));

            _doors.Clear();
            var facades = new List<MeshFilter>();
            foreach (Vector2 point in doorPoints)
            {
                DoorPlacement door = DoorPlanner.Place(_index, point.x, point.y, ground);
                if (door == null || wallSet.Contains(door.Part))
                {
                    Debug.LogWarning($"[Qazrix] No hay pared libre donde abrir la puerta de ({point.x:0.0}, {point.y:0.0}).");
                    continue;
                }
                _doors.Add(door);
            }

            List<FootprintChunk> chunks = FootprintMesher.Build(mainParts, ground, sinkBelowGround,
                chunkCells * _meta.cellSize, textureMeters > 0f ? textureMeters : 3f, 3.0, photoParts, photoAspects, _doors);

            int triangles = 0;
            for (int n = 0; n < chunks.Count; n++)
            {
                FootprintChunk chunk = chunks[n];
                var vertices = new Vector3[chunk.VertexCount];
                var uvs = new Vector2[chunk.VertexCount];
                for (int v = 0; v < vertices.Length; v++)
                {
                    vertices[v] = new Vector3(chunk.Vertices[v * 3], chunk.Vertices[v * 3 + 1], chunk.Vertices[v * 3 + 2]);
                    uvs[v] = new Vector2(chunk.Uvs[v * 2], chunk.Uvs[v * 2 + 1]);
                }

                var mesh = new Mesh { name = $"Ciudad_{n:000}", hideFlags = HideFlags.DontSave };
                if (vertices.Length > 65000) mesh.indexFormat = IndexFormat.UInt32;
                mesh.vertices = vertices;
                mesh.subMeshCount = 2 + photoMaterials.Count;
                mesh.SetTriangles(chunk.RoofTriangles, 0);
                mesh.SetTriangles(chunk.WallTriangles, 1);
                for (int k = 0; k < photoMaterials.Count; k++) mesh.SetTriangles(chunk.PhotoWallTriangles[k], 2 + k);
                mesh.uv = uvs;
                mesh.RecalculateNormals();
                mesh.RecalculateTangents(); // el mapa de relieve del muro las necesita
                mesh.RecalculateBounds();
                _meshes.Add(mesh);
                triangles += (chunk.RoofTriangles.Length + chunk.WallTriangles.Length) / 3;
                for (int k = 0; k < photoMaterials.Count; k++) triangles += chunk.PhotoWallTriangles[k].Length / 3;

                var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                go.AddComponent<MeshRenderer>().sharedMaterials = wallMaterials.ToArray();
                if (withColliders) go.AddComponent<MeshCollider>().sharedMesh = mesh;
            }

            if (wallList.Count > 0) triangles += BuildWalls(wallList, ground);
            foreach (DoorPlacement door in _doors) BuildDoor(door);

            // Unos pocos matacanes (visuales, sin colisión), en torres y en algunos edificios altos.
            var towerRules = new FacadeOpeningRules();
            var machicolationRules = new MachicolationRules();
            List<Machicolation> machicolations = withMachicolations
                ? MachicolationPlanner.Place(active, _index, ground, towerRules, machicolationRules)
                : new List<Machicolation>();
            MachicolationCount = machicolations.Count;
            _machicolations = machicolations;

            // Sin ventanas dibujadas sobre las paredes que ya llevan la foto (la foto tiene las suyas).
            var partsWithoutPhoto = active.FindAll(part => !photoParts.ContainsKey(part));
            if (openingMaterial != null && terrain != null)
            {
                List<FacadeOpening> openings = FootprintOpenings.Place(partsWithoutPhoto, ground, towerRules, 3.0, machicolations, machicolationRules);
                // Ni ventanas ni saeteras sobre el hueco de una puerta ni a su lado inmediato.
                openings.RemoveAll(o => _doors.Exists(d =>
                    (o.X - d.X) * (o.X - d.X) + (o.Z - d.Z) * (o.Z - d.Z) < (d.Width * 0.5 + 1.0) * (d.Width * 0.5 + 1.0)
                    && o.NormalX * d.NormalX + o.NormalZ * d.NormalZ > 0.9));
                triangles += BuildOpeningMesh(openings);
            }
            if (machicolations.Count > 0) triangles += BuildMachicolationMeshes(machicolations, machicolationRules);
            if (withColliders && machicolations.Count > 0) BuildMachicolationColliders(machicolations, machicolationRules);

            ChunkCount = chunks.Count;
            TriangleCount = triangles;
            BuildSeconds = Time.realtimeSinceStartup - start;
        }

        /// <summary>
        /// La hoja de una puerta en su hueco: de madera, sobre goznes en un lado, con un collider sólido y un disparador algo mayor
        /// para poder interactuar con ella (<see cref="DoorPortal"/>: solo se abre con la llave).
        /// </summary>
        private void BuildDoor(DoorPlacement d)
        {
            var normal = new Vector3((float)d.NormalX, 0f, (float)d.NormalZ);
            var root = new GameObject("Puerta") { hideFlags = HideFlags.DontSave };
            root.transform.SetParent(transform, false);
            root.transform.SetPositionAndRotation(new Vector3((float)d.X, (float)d.GroundY, (float)d.Z), Quaternion.LookRotation(normal, Vector3.up));

            float width = (float)d.Width, height = (float)d.Height;
            var hinge = new GameObject("Goznes").transform;
            hinge.SetParent(root.transform, false);
            hinge.localPosition = new Vector3(width * 0.5f, 0f, -0.04f); // goznes a la derecha de quien la mira desde fuera

            var leaf = GameObject.CreatePrimitive(PrimitiveType.Cube);
            leaf.name = "Hoja";
            leaf.transform.SetParent(hinge, false);
            leaf.transform.localPosition = new Vector3(-width * 0.5f, height * 0.5f, 0f);
            leaf.transform.localScale = new Vector3(width - 0.04f, height - 0.02f, 0.12f);
            var wood = new Material(wallMaterial) { name = "Puerta_Madera" };
            foreach (string property in new[] { "_BaseMap", "_MainTex", "_BumpMap" })
                if (wood.HasProperty(property)) wood.SetTexture(property, null);
            if (wood.HasProperty("_BaseColor")) wood.SetColor("_BaseColor", new Color(0.30f, 0.18f, 0.09f));
            if (wood.HasProperty("_Color")) wood.SetColor("_Color", new Color(0.30f, 0.18f, 0.09f));
            leaf.GetComponent<MeshRenderer>().sharedMaterial = wood;

            var zone = root.AddComponent<BoxCollider>(); // delante de la puerta: ahí se pulsa para abrirla
            zone.isTrigger = true;
            zone.center = new Vector3(0f, height * 0.5f, 0.6f);
            zone.size = new Vector3(width + 0.6f, height, 1.4f);

            var portal = root.AddComponent<DoorPortal>();
            portal.Configure(hinge, leaf.GetComponent<Collider>(), 1f); // gira hacia fuera
        }

        /// <summary>
        /// La muralla: sus paredes y tejado (mismos materiales que el resto) con collider propio, más una barrera invisible sobre
        /// el tejado (<see cref="WallBarrier"/>). Todo cuelga de «Ciudad_Muralla», marcado como <see cref="UnbreachableWall"/>: la
        /// trepada no lo toma por pared escalable.
        /// </summary>
        private int BuildWalls(List<BuildingPart> walls, Func<double, double, float> ground)
        {
            var root = new GameObject("Ciudad_Muralla") { hideFlags = HideFlags.DontSave, isStatic = true };
            root.transform.SetParent(transform, false);
            root.AddComponent<UnbreachableWall>();

            int triangles = 0;
            List<FootprintChunk> chunks = FootprintMesher.Build(walls, ground, sinkBelowGround,
                chunkCells * _meta.cellSize, textureMeters > 0f ? textureMeters : 3f);
            for (int n = 0; n < chunks.Count; n++)
            {
                FootprintChunk chunk = chunks[n];
                var vertices = new Vector3[chunk.VertexCount];
                var uvs = new Vector2[chunk.VertexCount];
                for (int v = 0; v < vertices.Length; v++)
                {
                    vertices[v] = new Vector3(chunk.Vertices[v * 3], chunk.Vertices[v * 3 + 1], chunk.Vertices[v * 3 + 2]);
                    uvs[v] = new Vector2(chunk.Uvs[v * 2], chunk.Uvs[v * 2 + 1]);
                }
                var mesh = new Mesh { name = $"Muralla_{n:000}", hideFlags = HideFlags.DontSave };
                if (vertices.Length > 65000) mesh.indexFormat = IndexFormat.UInt32;
                mesh.vertices = vertices;
                mesh.subMeshCount = 2;
                mesh.SetTriangles(chunk.RoofTriangles, 0);
                mesh.SetTriangles(chunk.WallTriangles, 1);
                mesh.uv = uvs;
                mesh.RecalculateNormals();
                mesh.RecalculateTangents();
                mesh.RecalculateBounds();
                _meshes.Add(mesh);
                triangles += (chunk.RoofTriangles.Length + chunk.WallTriangles.Length) / 3;

                var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                go.transform.SetParent(root.transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                go.AddComponent<MeshRenderer>().sharedMaterials = new[] { roofMaterial, wallMaterial };
                if (withColliders) go.AddComponent<MeshCollider>().sharedMesh = mesh;
            }

            if (withColliders)
            {
                WallBarrierMesh barrier = WallBarrier.Build(walls);
                if (barrier.VertexCount > 0)
                {
                    var vertices = new Vector3[barrier.VertexCount];
                    for (int v = 0; v < vertices.Length; v++)
                        vertices[v] = new Vector3(barrier.Vertices[v * 3], barrier.Vertices[v * 3 + 1], barrier.Vertices[v * 3 + 2]);
                    var mesh = new Mesh { name = "Muralla_Barrera", hideFlags = HideFlags.DontSave };
                    mesh.vertices = vertices;
                    mesh.SetTriangles(barrier.Triangles, 0);
                    mesh.RecalculateBounds();
                    _meshes.Add(mesh);

                    var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                    go.transform.SetParent(root.transform, false);
                    go.AddComponent<MeshCollider>().sharedMesh = mesh; // sin MeshRenderer: invisible
                }
            }
            return triangles;
        }

        /// <summary>Matacanes de la ciudad: una malla de piedra (material del muro) y otra con los recuadros oscuros del suelo. Sin colisionador.</summary>
        private int BuildMachicolationMeshes(List<Machicolation> machicolations, MachicolationRules rules)
        {
            MachicolationMesh data = MachicolationMesher.Build(machicolations, rules, textureMeters > 0f ? textureMeters : 3f);
            int triangles = 0;

            if (data.Triangles.Length > 0)
            {
                Mesh mesh = MeshOf("Ciudad_Matacanes", data.Vertices, data.Uvs, data.Triangles);
                var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                go.AddComponent<MeshRenderer>().sharedMaterial = wallMaterial;
                triangles += data.Triangles.Length / 3;
            }

            if (data.HoleTriangles.Length > 0 && openingMaterial != null)
            {
                Mesh mesh = MeshOf("Ciudad_Matacanes_Huecos", data.HoleVertices, data.HoleUvs, data.HoleTriangles);
                var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                var renderer = go.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = openingMaterial;
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                triangles += data.HoleTriangles.Length / 3;
            }
            return triangles;
        }

        /// <summary>
        /// Suelo y pretil de cada matacán, para poder posarse dentro. Van en la capa <see cref="MachicolationLayer"/>:
        /// el cuerpo y el suelo las pisan, pero la trepada no las toma por pared (ver PlayerWallClimb), así que subir
        /// por la fachada sigue pasando junto al matacán como antes.
        /// </summary>
        private void BuildMachicolationColliders(List<Machicolation> machicolations, MachicolationRules rules)
        {
            var root = new GameObject("Ciudad_Matacanes_Colision") { hideFlags = HideFlags.DontSave, isStatic = true };
            root.layer = MachicolationLayer;
            root.transform.SetParent(transform, false);
            foreach (Machicolation m in machicolations)
            {
                var normal = new Vector3(m.NormalX, 0f, m.NormalZ);
                var tangent = new Vector3(m.TangentX, 0f, m.TangentZ);
                foreach (MachicolationBox box in MachicolationColliders.Build(m, rules))
                {
                    var go = new GameObject(box.Name) { hideFlags = HideFlags.DontSave, isStatic = true, layer = MachicolationLayer };
                    go.transform.SetParent(root.transform, false);
                    go.transform.position = new Vector3((float)m.X, (float)box.CentreY, (float)m.Z)
                        + tangent * (float)box.CentreAlong + normal * (float)box.CentreOut;
                    go.transform.rotation = Quaternion.LookRotation(normal, Vector3.up); // x: sobre la pared, z: hacia fuera
                    go.AddComponent<BoxCollider>().size = new Vector3((float)box.SizeAlong, (float)box.SizeY, (float)box.SizeOut);
                }
            }
        }

        /// <summary>Capa de las colisiones de los matacanes (sin nombre en el proyecto): la trepada no las ve.</summary>
        public const int MachicolationLayer = 29;

        private Mesh MeshOf(string name, float[] flatVertices, float[] flatUvs, int[] triangles)
        {
            var vertices = new Vector3[flatVertices.Length / 3];
            var uvs = new Vector2[vertices.Length];
            for (int v = 0; v < vertices.Length; v++)
            {
                vertices[v] = new Vector3(flatVertices[v * 3], flatVertices[v * 3 + 1], flatVertices[v * 3 + 2]);
                uvs[v] = new Vector2(flatUvs[v * 2], flatUvs[v * 2 + 1]);
            }
            var mesh = new Mesh { name = name, hideFlags = HideFlags.DontSave };
            if (vertices.Length > 65000) mesh.indexFormat = IndexFormat.UInt32;
            mesh.vertices = vertices;
            mesh.uv = uvs;
            mesh.SetTriangles(triangles, 0);
            mesh.RecalculateNormals();
            mesh.RecalculateTangents(); // el mapa de relieve del muro las necesita
            mesh.RecalculateBounds();
            _meshes.Add(mesh);
            return mesh;
        }

        /// <summary>
        /// Una sola malla con un recuadro por hueco, separado 3 cm del muro. Es un dibujo: no abre el
        /// muro ni lleva colisionador, así que no cambia ni la trepada ni la navegación.
        /// </summary>
        private int BuildOpenings(float[] grounds)
        {
            return BuildOpeningMesh(FacadeOpenings.Place(_openingRoofs, _meta.columns, _meta.rows, _meta.cellSize,
                _meta.localWestX, _meta.localNorthZ, grounds, roofStep > 0f ? roofStep : float.PositiveInfinity,
                new FacadeOpeningRules()));
        }

        private int BuildOpeningMesh(List<FacadeOpening> openings)
        {
            if (openings.Count == 0) return 0;

            var vertices = new Vector3[openings.Count * 4];
            var normals = new Vector3[vertices.Length];
            var uvs = new Vector2[vertices.Length];
            var indices = new int[openings.Count * 6];
            int windows = 0;

            for (int n = 0; n < openings.Count; n++)
            {
                FacadeOpening o = openings[n];
                bool slit = o.Kind == OpeningKind.ArrowSlit;
                if (!slit) windows++;
                Vector2 size = slit ? ArrowSlitSize : WindowSize;
                var normal = new Vector3(o.NormalX, 0f, o.NormalZ);
                Vector3 centre = new Vector3(o.X, o.Y, o.Z) + normal * 0.03f;
                Vector3 right = Vector3.Cross(Vector3.up, normal) * (size.x * 0.5f);
                Vector3 up = Vector3.up * (size.y * 0.5f);
                float u0 = slit ? 0.5f : 0f, u1 = u0 + 0.5f;

                int v = n * 4;
                vertices[v] = centre - right - up; uvs[v] = new Vector2(u0, 0f);
                vertices[v + 1] = centre + right - up; uvs[v + 1] = new Vector2(u1, 0f);
                vertices[v + 2] = centre - right + up; uvs[v + 2] = new Vector2(u0, 1f);
                vertices[v + 3] = centre + right + up; uvs[v + 3] = new Vector2(u1, 1f);
                for (int k = 0; k < 4; k++) normals[v + k] = normal;

                int t = n * 6;
                indices[t] = v; indices[t + 1] = v + 3; indices[t + 2] = v + 2;
                indices[t + 3] = v; indices[t + 4] = v + 1; indices[t + 5] = v + 3;
            }

            var mesh = new Mesh { name = "Ciudad_Huecos", hideFlags = HideFlags.DontSave };
            if (vertices.Length > 65000) mesh.indexFormat = IndexFormat.UInt32;
            mesh.vertices = vertices;
            mesh.normals = normals;
            mesh.uv = uvs;
            mesh.SetTriangles(indices, 0);
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            _meshes.Add(mesh);

            var go = new GameObject(mesh.name) { hideFlags = HideFlags.DontSave, isStatic = true };
            go.transform.SetParent(transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = openingMaterial;
            renderer.shadowCastingMode = ShadowCastingMode.Off;

            WindowCount = windows;
            ArrowSlitCount = openings.Count - windows;
            return openings.Count * 2;
        }

        private void Clear()
        {
            for (int i = transform.childCount - 1; i >= 0; i--) DestroyNow(transform.GetChild(i).gameObject);
            foreach (Mesh mesh in _meshes) DestroyNow(mesh);
            _meshes.Clear();
            ChunkCount = 0;
            TriangleCount = 0;
            WindowCount = 0;
            ArrowSlitCount = 0;
            _parts = null;
            _zoneCells = null;
            _wallIds.Clear();
            _built = null;
            _index = null;
            _machicolations = null;
            MachicolationCount = 0;
            FacadePhotoCount = 0;
            _doors.Clear();
        }

        private static void DestroyNow(UnityEngine.Object target)
        {
            if (target == null) return;
            if (Application.isPlaying) Destroy(target);
            else DestroyImmediate(target);
        }

        /// <summary>
        /// Celda cortada en diagonal más cercana al punto dado (plano XZ): su centro, a la altura del tejado, y la
        /// dirección horizontal hacia fuera del edificio por esa esquina. Sirve para encuadrar un chaflán.
        /// </summary>
        public bool TryFindCutCorner(Vector3 near, out Vector3 center, out Vector3 outward)
        {
            center = Vector3.zero;
            outward = Vector3.zero;
            if (_cuts == null || _roofs == null) return false;

            float best = float.MaxValue;
            for (int r = 0; r < _meta.rows; r++)
            {
                for (int c = 0; c < _meta.columns; c++)
                {
                    byte cut = _cuts[r * _meta.columns + c];
                    if (cut == 0) continue;
                    float x = _meta.localWestX + (c + 0.5f) * _meta.cellSize;
                    float z = _meta.localNorthZ - (r + 0.5f) * _meta.cellSize;
                    float distance = (x - near.x) * (x - near.x) + (z - near.z) * (z - near.z);
                    if (distance >= best) continue;
                    best = distance;
                    center = new Vector3(x, _roofs[r * _meta.columns + c], z);
                    // 1 = noroeste, 2 = noreste, 3 = sureste, 4 = suroeste (z crece hacia el norte).
                    outward = new Vector3(cut == 1 || cut == 4 ? -1f : 1f, 0f, cut == 1 || cut == 2 ? 1f : -1f).normalized;
                }
            }
            return best < float.MaxValue;
        }

        /// <summary>¿Hay edificio en ese punto local?</summary>
        public bool HasBuildingAt(float x, float z)
        {
            if (_roofs == null) return false;
            if (InClearRects(x, z)) return true;
            if (_zoneCells != null && _zoneCells.Contains((Mathf.FloorToInt(x), Mathf.FloorToInt(z)))) return true;
            if (_index != null) return _index.Contains(x, z);
            int column = Mathf.FloorToInt((x - _meta.localWestX) / _meta.cellSize);
            int row = Mathf.FloorToInt((_meta.localNorthZ - z) / _meta.cellSize);
            return BlockMesher.IsBuilt(_roofs, _meta.columns, _meta.rows, column, row);
        }

        /// <summary>¿Está libre de edificios un círculo de ese radio? Fuera de la rejilla cuenta como libre.</summary>
        public bool IsClear(float x, float z, float radius)
        {
            if (_roofs == null) return true;
            float step = _meta.cellSize;
            for (float dz = -radius; dz <= radius; dz += step)
                for (float dx = -radius; dx <= radius; dx += step)
                    if (dx * dx + dz * dz <= radius * radius && HasBuildingAt(x + dx, z + dz))
                        return false;
            return true;
        }

        /// <summary>Punto despejado más cercano al indicado; si no lo encuentra, devuelve el propio punto.</summary>
        public Vector2 FindOpen(float x, float z, float radius, float maxSearch = 80f)
        {
            if (IsClear(x, z, radius)) return new Vector2(x, z);
            for (float ring = 1f; ring <= maxSearch; ring += 1f)
            {
                int steps = Mathf.Max(8, Mathf.CeilToInt(2f * Mathf.PI * ring));
                for (int s = 0; s < steps; s++)
                {
                    float angle = 2f * Mathf.PI * s / steps;
                    float px = x + Mathf.Cos(angle) * ring, pz = z + Mathf.Sin(angle) * ring;
                    if (IsClear(px, pz, radius)) return new Vector2(px, pz);
                }
            }
            return new Vector2(x, z);
        }
    }
}
