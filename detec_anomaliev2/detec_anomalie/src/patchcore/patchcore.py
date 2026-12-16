import os

import numpy as np
import pandas as pd
import cv2
import torch
import torch.nn.functional as F
from PIL import Image
from torchvision import models, transforms

from commun.donnees import RACINE, DOSSIER_RAW


# étape 0 : réglages et backbone resnet18 gelé
device = "cuda" if torch.cuda.is_available() else "cpu"

transfo = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

modele = models.resnet18(weights="DEFAULT")
modele.eval()
for p in modele.parameters():
    p.requires_grad = False
modele = modele.to(device)

bq = None

dossier_projet = str(RACINE)
dossier_raw = str(DOSSIER_RAW)
dossier_data = os.path.join(dossier_raw, "casting_data", "casting_data")
dossier_csv = os.path.join(dossier_projet, "data", "csv")
dossier_sorties = os.path.join(dossier_projet, "outputs")


# lire bank.csv ou val.csv
def lire_csv(nom):
    df = pd.read_csv(os.path.join(dossier_csv, nom))
    chemins = []
    for chemin in df["chemin"]:
        nom_img = os.path.basename(chemin)
        chemins.append(os.path.join(dossier_data, "train", "ok_front", nom_img))
    return chemins


# lister les images d'un dossier de test
def lister_images(classe):
    d = os.path.join(dossier_data, "test", classe)
    chemins = []
    for nom in sorted(os.listdir(d)):
        if nom.endswith(".jpeg"):
            chemins.append(os.path.join(d, nom))
    return chemins


# étape 0 bis : cadre carré autour de l'anneau sombre de la pièce
def cadre_piece(img):
    larg, haut = img.size
    g = np.array(img.convert("L"))
    g = cv2.GaussianBlur(g, (0, 0), 3)
    sombre = (g < 50).astype(np.uint8)
    cont, _ = cv2.findContours(sombre, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if len(cont) == 0:
        return (0, 0, larg, haut)
    anneau = cont[0]
    for c in cont:
        if cv2.contourArea(c) > cv2.contourArea(anneau):
            anneau = c
    x, y, w, h = cv2.boundingRect(anneau)
    cote = 2.0 * max(w, h)
    cote = min(cote, larg, haut)
    gauche = x + w / 2 - cote / 2
    gauche = max(gauche, 0)
    gauche = min(gauche, larg - cote)
    dessus = y + h / 2 - cote / 2
    dessus = max(dessus, 0)
    dessus = min(dessus, haut - cote)
    return (int(gauche), int(dessus), int(gauche + cote), int(dessus + cote))


# étape 0 ter : recadrer l'image sur la pièce
def recadrer(img):
    return img.crop(cadre_piece(img))


# étape 1 : extraire les features de layer2 et layer3
def extraire_features(x):
    with torch.no_grad():
        x = modele.conv1(x)
        x = modele.bn1(x)
        x = modele.relu(x)
        x = modele.maxpool(x)
        x = modele.layer1(x)
        f2 = modele.layer2(x)
        f3 = modele.layer3(f2)
    return f2, f3


# étape 2 : construire les patchs
def construire_patchs(f2, f3):
    f2 = F.avg_pool2d(f2, kernel_size=3, stride=1, padding=1)
    f3 = F.avg_pool2d(f3, kernel_size=3, stride=1, padding=1)
    f3 = F.interpolate(f3, size=(28, 28), mode="bilinear", align_corners=False)
    feat = torch.cat([f2, f3], dim=1)
    feat = feat.permute(0, 2, 3, 1)
    pat = feat.reshape(-1, 384)
    return pat


# étape 3 : remplir la banque
def remplir_banque(chemins, taille_lot=32, recadrage=False):
    n = len(chemins)
    bq_brute = np.empty((n * 784, 384), dtype=np.float16)
    for debut in range(0, n, taille_lot):
        fin = min(debut + taille_lot, n)
        lot = []
        for chemin in chemins[debut:fin]:
            img = Image.open(chemin)
            img = img.convert("RGB")
            if recadrage:
                img = recadrer(img)
            lot.append(transfo(img))
        x = torch.stack(lot)
        x = x.to(device)
        f2, f3 = extraire_features(x)
        pat = construire_patchs(f2, f3)
        pat = pat.half().cpu().numpy()
        bq_brute[debut * 784:fin * 784] = pat
    print("patchs", bq_brute.shape[0])
    return bq_brute


# étape 4 : coreset glouton
def coreset_glouton(bq_brute, taux=0.01, taille_lot=500_000):
    n = bq_brute.shape[0]
    k = int(n * taux)

    gen = torch.Generator().manual_seed(0)
    proj = torch.randn(bq_brute.shape[1], 128, generator=gen)
    proj = proj.to(device)
    bq_proj = torch.empty((n, 128), device=device)
    for debut in range(0, n, taille_lot):
        fin = min(debut + taille_lot, n)
        lot = torch.from_numpy(bq_brute[debut:fin])
        lot = lot.to(device).float()
        bq_proj[debut:fin] = lot @ proj

    dist_min = torch.full((n,), float("inf"), device=device)
    rng = np.random.default_rng(0)
    dernier = int(rng.integers(n))
    cs = []
    for i in range(k):
        cs.append(dernier)
        centre = bq_proj[dernier:dernier + 1]
        for debut in range(0, n, taille_lot):
            fin = min(debut + taille_lot, n)
            dist = torch.cdist(bq_proj[debut:fin], centre)
            dist = dist[:, 0]
            dist_min[debut:fin] = torch.minimum(dist_min[debut:fin], dist)
        dernier = int(torch.argmax(dist_min))
    print("coreset", k)
    return np.array(cs)


# étape 4 bis : sous-échantillonnage aléatoire
def sous_echantillonnage_aleatoire(bq_brute, taux=0.01):
    n = bq_brute.shape[0]
    k = int(n * taux)
    rng = np.random.default_rng(0)
    idx = rng.choice(n, size=k, replace=False)
    print("aleatoire", k)
    return idx


# étape 5 : sauver la banque
def sauver_banque(bq_reduite, chemin):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    torch.save(bq_reduite.cpu(), chemin)


# étape 5 bis : charger la banque
def charger_banque(chemin):
    global bq
    bq = torch.load(chemin, map_location=device)
    print("banque", bq.shape[0])


# étape 6 : distance de chaque patch au plus proche voisin
def scores_patchs(img):
    img = img.convert("RGB")
    x = transfo(img)
    x = x.unsqueeze(0).to(device)
    f2, f3 = extraire_features(x)
    pat = construire_patchs(f2, f3)
    dist = torch.cdist(pat, bq)
    dist = torch.min(dist, dim=1).values
    dist = dist.reshape(28, 28)
    return dist


# étape 6 bis : score de l'image
def score(img):
    dist = scores_patchs(img)
    sc = float(torch.max(dist))
    return sc


# étape 7 : carte d'anomalie
def carte_anomalie(img):
    dist = scores_patchs(img)
    dist = dist.unsqueeze(0).unsqueeze(0)
    larg, haut = img.size
    carte = F.interpolate(dist, size=(haut, larg), mode="bilinear", align_corners=False)
    carte = carte[0, 0].cpu().numpy()
    carte = cv2.GaussianBlur(carte, (0, 0), sigmaX=4)
    return carte
