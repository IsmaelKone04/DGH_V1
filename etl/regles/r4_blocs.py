# -*- coding: utf-8 -*-
"""Règle R4 — normalisation des codes de bloc pétrolier.

Spécification (CLAUDE.md §5, R4 ; table validée 0.4.1.3 §3) : regex
``^CI[\\s\\-_]*(\\d{1,3})$`` (insensible à la casse, espaces réduits)
→ format canonique ``CI-NNN``. Les zéros de tête sont CONSERVÉS
(« CI - 01 » → CI-01, distinct de CI-1) — §3.3 de la table validée.

Arbitrages intégrés (0.4.1.3 §3.2) :
- numéro nu (« 508 », « 519 » dans la colonne BLOCS de « Puits par
  blocs ») → complété en ``CI-NNN``, la colonne étant sémantiquement un
  bloc et ces numéros existant ailleurs avec le préfixe CI. La graphie
  source est conservée (``ValeurNormalisee.source``) et le rapport de
  migration listera les compléments ;
- « onshore » dans la colonne BLOC (1956, 1 occ.) → quarantaine (ce n'est
  pas un bloc ; alimentera éventuellement ``environnement`` après
  arbitrage).

Vérifié sur le fichier réel (sonde 2.2.1.3) : 143 graphies distinctes sur
les 4 feuilles → 40 blocs canoniques (exactement ceux semés en base par la
migration ``referentiels.0002_donnees_initiales``) ; seule « onshore »
part en quarantaine.
"""

import re

from etl.regles.communs import ValeurNormalisee

#: Graphies reconnues : « CI-520 », « CI - 26 », « CI  -505 », « CI- 103 »,
#: « CI-_802 », « ci 520 »… (toutes les graphies réelles relevées).
MOTIF_BLOC = re.compile(r"^CI[\s\-_]*(\d{1,3})$", re.IGNORECASE)
#: Numéro nu dans une colonne bloc (arbitrage 0.4.1.3 §3.2).
MOTIF_NUMERO_NU = re.compile(r"^\d{1,3}$")


def normaliser_bloc(brut):
    """R4 — code canonique ``CI-NNN`` d'une graphie source de bloc.

    Exemples réels : « CI - 11 » → CI-11 ; « CI -520 » → CI-520 ;
    « CI-_101 » → CI-101 ; « CI - 01 » → CI-01 (zéro de tête conservé) ;
    « 508 » → CI-508 (complément arbitré) ; « onshore » → quarantaine.

    Retourne un :class:`~etl.regles.communs.ValeurNormalisee` (quarantaine
    si graphie non reconnue, ``None`` sans quarantaine si source vide —
    R10).
    """
    if brut is None:
        return ValeurNormalisee(valeur=None, source=brut)
    texte = " ".join(str(brut).split())
    if not texte:
        return ValeurNormalisee(valeur=None, source=brut)
    correspondance = MOTIF_BLOC.match(texte)
    if correspondance:
        return ValeurNormalisee(valeur=f"CI-{correspondance.group(1)}", source=brut)
    if MOTIF_NUMERO_NU.match(texte):
        return ValeurNormalisee(valeur=f"CI-{texte}", source=brut)
    return ValeurNormalisee(
        valeur=None,
        source=brut,
        en_quarantaine=True,
        motif=f"bloc non reconnu (format attendu CI-NNN) : « {brut} »",
    )
