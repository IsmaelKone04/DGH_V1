# -*- coding: utf-8 -*-
"""Commande ``python manage.py migrer_excel <chemin>`` (sous-tâche 2.3.1.3).

Encapsule tout le pipeline ETL : extraction des 4 feuilles →
transformation (règles R1-R10) → chargement transactionnel (upsert par
clé R1, rollback total en cas d'erreur) → écriture des 3 livrables
(rapport de migration Markdown + Excel, rapport d'arbitrage, export
Excel de contrôle).

Le mode ``--simulation`` exécute extraction + transformation sans
aucune écriture (ni base, ni fichiers) et affiche les compteurs — c'est
la brique du « dry-run » de l'import récurrent (Phase 5, même pipeline).
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from etl.chargement import charger
from etl.rapports import generer_rapports
from etl.transformation import transformer


class Command(BaseCommand):
    help = (
        "Migre le classeur Excel source vers PostgreSQL (pipeline ETL "
        "complet, règles R1-R10, transaction unique) et produit les "
        "3 rapports : migration, arbitrage, export de contrôle."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "chemin",
            help="Chemin du classeur .xlsx source (les 4 feuilles attendues).",
        )
        parser.add_argument(
            "--dossier-rapports",
            default=None,
            help="Dossier de sortie des 3 livrables (défaut : <projet>/tmp/rapports).",
        )
        parser.add_argument(
            "--simulation",
            action="store_true",
            help="Extraction + transformation seulement : aucune écriture "
            "en base ni sur disque, compteurs affichés (dry-run).",
        )

    def _afficher_transformation(self, transformation):
        compteurs = transformation.compteurs
        self.stdout.write("Lignes utiles lues par feuille :")
        for feuille, nb in compteurs["lignes_par_feuille"].items():
            self.stdout.write(f"  - {feuille} : {nb}")
        self.stdout.write(
            f"Entités construites : {compteurs['puits']} puits "
            f"(dont {compteurs['puits_pivot']} du pivot, "
            f"{compteurs['puits_hors_pivot']} hors pivot), "
            f"{compteurs['forages']} forages, "
            f"{compteurs['horizons']} horizons."
        )
        self.stdout.write(
            f"Quarantaine : {compteurs['quarantaine']} valeurs motivées ; "
            f"arbitrage : {compteurs['conflits']} conflits R9, "
            f"{compteurs['noms_composes']} noms composés."
        )

    def handle(self, *args, **options):
        chemin = Path(options["chemin"])
        if not chemin.exists():
            raise CommandError(f"Fichier introuvable : {chemin}")
        if chemin.suffix.lower() != ".xlsx":
            raise CommandError(
                f"Extension non prise en charge : « {chemin.suffix} » "
                "(classeur .xlsx attendu)."
            )

        self.stdout.write(f"Lecture et transformation de : {chemin}")
        try:
            transformation = transformer(chemin)
        except ValueError as erreur:
            # Contrôles de format de l'extraction : feuille absente,
            # en-tête introuvable, aucune section annuelle…
            raise CommandError(f"Fichier non conforme : {erreur}") from erreur
        self._afficher_transformation(transformation)

        if options["simulation"]:
            self.stdout.write(
                self.style.WARNING(
                    "Mode simulation : aucune écriture en base ni sur disque."
                )
            )
            return

        chargement = charger(transformation)
        self.stdout.write(
            f"Chargement (transaction unique) : {chargement.puits_crees} puits "
            f"créés, {chargement.puits_mis_a_jour} mis à jour, "
            f"{chargement.puits_inchanges} inchangés ; "
            f"{chargement.forages_crees} forages et "
            f"{chargement.horizons_crees} horizons créés."
        )
        if chargement.quarantaine_chargement:
            self.stdout.write(
                f"Quarantaine au chargement : "
                f"{chargement.quarantaine_chargement} valeurs (contraintes du modèle)."
            )

        dossier = options["dossier_rapports"] or (
            Path(settings.BASE_DIR) / "tmp" / "rapports"
        )
        chemins = generer_rapports(transformation, chargement, dossier)
        self.stdout.write("Livrables écrits :")
        for libelle, fichier in (
            ("rapport de migration (Markdown)", chemins["markdown"]),
            (
                "rapport de migration + quarantaine + arbitrage (Excel)",
                chemins["excel"],
            ),
            ("export Excel de contrôle", chemins["controle"]),
        ):
            self.stdout.write(f"  - {libelle} : {fichier}")
        self.stdout.write(self.style.SUCCESS("Migration terminée sans erreur."))
