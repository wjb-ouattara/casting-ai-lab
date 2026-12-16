import math
import random

import numpy as np
import torch
from PIL import Image, ImageEnhance
from torch import nn
from torchvision import transforms
from torchvision.models import ResNet18_Weights, resnet18

from commun.donnees import gris, ouvrir_image
from commun.gaussienne import distance_mahalanobis


TAILLE = 256
RAYON = 0.4
MOYENNE_IMAGENET = [0.485, 0.456, 0.406]
ECART_IMAGENET = [0.229, 0.224, 0.225]
SYMETRIES = [None,
             Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270,
             Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.TRANSPOSE,
             Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.TRANSVERSE]

pretraitement = transforms.Compose([
    transforms.Resize((TAILLE, TAILLE)),
    transforms.ToTensor(),
    transforms.Normalize(MOYENNE_IMAGENET, ECART_IMAGENET),
])


# symétrie aléatoire
def symetrie_aleatoire(image, generateur):
    symetrie = generateur.choice(SYMETRIES)
    if symetrie is None:
        return image
    return image.transpose(symetrie)


def dans_le_disque(x, y, largeur, hauteur, taille):
    centre = taille / 2
    rayon = RAYON * taille
    coins = [(x, y), (x + largeur, y), (x, y + hauteur), (x + largeur, y + hauteur)]
    for coin_x, coin_y in coins:
        if math.hypot(coin_x - centre, coin_y - centre) > rayon:
            return False
    return True


# position dans le disque de la pièce
def placer(largeur, hauteur, taille, generateur):
    for _ in range(100):
        x = generateur.randint(0, taille - largeur)
        y = generateur.randint(0, taille - hauteur)
        if dans_le_disque(x, y, largeur, hauteur, taille):
            return x, y
    centre = taille // 2
    return centre - largeur // 2, centre - hauteur // 2


def modifier_couleurs(morceau, generateur, force=0.1):
    operations = [ImageEnhance.Brightness, ImageEnhance.Contrast]
    generateur.shuffle(operations)
    for operation in operations:
        facteur = generateur.uniform(1 - force, 1 + force)
        morceau = operation(morceau).enhance(facteur)
    return morceau


