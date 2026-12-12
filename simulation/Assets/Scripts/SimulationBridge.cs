using System.Globalization;
using System.Runtime.InteropServices;
using UnityEngine;
#if UNITY_EDITOR
using UnityEngine.InputSystem;
#endif

/// <summary>
/// Pont entre la plateforme (React) et la scène.
///
/// React → Unity : SendMessage("SimulationBridge", "<méthode>", "<texte>") appelle SpawnPiece, Verdict ou SetSpeed.
///   Le GameObject qui porte ce script doit donc s'appeler exactement « SimulationBridge ».
/// Unity → React : événement navigateur « castinglab-unity » (voir Plugins/WebGL/Bridge.jslib) :
///   Ready, PieceAtCamera, PhotoError (message), PieceDone (accepted | rejected).
///
/// Dans l'éditeur (sans navigateur) : Espace = nouvelle pièce, D = décision « défectueuse », O = décision « saine ».
/// </summary>
public class SimulationBridge : MonoBehaviour
{
    [Header("Pièce")]
    [Tooltip("Prefab de la pièce (doit porter le script ConveyorPiece).")]
    public ConveyorPiece piecePrefab;
    [Tooltip("Point d'apparition, au début du tapis.")]
    public Transform spawnPoint;

    [Header("Tapis (axe X)")]
    [Tooltip("Position X du poste caméra, où la pièce s'arrête.")]
    public float cameraX = 0f;
    [Tooltip("Position X de la fin du tapis.")]
    public float conveyorEndX = 4f;
    [Tooltip("Vitesse du tapis, en unités par seconde.")]
    public float Speed = 1.5f;

    [Header("Éjection")]
    [Tooltip("Direction dans laquelle une pièce rejetée est poussée.")]
    public Vector3 ejectDirection = new Vector3(0f, 0f, -1f);
    public float ejectDistance = 2f;
    [Tooltip("Optionnel : le poussoir, qui avance quand une pièce est rejetée.")]
    public Transform ejector;

    ConveyorPiece current;  // une seule pièce à la fois : la chaîne attend la décision de l'API

#if UNITY_WEBGL && !UNITY_EDITOR
    [DllImport("__Internal")]
    static extern void CastingLabEmit(string eventName, string payload);
#else
    static void CastingLabEmit(string eventName, string payload) => Debug.Log($"[pont] {eventName} {payload}");
#endif

    void Start() => CastingLabEmit("Ready", "");

    // ---- Appelées par React --------------------------------------------------------------------------

    /// <summary>photoUrl : URL absolue de la photo du test que portera la pièce (vide dans l'éditeur : face grise).</summary>
    public void SpawnPiece(string photoUrl)
    {
        if (current != null) return;  // la pièce précédente n'est pas terminée
        current = Instantiate(piecePrefab, spawnPoint.position, spawnPoint.rotation);
        current.Init(this, cameraX, conveyorEndX, ejectDirection, ejectDistance);
        current.LoadPhoto(photoUrl);
    }

    /// <summary>"defective" : la pièce est éjectée. Toute autre valeur (ok, no_threshold, error) : elle continue.</summary>
    public void Verdict(string decision)
    {
        if (current == null || current.CurrentState != ConveyorPiece.State.WaitingVerdict) return;
        bool defective = decision == "defective";
        if (defective && ejector != null) StartCoroutine(Push());
        current.ApplyVerdict(defective);
    }

    public void SetSpeed(string value)
    {
        if (float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out float v) && v > 0f)
            Speed = Mathf.Clamp(v, 0.2f, 6f);
    }

    // ---- Appelées par ConveyorPiece ------------------------------------------------------------------

    public void OnPieceAtCamera(ConveyorPiece piece) => CastingLabEmit("PieceAtCamera", "");

    public void OnPhotoError(ConveyorPiece piece, string error) => CastingLabEmit("PhotoError", error ?? "");

    public void OnPieceDone(ConveyorPiece piece, string outcome)
    {
        if (piece == current) current = null;
        CastingLabEmit("PieceDone", outcome);
    }

    // ---- Animation du poussoir -----------------------------------------------------------------------

    System.Collections.IEnumerator Push()
    {
        Vector3 rest = ejector.position;  // coordonnées monde : fonctionne avec ou sans objet parent
        Vector3 forward = rest + ejectDirection.normalized * 0.6f;
        for (float t = 0f; t < 1f; t += Time.deltaTime * 4f) { ejector.position = Vector3.Lerp(rest, forward, t); yield return null; }
        for (float t = 0f; t < 1f; t += Time.deltaTime * 2f) { ejector.position = Vector3.Lerp(forward, rest, t); yield return null; }
        ejector.position = rest;
    }

#if UNITY_EDITOR
    void Update()
    {
        var kb = Keyboard.current;
        if (kb == null) return;
        if (kb.spaceKey.wasPressedThisFrame) SpawnPiece("");
        if (kb.dKey.wasPressedThisFrame) Verdict("defective");
        if (kb.oKey.wasPressedThisFrame) Verdict("ok");
    }
#endif
}
