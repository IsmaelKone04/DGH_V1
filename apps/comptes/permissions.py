# -*- coding: utf-8 -*-
"""Matrice rôles × permissions de SIGFOR (sous-tâche 3.1.1.1).

Source unique de la politique d'accès (cahier des charges) :

- **LECTEUR** : consultation seule (puits, forages, horizons,
  référentiels) ; les données financières lui sont masquées si l'option
  ``MASQUER_FINANCES_LECTEURS`` est active ;
- **GESTIONNAIRE** : lecture + création/modification du métier (puits,
  forages, horizons) et des référentiels — jamais de suppression ;
- **ADMIN** : tout le périmètre Gestionnaire + suppressions (logiques),
  gestion des comptes (jamais de suppression physique d'utilisateur :
  ``delete_utilisateur`` n'est accordé à personne) + import Excel
  récurrent (permission dédiée ``peut_importer``, attribuable
  individuellement à un supérieur autorisé — Phase 5).

Les groupes Django (« Lecteurs », « Gestionnaires », « Administrateurs »)
sont synchronisés sur cette matrice à chaque ``migrate`` (post_migrate,
voir ``apps.py``) : la matrice du code fait foi, jamais l'état de la base.
"""

from django.contrib.auth.models import Group, Permission

# Rôles (les valeurs vivent dans models.RoleUtilisateur ; chaînes
# utilisées ici pour éviter l'import circulaire models <-> permissions).
ROLE_ADMIN = "ADMIN"
ROLE_GESTIONNAIRE = "GESTIONNAIRE"
ROLE_LECTEUR = "LECTEUR"

NOMS_GROUPES = {
    ROLE_ADMIN: "Administrateurs",
    ROLE_GESTIONNAIRE: "Gestionnaires",
    ROLE_LECTEUR: "Lecteurs",
}

_REFERENTIELS = ("bloc", "operateur", "contracteur", "rig", "formation")
_METIER = ("puits", "forage", "foragehorizon")

_LECTURE = frozenset(
    {f"referentiels.view_{modele}" for modele in _REFERENTIELS}
    | {f"puits.view_{modele}" for modele in _METIER}
)

_GESTION = _LECTURE | frozenset(
    {
        f"referentiels.{action}_{modele}"
        for modele in _REFERENTIELS
        for action in ("add", "change")
    }
    | {f"puits.{action}_{modele}" for modele in _METIER for action in ("add", "change")}
)

_ADMINISTRATION = _GESTION | frozenset(
    {f"referentiels.delete_{modele}" for modele in _REFERENTIELS}
    | {f"puits.delete_{modele}" for modele in _METIER}
    # Gestion des comptes : jamais de delete_utilisateur (suppression
    # physique interdite — désactivation uniquement, règle 3.1.2.1).
    | {
        "comptes.view_utilisateur",
        "comptes.add_utilisateur",
        "comptes.change_utilisateur",
    }
    # Import Excel récurrent (Phase 5) — permission dédiée.
    | {"comptes.peut_importer"}
)

MATRICE_PERMISSIONS = {
    ROLE_LECTEUR: _LECTURE,
    ROLE_GESTIONNAIRE: _GESTION,
    ROLE_ADMIN: _ADMINISTRATION,
}


def _permissions_depuis_codes(codes):
    """Résout les codes « app_label.codename » en objets Permission ;
    lève si un code de la matrice n'existe pas (matrice et modèles ne
    doivent jamais diverger silencieusement)."""
    permissions = []
    for code in sorted(codes):
        app_label, codename = code.split(".")
        try:
            permissions.append(
                Permission.objects.get(
                    content_type__app_label=app_label, codename=codename
                )
            )
        except Permission.DoesNotExist as erreur:
            raise LookupError(
                f"Permission inconnue dans la matrice : « {code} » — "
                "modèle supprimé ou codename erroné ?"
            ) from erreur
    return permissions


def synchroniser_groupes():
    """Crée/aligne les 3 groupes exactement sur la matrice (les
    permissions excédentaires en base sont retirées). Appelé à chaque
    ``migrate`` ; rejouable à volonté."""
    for role, nom_groupe in NOMS_GROUPES.items():
        groupe, _ = Group.objects.get_or_create(name=nom_groupe)
        groupe.permissions.set(_permissions_depuis_codes(MATRICE_PERMISSIONS[role]))
