# -*- coding: utf-8 -*-
"""Tests des modèles référentiels (sous-tâche 1.1.4.1)."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig


@pytest.mark.django_db
class TestBloc:
    def test_code_canonique_accepte(self):
        # CI-999 : code hors des 40 blocs semés par la migration 0002.
        bloc = Bloc.objects.create(code="CI-999", zone="OFFSHORE")
        assert str(bloc) == "CI-999"

    def test_code_non_canonique_rejete_par_validation(self):
        """Seul le format canonique R4 (CI-NNN) est accepté en base ;
        les graphies sources (« CI -520 », « ci 520 ») sont normalisées
        par l'ETL avant insertion."""
        bloc = Bloc(code="CI -520")
        with pytest.raises(ValidationError) as exc:
            bloc.full_clean()
        assert "code" in exc.value.error_dict

    def test_code_duplique_rejete(self):
        Bloc.objects.create(code="CI-999")
        with pytest.raises(IntegrityError), transaction.atomic():
            Bloc.objects.create(code="CI-999")

    def test_zone_facultative(self):
        """Règle R10 : zone inconnue → NULL."""
        assert Bloc.objects.create(code="CI-998").zone is None


@pytest.mark.django_db
class TestReferentielsNomUnique:
    @pytest.mark.parametrize("modele", [Operateur, Contracteur, Formation, Rig])
    def test_nom_duplique_rejete(self, modele):
        modele.objects.create(nom="Petroci")
        with pytest.raises(IntegrityError), transaction.atomic():
            modele.objects.create(nom="Petroci")

    @pytest.mark.parametrize("modele", [Operateur, Contracteur, Formation, Rig])
    def test_str_retourne_le_nom(self, modele):
        assert str(modele.objects.create(nom="Exemple")) == "Exemple"

    def test_actif_par_defaut(self):
        assert Operateur.objects.create(nom="Test").actif is True
