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
Sous-tâche 2.1.1.2 : lecteurs de « Puits forés depuis 1956 » (en-têtes sur
2 lignes) et « Puits par blocs » (bloc et opérateur portés par des cellules
fusionnées verticalement, à propager sur les lignes de la fusion).
"""

from dataclasses import dataclass, field

import openpyxl
import pandas as pd

FEUILLE_CHRONO = "Puits Chrono"
# La feuille compte 17 colonnes utiles (sonde 2.1.1.1 et rapport 0.4.1.2) ;
# au-delà : colonnes fantômes Excel.
NB_COLONNES_CHRONO = 17

FEUILLE_1956 = "Puits forés depuis 1956"
# 22 colonnes utiles (sonde 2.1.1.2) : N°, PUITS, dates, KB, WD, coordonnées
# têtes (longitude/hémisphère/latitude/hémisphère/X/Y), statut/type, TD
# ft/m, formation au TD, horizons, bloc, opérateur, contracteur, coût USD.
NB_COLONNES_1956 = 22

FEUILLE_PAR_BLOCS = "Puits par blocs"
# 23 colonnes utiles (sonde 2.1.1.2) : les colonnes 21 à 23 (BLOCS,
# NOMBRES DE PUITS, OPERATEUR) sont fusionnées verticalement par bloc.
NB_COLONNES_PAR_BLOCS = 23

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


def _detecter_ligne_entete(lignes, marqueurs, feuille):
    """Repère la ligne d'en-tête : première ligne contenant tous les
    ``marqueurs`` (comparaison insensible aux espaces parasites).

    ``lignes`` est un itérable de lignes (tuples ou listes de valeurs).
    Lève ``ValueError`` si l'en-tête est introuvable — le fichier ne
    correspond alors pas au format attendu (contrôle utile pour l'import
    récurrent de la Phase 5).
    """
    for numero, ligne in enumerate(lignes, start=1):
        if numero > MAX_LIGNES_RECHERCHE_ENTETE:
            break
        valeurs = {_texte(v) for v in ligne}
        if all(m in valeurs for m in marqueurs):
            return numero
    raise ValueError(
        f"Feuille « {feuille} » : ligne d'en-tête introuvable "
        f"(marqueurs attendus : {marqueurs})."
    )


def _matrices_brute_et_propagee(ws, max_col):
    """Lit la feuille en deux matrices de valeurs (listes de listes) :

    - ``brute`` : les valeurs telles que stockées (dans une plage fusionnée,
      seule la cellule maîtresse porte la valeur, les autres sont ``None``) —
      sert au test « ligne vide » pour ne pas compter comme utile une ligne
      dont le seul contenu serait une valeur propagée ;
    - ``propagee`` : copie où chaque plage fusionnée est remplie avec la
      valeur de sa cellule maîtresse. C'est la restitution fidèle de ce
      qu'affiche Excel (ex. bloc CI-802 fusionné sur les lignes 288-298 de
      « Puits par blocs ») — aucune invention : seules les fusions
      explicites du classeur sont propagées (règle R10 respectée).

    Nécessite un classeur ouvert avec ``read_only=False`` (les plages
    fusionnées ne sont pas exposées en mode read_only).
    """
    brute = [
        list(ligne)
        for ligne in ws.iter_rows(min_row=1, max_col=max_col, values_only=True)
    ]
    propagee = [list(ligne) for ligne in brute]
    for fusion in ws.merged_cells.ranges:
        col_min, lig_min, col_max, lig_max = fusion.bounds
        if lig_min > len(brute) or col_min > max_col:
            continue
        valeur = brute[lig_min - 1][col_min - 1]
        for lig in range(lig_min, min(lig_max, len(brute)) + 1):
            for col in range(col_min, min(col_max, max_col) + 1):
                propagee[lig - 1][col - 1] = valeur
    return brute, propagee


def _propager_a_droite(ligne):
    """Report horizontal des étiquettes de regroupement d'un en-tête haut :
    une cellule vide hérite de l'étiquette non vide la plus proche à gauche
    (ex. « COOR. TETES » tapé en colonne 7 vaut pour les colonnes 8 à 12
    dans « Puits forés depuis 1956 », où aucune fusion n'existe)."""
    resultat, courante = [], ""
    for valeur in ligne:
        texte = _texte(valeur)
        if texte:
            courante = texte
        resultat.append(courante)
    return resultat


def _combiner_entetes(haut, bas):
    """Combine un en-tête sur 2 lignes en noms de colonnes uniques :
    « <étiquette haute> <étiquette basse> », avec repli ``colonne_{i}`` si
    les deux sont vides et suffixe ``_2``, ``_3``… en cas de doublon.
    Si les deux étiquettes sont identiques (fusion verticale de l'en-tête,
    ex. « HORIZONS FORES » sur les lignes 7-8 de la feuille 1956), une
    seule est conservée."""
    en_tetes, vus = [], {}
    for i, (h, b) in enumerate(zip(haut, bas), start=1):
        textes = [_texte(h), _texte(b)]
        if textes[0] == textes[1]:
            textes = textes[:1]
        nom = " ".join(p for p in textes if p) or f"colonne_{i}"
        vus[nom] = vus.get(nom, 0) + 1
        en_tetes.append(nom if vus[nom] == 1 else f"{nom}_{vus[nom]}")
    return en_tetes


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
            ws.iter_rows(
                min_row=1,
                max_row=MAX_LIGNES_RECHERCHE_ENTETE,
                max_col=NB_COLONNES_CHRONO,
                values_only=True,
            ),
            marqueurs=("N°", "PUITS"),
            feuille=FEUILLE_CHRONO,
        )
        en_tetes, lignes, nb_vides = _lire_plage(ws, ligne_entete, NB_COLONNES_CHRONO)
    finally:
        wb.close()

    return _construire_resultat(
        FEUILLE_CHRONO, en_tetes, lignes, ligne_entete, nb_vides
    )


