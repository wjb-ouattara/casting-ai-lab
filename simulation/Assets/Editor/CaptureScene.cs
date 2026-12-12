using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// <summary>
/// Capture d'écran de la scène « Inspection » vue par sa caméra, pour régler le cadrage et le décor sans ouvrir l'éditeur.
/// Une pièce est posée sous le poste caméra ; avec -capturePhoto, sa face affiche cette photo (une vraie image du dataset).
/// La scène n'est pas enregistrée : la capture ne modifie rien.
///
/// Ligne de commande (sans -nographics, il faut le GPU pour le rendu) :
///   Unity.exe -batchmode -projectPath simulation -executeMethod CaptureScene.Capture -quit
///             -captureOut C:/chemin/capture.png [-capturePhoto C:/chemin/photo.jpeg]
/// </summary>
public static class CaptureScene
{
    const int Width = 1600, Height = 900;  // 16:9, comme le cadre de la scène dans la plateforme

    public static void Capture()
    {
        string outPath = Arg("-captureOut") ?? Path.GetFullPath("capture.png");
        string photo = Arg("-capturePhoto");

        EditorSceneManager.OpenScene(BuildScene.ScenePath);
        var bridge = Object.FindAnyObjectByType<SimulationBridge>();
        var piece = (ConveyorPiece)PrefabUtility.InstantiatePrefab(bridge.piecePrefab);
        var spawn = bridge.spawnPoint.position;
        if (System.Array.IndexOf(System.Environment.GetCommandLineArgs(), "-captureRejected") >= 0)
        {
            // Pièce au fond du bac de rejet (après éjection).
            var bin = bridge.rejectBin;
            piece.transform.position = new Vector3(bin.center.x, bin.min.y + bridge.pieceThickness / 2f, bin.center.z);
        }
        else
        {
            // Pièce sous le poste d'inspection, anneau allumé : l'état « analyse en cours ».
            piece.transform.position = new Vector3(bridge.cameraX, spawn.y, spawn.z);
            if (bridge.ringLight != null) bridge.ringLight.sharedMaterial = bridge.ringOn;
            if (bridge.spotLight != null) bridge.spotLight.enabled = true;
        }

        if (photo != null)
        {
            var tex = new Texture2D(2, 2) { wrapMode = TextureWrapMode.Clamp };
            tex.LoadImage(File.ReadAllBytes(photo));
            var mat = new Material(piece.face.sharedMaterial);
            mat.SetTexture("_BaseMap", tex);
            mat.SetColor("_BaseColor", Color.white);
            piece.face.sharedMaterial = mat;
        }

        Object.FindAnyObjectByType<AmbientLighting>()?.Apply();
        // Sinon l'éditeur dessine un shader de remplacement tant que les shaders éclairés ne sont pas compilés.
        ShaderUtil.allowAsyncCompilation = false;
        // En mode batch, le SRP Batcher donne à tous les objets les paramètres d'un seul matériau (constaté) :
        // on le coupe le temps de la capture. L'export web n'est pas concerné.
        var urp = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline as UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset;
        bool srpBatcher = urp != null && urp.useSRPBatcher;
        if (urp != null) urp.useSRPBatcher = false;

        var cam = Camera.main;
        // sRGB : le projet est en espace linéaire, la capture doit être lue avec la correction gamma.
        var rt = new RenderTexture(Width, Height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        cam.targetTexture = rt;
        cam.Render();
        RenderTexture.active = rt;
        var shot = new Texture2D(Width, Height, TextureFormat.RGB24, false);
        shot.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
        shot.Apply();
        cam.targetTexture = null;
        RenderTexture.active = null;
        if (urp != null) urp.useSRPBatcher = srpBatcher;

        File.WriteAllBytes(outPath, shot.EncodeToPNG());
        Debug.Log($"[CaptureScene] {outPath}");
    }

    static string Arg(string name)
    {
        var args = System.Environment.GetCommandLineArgs();
        for (int i = 0; i < args.Length - 1; i++)
            if (args[i] == name) return args[i + 1];
        return null;
    }
}
