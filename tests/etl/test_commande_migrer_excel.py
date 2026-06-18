# -*- coding: utf-8 -*-
"""Tests de la commande ``manage.py migrer_excel`` (sous-tâche 2.3.1.3) :
exécution complète sur le fichier réel, mode simulation sans écriture,
contrôles d'arguments (fichier absent, mauvaise extension, classeur non
conforme)."""

from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.puits.models import Forage, Puits

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


def executer(*args):
    sortie = StringIO()
    call_command("migrer_excel", *args, stdout=sortie)
    return sortie.getvalue()


class TestControlesArguments:
    def test_fichier_introuvable(self):
        with pytest.raises(CommandError, match="introuvable"):
            executer(r"D:\SIGFOR\tmp\inexistant.xlsx")

    def test_extension_refusee(self, tmp_path):
        fichier = tmp_path / "donnees.csv"
        fichier.write_text("x", encoding="utf-8")
        with pytest.raises(CommandError, match="Extension non prise en charge"):
            executer(str(fichier))

    def test_classeur_non_conforme(self, tmp_path):
        """Un classeur sans les feuilles attendues est refusé proprement
        (contrôle de format de l'extraction)."""
        import openpyxl

        chemin = tmp_path / "vide.xlsx"
        classeur = openpyxl.Workbook()
        classeur.save(chemin)
        with pytest.raises(CommandError, match="non conforme"):
            executer(str(chemin))


@pytest.mark.django_db
class TestExecution:
    def test_simulation_sans_aucune_ecriture(self, tmp_path):
        sortie = executer(
            str(CHEMIN_REEL), "--simulation", "--dossier-rapports", str(tmp_path)
        )
        assert "Mode simulation" in sortie
        assert "370 puits" in sortie
        assert Puits.objects.count() == 0  # aucune écriture en base
        assert list(tmp_path.iterdir()) == []  # aucun fichier écrit

    def test_migration_complete(self, tmp_path):
        sortie = executer(str(CHEMIN_REEL), "--dossier-rapports", str(tmp_path))
        assert "370 puits créés" in sortie
        assert "forages" in sortie and "horizons créés" in sortie
        assert "Migration terminée sans erreur." in sortie
        assert Puits.objects.count() == 370
        assert Forage.objects.count() >= 296
        for nom in (
            "rapport_migration.md",
            "rapport_migration.xlsx",
            "export_controle.xlsx",
        ):
            assert (tmp_path / nom).exists()

    def test_rejouabilite(self, tmp_path):
        """Deux exécutions de suite : la seconde ne crée rien (0 créé,
        370 inchangés) — idempotence de bout en bout."""
        executer(str(CHEMIN_REEL), "--dossier-rapports", str(tmp_path))
        sortie = executer(str(CHEMIN_REEL), "--dossier-rapports", str(tmp_path))
        assert "0 puits créés" in sortie
        assert "370 inchangés" in sortie
        assert Puits.objects.count() == 370
        assert Forage.objects.count() >= 296
