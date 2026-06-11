# -*- coding: utf-8 -*-
"""Règle R9 — rapprochement inter-feuilles, doublons et conflits.

Spécification (CLAUDE.md §5, R9) : détection par clé R1 ; toute divergence
inter-feuilles sur un même attribut (ex. bloc de VITRE-1 : CI-520 dans
« Puits Chrono », CI-303 dans « Puits forés depuis 1956 ») ne fait l'objet
d'**aucune décision automatique** : elle est consignée au rapport
d'arbitrage avec les valeurs concurrentes et leurs feuilles d'origine.
"""

from dataclasses import dataclass, field

from etl.regles.r1_noms import cle_rapprochement


@dataclass
class Correspondance:
    """Un puits vu à travers les feuilles : clé R1 → graphies sources."""

    cle: str
    graphies_par_feuille: dict = field(default_factory=dict)

    @property
    def feuilles(self):
        return sorted(self.graphies_par_feuille)


@dataclass
class ConflitAttribut:
    """Divergence inter-feuilles sur un attribut d'un même puits.

    ``valeurs_par_feuille`` conserve les valeurs BRUTES concurrentes par
    feuille d'origine — matière première du rapport d'arbitrage (aucune
    valeur n'est choisie ici).
    """

    cle: str
    attribut: str
    valeurs_par_feuille: dict


def construire_table_rapprochement(noms_par_feuille):
    """R9 — table de rapprochement : clé R1 → graphies par feuille.

    ``noms_par_feuille`` : dict {nom_feuille: itérable de graphies brutes}.
    Les graphies sans clé (vides, ``None``) sont ignorées ici : les lignes
    correspondantes relèvent de la quarantaine (R10), pas du rapprochement.

    Retourne dict {cle: :class:`Correspondance`}.
    """
    table = {}
    for feuille, graphies in noms_par_feuille.items():
        for brut in graphies:
            cle = cle_rapprochement(brut)
            if cle is None:
                continue
            correspondance = table.setdefault(cle, Correspondance(cle=cle))
            liste = correspondance.graphies_par_feuille.setdefault(feuille, [])
            liste.append(brut)
    return table


def detecter_doublons_intra_feuille(table):
    """R9 — clés portées par plusieurs lignes d'une même feuille.

    Cas réel : « Rossignol-1X », « Pélican-1X » et « Paon 3 AR ST 2 »
    apparaissent deux fois dans « Doc forage depuis 2011 » (pour un puits,
    plusieurs forages sont légitimes ; pour le pivot « Puits Chrono », un
    doublon est un conflit de rapprochement → quarantaine/arbitrage).

    Retourne dict {feuille: {cle: [graphies en doublon]}}.
    """
    doublons = {}
    for cle, correspondance in table.items():
        for feuille, graphies in correspondance.graphies_par_feuille.items():
            if len(graphies) > 1:
                doublons.setdefault(feuille, {})[cle] = list(graphies)
    return doublons


def detecter_conflits_attribut(valeurs_par_feuille, attribut, normaliser=None):
    """R9 — divergences inter-feuilles sur un attribut donné.

    ``valeurs_par_feuille`` : dict {nom_feuille: {cle: valeur_brute}}.
    ``normaliser`` : fonction appliquée avant comparaison (ex. la
    normalisation R4 pour les blocs, afin que « CI -520 » et « CI-520 »
    ne soient pas un faux conflit) ; par défaut, comparaison sur le texte
    trimé. Les valeurs absentes (``None``/blanc) ne créent jamais de
    conflit (R10 : inconnu ≠ divergent).

    Retourne la liste des :class:`ConflitAttribut`, valeurs brutes
    conservées par feuille — aucune décision automatique.
    """
    if normaliser is None:

        def normaliser(valeur):
            return " ".join(str(valeur).split())

    conflits = []
    cles = set()
    for valeurs in valeurs_par_feuille.values():
        cles.update(valeurs)
    for cle in sorted(cles):
        presentes = {
            feuille: valeurs[cle]
            for feuille, valeurs in valeurs_par_feuille.items()
            if cle in valeurs
            and valeurs[cle] is not None
            and str(valeurs[cle]).strip() != ""
        }
        normalisees = {normaliser(v) for v in presentes.values()}
        if len(normalisees) > 1:
            conflits.append(
                ConflitAttribut(
                    cle=cle, attribut=attribut, valeurs_par_feuille=presentes
                )
            )
    return conflits
