# Plan du site SIGFOR

Référence technique de toutes les pages de l'application : URL et moyen d'y
accéder en navigation (bouton/menu, ou URL directe uniquement). Pour le
fonctionnement des fonctionnalités elles-mêmes, voir `docs/guide_utilisateur.md`.

---

## Authentification

| Page | URL | Accès navigation |
|---|---|---|
| Connexion | `/comptes/connexion/` | Page d'entrée, avant identification |
| Déconnexion | `/comptes/deconnexion/` | Bouton "Déconnexion" (navbar, zone utilisateur) |
| Changer mot de passe | `/comptes/changer-mot-de-passe/` | Menu "Mon compte" (navbar) → "Changer mon mot de passe" |
| Confirmation changement | `/comptes/changement-reussi/` | Redirection automatique après le formulaire précédent |
| Configurer la 2FA | `/comptes/2fa/setup/` | Menu "Mon compte" → "Configurer la 2FA" (si 2FA non active) |
| Vérifier la 2FA | `/comptes/2fa/verifier/` | Étape automatique du flux de connexion si la 2FA est activée |
| Désactiver la 2FA | `/comptes/2fa/desactiver/` | Menu "Mon compte" → "Désactiver la 2FA" (si 2FA active) |

---

## Navbar principale (visible une fois connecté)

| Page | URL | Bouton |
|---|---|---|
| Tableau de bord | `/` | Logo "SIGFOR" en haut à gauche |
| Puits (liste) | `/puits/` | "Puits" |
| Mes favoris | `/puits/favoris/` | Icône ★ à côté de "Puits" |
| Forages (liste) | `/puits/forages/` | "Forages" |
| Carte | `/puits/carte/` | "Carte" |
| Recherche GPS par rayon | `/puits/recherche-gps/` | "Recherche GPS" |
| Recherche globale | `/puits/recherche/` | Champ de recherche + loupe, en haut à droite |

### Dropdown "Référentiels"

| Page | URL |
|---|---|
| Blocs | `/referentiels/blocs/` |
| Opérateurs | `/referentiels/operateurs/` |
| Contracteurs | `/referentiels/contracteurs/` |
| Rigs | `/referentiels/rigs/` |
| Formations | `/referentiels/formations/` |

### Dropdown "Rapports"

| Page | URL |
|---|---|
| Statistiques | `/puits/rapports/statistiques/` |
| Par opérateur | `/puits/rapports/operateur/` |
| Par rig | `/puits/rapports/rig/` |
| Timeline par rig | `/puits/rapports/timeline/` |
| Financier | `/puits/rapports/financier/` (visible seulement avec la permission `change_puits`) |
| Vue chronologique | `/puits/chronologique/` |
| Vue par bloc | `/puits/par-bloc/` |

### Réservé aux comptes rôle ADMIN

| Page | URL |
|---|---|
| Import Excel | `/imports/` |
| Audit (journal) | `/audit/journal/` |
| Gestion des comptes | `/comptes/admin/utilisateurs/` |

### Menu "Mon compte" (zone utilisateur, tous rôles)

| Page | URL |
|---|---|
| Changer mon mot de passe | `/comptes/changer-mot-de-passe/` |
| Configurer la 2FA *(si non active)* | `/comptes/2fa/setup/` |
| Désactiver la 2FA *(si active)* | `/comptes/2fa/desactiver/` |

---

## Gestion des comptes (Admin)

| Page | URL | Depuis où |
|---|---|---|
| Liste des utilisateurs | `/comptes/admin/utilisateurs/` | Navbar → "Gestion des comptes" |
| Créer un utilisateur | `/comptes/admin/utilisateurs/creer/` | Bouton "+ Créer un compte" sur la liste |
| Modifier un utilisateur | `/comptes/admin/utilisateurs/<id>/modifier/` | Bouton "Modifier" sur chaque ligne |
| Réinitialiser mot de passe | `/comptes/admin/utilisateurs/<id>/reinitialiser-mdp/` | Bouton sur chaque ligne |
| Activer/désactiver un compte | `/comptes/admin/utilisateurs/<id>/activation/` (action POST, pas une page) | Bouton bascule sur chaque ligne |
| Journal de connexions | `/comptes/admin/journal/` | Bouton "Journal de connexions" sur la liste |

---

## Puits & Forages

