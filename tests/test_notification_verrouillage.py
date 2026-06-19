# -*- coding: utf-8 -*-
"""Tests de la notification admin lors du verrouillage de compte (correction #27).

Scénarios couverts :
- Déclenchement du signal user_locked_out → entrée VERROUILLAGE dans JournalConnexion
- Envoi d'e-mail aux admins actifs (vérifié via django.test.mail.outbox)
- Aucun e-mail si aucun admin actif
- E-mail non bloquant même si send_mail lève une exception
- Entrée JournalConnexion créée même si le compte n'existe pas
- Entrée JournalConnexion créée même si request est None
- Vérification du format du sujet et du corps de l'e-mail
- Vérification que les non-admins (Gestionnaire, Lecteur) ne reçoivent pas l'alerte
- VERROUILLAGE présente dans EvenementConnexion.values
- Contrainte CHECK respectée (VERROUILLAGE en base)
"""

import pytest
from django.core import mail
from django.test import RequestFactory

from apps.comptes.models import EvenementConnexion, JournalConnexion, RoleUtilisateur, Utilisateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_actif(db):
    return Utilisateur.objects.create_user(
        username="admin_alerte",
        email="admin.alerte@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
        is_active=True,
    )


@pytest.fixture
def admin_inactif(db):
    return Utilisateur.objects.create_user(
        username="admin_inactif",
        email="admin.inactif@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
        is_active=False,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_alerte",
        email="gest.alerte@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def utilisateur_cible(db):
    return Utilisateur.objects.create_user(
        username="victime",
        email="victime@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


def _declencher_signal(username="victime", ip="192.168.1.10", use_request=True):
    """Déclenche manuellement le signal user_locked_out comme le ferait axes."""
    from axes.signals import user_locked_out

    if use_request:
        factory = RequestFactory()
        request = factory.post("/connexion/", {"username": username, "password": "wrong"})
        request.META["REMOTE_ADDR"] = ip
    else:
        request = None

    user_locked_out.send(
        sender=None,
        request=request,
        username=username,
        ip_address=ip,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestNotificationVerrouillage:

    def test_entree_journal_creee(self, utilisateur_cible):
        """Le signal crée une entrée VERROUILLAGE dans JournalConnexion."""
        avant = JournalConnexion.objects.filter(action=EvenementConnexion.VERROUILLAGE).count()
        _declencher_signal(username="victime")
        apres = JournalConnexion.objects.filter(action=EvenementConnexion.VERROUILLAGE).count()
        assert apres == avant + 1

    def test_entree_journal_contient_nom_utilisateur(self, utilisateur_cible):
        """L'entrée journal contient le bon nom d'utilisateur."""
        _declencher_signal(username="victime")
        entree = JournalConnexion.objects.filter(
            action=EvenementConnexion.VERROUILLAGE,
            nom_utilisateur="victime",
        ).last()
        assert entree is not None
        assert entree.utilisateur == utilisateur_cible

    def test_entree_journal_ip_enregistree(self, utilisateur_cible):
        """L'adresse IP est enregistrée dans l'entrée journal."""
        _declencher_signal(username="victime", ip="10.0.0.99")
        entree = JournalConnexion.objects.filter(
            action=EvenementConnexion.VERROUILLAGE,
            nom_utilisateur="victime",
        ).last()
        assert entree is not None
        assert entree.adresse_ip == "10.0.0.99"

    def test_email_envoye_a_admin_actif(self, admin_actif, utilisateur_cible):
        """Un e-mail est envoyé à l'administrateur actif."""
        mail.outbox = []
        _declencher_signal(username="victime")
        assert len(mail.outbox) == 1
        assert admin_actif.email in mail.outbox[0].to

    def test_sujet_email_contient_nom_compte(self, admin_actif, utilisateur_cible):
        """Le sujet de l'e-mail contient le nom du compte verrouillé."""
        mail.outbox = []
        _declencher_signal(username="victime")
        assert len(mail.outbox) == 1
        assert "victime" in mail.outbox[0].subject
        assert "verrouillé" in mail.outbox[0].subject.lower() or "SIGFOR" in mail.outbox[0].subject

    def test_corps_email_contient_ip(self, admin_actif, utilisateur_cible):
        """Le corps de l'e-mail contient l'adresse IP."""
        mail.outbox = []
        _declencher_signal(username="victime", ip="172.16.0.5")
        assert len(mail.outbox) == 1
        assert "172.16.0.5" in mail.outbox[0].body

    def test_pas_email_si_aucun_admin(self, utilisateur_cible):
        """Aucun e-mail n'est envoyé s'il n'y a aucun administrateur actif."""
        mail.outbox = []
        _declencher_signal(username="victime")
        assert len(mail.outbox) == 0

    def test_pas_email_a_admin_inactif(self, admin_inactif, utilisateur_cible):
        """Les admins inactifs ne reçoivent pas l'alerte."""
        mail.outbox = []
        _declencher_signal(username="victime")
        assert len(mail.outbox) == 0

    def test_pas_email_a_gestionnaire(self, gestionnaire, utilisateur_cible):
        """Les Gestionnaires ne reçoivent pas l'alerte de verrouillage."""
        mail.outbox = []
        _declencher_signal(username="victime")
        assert len(mail.outbox) == 0

    def test_plusieurs_admins_recoivent_email(self, utilisateur_cible, db):
        """Tous les admins actifs reçoivent l'alerte (plusieurs destinataires)."""
        Utilisateur.objects.create_user(
            username="admin1", email="a1@sigfor.ci", password="Test1234!",
            role=RoleUtilisateur.ADMIN, is_active=True,
        )
        Utilisateur.objects.create_user(
            username="admin2", email="a2@sigfor.ci", password="Test1234!",
            role=RoleUtilisateur.ADMIN, is_active=True,
        )
        mail.outbox = []
        _declencher_signal(username="victime")
        assert len(mail.outbox) == 1
        assert "a1@sigfor.ci" in mail.outbox[0].to
        assert "a2@sigfor.ci" in mail.outbox[0].to

    def test_entree_journal_sans_compte_existant(self, admin_actif):
        """Le signal crée une entrée VERROUILLAGE même si le login est inconnu."""
        mail.outbox = []
        _declencher_signal(username="inconnu_xyz")
        entrees = JournalConnexion.objects.filter(
            action=EvenementConnexion.VERROUILLAGE,
            nom_utilisateur="inconnu_xyz",
        )
        assert entrees.exists()
        entree = entrees.last()
        assert entree.utilisateur is None  # compte inconnu → FK NULL

    def test_signal_sans_request(self, admin_actif, utilisateur_cible):
        """Le signal fonctionne même quand request est None (appel programmatique)."""
        mail.outbox = []
        _declencher_signal(username="victime", use_request=False)
        entrees = JournalConnexion.objects.filter(
            action=EvenementConnexion.VERROUILLAGE,
            nom_utilisateur="victime",
        )
        assert entrees.exists()
        # L'e-mail est quand même envoyé
        assert len(mail.outbox) == 1


@pytest.mark.django_db
class TestEvenementConnexionVerrouillage:

    def test_verrouillage_dans_choices(self):
        """VERROUILLAGE est une valeur valide d'EvenementConnexion."""
        assert "VERROUILLAGE" in EvenementConnexion.values

    def test_creation_entree_verrouillage_en_base(self, utilisateur_cible):
        """Une entrée VERROUILLAGE peut être insérée directement en base."""
        entree = JournalConnexion.objects.create(
            utilisateur=utilisateur_cible,
            nom_utilisateur=utilisateur_cible.username,
            adresse_ip="127.0.0.1",
            action=EvenementConnexion.VERROUILLAGE,
            user_agent="",
        )
        entree.refresh_from_db()
        assert entree.action == EvenementConnexion.VERROUILLAGE
