# -*- coding: utf-8 -*-
"""
Modèles des référentiels SIGFOR : Bloc, Operateur, Contracteur, Rig, Formation.

Principes (CLAUDE.md §1.1.2.1 et règles R2-R4, R10) :
- chaque référentiel porte un nom/code UNIQUE et un booléen `actif`
  (désactivation logique, jamais de suppression physique) ;
- les valeurs initiales seront chargées depuis le fichier Excel réel
  (Phase 1.3), jamais inventées ;
- une donnée inconnue reste NULL (R10) — d'où les champs optionnels.
"""

from django.core.validators import RegexValidator
from django.db import models
from simple_history.models import HistoricalRecords


class ZoneBloc(models.TextChoices):
    """Zone géographique d'un bloc pétrolier (choix contrôlés)."""

    ONSHORE = "ONSHORE", "Onshore"
    OFFSHORE = "OFFSHORE", "Offshore"


class ReferentielBase(models.Model):
    """Socle commun des référentiels : activation logique et traçabilité."""

    actif = models.BooleanField(
        "actif",
        default=True,
        help_text="Décocher pour retirer la valeur des listes sans la supprimer.",
    )
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        abstract = True


class Bloc(ReferentielBase):
    """Bloc pétrolier au format canonique CI-NNN (règle R4).

    Le code conserve les zéros de tête tels quels (CI-01 ≠ CI-1),
    conformément à la table R4 validée en Phase 0.4.
    """

    code = models.CharField(
        "code",
        max_length=10,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^CI-\d{1,3}$",
                message="Le code doit être au format canonique CI-NNN (ex. CI-01, CI-520).",
            )
        ],
        help_text="Format canonique CI-NNN issu de la règle R4.",
    )
    zone = models.CharField(
        "zone",
        max_length=10,
        choices=ZoneBloc.choices,
        null=True,
        blank=True,
        help_text="Onshore ou offshore ; NULL si inconnu (règle R10).",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "bloc"
        verbose_name_plural = "blocs"
        ordering = ["code"]

    def __str__(self):
        return self.code


class Operateur(ReferentielBase):
    """Compagnie opératrice d'un puits ou d'un forage."""

    nom = models.CharField(
        "nom",
        max_length=120,
        unique=True,
        help_text="Nom normalisé (graphies sources harmonisées par l'ETL).",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "opérateur"
        verbose_name_plural = "opérateurs"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Contracteur(ReferentielBase):
    """Société de forage contractée (contracteur)."""

    nom = models.CharField(
        "nom",
        max_length=120,
        unique=True,
        help_text="Nom normalisé (graphies sources harmonisées par l'ETL).",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "contracteur"
        verbose_name_plural = "contracteurs"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Rig(ReferentielBase):
    """Appareil de forage (rig)."""

    nom = models.CharField(
        "nom",
        max_length=120,
        unique=True,
        help_text="Nom normalisé (graphies sources harmonisées par l'ETL).",
    )
    type_rig = models.CharField(
        "type de rig",
        max_length=60,
        null=True,
        blank=True,
        help_text="Type tel que mentionné dans la colonne « TYPE ET NOM DU RIG » ; NULL si inconnu.",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "rig"
        verbose_name_plural = "rigs"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Formation(ReferentielBase):
    """Formation géologique (alimentée par les horizons forés, règle R8)."""

    nom = models.CharField(
        "nom",
        max_length=120,
        unique=True,
        help_text="Libellé normalisé (ex. Maestrichtien, Campanien, Albien).",
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = "formation"
        verbose_name_plural = "formations"
        ordering = ["nom"]

    def __str__(self):
        return self.nom