| Page | URL | Depuis où |
|---|---|---|
| Détail d'un puits | `/puits/<id>/` | Clic sur une ligne de la liste des puits |
| Créer un puits | `/puits/creer/` | Bouton "+" sur la liste (modale HTMX) |
| Modifier un puits | `/puits/<id>/modifier/` | Bouton sur la fiche détail |
| Export PDF d'un puits | `/puits/<id>/pdf/` | Bouton "↓ PDF" sur la fiche détail |
| Comparer des puits | `/puits/comparer/` | Bouton "Comparer" sur la fiche détail |
| Détail d'un forage | `/puits/<puits_id>/forages/<id>/` | Clic depuis la liste des forages ou la fiche puits |
| Créer un forage | `/puits/<puits_id>/forages/creer/` | Bouton sur la fiche du puits parent |
| Modifier un forage | `/puits/<puits_id>/forages/<id>/modifier/` | Bouton sur le détail du forage |
| Supprimer un forage | `/puits/<puits_id>/forages/<id>/supprimer/` | Bouton sur le détail du forage |
| Export Excel/CSV/PDF (puits) | `/puits/export/excel/`, `/export/csv/` | Boutons en haut de la liste des puits |
| Export Excel/CSV/PDF (forages) | `/puits/forages/export/excel|csv|pdf/` | Boutons en haut de la liste des forages |

---

## Référentiels (Blocs, Opérateurs, Contracteurs, Rigs, Formations)

| Action | URL type | Depuis où |
|---|---|---|
| Liste | `/referentiels/<type>/` | Dropdown "Référentiels" (navbar) |
| Créer une entrée | `/referentiels/<type>/creer/` | Bouton "+" sur chaque page de liste |
| Modifier une entrée | `/referentiels/<type>/<id>/modifier/` | Bouton sur chaque ligne |
| Activer/désactiver | `/referentiels/<type>/<id>/basculer/` (action POST) | Bouton bascule sur chaque ligne |

`<type>` ∈ `blocs`, `operateurs`, `contracteurs`, `rigs`, `formations`.

---

## Import Excel (Admin uniquement — flux séquentiel)

| Étape | URL | Depuis où |
|---|---|---|
| Accueil imports | `/imports/` | Navbar → "Import Excel" |
| Téléverser un fichier | `/imports/televerser/` (POST) | Formulaire sur la page d'accueil |
| Prévisualiser | `/imports/<id>/previsualiser/` | Redirection automatique après téléversement |
| Confirmer | `/imports/<id>/confirmer/` (POST) | Bouton sur la prévisualisation |
| Résultat | `/imports/<id>/resultat/` | Redirection auto après confirmation, ou bouton "Détail" depuis l'historique |
| Quarantaine | `/imports/<id>/quarantaine/` | Bouton depuis le résultat |
| Télécharger rapport / quarantaine | `/imports/<id>/telecharger/rapport|quarantaine/` | Boutons depuis le résultat |
| Annuler | `/imports/<id>/annuler/` | Bouton depuis le résultat |
| Rollback | `/imports/<id>/rollback/` | Bouton depuis le résultat |

---

## Audit

| Page | URL | Depuis où |
|---|---|---|
| Journal d'audit | `/audit/journal/` | Navbar → "Audit" (Admin uniquement) |

---

## API (intégrations, pas de navigation utilisateur)

| Page | URL |
|---|---|
| Documentation Swagger | `/api/docs/` |
| Schéma OpenAPI | `/api/schema/` |
| Endpoints REST | `/api/puits/`, `/api/forages/`, `/api/blocs/`, `/api/operateurs/`, `/api/contracteurs/`, `/api/rigs/`, `/api/formations/` |
| Statistiques agrégées | `/api/statistiques/` (alias `/api/stats/`) |
| Recherche | `/api/recherche/` |
| Token DRF | `/api/token/` |
| JWT | `/api/jwt/`, `/api/jwt/refresh/`, `/api/jwt/verify/` |

---

## Django admin

| Page | URL | Accès |
|---|---|---|
| Admin Django | `/admin/` | URL directe uniquement — réservé aux superusers techniques, pas destiné aux utilisateurs métier |

---

## PWA

| Fichier | URL |
|---|---|
| Manifest | `/static/manifest.json` |
| Service worker | `/sw.js` |
| Icône | `/static/icons/sigfor-icon.svg` |

Installable depuis Chrome/Edge (icône d'installation dans la barre d'adresse) — voir §1 du guide utilisateur.
