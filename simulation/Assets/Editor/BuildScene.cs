using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// <summary>
/// Construit la scène « Inspection » par code (étape 2 : prototype volontairement simple).
/// Menu : Casting AI Lab → Construire la scène. En ligne de commande : -executeMethod BuildScene.Build
/// ATTENTION : relancer ce script ÉCRASE la scène ; toute modification passe par ce fichier.
/// </summary>
public static class BuildScene
{
    public const string ScenePath = "Assets/Scenes/Inspection.unity";
    const string PrefabPath = "Assets/Prefabs/Piece.prefab";
    const string MaterialsDir = "Assets/Materials";

    // Cotes du prototype (unités Unity ≈ mètres). Le tapis suit l'axe X ; le poste caméra est en X = 0.
    const float ConveyorLength = 10f, ConveyorWidth = 1.5f, ConveyorHeight = 0.2f;
    const float PieceDiameter = 0.8f, PieceThickness = 0.2f;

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

            var conveyorMat = MakeMaterial("Tapis", new Color(0.18f, 0.19f, 0.21f));
            var pieceMat = MakeMaterial("Piece", new Color(0.72f, 0.73f, 0.75f), metallic: 0.8f, smoothness: 0.6f);
            var ejectorMat = MakeMaterial("Ejecteur", new Color(0.85f, 0.45f, 0.10f));
            var stationMat = MakeMaterial("PosteCamera", new Color(0.10f, 0.45f, 0.75f));

            float top = ConveyorHeight / 2f;  // le tapis est centré en Y = 0
            Box("Tapis", new Vector3(0, 0, 0), new Vector3(ConveyorLength, ConveyorHeight, ConveyorWidth), conveyorMat);
            var ejector = Box("Ejecteur", new Vector3(0, top + 0.2f, ConveyorWidth / 2f + 0.35f), new Vector3(0.3f, 0.4f, 0.6f), ejectorMat);
            Box("PosteCamera", new Vector3(0, 1.5f, 0), new Vector3(0.4f, 0.3f, 0.4f), stationMat);

            var spawn = new GameObject("SpawnPoint").transform;
            spawn.position = new Vector3(-ConveyorLength / 2f + 0.5f, top + PieceThickness / 2f, 0);

            var prefab = MakePiecePrefab(pieceMat);

            var cam = Camera.main;
            cam.transform.SetPositionAndRotation(new Vector3(0, 4f, -6f), Quaternion.Euler(35f, 0, 0));

            var bridge = new GameObject("SimulationBridge").AddComponent<SimulationBridge>();
            bridge.piecePrefab = prefab;
            bridge.spawnPoint = spawn;
            bridge.ejector = ejector;
            bridge.cameraX = 0f;
            bridge.conveyorEndX = ConveyorLength / 2f - 0.5f;
            bridge.ejectDirection = new Vector3(0, 0, -1f);  // le poussoir est côté +Z : il pousse vers -Z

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

    static Transform Box(string name, Vector3 position, Vector3 scale, Material mat)
    {
        var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
        go.name = name;
        go.transform.position = position;
        go.transform.localScale = scale;
        go.GetComponent<Renderer>().sharedMaterial = mat;
        return go.transform;
    }

    static ConveyorPiece MakePiecePrefab(Material mat)
    {
        // Provisoire : un cylindre plat. La roue générée par code arrivera à l'étape 3.
        var go = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        go.name = "Piece";
        Object.DestroyImmediate(go.GetComponent<Collider>());  // aucune physique : le mouvement est scripté
        go.transform.localScale = new Vector3(PieceDiameter, PieceThickness / 2f, PieceDiameter);  // cylindre Unity : 2 de haut
        go.GetComponent<Renderer>().sharedMaterial = mat;
        go.AddComponent<ConveyorPiece>();
        var prefab = PrefabUtility.SaveAsPrefabAsset(go, PrefabPath);
        Object.DestroyImmediate(go);
        return prefab.GetComponent<ConveyorPiece>();
    }

    static Material MakeMaterial(string name, Color color, float metallic = 0f, float smoothness = 0.3f)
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