def _construire_resultat(feuille, en_tetes, lignes, ligne_entete, nb_vides):
    """Assemble le :class:`ResultatExtraction` final d'un lecteur, avec
    avertissement si des lignes utiles n'ont pas de nom de puits."""
    df = pd.DataFrame(lignes, columns=en_tetes + ["ligne_excel"])
    resultat = ResultatExtraction(
        feuille=feuille,
        df=df,
        ligne_entete=ligne_entete,
        nb_lignes_utiles=len(df),
        nb_lignes_vides_ignorees=nb_vides,
    )
    if "PUITS" in df.columns and df["PUITS"].isna().any():
        nb = int(df["PUITS"].isna().sum())
        resultat.avertissements.append(
            f"{nb} ligne(s) utile(s) sans nom de puits (à examiner en quarantaine)."
        )
    return resultat


def _lire_feuille_deux_entetes(
    chemin_xlsx, feuille, max_col, marqueurs_bas, reporter_etiquettes_hautes
):
    """Moteur commun des feuilles à en-tête sur 2 lignes (2.1.1.2).

    - ``marqueurs_bas`` : marqueurs identifiant la ligne BASSE de l'en-tête ;
      la ligne haute (étiquettes de regroupement) est celle juste au-dessus ;
    - ``reporter_etiquettes_hautes`` : si vrai, les étiquettes hautes tapées
      sans fusion sont reportées horizontalement (cas « Puits forés depuis
      1956 ») ; si faux, seules les fusions explicites font foi (cas
      « Puits par blocs », où un report aveugle déborderait des groupes) ;
    - les fusions verticales (bloc, opérateur de « Puits par blocs ») sont
      propagées sur les lignes de données via la matrice ``propagee``.

    Le classeur est ouvert avec ``read_only=False`` : indispensable pour
    accéder aux plages fusionnées (``ws.merged_cells``).
    """
    wb = openpyxl.load_workbook(chemin_xlsx, data_only=True, read_only=False)
    try:
        if feuille not in wb.sheetnames:
            raise ValueError(
                f"Feuille « {feuille} » absente du classeur "
                f"(feuilles trouvées : {wb.sheetnames})."
            )
        brute, propagee = _matrices_brute_et_propagee(wb[feuille], max_col)
    finally:
        wb.close()

    ligne_bas = _detecter_ligne_entete(propagee, marqueurs_bas, feuille)
    if ligne_bas < 2:
        raise ValueError(
            f"Feuille « {feuille} » : en-tête sur 2 lignes attendu, mais la "
            f"ligne basse détectée ({ligne_bas}) n'a pas de ligne haute."
        )
    haut = propagee[ligne_bas - 2]
    if reporter_etiquettes_hautes:
        haut = _propager_a_droite(haut)
    en_tetes = _combiner_entetes(haut, propagee[ligne_bas - 1])

    lignes, nb_vides = [], 0
    for indice in range(ligne_bas, len(brute)):
        # Test de ligne vide sur la matrice BRUTE : une ligne dont le seul
        # contenu serait une valeur propagée de fusion n'est pas une donnée.
        if _ligne_vide(brute[indice]):
            nb_vides += 1
            continue
        lignes.append(list(propagee[indice]) + [indice + 1])

    return _construire_resultat(feuille, en_tetes, lignes, ligne_bas, nb_vides)


def lire_puits_1956(chemin_xlsx):
    """Lecteur de la feuille « Puits forés depuis 1956 » (2.1.1.2) —
    enrichissement de PUITS (KB, WD, formation au TD, contracteur, coût).

    Structure réelle (sonde) : titre fusionné en ligne 1, compteurs
    onshore/offshore en lignes 3-5, en-tête sur 2 lignes (7 : regroupements
    « DATE FORAGE », « COOR. TETES », « STATUT », « TD », « COÜT » tapés
    sans fusion ; 8 : « Debut », « Fin », « Longitude »…), données à partir
    de la ligne 9. Les étiquettes hautes sont reportées horizontalement
    puis combinées (ex. « DATE FORAGE Debut », « TD feet »).
    """
    return _lire_feuille_deux_entetes(
        chemin_xlsx,
        feuille=FEUILLE_1956,
        max_col=NB_COLONNES_1956,
        marqueurs_bas=("N°", "Debut", "Fin"),
        reporter_etiquettes_hautes=True,
    )


def lire_puits_par_blocs(chemin_xlsx):
    """Lecteur de la feuille « Puits par blocs » (2.1.1.2) — coordonnées
    fond de puits et rattachement puits → bloc → opérateur.

    Structure réelle (sonde) : en-tête sur 2 lignes (1 : groupes fusionnés
    « COORDONNEES TETES DE PUITS » et « COORDONNEES FOND » ; 2 : noms de
    colonnes), données de la ligne 3 à la ligne 304. Les colonnes BLOCS,
    NOMBRES DE PUITS et OPERATEUR (21-23) sont fusionnées verticalement par
    bloc : la valeur est propagée sur chaque ligne de la fusion (fidèle à
    l'affichage Excel) ; une cellule vide HORS fusion reste ``None`` (R10 :
    jamais d'invention). Les graphies brutes (« CI - 11 », « 508 ») sont
    conservées telles quelles — leur normalisation relève de la règle R4.
    """
    return _lire_feuille_deux_entetes(
        chemin_xlsx,
        feuille=FEUILLE_PAR_BLOCS,
        max_col=NB_COLONNES_PAR_BLOCS,
        marqueurs_bas=("N°", "PUITS", "BLOCS"),
        reporter_etiquettes_hautes=False,
    )
