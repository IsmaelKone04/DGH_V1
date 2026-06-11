# -*- coding: utf-8 -*-
"""
Modèle Puits — entité centrale de SIGFOR (sous-tâche 1.1.3.1).

Sources de conception :
- tables de correspondance R2 (statuts) et R3 (types) validées le 2026-06-11
  (docs/tables_correspondance_R2_R3_R4.md) — les choices reprennent
  exactement les valeurs canoniques, aucune valeur inventée ;
- règle R5 : bornes géographiques lat [1.0, 8.0], lon [-9.0, -2.0]
  (degrés décimaux, longitude Ouest négative) — contraintes CHECK ;
- règle R6 : TD en pieds = source de vérité, mètres recalculés ;
- règle R7 : dates bornées à partir de 1956 ;
- règle R10 : toute donnée inconnue reste NULL ; la graphie source brute
  est conservée dans `valeur_source` (JSON).

La colonne PostGIS `geom_point` et l'index GiST seront créés en 1.1.3.3 par
une migration RunSQL (colonne générée par PostgreSQL depuis lat/lon — voir
la justification documentée dans la migration).
"""

from django.db import models
from django.db.models import Q, Value
from django.db.models.functions import Replace, Upper


class StatutPuits(models.TextChoices):
    """Statuts canoniques — table R2 validée (Phase 0.4.1.3)."""

    SEC = "SEC", "Sec"
    GAZ = "GAZ", "Gaz"
    HUILE = "HUILE", "Huile"
    GAZ_HUILE = "GAZ_HUILE", "Gaz et huile"
    GAZ_CONDENSAT = "GAZ_CONDENSAT", "Gaz à condensat"
    POSITIF = "POSITIF", "Positif (découverte non précisée)"
    EN_SERVICE = "EN_SERVICE", "En service"
    ABANDON = "ABANDON", "Abandonné"
    INCONNU = "INCONNU", "Inconnu"


class TypePuits(models.TextChoices):
    """Types canoniques — table R3 validée (Phase 0.4.1.3)."""

    EXPLORATION = "EXPLORATION", "Exploration"
    DEVELOPPEMENT = "DEVELOPPEMENT", "Développement"
    EVALUATION = "EVALUATION", "Évaluation"
    PRODUCTION = "PRODUCTION", "Production"
    INJECTION = "INJECTION", "Injection"


class Environnement(models.TextChoices):
    """Environnement du puits (règle R6 : « Onshore » trouvé dans la
    colonne de profondeur d'eau alimente ce champ)."""

    ONSHORE = "ONSHORE", "Onshore"
    OFFSHORE = "OFFSHORE", "Offshore"


