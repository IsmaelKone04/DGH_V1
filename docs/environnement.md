# Environnement de développement SIGFOR

## Contrainte disque

Le disque C: est saturé (< 7 Go libres). **Toute écriture se fait exclusivement sur D:**.

## Initialisation de session (obligatoire)

Au début de chaque session PowerShell, exécuter :

```powershell
. D:\SIGFOR\scripts\init_session.ps1
```

Le script effectue automatiquement :
1. Vérification de l'espace libre sur D:
2. Pose des variables d'environnement (TEMP, TMP, PIP_CACHE_DIR, PYTHONPYCACHEPREFIX) sur D:
3. Activation du virtualenv Python (`D:\SIGFOR\.venv`)
4. Contrôle que rien ne pointe vers C:

## Variables d'environnement posées

| Variable | Valeur | Rôle |
|---|---|---|
| `TEMP` | `D:\SIGFOR\tmp` | Fichiers temporaires système |
| `TMP` | `D:\SIGFOR\tmp` | Alias de TEMP |
| `PIP_CACHE_DIR` | `D:\SIGFOR\.cache\pip` | Cache pip (évite les téléchargements répétés) |
| `PYTHONPYCACHEPREFIX` | `D:\SIGFOR\.cache\pycache` | Fichiers `.pyc` compilés |

## Arborescence du projet

```
D:\SIGFOR\
├── CLAUDE.md                  # loi du projet
├── .env.example               # variables d'environnement modèles (versionné)
├── .env                       # secrets réels (non versionné)
├── .gitignore
├── requirements.txt
├── requirements-dev.txt
├── manage.py
├── config/                    # settings Django (base/dev/prod), urls, wsgi
├── apps/
│   ├── referentiels/
│   ├── puits/
│   ├── comptes/
│   ├── audit/
│   ├── recherche/
│   ├── exports/
│   ├── imports/
│   └── api/
├── etl/
├── sql/                       # livrable documentaire DDL
├── tests/
├── docs/                      # guides et documentation
├── scripts/                   # utilitaires PowerShell
│   └── init_session.ps1       # initialisation de session
├── docker/                    # Phase 8 uniquement
├── donnees/                   # fichier Excel source (non versionné)
├── tmp/                       # fichiers temporaires (non versionné)
├── .cache/                    # caches pip/pycache (non versionné)
└── .venv/                     # virtualenv Python (non versionné)
```

## Virtualenv Python

```powershell
# Création (sous-tâche 0.1.2.1)
python -m venv D:\SIGFOR\.venv

# Activation manuelle si le script ne l'a pas fait
. D:\SIGFOR\.venv\Scripts\Activate.ps1

# Vérification que pip cache est sur D:
pip cache dir
```

## PostgreSQL

- `PGDATA` : doit être sur D: (`D:\SIGFOR\pgdata`) ou volumes Docker sur D:
- Bases : `sigfor_dev` (développement) et `sigfor_test` (tests automatisés)
- Utilisateur applicatif : `sigfor_app`

## Règle permanente

> Avant toute opération volumineuse (pip install, docker build, dump BDD), vérifier l'espace libre sur D: et confirmer que la cible est bien D:.
