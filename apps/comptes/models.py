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
from django.utils import timezone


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

    def necessite_2fa(self):
        """Retourne True si le rôle impose la 2FA (Admin et Gestionnaire)."""
        return self.role in (RoleUtilisateur.ADMIN, RoleUtilisateur.GESTIONNAIRE)

    def peut_voir_donnees_financieres(self):
        """Option du cahier des charges : si ``MASQUER_FINANCES_LECTEURS``
        est actif, les Lecteurs ne voient ni AFE, ni coûts réels, ni
        rapports financiers ; Gestionnaires et Admins voient toujours."""
        if self.role != RoleUtilisateur.LECTEUR:
            return True
        return not getattr(settings, "MASQUER_FINANCES_LECTEURS", True)


class DisposifTOTP(models.Model):
    """Dispositif TOTP (Time-based One-Time Password) lié à un utilisateur.

    Un seul dispositif par utilisateur (relation OneToOne). Le secret est
    généré au moment de la demande de configuration et n'est activé que
    lorsque l'utilisateur a confirmé un code OTP valide.
    """

    utilisateur = models.OneToOneField(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="dispositif_totp",
        verbose_name="utilisateur",
    )
    secret = models.CharField(
        "secret TOTP",
        max_length=64,
        help_text="Clé base32 partagée avec l'application authenticator.",
    )
    est_active = models.BooleanField(
        "2FA active",
        default=False,
        help_text="True uniquement après confirmation du premier code OTP valide.",
    )
    date_activation = models.DateTimeField(
        "date d'activation",
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "dispositif TOTP"
        verbose_name_plural = "dispositifs TOTP"

    def __str__(self):
        etat = "active" if self.est_active else "non activée"
        return f"TOTP {etat} — {self.utilisateur}"

    def verifier_code(self, code):
        """Vérifie un code OTP fourni par l'utilisateur (fenêtre ±1 intervalle)."""
        import pyotp
        totp = pyotp.TOTP(self.secret)
        return totp.verify(code, valid_window=1)

    def activer(self):
        """Active le dispositif et enregistre la date d'activation."""
        self.est_active = True
        self.date_activation = timezone.now()
        self.save(update_fields=["est_active", "date_activation"])
