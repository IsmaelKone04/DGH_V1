# -*- coding: utf-8 -*-
"""Pipeline de transformation consolidé (sous-tâche 2.2.2.1).

Orchestre l'extraction des 4 feuilles et les règles R1-R10 pour
construire les entités cibles :

- **PUITS** : pivot = « Puits Chrono » ; les feuilles « 1956 » et
  « Puits par blocs » enrichissent (un attribut vide chez le pivot est
  complété par la première feuille qui le renseigne, ordre de priorité
  Chrono > 1956 > Par blocs) ; les puits absents du pivot mais présents
  ailleurs sont créés et marqués ``dans_pivot=False`` (zéro ligne
  perdue) ;
- **FORAGE** : une ligne de « Doc forage depuis 2011 » = un forage
  (les doublons de nom y sont légitimes : plusieurs forages d'un même
  puits) ;
- **FORAGE_HORIZON** : R8 sur la colonne « Horizons forés » ;
- **référentiels** : graphies distinctes collectées pendant la
  construction (blocs canoniques R4, opérateurs, contracteurs, rigs,
  formations).

Conflits inter-feuilles (R9) détectés sur statut, type, bloc et
opérateur après normalisation (aucune décision automatique : le pivot
fait foi pour la valeur chargée, le conflit part au rapport
d'arbitrage). Toute valeur non transformable part en quarantaine avec
feuille/ligne/colonne/motif. Le pipeline est une fonction pure du
fichier source : idempotence garantie.
"""

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml

from etl.extraction import (
    FEUILLE_1956,
    FEUILLE_CHRONO,
    FEUILLE_DOC_2011,
    FEUILLE_PAR_BLOCS,
    ResultatExtraction,
    lire_doc_forage_2011,
    lire_puits_1956,
    lire_puits_chrono,
    lire_puits_par_blocs,
)
from etl.quarantaine import Quarantaine
from etl.regles.communs import ValeurNormalisee, normaliser_cle_table
from etl.regles.r1_noms import cle_rapprochement, est_nom_compose, normaliser_nom
from etl.regles.r2_statuts import normaliser_statut
from etl.regles.r3_types import normaliser_type
from etl.regles.r4_blocs import normaliser_bloc
from etl.regles.r5_coordonnees import (
    TOLERANCE_CROISEMENT_M,
    ecart_croisement_m,
    parser_coordonnee,
    parser_coordonnees_combinees,
    parser_metrique,
)
from etl.regles.r6_unites import (
    calculer_duree_jours,
    convertir_ft_en_m,
    interpreter_profondeur_eau,
    parser_duree_jours,
    parser_nombre,
)
from etl.regles.r7_dates import controler_periode, parser_date
from etl.regles.r8_horizons import parser_horizons
from etl.regles.r9_rapprochement import detecter_conflits_attribut
from etl.regles.r10_manquants import construire_valeur_source, normaliser_vide

# Ordre de priorité des feuilles « puits » : pivot d'abord (CLAUDE.md §1).
ORDRE_PRIORITE = (FEUILLE_CHRONO, FEUILLE_1956, FEUILLE_PAR_BLOCS)

# Décisions métier versionnées sur les conflits R9 (sous-tâche 2.3.2.2).
CHEMIN_ARBITRAGES = Path(__file__).resolve().parent / "arbitrages.yaml"

# Colonne portant le nom du puits dans chaque feuille.
COLONNES_NOM = {
    FEUILLE_CHRONO: "PUITS",
    FEUILLE_1956: "PUITS",
    FEUILLE_PAR_BLOCS: "PUITS",
    FEUILLE_DOC_2011: "Nom du puits",
}

# Attributs soumis à la détection de conflits R9 : {attribut: (colonnes
# par feuille, règle de normalisation, code règle pour la quarantaine)}.
_SUFFIXES_PIEDS = ("'", "FT")
_SUFFIXES_METRES = ("m",)


def _normaliser_texte(brut):
    """Pseudo-règle pour les attributs texte libres (opérateur,
    contracteur, rig, formation au TD) : espaces réduits, valeur brute
    conservée — jamais de quarantaine (le rapprochement au référentiel
    relève du chargement)."""
    if brut is None:
        return ValeurNormalisee(valeur=None, source=brut)
    texte = " ".join(str(brut).split())
    return ValeurNormalisee(valeur=texte or None, source=brut)


@dataclass
class ResultatTransformation:
    """Sortie du pipeline : entités cibles + traçabilité complète."""

    puits: list = field(default_factory=list)
    forages: list = field(default_factory=list)
    horizons: list = field(default_factory=list)
    referentiels: dict = field(default_factory=dict)
    conflits: list = field(default_factory=list)
    noms_composes: list = field(default_factory=list)
    quarantaine: Quarantaine = field(default_factory=Quarantaine)
    compteurs: dict = field(default_factory=dict)


