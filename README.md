# CASTING AI LAB

Plateforme de détection d'anomalies sur des roues de pompe en fonderie
(dataset Kaggle « Real-Life Industrial Dataset of Casting Product »).

## Architecture 

```
frontend/ (React + Tailwind, port 5173)  --HTTP /api/*-->  backend/ (FastAPI, port 8000)
                                                              |
                                              artifacts/<méthode>/method.json + poids
```

- Le navigateur ne fait tourner aucun modèle : il envoie l'image à l'API, qui renvoie les scores.
- Une méthode = un dossier dans `artifacts/`. Ajouter PatchCore ou ResNet18 plus tard ne demande aucun changement de code dans la plateforme.
- `data/` et `artifacts/` ne vont jamais dans Git (licence du dataset, taille des poids).

## Lancer en local (Windows 11, PowerShell)

Environnement de référence : Windows natif, Python 3.11 (via le lanceur `py`), Node 20 ou plus.

Backend :

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu   # quand une méthode sera ajoutée
pytest -q
uvicorn casting_lab.api.main:app --reload --port 8000
```

Si PowerShell refuse d'exécuter `Activate.ps1`, lancer une fois :
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Frontend (autre terminal) :

```powershell
cd frontend
npm install
npm run dev
```

Puis ouvrir http://localhost:5173.
