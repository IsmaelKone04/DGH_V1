# -*- coding: utf-8 -*-
"""Tests de la notification email après import terminé — correction #22.

Couvre :
- Email envoyé aux admins actifs après import confirmé
- Sujet et corps du message
- Aucun admin actif → aucun envoi
- Admin sans email → filtré
- Erreur SMTP → import non annulé
- Vue confirmer() déclenche bien la notification
"""

import pytest

from tests.conftest import connecter
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from unittest.mock import patch, MagicMock

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport, StatutImport
from apps.imports.notifications import notifier_import_termine


LOCMEM_EMAIL = override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@sigfor.ci",
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_notif(db):
    return Utilisateur.objects.create_user(
        username="admin_notif",
        email="admin_notif@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
        is_active=True,
    )


@pytest.fixture
def admin_sans_email(db):
    return Utilisateur.objects.create_user(
        username="admin_sans_email",
        email="",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
        is_active=True,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_notif",
        email="gest@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
        is_active=True,
    )


@pytest.fixture
def entree_confirme(db, admin_notif):
    """Entrée import confirmée — l'admin_notif est l'utilisateur (et sera notifié)."""
    return HistoriqueImport.objects.create(
        nom_fichier="forage_2025.xlsx",
        statut=StatutImport.CONFIRME,
        utilisateur=admin_notif,
        nb_puits_lus=10,
        nb_puits_nouveaux=3,
        nb_puits_mis_a_jour=5,
        nb_puits_inchanges=2,
        nb_quarantaine=1,
        rapport_json={"nb_lus": 10, "feuilles_importees": None},
    )


@pytest.fixture
def entree_sans_admin(db):
    """Entrée import confirmée sans utilisateur associé (aucun admin créé)."""
    return HistoriqueImport.objects.create(
        nom_fichier="forage_sans_admin.xlsx",
        statut=StatutImport.CONFIRME,
        utilisateur=None,
        nb_puits_lus=5,
        nb_puits_nouveaux=1,
        nb_puits_mis_a_jour=2,
        nb_puits_inchanges=2,
        nb_quarantaine=0,
        rapport_json={"nb_lus": 5, "feuilles_importees": None},
    )


# ---------------------------------------------------------------------------
# Tests : notifier_import_termine()
# ---------------------------------------------------------------------------

class TestNotifierImportTermine:

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_email_envoye_a_admin_actif(self, admin_notif, entree_confirme):
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        assert len(mail.outbox) == 1
        assert admin_notif.email in mail.outbox[0].to

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_sujet_contient_nom_fichier(self, admin_notif, entree_confirme):
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        assert "forage_2025.xlsx" in mail.outbox[0].subject

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_corps_contient_compteurs(self, admin_notif, entree_confirme):
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        corps = mail.outbox[0].body
        assert "10" in corps   # nb_lus
        assert "3" in corps    # nb_nouveaux
        assert "5" in corps    # nb_mis_a_jour

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_corps_contient_nom_fichier(self, admin_notif, entree_confirme):
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        assert "forage_2025.xlsx" in mail.outbox[0].body

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_aucun_admin_actif_aucun_envoi(self, entree_sans_admin):
        """Aucun admin actif avec email → aucun mail envoyé."""
        mail.outbox.clear()
        notifier_import_termine(entree_sans_admin)
        assert len(mail.outbox) == 0

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_admin_sans_email_filtre(self, admin_sans_email, entree_sans_admin):
        """Admin actif sans email → non inclus dans les destinataires → aucun envoi."""
        mail.outbox.clear()
        notifier_import_termine(entree_sans_admin)
        assert len(mail.outbox) == 0

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_gestionnaire_non_notifie(self, gestionnaire, entree_sans_admin):
        """Gestionnaire actif avec email → non notifié (réservé aux admins)."""
        mail.outbox.clear()
        notifier_import_termine(entree_sans_admin)
        assert len(mail.outbox) == 0

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_plusieurs_admins_tous_notifies(self, db, entree_confirme):
        """Plusieurs admins actifs → tous reçoivent l'email."""
        admin1 = Utilisateur.objects.create_user(
            username="a1", email="a1@sigfor.ci", password="T1234!",
            role=RoleUtilisateur.ADMIN, is_active=True,
        )
        admin2 = Utilisateur.objects.create_user(
            username="a2", email="a2@sigfor.ci", password="T1234!",
            role=RoleUtilisateur.ADMIN, is_active=True,
        )
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        assert len(mail.outbox) == 1
        assert admin1.email in mail.outbox[0].to
        assert admin2.email in mail.outbox[0].to

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_admin_inactif_non_notifie(self, db, entree_sans_admin):
        """Admin inactif (is_active=False) → non notifié."""
        Utilisateur.objects.create_user(
            username="admin_inactif", email="inactif@sigfor.ci", password="T1234!",
            role=RoleUtilisateur.ADMIN, is_active=False,
        )
        mail.outbox.clear()
        notifier_import_termine(entree_sans_admin)
        assert len(mail.outbox) == 0

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_erreur_smtp_ne_plante_pas(self, admin_notif, entree_confirme):
        """Un échec d'envoi SMTP ne lève pas d'exception (import déjà confirmé)."""
        with patch("apps.imports.notifications.send_mail", side_effect=Exception("SMTP down")):
            # Ne doit pas lever d'exception
            notifier_import_termine(entree_confirme)

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_corps_mentionne_quarantaine_si_presente(self, admin_notif, entree_confirme):
        """Si nb_quarantaine > 0, le corps signale la présence de lignes en quarantaine."""
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        assert "quarantaine" in mail.outbox[0].body.lower()

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_feuilles_importees_dans_corps(self, admin_notif, db):
        """Feuilles_importees dans rapport_json → mentionnées dans le corps."""
        entree = HistoriqueImport.objects.create(
            nom_fichier="partiel.xlsx",
            statut=StatutImport.CONFIRME,
            utilisateur=admin_notif,
            nb_puits_lus=5,
            nb_puits_nouveaux=2,
            nb_puits_mis_a_jour=1,
            nb_puits_inchanges=2,
            nb_quarantaine=0,
            rapport_json={"nb_lus": 5, "feuilles_importees": ["Puits Chrono"]},
        )
        mail.outbox.clear()
        notifier_import_termine(entree)
        assert "Puits Chrono" in mail.outbox[0].body

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_expediteur_correct(self, admin_notif, entree_confirme):
        """L'expéditeur doit être DEFAULT_FROM_EMAIL."""
        mail.outbox.clear()
        notifier_import_termine(entree_confirme)
        assert mail.outbox[0].from_email == "noreply@sigfor.ci"


