# SIGFOR — Système d'Information de Gestion des Forages Pétroliers

Application web de gestion des ~300 puits pétroliers forés en Côte d'Ivoire depuis 1957, migrant d'un classeur Excel vers une base PostgreSQL sécurisée avec interface web complète.

## Fonctionnalités principales

- **Gestion des puits** : CRUD complet avec validation métier, suppression logique, restauration
- **Gestion des forages** : rattachement aux puits, horizons forés par formation
- **Recherche multicritère** : nom, bloc, opérateur, statut, type, profondeur, période
- **Import Excel récurrent** : pipeline ETL avec simulation (dry-run), quarantaine, rapport d'arbitrage
- **Exports** : Excel, CSV, PDF (fiches puits et listes filtrées)
- **Rapports statistiques** : répartition par bloc, statut, type, décennie ; rapport financier AFE vs coût réel
- **API REST** : endpoints lecture/écriture documentés Swagger sur `/api/docs/`
- **Journal d'audit** : traçabilité complète des modifications (qui, quand, avant/après)
- **Rôles** : Admin / Gestionnaire / Lecteur avec permissions granulaires

## Stack technique

| Composant | Choix |
|-----------|-------|
| Backend | Python 3.12 + Django 5 |
| Base de données | PostgreSQL 16 + PostGIS |
| API | Django REST Framework + drf-spectacular (OpenAPI 3) |
| Frontend | Templates Django + Bootstrap 5 + HTMX |
| ETL | pandas + openpyxl (règles R1–R10) |
| Audit | django-simple-history |
| Exports | openpyxl, WeasyPrint (PDF) |
| Tests | pytest + pytest-django + pytest-cov |

## Installation rapide

```powershell
# 1. Cloner le dépôt
git clone <url-depot-prive> D:\SIGFOR
cd D:\SIGFOR

# 2. Environnement virtuel (sur D: — C: saturé)
python -m venv D:\SIGFOR\.venv
D:\SIGFOR\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Configuration
Copy-Item .env.example .env
# Éditer .env avec vos paramètres PostgreSQL et Django

# 4. Base de données
python manage.py migrate --settings=config.settings.dev
python manage.py createsuperuser --settings=config.settings.dev

# 5. Lancer le serveur
python manage.py runserver --settings=config.settings.dev
```

L'application est accessible sur `http://localhost:8000`.

## Tests

```powershell
# Suite complète avec couverture
pytest --cov=apps --cov=etl -q

# Vérification sécurité production
$env:DJANGO_SETTINGS_MODULE="config.settings.prod"
$env:DJANGO_ALLOWED_HOSTS="sigfor.ci"
python manage.py check --deploy
```

## Documentation

| Document | Contenu |
|----------|---------|
| [Guide utilisateur](docs/guide_utilisateur.md) | Utilisation par rôle, import Excel, exports |
| [Guide d'exploitation](docs/exploitation.md) | Installation, sauvegarde, migrations, monitoring |
| [Schéma SQL](sql/schema_complet.sql) | DDL de référence PostgreSQL |
| [OpenAPI](docs/openapi.yaml) | Schéma de l'API REST (généré automatiquement) |
| [CLAUDE.md](CLAUDE.md) | Cahier des charges et règles de développement |

## Structure du projet

```
D:\SIGFOR\
├── apps/
│   ├── referentiels/   # Bloc, Opérateur, Rig, Contracteur, Formation
│   ├── puits/          # Puits, Forage, ForageHorizon
│   ├── comptes/        # Utilisateur, rôles
│   ├── audit/          # Journal d'audit
│   ├── imports/        # Import Excel récurrent (Admin)
│   └── api/            # API REST + Swagger
├── etl/                # Pipeline ETL (règles R1–R10)
├── config/             # Settings Django (base/dev/prod)
├── templates/          # Templates HTML
├── tests/              # Tests (miroir de apps/ et etl/)
├── docs/               # Documentation
└── sql/                # Schéma SQL documentaire
```

## Licence

Projet propriétaire — usage interne uniquement. Toute la stack est 100 % open source.
