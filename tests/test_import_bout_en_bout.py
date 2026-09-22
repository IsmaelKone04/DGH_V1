# -*- coding: utf-8 -*-
"""Tests bout-en-bout de l'import Excel récurrent (5.1.2.2).

Scénarios couverts :
  1. Import initial   — N puits créés en base
  2. Ré-import idempotent — même données → 0 nouveau, 0 mis à jour, N inchangés
  3. Import fichier modifié — statut changé → puits mis à jour
  4. Import avec conflits → quarantaine (statut inconnu)
  5. Téléchargement rapport Excel — headers + contenu
  6. Téléchargement quarantaine Excel — feuille + entêtes
"""

import pytest

from tests.conftest import connecter
from unittest.mock import patch, MagicMock
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport, StatutImport
from apps.imports.services import executer_import_confirme
from apps.puits.models import Puits
from etl.quarantaine import Quarantaine


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _creer_admin(username):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username}@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


def _entite_puits(nom, statut="SEC", cle=None):
    """Entité puits minimale valide pour le pipeline."""
    cle = cle or nom.upper().replace(" ", "").replace("-", "")
    return {
        "cle": cle,
        "nom": nom,
        "bloc": None,
        "operateur": None,
        "statut": statut,
        "type": "EXPLORATION",
        "environnement": "ONSHORE",
        "tete": {"latitude_dd": None, "longitude_dd": None},
        "fond": {"latitude_dd": None, "longitude_dd": None},
        "kb_ft": None,
        "profondeur_eau_m": None,
        "td_ft": None,
        "td_m": None,
        "formation_td": None,
        "date_fin": None,
        "dans_pivot": True,
        "graphies_par_feuille": {},
        "lignes_excel": {"Puits Chrono": 2},
        "valeur_source": {},
    }


def _mock_transformation(puits_liste, quarantaine=None):
    t = MagicMock()
    t.puits = puits_liste
    t.forages = []
    t.quarantaine = quarantaine or Quarantaine()
    t.referentiels = {
        "blocs": set(), "operateurs": set(),
        "contracteurs": set(), "rigs": set(), "formations": set(),
    }
    return t


# ---------------------------------------------------------------------------
# 1. Import initial
# ---------------------------------------------------------------------------

class TestImportInitial:

    @pytest.mark.django_db
    def test_import_initial_cree_puits(self):
        """Premier import : N puits nouveaux apparaissent en base."""
        puits = [
            _entite_puits("INIT-1"),
            _entite_puits("INIT-2"),
            _entite_puits("INIT-3"),
        ]
        t = _mock_transformation(puits)
        with patch("apps.imports.services.transformer", return_value=t):
            rapport = executer_import_confirme("/tmp/initial.xlsx")

        assert rapport["nb_nouveaux"] == 3
        assert rapport["nb_mis_a_jour"] == 0
        assert rapport["nb_inchanges"] == 0
        assert Puits.objects.filter(nom__in=["INIT-1", "INIT-2", "INIT-3"]).count() == 3

    @pytest.mark.django_db
    def test_import_initial_compteurs_rapport(self):
        """Les compteurs du rapport correspondent aux puits créés."""
        puits = [_entite_puits("COUNT-1"), _entite_puits("COUNT-2")]
        t = _mock_transformation(puits)
        with patch("apps.imports.services.transformer", return_value=t):
            rapport = executer_import_confirme("/tmp/count.xlsx")

        assert rapport["nb_lus"] == 2
        assert rapport["nb_nouveaux"] == 2
        assert rapport["nb_quarantaine"] == 0


# ---------------------------------------------------------------------------
# 2. Ré-import idempotent
# ---------------------------------------------------------------------------

