# CLAUDE.md — Projet SIGFOR
## Système d'Information de Gestion des Forages Pétroliers — Migration Excel → PostgreSQL + Application Web

> **Ce fichier est la loi du projet.** Claude Code doit le lire intégralement au début de chaque session et s'y conformer strictement. En cas de conflit entre une instruction ponctuelle et ce fichier, demander un arbitrage à l'utilisateur avant d'agir.

---

## 0. CONTRAINTE SYSTÈME CRITIQUE — DISQUE D OBLIGATOIRE

⛔ **Le disque C: est saturé (moins de 3 Go libres). INTERDICTION ABSOLUE d'écrire quoi que ce soit sur C:.** Tout fichier — projet, dépendances, caches, fichiers temporaires, données, sauvegardes, images Docker — doit résider sur **D:**.

Au tout début de la **première session** (Phase 0), et à vérifier au début de **chaque session** :

```powershell
# Racine du projet
D:\sigfor\

# Variables d'environnement de session (à poser à CHAQUE session avant toute commande)
$env:TEMP = "D:\sigfor\tmp"
$env:TMP  = "D:\sigfor\tmp"
$env:PIP_CACHE_DIR = "D:\sigfor\.cache\pip"
$env:PYTHONPYCACHEPREFIX = "D:\sigfor\.cache\pycache"
# (créer les dossiers s'ils n'existent pas : mkdir D:\sigfor\tmp, etc.)
```

Règles permanentes :
1. **Environnement virtuel Python** : `D:\sigfor\.venv` (jamais dans AppData).
2. **Caches pip / npm / pytest** : sous `D:\sigfor\.cache\`. Si npm est utilisé : `npm config set cache D:\sigfor\.cache\npm`.
3. **PostgreSQL** : si installation locale, le répertoire de données (`PGDATA`) doit être sur D: (`D:\sigfor\pgdata`). Si PostgreSQL tourne via Docker, les volumes doivent être mappés sur D:.
4. **Docker Desktop** : avant la Phase 8, vérifier que l'image disque WSL2/Docker est déplacée sur D: (Settings → Resources → Disk image location, ou `wsl --export` / `--import` vers D:). Si ce n'est pas le cas, **s'arrêter et demander à l'utilisateur** de faire la manipulation — ne jamais télécharger d'images Docker tant que Docker écrit sur C:.
5. **Téléchargements** (fichiers Excel de test, wheels, etc.) : toujours dans `D:\sigfor\tmp` ou un sous-dossier du projet.
6. Avant toute opération volumineuse (pip install, docker build, dump), **vérifier l'espace libre** et confirmer que la cible est sur D:.
7. Si une commande ou un outil tente d'écrire sur C: sans alternative possible : **stopper et demander l'autorisation explicite de l'utilisateur**.

---

## 1. CONTEXTE DU PROJET

L'entreprise (secteur pétrolier, Côte d'Ivoire) gère ~300 puits forés entre 1957 et 2025 dans un classeur Excel de 4 feuilles :

| Feuille | Contenu | Rôle dans la migration |
|---|---|---|
| `Puits Chrono` | 297 puits, noms uniques, schéma régulier | **Source pivot** pour l'entité PUITS |
| `Puits forés depuis 1956` | ~295 puits, 22 colonnes (KB, formation au TD, contracteur, coût) | Enrichissement + contrôle croisé |
| `Puits par blocs` | ~300 puits, coordonnées fond de puits | Enrichissement + contrôle croisé |
| `Doc forage depuis 2011` | ~110 forages en sections annuelles (rig, AFE, coût réel, durée, fuel, horizons forés) | Source de l'entité FORAGE (période récente) |

Anomalies vérifiées (à traiter par l'ETL, jamais à ignorer) : 14 graphies de statut pour ~6 valeurs réelles ; 10 graphies de type pour 4-5 valeurs ; 45 graphies de blocs (espaces variables : `CI -520`, `CI - 520`) ; incohérences inter-feuilles (ex. VITRE-1 : bloc CI-303 dans une feuille, CI-520 dans une autre) ; coordonnées DMS en texte avec apostrophes variées ; X/Y métriques parfois erronés (Y=55444 au lieu de ~554440 pour IVCO-18) ; opérateur manquant 50 % ; coût manquant 78 % ; formules embarquées (`=M5*0.3048`) ; unités mélangées (ft/m) ; mention « Onshore » placée dans des colonnes de profondeur d'eau.

**Objectif** : base PostgreSQL 16 + application web Django 5 sécurisée, accessible à distance (HTTPS), avec rôles (Admin / Gestionnaire / Lecteur), journal d'audit, exports Excel/CSV/PDF, **fonction d'import Excel récurrent réservée à l'administrateur**, API documentée Swagger, tests obligatoires, conteneurisation finale.

**Contrainte budgétaire** : 100 % open source, aucune licence payante.

---

## 2. MÉTHODOLOGIE DE TRAVAIL — VALIDATION CONTINUE OBLIGATOIRE

### 2.1 Hiérarchie de découpage

```
PHASE → SOUS-PHASE → TÂCHE → SOUS-TÂCHE
```

Le développement avance **strictement séquentiellement**, sous-tâche par sous-tâche. **Aucun saut, aucune anticipation, aucune parallélisation.**

### 2.2 Règle préalable : analyser le fichier Excel réel avant toute génération

⛔ **Avant de générer le moindre schéma SQL, modèle Django, script ETL ou référentiel initial, Claude Code DOIT :**

1. Lire le fichier Excel source situé dans `D:\sigfor\donnees\` avec openpyxl (`data_only=True`).
2. Identifier les feuilles, les en-têtes, les lignes utiles.
3. Extraire les valeurs distinctes réelles des colonnes clés (statuts, types, blocs, opérateurs, formations, rigs, contracteurs).
4. Présenter un rapport d'analyse à l'utilisateur.
5. Baser **toutes** les décisions de modélisation (ENUM, référentiels initiaux, règles ETL) sur les données effectivement trouvées dans le fichier — **jamais sur des hypothèses ou des valeurs en dur copiées depuis ce document**.

Les listes d'anomalies et de valeurs citées dans le §1 (contexte) ci-dessus proviennent d'une analyse préalable et servent de **guide de vérification** — elles ne remplacent pas l'analyse directe du fichier par Claude Code.

### 2.3 Protocole de fin de SOUS-TÂCHE (obligatoire, sans exception)

À la fin de **chaque sous-tâche**, Claude Code doit produire le bloc suivant puis **S'ARRÊTER** :

```
═══════════════════════════════════════════════
✅ SOUS-TÂCHE [X.Y.Z.n] TERMINÉE — <titre>
───────────────────────────────────────────────
1. CE QUI A ÉTÉ RÉALISÉ
   <explication claire, en français>