# rectangle découpé puis recollé
def couper_coller(image, generateur):
    taille = image.width
    surface_disque = math.pi * (RAYON * taille) ** 2
    surface = generateur.uniform(0.02, 0.15) * surface_disque
    bornes = generateur.choice([(0.3, 1.0), (1.0, 3.3)])
    rapport = generateur.uniform(bornes[0], bornes[1])
    largeur = int(round(math.sqrt(surface * rapport)))
    largeur = max(2, min(largeur, taille // 2))
    hauteur = int(round(math.sqrt(surface / rapport)))
    hauteur = max(2, min(hauteur, taille // 2))
    source_x, source_y = placer(largeur, hauteur, taille, generateur)
    cible_x, cible_y = placer(largeur, hauteur, taille, generateur)
    morceau = image.crop((source_x, source_y, source_x + largeur, source_y + hauteur))
    morceau = modifier_couleurs(morceau, generateur)
    resultat = image.copy()
    resultat.paste(morceau, (cible_x, cible_y))
    return resultat


# fine bande tournée puis recollée
def cicatrice(image, generateur):
    taille = image.width
    largeur = generateur.randint(2, 16)
    hauteur = generateur.randint(10, 25)
    source_x, source_y = placer(largeur, hauteur, taille, generateur)
    morceau = image.crop((source_x, source_y, source_x + largeur, source_y + hauteur))
    morceau = modifier_couleurs(morceau, generateur)
    morceau = morceau.convert("RGBA")
    angle = generateur.uniform(-45, 45)
    morceau = morceau.rotate(angle, expand=True, resample=Image.Resampling.BILINEAR)
    cible_x, cible_y = placer(morceau.width, morceau.height, taille, generateur)
    masque = morceau.getchannel("A")
    resultat = image.copy()
    resultat.paste(morceau.convert(image.mode), (cible_x, cible_y), mask=masque)
    return resultat


VARIANTES = {
    "cutpaste": [couper_coller],
    "scar": [cicatrice],
    "3way": [couper_coller, cicatrice],
}


# images du train
def charger_images(tableau):
    images = []
    for chemin in tableau["path"]:
        image = ouvrir_image(chemin).convert("L").resize((TAILLE, TAILLE))
        images.append(image)
    return images


# lot d'entraînement
def faire_lot(images, augmentations, taille_lot, generateur):
    nombre_images = max(1, taille_lot // (1 + len(augmentations)))
    entrees = []
    classes = []
    for _ in range(nombre_images):
        base = generateur.choice(images)
        base = symetrie_aleatoire(base, generateur)
        entrees.append(pretraitement(gris(base)))
        classes.append(0)
        for numero, augmentation in enumerate(augmentations, start=1):
            modifiee = augmentation(base, generateur)
            entrees.append(pretraitement(gris(modifiee)))
            classes.append(numero)
    return torch.stack(entrees), torch.tensor(classes)


# modèle
def creer_modele(nombre_classes, imagenet=True):
    poids = None
    if imagenet:
        poids = ResNet18_Weights.IMAGENET1K_V1
    reseau = resnet18(weights=poids)
    reseau.fc = nn.Identity()
    tete = nn.Sequential(
        nn.Linear(512, 512), nn.BatchNorm1d(512), nn.ReLU(inplace=True),
        nn.Linear(512, 128), nn.BatchNorm1d(128), nn.ReLU(inplace=True),
    )
    classifieur = nn.Linear(128, nombre_classes)
    return nn.Sequential(reseau, tete, classifieur)


# entraînement
def entrainer(modele, images, variante, dossier, epoques=256, pas_par_epoque=256, taille_lot=None, graine=2026):
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(graine)
    generateur = random.Random(graine * 1000)
    augmentations = VARIANTES[variante]
    if taille_lot is None:
        taille_lot = 64
        if variante == "3way":
            taille_lot = 96
    modele = modele.to(appareil)
    modele.train()
    optimiseur = torch.optim.SGD(modele.parameters(), lr=0.03, momentum=0.9, weight_decay=3e-5)
    planning = torch.optim.lr_scheduler.CosineAnnealingLR(optimiseur, T_max=epoques * pas_par_epoque)
    echelle = torch.amp.GradScaler("cuda", enabled=appareil == "cuda")
    perte_fonction = nn.CrossEntropyLoss()
    for epoque in range(1, epoques + 1):
        pertes = []
        justes = 0
        vus = 0
        for _ in range(pas_par_epoque):
            entrees, classes = faire_lot(images, augmentations, taille_lot, generateur)
            entrees = entrees.to(appareil)
            classes = classes.to(appareil)
            with torch.autocast(device_type=appareil, dtype=torch.float16, enabled=appareil == "cuda"):
                sorties = modele(entrees)
                perte = perte_fonction(sorties, classes)
            optimiseur.zero_grad(set_to_none=True)
            echelle.scale(perte).backward()
            echelle.step(optimiseur)
            echelle.update()
            planning.step()
            pertes.append(perte.item())
            justes += int((sorties.argmax(1) == classes).sum())
            vus += len(classes)
        print("epoque", epoque, "perte", round(float(np.mean(pertes)), 4), "precision", round(justes / vus, 3))
        if epoque % 8 == 0 or epoque == epoques:
            torch.save(modele.state_dict(), dossier / "poids.pt")
    return modele


# chargement des poids
def charger_poids(modele, chemin):
    etat = torch.load(chemin, map_location="cpu", weights_only=True)
    nouvel_etat = {}
    for cle, valeur in etat.items():
        cle = cle.replace("backbone.", "0.", 1)
        cle = cle.replace("head.", "1.", 1)
        cle = cle.replace("classifier.", "2.", 1)
        nouvel_etat[cle] = valeur
    modele.load_state_dict(nouvel_etat)
    return modele.eval()


# features 512
def extraire_features(modele, chemins, taille_lot=64):
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    reseau = modele[0].to(appareil).eval()
    features = []
    for debut in range(0, len(chemins), taille_lot):
        lot = []
        for chemin in chemins[debut:debut + taille_lot]:
            lot.append(pretraitement(ouvrir_image(chemin)))
        with torch.no_grad():
            sortie = reseau(torch.stack(lot).to(appareil))
        features.append(sortie.cpu().numpy())
    return np.concatenate(features)


# scores
def scores(modele, moyenne, precision, chemins):
    features = extraire_features(modele, chemins)
    return distance_mahalanobis(moyenne, precision, features)
