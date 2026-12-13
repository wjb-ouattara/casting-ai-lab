using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// La chaîne d'inspection à l'échelle réelle (étape « décor 2 ») : tapis sur pieds, potence d'inspection avec caméra
/// et anneau lumineux, éjecteur pneumatique, bac de rejet et bac de sortie. Appelé par BuildScene.Build.
///
/// Repère (mètres) : le tapis suit l'axe X, son dessus est en Y = 0 (à 90 cm du sol), le poste d'inspection est en X = 0.
/// La caméra de la scène est côté -Z. Pour ne jamais masquer la pièce :
///  - la potence est fixée à l'arrière (+Z) et seul son bras avance au-dessus du tapis ;
///  - l'éjecteur est à l'avant, sous la ligne de vue, et pousse la pièce vers l'arrière, dans le bac de rejet.
/// Couleurs : acier, gris, bleu acier ; jamais de vert ni d'orange (réservés aux décisions).
/// </summary>
public static class BuildLine
{
    public const float BeltLength = 4f, BeltWidth = 0.40f, BeltThickness = 0.04f;
    public const float GantryArmY = 0.32f;  // hauteur du bras de la potence : anneau à ~10 cm au-dessus de la pièce

    /// <summary>Ce dont le pont (SimulationBridge) a besoin pour animer la chaîne.</summary>
    public struct Parts
    {
        public Transform pusher;          // plaque + tige de l'éjecteur (seule partie mobile)
        public float pusherTravel;        // course de la pièce poussée
        public float pusherGap;           // la plaque parcourt ce jeu avant de toucher la pièce
        public Renderer ring;             // anneau lumineux
        public Material ringOn, ringOff;
        public Renderer spot;             // tache de lumière sur le tapis, sous la caméra
        public Bounds rejectBin, exitBin; // intérieur des bacs ; max.y = bord le plus bas (côté tapis)
    }

    static Transform root;

