# -*- coding: utf-8 -*-
"""
Matrice de permissions rôle × action — sous-tâche 7.1.1.2.

Chaque combinaison (endpoint, méthode HTTP, rôle) est testée unitairement
pour vérifier le code HTTP attendu : 200/201/204 si autorisé, 403 si refusé.
"""
import pytest
from rest_framework.test import APIClient

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits
from apps.referentiels.models import Bloc, Operateur

pytestmark = pytest.mark.django_db


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="mat_lecteur", password="X", email="mat_lecteur@test.ci",
        role=RoleUtilisateur.LECTEUR,
    )

@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="mat_gest", password="X", email="mat_gest@test.ci",
        role=RoleUtilisateur.GESTIONNAIRE,
    )

@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="mat_admin", password="X", email="mat_admin@test.ci",
        role=RoleUtilisateur.ADMIN,
    )

@pytest.fixture
def bloc(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-200", defaults={"zone": "OFFSHORE"})
    return obj

@pytest.fixture
def operateur(db):
    obj, _ = Operateur.objects.get_or_create(
        nom="MatOp", defaults={"pays": "CI", "actif": True}
    )
    return obj

@pytest.fixture
def puits(db, bloc):
    p, _ = Puits.objects.get_or_create(
        nom="MAT-1",
        defaults={
            "bloc": bloc,
            "statut": "SEC",
            "type_puits": "EXPLORATION",
            "environnement": "OFFSHORE",
        },
    )
    return p

@pytest.fixture
def puits_supprime(db, bloc):
    p, created = Puits.objects.get_or_create(
        nom="MAT-SUPP-1",
        defaults={
            "bloc": bloc,
            "statut": "SEC",
            "type_puits": "EXPLORATION",
            "environnement": "OFFSHORE",
            "est_supprime": True,
        },
    )
    if not p.est_supprime:
        p.est_supprime = True
        p.save(update_fields=["est_supprime"])
    return p


def client_pour(user=None):
    c = APIClient()
    if user:
        c.force_authenticate(user=user)
    return c


# ─── Lecture — tous rôles autorisés, anonyme refusé ─────────────────────────

class TestLectureEndpoints:
    """GET sur les endpoints de liste/détail : autorisé pour tout utilisateur connecté."""

    @pytest.mark.parametrize("url", [
        "/api/puits/",
        "/api/forages/",
        "/api/blocs/",
        "/api/operateurs/",
        "/api/contracteurs/",
        "/api/rigs/",
        "/api/formations/",
        "/api/statistiques/",
        "/api/recherche/",
    ])
    def test_lecteur_peut_lire(self, lecteur, url):
        r = client_pour(lecteur).get(url)
        assert r.status_code == 200, f"LECTEUR refusé sur {url} : {r.status_code}"

    @pytest.mark.parametrize("url", [
        "/api/puits/",
        "/api/forages/",
        "/api/blocs/",
        "/api/statistiques/",
    ])
    def test_gestionnaire_peut_lire(self, gestionnaire, url):
        r = client_pour(gestionnaire).get(url)
        assert r.status_code == 200

    @pytest.mark.parametrize("url", [
        "/api/puits/",
        "/api/forages/",
        "/api/blocs/",
        "/api/statistiques/",
    ])
    def test_admin_peut_lire(self, admin, url):
        r = client_pour(admin).get(url)
        assert r.status_code == 200

    @pytest.mark.parametrize("url", [
        "/api/puits/",
        "/api/forages/",
        "/api/blocs/",
        "/api/statistiques/",
        "/api/recherche/",
    ])
    def test_anonyme_refuse_lecture(self, url):
        r = client_pour().get(url)
        assert r.status_code in (401, 403), f"Anonyme accepté sur {url}"


# ─── Détail puits ─────────────────────────────────────────────────────────────

class TestDetailPuits:
    def test_lecteur_peut_voir_detail(self, lecteur, puits):
        r = client_pour(lecteur).get(f"/api/puits/{puits.pk}/")
        assert r.status_code == 200

    def test_gestionnaire_peut_voir_detail(self, gestionnaire, puits):
        r = client_pour(gestionnaire).get(f"/api/puits/{puits.pk}/")
        assert r.status_code == 200

    def test_admin_peut_voir_detail(self, admin, puits):
        r = client_pour(admin).get(f"/api/puits/{puits.pk}/")
        assert r.status_code == 200

    def test_anonyme_refuse_detail(self, puits):
        r = client_pour().get(f"/api/puits/{puits.pk}/")
        assert r.status_code in (401, 403)


# ─── Création puits ──────────────────────────────────────────────────────────

PAYLOAD_PUITS = {
    "nom": "MAT-CREATE-{}",
    "statut": "SEC",
    "type_puits": "EXPLORATION",
    "environnement": "OFFSHORE",
}


class TestCreationPuits:
    def _payload(self, suffix, bloc_id):
        p = dict(PAYLOAD_PUITS)
        p["nom"] = f"MAT-C-{suffix}"
        p["bloc"] = bloc_id
        return p

    def test_lecteur_ne_peut_pas_creer(self, lecteur, bloc):
        r = client_pour(lecteur).post("/api/puits/", self._payload("L", bloc.pk), format="json")
        assert r.status_code == 403

    def test_gestionnaire_peut_creer(self, gestionnaire, bloc):
        r = client_pour(gestionnaire).post("/api/puits/", self._payload("G", bloc.pk), format="json")
        assert r.status_code == 201, r.data

    def test_admin_peut_creer(self, admin, bloc):
        r = client_pour(admin).post("/api/puits/", self._payload("A", bloc.pk), format="json")
        assert r.status_code == 201, r.data

    def test_anonyme_ne_peut_pas_creer(self, bloc):
        r = client_pour().post("/api/puits/", self._payload("X", bloc.pk), format="json")
        assert r.status_code in (401, 403)


# ─── Modification puits ──────────────────────────────────────────────────────

class TestModificationPuits:
    def test_lecteur_ne_peut_pas_modifier(self, lecteur, puits):
        r = client_pour(lecteur).patch(
            f"/api/puits/{puits.pk}/", {"statut": "GAZ"}, format="json"
        )
        assert r.status_code == 403

    def test_gestionnaire_peut_modifier(self, gestionnaire, puits):
        r = client_pour(gestionnaire).patch(
            f"/api/puits/{puits.pk}/", {"statut": "GAZ"}, format="json"
        )
        assert r.status_code == 200

    def test_admin_peut_modifier(self, admin, puits):
        r = client_pour(admin).patch(
            f"/api/puits/{puits.pk}/", {"statut": "HUILE"}, format="json"
        )
        assert r.status_code == 200

    def test_anonyme_ne_peut_pas_modifier(self, puits):
        r = client_pour().patch(
            f"/api/puits/{puits.pk}/", {"statut": "GAZ"}, format="json"
        )
        assert r.status_code in (401, 403)


# ─── Suppression logique puits ───────────────────────────────────────────────

class TestSuppressionPuits:
    def test_lecteur_ne_peut_pas_supprimer(self, lecteur, puits):
        r = client_pour(lecteur).delete(f"/api/puits/{puits.pk}/")
        assert r.status_code == 403

    def test_gestionnaire_peut_supprimer(self, gestionnaire, puits):
        r = client_pour(gestionnaire).delete(f"/api/puits/{puits.pk}/")
        assert r.status_code == 204

    def test_admin_peut_supprimer(self, admin, puits):
        # Réinitialiser est_supprime=False pour ce test
        puits.est_supprime = False
        puits.save(update_fields=["est_supprime"])
        r = client_pour(admin).delete(f"/api/puits/{puits.pk}/")
        assert r.status_code == 204

    def test_anonyme_ne_peut_pas_supprimer(self, puits):
        r = client_pour().delete(f"/api/puits/{puits.pk}/")
        assert r.status_code in (401, 403)


# ─── Restauration puits ──────────────────────────────────────────────────────

class TestRestaurationPuits:
    def test_admin_peut_restaurer(self, admin, puits_supprime):
        r = client_pour(admin).post(f"/api/puits/{puits_supprime.pk}/restaurer/")
        assert r.status_code == 200

    def test_gestionnaire_ne_peut_pas_restaurer(self, gestionnaire, puits_supprime):
        puits_supprime.est_supprime = True
        puits_supprime.save(update_fields=["est_supprime"])
        r = client_pour(gestionnaire).post(f"/api/puits/{puits_supprime.pk}/restaurer/")
        assert r.status_code == 403

    def test_lecteur_ne_peut_pas_restaurer(self, lecteur, puits_supprime):
        puits_supprime.est_supprime = True
        puits_supprime.save(update_fields=["est_supprime"])
        r = client_pour(lecteur).post(f"/api/puits/{puits_supprime.pk}/restaurer/")
        assert r.status_code == 403

    def test_anonyme_ne_peut_pas_restaurer(self, puits_supprime):
        r = client_pour().post(f"/api/puits/{puits_supprime.pk}/restaurer/")
        assert r.status_code in (401, 403)


# ─── Création forage ─────────────────────────────────────────────────────────

class TestCreationForage:
    def _payload(self, puits_id, suffix=""):
        return {
            "puits": puits_id,
            "nom_forage": f"MAT-FOR-{suffix}",
            "date_debut": "2020-01-01",
            "date_fin": "2020-06-30",
        }

    def test_lecteur_ne_peut_pas_creer_forage(self, lecteur, puits):
        r = client_pour(lecteur).post("/api/forages/", self._payload(puits.pk, "L"), format="json")
        assert r.status_code == 403

    def test_gestionnaire_peut_creer_forage(self, gestionnaire, puits):
        r = client_pour(gestionnaire).post("/api/forages/", self._payload(puits.pk, "G"), format="json")
        assert r.status_code in (201, 400)  # 400 = validation métier (pas une erreur d'auth)

    def test_admin_peut_creer_forage(self, admin, puits):
        r = client_pour(admin).post("/api/forages/", self._payload(puits.pk, "A"), format="json")
        assert r.status_code in (201, 400)

    def test_anonyme_ne_peut_pas_creer_forage(self, puits):
        r = client_pour().post("/api/forages/", self._payload(puits.pk, "X"), format="json")
        assert r.status_code in (401, 403)


# ─── Schema OpenAPI ───────────────────────────────────────────────────────────

class TestSchemaPermissions:
    def test_schema_refuse_anonyme(self):
        r = client_pour().get("/api/schema/")
        assert r.status_code in (401, 403)

    def test_swagger_refuse_anonyme(self):
        r = client_pour().get("/api/docs/")
        assert r.status_code in (401, 403)

    def test_schema_accessible_lecteur(self, lecteur):
        r = client_pour(lecteur).get("/api/schema/")
        assert r.status_code == 200

    def test_swagger_accessible_lecteur(self, lecteur):
        r = client_pour(lecteur).get("/api/docs/")
        assert r.status_code == 200


# ─── Import Excel — réservé ADMIN ────────────────────────────────────────────

class TestImportPermissions:
    def test_lecteur_ne_peut_pas_acceder_import(self, lecteur):
        r = client_pour(lecteur).get("/imports/")
        assert r.status_code in (302, 403)

    def test_gestionnaire_ne_peut_pas_acceder_import(self, gestionnaire):
        r = client_pour(gestionnaire).get("/imports/")
        assert r.status_code in (302, 403)

    def test_anonyme_redirige_vers_connexion(self):
        r = client_pour().get("/imports/")
        assert r.status_code in (302, 403)
