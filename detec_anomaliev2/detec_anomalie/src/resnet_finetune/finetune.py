import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score
from torch import nn
from torchvision import transforms
from torchvision.models import ResNet18_Weights, resnet18

from commun.donnees import ouvrir_image, sous_ensemble


pretraitement = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


# images du train
def choisir_train(manifeste, nombre_defauts=None, graine=0):
    saines = sous_ensemble(manifeste, "train_ok")
    defauts = sous_ensemble(manifeste, "pool_def")
    if nombre_defauts is not None:
        defauts = defauts.sample(n=nombre_defauts, random_state=graine)
    return pd.concat([saines, defauts]).reset_index(drop=True)


# modèle (1 = défaut)
def creer_modele():
    modele = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1)
    modele.fc = nn.Linear(512, 2)
    return modele


def charger_lot(chemins):
    lot = []
    for chemin in chemins:
        lot.append(pretraitement(ouvrir_image(chemin)))
    return torch.stack(lot)


# prédictions
def predire(modele, chemins, taille_lot=64):
    appareil = next(modele.parameters()).device
    modele.eval()
    predictions = []
    for debut in range(0, len(chemins), taille_lot):
        entrees = charger_lot(chemins[debut:debut + taille_lot]).to(appareil)
        with torch.no_grad():
            sorties = modele(entrees)
        predictions.append(sorties.argmax(1).cpu().numpy())
    return np.concatenate(predictions)


# entraînement : fc seule, ou fc + layer4
def entrainer(modele, train, validation, fichier, epoques=10, taille_lot=16, degeler_layer4=False, graine=0):
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(graine)
    generateur = np.random.default_rng(graine)
    modele = modele.to(appareil)
    for parametre in modele.parameters():
        parametre.requires_grad = False
    for parametre in modele.fc.parameters():
        parametre.requires_grad = True
    if degeler_layer4:
        for parametre in modele.layer4.parameters():
            parametre.requires_grad = True
        optimiseur = torch.optim.Adam([
            {"params": modele.layer4.parameters(), "lr": 1e-5},
            {"params": modele.fc.parameters(), "lr": 1e-4},
        ])
    else:
        optimiseur = torch.optim.Adam(modele.fc.parameters(), lr=1e-3)
    perte_fonction = nn.CrossEntropyLoss()
    chemins = train["path"].to_numpy()
    classes = (train["label"] == "def").to_numpy().astype(np.int64)
    vrai_validation = (validation["label"] == "def").to_numpy().astype(int)
    meilleur_f1 = -1.0
    historique = []
    for epoque in range(1, epoques + 1):
        modele.eval()
        modele.fc.train()
        if degeler_layer4:
            modele.layer4.train()
        ordre = generateur.permutation(len(chemins))
        pertes = []
        for debut in range(0, len(ordre), taille_lot):
            indices = ordre[debut:debut + taille_lot]
            entrees = charger_lot(chemins[indices]).to(appareil)
            cibles = torch.from_numpy(classes[indices]).to(appareil)
            sorties = modele(entrees)
            perte = perte_fonction(sorties, cibles)
            optimiseur.zero_grad()
            perte.backward()
            optimiseur.step()
            pertes.append(perte.item())
        predictions = predire(modele, list(validation["path"]))
        f1 = f1_score(vrai_validation, predictions, zero_division=0)
        perte_moyenne = float(np.mean(pertes))
        print("epoque", epoque, "perte", round(perte_moyenne, 4), "f1 validation", round(f1, 4))
        historique.append({"epoque": epoque, "perte": perte_moyenne, "f1": f1})
        if f1 > meilleur_f1:
            meilleur_f1 = f1
            torch.save(modele.state_dict(), fichier)
    modele.load_state_dict(torch.load(fichier, map_location=appareil, weights_only=True))
    return modele, pd.DataFrame(historique)


def charger_modele(fichier):
    modele = creer_modele()
    modele.load_state_dict(torch.load(fichier, map_location="cpu", weights_only=True))
    if torch.cuda.is_available():
        modele = modele.cuda()
    return modele.eval()


# score : sortie défaut - sortie saine
def scores(modele, chemins, taille_lot=64):
    appareil = next(modele.parameters()).device
    modele.eval()
    resultat = []
    for debut in range(0, len(chemins), taille_lot):
        entrees = charger_lot(chemins[debut:debut + taille_lot]).to(appareil)
        with torch.no_grad():
            sorties = modele(entrees)
        ecart = sorties[:, 1] - sorties[:, 0]
        resultat.append(ecart.cpu().numpy())
    return np.concatenate(resultat)
