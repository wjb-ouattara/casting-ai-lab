using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// <summary>
/// Construit la scène « Inspection » par code : chaîne, pièce, caméra ; le décor est dans BuildDecor.cs.
/// Menu : Casting AI Lab → Construire la scène. En ligne de commande : -executeMethod BuildScene.Build
/// ATTENTION : relancer ce script ÉCRASE la scène ; toute modification passe par ce fichier.
/// </summary>
public static class BuildScene
{
    public const string ScenePath = "Assets/Scenes/Inspection.unity";
    const string PrefabPath = "Assets/Prefabs/Piece.prefab";
    const string MaterialsDir = "Assets/Materials";

    // Échelle réelle (mètres). Le tapis suit l'axe X, son dessus est en Y = 0 ; le poste d'inspection est en X = 0.
    // HYPOTHÈSE : Ø 25 cm pour les roues de pompe du dataset (taille réelle non trouvée) ; réglable ici seulement.
    const float PieceDiameter = 0.25f, PieceThickness = 0.05f;
    const string FaceMeshPath = "Assets/Meshes/DisquePhoto.asset";
    // Rayon du cercle découpé dans la photo, en fraction de sa largeur : 0,5 = cercle inscrit entier.
    // Ne pas réduire sans vérifier : les pièces sont ovales et les défauts sont souvent sur le bord.
    const float PhotoRadius = 0.5f;

    // Caméra de la scène (réglée sur les captures de CaptureScene).
    // Vue de trois quarts (comme une photo de produit) : on lit la longueur du tapis et la potence de profil.
    // Assez haute pour voir l'intérieur du bac de rejet, assez basse pour garder le fond de l'atelier.
    static readonly Vector3 CameraPosition = new Vector3(-0.75f, 0.75f, -0.95f);
    static readonly Vector3 CameraTarget = new Vector3(0.10f, 0.20f, 0.20f);
    const float CameraFov = 50f;

    // Ombres : distance courte = ombres fines (la résolution n'est plus étalée sur 50 m). Lissage des bords :
    // MSAA 2x, à repasser à 1 si la scène saccade sur le GPU intégré.
    const float ShadowDistance = 6f;
    const int Msaa = 2;

