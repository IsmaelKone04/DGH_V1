# -*- coding: utf-8 -*-
"""Tests de la comparaison de puits côte à côte (correction #35).

Scénarios couverts :
- Vue comparer : accès anonyme redirigé
- Vue comparer : 0 ou 1 puits → erreur / état vide
- Vue comparer : 2, 3 et 4 puits → tableau affiché
- Vue comparer : >4 puits → erreur
- Vue comparer : PKs invalides → erreur
- Vue comparer : PKs inexistants → erreur
- Détection de divergence : tous identiques vs au moins un différent
- Template : noms des puits affichés dans l'en-tête
- Template : bouton "Comparer" dans detail
- Template : colonne checkbox et bouton "Comparer" dans liste
- Permissions : Lecteur peut comparer (view_puits requis)
- Formulaire d'ajout : dropdown exclut puits déjà sélectionnés
"""

import pytest

from tests.conftest import connecter
from django.test import Client
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits
from apps.puits.views import _construire_lignes_comparaison


# ─────────────────────────── Fixtures ────────────────────────────────────────

def _creer_puits(nom, **kwargs):
    return Puits.objects.create(nom=nom, **kwargs)


def _authentifier(client, utilisateur):
    connecter(client, utilisateur)
    session = client.session
    session["_2fa_verifie"] = True
    session.save()


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="cmp_admin", email="cmp_admin@test.ci",
        password="TestPass123!", role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="cmp_lecteur", email="cmp_lecteur@test.ci",
        password="TestPass123!", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_a(db):
    return _creer_puits("COMP-A")


@pytest.fixture
def puits_b(db):
    return _creer_puits("COMP-B")


@pytest.fixture
def puits_c(db):
    return _creer_puits("COMP-C")


@pytest.fixture
def puits_d(db):
    return _creer_puits("COMP-D")


@pytest.fixture
def puits_e(db):
    return _creer_puits("COMP-E")


# ─────────────────────────── Accès / permissions ──────────────────────────────

@pytest.mark.django_db
class TestAccesVueComparer:

    def test_anonyme_redirige(self, puits_a, puits_b):
        client = Client()
        url = reverse("puits:comparer")
        resp = client.get(url, {"puits": f"{puits_a.pk},{puits_b.pk}"})
        assert resp.status_code == 302
        assert "/connexion/" in resp["Location"] or "/accounts/login/" in resp["Location"]

    def test_lecteur_peut_acceder(self, lecteur, puits_a, puits_b):
        client = Client()
        _authentifier(client, lecteur)
        url = reverse("puits:comparer")
        resp = client.get(url, {"puits": f"{puits_a.pk},{puits_b.pk}"})
        assert resp.status_code == 200

    def test_admin_peut_acceder(self, admin, puits_a, puits_b):
        client = Client()
        _authentifier(client, admin)
        url = reverse("puits:comparer")
        resp = client.get(url, {"puits": f"{puits_a.pk},{puits_b.pk}"})
        assert resp.status_code == 200


# ─────────────────────────── Validation des paramètres ────────────────────────