class Puits(models.Model):
    """Puits foré (≈300 puits, 1957-2025) — entité pivot de la migration."""

    # --- Identité ---
    nom = models.CharField(
        "nom",
        max_length=100,
        help_text="Nom normalisé par la règle R1 (majuscules, espaces et tirets harmonisés).",
    )
    bloc = models.ForeignKey(
        "referentiels.Bloc",
        verbose_name="bloc",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="puits",
        help_text="Bloc canonique CI-NNN (règle R4) ; NULL si inconnu.",
    )
    operateur = models.ForeignKey(
        "referentiels.Operateur",
        verbose_name="opérateur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="puits",
        help_text="NULL si inconnu (manquant ~50 % dans la source — règle R10).",
    )

    # --- Classification (choices contrôlés = ENUM applicatif + CHECK en base) ---
    statut = models.CharField(
        "statut",
        max_length=15,
        choices=StatutPuits.choices,
        null=True,
        blank=True,
        help_text="Valeur canonique de la table R2 ; NULL si la source est vide.",
    )
    type_puits = models.CharField(
        "type",
        max_length=15,
        choices=TypePuits.choices,
        null=True,
        blank=True,
        help_text="Valeur canonique de la table R3 ; NULL si la source est vide.",
    )
    environnement = models.CharField(
        "environnement",
        max_length=10,
        choices=Environnement.choices,
        null=True,
        blank=True,
        help_text="Onshore / offshore ; alimenté notamment par la règle R6.",
    )

    # --- Coordonnées en degrés décimaux (règle R5, SRID 4326) ---
    latitude_dd = models.DecimalField(
        "latitude tête (°)",
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Tête de puits, degrés décimaux ; bornes [1.0, 8.0].",
    )
    longitude_dd = models.DecimalField(
        "longitude tête (°)",
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Tête de puits ; longitude Ouest négative ; bornes [-9.0, -2.0].",
    )
    latitude_fond_dd = models.DecimalField(
        "latitude fond (°)",
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Fond de puits (feuille « Puits par blocs ») ; bornes [1.0, 8.0].",
    )
    longitude_fond_dd = models.DecimalField(
        "longitude fond (°)",
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Fond de puits ; longitude Ouest négative ; bornes [-9.0, -2.0].",
    )

    # --- Profondeurs et élévations (règle R6 : pieds = source de vérité) ---
    kb_rt_ft = models.DecimalField(
        "KB/RT (ft)",
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Élévation de la table de rotation ; NULL si inconnu.",
    )
    profondeur_eau_m = models.DecimalField(
        "profondeur d'eau (m)",
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Unifiée en mètres (règle R6) ; NULL inconnu ≠ 0 réel (règle R10).",
    )
    td_ft = models.DecimalField(
        "TD (ft)",
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Profondeur totale en pieds — source de vérité (règle R6).",
    )
    td_m = models.DecimalField(
        "TD (m)",
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Recalculée : td_ft × 0.3048 (règle R6), jamais saisie.",
    )
    formation_td = models.ForeignKey(
        "referentiels.Formation",
        verbose_name="formation au TD",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="puits_au_td",
        help_text="Formation géologique atteinte à la profondeur totale.",
    )

    # --- Chronologie (règle R7) ---
    date_fin_forage = models.DateField(
        "date de fin de forage",
        null=True,
        blank=True,
        help_text="Bornes : [1956-01-01, aujourd'hui] (règle R7) ; NULL si inconnue.",
    )

    # --- Divers ---
    observations = models.TextField(
        "observations",
        blank=True,
        default="",
        help_text="Mentions sources non normalisables, conservées en clair (règle R10).",
    )

    # --- Suppression logique et traçabilité ---
    est_supprime = models.BooleanField(
        "supprimé (logique)",
        default=False,
        help_text="Suppression logique uniquement ; restauration réservée à l'Admin.",
    )
    valeur_source = models.JSONField(
        "valeurs sources brutes",
        null=True,
        blank=True,
        help_text="Graphies brutes du fichier Excel par champ et par feuille (règle R10).",
    )
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "puits"
        verbose_name_plural = "puits"
        ordering = ["nom"]
        constraints = [
            # Unicité fonctionnelle : upper(nom) sans espaces (clé R1).
            # Django 5 matérialise ce UniqueConstraint à expressions en index
            # unique fonctionnel PostgreSQL — équivalent au RunSQL prévu au
            # cahier des charges, mais déclaré dans le modèle (source de vérité §3).
            models.UniqueConstraint(
                Upper(Replace("nom", Value(" "), Value(""))),
                name="uq_puits_nom_normalise",
            ),
            # Intégrité type ENUM : statut et type limités aux valeurs canoniques R2/R3.
            models.CheckConstraint(
                condition=Q(statut__isnull=True) | Q(statut__in=StatutPuits.values),
                name="ck_puits_statut_canonique",
            ),
            models.CheckConstraint(
                condition=Q(type_puits__isnull=True)
                | Q(type_puits__in=TypePuits.values),
                name="ck_puits_type_canonique",
            ),
            models.CheckConstraint(
                condition=Q(environnement__isnull=True)
                | Q(environnement__in=Environnement.values),
                name="ck_puits_environnement_canonique",
            ),
            # Bornes géographiques R5 (tête et fond).
            models.CheckConstraint(
                condition=Q(latitude_dd__isnull=True)
                | Q(latitude_dd__gte=1.0, latitude_dd__lte=8.0),
                name="ck_puits_latitude_bornes",
            ),
            models.CheckConstraint(
                condition=Q(longitude_dd__isnull=True)
                | Q(longitude_dd__gte=-9.0, longitude_dd__lte=-2.0),
                name="ck_puits_longitude_bornes",
            ),
            models.CheckConstraint(
                condition=Q(latitude_fond_dd__isnull=True)
                | Q(latitude_fond_dd__gte=1.0, latitude_fond_dd__lte=8.0),
                name="ck_puits_latitude_fond_bornes",
            ),
            models.CheckConstraint(
                condition=Q(longitude_fond_dd__isnull=True)
                | Q(longitude_fond_dd__gte=-9.0, longitude_fond_dd__lte=-2.0),
                name="ck_puits_longitude_fond_bornes",
            ),
            # Profondeurs positives (NULL autorisé — R10).
            models.CheckConstraint(
                condition=Q(profondeur_eau_m__isnull=True) | Q(profondeur_eau_m__gte=0),
                name="ck_puits_profondeur_eau_positive",
            ),
            models.CheckConstraint(
                condition=Q(td_ft__isnull=True) | Q(td_ft__gt=0),
                name="ck_puits_td_ft_positif",
            ),
            models.CheckConstraint(
                condition=Q(td_m__isnull=True) | Q(td_m__gt=0),
                name="ck_puits_td_m_positif",
            ),
            # Borne temporelle basse R7 (la borne « aujourd'hui » est
            # appliquée côté application : un CHECK ne peut pas être relatif).
            models.CheckConstraint(
                condition=Q(date_fin_forage__isnull=True)
                | Q(date_fin_forage__gte="1956-01-01"),
                name="ck_puits_date_fin_forage_min",
            ),
        ]
        indexes = [
            models.Index(fields=["statut"], name="ix_puits_statut"),
            models.Index(fields=["type_puits"], name="ix_puits_type"),
            models.Index(fields=["date_fin_forage"], name="ix_puits_date_fin"),
        ]

    def __str__(self):
        return self.nom