def _indexer_par_cle(df, feuille, quarantaine):
    """Indexe une feuille « puits » par clé R1 : {cle: ligne}.

    - nom absent -> ligne entière en quarantaine (R1) ;
    - doublon de clé dans la feuille -> quarantaine R9 (la première
      occurrence est conservée, aucune fusion automatique).
    """
    colonne_nom = COLONNES_NOM[feuille]
    index = {}
    for _, ligne in df.iterrows():
        brut = ligne[colonne_nom]
        cle = cle_rapprochement(brut)
        if cle is None:
            quarantaine.ajouter(
                feuille=feuille,
                ligne_excel=int(ligne["ligne_excel"]),
                colonne=colonne_nom,
                regle="R1",
                motif="nom de puits absent : ligne entière en quarantaine",
                valeur_brute=brut,
            )
            continue
        if cle in index:
            quarantaine.ajouter(
                feuille=feuille,
                ligne_excel=int(ligne["ligne_excel"]),
                colonne=colonne_nom,
                regle="R9",
                motif=(
                    f"doublon de clé « {cle} » dans la feuille (première "
                    f"occurrence ligne {int(index[cle]['ligne_excel'])} conservée)"
                ),
                valeur_brute=brut,
            )
            continue
        index[cle] = ligne
    return index


def _absorber(quarantaine, resultat, feuille, ligne, colonne, regle):
    """Raccourci : consigne ``resultat`` s'il est en quarantaine."""
    quarantaine.absorber(
        resultat,
        feuille=feuille,
        ligne_excel=int(ligne["ligne_excel"]),
        colonne=colonne,
        regle=regle,
    )
    return resultat


def _chaine_valeurs(lignes, colonnes, normaliser, regle, quarantaine, suffixes=None):
    """Applique ``normaliser`` à la colonne de chaque feuille où le puits
    est présent (TOUTES les cellules sont contrôlées et leurs anomalies
    quarantainées) et retourne la première valeur normalisée selon
    l'ordre de priorité, ainsi que les valeurs brutes valides par
    feuille (matière des conflits R9).

    ``colonnes`` : dict {feuille: nom_de_colonne}.
    """
    valeur_retenue = None
    bruts_valides = {}
    for feuille in ORDRE_PRIORITE:
        ligne = lignes.get(feuille)
        if ligne is None or feuille not in colonnes:
            continue
        brut = normaliser_vide(ligne[colonnes[feuille]])
        if brut is None:
            continue
        if suffixes is None:
            resultat = normaliser(brut)
        else:
            resultat = normaliser(brut, suffixes=suffixes)
        _absorber(quarantaine, resultat, feuille, ligne, colonnes[feuille], regle)
        if resultat.valeur is None:
            continue
        bruts_valides[feuille] = brut
        if valeur_retenue is None:
            valeur_retenue = resultat.valeur
    return valeur_retenue, bruts_valides


def _profondeur_eau(lignes, quarantaine):
    """R6 — première cellule de profondeur d'eau renseignée (priorité
    Chrono ft > 1956 m > Par blocs m) ; retourne (profondeur_m,
    environnement)."""
    sources = (
        (FEUILLE_CHRONO, "Profondeur d'eau (ft)", "ft"),
        (FEUILLE_1956, "WD m", "m"),
        (FEUILLE_PAR_BLOCS, "WD (m)", "m"),
    )
    profondeur_m = environnement = None
    for feuille, colonne, unite in sources:
        ligne = lignes.get(feuille)
        if ligne is None:
            continue
        brut = normaliser_vide(ligne[colonne])
        if brut is None:
            continue
        resultat = interpreter_profondeur_eau(brut, unite=unite)
        _absorber(quarantaine, resultat, feuille, ligne, colonne, "R6")
        if resultat.en_quarantaine:
            continue
        if environnement is None:
            environnement = resultat.environnement
        if profondeur_m is None and resultat.profondeur_m is not None:
            profondeur_m = resultat.profondeur_m
    return profondeur_m, environnement


