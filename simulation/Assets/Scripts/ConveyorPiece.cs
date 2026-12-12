using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

/// <summary>
/// Une pièce sur le tapis : avance jusqu'au poste caméra, attend la décision, puis continue (acceptée)
/// ou est poussée hors du tapis (rejetée). La décision vient de l'API, jamais de Unity.
/// Sa face supérieure affiche la photo réelle du test qui sera analysée (LoadPhoto).
/// </summary>
public class ConveyorPiece : MonoBehaviour
{
    public enum State { MovingToCamera, WaitingVerdict, Leaving, Ejecting }

    public State CurrentState { get; private set; } = State.MovingToCamera;

    [Tooltip("Face supérieure (disque) qui affiche la photo analysée, sans éclairage.")]
    public Renderer face;
    Texture2D photo;
    Material faceMaterial;  // copie propre à cette pièce : chaque pièce a sa photo

    SimulationBridge bridge;
    float stopX;          // position du poste caméra le long du tapis (axe X)
    float endX;           // fin du tapis : une pièce acceptée disparaît ici
    float ejectDistance;  // distance parcourue sur le côté avant de disparaître
    Vector3 ejectDirection;
    float ejected;

    public void Init(SimulationBridge owner, float cameraX, float conveyorEndX, Vector3 sideDirection, float sideDistance)
    {
        bridge = owner;
        stopX = cameraX;
        endX = conveyorEndX;
        ejectDirection = sideDirection.normalized;
        ejectDistance = sideDistance;
    }

    void Update()
    {
        float step = bridge.Speed * Time.deltaTime;
        switch (CurrentState)
        {
            case State.MovingToCamera:
                transform.position += Vector3.right * step;
                if (transform.position.x >= stopX)
                {
                    transform.position = new Vector3(stopX, transform.position.y, transform.position.z);
                    CurrentState = State.WaitingVerdict;
                    bridge.OnPieceAtCamera(this);
                }
                break;
            case State.Leaving:
                transform.position += Vector3.right * step;
                if (transform.position.x >= endX)
                    Finish("accepted");
                break;
            case State.Ejecting:
                transform.position += ejectDirection * step;
                ejected += step;
                if (ejected >= ejectDistance)
                    Finish("rejected");
                break;
        }
    }

    /// <summary>Appelée une seule fois, quand la pièce attend sous la caméra.</summary>
    public void ApplyVerdict(bool defective)
    {
        if (CurrentState != State.WaitingVerdict) return;
        CurrentState = defective ? State.Ejecting : State.Leaving;
    }

    void Finish(string outcome)
    {
        bridge.OnPieceDone(this, outcome);
        Destroy(gameObject);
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
