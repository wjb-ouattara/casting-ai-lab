using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Fixe l'éclairage ambiant de l'atelier au chargement de la scène.
/// La scène est construite par code, sans calcul d'éclairage (« Generate Lighting ») : sans ce composant,
/// la lumière ambiante resterait celle par défaut de Unity et l'atelier serait très sombre.
/// ExecuteAlways : s'applique aussi dans l'éditeur et pour les captures de CaptureScene.
/// </summary>
[ExecuteAlways]
public class AmbientLighting : MonoBehaviour
{
    [Tooltip("Lumière ambiante uniforme de l'atelier (couleur affichée, espace gamma).")]
    public Color ambient = new Color(0.58f, 0.60f, 0.63f);

    void OnEnable() => Apply();

    public void Apply()
    {
        var sh = new SphericalHarmonicsL2();
        sh.AddAmbientLight(ambient.linear);  // le projet est en espace linéaire
        RenderSettings.ambientMode = AmbientMode.Flat;
        RenderSettings.ambientLight = ambient;
        RenderSettings.ambientProbe = sh;
    }
}
