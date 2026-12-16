import numpy as np
from sklearn.covariance import LedoitWolf


# gaussienne
def ajuster_gaussienne(features):
    features = np.asarray(features, dtype=np.float64)
    estimateur = LedoitWolf(assume_centered=False)
    estimateur.fit(features)
    return estimateur.location_, estimateur.precision_


# distance
def distance_mahalanobis(moyenne, precision, features):
    ecart = np.asarray(features, dtype=np.float64) - moyenne
    carre = np.einsum("ij,jk,ik->i", ecart, precision, ecart)
    carre = np.clip(carre, 0.0, None)
    return np.sqrt(carre)
