# -*- coding: utf-8 -*-
"""Tests du modèle Utilisateur minimal (enrichi et retesté en Phase 3)."""

import pytest

from apps.comptes.models import Utilisateur


@pytest.mark.django_db
class TestUtilisateur:
    def test_str_nom_complet(self):
        u = Utilisateur.objects.create_user(
            username="kone", first_name="Ismaël", last_name="Koné"
        )
        assert str(u) == "Ismaël Koné"

    def test_str_replie_sur_username(self):
        assert str(Utilisateur.objects.create_user(username="kone")) == "kone"
