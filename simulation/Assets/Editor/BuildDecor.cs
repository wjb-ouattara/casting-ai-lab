using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Décor de l'atelier d'inspection (étape « décor 1 ») : bâtiment, équipements du fond, marquages au sol, éclairage.
/// Appelé par BuildScene.Build ; uniquement des formes simples et des couleurs unies (aucun fichier externe).
///
/// Règles (CLAUDE.md, partie 2, et plan validé) :
///  - aucune pièce de fonderie ni objet circulaire métallique, aucun texte, aucun écran avec des chiffres ;
///  - vert et orange réservés aux décisions de la plateforme : jamais dans le décor ;
///  - décor sans ombres portées : la scène tourne dans un navigateur sur GPU intégré.
///    Pas de static batching : il mélangeait les textures (rayures sur tout le décor) ; le SRP Batcher suffit ici.
///
/// Repère : le tapis suit l'axe X, centré en (0, 0, 0) ; la caméra est côté -Z et regarde vers +Z (mur du fond).
/// </summary>
public static class BuildDecor
{
    public const float FloorY = -0.9f;     // dessus du sol : le tapis (dessus à +0,1) est à ~1 m de hauteur
    const float HallHalfWidth = 20f;       // murs latéraux en X = ±20
    const float BackWallZ = 9f;            // face intérieure du mur du fond
    const float FrontZ = -12f;             // le sol s'étend derrière la caméra
    const float WallHeight = 8f;
    const float HazardLength = 5.5f;       // bandes de sécurité autour de la chaîne (tapis de 4 m)

    // Palette de l'atelier clair (gris, blanc cassé, acier) + bleu acier de la plateforme (#0b4a8f).
    static readonly Color Concrete = new Color(0.60f, 0.61f, 0.62f);
    static readonly Color WallLow = new Color(0.86f, 0.87f, 0.86f);
    static readonly Color WallHigh = new Color(0.79f, 0.81f, 0.82f);
    static readonly Color Steel = new Color(0.56f, 0.59f, 0.63f);
    static readonly Color SteelDark = new Color(0.36f, 0.38f, 0.41f);
    static readonly Color Accent = new Color(0.043f, 0.290f, 0.561f);
    static readonly Color CabinetLight = new Color(0.80f, 0.81f, 0.81f);
    static readonly Color CabinetMid = new Color(0.58f, 0.59f, 0.60f);
    static readonly Color Bin = new Color(0.30f, 0.38f, 0.50f);
    static readonly Color MachineWhite = new Color(0.88f, 0.89f, 0.90f);
    static readonly Color Glass = new Color(0.13f, 0.15f, 0.18f);
    static readonly Color Window = new Color(0.90f, 0.93f, 0.96f);
    static readonly Color HazardYellow = new Color(0.93f, 0.76f, 0.10f);
    public static readonly Color Background = new Color(0.80f, 0.82f, 0.84f);  // brouillard et fond caméra

    static Transform root;