@pytest.mark.django_db
class TestValidationParametres:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a, puits_b, puits_c, puits_d, puits_e):
        self.client = Client()
        _authentifier(self.client, admin)
        self.puits_a = puits_a
        self.puits_b = puits_b
        self.puits_c = puits_c
        self.puits_d = puits_d
        self.puits_e = puits_e

    def _get(self, pks=""):
        return self.client.get(reverse("puits:comparer"), {"puits": pks})

    def test_sans_parametre(self):
        resp = self._get()
        assert resp.status_code == 200
        assert b"Comparer" in resp.content or b"comparer" in resp.content.lower()

    def test_un_seul_puits_erreur(self):
        resp = self._get(str(self.puits_a.pk))
        assert resp.status_code == 200
        assert b"2" in resp.content  # message "au moins 2"
        assert resp.context["erreur"]
        # La sélection partielle (1 puits) reste exposée dans le contexte —
        # c'est ce qui permet au JS d'ajout d'accumuler au lieu d'écraser la
        # sélection en cours (correction #35 bis) — mais le tableau de
        # comparaison, lui, ne doit pas se rendre.
        assert len(resp.context["puits_liste"]) == 1
        assert resp.context["pks_valides"] == [self.puits_a.pk]
        assert not resp.context["lignes"]

    def test_deux_puits_ok(self):
        resp = self._get(f"{self.puits_a.pk},{self.puits_b.pk}")
        assert resp.status_code == 200
        assert resp.context["erreur"] is None
        assert len(resp.context["puits_liste"]) == 2

    def test_trois_puits_ok(self):
        resp = self._get(f"{self.puits_a.pk},{self.puits_b.pk},{self.puits_c.pk}")
        assert resp.status_code == 200
        assert resp.context["erreur"] is None
        assert len(resp.context["puits_liste"]) == 3

    def test_quatre_puits_ok(self):
        resp = self._get(f"{self.puits_a.pk},{self.puits_b.pk},{self.puits_c.pk},{self.puits_d.pk}")
        assert resp.status_code == 200
        assert resp.context["erreur"] is None
        assert len(resp.context["puits_liste"]) == 4

    def test_cinq_puits_erreur(self):
        pks = ",".join(str(p.pk) for p in [self.puits_a, self.puits_b, self.puits_c, self.puits_d, self.puits_e])
        resp = self._get(pks)
        assert resp.status_code == 200
        assert resp.context["erreur"] is not None
        assert "4" in resp.context["erreur"]

    def test_pks_invalides(self):
        resp = self._get("abc,xyz")
        assert resp.status_code == 200
        assert resp.context["erreur"] is not None

    def test_pks_inexistants(self):
        resp = self._get("99991,99992")
        assert resp.status_code == 200
        assert resp.context["erreur"] is not None

    def test_pk_inexistant_partiel(self):
        resp = self._get(f"{self.puits_a.pk},99999")
        assert resp.status_code == 200
        assert resp.context["erreur"] is not None


# ─────────────────────────── Logique de divergence ────────────────────────────

@pytest.mark.django_db
class TestDivergence:

    def test_valeurs_identiques_non_divergentes(self, db):
        p1 = _creer_puits("DIV-1", statut="GAZ")
        p2 = _creer_puits("DIV-2", statut="GAZ")
        lignes = _construire_lignes_comparaison([p1, p2])
        ligne_statut = next(l for l in lignes if l["libelle"] == "Statut")
        assert not ligne_statut["divergent"]

    def test_valeurs_differentes_divergentes(self, db):
        p1 = _creer_puits("DIV-3", statut="GAZ")
        p2 = _creer_puits("DIV-4", statut="HUILE")
        lignes = _construire_lignes_comparaison([p1, p2])
        ligne_statut = next(l for l in lignes if l["libelle"] == "Statut")
        assert ligne_statut["divergent"]

    def test_null_vs_null_non_divergent(self, db):
        p1 = _creer_puits("DIV-5")
        p2 = _creer_puits("DIV-6")
        lignes = _construire_lignes_comparaison([p1, p2])
        ligne_statut = next(l for l in lignes if l["libelle"] == "Statut")
        assert not ligne_statut["divergent"]

    def test_null_vs_valeur_divergent(self, db):
        p1 = _creer_puits("DIV-7", statut="GAZ")
        p2 = _creer_puits("DIV-8")  # statut NULL
        lignes = _construire_lignes_comparaison([p1, p2])
        ligne_statut = next(l for l in lignes if l["libelle"] == "Statut")
        assert ligne_statut["divergent"]

    def test_toutes_lignes_presentes(self, db):
        p1 = _creer_puits("DIV-9")
        p2 = _creer_puits("DIV-10")
        lignes = _construire_lignes_comparaison([p1, p2])
        libelles = [l["libelle"] for l in lignes]
        assert "Statut" in libelles
        assert "Type" in libelles
        assert "TD (m)" in libelles
        assert "Nb forages" in libelles

    def test_nb_valeurs_par_ligne_egal_nb_puits(self, db):
        p1 = _creer_puits("DIV-11")
        p2 = _creer_puits("DIV-12")
        p3 = _creer_puits("DIV-13")
        lignes = _construire_lignes_comparaison([p1, p2, p3])
        for ligne in lignes:
            assert len(ligne["valeurs"]) == 3


