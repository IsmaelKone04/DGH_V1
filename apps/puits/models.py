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

from django.conf import settings
from django.db import models
from django.db.models import Q, Value
from django.db.models.functions import Replace, Upper
from simple_history.models import HistoricalRecords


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

    history = HistoricalRecords()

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


class Forage(models.Model):
    """Opération de forage rattachée à un puits (sous-tâche 1.1.3.2).

    Source : feuille « Doc forage depuis 2011 » (90 forages nommés,
    sections annuelles 2011-2025). Un puits peut porter plusieurs forages.
    Règles appliquées : R6 (pieds = source de vérité), R7 (bornes des dates),
    R10 (NULL conservé, graphies brutes dans valeur_source).
    """

    puits = models.ForeignKey(
        Puits,
        verbose_name="puits",
        on_delete=models.CASCADE,
        related_name="forages",
        help_text="Puits foré (rapprochement par nom normalisé, règle R1).",
    )
    operateur = models.ForeignKey(
        "referentiels.Operateur",
        verbose_name="opérateur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="forages",
        help_text="Opérateur du forage ; NULL si inconnu (règle R10).",
    )
    rig = models.ForeignKey(
        "referentiels.Rig",
        verbose_name="rig",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="forages",
        help_text="Appareil de forage ; NULL si inconnu.",
    )
    contracteur = models.ForeignKey(
        "referentiels.Contracteur",
        verbose_name="contracteur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="forages",
        help_text="Société de forage ; NULL si inconnu.",
    )

    # --- Chronologie (règle R7) ---
    annee = models.PositiveSmallIntegerField(
        "année",
        null=True,
        blank=True,
        help_text="Année de la section source (« a) Année 2011 » …) ; sert de repère même sans dates.",
    )
    date_debut = models.DateField(
        "date de début",
        null=True,
        blank=True,
        help_text="Bornes : [1956-01-01, aujourd'hui] (règle R7).",
    )
    date_fin = models.DateField(
        "date de fin",
        null=True,
        blank=True,
        help_text="Doit être ≥ date de début (règle R7).",
    )
    duree_jours = models.DecimalField(
        "durée (jours)",
        max_digits=6,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Recalculée depuis les dates quand elles existent (règle R6).",
    )

    # --- Profondeurs (règle R6) ---
    td_ft = models.DecimalField(
        "TD (ft)",
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Profondeur totale atteinte, en pieds — source de vérité.",
    )
    td_m = models.DecimalField(
        "TD (m)",
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Recalculée : td_ft × 0.3048 (règle R6).",
    )

    # --- Finances et logistique ---
    budget_afe_usd = models.DecimalField(
        "budget AFE (USD)",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Budget autorisé (AFE) ; NULL si inconnu (manquant ~78 % dans la source).",
    )
    cout_reel_usd = models.DecimalField(
        "coût réel (USD)",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Coût réel constaté ; NULL si inconnu.",
    )
    fuel_conso_t = models.DecimalField(
        "fuel consommé (t)",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Consommation de fuel en tonnes ; NULL si inconnue.",
    )

    # --- Contenu métier ---
    objectif = models.TextField(
        "objectif",
        blank=True,
        default="",
        help_text="Objectif du forage tel que décrit dans la source.",
    )
    resultat = models.CharField(
        "résultat",
        max_length=120,
        blank=True,
        default="",
        help_text="Résultat du forage tel que décrit dans la source.",
    )
    observations = models.TextField(
        "observations",
        blank=True,
        default="",
        help_text="Mentions sources non normalisables, dont segments d'horizons non parsables (règle R8).",
    )

    # --- Traçabilité ---
    valeur_source = models.JSONField(
        "valeurs sources brutes",
        null=True,
        blank=True,
        help_text="Graphies brutes du fichier Excel par champ (règle R10).",
    )
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = "forage"
        verbose_name_plural = "forages"
        ordering = ["puits__nom", "annee", "date_debut"]
        constraints = [
            # R7 : cohérence et bornes des dates.
            models.CheckConstraint(
                condition=Q(date_debut__isnull=True)
                | Q(date_fin__isnull=True)
                | Q(date_fin__gte=models.F("date_debut")),
                name="ck_forage_dates_coherentes",
            ),
            models.CheckConstraint(
                condition=Q(date_debut__isnull=True) | Q(date_debut__gte="1956-01-01"),
                name="ck_forage_date_debut_min",
            ),
            models.CheckConstraint(
                condition=Q(annee__isnull=True) | Q(annee__gte=1956),
                name="ck_forage_annee_min",
            ),
            # Montants et quantités positifs (NULL autorisé — R10).
            models.CheckConstraint(
                condition=Q(budget_afe_usd__isnull=True) | Q(budget_afe_usd__gte=0),
                name="ck_forage_budget_positif",
            ),
            models.CheckConstraint(
                condition=Q(cout_reel_usd__isnull=True) | Q(cout_reel_usd__gte=0),
                name="ck_forage_cout_positif",
            ),
            models.CheckConstraint(
                condition=Q(duree_jours__isnull=True) | Q(duree_jours__gte=0),
                name="ck_forage_duree_positive",
            ),
            models.CheckConstraint(
                condition=Q(fuel_conso_t__isnull=True) | Q(fuel_conso_t__gte=0),
                name="ck_forage_fuel_positif",
            ),
            models.CheckConstraint(
                condition=Q(td_ft__isnull=True) | Q(td_ft__gt=0),
                name="ck_forage_td_ft_positif",
            ),
            models.CheckConstraint(
                condition=Q(td_m__isnull=True) | Q(td_m__gt=0),
                name="ck_forage_td_m_positif",
            ),
        ]
        indexes = [
            models.Index(fields=["annee"], name="ix_forage_annee"),
            models.Index(fields=["date_debut"], name="ix_forage_date_debut"),
        ]

    def __str__(self):
        reperes = self.annee or self.date_debut or "?"
        return f"{self.puits.nom} — forage {reperes}"