    public static void Build()
    {
        root = new GameObject("Decor").transform;

        var concrete = BuildScene.MakeMaterial("Decor_Beton", Concrete, smoothness: 0.35f);
        var wallLow = BuildScene.MakeMaterial("Decor_MurBas", WallLow, smoothness: 0.15f);
        var wallHigh = BuildScene.MakeMaterial("Decor_MurHaut", WallHigh, smoothness: 0.15f);
        var steel = BuildScene.MakeMaterial("Decor_Acier", Steel, metallic: 0.6f, smoothness: 0.45f);
        var steelDark = BuildScene.MakeMaterial("Decor_AcierSombre", SteelDark, metallic: 0.5f, smoothness: 0.4f);
        // Textures CC0 : sol (un motif tous les ~2,5 m), mur (enduit, motif de 2 m x 1 m), acier brossé et peint.
        BuildScene.ApplyTexture(concrete, "Concrete048", new Vector2(2 * HallHalfWidth / 2.5f, (BackWallZ - FrontZ) / 2.5f), 1.0f);
        BuildScene.ApplyTexture(wallLow, "PaintedPlaster017", new Vector2(2 * HallHalfWidth / 2f, 2.4f), 0.5f);
        BuildScene.ApplyTexture(wallHigh, "PaintedPlaster017", new Vector2(2 * HallHalfWidth / 2f, 5.5f), 0.5f);
        BuildScene.ApplyTexture(steel, "Metal009", Vector2.one, 1.0f);
        BuildScene.ApplyTexture(steelDark, "Metal027", Vector2.one, 0.5f);
        var accent = BuildScene.MakeMaterial("Decor_Accent", Accent, smoothness: 0.3f);
        var cabinetLight = BuildScene.MakeMaterial("Decor_ArmoireClaire", CabinetLight, smoothness: 0.3f);
        var cabinetMid = BuildScene.MakeMaterial("Decor_ArmoireGrise", CabinetMid, smoothness: 0.3f);
        var bin = BuildScene.MakeMaterial("Decor_Bac", Bin, smoothness: 0.25f);
        var machine = BuildScene.MakeMaterial("Decor_Machine", MachineWhite, smoothness: 0.35f);
        var glass = BuildScene.MakeMaterial("Decor_Vitre", Glass, smoothness: 0.9f);
        var window = BuildScene.MakeUnlitMaterial("Decor_Fenetre", Window);  // lumineuse, sans calcul d'éclairage
        var hazard = HazardMaterial();
        var yellow = BuildScene.MakeMaterial("Decor_LigneJaune", HazardYellow, smoothness: 0.3f);

        Building(concrete, wallLow, wallHigh, steel, accent, window);
        BackEquipment(steel, steelDark, cabinetLight, cabinetMid, bin, machine, glass);
        FloorMarkings(hazard, yellow);
        Lighting();
    }

    // ---- Bâtiment ------------------------------------------------------------------------------------

    static void Building(Material concrete, Material wallLow, Material wallHigh, Material steel, Material accent, Material window)
    {
        float depth = BackWallZ - FrontZ;
        Part("Sol", new Vector3(0, FloorY - 0.05f, (BackWallZ + FrontZ) / 2f), new Vector3(2 * HallHalfWidth, 0.1f, depth), concrete);

        // Mur du fond : partie basse claire, bandeau bleu (comme les ateliers réels), partie haute, fenêtres hautes.
        const float lowH = 2.4f, band = 0.12f;
        float z = BackWallZ + 0.15f;
        Part("MurFond_Bas", new Vector3(0, FloorY + lowH / 2f, z), new Vector3(2 * HallHalfWidth, lowH, 0.3f), wallLow);
        Part("MurFond_Bandeau", new Vector3(0, FloorY + lowH + band / 2f, z - 0.01f), new Vector3(2 * HallHalfWidth, band, 0.32f), accent);
        float highH = WallHeight - lowH - band;
        Part("MurFond_Haut", new Vector3(0, FloorY + lowH + band + highH / 2f, z), new Vector3(2 * HallHalfWidth, highH, 0.3f), wallHigh);

        // Murs latéraux (hors champ avec la caméra actuelle, présents si on la déplace).
        foreach (int side in new[] { -1, 1 })
            Part(side < 0 ? "MurGauche" : "MurDroit", new Vector3(side * (HallHalfWidth + 0.15f), FloorY + WallHeight / 2f, (BackWallZ + FrontZ) / 2f),
                 new Vector3(0.3f, WallHeight, depth), wallLow);

        // Piliers métalliques le long du mur du fond, fenêtres entre les piliers.
        const float bay = 6f, windowBottom = 3.0f, windowHeight = 1.1f;
        for (float x = -18f; x <= 18f; x += bay)
            Part("Pilier", new Vector3(x, FloorY + WallHeight / 2f, BackWallZ - 0.25f), new Vector3(0.45f, WallHeight, 0.45f), steel);
        for (float x = -15f; x <= 15f; x += bay)
        {
            var quad = Quad("Fenetre", new Vector3(x, FloorY + windowBottom + windowHeight / 2f, BackWallZ - 0.01f),
                            new Vector3(bay - 1.2f, windowHeight, 1f), window);
            quad.localRotation = Quaternion.identity;  // un Quad regarde vers -Z : face à la caméra
        }

        // Poutres du plafond (pas de toit : il projetterait une ombre sur tout l'atelier).
        for (float x = -18f; x <= 18f; x += bay)
            Part("Poutre", new Vector3(x, FloorY + WallHeight - 0.3f, (BackWallZ + FrontZ) / 2f), new Vector3(0.3f, 0.5f, depth), steel);
    }