    public static Parts Build(Material belt, Material steel, Material rail, Material steelDark, Material accent, float pieceRadius)
    {
        root = new GameObject("Chaine").transform;
        float floor = BuildDecor.FloorY;
        float halfL = BeltLength / 2f, halfW = BeltWidth / 2f;

        // ---- Tapis ----
        Part("Bande", new Vector3(0, -BeltThickness / 2f, 0), new Vector3(BeltLength, BeltThickness, BeltWidth), belt);
        foreach (int s in new[] { -1, 1 })
            Part("Rail", new Vector3(0, -0.02f, s * (halfW + 0.015f)), new Vector3(BeltLength + 0.06f, 0.08f, 0.03f), rail);
        foreach (int s in new[] { -1, 1 })
            Cylinder("Rouleau", new Vector3(s * halfL, -0.025f, 0), new Vector3(0.06f, halfW + 0.01f, 0.06f), Quaternion.Euler(90f, 0, 0), steelDark);
        Part("Chassis", new Vector3(0, -0.11f, 0), new Vector3(BeltLength - 0.1f, 0.10f, BeltWidth - 0.04f), steelDark);

        float legTop = -0.16f, legH = legTop - floor;
        foreach (float x in new[] { -1.7f, -0.55f, 0.55f, 1.7f })
        {
            foreach (int s in new[] { -1, 1 })
            {
                Part("Pied", new Vector3(x, floor + legH / 2f, s * (halfW - 0.03f)), new Vector3(0.05f, legH, 0.05f), steel);
                Part("Patin", new Vector3(x, floor + 0.01f, s * (halfW - 0.03f)), new Vector3(0.10f, 0.02f, 0.10f), steelDark);
            }
            Part("Traverse", new Vector3(x, floor + 0.20f, 0), new Vector3(0.04f, 0.04f, BeltWidth - 0.06f), steel);
        }
        Part("Longeron", new Vector3(0, floor + 0.20f, -(halfW - 0.03f)), new Vector3(3.4f, 0.04f, 0.04f), rail);
        Part("Longeron", new Vector3(0, floor + 0.20f, halfW - 0.03f), new Vector3(3.4f, 0.04f, 0.04f), rail);

        // ---- Bac de rejet : plateau juste sous le tapis, derrière lui. Paroi côté tapis basse (6 cm) pour que la caméra
        //      de la scène voie les pièces rejetées ; butée arrière haute qui les arrête.
        var reject = Bin("BacRejet", new Vector3(0, 0, halfW + 0.32f), new Vector3(0.50f, 0.25f, 0.40f), bottomY: -0.15f,
                         lowWall: 0.06f, towardBelt: Vector3.back, steel, steelDark);

        // ---- Bac de sortie, au bout du tapis (pièces acceptées) : bac profond, hors champ avec la caméra actuelle ----
        var exit = Bin("BacSortie", new Vector3(halfL + 0.25f, 0, 0), new Vector3(0.40f, 0.36f, 0.50f), bottomY: -0.48f,
                       lowWall: 0.36f, towardBelt: Vector3.left, steel, steelDark);

        // ---- Potence d'inspection (arrière) : deux montants, une traverse, un bras vers le centre du tapis ----
        float postZ = halfW + 0.32f + 0.25f;  // derrière le bac de rejet
        float postH = GantryArmY - floor;
        foreach (int s in new[] { -1, 1 })
            Part("Montant", new Vector3(s * 0.33f, floor + postH / 2f, postZ), new Vector3(0.05f, postH, 0.05f), accent);
        Part("Traverse_Potence", new Vector3(0, GantryArmY, postZ), new Vector3(0.71f, 0.05f, 0.05f), accent);
        Part("Bras", new Vector3(0, GantryArmY, postZ / 2f), new Vector3(0.05f, 0.05f, postZ), accent);

        // Caméra industrielle au bout du bras, objectif vers le bas, anneau lumineux autour de l'objectif.
        Part("Camera_Boitier", new Vector3(0, GantryArmY - 0.07f, 0), new Vector3(0.07f, 0.10f, 0.09f), steelDark);
        Cylinder("Camera_Objectif", new Vector3(0, GantryArmY - 0.145f, 0), new Vector3(0.045f, 0.025f, 0.045f), Quaternion.identity, steelDark);
        var ringOff = BuildScene.MakeUnlitMaterial("Anneau_Eteint", new Color(0.62f, 0.64f, 0.67f));
        var ringOn = BuildScene.MakeUnlitMaterial("Anneau_Allume", Color.white);
        var ring = Ring("Anneau_Lumineux", new Vector3(0, GantryArmY - 0.17f, 0), 0.040f, 0.075f, ringOff);

        // Tache de lumière sur le tapis sous la caméra (allumée avec l'anneau) : relie visuellement la caméra à la pièce.
        var spotMat = BuildScene.MakeUnlitMaterial("Tache_Lumineuse", new Color(0.40f, 0.42f, 0.46f));
        var spot = Ring("Tache_Lumineuse", new Vector3(0, 0.001f, 0), 0f, 0.19f, spotMat, "Assets/Meshes/Tache.asset");
        spot.enabled = false;

        // ---- Éjecteur pneumatique (avant) : corps fixe, tige + plaque mobiles ----
        // La plaque attend juste devant le passage des pièces, 2 cm au-dessus du tapis (elle passe au-dessus des rails).
        // Plaque basse (2 à 5 cm au-dessus du tapis) : elle reste sous la ligne de vue de la photo.
        float pusherRestZ = -(pieceRadius + 0.03f);
        const float pusherY = 0.035f;
        Part("Ejecteur_Support", new Vector3(0, -0.05f, -(halfW + 0.25f)), new Vector3(0.10f, 0.12f, 0.30f), steelDark);
        Cylinder("Ejecteur_Corps", new Vector3(0, pusherY, -(halfW + 0.25f)), new Vector3(0.06f, 0.20f, 0.06f), Quaternion.Euler(90f, 0, 0), steel);
        var pusher = new GameObject("Ejecteur_Poussoir").transform;
        pusher.SetParent(root, false);
        pusher.position = new Vector3(0, pusherY, pusherRestZ);
        var plate = Part("Plaque", Vector3.zero, new Vector3(0.20f, 0.03f, 0.015f), steel);
        plate.SetParent(pusher, false);
        plate.localPosition = Vector3.zero;
        // Tige de 50 cm : rentrée ou sortie, son extrémité reste dans le corps du vérin.
        var rod = Cylinder("Tige", Vector3.zero, new Vector3(0.016f, 0.25f, 0.016f), Quaternion.Euler(90f, 0, 0), steelDark);
        rod.SetParent(pusher, false);
        rod.localPosition = new Vector3(0, 0, -0.25f);

        return new Parts
        {
            pusher = pusher,
            pusherTravel = halfW + pieceRadius + 0.02f,  // la pièce (centre en Z = 0) dépasse le rail arrière
            pusherGap = 0.03f - 0.0075f,                  // espace entre la plaque au repos et la pièce
            ring = ring,
            spot = spot,
            ringOn = ringOn,
            ringOff = ringOff,
            rejectBin = reject,
            exitBin = exit,
        };
    }

