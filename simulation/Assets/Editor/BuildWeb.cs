using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

/// <summary>
/// Export web de la scène vers frontend/public/simulation/ (servi par Vite au module Simulation).
/// Menu : Casting AI Lab → Exporter pour le web. En ligne de commande : -buildTarget WebGL -executeMethod BuildWeb.Build
/// Compression désactivée : tout est servi en local, et on évite les en-têtes Content-Encoding.
/// </summary>
public static class BuildWeb
{
    [MenuItem("Casting AI Lab/Exporter pour le web")]
    public static void Build()
    {
        string output = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "..", "frontend", "public", "simulation"));
        PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Disabled;
        PlayerSettings.WebGL.decompressionFallback = false;
        PlayerSettings.runInBackground = true;

        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { BuildScene.ScenePath },
            locationPathName = output,
            target = BuildTarget.WebGL,
            options = BuildOptions.None,
        });
        var s = report.summary;
        Debug.Log($"[BuildWeb] {s.result} · {s.totalSize / (1024f * 1024f):F1} Mo · {s.totalTime} · {output}");
        if (s.result != BuildResult.Succeeded && Application.isBatchMode) EditorApplication.Exit(1);
    }
}