class TestReImportIdempotent:

    @pytest.mark.django_db
    def test_reimport_meme_fichier_zero_changement(self):
        """Ré-importer les mêmes données → 0 nouveau, 0 mis à jour, N inchangés."""
        puits_data = [_entite_puits("IDEMPOTENT-1"), _entite_puits("IDEMPOTENT-2")]

        # Import initial
        t1 = _mock_transformation(puits_data)
        with patch("apps.imports.services.transformer", return_value=t1):
            executer_import_confirme("/tmp/idempotent.xlsx")

        # Ré-import identique
        t2 = _mock_transformation(puits_data)
        with patch("apps.imports.services.transformer", return_value=t2):
            rapport = executer_import_confirme("/tmp/idempotent.xlsx")

        assert rapport["nb_nouveaux"] == 0
        assert rapport["nb_mis_a_jour"] == 0
        assert rapport["nb_inchanges"] == 2
        assert Puits.objects.filter(nom__in=["IDEMPOTENT-1", "IDEMPOTENT-2"]).count() == 2

    @pytest.mark.django_db
    def test_reimport_triple_idempotent(self):
        """Trois imports successifs → compteurs stables dès le 2e."""
        puits_data = [_entite_puits("TRIPLE-1")]

        for i in range(3):
            t = _mock_transformation(puits_data)
            with patch("apps.imports.services.transformer", return_value=t):
                rapport = executer_import_confirme("/tmp/triple.xlsx")
            if i == 0:
                assert rapport["nb_nouveaux"] == 1
            else:
                assert rapport["nb_nouveaux"] == 0
                assert rapport["nb_inchanges"] == 1

        assert Puits.objects.filter(nom="TRIPLE-1").count() == 1


# ---------------------------------------------------------------------------
# 3. Import fichier modifié
# ---------------------------------------------------------------------------

class TestImportFichierModifie:

    @pytest.mark.django_db
    def test_statut_modifie_detecte_comme_mis_a_jour(self):
        """Un puits dont le statut change est compté comme mis à jour."""
        puits_v1 = [_entite_puits("MODIF-1", statut="SEC")]
        t1 = _mock_transformation(puits_v1)
        with patch("apps.imports.services.transformer", return_value=t1):
            executer_import_confirme("/tmp/v1.xlsx")

        assert Puits.objects.get(nom="MODIF-1").statut == "SEC"

        puits_v2 = [_entite_puits("MODIF-1", statut="HUILE")]
        t2 = _mock_transformation(puits_v2)
        with patch("apps.imports.services.transformer", return_value=t2):
            rapport = executer_import_confirme("/tmp/v2.xlsx")

        assert rapport["nb_mis_a_jour"] == 1
        assert rapport["nb_nouveaux"] == 0
        assert Puits.objects.get(nom="MODIF-1").statut == "HUILE"

    @pytest.mark.django_db
    def test_nouveau_puits_ajoute_a_import_existant(self):
        """Un 2e import avec un puits supplémentaire crée 1 nouveau + N inchangés."""
        puits_v1 = [_entite_puits("BASE-1"), _entite_puits("BASE-2")]
        t1 = _mock_transformation(puits_v1)
        with patch("apps.imports.services.transformer", return_value=t1):
            executer_import_confirme("/tmp/base.xlsx")

        puits_v2 = puits_v1 + [_entite_puits("BASE-3")]
        t2 = _mock_transformation(puits_v2)
        with patch("apps.imports.services.transformer", return_value=t2):
            rapport = executer_import_confirme("/tmp/base_plus.xlsx")

        assert rapport["nb_nouveaux"] == 1
        assert rapport["nb_inchanges"] == 2
        assert Puits.objects.filter(nom__in=["BASE-1", "BASE-2", "BASE-3"]).count() == 3

    @pytest.mark.django_db
    def test_audit_trail_mise_a_jour(self):
        """Un puits mis à jour a le motif d'import dans son journal d'audit."""
        puits_v1 = [_entite_puits("AUDIT-MAJ-1", statut="SEC")]
        t1 = _mock_transformation(puits_v1)
        with patch("apps.imports.services.transformer", return_value=t1):
            executer_import_confirme("/tmp/v1.xlsx", historique_id=10)

        puits_v2 = [_entite_puits("AUDIT-MAJ-1", statut="GAZ")]
        t2 = _mock_transformation(puits_v2)
        with patch("apps.imports.services.transformer", return_value=t2):
            executer_import_confirme("/tmp/v2.xlsx", historique_id=20)

        puits = Puits.objects.get(nom="AUDIT-MAJ-1")
        dernier = puits.history.first()
        assert dernier.history_change_reason is not None
        assert "v2.xlsx" in dernier.history_change_reason
        assert "20" in dernier.history_change_reason


# ---------------------------------------------------------------------------
# 4. Import avec conflits → quarantaine
# ---------------------------------------------------------------------------