    // ---- Équipements contre le mur du fond (aucun écran, aucun texte, aucune pièce) -----------------

    static void BackEquipment(Material steel, Material steelDark, Material cabinetLight, Material cabinetMid,
                              Material bin, Material machine, Material glass)
    {
        float wallFront = BackWallZ - 0.5f;  // devant les piliers

        // Armoires électriques : (x, largeur, hauteur, claire ?)
        var cabinets = new (float x, float w, float h, bool light)[]
        {
            (-13.2f, 1.2f, 2.0f, true), (-11.6f, 1.0f, 1.9f, false), (-4.2f, 0.9f, 2.0f, true),
            (-3.1f, 0.6f, 1.6f, true), (3.4f, 1.1f, 2.0f, false), (10.6f, 1.2f, 2.0f, true),
        };
        foreach (var c in cabinets)
        {
            var mat = c.light ? cabinetLight : cabinetMid;
            Part("Armoire", new Vector3(c.x, FloorY + c.h / 2f, wallFront - 0.3f), new Vector3(c.w, c.h, 0.6f), mat);
            Part("Armoire_Joint", new Vector3(c.x, FloorY + c.h / 2f, wallFront - 0.61f), new Vector3(0.02f, c.h * 0.9f, 0.02f), steelDark);
            Part("Armoire_Socle", new Vector3(c.x, FloorY + 0.05f, wallFront - 0.3f), new Vector3(c.w, 0.1f, 0.62f), steelDark);
        }

        // Étagères métalliques avec bacs.
        foreach (float x in new[] { -8.0f, 6.6f })
        {
            const float w = 1.9f, d = 0.55f, h = 2.0f;
            float cz = wallFront - d / 2f - 0.05f;
            foreach (int sx in new[] { -1, 1 })
                foreach (int sz in new[] { -1, 1 })
                    Part("Etagere_Montant", new Vector3(x + sx * (w / 2f - 0.03f), FloorY + h / 2f, cz + sz * (d / 2f - 0.03f)),
                         new Vector3(0.05f, h, 0.05f), steel);
            for (int level = 0; level < 4; level++)
            {
                float y = FloorY + 0.15f + level * 0.6f;
                Part("Etagere_Plateau", new Vector3(x, y, cz), new Vector3(w, 0.04f, d), steel);
                if (level == 3) continue;
                for (int i = 0; i < 3; i++)
                    Part("Bac", new Vector3(x - w / 3f + i * w / 3f, y + 0.14f, cz), new Vector3(0.5f, 0.24f, 0.4f), bin);
            }
        }

        // Machines au fond à droite et à gauche : volumes blancs avec une vitre sombre (pas un écran).
        foreach (var (x, w) in new[] { (14.6f, 2.4f), (-17.0f, 2.0f) })
        {
            const float h = 2.2f, d = 1.3f;
            Part("Machine", new Vector3(x, FloorY + h / 2f, wallFront - d / 2f - 0.2f), new Vector3(w, h, d), machine);
            Part("Machine_Vitre", new Vector3(x, FloorY + 1.3f, wallFront - d - 0.21f), new Vector3(w * 0.6f, 0.7f, 0.02f), glass);
            Part("Machine_Socle", new Vector3(x, FloorY + 0.08f, wallFront - d / 2f - 0.2f), new Vector3(w + 0.05f, 0.16f, d + 0.05f), steelDark);
            Part("Machine_Armoire", new Vector3(x + w / 2f + 0.45f, FloorY + 0.9f, wallFront - 0.35f), new Vector3(0.7f, 1.8f, 0.6f), cabinetLight);
        }
    }

    // ---- Marquages au sol ----------------------------------------------------------------------------

