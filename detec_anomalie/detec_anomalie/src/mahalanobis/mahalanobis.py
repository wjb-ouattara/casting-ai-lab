import numpy as np
import torch
from torchvision import transforms
from torchvision.models import ResNet18_Weights, resnet18

from commun.donnees import ouvrir_image
from commun.gaussienne import distance_mahalanobis


pretraitement = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


# resnet18 gelé
def creer_reseau():
    reseau = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1)
    reseau.fc = torch.nn.Identity()
    return reseau.eval()


# features 512
def extraire_features(reseau, chemins, taille_lot=64):
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    reseau = reseau.to(appareil)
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
def scores(reseau, moyenne, precision, chemins):
    features = extraire_features(reseau, chemins)
    return distance_mahalanobis(moyenne, precision, features)
