# -*- coding: utf-8 -*-
"""Tests de la fiche puits consolidée et des listes chronologique/par-bloc (4.2.1.2).

Couvre :
- Accès à la fiche puits (permissions par rôle)
- Présence des forages avec horizons dans le contexte
- Journal d'audit visible Gestionnaire/Admin, masqué Lecteur
- Liste chronologique : ordre et pagination
- Liste par bloc : groupement correct
"""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Environnement, Forage, ForageHorizon, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Formation, Operateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="admin_fiche",
        email="admin_fiche@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_fiche",
        email="gest_fiche@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_fiche",
        email="lect_fiche@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def bloc_ci101(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-101")
    return obj


@pytest.fixture
def bloc_ci202(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-202")
    return obj


@pytest.fixture
def operateur(db):
    obj, _ = Operateur.objects.get_or_create(nom="Opérateur-Fiche")
    return obj


@pytest.fixture
def formation(db):
    obj, _ = Formation.objects.get_or_create(nom="Maestrichtien-Fiche")
    return obj


@pytest.fixture
def puits_avec_forage(db, bloc_ci101, operateur, formation):
    """Puits avec 1 forage et 1 horizon."""
    p = Puits.objects.create(
        nom="FICHE-PUITS-TEST",
        statut=StatutPuits.GAZ,
        type_puits=TypePuits.EXPLORATION,
        environnement=Environnement.OFFSHORE,
        bloc=bloc_ci101,
        operateur=operateur,
        td_ft=10000,
        td_m=3048,
        date_fin_forage="2015-06-01",
    )
    f = Forage.objects.create(puits=p, annee=2015, td_ft=10000, td_m=3048)
    ForageHorizon.objects.create(
        forage=f, formation=formation, prof_sommet_m=3000, prof_base_m=3048, rang=1
    )
    return p


@pytest.fixture
def jeu_puits_blocs(db, bloc_ci101, bloc_ci202, operateur):
    """5 puits pour tester les vues chronologique et par bloc."""
    puits = [
        Puits.objects.create(
            nom="CHRONO-A",
            bloc=bloc_ci101,
            operateur=operateur,
            date_fin_forage="2000-01-01",
        ),
        Puits.objects.create(
            nom="CHRONO-B",
            bloc=bloc_ci202,
            date_fin_forage="2010-06-15",
        ),
        Puits.objects.create(
            nom="CHRONO-C",
            bloc=bloc_ci101,
            date_fin_forage="2020-12-31",
        ),
        Puits.objects.create(
            nom="CHRONO-D",
            bloc=bloc_ci202,
            date_fin_forage="2005-03-20",
        ),
        Puits.objects.create(
            nom="CHRONO-SANS-BLOC",
            date_fin_forage="2015-07-01",
        ),
    ]
    return puits


# ---------------------------------------------------------------------------
# Fiche puits — accès et contenu
# ---------------------------------------------------------------------------


class TestFichePuitsAcces:
    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, puits_avec_forage):
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_peut_voir(self, client, lecteur, puits_avec_forage):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_gestionnaire_peut_voir(self, client, gestionnaire, puits_avec_forage):
        connecter(client, gestionnaire)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_pk_inexistant_404(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": 99999}))
        assert r.status_code == 404


class TestFichePuitsContenu:
    @pytest.mark.django_db
    def test_forages_dans_contexte(self, client, lecteur, puits_avec_forage):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert "forages" in r.context
        forages = list(r.context["forages"])
        assert len(forages) == 1
        assert forages[0].annee == 2015

    @pytest.mark.django_db
    def test_horizons_prefetches(self, client, lecteur, puits_avec_forage, formation):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        forages = list(r.context["forages"])
        horizons = list(forages[0].horizons.all())
        assert len(horizons) == 1
        assert horizons[0].formation.nom == "Maestrichtien-Fiche"


# ---------------------------------------------------------------------------
# Journal d'audit — visibilité par rôle
# ---------------------------------------------------------------------------


class TestJournalAudit:
    @pytest.mark.django_db
    def test_lecteur_ne_voit_pas_audit(self, client, lecteur, puits_avec_forage):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert r.context["peut_voir_audit"] is False

    @pytest.mark.django_db
    def test_gestionnaire_voit_audit(self, client, gestionnaire, puits_avec_forage):
        connecter(client, gestionnaire)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert r.context["peut_voir_audit"] is True
        assert "historique_audit" in r.context

    @pytest.mark.django_db
    def test_admin_voit_audit(self, client, admin, puits_avec_forage):
        connecter(client, admin)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        assert r.context["peut_voir_audit"] is True
        # Au moins l'entrée de création doit être présente
        assert len(r.context["historique_audit"]) >= 1

    @pytest.mark.django_db
    def test_historique_contient_entree_creation(self, client, admin, puits_avec_forage):
        """La création du puits doit apparaître dans l'historique."""
        connecter(client, admin)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_avec_forage.pk}))
        types = [e["type"] for e in r.context["historique_audit"]]
        # simple-history renvoie "Créé" (fr) ou "Created" (en) selon la locale
        assert any(t in types for t in ("Créé", "Created", "Création", "+")), types


