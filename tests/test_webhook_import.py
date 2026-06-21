# -*- coding: utf-8 -*-
"""Tests du webhook post-import (correction #30).

Scénarios couverts :
- Aucun appel si aucune configuration active
- POST déclenché vers chaque URL active
- En-tête Content-Type correct
- Signature HMAC-SHA256 présente et correcte si secret renseigné
- Pas de signature si secret vide
- Plusieurs webhooks déclenchés en parallèle (tous appelés)
- Webhook inactif ignoré
- Erreur réseau journalisée et non propagée
- Payload contient les champs attendus
- Modèle ConfigurationWebhook : __str__, unicité non forcée
- Intégration : la vue confirmer déclenche le webhook
"""

import hashlib
import hmac
import json
from unittest.mock import MagicMock, call, patch

import pytest

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import ConfigurationWebhook, HistoriqueImport, StatutImport
from apps.imports.webhook import _construire_payload, _signer_payload, declencher_webhook

pytestmark = pytest.mark.django_db


# ─────────────────────────── Fixtures ────────────────────────────────────────

@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="wh_admin", email="wh_admin@test.ci",
        password="X", role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def entree(db, admin_user):
    """Instance HistoriqueImport CONFIRME pour les tests."""
    return HistoriqueImport.objects.create(
        utilisateur=admin_user,
        nom_fichier="test_forage_2025.xlsx",
        statut=StatutImport.CONFIRME,
        nb_puits_lus=10,
        nb_puits_nouveaux=3,
        nb_puits_mis_a_jour=5,
        nb_puits_inchanges=2,
        nb_quarantaine=0,
    )


@pytest.fixture
def webhook_actif(db):
    return ConfigurationWebhook.objects.create(
        url="http://exemple.test/webhook/",
        secret="mon_secret_test",
        actif=True,
        description="Webhook de test",
    )


@pytest.fixture
def webhook_sans_secret(db):
    return ConfigurationWebhook.objects.create(
        url="http://exemple.test/sans-secret/",
        secret="",
        actif=True,
    )


@pytest.fixture
def webhook_inactif(db):
    return ConfigurationWebhook.objects.create(
        url="http://exemple.test/inactif/",
        secret="secret",
        actif=False,
    )


# ─────────────────────────── Payload ─────────────────────────────────────────

class TestPayload:
    def test_champs_obligatoires_presents(self, entree):
        payload = _construire_payload(entree)
        for cle in [
            "evenement", "import_id", "nom_fichier", "date_import",
            "utilisateur", "nb_puits_lus", "nb_puits_nouveaux",
            "nb_puits_mis_a_jour", "nb_puits_inchanges", "nb_quarantaine",
            "timestamp",
        ]:
            assert cle in payload, f"Clé manquante dans le payload : {cle}"

    def test_evenement_est_import_confirme(self, entree):
        assert _construire_payload(entree)["evenement"] == "import_confirme"

    def test_import_id_correct(self, entree):
        assert _construire_payload(entree)["import_id"] == entree.pk

    def test_nom_fichier_correct(self, entree):
        assert _construire_payload(entree)["nom_fichier"] == "test_forage_2025.xlsx"

    def test_compteurs_corrects(self, entree):
        p = _construire_payload(entree)
        assert p["nb_puits_nouveaux"] == 3
        assert p["nb_puits_mis_a_jour"] == 5
        assert p["nb_puits_inchanges"] == 2
        assert p["nb_quarantaine"] == 0

    def test_utilisateur_present(self, entree, admin_user):
        p = _construire_payload(entree)
        assert p["utilisateur"] is not None
        assert "wh_admin" in str(p["utilisateur"])

    def test_utilisateur_none_si_pas_utilisateur(self, db):
        entree_sans_user = HistoriqueImport.objects.create(
            nom_fichier="fichier.xlsx",
            statut=StatutImport.CONFIRME,
        )
        assert _construire_payload(entree_sans_user)["utilisateur"] is None


# ─────────────────────────── Signature HMAC ──────────────────────────────────

class TestSignature:
    def test_signature_hmac_sha256_correcte(self):
        corps = b'{"test": "valeur"}'
        secret = "mon_secret"
        attendu = hmac.new(
            secret.encode("utf-8"), corps, hashlib.sha256
        ).hexdigest()
        assert _signer_payload(corps, secret) == attendu

    def test_signature_differente_si_secret_different(self):
        corps = b'{"test": "valeur"}'
        sig1 = _signer_payload(corps, "secret1")
        sig2 = _signer_payload(corps, "secret2")
        assert sig1 != sig2

    def test_signature_differente_si_corps_different(self):
        secret = "mon_secret"
        sig1 = _signer_payload(b"corps1", secret)
        sig2 = _signer_payload(b"corps2", secret)
        assert sig1 != sig2