def _coordonnees_tete(lignes, quarantaine):
    """R5 — coordonnées de tête : pivot « Puits Chrono » (DMS + X/Y
    métriques + contrôle croisé) ; à défaut, repli sur les coordonnées
    de tête de « Puits forés depuis 1956 » (colonnes « COOR. TETES DE
    PUITS » — mêmes puits, pas de X/Y à croiser sur cette feuille)."""
    coords = {
        "latitude_dd": None,
        "longitude_dd": None,
        "x_m": None,
        "y_m": None,
        "croisement_conforme": None,
    }
    ligne = lignes.get(FEUILLE_CHRONO)
    if ligne is not None:
        lectures = (
            ("latitude_dd", "LATITUDE", lambda b: parser_coordonnee(b, "latitude")),
            ("longitude_dd", "LONGITUDE", lambda b: parser_coordonnee(b, "longitude")),
            ("x_m", "X (m)", parser_metrique),
            ("y_m", "Y (m)", parser_metrique),
        )
        for champ, colonne, parseur in lectures:
            brut = normaliser_vide(ligne[colonne])
            if brut is None:
                continue
            resultat = _absorber(
                quarantaine, parseur(brut), FEUILLE_CHRONO, ligne, colonne, "R5"
            )
            coords[champ] = resultat.valeur
        if all(
            coords[champ] is not None
            for champ in ("latitude_dd", "longitude_dd", "x_m", "y_m")
        ):
            ecart = ecart_croisement_m(
                coords["latitude_dd"], coords["longitude_dd"], coords["x_m"], coords["y_m"]
            )
            coords["croisement_conforme"] = ecart <= TOLERANCE_CROISEMENT_M
            if not coords["croisement_conforme"]:
                quarantaine.ajouter(
                    feuille=FEUILLE_CHRONO,
                    ligne_excel=int(ligne["ligne_excel"]),
                    colonne="croisement DMS-XY",
                    regle="R5",
                    motif=(
                        f"écart de {ecart:.0f} m entre la position DMS projetée "
                        f"(TM 5 NW) et les X/Y du fichier (tolérance 500 m)"
                    ),
                    valeur_brute=f"lat={ligne['LATITUDE']!r} lon={ligne['LONGITUDE']!r} "
                    f"x={ligne['X (m)']!r} y={ligne['Y (m)']!r}",
                )
        if coords["latitude_dd"] is not None or coords["longitude_dd"] is not None:
            return coords

    # Repli « Puits forés depuis 1956 » : puits absent du pivot, ou
    # présent mais sans DMS exploitable sur Chrono.
    ligne_1956 = lignes.get(FEUILLE_1956)
    if ligne_1956 is None:
        return coords
    lectures_1956 = (
        ("latitude_dd", "COOR. TETES DE PUITS Latitude", "latitude"),
        ("longitude_dd", "COOR. TETES DE PUITS Longitude", "longitude"),
    )
    for champ, colonne, axe in lectures_1956:
        if colonne not in ligne_1956.index:
            continue
        brut = normaliser_vide(ligne_1956[colonne])
        if brut is None:
            continue
        resultat = _absorber(
            quarantaine,
            parser_coordonnee(brut, axe),
            FEUILLE_1956,
            ligne_1956,
            colonne,
            "R5",
        )
        coords[champ] = resultat.valeur
    return coords


def _coordonnees_fond(lignes, quarantaine):
    """R5 — coordonnées de fond de puits (feuille « Puits par blocs »)."""
    ligne = lignes.get(FEUILLE_PAR_BLOCS)
    coords = {"latitude_dd": None, "longitude_dd": None, "x_m": None, "y_m": None}
    if ligne is None:
        return coords
    lectures = (
        (
            "latitude_dd",
            "LATITUDE",
            lambda b: parser_coordonnee(b, "latitude"),
        ),
        (
            "longitude_dd",
            "LONGITUDE",
            lambda b: parser_coordonnee(b, "longitude"),
        ),
        ("x_m", "X", parser_metrique),
        ("y_m", "Y", parser_metrique),
    )
    for champ, colonne, parseur in lectures:
        brut = normaliser_vide(ligne[colonne])
        if brut is None:
            continue
        resultat = _absorber(
            quarantaine, parseur(brut), FEUILLE_PAR_BLOCS, ligne, colonne, "R5"
        )
        coords[champ] = resultat.valeur
    return coords


def _dates_puits(lignes, quarantaine):
    """R7 — dates de début et de fin (priorité Chrono > 1956 > Par blocs)
    + contrôle de période."""
    colonnes_debut = {
        FEUILLE_CHRONO: "DEBUT",
        FEUILLE_1956: "DATE FORAGE Debut",
        FEUILLE_PAR_BLOCS: "DEBUT",
    }
    colonnes_fin = {
        FEUILLE_CHRONO: "FIN au TD",
        FEUILLE_1956: "DATE FORAGE Fin",
        FEUILLE_PAR_BLOCS: "FIN au TD",
    }
    debut, _ = _chaine_valeurs(lignes, colonnes_debut, parser_date, "R7", quarantaine)
    fin, _ = _chaine_valeurs(lignes, colonnes_fin, parser_date, "R7", quarantaine)
    motif = controler_periode(debut, fin)
    if motif:
        feuille = next(f for f in ORDRE_PRIORITE if lignes.get(f) is not None)
        quarantaine.ajouter(
            feuille=feuille,
            ligne_excel=int(lignes[feuille]["ligne_excel"]),
            colonne="période",
            regle="R7",
            motif=motif,
            valeur_brute=f"début={debut} fin={fin}",
        )
        return None, None
    return debut, fin