# ---------------------------------------------------------------------------
# Liste chronologique
# ---------------------------------------------------------------------------


class TestListeChronologique:
    URL = reverse("puits:chronologique")

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, jeu_puits_blocs):
        r = client.get(self.URL)
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces(self, client, lecteur, jeu_puits_blocs):
        connecter(client, lecteur)
        r = client.get(self.URL)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_ordre_chronologique(self, client, lecteur, jeu_puits_blocs):
        """Les puits doivent être triés par date_fin_forage ascendante."""
        connecter(client, lecteur)
        r = client.get(self.URL)
        dates = [p.date_fin_forage for p in r.context["page_obj"] if p.date_fin_forage]
        assert dates == sorted(dates)

    @pytest.mark.django_db
    def test_puits_supprimes_exclus(self, client, lecteur, jeu_puits_blocs):
        """Les puits supprimés ne doivent pas apparaître."""
        puits_sup = Puits.objects.create(
            nom="CHRONO-SUPPRIME", est_supprime=True, date_fin_forage="1990-01-01"
        )
        connecter(client, lecteur)
        r = client.get(self.URL)
        noms = [p.nom for p in r.context["page_obj"]]
        assert "CHRONO-SUPPRIME" not in noms

    @pytest.mark.django_db
    def test_premier_puits_est_le_plus_ancien(self, client, lecteur, jeu_puits_blocs):
        """CHRONO-A (2000) doit apparaître avant CHRONO-C (2020)."""
        connecter(client, lecteur)
        r = client.get(self.URL)
        noms = [p.nom for p in r.context["page_obj"]]
        assert noms.index("CHRONO-A") < noms.index("CHRONO-C")


# ---------------------------------------------------------------------------
# Liste par bloc
# ---------------------------------------------------------------------------


class TestListeParBloc:
    URL = reverse("puits:par_bloc")

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, jeu_puits_blocs):
        r = client.get(self.URL)
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces(self, client, lecteur, jeu_puits_blocs):
        connecter(client, lecteur)
        r = client.get(self.URL)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_groupes_dans_contexte(self, client, lecteur, jeu_puits_blocs):
        connecter(client, lecteur)
        r = client.get(self.URL)
        assert "groupes" in r.context
        assert len(r.context["groupes"]) >= 1

    @pytest.mark.django_db
    def test_puits_dans_bon_groupe(self, client, lecteur, jeu_puits_blocs, bloc_ci101):
        connecter(client, lecteur)
        r = client.get(self.URL)
        groupes = {g["code_bloc"]: [p.nom for p in g["puits"]] for g in r.context["groupes"]}
        assert "CHRONO-A" in groupes.get("CI-101", [])
        assert "CHRONO-C" in groupes.get("CI-101", [])
        assert "CHRONO-B" in groupes.get("CI-202", [])

    @pytest.mark.django_db
    def test_puits_sans_bloc_groupe_separe(self, client, lecteur, jeu_puits_blocs):
        connecter(client, lecteur)
        r = client.get(self.URL)
        groupes = {g["code_bloc"]: [p.nom for p in g["puits"]] for g in r.context["groupes"]}
        assert "CHRONO-SANS-BLOC" in groupes.get("Sans bloc", [])

    @pytest.mark.django_db
    def test_total_correct(self, client, lecteur, jeu_puits_blocs):
        connecter(client, lecteur)
        r = client.get(self.URL)
        total_groupes = sum(len(g["puits"]) for g in r.context["groupes"])
        assert r.context["total"] == total_groupes

    @pytest.mark.django_db
    def test_puits_supprimes_exclus(self, client, lecteur, jeu_puits_blocs, bloc_ci101):
        Puits.objects.create(nom="BLOC-SUPPRIME", bloc=bloc_ci101, est_supprime=True)
        connecter(client, lecteur)
        r = client.get(self.URL)
        tous_noms = [p.nom for g in r.context["groupes"] for p in g["puits"]]
        assert "BLOC-SUPPRIME" not in tous_noms
