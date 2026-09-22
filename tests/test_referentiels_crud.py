# -*- coding: utf-8 -*-
"""Tests CRUD des référentiels SIGFOR (4.1.1.1).

Couvre : liste, créer, modifier, basculer_actif pour chaque type de
référentiel, avec vérification des permissions par rôle.
"""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="admin_ref",
        email="admin_ref@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_ref",
        email="gest_ref@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_ref",
        email="lect_ref@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def bloc(db):
    return Bloc.objects.create(code="CI-701", zone="OFFSHORE")


@pytest.fixture
def operateur(db):
    return Operateur.objects.create(nom="PETROCI_TEST")


@pytest.fixture
def contracteur(db):
    return Contracteur.objects.create(nom="FORACO_TEST")


@pytest.fixture
def rig(db):
    return Rig.objects.create(nom="RIG_TEST_4", type_rig="Jack-up")


@pytest.fixture
def formation(db):
    return Formation.objects.create(nom="FORMATION_TEST_4")


# ---------------------------------------------------------------------------
# Paramétrage commun
# ---------------------------------------------------------------------------

TYPES_REFS = [
    ("blocs", "CI-702", {"code": "CI-702", "zone": "ONSHORE", "actif": True}),
    ("operateurs", "OP_CRUD_TEST", {"nom": "OP_CRUD_TEST", "actif": True}),
    ("contracteurs", "CTR_CRUD_TEST", {"nom": "CTR_CRUD_TEST", "actif": True}),
    (
        "rigs",
        "RIG_CRUD_TEST",
        {"nom": "RIG_CRUD_TEST", "type_rig": "Semi-sub", "actif": True},
    ),
    ("formations", "FORM_CRUD_TEST", {"nom": "FORM_CRUD_TEST", "actif": True}),
]


# ---------------------------------------------------------------------------
# Accès à la liste
# ---------------------------------------------------------------------------