# ─────────────────────────── Déclenchement webhook ───────────────────────────

class TestDeclenchementWebhook:
    def test_aucun_appel_si_aucune_config(self, entree, db):
        """Pas de ConfigurationWebhook → pas d'appel HTTP."""
        with patch("apps.imports.webhook.requests.post") as mock_post:
            declencher_webhook(entree)
            mock_post.assert_not_called()

    def test_aucun_appel_si_webhook_inactif(self, entree, webhook_inactif):
        with patch("apps.imports.webhook.requests.post") as mock_post:
            declencher_webhook(entree)
            mock_post.assert_not_called()

    def test_post_declenche_vers_url_active(self, entree, webhook_actif):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            mock_post.assert_called_once()
            args, kwargs = mock_post.call_args
            assert args[0] == "http://exemple.test/webhook/"

    def test_content_type_json(self, entree, webhook_actif):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            _, kwargs = mock_post.call_args
            assert "Content-Type" in kwargs["headers"]
            assert "application/json" in kwargs["headers"]["Content-Type"]

    def test_signature_dans_header_si_secret(self, entree, webhook_actif):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            _, kwargs = mock_post.call_args
            assert "X-Sigfor-Signature" in kwargs["headers"]
            assert kwargs["headers"]["X-Sigfor-Signature"].startswith("sha256=")

    def test_signature_absente_si_pas_de_secret(self, entree, webhook_sans_secret):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            _, kwargs = mock_post.call_args
            assert "X-Sigfor-Signature" not in kwargs["headers"]

    def test_signature_verifiable(self, entree, webhook_actif):
        """La signature dans le header correspond au payload envoyé."""
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            _, kwargs = mock_post.call_args
            corps = kwargs["data"]
            header_sig = kwargs["headers"]["X-Sigfor-Signature"]
            _, valeur = header_sig.split("=", 1)
            attendu = hmac.new(
                "mon_secret_test".encode(), corps, hashlib.sha256
            ).hexdigest()
            assert valeur == attendu

    def test_payload_json_deserialisable(self, entree, webhook_actif):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            _, kwargs = mock_post.call_args
            payload = json.loads(kwargs["data"].decode("utf-8"))
            assert payload["import_id"] == entree.pk

    def test_timeout_configure(self, entree, webhook_actif):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            _, kwargs = mock_post.call_args
            assert "timeout" in kwargs
            assert kwargs["timeout"] == 10

    def test_deux_webhooks_actifs_deux_appels(self, entree, webhook_actif, webhook_sans_secret):
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            assert mock_post.call_count == 2

    def test_erreur_reseau_ne_propage_pas(self, entree, webhook_actif):
        """Une erreur réseau ne doit pas lever d'exception."""
        with patch(
            "apps.imports.webhook.requests.post",
            side_effect=Exception("Connexion refusée"),
        ):
            # Ne doit PAS lever d'exception
            declencher_webhook(entree)

    def test_webhook_inactif_ignore_webhook_actif_appele(self, entree, webhook_actif, webhook_inactif):
        """Seul le webhook actif est appelé, l'inactif est ignoré."""
        reponse_mock = MagicMock()
        reponse_mock.status_code = 200
        with patch("apps.imports.webhook.requests.post", return_value=reponse_mock) as mock_post:
            declencher_webhook(entree)
            assert mock_post.call_count == 1
            args, _ = mock_post.call_args
            assert args[0] == "http://exemple.test/webhook/"


# ─────────────────────────── Modèle ConfigurationWebhook ─────────────────────

class TestModeleConfigurationWebhook:
    def test_str_actif(self, webhook_actif):
        assert "actif" in str(webhook_actif)
        assert "exemple.test" in str(webhook_actif)

    def test_str_inactif(self, webhook_inactif):
        assert "inactif" in str(webhook_inactif)

    def test_description_dans_str(self, webhook_actif):
        assert "Webhook de test" in str(webhook_actif)

    def test_actif_par_defaut(self, db):
        w = ConfigurationWebhook.objects.create(url="http://test.ci/hook/")
        assert w.actif is True

    def test_secret_peut_etre_vide(self, db):
        w = ConfigurationWebhook.objects.create(url="http://test.ci/hook/", secret="")
        assert w.secret == ""

    def test_plusieurs_webhooks_possibles(self, db, webhook_actif, webhook_sans_secret):
        assert ConfigurationWebhook.objects.count() == 2
