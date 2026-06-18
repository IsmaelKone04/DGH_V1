# Guide utilisateur SIGFOR
## Système d'Information de Gestion des Forages Pétroliers

---

## 1. Accès à l'application

Ouvrez votre navigateur et accédez à l'URL fournie par votre administrateur (ex. `https://sigfor.ci`).

**Connexion :**
- Saisissez votre adresse e-mail et votre mot de passe.
- Après 5 tentatives infructueuses, le compte est verrouillé pendant 1 heure.
- La session expire automatiquement après 60 minutes d'inactivité.

---

## 2. Rôles et droits

| Action | Lecteur | Gestionnaire | Admin |
|--------|---------|--------------|-------|
| Consulter puits et forages | ✓ | ✓ | ✓ |
| Recherche multicritère | ✓ | ✓ | ✓ |
| Exporter Excel / CSV / PDF | ✓ | ✓ | ✓ |
| Voir données financières (AFE, coût réel) | — | ✓ | ✓ |
| Créer / modifier un puits | — | ✓ | ✓ |
| Créer / modifier un forage | — | ✓ | ✓ |
| Supprimer (logique) un puits | — | ✓ | ✓ |
| Restaurer un puits supprimé | — | — | ✓ |
| Gérer les référentiels (blocs, opérateurs…) | — | ✓ | ✓ |
| Importer un fichier Excel | — | — | ✓ |
| Gérer les comptes utilisateurs | — | — | ✓ |
| Consulter le journal d'audit | — | — | ✓ |

---

## 3. Navigation générale

Le menu principal donne accès à :

- **Puits** — liste, recherche, création, fiche détaillée
- **Forages** — liste par puits, saisie des forages et horizons
- **Référentiels** — blocs, opérateurs, rigs, contracteurs, formations
- **Exports** — Excel, CSV, PDF
- **Rapports** — statistiques, rapport financier (Gestionnaire+)
- **Import Excel** — mise à jour depuis un fichier (Admin uniquement)
- **Journal d'audit** — historique des modifications (Admin uniquement)
- **Gestion des comptes** — (Admin uniquement)
- **API / Swagger** — documentation technique sur `/api/docs/`

---

## 4. Recherche multicritère

Depuis le menu **Puits > Recherche** :

1. Saisissez un nom ou une partie du nom (insensible à la casse et aux espaces).
2. Combinez les filtres : bloc, opérateur, statut, type, environnement, profondeur (TD), période (année de fin).
3. Cliquez **Rechercher**.
4. Triez les résultats par colonne (nom, bloc, statut, TD…).
5. Exportez la liste filtrée en Excel, CSV ou PDF.

---

## 5. Fiche puits

Cliquez sur un nom de puits dans la liste. La fiche affiche :

- **Identité** : nom, bloc, opérateur, coordonnées, statut, type, environnement, profondeurs.
- **Forages** : liste de tous les forages avec dates, rig, contracteur, résultat, et (Gestionnaire+) budget AFE / coût réel.
- **Horizons forés** : formation, sommet et base en mètres.
- **Historique d'audit** : qui a modifié quoi et quand (Admin uniquement).

---

## 6. Saisie d'un nouveau puits (Gestionnaire+)

1. Menu **Puits > Nouveau puits**.
2. Remplissez les champs obligatoires : nom unique, bloc, statut, type, environnement.
3. Renseignez les coordonnées (degrés décimaux) et les profondeurs si disponibles.
4. Cliquez **Enregistrer**. Le nom est normalisé automatiquement (majuscules, tirets).

---

## 7. Saisie d'un forage (Gestionnaire+)

1. Depuis la fiche puits, cliquez **Ajouter un forage**.
2. Renseignez les dates de début et de fin, le rig, le contracteur, l'opérateur.
3. Ajoutez les horizons forés (formation, sommet_m, base_m) en cliquant **+ Horizon**.
4. Cliquez **Enregistrer**.

---

## 8. Import Excel récurrent (Admin uniquement)

Le fichier Excel source peut être mis à jour périodiquement. Pour intégrer les nouvelles données :

### Étapes

1. Menu **Import Excel**.
2. Cliquez **Téléverser un fichier** et sélectionnez le fichier `.xlsx` mis à jour.
3. Le système lance une **simulation (dry-run)** et affiche un rapport prévisualisé :
   - N puits nouveaux à créer
   - N puits à mettre à jour (diff champ par champ)
   - N puits inchangés
   - N lignes en quarantaine (anomalies détectées)
4. Vérifiez le rapport. Si des lignes sont en quarantaine, consultez les motifs.
5. Cliquez **Confirmer l'import** pour appliquer les modifications en base.
   - En cas d'erreur, toute la transaction est annulée (rollback).
6. Le rapport d'import et le fichier de quarantaine sont téléchargeables en Excel.

### Règles appliquées automatiquement

| Règle | Description |
|-------|-------------|
| R1 | Normalisation des noms de puits (casse, espaces, tirets) |
| R2 | Harmonisation des statuts (ex. `gaz` → `GAZ`) |
| R3 | Harmonisation des types (ex. `Expl` → `EXPLORATION`) |
| R4 | Format canonique des blocs (ex. `CI -520` → `CI-520`) |
| R5 | Conversion des coordonnées DMS → degrés décimaux |
| R6 | Conversion des unités (pieds → mètres, « Onshore » détecté) |
| R7 | Validation des dates (bornes, cohérence début/fin) |
| R8 | Découpage des horizons forés (Formation: top-base) |
| R9 | Détection des conflits inter-feuilles → quarantaine |
| R10 | Valeurs manquantes conservées NULL (jamais inventées) |

### Idempotence

Un import du même fichier non modifié produit **0 changement** — aucun risque de doublon.

---

## 9. Exports

Depuis toute liste filtrée :

- **Bouton Excel** : fichier `.xlsx` avec les mêmes colonnes que la feuille Excel d'origine.
- **Bouton CSV** : fichier texte séparé par virgules, encodage UTF-8.
- **Bouton PDF** : fiche ou liste mise en page, via le bouton **Exporter PDF**.

Les données financières sont masquées dans les exports des Lecteurs si l'option est activée.

---

## 10. Journal d'audit (Admin)

Menu **Journal d'audit** :

- Chaque création, modification ou suppression est enregistrée avec : utilisateur, date/heure, adresse IP, valeurs avant et après.
- Filtres : utilisateur, table, période, type d'action.
- Export CSV du journal.

---

## 11. Gestion des comptes (Admin)

Menu **Comptes > Gestion des utilisateurs** :

- **Créer un compte** : renseigner nom, prénom, e-mail, rôle. Un e-mail avec le mot de passe temporaire est envoyé.
- **Désactiver un compte** : le compte est marqué inactif, l'utilisateur ne peut plus se connecter. Jamais de suppression physique.
- **Changer le rôle** : modifier le rôle d'un utilisateur existant.
- **Réinitialiser le mot de passe** : génère un nouveau mot de passe temporaire.

> L'application impose qu'il y ait toujours au moins 2 administrateurs actifs.

---

## 12. API REST (usage technique)

Documentation interactive : `/api/docs/` (accès authentifié).

Obtenir un token API :
```
POST /api/token/
Content-Type: application/json
{"username": "votre@email.ci", "password": "votre_mot_de_passe"}
```

Utiliser le token dans les requêtes suivantes :
```
Authorization: Token <votre_token>
```