def _construire_puits(cle, lignes, quarantaine, collecte_conflits, referentiels):
    """Assemble l'entité PUITS d'une clé R1 à partir des lignes des
    feuilles où elle est présente."""
    graphies = {
        feuille: " ".join(str(ligne[COLONNES_NOM[feuille]]).split())
        for feuille, ligne in lignes.items()
        if ligne is not None
    }
    feuille_nom = next(f for f in ORDRE_PRIORITE if f in graphies)
    statut, bruts = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "STATUT",
            FEUILLE_1956: "STATUT Résultats",
            FEUILLE_PAR_BLOCS: "STATUS",
        },
        normaliser_statut,
        "R2",
        quarantaine,
    )
    for feuille, brut in bruts.items():
        collecte_conflits["statut"].setdefault(feuille, {})[cle] = brut
    type_puits, bruts = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "TYPE",
            FEUILLE_1956: "STATUT Type",
            FEUILLE_PAR_BLOCS: "TYPE",
        },
        normaliser_type,
        "R3",
        quarantaine,
    )
    for feuille, brut in bruts.items():
        collecte_conflits["type"].setdefault(feuille, {})[cle] = brut
    bloc, bruts = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "BLOCS",
            FEUILLE_1956: "BLOC",
            FEUILLE_PAR_BLOCS: "BLOCS",
        },
        normaliser_bloc,
        "R4",
        quarantaine,
    )
    for feuille, brut in bruts.items():
        collecte_conflits["bloc"].setdefault(feuille, {})[cle] = brut
    if bloc:
        referentiels["blocs"].add(bloc)
    operateur, bruts = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "OPERATEURS",
            FEUILLE_1956: "OPERATEUR",
            FEUILLE_PAR_BLOCS: "OPERATEUR",
        },
        _normaliser_texte,
        "R10",
        quarantaine,
    )
    for feuille, brut in bruts.items():
        collecte_conflits["operateur"].setdefault(feuille, {})[cle] = brut
    if operateur:
        referentiels["operateurs"].add(operateur)
    contracteur, _ = _chaine_valeurs(
        lignes,
        {FEUILLE_1956: "CONTR DE FORAGE"},
        _normaliser_texte,
        "R10",
        quarantaine,
    )
    if contracteur:
        referentiels["contracteurs"].add(contracteur)
    formation_td, _ = _chaine_valeurs(
        lignes,
        {FEUILLE_1956: "FORMATION au T.D", FEUILLE_PAR_BLOCS: "FTM au T.D"},
        _normaliser_texte,
        "R10",
        quarantaine,
    )
    if formation_td:
        referentiels["formations"].add(formation_td)
    td_ft, _ = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "TD ft",
            FEUILLE_1956: "TD feet",
            FEUILLE_PAR_BLOCS: "TD ft",
        },
        parser_nombre,
        "R6",
        quarantaine,
        suffixes=_SUFFIXES_PIEDS,
    )
    td_m_fichier, _ = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "TD m",
            FEUILLE_1956: "TD mêtre",
            FEUILLE_PAR_BLOCS: "TD m",
        },
        parser_nombre,
        "R6",
        quarantaine,
        suffixes=_SUFFIXES_METRES,
    )
    kb_ft, _ = _chaine_valeurs(
        lignes,
        {FEUILLE_1956: "KB", FEUILLE_PAR_BLOCS: "KB/RT(ft)"},
        parser_nombre,
        "R6",
        quarantaine,
    )
    cout_usd, _ = _chaine_valeurs(
        lignes,
        {
            FEUILLE_CHRONO: "COUT DES OPERATIONS (USD)",
            FEUILLE_1956: "COÜT USD",
        },
        parser_nombre,
        "R6",
        quarantaine,
    )
    profondeur_eau_m, environnement = _profondeur_eau(lignes, quarantaine)
    date_debut, date_fin = _dates_puits(lignes, quarantaine)
    return {
        "cle": cle,
        "nom": normaliser_nom(graphies[feuille_nom]),
        "graphies_par_feuille": graphies,
        "dans_pivot": FEUILLE_CHRONO in graphies,
        "statut": statut,
        "type": type_puits,
        "bloc": bloc,
        "operateur": operateur,
        "contracteur": contracteur,
        "formation_td": formation_td,
        "date_debut": date_debut,
        "date_fin": date_fin,
        # R6 : pieds = source de vérité, mètres recalculés ; à défaut de
        # pieds, les mètres du fichier sont conservés tels quels.
        "td_ft": td_ft,
        "td_m": convertir_ft_en_m(td_ft) if td_ft is not None else td_m_fichier,
        "kb_ft": kb_ft,
        "cout_usd": cout_usd,
        "profondeur_eau_m": profondeur_eau_m,
        "environnement": environnement,
        "tete": _coordonnees_tete(lignes, quarantaine),
        "fond": _coordonnees_fond(lignes, quarantaine),
        "lignes_excel": {
            feuille: int(ligne["ligne_excel"])
            for feuille, ligne in lignes.items()
            if ligne is not None
        },
        "valeur_source": {
            feuille: construire_valeur_source(ligne)
            for feuille, ligne in lignes.items()
            if ligne is not None
        },
    }