class TestImportAvecConflits:

    @pytest.mark.django_db
    def test_quarantaine_comptee_dans_rapport(self):
        """Des entrées de quarantaine produites par le pipeline sont comptées."""
        q = Quarantaine()
        q.ajouter(
            feuille="Puits Chrono", ligne_excel=5,
            colonne="statut", regle="R2",
            motif="statut inconnu : XXXX",
            valeur_brute="XXXX",
        )
        t = _mock_transformation([_entite_puits("QUAR-1")], quarantaine=q)
        with patch("apps.imports.services.transformer", return_value=t):
            rapport = executer_import_confirme("/tmp/conflits.xlsx")

        # Le puits valide est chargé, la quarantaine est comptée
        assert rapport["nb_nouveaux"] == 1
        assert rapport["nb_quarantaine"] >= 1

    @pytest.mark.django_db
    def test_quarantaine_details_dans_rapport(self):
        """Les détails de quarantaine sont présents dans le rapport JSON."""
        q = Quarantaine()
        q.ajouter(
            feuille="Puits Chrono", ligne_excel=7,
            colonne="statut", regle="R2",
            motif="statut inconnu : ZZZZZ",
            valeur_brute="ZZZZZ",
        )
        t = _mock_transformation([], quarantaine=q)
        with patch("apps.imports.services.transformer", return_value=t):
            rapport = executer_import_confirme("/tmp/qdetails.xlsx")

        assert len(rapport["quarantaine_details"]) >= 1
        assert rapport["quarantaine_details"][0]["regle"] == "R2"

    @pytest.mark.django_db
    def test_quarantaine_ne_bloque_pas_puits_valides(self):
        """Des puits valides sont chargés même si d'autres sont en quarantaine."""
        q = Quarantaine()
        for i in range(5):
            q.ajouter(
                feuille="Puits Chrono", ligne_excel=i + 2,
                colonne="statut", regle="R2",
                motif="statut inconnu", valeur_brute="???",
            )
        puits_valides = [_entite_puits(f"VALIDE-{i}") for i in range(3)]
        t = _mock_transformation(puits_valides, quarantaine=q)
        with patch("apps.imports.services.transformer", return_value=t):
            rapport = executer_import_confirme("/tmp/mix.xlsx")

        assert rapport["nb_nouveaux"] == 3
        assert rapport["nb_quarantaine"] == 5


# ---------------------------------------------------------------------------
# 5. Téléchargement rapport Excel
# ---------------------------------------------------------------------------

class TestTelechargerRapport:

    @pytest.mark.django_db
    def test_telecharger_rapport_retourne_xlsx(self, client, db):
        """GET telecharger_rapport → fichier xlsx avec les bons headers."""
        u = _creer_admin("adm_dl_rap")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
            nb_puits_lus=5, nb_puits_nouveaux=3, nb_puits_mis_a_jour=1,
            nb_puits_inchanges=1, nb_quarantaine=0,
            rapport_json={"mises_a_jour_details": [], "quarantaine_details": []},
        )
        r = client.get(reverse("imports:telecharger_rapport", kwargs={"pk": entree.pk}))
        assert r.status_code == 200
        assert "spreadsheetml" in r["Content-Type"]
        assert f"rapport_import_{entree.pk}.xlsx" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_telecharger_rapport_contenu_excel(self, client, db):
        """Le fichier Excel téléchargé contient les compteurs de l'import."""
        import io
        import openpyxl

        u = _creer_admin("adm_dl_cont")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="rapport_test.xlsx",
            statut=StatutImport.CONFIRME,
            nb_puits_lus=10, nb_puits_nouveaux=7,
            rapport_json={
                "mises_a_jour_details": [
                    {"nom": "IVCO-1", "champs": [
                        {"champ": "statut", "avant": "SEC", "apres": "GAZ"},
                    ]},
                ],
                "quarantaine_details": [],
            },
        )
        r = client.get(reverse("imports:telecharger_rapport", kwargs={"pk": entree.pk}))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        assert "Résumé" in wb.sheetnames
        assert "Modifications" in wb.sheetnames
        # Vérifier les données de la feuille Modifications
        ws_maj = wb["Modifications"]
        lignes = list(ws_maj.iter_rows(values_only=True))
        noms = [row[0] for row in lignes[1:]]  # skip header
        assert "IVCO-1" in noms

    @pytest.mark.django_db
    def test_telecharger_rapport_sans_rapport_json_renvoie_404(self, client, db):
        """Un import sans rapport_json → 404."""
        u = _creer_admin("adm_dl_404")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="vide.xlsx",
            statut=StatutImport.ERREUR,
            rapport_json=None,
        )
        r = client.get(reverse("imports:telecharger_rapport", kwargs={"pk": entree.pk}))
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_telecharger_rapport_lecteur_interdit(self, client, db):
        """Un LECTEUR ne peut pas télécharger le rapport."""
        admin = _creer_admin("adm_dl_lect")
        lecteur = Utilisateur.objects.create_user(
            username="lect_dl", email="lect_dl@sigfor.ci",
            password="Test1234!", role=RoleUtilisateur.LECTEUR,
        )
        connecter(client, lecteur)
        entree = HistoriqueImport.objects.create(
            utilisateur=admin, nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
            rapport_json={"mises_a_jour_details": []},
        )
        r = client.get(reverse("imports:telecharger_rapport", kwargs={"pk": entree.pk}))
        assert r.status_code == 403