2. FICHIERS CRÉÉS / MODIFIÉS
   - chemin/fichier1  (créé | modifié)  — rôle
   - chemin/fichier2  ...

3. RÉSULTATS OBTENUS
   <sorties de commandes, captures de tests, compteurs, preuves concrètes>

4. ⏸ AUTORISATION REQUISE
   Puis-je passer à la sous-tâche [suivante] — <titre> ?
═══════════════════════════════════════════════
```

🚫 **Interdiction formelle de continuer vers la sous-tâche suivante sans réponse explicite de l'utilisateur** (« oui », « valide », « continue », etc.). Si l'utilisateur demande des corrections, les appliquer, re-présenter le bloc, et attendre à nouveau.

### 2.4 Protocole de fin de TÂCHE, MODULE, FONCTIONNALITÉ et PHASE

À la fin de chaque **tâche**, **module**, **fonctionnalité** et **phase**, en plus du protocole 2.3 :

1. **Exécuter la suite de tests** concernée (`pytest` ciblé pour une tâche ; `pytest` complet pour une phase).
2. **Analyser les résultats** (tests passés / échoués / ignorés, couverture).
3. **Corriger** toute erreur détectée, relancer les tests jusqu'au vert.
4. **Présenter un rapport** structuré :

```
📊 RAPPORT DE [TÂCHE|MODULE|PHASE] [X.Y]
- Tests exécutés : N | Réussis : N | Échoués : 0 | Couverture : XX %
- Anomalies détectées et corrections apportées : ...
- État du dépôt Git : branche, derniers commits
- Écarts éventuels par rapport au cahier des charges : ...
- Risques / points d'attention pour la suite : ...
```

5. **Attendre la validation** de l'utilisateur. **Aucune phase ne démarre tant que la précédente n'est pas validée.**

### 2.5 Gestion Git (obligatoire dès la Phase 0)

- Dépôt initialisé **en local** dans `D:\sigfor`. Si l'utilisateur fournit une URL de dépôt distant (GitHub ou GitLab, **privé**), configurer le remote et pousser. **Sinon**, continuer en local et noter l'action en attente — ne jamais créer de compte ou de dépôt distant sans les identifiants de l'utilisateur.
- Branches : `main` (stable, uniquement du code validé) et `dev` (branche active de développement).
- **Tout développement se fait sur `dev`** (ou une branche `feature/...` issue de `dev` pour les fonctionnalités importantes, fusionnée dans `dev` une fois la fonctionnalité validée).
- Fusion `dev` → `main` **uniquement** à la fin d'une phase validée par l'utilisateur.
- Commits atomiques en français, format : `feat(scope): ...`, `fix(scope): ...`, `test(scope): ...`, `docs(scope): ...`. Un commit minimum par sous-tâche validée.
- `.gitignore` dès le départ : `.venv/`, `.cache/`, `tmp/`, `*.pyc`, `.env`, `pgdata/`, fichiers Excel sources, dumps.
- **Jamais de secret dans le dépôt** (mots de passe → fichier `.env` non versionné + `.env.example` versionné).

### 2.6 Politique de tests

- Framework : `pytest` + `pytest-django` + `pytest-cov`.
- Chaque module livré inclut ses tests : modèles (contraintes, validations), ETL (chaque règle R1–R10 testée unitairement avec cas limites réels du fichier), vues (permissions par rôle, codes HTTP), API (schéma, auth), import Excel (fichier valide, fichier corrompu, doublons, mise à jour).
- Couverture cible : **≥ 80 %** sur `apps/` et `etl/`. Un module sous 80 % ne peut pas être présenté comme terminé.
- Les tests utilisent une base PostgreSQL de test (jamais SQLite : les contraintes CHECK/ENUM/PostGIS doivent être testées en conditions réelles).

### 2.7 Style et qualité

- Code et commentaires **en français** ; noms de colonnes/variables métier en français snake_case avec unités explicites (`td_m`, `cout_reel_usd`, `latitude_dd`).
- `ruff` (lint + format) exécuté avant chaque commit.
- Jamais de valeur métier inventée : une donnée absente reste `NULL` (règle R10).
- Docstrings sur chaque fonction ETL citant la règle (R1…R10) qu'elle implémente.

---

## 3. SOURCE DE VÉRITÉ ET RÔLE DU SQL

⚠️ **Source de vérité unique = les modèles Django + les migrations Django.**

Le schéma de la base de données est défini par les modèles Python dans `apps/` et matérialisé par les fichiers de migration Django (`makemigrations` / `migrate`). C'est la seule source faisant autorité.

Le dossier `sql/` contient un **livrable documentaire et de déploiement** :
- `sql/schema_complet.sql` : script DDL équivalent au schéma Django, généré ou synchronisé manuellement, destiné à la documentation technique et au cahier des charges. Il peut servir à recréer la base en dehors de Django (environnement DBA, audit, documentation).
- Ce script SQL **ne doit jamais contredire** les modèles Django. En cas de divergence, les modèles Django font foi et le SQL est mis à jour pour refléter la réalité.

Conséquences pratiques :
- Les types ENUM PostgreSQL sont définis via les modèles Django (`choices` + contraintes) et non par des `CREATE TYPE` manuels — sauf si un ENUM natif PostgreSQL est explicitement plus sûr, auquel cas le modèle Django utilise une migration `RunSQL` et documente la raison.
- Les index spéciaux (fonctionnel sur le nom de puits, GiST spatial) sont créés par des migrations Django (`AddIndex` ou `RunSQL`) et documentés dans le script SQL.
- Toute modification du schéma passe d'abord par les modèles Django, puis `makemigrations`, puis mise à jour du SQL documentaire.

---

## 4. ARCHITECTURE ET STACK (rappel du cahier des charges)

| Composant | Choix | Justification |
|---|---|---|
| SGBD | PostgreSQL 16 + extension PostGIS | Intégrité (ENUM, CHECK), préparation SIG, gratuit |
| Backend | Python 3.12 + Django 5 | Admin auto-générée, ORM, sécurité native, gratuit |
| API | Django REST Framework + drf-spectacular | Swagger/OpenAPI auto-généré |
| Frontend | Templates Django + Bootstrap 5 + HTMX | Léger, sans build JS lourd |
| ETL | Python (pandas + openpyxl) | Scripts rejouables, règles R1–R10 |
| Audit | django-simple-history (ou django-auditlog) | Avant/après automatique |
| Exports | openpyxl (xlsx), csv natif, WeasyPrint (PDF) | Gratuits |
| Tests | pytest, pytest-django, pytest-cov | Standard |
| Conteneurisation | Docker + docker-compose | Phase finale uniquement |

### Structure cible du dépôt

```
D:\sigfor\
├── CLAUDE.md                  # ce fichier
├── .env.example               # variables d'environnement modèles
├── .gitignore
├── requirements.txt / requirements-dev.txt
├── manage.py
├── config/                    # settings Django (base/dev/prod), urls, wsgi
├── apps/
│   ├── referentiels/          # Bloc, Operateur, Rig, Contracteur, Formation
│   ├── puits/                 # Puits, Forage, ForageHorizon
│   ├── comptes/               # Utilisateur, rôles, permissions
│   ├── audit/                 # journal d'audit, vues de consultation
│   ├── recherche/             # recherche multicritère, fiches
│   ├── exports/               # Excel / CSV / PDF
│   ├── imports/               # import Excel récurrent (réservé Admin)
│   └── api/                   # DRF + Swagger
├── etl/
│   ├── extraction.py          # lecture des 4 feuilles
│   ├── regles/                # r1_noms.py ... r10_manquants.py
│   ├── transformation.py      # pipeline complet
│   ├── chargement.py          # upsert transactionnel
│   ├── quarantaine.py         # rejets + rapport d'arbitrage
│   └── rapports.py            # rapport de migration, export de contrôle
├── sql/                       # livrable documentaire (voir §3)
│   └── schema_complet.sql     # DDL de référence, synchronisé avec Django
├── tests/                     # miroir de apps/ et etl/
├── docs/                      # guide utilisateur, exploitation, arbitrages
├── docker/                    # Dockerfile, docker-compose.yml, nginx.conf (Phase 8)
├── donnees/                   # fichier Excel source (non versionné)
└── tmp/, .cache/, .venv/      # techniques, non versionnés
```

---

## 5. RÈGLES ETL R1 → R10 (référence d'implémentation obligatoire)

Chaque règle = un module Python testé unitairement. Toute valeur non transformable → **quarantaine** (jamais de rejet silencieux, jamais d'invention).

| Règle | Objet | Implémentation |
|---|---|---|
| **R1** | Noms de puits | Trim, majuscules, espaces internes normalisés, harmonisation des tirets ; clé de rapprochement inter-feuilles = `upper(nom)` sans espaces. Conflits de rapprochement → quarantaine. |
| **R2** | Statuts | Table de correspondance construite à partir des valeurs distinctes **réellement trouvées dans le fichier Excel** lors de l'analyse préalable (§2.2). Correspondances attendues (à vérifier et compléter) : `SEC/Sec/Negatif→SEC`, `gaz/GAZ→GAZ`, `GAZ / HUILE & variantes→GAZ_HUILE`, `GAZ / COND→GAZ_CONDENSAT`, `Huile/HUILE→HUILE`, `En service→EN_SERVICE`, `vide/NA→INCONNU`. Valeur hors table → quarantaine. |
| **R3** | Types | Idem, construite depuis l'Excel. Correspondances attendues : `Expl/Explo/explo/Eploration→EXPLORATION`, `Dével/DEV/Devel→DEVELOPPEMENT`, `Eval/EVAL→EVALUATION`, `PROD→PRODUCTION`, `INJ→INJECTION`. |
| **R4** | Blocs | Regex `CI\s*-?\s*(\d+)` → format canonique `CI-NNN` ; création/rattachement au référentiel BLOC ; graphies non reconnues → quarantaine. |
| **R5** | Coordonnées | Parseur DMS tolérant (apostrophes `' ' ″ ''`, virgules décimales, espaces) → degrés décimaux ; longitude Ouest = négative ; bornes lat [1.0, 8.0], lon [−9.0, −2.0] ; contrôle croisé DMS ↔ X/Y métriques (écart > 500 m → quarantaine, ex. IVCO-18) ; génération `geom_point` PostGIS (SRID 4326). |
| **R6** | Unités / dérivés | TD : pieds = source de vérité, mètres = `ft × 0.3048` recalculés ; profondeur d'eau unifiée en m ; la mention « Onshore » dans une colonne de profondeur alimente `environnement='ONSHORE'` (et profondeur_eau=NULL ou 0) ; valeurs de formules Excel lues comme valeurs ; durée recalculée si dates présentes. |
| **R7** | Dates | Type DATE ; `date_fin ≥ date_debut` ; bornes [1956, aujourd'hui] ; sinon quarantaine. |
| **R8** | Horizons forés | Découpage des cellules `"Maestrichtien: 4000-4500; Campanien: 4500-4650; ..."` → lignes FORAGE_HORIZON (formation, sommet_m, base_m, rang) ; libellés alimentent le référentiel FORMATION ; segments non parsables conservés en clair dans `observations`. |
| **R9** | Doublons / conflits | Détection par clé R1 ; divergence inter-feuilles sur un même attribut (ex. bloc de VITRE-1) → **aucune décision automatique** : ligne au rapport d'arbitrage avec les valeurs concurrentes et leurs feuilles d'origine. |
| **R10** | Données manquantes | NULL conservé, jamais 0 ni valeur par défaut métier ; distinction stricte `NULL` (inconnu) vs `0` (zéro réel) ; toute valeur source non normalisée est conservée en clair (champ `valeur_source` JSON ou observations). |

**Livrables systématiques de chaque exécution ETL** : (a) rapport de migration (compteurs lues / chargées / quarantaine par feuille), (b) rapport d'arbitrage des conflits, (c) export Excel de contrôle au format des feuilles actuelles. **Traçabilité 100 % : chaque ligne source est soit chargée, soit en quarantaine — jamais perdue.**

---

## 6. PLAN DE DÉVELOPPEMENT DÉTAILLÉ

> Notation : `Phase X` → `Sous-phase X.Y` → `Tâche X.Y.Z` → `Sous-tâche X.Y.Z.n`.
> Le protocole §2.3 s'applique après **chaque sous-tâche** ; le protocole §2.4 après chaque tâche/module/phase.

---

### PHASE 0 — Initialisation de l'environnement (disque D + Git + analyse Excel)

**Sous-phase 0.1 — Environnement disque D**
- **Tâche 0.1.1 — Arborescence et variables**
  - 0.1.1.1 Vérifier l'espace libre de D:, créer `D:\sigfor` et l'arborescence (`tmp`, `.cache\pip`, `.cache\pycache`, `donnees`, `sql`, `docs`) ; poser les variables TEMP/TMP/PIP_CACHE_DIR ; prouver par `Get-PSDrive` et `echo $env:TEMP` que rien ne pointe vers C:.
  - 0.1.1.2 Créer le script `scripts/init_session.ps1` qui pose ces variables (à exécuter au début de chaque session) ; documenter dans `docs/environnement.md`.
- **Tâche 0.1.2 — Python et venv**
  - 0.1.2.1 Vérifier la version de Python disponible ; créer `D:\sigfor\.venv` ; activer ; vérifier que `pip cache dir` pointe sur D:.
  - 0.1.2.2 Créer `requirements.txt` et `requirements-dev.txt` ; installer ; figer les versions exactes.

**Sous-phase 0.2 — Dépôt Git**
- **Tâche 0.2.1 — Initialisation du dépôt**
  - 0.2.1.1 `git init` dans `D:\sigfor` ; créer `.gitignore` complet ; premier commit sur `main` (CLAUDE.md, .gitignore, requirements, scripts).
  - 0.2.1.2 Créer la branche `dev` depuis `main` ; basculer sur `dev` ; demander à l'utilisateur s'il dispose d'une URL de dépôt privé distant. Si oui, configurer le remote et pousser. Si non, continuer en local.

**Sous-phase 0.3 — PostgreSQL sur D**
- **Tâche 0.3.1 — Vérification et bases**
  - 0.3.1.1 Vérifier que PostgreSQL est installé et opérationnel avec `PGDATA` sur D: ; vérifier PostGIS disponible.
  - 0.3.1.2 Créer les bases `sigfor_dev` et `sigfor_test`, l'utilisateur applicatif `sigfor_app` ; activer PostGIS ; consigner dans `.env` + `.env.example`.

**Sous-phase 0.4 — Analyse du fichier Excel réel**
- **Tâche 0.4.1 — Inventaire du fichier source**
  - 0.4.1.1 Lire le fichier Excel dans `D:\sigfor\donnees\` avec openpyxl (`data_only=True`). Pour chaque feuille : nombre de lignes utiles, noms et positions des colonnes, ligne d'en-tête, exemples de données (5 premières lignes).
  - 0.4.1.2 Extraire les valeurs distinctes réelles de chaque colonne de référentiel : statuts (toutes graphies), types (toutes graphies), blocs (toutes graphies), opérateurs, contracteurs, rigs, formations. Compter les valeurs manquantes (NULL) par colonne clé. Présenter le rapport d'analyse complet.
  - 0.4.1.3 Construire les tables de correspondance R2 (statuts), R3 (types), R4 (blocs) à partir de ces valeurs réelles. Présenter à l'utilisateur pour validation avant toute utilisation dans le code.

📊 **Fin de Phase 0 : rapport d'analyse Excel + rapport d'environnement + validation utilisateur obligatoire avant Phase 1.**

---

### PHASE 1 — Base de données (modèles Django = source de vérité + script SQL documentaire)

**Sous-phase 1.1 — Projet Django et modèles**
- **Tâche 1.1.1 — Structure du projet**
  - 1.1.1.1 Créer le projet `config` + apps `referentiels`, `puits`, `comptes` ; settings découpés base/dev/prod ; connexion PostgreSQL via `.env`.
- **Tâche 1.1.2 — Modèles référentiels**
  - 1.1.2.1 Modèles `Bloc`, `Operateur`, `Contracteur`, `Rig`, `Formation` avec contraintes (UNIQUE, booléen `actif`, choix contrôlés pour la zone onshore/offshore). Les valeurs `choices` sont basées sur les tables de correspondance validées en Phase 0.4.
  - 1.1.2.2 Générer et appliquer les migrations ; vérifier en base ; enregistrer dans l'admin Django.
- **Tâche 1.1.3 — Modèles métier**
  - 1.1.3.1 Modèle `Puits` complet : coordonnées tête + fond (degrés décimaux), kb_rt_ft, profondeur_eau_m, statut (choices contrôlés), type (choices contrôlés), geom_point (PostGIS), est_supprime, champ `valeur_source` (JSONField), métadonnées de traçabilité. Index unique fonctionnel sur le nom normalisé (migration `RunSQL`). Contraintes CHECK sur les bornes géographiques.
  - 1.1.3.2 Modèle `Forage` (FK puits/operateur/rig/contracteur, dates, profondeurs, budget_afe_usd, cout_reel_usd, duree_jours, fuel_conso_t, objectif, resultat, observations, CHECK dates et montants) et `ForageHorizon` (FK forage/formation, prof_sommet_m, prof_base_m, rang, CHECK base > sommet).
  - 1.1.3.3 Générer et appliquer les migrations ; vérifier la cohérence des contraintes.
- **Tâche 1.1.4 — Tests des modèles**
  - 1.1.4.1 Tests : rejet d'un statut invalide, rejet de `date_fin < date_debut`, rejet d'un doublon de nom de puits (à espaces/casse près), rejet d'une latitude hors bornes, suppression logique, contraintes de ForageHorizon. Exécuter, corriger, rapporter.

**Sous-phase 1.2 — Script SQL documentaire**
- **Tâche 1.2.1 — Génération et vérification**
  - 1.2.1.1 Générer `sql/schema_complet.sql` depuis `python manage.py sqlmigrate` (toutes les apps, toutes les migrations), enrichi des commentaires. Ce script est un **livrable documentaire** fidèle au schéma Django (voir §3).
  - 1.2.1.2 Vérifier que le script SQL est rejouable de zéro sur une base vierge et produit un schéma équivalent à `migrate`.

**Sous-phase 1.3 — Données référentiels initiales**
- **Tâche 1.3.1 — Data migration**
  - 1.3.1.1 Créer une migration de données (`RunPython`) chargeant les valeurs référentiels **extraites du fichier Excel en Phase 0.4** (opérateurs, formations, blocs canoniques).
  - 1.3.1.2 Vérifier le chargement ; tests.

📊 **Fin de Phase 1 : pytest complet, rapport, fusion `dev`→`main` après validation.**

---

### PHASE 2 — ETL de migration (script Python complet)

**Sous-phase 2.1 — Extraction**
- **Tâche 2.1.1 — Lecteurs des 4 feuilles**
  - 2.1.1.1 `etl/extraction.py` : lecteur de `Puits Chrono` (détection de la ligne d'en-tête, lecture jusqu'à la dernière ligne utile, gestion des formules → valeurs via `data_only=True`) ; sortie : DataFrame brut + compteur.
  - 2.1.1.2 Lecteurs de `Puits forés depuis 1956` (en-têtes sur 2 lignes) et `Puits par blocs` (coordonnées fond de puits, propagation du bloc sur les lignes fusionnées).
  - 2.1.1.3 Lecteur de `Doc forage depuis 2011` : découpage par sections annuelles (`a) Année 2011` … `k) Année 2025`), en-têtes répétés, rattachement de l'année à chaque ligne.
  - 2.1.1.4 Tests d'extraction sur le fichier réel : compteurs attendus (≈297 / ≈295 / ≈300 / ≈110), zéro ligne perdue.

**Sous-phase 2.2 — Transformation (règles R1–R10)**
- **Tâche 2.2.1 — Règles de normalisation**
  - 2.2.1.1 R1 (noms) + R9 (rapprochement/conflits) : module + tests (cas VITRE-1, `Buffalo 1-X`, noms à espaces parasites).
  - 2.2.1.2 R2 (statuts) + R3 (types) : utilisation des tables de correspondance validées en Phase 0.4 + tests exhaustifs de toutes les graphies relevées + cas inconnu → quarantaine.
  - 2.2.1.3 R4 (blocs) : normalisation regex + tests sur toutes les graphies réelles.
  - 2.2.1.4 R5 (coordonnées) : parseur DMS tolérant + bornes + contrôle croisé X/Y + tests (cas IVCO-18, apostrophes variées, virgule décimale).
  - 2.2.1.5 R6 (unités) + R7 (dates) : conversions, « Onshore » dans colonne profondeur, bornes temporelles + tests.
  - 2.2.1.6 R8 (horizons forés) : parseur des chaînes `Formation: top-base; ...` + tests sur les exemples réels de la feuille 2011.
  - 2.2.1.7 R10 + quarantaine : structure de quarantaine (ligne source, feuille, motif, valeurs), conservation `valeur_source` ; tests.
- **Tâche 2.2.2 — Pipeline consolidé**
  - 2.2.2.1 `etl/transformation.py` : orchestration pivot (Puits Chrono) + enrichissements + construction des entités cibles (puits, forages, horizons, référentiels) ; idempotence garantie.

**Sous-phase 2.3 — Chargement et rapports**
- **Tâche 2.3.1 — Chargement transactionnel**
  - 2.3.1.1 `etl/chargement.py` : upsert dans PostgreSQL en transaction unique (rollback total en cas d'erreur), création des référentiels manquants, clé d'upsert = nom de puits normalisé.
  - 2.3.1.2 `etl/rapports.py` : rapport de migration (Markdown + Excel), rapport d'arbitrage des conflits, export Excel de contrôle au format des feuilles actuelles.
  - 2.3.1.3 Commande `python manage.py migrer_excel <chemin>` encapsulant tout le pipeline.
- **Tâche 2.3.2 — Migration réelle et recette**
  - 2.3.2.1 Exécution complète sur le fichier réel ; présentation des 3 livrables (rapport, arbitrages, export de contrôle) ; vérification des totaux (puits par bloc / statut / décennie) contre l'Excel.
  - 2.3.2.2 Corrections issues de l'analyse ; ré-exécution de zéro pour prouver la rejouabilité ; **présentation du rapport d'arbitrage à l'utilisateur pour décisions métier** ; intégration des arbitrages dans un fichier `etl/arbitrages.yaml` versionné.

📊 **Fin de Phase 2 : pytest complet (couverture ETL ≥ 85 %), rapport, validation, fusion vers `main`.**

---

### PHASE 3 — Socle applicatif : comptes, rôles, audit

**Sous-phase 3.1 — Authentification et rôles**
- **Tâche 3.1.1 — Modèle utilisateur et rôles**
  - 3.1.1.1 Modèle `Utilisateur` personnalisé (email, nom complet, rôle ADMIN/GESTIONNAIRE/LECTEUR, est_actif) ; groupes et permissions Django mappés sur la matrice du cahier des charges ; option « masquer les données financières aux Lecteurs ».
  - 3.1.1.2 Écrans : connexion, déconnexion, changement de mot de passe ; verrouillage après 5 échecs (django-axes) ; expiration de session 60 min ; tests de permissions (chaque rôle testé sur chaque action interdite → 403).
- **Tâche 3.1.2 — Gestion des comptes (Admin)**
  - 3.1.2.1 Interface Admin : créer/désactiver un compte, réinitialiser un mot de passe, changer un rôle ; jamais de suppression physique ; règle « toujours ≥ 2 admins actifs » ; tests.

**Sous-phase 3.2 — Journal d'audit**
- **Tâche 3.2.1 — Traçabilité**
  - 3.2.1.1 Brancher django-simple-history sur Puits, Forage, ForageHorizon et référentiels ; enregistrer utilisateur + IP ; vérifier valeurs avant/après.
  - 3.2.1.2 Vue Admin de consultation du journal (filtres : utilisateur, table, période, action) + export CSV ; tests.

📊 **Fin de Phase 3 : tests, rapport, validation.**

---

### PHASE 4 — Fonctionnalités métier web

**Sous-phase 4.1 — CRUD et référentiels**
- **Tâche 4.1.1 — Référentiels** : 4.1.1.1 écrans CRUD blocs/opérateurs/rigs/contracteurs/formations (listes déroulantes imposées partout ailleurs) + tests.
- **Tâche 4.1.2 — Puits et forages**
  - 4.1.2.1 CRUD Puits avec toutes les validations serveur (unicité, bornes géo, énumérations) ; suppression logique + restauration (Admin) ; tests.
  - 4.1.2.2 CRUD Forage rattaché à un puits (dates, rig, AFE/coût réel, résultat…) + saisie des horizons forés en ligne ; tests.

**Sous-phase 4.2 — Recherche et consultation**
- **Tâche 4.2.1 — Recherche**
  - 4.2.1.1 Recherche simple par nom (insensible casse/espaces) + recherche multicritère combinée (bloc, période, opérateur, statut, type, plage de profondeur, environnement) ; pagination, tri ; temps < 2 s ; tests.
  - 4.2.1.2 Fiche puits consolidée (identité + forages + horizons + historique d'audit pour les rôles autorisés) ; listes reproduisant les vues Excel actuelles (chronologique, par bloc).

**Sous-phase 4.3 — Exports et rapports**
- **Tâche 4.3.1 — Exports** : 4.3.1.1 export Excel/CSV de toute liste filtrée, colonnes identiques aux feuilles actuelles ; 4.3.1.2 export PDF des fiches puits (WeasyPrint) ; tests.
- **Tâche 4.3.2 — Rapports** : 4.3.2.1 rapport chronologique + statistique (puits par bloc/statut/type/opérateur/décennie) ; 4.3.2.2 rapport financier AFE vs coût réel (réservé Gestionnaire+, masqué Lecteurs si option active) ; tests.

📊 **Fin de Phase 4 : pytest complet, rapport, validation, fusion vers `main`.**

---

### PHASE 5 — Import Excel récurrent depuis l'interface (fonctionnalité clé)

> Le fichier Excel n'est pas figé : l'entreprise continuera de recevoir des mises à jour. Cette fonctionnalité réutilise **le même pipeline ETL** que la Phase 2 (aucune duplication de logique).

**Sous-phase 5.1 — Workflow d'import**
- **Tâche 5.1.1 — Téléversement et contrôle**
  - 5.1.1.1 Écran de téléversement `.xlsx` **réservé au rôle ADMIN (ou permission dédiée `peut_importer` attribuable à un supérieur autorisé)** ; contrôles : extension, taille max, présence des feuilles attendues, colonnes reconnues ; stockage temporaire dans `D:\sigfor\tmp\imports\` ; tests (Lecteur/Gestionnaire → 403 ; fichier corrompu → rejet propre).
  - 5.1.1.2 Exécution du pipeline ETL en **mode simulation (dry-run)** : aucune écriture ; production d'un **rapport de contrôle prévisualisé à l'écran** : N puits nouveaux, N puits mis à jour (avec diff champ par champ avant/après), N lignes inchangées, N lignes en quarantaine avec motifs.
- **Tâche 5.1.2 — Validation et application**
  - 5.1.2.1 Bouton « Confirmer l'import » : application transactionnelle (insert des nouveaux, update des modifiés selon les règles R1–R10, clé = nom normalisé) ; chaque écriture passe par le journal d'audit avec mention du fichier source ; en cas d'erreur : rollback complet + message clair.
  - 5.1.2.2 Historique des imports (qui, quand, fichier, compteurs, lien vers le rapport) ; possibilité de télécharger le rapport et la quarantaine en Excel ; tests bout-en-bout : import initial, ré-import du même fichier (0 changement = idempotence), import d'un fichier modifié (updates détectés), import avec conflits (quarantaine).

📊 **Fin de Phase 5 : tests, rapport, validation.**

---

### PHASE 6 — API REST et documentation Swagger

**Sous-phase 6.1 — API**
- **Tâche 6.1.1 — Endpoints**
  - 6.1.1.1 DRF : endpoints lecture (puits, forages, blocs, opérateurs, recherche filtrée, statistiques) avec authentification par session + token, permissions par rôle ; pagination ; tests.
  - 6.1.1.2 Endpoints écriture (Gestionnaire+) : création/modification puits et forages avec les mêmes validations ; endpoint d'import réservé Admin ; tests.
- **Tâche 6.1.2 — Swagger**
  - 6.1.2.1 drf-spectacular : schéma OpenAPI 3 complet — chaque endpoint documenté **en français** (description, paramètres, exemples de requête/réponse, codes d'erreur, rôles requis) ; UI Swagger sur `/api/docs/` (accès authentifié) ; export `docs/openapi.yaml` versionné.
  - 6.1.2.2 Vérification : schéma valide (validation spectacular), chaque endpoint testé apparaît dans Swagger ; tests de non-régression du schéma.

📊 **Fin de Phase 6 : tests, rapport, validation.**

---

### PHASE 7 — Durcissement, tests globaux, documentation

**Sous-phase 7.1 — Sécurité et qualité globale**
- **Tâche 7.1.1 — Durcissement** : 7.1.1.1 `manage.py check --deploy` sans avertissement, en-têtes de sécurité, CSRF, cookies sécurisés, settings prod ; 7.1.1.2 revue des permissions endpoint par endpoint (matrice rôle × action comme test paramétré).
- **Tâche 7.1.2 — Campagne de tests finale** : 7.1.2.1 pytest complet + couverture ≥ 80 % global ; correction de toute défaillance ; 7.1.2.2 tests de performance basiques (recherche < 2 s, fiche < 1 s).

**Sous-phase 7.2 — Documentation**
- **Tâche 7.2.1 — Livrables documentaires** : 7.2.1.1 `docs/guide_utilisateur.md` (par rôle, avec le workflow d'import Excel) ; 7.2.1.2 `docs/exploitation.md` (installation, variables d'environnement, sauvegarde/restauration, gestion des comptes, mises à jour) ; 7.2.1.3 `README.md` du dépôt.

📊 **Fin de Phase 7 : rapport global, validation. La Phase 8 ne démarre qu'après validation explicite que le projet est « entièrement terminé et validé ».**

---

### PHASE 8 — Conteneurisation et publication Docker Hub

**Sous-phase 8.1 — Préparation Docker (disque D impératif)**
- **Tâche 8.1.1 — Vérification environnement** : 8.1.1.1 vérifier que Docker Desktop stocke ses données sur D: — **sinon STOP et demander la manipulation à l'utilisateur** ; vérifier l'espace libre.
- **Tâche 8.1.2 — Images**
  - 8.1.2.1 `docker/Dockerfile` application (multi-stage, python-slim + gunicorn, utilisateur non-root, collectstatic) ; build et test local.
  - 8.1.2.2 `docker/docker-compose.yml` : services `db` (postgis/postgis:16, volume sur D:), `web`, `nginx` ; `.env` de déploiement ; volumes nommés mappés sur D:.
  - 8.1.2.3 Test bout-en-bout : montée de la pile de zéro, migrations, superutilisateur, tests dans le conteneur, import Excel.
- **Tâche 8.1.3 — Publication**
  - 8.1.3.1 Préparer les images Docker et les tagger (`sigfor-web:1.0.0`, `latest`). Demander à l'utilisateur ses identifiants/namespace Docker Hub — **ne jamais les stocker dans le dépôt**. La publication effective ne se fait qu'après fourniture des identifiants.
  - 8.1.3.2 `docs/deploiement.md` : procédure complète de déploiement sur un VPS Linux (docker compose, Let's Encrypt, sauvegardes cron, restauration) ; livraison finale et fusion `dev` → `main` taguée `v1.0.0`.

📊 **Fin de Phase 8 : rapport final de projet, clôture.**

---

## 7. RÈGLES DE CONDUITE PERMANENTES (rappel synthétique)

1. **Jamais d'écriture sur C:** — tout sur D:, variables TEMP posées à chaque session (§0).
2. **Analyser le fichier Excel réel avant de coder** — toute modélisation part des données réelles, pas d'hypothèses (§2.2).
3. **Source de vérité = modèles Django + migrations** — le SQL est un livrable documentaire synchronisé, jamais l'inverse (§3).
4. **Jamais deux sous-tâches d'affilée sans validation** (§2.3).
5. **Jamais de phase suivante sans validation de la précédente** (§2.4).
6. **Tests verts obligatoires** avant tout rapport de fin de tâche/module/phase.
7. **Branche `dev` active** ; `main` ne reçoit que du code validé en fin de phase.
8. **Jamais de donnée métier inventée** ; référentiels extraits de l'Excel réel ; quarantaine + arbitrage utilisateur pour tout cas ambigu.
9. **Jamais de secret versionné** (`.env` ignoré, `.env.example` fourni).
10. **Tout en français** : code, commentaires, interface, documentation, Swagger, rapports.
11. **Réutilisation du pipeline ETL** : la migration initiale (Phase 2) et l'import récurrent (Phase 5) partagent strictement le même code.
12. **Jamais créer de compte externe** (GitHub, Docker Hub, etc.) ni publier sans les identifiants fournis par l'utilisateur.
13. En cas de doute, d'ambiguïté ou de décision métier : **poser la question à l'utilisateur, ne jamais trancher seul.**

---

## 8. UTILISATION DU MODÈLE IA DANS CLAUDE CODE

Afin d'optimiser la qualité du développement, utiliser les modèles Claude selon la répartition suivante.

1. **Phase d'analyse et de conception**

**Utiliser Claude Fable 5 pour**:
- l'analyse du cahier des charges ;
- l'analyse du fichier Excel ;
- la conception de la base de données relationnelle ;
- la définition du schéma PostgreSQL ;
- la génération des modèles de données ;
- la définition des règles ETL ;
- la génération du script SQL de création de la base de données ;
- la génération du script Python de migration des données à partir du fichier Excel et du cahier des charges ;
- la conception générale de l'architecture du projet.

**Lors de cette phase, générer** :
- l'arborescence standard du projet ;
- les modèles conformes à la structure PostgreSQL retenue ;
- les scripts de migration des données.

2. **Phase de développement et de débogage**

**Utiliser Claude Sonnet 4 pour** :
- le développement des fonctionnalités ;
- l'implémentation des vues ;
- l'implémentation de l'interface utilisateur ;
- les formulaires ;
- les contrôleurs ;
- les opérations CRUD ;
- les imports Excel ;
- les exports ;
- les tests ;
- le débogage ;
- la correction des erreurs ;
- l'optimisation du code.
- Organisation du travail

**Pour chaque phase du projet** :

- Réaliser l'analyse et la conception avec Claude Fable 5.
- Réaliser l'implémentation avec Claude Sonnet 4.
- Effectuer les tests.
- Corriger les anomalies détectées.
- Présenter un rapport.
- Attendre validation avant de poursuivre.

Si l'environnement Claude Code ne permet pas de basculer automatiquement entre plusieurs modèles, considérer cette répartition comme une procédure de travail et demander explicitement l'utilisation du modèle approprié avant chaque phase concernée.