    [MenuItem("Casting AI Lab/Construire la scène")]
    public static void Build()
    {
        try
        {
            Directory.CreateDirectory("Assets/Scenes");
            Directory.CreateDirectory("Assets/Prefabs");
            Directory.CreateDirectory(MaterialsDir);
            AssetDatabase.Refresh();

            var scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);

            var beltMat = MakeMaterial("Tapis", new Color(0.24f, 0.25f, 0.27f), smoothness: 0.2f);
            var pieceMat = MakeMaterial("Piece", new Color(0.35f, 0.36f, 0.38f), metallic: 0.8f, smoothness: 0.5f);
            var faceMat = MakeUnlitMaterial("Face", new Color(0.55f, 0.56f, 0.58f));  // gris tant que la photo n'est pas chargée
            // Acier, gris et bleu acier : le vert et l'orange sont réservés aux décisions de la plateforme.
            var steel = MakeMaterial("Ejecteur", new Color(0.56f, 0.59f, 0.63f), metallic: 0.6f, smoothness: 0.45f);
            var steelDark = MakeMaterial("AcierSombre", new Color(0.30f, 0.32f, 0.35f), metallic: 0.5f, smoothness: 0.4f);
            var accent = MakeMaterial("PosteCamera", new Color(0.043f, 0.290f, 0.561f), smoothness: 0.35f);

            // Textures CC0 (couleur + normales), teintées par la palette. Tapis : un motif tous les ~50 cm.
            ApplyTexture(beltMat, "Rubber004", new Vector2(4f, 0.4f), normalStrength: 1.0f);  // motif de ~1 m
            ApplyTexture(steel, "Metal009", Vector2.one, normalStrength: 1.0f);
            // Rails et longerons (4 m) : brossage répété tous les ~50 cm au lieu d'être étiré sur toute la longueur.
            var rail = MakeMaterial("AcierRail", new Color(0.56f, 0.59f, 0.63f), metallic: 0.6f, smoothness: 0.45f);
            ApplyTexture(rail, "Metal009", new Vector2(8f, 1f), normalStrength: 1.0f);
            ApplyTexture(steelDark, "Metal027", Vector2.one, normalStrength: 0.8f);
            ApplyTexture(accent, "Metal027", Vector2.one, normalStrength: 0.4f);

            BuildDecor.Build();
            var line = BuildLine.Build(beltMat, steel, rail, steelDark, accent, PieceDiameter / 2f);

            var spawn = new GameObject("SpawnPoint").transform;
            spawn.position = new Vector3(-BuildLine.BeltLength / 2f + 0.2f, PieceThickness / 2f, 0);

            var prefab = MakePiecePrefab(pieceMat, faceMat);

            var cam = Camera.main;
            // Compromis : assez plongeante pour lire la photo de la pièce, assez horizontale pour voir le fond de l'atelier.
            cam.transform.position = CameraPosition;
            cam.transform.LookAt(CameraTarget);
            cam.fieldOfView = CameraFov;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = BuildDecor.Background;

            var bridge = new GameObject("SimulationBridge").AddComponent<SimulationBridge>();
            bridge.piecePrefab = prefab;
            bridge.spawnPoint = spawn;
            bridge.pieceRadius = PieceDiameter / 2f;
            bridge.pieceThickness = PieceThickness;
            bridge.cameraX = 0f;
            bridge.conveyorEndX = BuildLine.BeltLength / 2f + 0.06f;  // la pièce déborde un peu avant de basculer
            bridge.Speed = 0.6f;
            bridge.exitBin = line.exitBin;
            bridge.ejectDirection = new Vector3(0, 0, 1f);  // l'éjecteur est à l'avant : il pousse vers l'arrière
            bridge.ejectDistance = line.pusherTravel;
            bridge.ejectGap = line.pusherGap;
            bridge.ejectSpeed = 1.2f;
            bridge.ejector = line.pusher;
            bridge.rejectBin = line.rejectBin;
            bridge.ringLight = line.ring;
            bridge.ringOn = line.ringOn;
            bridge.ringOff = line.ringOff;
            bridge.spotLight = line.spot;

            ConfigureRendering();

            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
            AssetDatabase.SaveAssets();
            Debug.Log($"[BuildScene] scène enregistrée : {ScenePath}");
        }
        catch (System.Exception e)
        {
            Debug.LogException(e);
            if (Application.isBatchMode) EditorApplication.Exit(1);
            throw;
        }
    }

    /// <summary>Distance des ombres et lissage des bords, pour tous les niveaux de qualité (l'export web utilise « Mobile »).</summary>
    static void ConfigureRendering()
    {
        for (int i = 0; i < QualitySettings.count; i++)
        {
            if (QualitySettings.GetRenderPipelineAssetAt(i) is not UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset urp) continue;
            urp.shadowDistance = ShadowDistance;
            urp.msaaSampleCount = Msaa;
            EditorUtility.SetDirty(urp);
        }
    }

    static ConveyorPiece MakePiecePrefab(Material bodyMat, Material faceMat)
    {
        // La pièce = un corps (cylindre, épaisseur) + une face (disque) qui affichera la vraie photo du test.
        var root = new GameObject("Piece");

        var body = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        body.name = "Corps";
        Object.DestroyImmediate(body.GetComponent<Collider>());  // aucune physique : le mouvement est scripté
        body.transform.SetParent(root.transform, false);
        body.transform.localScale = new Vector3(PieceDiameter, PieceThickness / 2f, PieceDiameter);  // cylindre Unity : 2 de haut
        body.GetComponent<Renderer>().sharedMaterial = bodyMat;

        var face = new GameObject("Face");
        face.transform.SetParent(root.transform, false);
        face.transform.localPosition = new Vector3(0f, PieceThickness / 2f + 0.002f, 0f);  // juste au-dessus du corps
        face.AddComponent<MeshFilter>().sharedMesh = MakeFaceMesh();
        var faceRenderer = face.AddComponent<MeshRenderer>();
        faceRenderer.sharedMaterial = faceMat;
        faceRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;

        var piece = root.AddComponent<ConveyorPiece>();
        piece.face = faceRenderer;
        var prefab = PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
        Object.DestroyImmediate(root);
        return prefab.GetComponent<ConveyorPiece>();
    }

    /// <summary>
    /// Disque horizontal (normale vers +Y) dont la texture est le cercle inscrit dans la photo carrée :
    /// les coins de la photo disparaissent sans masque. Le haut de la photo est orienté vers le fond de la scène (+Z).
    /// </summary>
    static Mesh MakeFaceMesh()
    {
        const int segments = 96;
        float r = PieceDiameter / 2f;
        var vertices = new Vector3[segments + 1];
        var uv = new Vector2[segments + 1];
        var normals = new Vector3[segments + 1];
        var triangles = new int[segments * 3];
        vertices[0] = Vector3.zero;
        uv[0] = new Vector2(0.5f, 0.5f);
        normals[0] = Vector3.up;
        for (int i = 0; i < segments; i++)
        {
            float a = 2f * Mathf.PI * i / segments;
            float c = Mathf.Cos(a), s = Mathf.Sin(a);
            vertices[i + 1] = new Vector3(r * c, 0f, r * s);
            uv[i + 1] = new Vector2(0.5f + PhotoRadius * c, 0.5f + PhotoRadius * s);
            normals[i + 1] = Vector3.up;
            // Sens horaire vu du dessus : face visible depuis +Y (convention Unity).
            triangles[3 * i] = 0;
            triangles[3 * i + 1] = (i + 1) % segments + 1;
            triangles[3 * i + 2] = i + 1;
        }
        var mesh = new Mesh { name = "DisquePhoto", vertices = vertices, uv = uv, normals = normals, triangles = triangles };
        mesh.RecalculateBounds();

        Directory.CreateDirectory(Path.GetDirectoryName(FaceMeshPath));
        AssetDatabase.DeleteAsset(FaceMeshPath);
        AssetDatabase.CreateAsset(mesh, FaceMeshPath);
        return mesh;
    }

    const string TexturesDir = "Assets/Textures/CC0";  // textures ambientCG (CC0), voir CREDITS.md
    const float TextureMean = 0.8f;                    // luminosité moyenne des cartes « _Gris » préparées

    /// <summary>
    /// Ajoute une texture CC0 (couleur en niveaux de gris + normales) à un matériau éclairé. La teinte reste celle du
    /// matériau (palette de la plateforme), compensée de la luminosité moyenne de la texture. tiling : répétitions par face.
    /// </summary>
    internal static void ApplyTexture(Material mat, string assetId, Vector2 tiling, float normalStrength = 1f)
    {
        string dir = $"{TexturesDir}/{assetId}";
        var albedo = ImportTexture($"{dir}/{assetId}_Gris.jpg", normalMap: false);
        var normal = ImportTexture($"{dir}/{assetId}_NormalGL.jpg", normalMap: true);
        var tint = mat.GetColor("_BaseColor");
        mat.SetColor("_BaseColor", new Color(Mathf.Min(1f, tint.r / TextureMean), Mathf.Min(1f, tint.g / TextureMean),
                                             Mathf.Min(1f, tint.b / TextureMean), 1f));
        mat.SetTexture("_BaseMap", albedo);
        mat.SetTextureScale("_BaseMap", tiling);  // URP applique la même répétition à la carte de normales
        mat.SetTexture("_BumpMap", normal);
        mat.SetFloat("_BumpScale", normalStrength);
        mat.EnableKeyword("_NORMALMAP");
        EditorUtility.SetDirty(mat);
    }

    static Texture2D ImportTexture(string path, bool normalMap)
    {
        var importer = (TextureImporter)AssetImporter.GetAtPath(path)
                       ?? throw new FileNotFoundException($"Texture introuvable : {path} (voir {TexturesDir}/CREDITS.md)");
        var type = normalMap ? TextureImporterType.NormalMap : TextureImporterType.Default;
        if (importer.textureType != type || importer.maxTextureSize != 1024 || importer.wrapMode != TextureWrapMode.Repeat)
        {
            importer.textureType = type;
            importer.maxTextureSize = 1024;
            importer.wrapMode = TextureWrapMode.Repeat;
            importer.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    internal static Material MakeUnlitMaterial(string name, Color color)
    {
        var shader = Shader.Find("Universal Render Pipeline/Unlit");
        if (shader == null) throw new System.InvalidOperationException("Shader URP « Unlit » introuvable : le projet est-il en URP ?");
        string path = $"{MaterialsDir}/{name}.mat";
        var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat == null)
        {
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, path);
        }
        mat.shader = shader;
        mat.SetColor("_BaseColor", color);
        EditorUtility.SetDirty(mat);
        return mat;
    }

    internal static Material MakeMaterial(string name, Color color, float metallic = 0f, float smoothness = 0.3f)
    {
        var shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null) throw new System.InvalidOperationException("Shader URP « Lit » introuvable : le projet est-il en URP ?");
        string path = $"{MaterialsDir}/{name}.mat";
        var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat == null)
        {
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, path);
        }
        mat.shader = shader;
        mat.SetColor("_BaseColor", color);
        mat.SetFloat("_Metallic", metallic);
        mat.SetFloat("_Smoothness", smoothness);
        EditorUtility.SetDirty(mat);
        return mat;
    }
}