# ─────────────────────────── Template ─────────────────────────────────────────

@pytest.mark.django_db
class TestTemplate:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a, puits_b):
        self.client = Client()
        _authentifier(self.client, admin)
        self.puits_a = puits_a
        self.puits_b = puits_b

    def _comparer(self, pks):
        return self.client.get(reverse("puits:comparer"), {"puits": pks})

    def test_noms_puits_dans_entete(self):
        resp = self._comparer(f"{self.puits_a.pk},{self.puits_b.pk}")
        contenu = resp.content.decode("utf-8")
        assert "COMP-A" in contenu
        assert "COMP-B" in contenu

    def test_liens_detail_dans_entete(self):
        resp = self._comparer(f"{self.puits_a.pk},{self.puits_b.pk}")
        contenu = resp.content.decode("utf-8")
        assert f"/puits/{self.puits_a.pk}/" in contenu
        assert f"/puits/{self.puits_b.pk}/" in contenu

    def test_message_erreur_affiche(self):
        resp = self._comparer(str(self.puits_a.pk))
        assert resp.status_code == 200
        assert "alert" in resp.content.decode("utf-8")

    def test_bouton_retour_present(self):
        resp = self._comparer(f"{self.puits_a.pk},{self.puits_b.pk}")
        assert b"Retour" in resp.content

    def test_dropdown_exclut_puits_selectionnes(self):
        resp = self._comparer(f"{self.puits_a.pk},{self.puits_b.pk}")
        contenu = resp.content.decode("utf-8")
        # Les puits déjà sélectionnés ne doivent pas apparaître dans le dropdown
        # (vérification simplifiée : le dropdown ne contient pas d'option pour A et B)
        # On cherche les balises <option value="pk_a"> et <option value="pk_b">
        assert f'<option value="{self.puits_a.pk}">' not in contenu
        assert f'<option value="{self.puits_b.pk}">' not in contenu

    def test_icone_divergence_affichee(self):
        p1 = _creer_puits("TMPL-1", statut="GAZ")
        p2 = _creer_puits("TMPL-2", statut="HUILE")
        resp = self.client.get(reverse("puits:comparer"), {"puits": f"{p1.pk},{p2.pk}"})
        assert "⚠" in resp.content.decode("utf-8")

    def test_etat_vide_sans_selection(self):
        resp = self.client.get(reverse("puits:comparer"))
        assert resp.status_code == 200
        contenu = resp.content.decode("utf-8")
        assert "⇄" in contenu or "S" in contenu  # message d'invite


# ─────────────────────────── Intégration liste ────────────────────────────────

@pytest.mark.django_db
class TestIntegrationListe:

    @pytest.fixture(autouse=True)
    def setup(self, admin):
        self.client = Client()
        _authentifier(self.client, admin)

    def test_bouton_comparer_present(self):
        resp = self.client.get(reverse("puits:liste"))
        assert resp.status_code == 200
        assert "Comparer" in resp.content.decode("utf-8")

    def test_checkbox_present_par_ligne(self, puits_a):
        resp = self.client.get(reverse("puits:liste"))
        assert resp.status_code == 200
        assert "chk-puits-comparer" in resp.content.decode("utf-8")


# ─────────────────────────── Intégration detail ───────────────────────────────

@pytest.mark.django_db
class TestIntegrationDetail:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a):
        self.client = Client()
        _authentifier(self.client, admin)
        self.puits = puits_a

    def test_bouton_comparer_dans_detail(self):
        resp = self.client.get(reverse("puits:detail", kwargs={"pk": self.puits.pk}))
        assert resp.status_code == 200
        assert "Comparer" in resp.content.decode("utf-8")

    def test_lien_comparer_pointe_vers_bonne_url(self):
        resp = self.client.get(reverse("puits:detail", kwargs={"pk": self.puits.pk}))
        assert resp.status_code == 200
        contenu = resp.content.decode("utf-8")
        url_attendue = f"/puits/comparer/?puits={self.puits.pk}"
        assert url_attendue in contenu