def _construire_forage_1956(cle, ligne, quarantaine, referentiels):
    """Assemble une entité FORAGE depuis une ligne de « Puits forés depuis
    1956 » (règles R3, R6, R7, R8, R10).

    Champs disponibles : dates, TD ft/m (R6 pieds = source de vérité),
    type, opérateur, contracteur, coût réel, formation au TD, horizons
    forés (R8). Les champs Doc 2011 (rig, AFE, fuel, objectif) restent
    NULL et peuvent être enrichis lors du second passage.
    """
    feuille = FEUILLE_1956
    ligne_excel = int(ligne["ligne_excel"])

    def lire(colonne, parseur, regle, **options):
        brut = normaliser_vide(ligne[colonne])
        if brut is None:
            return None
        resultat = parseur(brut, **options)
        _absorber(quarantaine, resultat, feuille, ligne, colonne, regle)
        return resultat.valeur

    date_debut = lire("DATE FORAGE Debut", parser_date, "R7")
    date_fin = lire("DATE FORAGE Fin", parser_date, "R7")
    motif_periode = controler_periode(date_debut, date_fin)
    if motif_periode:
        quarantaine.ajouter(
            feuille=feuille,
            ligne_excel=ligne_excel,
            colonne="période",
            regle="R7",
            motif=motif_periode,
            valeur_brute=f"début={date_debut} fin={date_fin}",
        )
        date_debut = date_fin = None

    duree_jours = calculer_duree_jours(date_debut, date_fin)

    td_ft = lire("TD feet", parser_nombre, "R6", suffixes=_SUFFIXES_PIEDS)
    td_m_fichier = lire("TD mêtre", parser_nombre, "R6", suffixes=_SUFFIXES_METRES)
    td_m = convertir_ft_en_m(td_ft) if td_ft is not None else td_m_fichier

    type_forage = lire("STATUT Type", normaliser_type, "R3")
    operateur = lire("OPERATEUR", _normaliser_texte, "R10")
    if operateur:
        referentiels["operateurs"].add(operateur)
    contracteur = lire("CONTR DE FORAGE", _normaliser_texte, "R10")
    if contracteur:
        referentiels["contracteurs"].add(contracteur)
    cout_reel_usd = lire("COÜT USD", parser_nombre, "R6")

    formation_td = lire("FORMATION au T.D", _normaliser_texte, "R10")
    if formation_td:
        referentiels["formations"].add(formation_td)

    horizons_brut = normaliser_vide(ligne["HORIZONS FORES"])
    resultat_horizons = parser_horizons(horizons_brut) if horizons_brut else None
    horizons, horizons_en_clair = [], []
    if resultat_horizons:
        for h in resultat_horizons.horizons:
            referentiels["formations"].add(h.formation)
        horizons = resultat_horizons.horizons
        horizons_en_clair = resultat_horizons.segments_non_parsables

    annee = date_debut.year if date_debut else (date_fin.year if date_fin else None)

    return {
        "nom_puits": " ".join(str(ligne["PUITS"]).split()),
        "cle_puits": cle,
        "annee": annee,
        "source": FEUILLE_1956,
        "type": type_forage,
        "operateur": operateur,
        "contracteur": contracteur,
        "rig": None,
        "date_debut": date_debut,
        "date_fin": date_fin,
        "duree_jours": duree_jours,
        "td_ft": td_ft,
        "td_m": td_m,
        "budget_afe_usd": None,
        "cout_reel_usd": cout_reel_usd,
        "fuel_conso": None,
        "objectif": f"Formation au TD : {formation_td}" if formation_td else "",
        "observations": "",
        "horizons": horizons,
        "horizons_en_clair": horizons_en_clair,
        "ligne_excel": ligne_excel,
        "valeur_source": construire_valeur_source(ligne),
        "_enrichi": False,
    }


