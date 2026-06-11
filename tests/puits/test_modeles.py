# -*- coding: utf-8 -*-
"""
Tests des modèles Puits, Forage et ForageHorizon (sous-tâche 1.1.4.1).

Chaque contrainte exigée par le cahier des charges est testée contre la base
PostgreSQL de test réelle (jamais SQLite — CLAUDE.md §2.6) :
- rejet d'un statut invalide (CHECK + choices) ;
- rejet de date_fin < date_debut ;
- rejet d'un doublon de nom de puits à espaces/casse près (clé R1) ;
- rejet d'une latitude hors bornes (R5) ;
- suppression logique ;
- contraintes de ForageHorizon (base > sommet, rang ≥ 1, unicité forage+rang).
"""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from apps.puits.models import Forage, ForageHorizon, Puits
from apps.referentiels.models import Formation


def creer_puits(nom="ESPOIR-1X", **champs):
    """Crée un puits minimal valide (tout le reste NULL — règle R10)."""
    return Puits.objects.create(nom=nom, **champs)


def creer_forage(puits=None, **champs):
    """Crée un forage minimal valide rattaché à un puits."""
    if puits is None:
        puits = creer_puits()
    return Forage.objects.create(puits=puits, **champs)


# ---------------------------------------------------------------------------
# Puits — statut / type / environnement (ENUM applicatif + CHECK en base)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestPuitsClassification:
    def test_statut_canonique_accepte(self):
        puits = creer_puits(statut="GAZ_CONDENSAT")
        assert puits.pk is not None

    def test_statut_invalide_rejete_en_base(self):
        """Le CHECK ck_puits_statut_canonique bloque toute graphie non canonique."""
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(statut="Negatif")  # graphie source, jamais stockée telle quelle

    def test_statut_invalide_rejete_par_validation(self):
        """La validation applicative (choices) refuse aussi la valeur."""
        puits = Puits(nom="TEST-1", statut="Negatif")
        with pytest.raises(ValidationError) as exc:
            puits.full_clean()
        assert "statut" in exc.value.error_dict

    def test_type_invalide_rejete_en_base(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(type_puits="Explo")  # graphie source non canonique

    def test_environnement_invalide_rejete_en_base(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(environnement="MARIN")

    def test_statut_null_accepte(self):
        """Règle R10 : l'inconnu reste NULL, jamais une valeur par défaut."""
        puits = creer_puits()
        assert puits.statut is None


# ---------------------------------------------------------------------------
# Puits — unicité du nom à espaces/casse près (clé R1)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestPuitsUniciteNom:
    def test_doublon_exact_rejete(self):
        creer_puits(nom="VITRE-1")
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(nom="VITRE-1")

    def test_doublon_a_casse_pres_rejete(self):
        creer_puits(nom="VITRE-1")
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(nom="Vitre-1")

    def test_doublon_a_espaces_pres_rejete(self):
        creer_puits(nom="BUFFALO 1-X")
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(nom="BUFFALO1-X")

    def test_doublon_espaces_et_casse_rejete(self):
        creer_puits(nom="VITRE-1")
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(nom="  vitre - 1  ".strip())  # « vitre - 1 »

    def test_noms_distincts_acceptes(self):
        creer_puits(nom="VITRE-1")
        assert creer_puits(nom="VITRE-2").pk is not None


# ---------------------------------------------------------------------------
# Puits — bornes géographiques R5 et profondeurs R6
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestPuitsBornes:
    def test_coordonnees_valides_acceptees(self):
        puits = creer_puits(
            latitude_dd=Decimal("5.123456"), longitude_dd=Decimal("-4.654321")
        )
        assert puits.pk is not None

    def test_latitude_hors_bornes_rejetee(self):
        """Bornes R5 : latitude dans [1.0, 8.0]."""
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(latitude_dd=Decimal("9.5"))

    def test_longitude_hors_bornes_rejetee(self):
        """Bornes R5 : longitude Ouest négative dans [-9.0, -2.0]."""
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(longitude_dd=Decimal("4.654321"))  # signe oublié

    def test_latitude_fond_hors_bornes_rejetee(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(latitude_fond_dd=Decimal("0.5"))

    def test_td_negatif_rejete(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(td_ft=Decimal("-100"))

    def test_date_fin_forage_avant_1956_rejetee(self):
        """Borne basse R7."""
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_puits(date_fin_forage=date(1950, 6, 1))

    def test_geom_point_genere_depuis_coordonnees(self):
        """La colonne PostGIS générée (migration 0002) suit lat/lon."""
        puits = creer_puits(
            latitude_dd=Decimal("5.123456"), longitude_dd=Decimal("-4.654321")
        )
        with connection.cursor() as cur:
            cur.execute(
                "SELECT ST_AsText(geom_point), ST_SRID(geom_point) "
                "FROM puits_puits WHERE id = %s",
                [puits.pk],
            )
            wkt, srid = cur.fetchone()
        assert wkt == "POINT(-4.654321 5.123456)"
        assert srid == 4326

    def test_geom_point_null_sans_coordonnees(self):
        puits = creer_puits()
        with connection.cursor() as cur:
            cur.execute(
                "SELECT geom_point IS NULL FROM puits_puits WHERE id = %s",
                [puits.pk],
            )
            assert cur.fetchone()[0] is True


# ---------------------------------------------------------------------------
# Puits — suppression logique
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestPuitsSuppressionLogique:
    def test_suppression_logique_conserve_la_ligne(self):
        puits = creer_puits()
        puits.est_supprime = True
        puits.save()
        recharge = Puits.objects.get(pk=puits.pk)
        assert recharge.est_supprime is True  # la ligne existe toujours en base

    def test_nouveau_puits_non_supprime_par_defaut(self):
        assert creer_puits().est_supprime is False

    def test_str_retourne_le_nom(self):
        assert str(creer_puits(nom="ESPOIR-1X")) == "ESPOIR-1X"


# ---------------------------------------------------------------------------
# Forage — dates (R7) et montants
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestForage:
    def test_forage_valide_accepte(self):
        forage = creer_forage(
            annee=2012,
            date_debut=date(2012, 3, 1),
            date_fin=date(2012, 4, 15),
            budget_afe_usd=Decimal("25000000.00"),
        )
        assert forage.pk is not None

    def test_date_fin_avant_date_debut_rejetee(self):
        """CHECK ck_forage_dates_coherentes (règle R7)."""
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_forage(date_debut=date(2012, 4, 15), date_fin=date(2012, 3, 1))

    def test_dates_egales_acceptees(self):
        forage = creer_forage(date_debut=date(2012, 3, 1), date_fin=date(2012, 3, 1))
        assert forage.pk is not None

    def test_date_debut_avant_1956_rejetee(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_forage(date_debut=date(1955, 1, 1))

    def test_annee_avant_1956_rejetee(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_forage(annee=1940)

    def test_cout_negatif_rejete(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_forage(cout_reel_usd=Decimal("-1"))

    def test_budget_negatif_rejete(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            creer_forage(budget_afe_usd=Decimal("-1"))

    def test_suppression_puits_supprime_ses_forages(self):
        """FK CASCADE : un forage n'existe pas sans son puits."""
        forage = creer_forage()
        forage.puits.delete()
        assert Forage.objects.count() == 0

    def test_str_avec_annee(self):
        forage = creer_forage(creer_puits(nom="PAON-1X"), annee=2021)
        assert str(forage) == "PAON-1X — forage 2021"


# ---------------------------------------------------------------------------
# ForageHorizon — base > sommet, rang ≥ 1, unicité (forage, rang) — règle R8
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestForageHorizon:
    @pytest.fixture
    def forage(self):
        return creer_forage()

    @pytest.fixture
    def formation(self):
        # « Maestrichtien » est déjà semé par la migration 0002 (référentiels
        # initiaux) : get_or_create pour cohabiter avec les données initiales.
        return Formation.objects.get_or_create(nom="Maestrichtien")[0]

    def test_horizon_valide_accepte(self, forage, formation):
        horizon = ForageHorizon.objects.create(
            forage=forage,
            formation=formation,
            prof_sommet_m=Decimal("4000"),
            prof_base_m=Decimal("4500"),
            rang=1,
        )
        assert horizon.pk is not None

    def test_base_inferieure_au_sommet_rejetee(self, forage, formation):
        """CHECK ck_horizon_base_sup_sommet."""
        with pytest.raises(IntegrityError), transaction.atomic():
            ForageHorizon.objects.create(
                forage=forage,
                formation=formation,
                prof_sommet_m=Decimal("4500"),
                prof_base_m=Decimal("4000"),
                rang=1,
            )

    def test_base_egale_au_sommet_rejetee(self, forage, formation):
        """La base doit être STRICTEMENT supérieure au sommet."""
        with pytest.raises(IntegrityError), transaction.atomic():
            ForageHorizon.objects.create(
                forage=forage,
                formation=formation,
                prof_sommet_m=Decimal("4000"),
                prof_base_m=Decimal("4000"),
                rang=1,
            )

    def test_profondeurs_null_acceptees(self, forage, formation):
        """Règle R10 : segment sans profondeurs chiffrées → NULL conservé."""
        horizon = ForageHorizon.objects.create(
            forage=forage, formation=formation, rang=1
        )
        assert horizon.prof_sommet_m is None

    def test_rang_zero_rejete(self, forage, formation):
        """CHECK ck_horizon_rang_min : le rang commence à 1."""
        with pytest.raises(IntegrityError), transaction.atomic():
            ForageHorizon.objects.create(forage=forage, formation=formation, rang=0)

    def test_rang_duplique_rejete(self, forage, formation):
        """UNIQUE (forage, rang) : un seul segment par rang."""
        ForageHorizon.objects.create(forage=forage, formation=formation, rang=1)
        with pytest.raises(IntegrityError), transaction.atomic():
            ForageHorizon.objects.create(forage=forage, formation=formation, rang=1)

    def test_meme_rang_sur_forages_distincts_accepte(self, forage, formation):
        ForageHorizon.objects.create(forage=forage, formation=formation, rang=1)
        autre_forage = creer_forage(creer_puits(nom="AUTRE-1"))
        horizon = ForageHorizon.objects.create(
            forage=autre_forage, formation=formation, rang=1
        )
        assert horizon.pk is not None

    def test_str_horizon(self, forage, formation):
        horizon = ForageHorizon.objects.create(
            forage=forage, formation=formation, rang=2
        )
        assert "Maestrichtien" in str(horizon)
        assert "rang 2" in str(horizon)

    def test_formation_protegee_contre_suppression(self, forage, formation):
        """FK PROTECT : une formation référencée ne peut pas être supprimée."""
        from django.db.models import ProtectedError

        ForageHorizon.objects.create(forage=forage, formation=formation, rang=1)
        with pytest.raises(ProtectedError):
            formation.delete()
