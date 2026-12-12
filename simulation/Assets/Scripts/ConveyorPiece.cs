using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

/// <summary>
/// Une pièce sur le tapis : avance jusqu'au poste d'inspection, attend la décision, puis continue jusqu'au bout du tapis
/// et tombe dans le bac de sortie (acceptée), ou est poussée par l'éjecteur dans le bac de rejet (rejetée).
/// La décision vient de l'API, jamais de Unity. Aucun moteur physique : trajectoires calculées.
/// Sa face supérieure affiche la photo réelle du test qui sera analysée (LoadPhoto).
/// </summary>
public class ConveyorPiece : MonoBehaviour
{
    public enum State { MovingToCamera, WaitingVerdict, Leaving, Ejecting, Falling, Landed }

    public State CurrentState { get; private set; } = State.MovingToCamera;

    [Tooltip("Face supérieure (disque) qui affiche la photo analysée, sans éclairage.")]
    public Renderer face;
    Texture2D photo;
    Material faceMaterial;  // copie propre à cette pièce : chaque pièce a sa photo

    const float Gravity = 9.81f;
    const float LingerSeconds = 1.5f;  // temps passé au fond du bac avant de disparaître

    SimulationBridge bridge;
    float ejected;           // distance déjà poussée par l'éjecteur
    Vector3 velocity;        // pendant la chute
    Bounds bin;              // intérieur du bac visé
    string outcome;          // accepted | rejected

    public void Init(SimulationBridge owner) => bridge = owner;

    void Update()
    {
        float dt = Time.deltaTime;
        switch (CurrentState)
        {
            case State.MovingToCamera:
                transform.position += Vector3.right * bridge.Speed * dt;
                if (transform.position.x >= bridge.cameraX)
                {
                    transform.position = new Vector3(bridge.cameraX, transform.position.y, transform.position.z);
                    CurrentState = State.WaitingVerdict;
                    bridge.OnPieceAtCamera(this);
                }
                break;
            case State.Leaving:
                transform.position += Vector3.right * bridge.Speed * dt;
                if (transform.position.x >= bridge.conveyorEndX)
                    StartFall(Vector3.right * bridge.Speed, bridge.exitBin, "accepted");
                break;
            case State.Ejecting:
                // La plaque parcourt d'abord le jeu (ejected < 0), puis pousse la pièce à sa vitesse.
                float before = ejected;
                ejected += bridge.ejectSpeed * dt;
                transform.position += bridge.ejectDirection * (Mathf.Max(0f, ejected) - Mathf.Max(0f, before));
                if (ejected >= bridge.ejectDistance)
                    StartFall(bridge.ejectDirection * bridge.ejectSpeed, bridge.rejectBin, "rejected");
                break;
            case State.Falling:
                Fall(dt);
                break;
        }
    }

    /// <summary>Appelée une seule fois, quand la pièce attend sous la caméra.</summary>
    public void ApplyVerdict(bool defective)
    {
        if (CurrentState != State.WaitingVerdict) return;
        CurrentState = defective ? State.Ejecting : State.Leaving;
        ejected = -bridge.ejectGap;
    }

    void StartFall(Vector3 horizontalVelocity, Bounds target, string result)
    {
        velocity = horizontalVelocity;
        bin = target;
        outcome = result;
        CurrentState = State.Falling;
    }

    void Fall(float dt)
    {
        velocity.y -= Gravity * dt;
        velocity.x *= 1f - 2f * dt;  // freinage léger : la pièce ne traverse pas le bac
        velocity.z *= 1f - 2f * dt;
        var p = transform.position + velocity * dt;

        // Les pièces vont vers +X (bac de sortie) ou +Z (bac de rejet) : la paroi du fond (butée) les arrête toujours ;
        // les autres parois ne les retiennent qu'une fois sous le bord bas, c'est-à-dire dans le bac.
        float halfThickness = bridge.pieceThickness / 2f, r = bridge.pieceRadius;
        p.x = Mathf.Min(p.x, bin.max.x - r);
        p.z = Mathf.Min(p.z, bin.max.z - r);
        if (p.y - halfThickness < bin.max.y)
        {
            p.x = Mathf.Max(p.x, bin.min.x + r);
            p.z = Mathf.Max(p.z, bin.min.z + r);
        }
        if (p.y - halfThickness <= bin.min.y)
        {
            p.y = bin.min.y + halfThickness;
            CurrentState = State.Landed;
            bridge.OnPieceDone(this, outcome);  // la chaîne peut lancer la pièce suivante
            Destroy(gameObject, LingerSeconds);
        }
        transform.position = p;
    }

    /// <summary>Télécharge la photo (URL absolue, même origine que la page) et l'affiche telle quelle sur la face.</summary>
    public void LoadPhoto(string url)
    {
        if (string.IsNullOrEmpty(url) || face == null) return;
        StartCoroutine(FetchPhoto(url));
    }

    IEnumerator FetchPhoto(string url)
    {
        using var request = UnityWebRequestTexture.GetTexture(url);
        yield return request.SendWebRequest();
        if (this == null) yield break;  // pièce détruite pendant le téléchargement
        if (request.result != UnityWebRequest.Result.Success)
        {
            bridge.OnPhotoError(this, request.error);
            yield break;
        }
        photo = DownloadHandlerTexture.GetContent(request);
        photo.wrapMode = TextureWrapMode.Clamp;
        faceMaterial = face.material;  // instancie une copie du matériau partagé
        faceMaterial.SetTexture("_BaseMap", photo);
        faceMaterial.SetColor("_BaseColor", Color.white);  // aucune teinte : la photo s'affiche comme analysée
    }

    void OnDestroy()
    {
        if (photo != null) Destroy(photo);
        if (faceMaterial != null) Destroy(faceMaterial);
    }
}