def _construire_forage(ligne, quarantaine, referentiels):
    """Assemble une entité FORAGE (+ ses horizons R8) depuis une ligne
    de « Doc forage depuis 2011 »."""
    feuille = FEUILLE_DOC_2011
    ligne_excel = int(ligne["ligne_excel"])

    def lire(colonne, parseur, regle, **options):
        brut = normaliser_vide(ligne[colonne])
        if brut is None:
            return None
        resultat = parseur(brut, **options)
        _absorber(quarantaine, resultat, feuille, ligne, colonne, regle)
        return resultat.valeur

    type_forage = lire("Type", normaliser_type, "R3")
    bloc = lire("Bloc", normaliser_bloc, "R4")
    if bloc:
        referentiels["blocs"].add(bloc)
    operateur = lire("Opérateur", _normaliser_texte, "R10")
    if operateur:
        referentiels["operateurs"].add(operateur)
    rig = lire("Type et nom du rig", _normaliser_texte, "R10")
    if rig:
        referentiels["rigs"].add(rig)

    coordonnees = parser_coordonnees_combinees(normaliser_vide(ligne["Coordonnées"]))
    for resultat in coordonnees.values():
        _absorber(quarantaine, resultat, feuille, ligne, "Coordonnées", "R5")

    brut_tranche = normaliser_vide(ligne["Tranche d’eau (m)"])
    tranche_eau_m = None
    if brut_tranche is not None:
        resultat = interpreter_profondeur_eau(brut_tranche, unite="m")
        _absorber(quarantaine, resultat, feuille, ligne, "Tranche d’eau (m)", "R6")
        tranche_eau_m = resultat.profondeur_m

    date_debut = lire("Date début", parser_date, "R7")
    date_fin = lire("Date fin", parser_date, "R7")
    motif_periode = controler_periode(date_debut, date_fin)
    if motif_periode:
        quarantaine.ajouter(
            feuille=feuille,
            ligne_excel=ligne_excel,
            colonne="période",
            regle="R7",
            motif=motif_periode,
            valeur_brute=f"début={date_debut} fin={date_fin}",
        )
        date_debut = date_fin = None
    # R6 : durée recalculée si les deux dates sont connues, sinon durée
    # du fichier (contrôlée : négative -> quarantaine).
    duree_jours = calculer_duree_jours(date_debut, date_fin)
    if duree_jours is None:
        duree_jours = lire("Durée (jours)", parser_duree_jours, "R6")

    resultat_horizons = parser_horizons(normaliser_vide(ligne["Horizons forés"]))
    for horizon in resultat_horizons.horizons:
        referentiels["formations"].add(horizon.formation)

    return {
        "nom_puits": " ".join(str(ligne["Nom du puits"]).split()),
        "cle_puits": cle_rapprochement(ligne["Nom du puits"]),
        "annee": int(ligne["annee_section"]),
        "type": type_forage,
        "bloc": bloc,
        "operateur": operateur,
        "rig": rig,
        "latitude_dd": coordonnees["latitude"].valeur,
        "longitude_dd": coordonnees["longitude"].valeur,
        "tranche_eau_m": tranche_eau_m,
        "prof_prevue_m": lire(
            "Prof. prévu(m)/ niv. mer", parser_nombre, "R6", suffixes=_SUFFIXES_METRES
        ),
        "prof_m": lire(
            "Prof. (m)/ niv. mer", parser_nombre, "R6", suffixes=_SUFFIXES_METRES
        ),
        "date_debut": date_debut,
        "date_fin": date_fin,
        "duree_jours": duree_jours,
        "budget_afe_usd": lire("Budget AFE (USD)", parser_nombre, "R6"),
        "cout_reel_usd": lire("Coût réel", parser_nombre, "R6"),
        "fuel_conso": lire("Fuel cons.", parser_nombre, "R6"),
        "objectif": _normaliser_texte(ligne["Objectif"]).valeur,
        "observations": _normaliser_texte(ligne["Observations"]).valeur,
        "horizons": resultat_horizons.horizons,
        "horizons_en_clair": resultat_horizons.segments_non_parsables,
        "ligne_excel": ligne_excel,
        "valeur_source": construire_valeur_source(ligne),
    }


def _charger_arbitrages(chemin):
    """Charge les décisions métier versionnées (``etl/arbitrages.yaml``,
    sous-tâche 2.3.2.2) : {cle_r1: {attribut: valeur_retenue}}."""
    with open(chemin, encoding="utf-8") as flux:
        contenu = yaml.safe_load(flux) or {}
    return contenu.get("conflits") or {}


def _appliquer_arbitrages(puits, conflits, arbitrages):
    """Applique les décisions métier : la valeur arbitrée remplace celle
    du pivot sur l'entité, et le conflit correspondant sort du rapport
    d'arbitrage. Retourne (conflits restants, nombre appliqué)."""
    if not arbitrages:
        return conflits, 0
    par_cle = {p["cle"]: p for p in puits}
    appliques = 0
    restants = []
    for conflit in conflits:
        valeur = arbitrages.get(conflit.cle, {}).get(conflit.attribut)
        if valeur is None or conflit.cle not in par_cle:
            restants.append(conflit)
            continue
        par_cle[conflit.cle][conflit.attribut] = valeur
        appliques += 1
    return restants, appliques


def _extraction_vide(feuille):
    """Extraction vide pour une feuille non sélectionnée (import partiel #21)."""
    return ResultatExtraction(
        feuille=feuille,
        df=pd.DataFrame(),
        ligne_entete=0,
        nb_lignes_utiles=0,
    )


