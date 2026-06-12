# -*- coding: utf-8 -*-
"""Modèle utilisateur SIGFOR (sous-tâche 3.1.1.1).

Créé minimal dès la Phase 1 (Django impose ``AUTH_USER_MODEL`` avant les
migrations ``auth``), enrichi ici : email unique obligatoire, rôle
ADMIN / GESTIONNAIRE / LECTEUR (choices contrôlés + CHECK en base),
affectation automatique au groupe Django du rôle (matrice versionnée
dans ``permissions.py``), option « masquer les données financières aux
Lecteurs » (réglage ``MASQUER_FINANCES_LECTEURS``).

Décisions de conception :
- la connexion reste par ``username`` (``USERNAME_FIELD`` inchangé) —
  l'authentification par email sera offerte à l'écran de connexion
  (3.1.1.2) sans casser le modèle ; l'email est unique et obligatoire ;
- « nom complet » = ``first_name`` + ``last_name`` hérités, exposés par
  la propriété ``nom_complet`` ; « est_actif » = ``is_active`` hérité
  (propriété ``est_actif``) — pas de doublon de colonne (R10 : une seule
  source par information).
"""

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group
from django.db import models
from django.db.models import Q


class RoleUtilisateur(models.TextChoices):
    """Rôles applicatifs (matrice rôle × permissions du cahier des charges)."""

    ADMIN = "ADMIN", "Administrateur"
    GESTIONNAIRE = "GESTIONNAIRE", "Gestionnaire"
    LECTEUR = "LECTEUR", "Lecteur"


class Utilisateur(AbstractUser):
    """Utilisateur de l'application — rôle unique, groupe synchronisé."""

    email = models.EmailField(
        "adresse électronique",
        unique=True,
        help_text="Obligatoire et unique : sert à la connexion par email "
        "et aux notifications.",
    )
    role = models.CharField(
        "rôle",
        max_length=15,
        choices=RoleUtilisateur.choices,
        default=RoleUtilisateur.LECTEUR,
        help_text="Rôle applicatif unique ; le groupe de permissions "
        "Django correspondant est affecté automatiquement.",
    )

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        constraints = [
            # Intégrité type ENUM, comme pour les modèles métier.
            models.CheckConstraint(
                condition=Q(role__in=RoleUtilisateur.values),
                name="ck_utilisateur_role_canonique",
            ),
        ]
        permissions = [
            # Import Excel récurrent (Phase 5) : réservé au rôle ADMIN via
            # la matrice, attribuable individuellement à un supérieur
            # autorisé (cahier des charges 5.1.1.1).
            ("peut_importer", "Peut importer le classeur Excel récurrent"),
        ]

    def __str__(self):
        return self.nom_complet or self.username

    @property
    def nom_complet(self):
        """Nom complet (prénom + nom hérités d'AbstractUser)."""
        return self.get_full_name()

    @property
    def est_actif(self):
        """Alias français de ``is_active`` (compte désactivable, jamais
        supprimé physiquement — règle 3.1.2.1)."""
        return self.is_active

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._affecter_groupe_du_role()

    def _affecter_groupe_du_role(self):
        """Synchronise l'appartenance aux groupes de rôle : retire les
        groupes des autres rôles, ajoute celui du rôle courant (les
        groupes hors matrice ne sont jamais touchés)."""
        from apps.comptes.permissions import NOMS_GROUPES

        groupes_roles = Group.objects.filter(name__in=NOMS_GROUPES.values())
        nom_attendu = NOMS_GROUPES[self.role]
        self.groups.remove(*groupes_roles.exclude(name=nom_attendu))
        groupe = groupes_roles.filter(name=nom_attendu).first()
        if groupe is not None:
            self.groups.add(groupe)

    def peut_voir_donnees_financieres(self):
        """Option du cahier des charges : si ``MASQUER_FINANCES_LECTEURS``
        est actif, les Lecteurs ne voient ni AFE, ni coûts réels, ni
        rapports financiers ; Gestionnaires et Admins voient toujours."""
        if self.role != RoleUtilisateur.LECTEUR:
            return True
        return not getattr(settings, "MASQUER_FINANCES_LECTEURS", True)