# ---------------------------------------------------------------------------
# 6. Téléchargement quarantaine Excel
# ---------------------------------------------------------------------------

class TestTelechargerQuarantaine:

    @pytest.mark.django_db
    def test_telecharger_quarantaine_retourne_xlsx(self, client, db):
        """GET telecharger_quarantaine → fichier xlsx avec les bons headers."""
        u = _creer_admin("adm_dl_quar")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
            nb_quarantaine=2,
            rapport_json={
                "quarantaine_details": [
                    {"feuille": "Puits Chrono", "ligne": 5,
                     "regle": "R2", "motif": "statut inconnu", "valeur": "XYZ"},
                    {"feuille": "Puits Chrono", "ligne": 8,
                     "regle": "R4", "motif": "bloc non reconnu", "valeur": "???"},
                ],
            },
        )
        r = client.get(reverse("imports:telecharger_quarantaine", kwargs={"pk": entree.pk}))
        assert r.status_code == 200
        assert "spreadsheetml" in r["Content-Type"]
        assert f"quarantaine_import_{entree.pk}.xlsx" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_telecharger_quarantaine_contenu_excel(self, client, db):
        """La feuille Quarantaine contient les entrées attendues."""
        import io
        import openpyxl

        u = _creer_admin("adm_dl_qcont")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
            rapport_json={
                "quarantaine_details": [
                    {"feuille": "Puits Chrono", "ligne": 10,
                     "regle": "R3", "motif": "type inconnu", "valeur": "FORAGE"},
                ],
            },
        )
        r = client.get(reverse("imports:telecharger_quarantaine", kwargs={"pk": entree.pk}))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        assert "Quarantaine" in wb.sheetnames
        ws = wb["Quarantaine"]
        lignes = list(ws.iter_rows(values_only=True))
        # Ligne 0 = entêtes, ligne 1 = première entrée
        assert lignes[0][0] == "Feuille"
        assert lignes[1][2] == "R3"
        assert "FORAGE" in str(lignes[1][4])

    @pytest.mark.django_db
    def test_telecharger_quarantaine_vide(self, client, db):
        """Une quarantaine vide génère un fichier Excel avec juste les entêtes."""
        import io
        import openpyxl

        u = _creer_admin("adm_dl_qvide")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
            rapport_json={"quarantaine_details": []},
        )
        r = client.get(reverse("imports:telecharger_quarantaine", kwargs={"pk": entree.pk}))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb["Quarantaine"]
        lignes = list(ws.iter_rows(values_only=True))
        assert len(lignes) == 1  # Seulement les entêtes
        assert lignes[0][0] == "Feuille"

    @pytest.mark.django_db
    def test_telecharger_quarantaine_gestionnaire_interdit(self, client, db):
        """Un GESTIONNAIRE ne peut pas télécharger la quarantaine."""
        admin = _creer_admin("adm_dl_gquar")
        gest = Utilisateur.objects.create_user(
            username="gest_dl_q", email="gest_dlq@sigfor.ci",
            password="Test1234!", role=RoleUtilisateur.GESTIONNAIRE,
        )
        connecter(client, gest)
        entree = HistoriqueImport.objects.create(
            utilisateur=admin, nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
            rapport_json={"quarantaine_details": []},
        )
        r = client.get(reverse("imports:telecharger_quarantaine", kwargs={"pk": entree.pk}))
        assert r.status_code == 403