    /// <summary>
    /// Bac ouvert sur un socle : fond, paroi côté tapis et parois latérales de hauteur lowWall, paroi opposée (butée) de
    /// hauteur size.y. Renvoie l'intérieur : min.y = dessus du fond, max.y = bord bas (une pièce plus basse est dedans).
    /// </summary>
    static Bounds Bin(string name, Vector3 centerXZ, Vector3 size, float bottomY, float lowWall, Vector3 towardBelt,
                      Material wall, Material stand)
    {
        const float t = 0.015f;  // épaisseur des parois
        float cx = centerXZ.x, cz = centerXZ.z;
        Part(name + "_Fond", new Vector3(cx, bottomY + t / 2f, cz), new Vector3(size.x, t, size.z), wall);
        foreach (var dir in new[] { Vector3.left, Vector3.right, Vector3.back, Vector3.forward })
        {
            bool front = dir == towardBelt, back = dir == -towardBelt;
            float h = back ? size.y : lowWall;
            bool alongX = dir.x != 0;  // paroi perpendiculaire à X
            var pos = new Vector3(cx + dir.x * (size.x - t) / 2f, bottomY + h / 2f, cz + dir.z * (size.z - t) / 2f);
            var scale = alongX ? new Vector3(t, h, size.z) : new Vector3(size.x, h, t);
            Part(name + (front ? "_ParoiAvant" : back ? "_Butee" : "_Paroi"), pos, scale, wall);
        }
        float standH = bottomY - BuildDecor.FloorY;
        Part(name + "_Socle", new Vector3(cx, BuildDecor.FloorY + standH / 2f, cz), new Vector3(size.x * 0.8f, standH, size.z * 0.8f), stand);
        float inMin = bottomY + t, inMax = bottomY + lowWall;
        return new Bounds(new Vector3(cx, (inMin + inMax) / 2f, cz), new Vector3(size.x - 2 * t, inMax - inMin, size.z - 2 * t));
    }

    /// <summary>Anneau plat horizontal, visible des deux côtés (maillage généré, enregistré comme asset).</summary>
    static Renderer Ring(string name, Vector3 position, float inner, float outer, Material mat,
                         string meshPath = "Assets/Meshes/Anneau.asset")
    {
        const int n = 64;
        var v = new Vector3[2 * n];
        var tris = new int[12 * n];
        for (int i = 0; i < n; i++)
        {
            float a = 2f * Mathf.PI * i / n;
            v[2 * i] = new Vector3(inner * Mathf.Cos(a), 0, inner * Mathf.Sin(a));
            v[2 * i + 1] = new Vector3(outer * Mathf.Cos(a), 0, outer * Mathf.Sin(a));
            int i0 = 2 * i, o0 = 2 * i + 1, i1 = 2 * ((i + 1) % n), o1 = 2 * ((i + 1) % n) + 1;
            int k = 12 * i;
            // dessus (sens horaire vu de +Y) puis dessous (sens inverse)
            tris[k] = i0; tris[k + 1] = i1; tris[k + 2] = o0;
            tris[k + 3] = o0; tris[k + 4] = i1; tris[k + 5] = o1;
            tris[k + 6] = i0; tris[k + 7] = o0; tris[k + 8] = i1;
            tris[k + 9] = o0; tris[k + 10] = o1; tris[k + 11] = i1;
        }
        var mesh = new Mesh { name = name, vertices = v, triangles = tris };
        mesh.RecalculateNormals();
        mesh.RecalculateBounds();
        AssetDatabase.DeleteAsset(meshPath);
        AssetDatabase.CreateAsset(mesh, meshPath);

        var go = new GameObject(name);
        go.transform.SetParent(root, false);
        go.transform.position = position;
        go.AddComponent<MeshFilter>().sharedMesh = mesh;
        var r = go.AddComponent<MeshRenderer>();
        r.sharedMaterial = mat;
        r.shadowCastingMode = ShadowCastingMode.Off;
        return r;
    }

    static Transform Part(string name, Vector3 position, Vector3 scale, Material mat)
        => Finish(GameObject.CreatePrimitive(PrimitiveType.Cube), name, position, scale, Quaternion.identity, mat);

    /// <summary>Cylindre Unity : scale.y = demi-hauteur ; scale.x et scale.z = diamètre.</summary>
    static Transform Cylinder(string name, Vector3 position, Vector3 scale, Quaternion rotation, Material mat)
        => Finish(GameObject.CreatePrimitive(PrimitiveType.Cylinder), name, position, scale, rotation, mat);

    static Transform Finish(GameObject go, string name, Vector3 position, Vector3 scale, Quaternion rotation, Material mat)
    {
        go.name = name;
        Object.DestroyImmediate(go.GetComponent<Collider>());  // aucune physique : tous les mouvements sont scriptés
        go.transform.SetParent(root, false);
        go.transform.SetPositionAndRotation(position, rotation);
        go.transform.localScale = scale;
        go.GetComponent<Renderer>().sharedMaterial = mat;  // la chaîne projette des ombres (le décor non)
        return go.transform;
    }
}