    static void FloorMarkings(Material hazard, Material yellow)
    {
        const float y = FloorY + 0.002f;
        // Bandes jaunes et noires qui délimitent la zone de la chaîne (devant le tapis, derrière la potence).
        foreach (float z in new[] { 1.05f, -0.75f })
        {
            var strip = Quad("Marquage_Securite", new Vector3(0, y, z), new Vector3(HazardLength, 0.10f, 1f), hazard);
            strip.localRotation = Quaternion.Euler(90f, 0f, 0f);  // à plat, face vers le haut
        }
        // Allée piétonne le long du mur du fond.
        foreach (float z in new[] { 6.2f, 7.6f })
        {
            var line = Quad("Ligne_Allee", new Vector3(0, y, z), new Vector3(2 * HallHalfWidth - 1f, 0.1f, 1f), yellow);
            line.localRotation = Quaternion.Euler(90f, 0f, 0f);
        }
    }

    /// <summary>Rayures diagonales jaunes et noires, générées par code (texture enregistrée comme asset).</summary>
    static Material HazardMaterial()
    {
        const string texPath = "Assets/Materials/Decor_Rayures.asset";
        const int size = 64;
        var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { name = "Decor_Rayures", wrapMode = TextureWrapMode.Repeat };
        var black = new Color(0.08f, 0.08f, 0.09f);
        for (int yy = 0; yy < size; yy++)
            for (int xx = 0; xx < size; xx++)
                tex.SetPixel(xx, yy, ((xx + yy) / (size / 2)) % 2 == 0 ? HazardYellow : black);
        tex.Apply();
        AssetDatabase.DeleteAsset(texPath);
        AssetDatabase.CreateAsset(tex, texPath);

        var mat = BuildScene.MakeMaterial("Decor_Securite", Color.white, smoothness: 0.3f);
        mat.SetTexture("_BaseMap", tex);
        mat.SetTextureScale("_BaseMap", new Vector2(HazardLength / 0.20f, 1f));  // une rayure toutes les ~10 cm
        EditorUtility.SetDirty(mat);
        return mat;
    }

    // ---- Éclairage ----------------------------------------------------------------------------------

    static void Lighting()
    {
        // Lumière d'intérieur : ambiance uniforme claire (AmbientLighting, appliquée au chargement)
        // + une seule lumière directionnelle venant d'en haut.
        root.gameObject.AddComponent<AmbientLighting>().Apply();
        RenderSettings.skybox = null;
        RenderSettings.fog = true;
        RenderSettings.fogMode = FogMode.Linear;
        RenderSettings.fogColor = Background;
        RenderSettings.fogStartDistance = 12f;
        RenderSettings.fogEndDistance = 55f;

        var sun = Object.FindAnyObjectByType<Light>();
        if (sun == null || sun.type != LightType.Directional) return;
        sun.name = "Eclairage";
        sun.transform.rotation = Quaternion.Euler(62f, -20f, 0f);  // de haut, légèrement de face
        sun.color = new Color(1f, 0.98f, 0.95f);
        sun.intensity = 1.0f;
        sun.shadows = LightShadows.Soft;  // l'export web retombe sur des ombres nettes
        sun.shadowStrength = 0.45f;
    }

    // ---- Aides ---------------------------------------------------------------------------------------

    static Transform Part(string name, Vector3 position, Vector3 scale, Material mat)
    {
        var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
        return Finish(go, name, position, scale, mat);
    }

    static Transform Quad(string name, Vector3 position, Vector3 scale, Material mat)
    {
        var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
        return Finish(go, name, position, scale, mat);
    }

    static Transform Finish(GameObject go, string name, Vector3 position, Vector3 scale, Material mat)
    {
        go.name = name;
        Object.DestroyImmediate(go.GetComponent<Collider>());
        go.transform.SetParent(root, false);
        go.transform.position = position;
        go.transform.localScale = scale;
        var r = go.GetComponent<Renderer>();
        r.sharedMaterial = mat;
        r.shadowCastingMode = ShadowCastingMode.Off;  // le décor ne projette pas d'ombre (performances)

        return go.transform;
    }
}
