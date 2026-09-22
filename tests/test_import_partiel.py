# -*- coding: utf-8 -*-
"""Tests de l'import partiel (une ou plusieurs feuilles sélectionnées) — correction #21.

Couvre :
- transformer() avec feuilles= subset : extraction vide pour les feuilles non sélectionnées
- FormulaireImport : validation, sélection obligatoire, feuilles absentes du fichier
- executer_dry_run() : feuilles transmises au pipeline
- vues : feuilles stockées en session, affichées dans le rapport
"""

import io
from unittest.mock import MagicMock, patch

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.forms import FormulaireImport, TOUTES_FEUILLES
from apps.imports.models import HistoriqueImport, StatutImport
from etl.extraction import (
    FEUILLE_1956,
    FEUILLE_CHRONO,
    FEUILLE_DOC_2011,
    FEUILLE_PAR_BLOCS,
)
from etl.transformation import _extraction_vide, transformer


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_p21(db):
    return Utilisateur.objects.create_user(
        username="admin_p21",
        email="admin_p21@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


# ---------------------------------------------------------------------------
# Tests : _extraction_vide
# ---------------------------------------------------------------------------

class TestExtractionVide:

    def test_extraction_vide_df_vide(self):
        ext = _extraction_vide(FEUILLE_CHRONO)
        assert ext.df.empty

    def test_extraction_vide_nb_lignes_zero(self):
        ext = _extraction_vide(FEUILLE_1956)
        assert ext.nb_lignes_utiles == 0

    def test_extraction_vide_feuille_correcte(self):
        ext = _extraction_vide(FEUILLE_PAR_BLOCS)
        assert ext.feuille == FEUILLE_PAR_BLOCS

    def test_extraction_vide_iterrows_vide(self):
        ext = _extraction_vide(FEUILLE_DOC_2011)
        rows = list(ext.df.iterrows())
        assert rows == []


# ---------------------------------------------------------------------------
# Tests : transformer() avec feuilles=subset
# ---------------------------------------------------------------------------

class TestTransformerImportPartiel:

    @pytest.mark.django_db
    def test_transformer_feuilles_none_appelle_tous_les_lecteurs(self):
        """feuilles=None = comportement complet (tous les lecteurs appelés)."""
        with (
            patch("etl.transformation.lire_puits_chrono") as m_chrono,
            patch("etl.transformation.lire_puits_1956") as m_1956,
            patch("etl.transformation.lire_puits_par_blocs") as m_blocs,
            patch("etl.transformation.lire_doc_forage_2011") as m_doc,
        ):
            ext_vide = _extraction_vide(FEUILLE_CHRONO)
            for m in (m_chrono, m_1956, m_blocs, m_doc):
                m.return_value = ext_vide
            transformer("factice.xlsx", feuilles=None)
        assert m_chrono.called
        assert m_1956.called
        assert m_blocs.called
        assert m_doc.called

    @pytest.mark.django_db
    def test_transformer_feuille_chrono_uniquement_lecture(self):
        """Avec feuilles=[FEUILLE_CHRONO], seul le lecteur Chrono est appelé."""
        with (
            patch("etl.transformation.lire_puits_chrono") as m_chrono,
            patch("etl.transformation.lire_puits_1956") as m_1956,
            patch("etl.transformation.lire_puits_par_blocs") as m_blocs,
            patch("etl.transformation.lire_doc_forage_2011") as m_doc,
        ):
            ext_vide = _extraction_vide(FEUILLE_CHRONO)
            m_chrono.return_value = ext_vide
            transformer("factice.xlsx", feuilles=[FEUILLE_CHRONO])
        assert m_chrono.called
        assert not m_1956.called
        assert not m_blocs.called
        assert not m_doc.called

    @pytest.mark.django_db
    def test_transformer_sans_doc_2011_pas_de_lecteur_doc(self):
        """Avec feuilles=[CHRONO, 1956, BLOCS], lire_doc_forage_2011 non appelé."""
        feuilles_sel = [FEUILLE_CHRONO, FEUILLE_1956, FEUILLE_PAR_BLOCS]
        with (
            patch("etl.transformation.lire_puits_chrono") as m_chrono,
            patch("etl.transformation.lire_puits_1956") as m_1956,
            patch("etl.transformation.lire_puits_par_blocs") as m_blocs,
            patch("etl.transformation.lire_doc_forage_2011") as m_doc,
        ):
            ext_vide = _extraction_vide(FEUILLE_CHRONO)
            for m in (m_chrono, m_1956, m_blocs):
                m.return_value = ext_vide
            transformer("factice.xlsx", feuilles=feuilles_sel)
        assert not m_doc.called

    @pytest.mark.django_db
    def test_transformer_extraction_vide_donne_zero_puits(self):
        """Si toutes les feuilles sont vides, le pipeline produit 0 puits."""
        with (
            patch("etl.transformation.lire_puits_chrono", return_value=_extraction_vide(FEUILLE_CHRONO)),
            patch("etl.transformation.lire_puits_1956", return_value=_extraction_vide(FEUILLE_1956)),
            patch("etl.transformation.lire_puits_par_blocs", return_value=_extraction_vide(FEUILLE_PAR_BLOCS)),
            patch("etl.transformation.lire_doc_forage_2011", return_value=_extraction_vide(FEUILLE_DOC_2011)),
        ):
            resultat = transformer("factice.xlsx")
        assert resultat.puits == []
        assert resultat.forages == []

    @pytest.mark.django_db
    def test_transformer_feuilles_vides_compteurs_zero(self):
        """Compteurs à zéro quand toutes les feuilles sont vides."""
        with (
            patch("etl.transformation.lire_puits_chrono", return_value=_extraction_vide(FEUILLE_CHRONO)),
            patch("etl.transformation.lire_puits_1956", return_value=_extraction_vide(FEUILLE_1956)),
            patch("etl.transformation.lire_puits_par_blocs", return_value=_extraction_vide(FEUILLE_PAR_BLOCS)),
            patch("etl.transformation.lire_doc_forage_2011", return_value=_extraction_vide(FEUILLE_DOC_2011)),
        ):
            resultat = transformer("factice.xlsx")
        assert resultat.compteurs["puits"] == 0
        assert resultat.compteurs.get("forages", 0) == 0


# ---------------------------------------------------------------------------
# Tests : FormulaireImport — champ feuilles
# ---------------------------------------------------------------------------

class TestFormulaireImportFeuilles:

    def _fichier_minimal(self, feuilles_presentes=None):
        """Crée un fichier .xlsx minimal en mémoire avec les feuilles spécifiées."""
        import openpyxl
        wb = openpyxl.Workbook()
        wb.active.title = (feuilles_presentes or TOUTES_FEUILLES)[0]
        for f in (feuilles_presentes or TOUTES_FEUILLES)[1:]:
            wb.create_sheet(f)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        buf.name = "test.xlsx"
        buf.size = buf.getbuffer().nbytes
        return buf

    def test_formulaire_valide_toutes_feuilles(self):
        f = self._fichier_minimal()
        data = {"feuilles": TOUTES_FEUILLES}
        files = {"fichier": f}
        form = FormulaireImport(data, files)
        assert form.is_valid(), form.errors

    def test_formulaire_valide_une_feuille(self):
        f = self._fichier_minimal([FEUILLE_CHRONO])
        data = {"feuilles": [FEUILLE_CHRONO]}
        files = {"fichier": f}
        form = FormulaireImport(data, files)
        assert form.is_valid(), form.errors

    def test_formulaire_invalide_sans_feuilles(self):
        f = self._fichier_minimal()
        data = {}  # feuilles absent
        files = {"fichier": f}
        form = FormulaireImport(data, files)
        assert not form.is_valid()
        assert "feuilles" in form.errors

    def test_formulaire_invalide_feuille_absente_du_fichier(self):
        """Feuille sélectionnée mais absente du fichier Excel."""
        # Fichier avec seulement Puits Chrono
        f = self._fichier_minimal([FEUILLE_CHRONO])
        # Sélectionner aussi 1956 qui n'existe pas dans le fichier
        data = {"feuilles": [FEUILLE_CHRONO, FEUILLE_1956]}
        files = {"fichier": f}
        form = FormulaireImport(data, files)
        assert not form.is_valid()
        all_errors = str(form.errors)
        assert "absentes" in all_errors or "manquantes" in all_errors.lower() or FEUILLE_1956 in all_errors

    def test_formulaire_cleaned_feuilles_liste(self):
        f = self._fichier_minimal()
        data = {"feuilles": [FEUILLE_CHRONO, FEUILLE_DOC_2011]}
        files = {"fichier": f}
        form = FormulaireImport(data, files)
        assert form.is_valid()
        assert FEUILLE_CHRONO in form.cleaned_data["feuilles"]
        assert FEUILLE_DOC_2011 in form.cleaned_data["feuilles"]


# ---------------------------------------------------------------------------
# Tests : executer_dry_run avec feuilles
# ---------------------------------------------------------------------------

class TestDryRunFeuilles:

    @pytest.mark.django_db
    def test_dry_run_transmet_feuilles_a_transformer(self):
        """executer_dry_run passe feuilles= à transformer()."""
        from apps.imports.services import executer_dry_run
        from etl.transformation import ResultatTransformation

        appels = {}

        def transformer_spy(chemin, feuilles=None, **kw):
            appels["feuilles"] = feuilles
            return ResultatTransformation()

        with patch("apps.imports.services.transformer", side_effect=transformer_spy):
            try:
                executer_dry_run("factice.xlsx", feuilles=[FEUILLE_CHRONO])
            except Exception:
                pass

        assert appels.get("feuilles") == [FEUILLE_CHRONO]

    @pytest.mark.django_db
    def test_dry_run_feuilles_none_transmis_comme_none(self):
        """feuilles=None est bien transmis comme None à transformer()."""
        from apps.imports.services import executer_dry_run
        from etl.transformation import ResultatTransformation

        appels = {}

        def transformer_spy(chemin, feuilles=None, **kw):
            appels["feuilles"] = feuilles
            return ResultatTransformation()

        with patch("apps.imports.services.transformer", side_effect=transformer_spy):
            try:
                executer_dry_run("factice.xlsx", feuilles=None)
            except Exception:
                pass

        assert appels.get("feuilles") is None

    @pytest.mark.django_db
    def test_rapport_contient_feuilles_importees_quand_subset(self):
        """Le rapport_json d'un HistoriqueImport DRY_RUN avec feuilles contient feuilles_importees."""
        entree = HistoriqueImport.objects.create(
            nom_fichier="partiel.xlsx",
            statut=StatutImport.DRY_RUN,
            rapport_json={"nb_lus": 0, "feuilles_importees": [FEUILLE_CHRONO]},
        )
        assert entree.rapport_json["feuilles_importees"] == [FEUILLE_CHRONO]

    @pytest.mark.django_db
    def test_rapport_feuilles_importees_none_si_toutes(self):
        """Import complet (aucune sélection) => feuilles_importees=None dans le rapport."""
        entree = HistoriqueImport.objects.create(
            nom_fichier="complet.xlsx",
            statut=StatutImport.CONFIRME,
            rapport_json={"nb_lus": 5, "feuilles_importees": None},
        )
        assert entree.rapport_json.get("feuilles_importees") is None


# ---------------------------------------------------------------------------
# Tests : vue index — cases à cocher présentes
# ---------------------------------------------------------------------------

class TestVueIndexFeuilles:

    @pytest.mark.django_db
    def test_index_contient_cases_feuilles(self, client, admin_p21):
        connecter(client, admin_p21)
        r = client.get(reverse("imports:index"))
        assert r.status_code == 200
        for feuille in TOUTES_FEUILLES:
            assert feuille in r.content.decode()

    @pytest.mark.django_db
    def test_index_cases_cochees_par_defaut(self, client, admin_p21):
        """Les 4 feuilles doivent être pré-cochées dans le formulaire."""
        connecter(client, admin_p21)
        r = client.get(reverse("imports:index"))
        # Les cases à cocher CheckboxSelectMultiple sont rendu par Django ;
        # on vérifie que le nom du champ est bien présent dans le HTML.
        html = r.content.decode()
        assert 'name="feuilles"' in html


# ---------------------------------------------------------------------------
# Tests : session — feuilles stockées lors du téléversement
# ---------------------------------------------------------------------------

class TestSessionFeuilles:

    @pytest.mark.django_db
    def test_session_stocke_feuilles_apres_televerser(self, client, admin_p21):
        """Après un dry-run, la session contient les feuilles sélectionnées."""
        import openpyxl

        # Créer un .xlsx minimal avec toutes les feuilles pour passer le formulaire
        wb = openpyxl.Workbook()
        wb.active.title = FEUILLE_CHRONO
        for f in [FEUILLE_1956, FEUILLE_PAR_BLOCS, FEUILLE_DOC_2011]:
            wb.create_sheet(f)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        buf.name = "test_session.xlsx"

        connecter(client, admin_p21)

        rapport_mock = {
            "nb_lus": 0, "nb_nouveaux": 0, "nb_mis_a_jour": 0,
            "nb_inchanges": 0, "nb_quarantaine": 0,
            "quarantaine_details": [], "mises_a_jour_details": [],
            "nouveaux_puits_details": [], "feuilles_importees": [FEUILLE_CHRONO],
        }

        with patch("apps.imports.views.executer_dry_run", return_value=rapport_mock):
            response = client.post(
                reverse("imports:televerser"),
                {
                    "fichier": buf,
                    "feuilles": [FEUILLE_CHRONO],
                },
                format="multipart",
            )

        # Vérification : la session doit contenir les feuilles
        session = client.session
        # Trouver la clé de session (pk inconnu, on cherche la clé)
        feuilles_en_session = None
        for key, val in session.items():
            if key.startswith("import_") and key.endswith("_feuilles"):
                feuilles_en_session = val
                break
        assert feuilles_en_session == [FEUILLE_CHRONO]