# ---------------------------------------------------------------------------
# Test : vue confirmer() déclenche la notification
# ---------------------------------------------------------------------------

class TestVueConfirmerNotification:

    @LOCMEM_EMAIL
    @pytest.mark.django_db
    def test_confirmer_envoie_notification(self, client, admin_notif, db):
        """Après confirmation réussie, la vue confirmer() envoie un email."""
        import io, openpyxl
        from etl.extraction import (
            FEUILLE_CHRONO, FEUILLE_1956, FEUILLE_PAR_BLOCS, FEUILLE_DOC_2011
        )

        # Créer un fichier temporaire minimal
        import os
        from django.conf import settings
        dossier = os.path.join(settings.MEDIA_ROOT, "imports_tmp")
        os.makedirs(dossier, exist_ok=True)
        chemin_tmp = os.path.join(dossier, "test_notif_confirmer.xlsx")
        wb = openpyxl.Workbook()
        wb.active.title = FEUILLE_CHRONO
        for f in [FEUILLE_1956, FEUILLE_PAR_BLOCS, FEUILLE_DOC_2011]:
            wb.create_sheet(f)
        wb.save(chemin_tmp)

        # Créer l'entrée HistoriqueImport en DRY_RUN
        entree = HistoriqueImport.objects.create(
            nom_fichier="test_notif_confirmer.xlsx",
            statut=StatutImport.DRY_RUN,
            utilisateur=admin_notif,
            nb_puits_lus=0,
            nb_puits_nouveaux=0,
            nb_puits_mis_a_jour=0,
            nb_puits_inchanges=0,
            nb_quarantaine=0,
            rapport_json={"nb_lus": 0, "feuilles_importees": None},
        )

        connecter(client, admin_notif)
        session = client.session
        session[f"import_{entree.pk}_chemin"] = chemin_tmp
        session[f"import_{entree.pk}_feuilles"] = None
        session.save()

        rapport_mock = {
            "nb_lus": 0, "nb_nouveaux": 0, "nb_mis_a_jour": 0,
            "nb_inchanges": 0, "nb_quarantaine": 0,
            "quarantaine_details": [], "feuilles_importees": None,
        }

        mail.outbox.clear()
        with patch("apps.imports.views.executer_import_confirme", return_value=rapport_mock):
            response = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))

        # La notification doit avoir été envoyée à l'admin
        assert len(mail.outbox) == 1
        assert admin_notif.email in mail.outbox[0].to
