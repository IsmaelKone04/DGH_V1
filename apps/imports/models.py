# -*- coding: utf-8 -*-
"""Modèle de traçabilité des imports Excel (5.1.1.1)."""

from django.db import models

from apps.comptes.models import Utilisateur


class StatutImport(models.TextChoices):
    EN_ATTENTE = "EN_ATTENTE", "En attente"
    DRY_RUN = "DRY_RUN", "Simulation effectuée"
    CONFIRME = "CONFIRME", "Import confirmé"
    ERREUR = "ERREUR", "Erreur"
    ANNULE = "ANNULE", "Import annulé (rollback)"


class HistoriqueImport(models.Model):
    """Trace chaque opération d'import Excel — qui, quand, fichier, résultats."""

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.SET_NULL,
        null=True,
        related_name="imports",
        verbose_name="Utilisateur",
    )
    nom_fichier = models.CharField(max_length=255, verbose_name="Nom du fichier")
    date_import = models.DateTimeField(auto_now_add=True, verbose_name="Date")
    statut = models.CharField(
        max_length=20,
        choices=StatutImport.choices,
        default=StatutImport.EN_ATTENTE,
        verbose_name="Statut",
    )
    nb_puits_lus = models.PositiveIntegerField(default=0, verbose_name="Puits lus")
    nb_puits_nouveaux = models.PositiveIntegerField(default=0, verbose_name="Puits nouveaux")
    nb_puits_mis_a_jour = models.PositiveIntegerField(default=0, verbose_name="Puits mis à jour")
    nb_puits_inchanges = models.PositiveIntegerField(default=0, verbose_name="Puits inchangés")
    nb_quarantaine = models.PositiveIntegerField(default=0, verbose_name="En quarantaine")
    rapport_json = models.JSONField(null=True, blank=True, verbose_name="Rapport détaillé")
    message_erreur = models.TextField(blank=True, verbose_name="Message d'erreur")

    # --- Rollback (#23) ---
    date_annulation = models.DateTimeField(
        null=True, blank=True, verbose_name="Date d'annulation"
    )
    utilisateur_annulation = models.ForeignKey(
        Utilisateur,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="imports_annules",
        verbose_name="Annulé par",
    )
    nb_puits_annules = models.PositiveIntegerField(
        default=0, verbose_name="Puits annulés"
    )
    nb_forages_annules = models.PositiveIntegerField(
        default=0, verbose_name="Forages annulés"
    )

    class Meta:
        verbose_name = "Historique d'import"
        verbose_name_plural = "Historique des imports"
        ordering = ["-date_import"]

    def __str__(self):
        return f"{self.nom_fichier} — {self.date_import:%Y-%m-%d %H:%M} ({self.get_statut_display()})"
