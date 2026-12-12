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

    [Tooltip("Rayon et épaisseur de la pièce (m), pour la poser dans les bacs.")]
    public float pieceRadius = 0.125f;
    public float pieceThickness = 0.05f;

    [Header("Tapis (axe X)")]
    [Tooltip("Position X du poste d'inspection, où la pièce s'arrête.")]
    public float cameraX = 0f;
    [Tooltip("Position X où une pièce acceptée quitte le tapis et tombe dans le bac de sortie.")]
    public float conveyorEndX = 2f;
    [Tooltip("Vitesse du tapis (m/s).")]
    public float Speed = 0.6f;
    [Tooltip("Intérieur du bac de sortie (pièces acceptées).")]
    public Bounds exitBin;

    [Header("Éjection")]
    [Tooltip("Direction dans laquelle une pièce rejetée est poussée.")]
    public Vector3 ejectDirection = new Vector3(0f, 0f, 1f);
    [Tooltip("Distance de poussée : la pièce dépasse alors le rail et tombe.")]
    public float ejectDistance = 0.345f;
    [Tooltip("Jeu entre la plaque au repos et la pièce : la plaque le parcourt avant de pousser.")]
    public float ejectGap = 0.0225f;
    [Tooltip("Vitesse de la plaque de l'éjecteur (m/s).")]
    public float ejectSpeed = 1.2f;
    [Tooltip("Plaque et tige de l'éjecteur (seule partie mobile).")]
    public Transform ejector;
    [Tooltip("Intérieur du bac de rejet.")]
    public Bounds rejectBin;

    [Header("Poste d'inspection")]
    [Tooltip("Anneau lumineux autour de l'objectif : allumé pendant l'analyse.")]
    public Renderer ringLight;
    public Material ringOn, ringOff;
    [Tooltip("Tache de lumière sur le tapis, allumée avec l'anneau.")]
    public Renderer spotLight;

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
        current.Init(this);
        current.LoadPhoto(photoUrl);
    }

    /// <summary>"defective" : la pièce est éjectée. Toute autre valeur (ok, no_threshold, error) : elle continue.</summary>
    public void Verdict(string decision)
    {
        if (current == null || current.CurrentState != ConveyorPiece.State.WaitingVerdict) return;
        SetRing(false);
        bool defective = decision == "defective";
        if (defective && ejector != null) StartCoroutine(Push());
        current.ApplyVerdict(defective);
    }

    public void SetSpeed(string value)
    {
        if (float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out float v) && v > 0f)
            Speed = Mathf.Clamp(v, 0.1f, 1.5f);
    }

    // ---- Appelées par ConveyorPiece ------------------------------------------------------------------

    public void OnPieceAtCamera(ConveyorPiece piece)
    {
        SetRing(true);  // « analyse en cours », sans couleur de décision
        CastingLabEmit("PieceAtCamera", "");
    }

    void SetRing(bool on)
    {
        if (ringLight != null) ringLight.sharedMaterial = on ? ringOn : ringOff;
        if (spotLight != null) spotLight.enabled = on;
    }

    public void OnPhotoError(ConveyorPiece piece, string error) => CastingLabEmit("PhotoError", error ?? "");

    public void OnPieceDone(ConveyorPiece piece, string outcome)
    {
        if (piece == current) current = null;
        CastingLabEmit("PieceDone", outcome);
    }

    // ---- Animation du poussoir -----------------------------------------------------------------------

    /// <summary>La plaque avance à la même vitesse que la pièce poussée, puis revient plus lentement.</summary>
    System.Collections.IEnumerator Push()
    {
        Vector3 rest = ejector.position;  // coordonnées monde : fonctionne avec ou sans objet parent
        float travel = ejectGap + ejectDistance;
        Vector3 forward = rest + ejectDirection.normalized * travel;
        float duration = travel / ejectSpeed;
        for (float t = 0f; t < 1f; t += Time.deltaTime / duration) { ejector.position = Vector3.Lerp(rest, forward, t); yield return null; }
        ejector.position = forward;
        yield return new WaitForSeconds(0.15f);
        for (float t = 0f; t < 1f; t += Time.deltaTime / (2f * duration)) { ejector.position = Vector3.Lerp(forward, rest, t); yield return null; }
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