def transformer(chemin_xlsx, chemin_arbitrages=None, feuilles=None):
    """Pipeline complet : fichier Excel -> :class:`ResultatTransformation`.

    Fonction pure de ses entrées (fichier source + arbitrages
    versionnés) : deux exécutions produisent le même résultat
    (idempotence, testée sur le fichier réel).

    ``chemin_arbitrages`` : décisions métier R9 (défaut :
    ``etl/arbitrages.yaml`` versionné).

    ``feuilles`` : ensemble de noms de feuilles à traiter (import partiel,
    correction #21). ``None`` = toutes les feuilles (comportement par défaut).
    """
    if chemin_arbitrages is None:
        chemin_arbitrages = CHEMIN_ARBITRAGES
    feuilles_actives = (
        {FEUILLE_CHRONO, FEUILLE_1956, FEUILLE_PAR_BLOCS, FEUILLE_DOC_2011}
        if feuilles is None
        else set(feuilles)
    )
    _LECTEURS = [
        (FEUILLE_CHRONO, lire_puits_chrono),
        (FEUILLE_1956, lire_puits_1956),
        (FEUILLE_PAR_BLOCS, lire_puits_par_blocs),
        (FEUILLE_DOC_2011, lire_doc_forage_2011),
    ]
    extractions = {
        feuille: (lecteur(chemin_xlsx) if feuille in feuilles_actives else _extraction_vide(feuille))
        for feuille, lecteur in _LECTEURS
    }
    quarantaine = Quarantaine()
    referentiels = {
        "blocs": set(),
        "operateurs": set(),
        "contracteurs": set(),
        "rigs": set(),
        "formations": set(),
    }

    # Indexation des feuilles « puits » par clé R1 (doublons et noms
    # absents -> quarantaine).
    index = {
        feuille: _indexer_par_cle(extractions[feuille].df, feuille, quarantaine)
        for feuille in ORDRE_PRIORITE
    }

    # Univers des puits : pivot d'abord (ordre du fichier), puis les
    # clés présentes uniquement dans les feuilles secondaires, puis
    # celles vues seulement dans « Doc forage depuis 2011 ».
    cles_ordonnees = list(index[FEUILLE_CHRONO])
    vues = set(cles_ordonnees)
    for feuille in (FEUILLE_1956, FEUILLE_PAR_BLOCS):
        for cle in index[feuille]:
            if cle not in vues:
                cles_ordonnees.append(cle)
                vues.add(cle)

    collecte_conflits = {
        "statut": {},
        "type": {},
        "bloc": {},
        "operateur": {},
    }
    noms_composes = []
    puits = []
    for cle in cles_ordonnees:
        lignes = {feuille: index[feuille].get(cle) for feuille in ORDRE_PRIORITE}
        entite = _construire_puits(
            cle, lignes, quarantaine, collecte_conflits, referentiels
        )
        for feuille, graphie in entite["graphies_par_feuille"].items():
            if est_nom_compose(graphie):
                noms_composes.append((cle, feuille, graphie))
        puits.append(entite)

    # Forages — étape 1 : « Puits forés depuis 1956 » → un forage par puits
    # (données de base : dates, TD, statut, type, contracteur, coût).
    forages = []
    forages_par_cle_1956 = {}  # cle_puits -> forage dict (pour enrichissement)
    for cle in cles_ordonnees:
        ligne_1956 = index[FEUILLE_1956].get(cle)
        if ligne_1956 is None:
            continue
        forage = _construire_forage_1956(cle, ligne_1956, quarantaine, referentiels)
        forages.append(forage)
        forages_par_cle_1956[cle] = forage
        if est_nom_compose(forage["nom_puits"]):
            noms_composes.append((cle, FEUILLE_1956, forage["nom_puits"]))

    # Forages — étape 2 : « Doc forage depuis 2011 » → enrichissement des forages
    # 1956 (même puits, année compatible ±1) ou nouveau forage (campagne distincte).
    df_doc = extractions[FEUILLE_DOC_2011].df
    for _, ligne in df_doc.iterrows():
        cle = cle_rapprochement(ligne[COLONNES_NOM[FEUILLE_DOC_2011]])
        if cle is None:
            quarantaine.ajouter(
                feuille=FEUILLE_DOC_2011,
                ligne_excel=int(ligne["ligne_excel"]),
                colonne=COLONNES_NOM[FEUILLE_DOC_2011],
                regle="R1",
                motif="nom de puits absent : ligne entière en quarantaine",
                valeur_brute=ligne[COLONNES_NOM[FEUILLE_DOC_2011]],
            )
            continue
        forage_doc = _construire_forage(ligne, quarantaine, referentiels)
        annee_doc = forage_doc["annee"]
        forage_base = forages_par_cle_1956.get(cle)

        # Même forage = même puits, pas encore enrichi, années compatibles (±1).
        meme_forage = (
            forage_base is not None
            and not forage_base.get("_enrichi", False)
            and forage_base.get("annee") is not None
            and annee_doc is not None
            and abs(forage_base["annee"] - annee_doc) <= 1
        )

        if meme_forage:
            # Enrichir le forage de base avec les données Doc 2011 (rig, AFE,
            # fuel, objectif, observations, horizons détaillés).
            if forage_doc["rig"]:
                forage_base["rig"] = forage_doc["rig"]
            if forage_doc["budget_afe_usd"] is not None:
                forage_base["budget_afe_usd"] = forage_doc["budget_afe_usd"]
            if forage_doc["cout_reel_usd"] is not None and forage_base["cout_reel_usd"] is None:
                forage_base["cout_reel_usd"] = forage_doc["cout_reel_usd"]
            if forage_doc["fuel_conso"] is not None:
                forage_base["fuel_conso"] = forage_doc["fuel_conso"]
            if forage_doc["objectif"]:
                forage_base["objectif"] = forage_doc["objectif"]
            if forage_doc["observations"]:
                obs = forage_base.get("observations") or ""
                forage_base["observations"] = (
                    f"{obs}\n{forage_doc['observations']}" if obs else forage_doc["observations"]
                )
            # Horizons Doc 2011 (parsés plus finement) remplacent ceux de 1956.
            if forage_doc["horizons"]:
                forage_base["horizons"] = forage_doc["horizons"]
                forage_base["horizons_en_clair"] = forage_doc["horizons_en_clair"]
            forage_base["_enrichi"] = True
        else:
            # Nouveau forage : campagne distincte ou puits absent de 1956.
            forages.append(forage_doc)
            if est_nom_compose(forage_doc["nom_puits"]):
                noms_composes.append((cle, FEUILLE_DOC_2011, forage_doc["nom_puits"]))
            # Puits minimal pour les forages dont le puits n'existe nulle part.
            if cle not in vues:
                vues.add(cle)
                puits.append(
                    {
                        "cle": cle,
                        "nom": normaliser_nom(forage_doc["nom_puits"]),
                        "graphies_par_feuille": {FEUILLE_DOC_2011: forage_doc["nom_puits"]},
                        "dans_pivot": False,
                        "statut": None,
                        "type": forage_doc["type"],
                        "bloc": forage_doc["bloc"],
                        "operateur": forage_doc["operateur"],
                        "contracteur": None,
                        "formation_td": None,
                        "date_debut": None,
                        "date_fin": None,
                        "td_ft": None,
                        "td_m": None,
                        "kb_ft": None,
                        "cout_usd": None,
                        "profondeur_eau_m": None,
                        "environnement": None,
                        "tete": {
                            "latitude_dd": forage_doc["latitude_dd"],
                            "longitude_dd": forage_doc["longitude_dd"],
                            "x_m": None,
                            "y_m": None,
                            "croisement_conforme": None,
                        },
                        "fond": {
                            "latitude_dd": None,
                            "longitude_dd": None,
                            "x_m": None,
                            "y_m": None,
                        },
                        "lignes_excel": {FEUILLE_DOC_2011: forage_doc["ligne_excel"]},
                        "valeur_source": {FEUILLE_DOC_2011: forage_doc["valeur_source"]},
                    }
                )

    # Flat list d'horizons pour le compteur (l'entité forage porte ses propres horizons).
    horizons = []
    for forage in forages:
        for horizon in forage.get("horizons", []):
            horizons.append(
                {
                    "cle_puits": forage["cle_puits"],
                    "annee": forage["annee"],
                    "rang": horizon.rang,
                    "formation": horizon.formation,
                    "sommet_m": horizon.sommet_m,
                    "base_m": horizon.base_m,
                    "source": getattr(horizon, "source", ""),
                }
            )

    # Conflits R9 : comparaison sur la valeur normalisée, valeurs brutes
    # au rapport d'arbitrage — aucune décision automatique.
    normaliseurs = {
        "statut": lambda v: normaliser_statut(v).valeur,
        "type": lambda v: normaliser_type(v).valeur,
        "bloc": lambda v: normaliser_bloc(v).valeur,
        "operateur": normaliser_cle_table,
    }
    conflits = []
    for attribut, valeurs_par_feuille in collecte_conflits.items():
        conflits.extend(
            detecter_conflits_attribut(
                valeurs_par_feuille, attribut, normaliser=normaliseurs[attribut]
            )
        )

    # Décisions métier versionnées (2.3.2.2) : un conflit arbitré est
    # appliqué à l'entité et sort du rapport d'arbitrage.
    conflits, arbitrages_appliques = _appliquer_arbitrages(
        puits, conflits, _charger_arbitrages(chemin_arbitrages)
    )

    compteurs = {
        "lignes_par_feuille": {
            feuille: extraction.nb_lignes_utiles
            for feuille, extraction in extractions.items()
        },
        "puits": len(puits),
        "puits_pivot": sum(1 for p in puits if p["dans_pivot"]),
        "puits_hors_pivot": sum(1 for p in puits if not p["dans_pivot"]),
        "forages": len(forages),
        "horizons": len(horizons),
        "quarantaine": len(quarantaine),
        "conflits": len(conflits),
        "arbitrages_appliques": arbitrages_appliques,
        "noms_composes": len(noms_composes),
    }
    return ResultatTransformation(
        puits=puits,
        forages=forages,
        horizons=horizons,
        referentiels={nom: sorted(valeurs) for nom, valeurs in referentiels.items()},
        conflits=conflits,
        noms_composes=noms_composes,
        quarantaine=quarantaine,
        compteurs=compteurs,
    )