class ForageHorizon(models.Model):
    """Horizon foré d'un forage (règle R8).

    Issu du découpage des cellules « Maestrichtien: 4000-4500;
    Campanien: 4500-4650; … » — une ligne par segment, ordonnée par `rang`.
    Les segments non parsables restent en clair dans Forage.observations.
    """

    forage = models.ForeignKey(
        Forage,
        verbose_name="forage",
        on_delete=models.CASCADE,
        related_name="horizons",
    )
    formation = models.ForeignKey(
        "referentiels.Formation",
        verbose_name="formation",
        on_delete=models.PROTECT,
        related_name="horizons",
        help_text="Formation géologique (référentiel alimenté par la règle R8).",
    )
    prof_sommet_m = models.DecimalField(
        "profondeur sommet (m)",
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Sommet du segment ; NULL si absent de la source (règle R10).",
    )
    prof_base_m = models.DecimalField(
        "profondeur base (m)",
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Base du segment ; doit être > sommet quand les deux sont connus.",
    )
    rang = models.PositiveSmallIntegerField(
        "rang",
        help_text="Ordre du segment dans la cellule source (1 = premier).",
    )

    class Meta:
        verbose_name = "horizon foré"
        verbose_name_plural = "horizons forés"
        ordering = ["forage", "rang"]
        constraints = [
            # R8 : base strictement supérieure au sommet quand les deux existent.
            models.CheckConstraint(
                condition=Q(prof_sommet_m__isnull=True)
                | Q(prof_base_m__isnull=True)
                | Q(prof_base_m__gt=models.F("prof_sommet_m")),
                name="ck_horizon_base_sup_sommet",
            ),
            models.CheckConstraint(
                condition=Q(prof_sommet_m__isnull=True) | Q(prof_sommet_m__gte=0),
                name="ck_horizon_sommet_positif",
            ),
            models.CheckConstraint(
                condition=Q(rang__gte=1),
                name="ck_horizon_rang_min",
            ),
            # Un seul segment par rang au sein d'un même forage.
            models.UniqueConstraint(
                fields=["forage", "rang"],
                name="uq_horizon_forage_rang",
            ),
        ]

    history = HistoricalRecords()

    def __str__(self):
        return f"{self.forage} — {self.formation} (rang {self.rang})"


class FavoriPuits(models.Model):
    """Épingle personnelle : un utilisateur marque un puits comme favori (correction #34)."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.CASCADE,
        related_name="favoris_puits",
    )
    puits = models.ForeignKey(
        Puits,
        verbose_name="puits",
        on_delete=models.CASCADE,
        related_name="mis_en_favoris_par",
    )
    epingle_le = models.DateTimeField("épinglé le", auto_now_add=True)

    class Meta:
        verbose_name = "favori puits"
        verbose_name_plural = "favoris puits"
        unique_together = [("utilisateur", "puits")]
        ordering = ["-epingle_le"]

    def __str__(self):
        return f"{self.utilisateur} ★ {self.puits.nom}"
