# -*- coding: utf-8 -*-
"""Tests de la migration de données 0002_donnees_initiales (sous-tâche 1.3.1.2).

La base de test est créée en rejouant toutes les migrations : les valeurs
semées sont donc déjà présentes. On vérifie les compteurs, le format
canonique, les arbitrages validés, l'idempotence et la réversibilité.
"""

import importlib

import pytest
from django.apps import apps as registre_apps

from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig

MIGRATION = importlib.import_module(
    "apps.referentiels.migrations.0002_donnees_initiales"
)


@pytest.mark.django_db
class TestChargementInitial:
    def test_compteurs(self):
        """40 blocs, 14 opérateurs, 24 formations issus de l'Excel ;
        rigs et contracteurs volontairement vides (alimentés par l'ETL)."""
        assert Bloc.objects.count() == 40
        assert Operateur.objects.count() == 14
        assert Formation.objects.count() == 24
        assert Rig.objects.count() == 0
        assert Contracteur.objects.count() == 0

    def test_blocs_au_format_canonique(self):
        """Chaque code semé respecte le format R4 (full_clean sans erreur)."""
        for bloc in Bloc.objects.all():
            bloc.full_clean()

    def test_blocs_zone_nulle_partout(self):
        """Règle R10 : la zone n'est pas dérivable du fichier → NULL."""
        assert not Bloc.objects.exclude(zone__isnull=True).exists()

    def test_zeros_de_tete_conserves(self):
        """Table R4 validée : CI-01 ≠ CI-1 (zéro de tête conservé)."""
        assert Bloc.objects.filter(code="CI-01").exists()
        assert not Bloc.objects.filter(code="CI-1").exists()

    def test_blocs_arbitres_presents(self):
        """« 508 » et « 519 » sans préfixe → CI-508 / CI-519 (0.4.1.3)."""
        assert Bloc.objects.filter(code__in=["CI-508", "CI-519"]).count() == 2

    def test_operateurs_arbitres(self):
        """Arbitrages validés : PETROCI et TOTAL uniques, faute « Anardako »
        absente, « Anadarko/Tullow » jamais semé comme entrée."""
        noms = set(Operateur.objects.values_list("nom", flat=True))
        assert "PETROCI" in noms and "TOTAL" in noms
        assert (
            not {"PETROCI HOLDING", "PETROCI CI-11", "Anardako", "Anadarko/Tullow"}
            & noms
        )

    def test_formations_arbitrees(self):
        """Fautes corrigées (Cénomacien, Paléoncène) et composés exclus."""
        noms = set(Formation.objects.values_list("nom", flat=True))
        assert "Cénomanien" in noms and "Paléocène" in noms
        assert not {"Cénomacien", "Paléoncène", "#a", "Turonien/Cénomacien"} & noms

    def test_tout_actif_par_defaut(self):
        assert not Bloc.objects.filter(actif=False).exists()
        assert not Operateur.objects.filter(actif=False).exists()
        assert not Formation.objects.filter(actif=False).exists()


@pytest.mark.django_db
class TestIdempotenceEtReversibilite:
    def test_rechargement_idempotent(self):
        """Rejouer le chargement ne crée aucun doublon (get_or_create)."""
        MIGRATION.charger(registre_apps, None)
        assert Bloc.objects.count() == 40
        assert Operateur.objects.count() == 14
        assert Formation.objects.count() == 24

    def test_retrait_limite_aux_valeurs_semees(self):
        """Le retrait supprime les valeurs semées et seulement elles."""
        Operateur.objects.create(nom="AJOUT MANUEL")
        MIGRATION.retirer(registre_apps, None)
        assert Bloc.objects.count() == 0
        assert Formation.objects.count() == 0
        assert list(Operateur.objects.values_list("nom", flat=True)) == ["AJOUT MANUEL"]
        # Restauration pour ne pas perturber l'état attendu par les fixtures.
        MIGRATION.charger(registre_apps, None)
        assert Bloc.objects.count() == 40