class TestAccesListe:
    @pytest.mark.django_db
    def test_lecteur_peut_voir_blocs(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(reverse("referentiels:liste", kwargs={"type_ref": "blocs"}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(reverse("referentiels:liste", kwargs={"type_ref": "blocs"}))
        assert r.status_code == 302
        assert "/comptes/connexion/" in r.url

    @pytest.mark.parametrize("type_ref,_,__", TYPES_REFS)
    @pytest.mark.django_db
    def test_admin_peut_voir_tous(self, client, admin, type_ref, _, __):
        connecter(client, admin)
        r = client.get(reverse("referentiels:liste", kwargs={"type_ref": type_ref}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_type_inconnu_404(self, client, admin):
        connecter(client, admin)
        r = client.get(reverse("referentiels:liste", kwargs={"type_ref": "inexistant"}))
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_filtre_recherche(self, client, lecteur, bloc):
        connecter(client, lecteur)
        r = client.get(
            reverse("referentiels:liste", kwargs={"type_ref": "blocs"}), {"q": "CI-701"}
        )
        assert r.status_code == 200
        assert b"CI-701" in r.content

    @pytest.mark.django_db
    def test_inactif_masque_par_defaut(self, client, lecteur, db):
        Bloc.objects.create(code="CI-799", zone="ONSHORE", actif=False)
        connecter(client, lecteur)
        r = client.get(reverse("referentiels:liste", kwargs={"type_ref": "blocs"}))
        assert b"CI-799" not in r.content

    @pytest.mark.django_db
    def test_inactif_visible_avec_filtre(self, client, admin, db):
        Bloc.objects.create(code="CI-800", zone="ONSHORE", actif=False)
        connecter(client, admin)
        r = client.get(
            reverse("referentiels:liste", kwargs={"type_ref": "blocs"}),
            {"inactifs": "1", "q": "CI-800"},
        )
        assert b"CI-800" in r.content


# ---------------------------------------------------------------------------
# Création
# ---------------------------------------------------------------------------


class TestCreer:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_creer(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(reverse("referentiels:creer", kwargs={"type_ref": "blocs"}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_peut_creer_bloc(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.post(
            reverse("referentiels:creer", kwargs={"type_ref": "blocs"}),
            {"code": "CI-750", "zone": "OFFSHORE", "actif": True},
        )
        assert r.status_code == 302
        assert Bloc.objects.filter(code="CI-750").exists()

    @pytest.mark.parametrize("type_ref,label,data", TYPES_REFS)
    @pytest.mark.django_db
    def test_admin_peut_creer_tous_types(self, client, admin, type_ref, label, data):
        connecter(client, admin)
        r = client.post(
            reverse("referentiels:creer", kwargs={"type_ref": type_ref}), data
        )
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_code_bloc_invalide_rejete(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.post(
            reverse("referentiels:creer", kwargs={"type_ref": "blocs"}),
            {"code": "MAUVAIS_FORMAT", "actif": True},
        )
        assert r.status_code == 200
        assert not Bloc.objects.filter(code="MAUVAIS_FORMAT").exists()

    @pytest.mark.django_db
    def test_doublon_rejete(self, client, gestionnaire, bloc):
        connecter(client, gestionnaire)
        r = client.post(
            reverse("referentiels:creer", kwargs={"type_ref": "blocs"}),
            {"code": "CI-701", "zone": "ONSHORE", "actif": True},
        )
        assert r.status_code == 200
        assert Bloc.objects.filter(code="CI-701").count() == 1

    @pytest.mark.django_db
    def test_get_formulaire_creer(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(reverse("referentiels:creer", kwargs={"type_ref": "operateurs"}))
        assert r.status_code == 200
        assert b"Cr" in r.content


# ---------------------------------------------------------------------------
# Modification
# ---------------------------------------------------------------------------


class TestModifier:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_modifier(self, client, lecteur, bloc):
        connecter(client, lecteur)
        r = client.get(
            reverse(
                "referentiels:modifier", kwargs={"type_ref": "blocs", "pk": bloc.pk}
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_peut_modifier(self, client, gestionnaire, operateur):
        connecter(client, gestionnaire)
        r = client.post(
            reverse(
                "referentiels:modifier",
                kwargs={"type_ref": "operateurs", "pk": operateur.pk},
            ),
            {"nom": "PETROCI_MODIFIE", "actif": True},
        )
        assert r.status_code == 302
        operateur.refresh_from_db()
        assert operateur.nom == "PETROCI_MODIFIE"

    @pytest.mark.django_db
    def test_modifier_inexistant_404(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(
            reverse("referentiels:modifier", kwargs={"type_ref": "blocs", "pk": 99999})
        )
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_get_formulaire_modifier(self, client, gestionnaire, rig):
        connecter(client, gestionnaire)
        r = client.get(
            reverse("referentiels:modifier", kwargs={"type_ref": "rigs", "pk": rig.pk})
        )
        assert r.status_code == 200
        assert "RIG_TEST_4".encode() in r.content


# ---------------------------------------------------------------------------
# Basculement actif/inactif
# ---------------------------------------------------------------------------


class TestBasculerActif:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_desactiver(self, client, lecteur, bloc):
        connecter(client, lecteur)
        r = client.post(
            reverse(
                "referentiels:basculer_actif",
                kwargs={"type_ref": "blocs", "pk": bloc.pk},
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_ne_peut_pas_desactiver(self, client, gestionnaire, bloc):
        connecter(client, gestionnaire)
        r = client.post(
            reverse(
                "referentiels:basculer_actif",
                kwargs={"type_ref": "blocs", "pk": bloc.pk},
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_admin_peut_desactiver(self, client, admin, bloc):
        connecter(client, admin)
        r = client.post(
            reverse(
                "referentiels:basculer_actif",
                kwargs={"type_ref": "blocs", "pk": bloc.pk},
            )
        )
        assert r.status_code == 302
        bloc.refresh_from_db()
        assert bloc.actif is False

    @pytest.mark.django_db
    def test_admin_peut_reactiver(self, client, admin, db):
        b = Bloc.objects.create(code="CI-810", zone="ONSHORE", actif=False)
        connecter(client, admin)
        r = client.post(
            reverse(
                "referentiels:basculer_actif", kwargs={"type_ref": "blocs", "pk": b.pk}
            )
        )
        assert r.status_code == 302
        b.refresh_from_db()
        assert b.actif is True

    @pytest.mark.django_db
    def test_get_refuse(self, client, admin, bloc):
        """La désactivation ne doit pas être accessible en GET."""
        connecter(client, admin)
        r = client.get(
            reverse(
                "referentiels:basculer_actif",
                kwargs={"type_ref": "blocs", "pk": bloc.pk},
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_journal_audit_enregistre(self, client, admin, formation):
        """La désactivation via basculer_actif crée une entrée d'historique."""
        connecter(client, admin)
        client.post(
            reverse(
                "referentiels:basculer_actif",
                kwargs={"type_ref": "formations", "pk": formation.pk},
            )
        )
        formation.refresh_from_db()
        historique = formation.history.order_by("-history_date").first()
        assert historique is not None
        assert historique.history_type == "~"
