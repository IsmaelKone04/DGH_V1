# -*- coding: utf-8 -*-
"""Extraction des feuilles du classeur Excel source (sous-phase 2.1).

Principes (CLAUDE.md §5) :
- lecture avec openpyxl en ``data_only=True`` : les formules embarquées
  (ex. ``=M5*0.3048``) sont lues comme valeurs calculées (règle R6) ;
- AUCUNE transformation ici : les valeurs brutes sont restituées telles
  quelles (trim/normalisation = rôle des règles R1-R10) ;
- traçabilité 100 % : chaque ligne retenue porte son numéro de ligne Excel
  d'origine (``ligne_excel``) pour la quarantaine et les rapports ;
- zéro ligne perdue : toute ligne contenant au moins une cellule non vide
  dans la plage utile est restituée, qu'elle soit valide ou non.

Sous-tâche 2.1.1.1 : lecteur de la feuille « Puits Chrono » (source pivot).
"""

from dataclasses import dataclass, field

import openpyxl
import pandas as pd

FEUILLE_CHRONO = "Puits Chrono"
# La feuille compte 17 colonnes utiles (sonde 2.1.1.1 et rapport 0.4.1.2) ;
# au-delà : colonnes fantômes Excel.
NB_COLONNES_CHRONO = 17
# L'en-tête est recherché dans les premières lignes (titre + lignes de
# regroupement « COORDONNEES TETES DE PUITS » au-dessus).
MAX_LIGNES_RECHERCHE_ENTETE = 30


@dataclass
class ResultatExtraction:
    """Sortie d'un lecteur de feuille : données brutes + compteurs."""

    feuille: str
    df: pd.DataFrame
    ligne_entete: int
    nb_lignes_utiles: int = 0
    nb_lignes_vides_ignorees: int = 0
    avertissements: list = field(default_factory=list)


def _texte(valeur):
    """Représentation texte d'une cellule pour les comparaisons d'en-tête
    (espaces et retours à la ligne internes réduits à un espace)."""
    if valeur is None:
        return ""
    return " ".join(str(valeur).split())


def _ligne_vide(cellules):
    """Vraie si aucune cellule de la plage utile n'est renseignée."""
    return all(v is None or (isinstance(v, str) and v.strip() == "") for v in cellules)


def _detecter_ligne_entete(ws, marqueurs, max_col):
    """Repère la ligne d'en-tête : première ligne contenant tous les
    ``marqueurs`` (comparaison insensible aux espaces parasites).

    Lève ``ValueError`` si l'en-tête est introuvable — le fichier ne
    correspond alors pas au format attendu (contrôle utile pour l'import
    récurrent de la Phase 5).
    """
    for numero, ligne in enumerate(
        ws.iter_rows(
            min_row=1,
            max_row=MAX_LIGNES_RECHERCHE_ENTETE,
            max_col=max_col,
            values_only=True,
        ),
        start=1,
    ):
        valeurs = {_texte(v) for v in ligne}
        if all(m in valeurs for m in marqueurs):
            return numero
    raise ValueError(
        f"Feuille « {ws.title} » : ligne d'en-tête introuvable "
        f"(marqueurs attendus : {marqueurs})."
    )


def _lire_plage(ws, ligne_entete, max_col):
    """Lit l'en-tête puis toutes les lignes utiles sous celui-ci.

    Retourne (en_tetes, lignes, nb_vides) où chaque ligne est la liste des
    valeurs brutes suivie du numéro de ligne Excel d'origine.
    """
    lignes_brutes = list(
        ws.iter_rows(min_row=ligne_entete, max_col=max_col, values_only=True)
    )
    en_tetes = [
        _texte(v) or f"colonne_{i}" for i, v in enumerate(lignes_brutes[0], start=1)
    ]
    lignes, nb_vides = [], 0
    for decalage, cellules in enumerate(lignes_brutes[1:], start=1):
        if _ligne_vide(cellules):
            nb_vides += 1
            continue
        lignes.append(list(cellules) + [ligne_entete + decalage])
    return en_tetes, lignes, nb_vides


def lire_puits_chrono(chemin_xlsx):
    """Lecteur de la feuille « Puits Chrono » (2.1.1.1) — source pivot PUITS.

    Structure réelle (sonde sur le fichier source) : titre en ligne 1,
    regroupement « COORDONNEES TETES DE PUITS » en ligne 3, en-tête en
    ligne 4 (« N° », « PUITS », … « OPERATEURS »), données à partir de la
    ligne 5, lignes vides en queue de feuille.

    Retourne un :class:`ResultatExtraction` dont le DataFrame contient les
    17 colonnes brutes (en-têtes nettoyés des espaces parasites) plus
    ``ligne_excel``.
    """
    wb = openpyxl.load_workbook(chemin_xlsx, data_only=True, read_only=True)
    try:
        if FEUILLE_CHRONO not in wb.sheetnames:
            raise ValueError(
                f"Feuille « {FEUILLE_CHRONO} » absente du classeur "
                f"(feuilles trouvées : {wb.sheetnames})."
            )
        ws = wb[FEUILLE_CHRONO]
        ligne_entete = _detecter_ligne_entete(
            ws, marqueurs=("N°", "PUITS"), max_col=NB_COLONNES_CHRONO
        )
        en_tetes, lignes, nb_vides = _lire_plage(ws, ligne_entete, NB_COLONNES_CHRONO)
    finally:
        wb.close()

    df = pd.DataFrame(lignes, columns=en_tetes + ["ligne_excel"])
    resultat = ResultatExtraction(
        feuille=FEUILLE_CHRONO,
        df=df,
        ligne_entete=ligne_entete,
        nb_lignes_utiles=len(df),
        nb_lignes_vides_ignorees=nb_vides,
    )
    if df["PUITS"].isna().any():
        nb = int(df["PUITS"].isna().sum())
        resultat.avertissements.append(
            f"{nb} ligne(s) utile(s) sans nom de puits (à examiner en quarantaine)."
        )
    return resultat
