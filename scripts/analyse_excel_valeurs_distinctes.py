# -*- coding: utf-8 -*-
"""
Sous-tache 0.4.1.2 — Extraction des valeurs distinctes reelles du fichier Excel.

Pour chaque feuille :
  - valeurs distinctes (avec nombre d'occurrences) des colonnes de referentiel :
    statuts, types, blocs, operateurs, contracteurs, rigs, formations, horizons ;
  - comptage des valeurs manquantes (cellule vide) pour TOUTES les colonnes
    de la plage de donnees (couvre les colonnes cles : dates, coordonnees,
    TD, cout, etc.).

Le rapport complet est ecrit dans docs/analyse_0_4_1_2_valeurs_distinctes.md
(et non dans la console, pour eviter les timeouts de flux).

Lecture avec data_only=True : les formules sont lues comme valeurs calculees.
Aucune transformation n'est appliquee : les graphies sont restituees telles
quelles, encadrees de guillemets « » pour rendre visibles les espaces.
"""

import re
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

CHEMIN_EXCEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)
CHEMIN_RAPPORT = Path(r"D:\SIGFOR\docs\analyse_0_4_1_2_valeurs_distinctes.md")

# Lignes d'en-tete repetees dans 'Doc forage depuis 2011' (inventaire 0.4.1.1)
LIGNES_ENTETES_DOC_FORAGE = {6, 11, 25, 35, 47, 70, 87, 98, 108, 120, 132}
MOTIF_SECTION_ANNEE = re.compile(r"ann[eé]e", re.IGNORECASE)
MOTIF_TOTAL = re.compile(r"total|afe|co[uû]t", re.IGNORECASE)


def texte(valeur):
    """Represente la valeur brute en chaine, sans transformation (None -> None)."""
    if valeur is None:
        return None
    s = str(valeur)
    return s if s.strip() != "" else None


def libelle_colonne(feuille, lignes_entete, idx):
    """Reconstitue l'intitule d'une colonne depuis la ou les lignes d'en-tete."""
    morceaux = []
    for num in lignes_entete:
        v = feuille.cell(row=num, column=idx).value
        if v is not None and str(v).strip() != "":
            morceaux.append(str(v).strip())
    return " / ".join(morceaux) if morceaux else f"(col {idx} sans intitule)"


def lignes_donnees_standard(premiere, derniere):
    return list(range(premiere, derniere + 1))


def lignes_donnees_doc_forage(feuille, premiere, derniere):
    """Lignes de forage nommees : nom en colonne B, hors en-tetes repetes,
    hors marqueurs de section annuelle, hors lignes de totaux annuels."""
    lignes, totaux, sections = [], [], []
    for n in range(premiere, derniere + 1):
        if n in LIGNES_ENTETES_DOC_FORAGE:
            continue
        b = texte(feuille.cell(row=n, column=2).value)
        a = texte(feuille.cell(row=n, column=1).value)
        if b is None and a is None:
            continue
        marqueur = b or a or ""
        if MOTIF_SECTION_ANNEE.search(marqueur):
            sections.append(n)
            continue
        if b is None:
            continue
        if MOTIF_TOTAL.search(b):
            totaux.append(n)
            continue
        lignes.append(n)
    return lignes, totaux, sections


def valeurs_distinctes(feuille, lignes, idx, texte_seulement=False):
    """Counter des valeurs distinctes brutes d'une colonne sur les lignes donnees."""
    compteur = Counter()
    manquantes = 0
    for n in lignes:
        v = feuille.cell(row=n, column=idx).value
        s = texte(v)
        if s is None:
            manquantes += 1
            continue
        if texte_seulement and not isinstance(v, str):
            continue
        compteur[s] += 1
    return compteur, manquantes


def section_distinctes(sortie, feuille, lignes_entete, lignes, colonnes, titre_feuille):
    sortie.append(f"\n## Feuille « {titre_feuille} » — valeurs distinctes\n")
    sortie.append(f"Lignes de donnees analysees : **{len(lignes)}**\n")
    for idx, (etiquette, texte_seul) in colonnes.items():
        intitule = libelle_colonne(feuille, lignes_entete, idx)
        compteur, manquantes = valeurs_distinctes(feuille, lignes, idx, texte_seul)
        note = (
            " *(valeurs texte uniquement — anomalies dans une colonne numerique)*"
            if texte_seul
            else ""
        )
        sortie.append(
            f"\n### {etiquette} — col {idx} (en-tete : « {intitule} »){note}\n"
        )
        sortie.append(
            f"- Valeurs distinctes : **{len(compteur)}** — manquantes : **{manquantes}** / {len(lignes)}\n"
        )
        if compteur:
            sortie.append("| Valeur brute | Occurrences |\n|---|---|\n")
            for val, nb in compteur.most_common():
                val_md = val.replace("|", "\\|").replace("\n", "⏎")
                sortie.append(f"| «{val_md}» | {nb} |\n")


def section_manquants(sortie, feuille, lignes_entete, lignes, max_col, titre_feuille):
    sortie.append(f"\n## Feuille « {titre_feuille} » — manquants par colonne\n")
    sortie.append(
        "| Col | En-tete | Renseignees | Manquantes | % manquant |\n|---|---|---|---|---|\n"
    )
    for idx in range(1, max_col + 1):
        intitule = libelle_colonne(feuille, lignes_entete, idx)
        if intitule.startswith("(col") and all(
            texte(feuille.cell(row=n, column=idx).value) is None for n in lignes
        ):
            continue  # colonne sans intitule et entierement vide : ignoree
        nb_ok = sum(
            1
            for n in lignes
            if texte(feuille.cell(row=n, column=idx).value) is not None
        )
        nb_manq = len(lignes) - nb_ok
        pct = 100.0 * nb_manq / len(lignes) if lignes else 0.0
        intitule_md = intitule.replace("|", "\\|")
        sortie.append(
            f"| {idx} | {intitule_md} | {nb_ok} | {nb_manq} | {pct:.0f} % |\n"
        )


def principal():
    if not CHEMIN_EXCEL.exists():
        print(f"ERREUR : fichier introuvable : {CHEMIN_EXCEL}")
        sys.exit(1)

    classeur = load_workbook(CHEMIN_EXCEL, data_only=True, read_only=False)
    sortie = [
        "# Rapport 0.4.1.2 — Valeurs distinctes reelles et manquants\n",
        f"\nFichier source : `{CHEMIN_EXCEL.name}`\n",
        "\nLes valeurs sont restituees **brutes** entre guillemets «» (les espaces sont significatifs).\n",
    ]

    # ----- Feuille 1 : Puits Chrono (en-tete L4, donnees L5-301) -----
    f1 = classeur["Puits Chrono"]
    lignes1 = lignes_donnees_standard(5, 301)
    section_distinctes(
        sortie,
        f1,
        [4],
        lignes1,
        {
            11: ("STATUT", False),
            12: ("TYPE", False),
            15: ("BLOCS", False),
            17: ("OPERATEURS", False),
            5: ("Profondeur d'eau (ft) — valeurs texte", True),
        },
        "Puits Chrono",
    )
    section_manquants(sortie, f1, [4], lignes1, min(f1.max_column, 25), "Puits Chrono")

    # ----- Feuille 2 : Puits forés depuis 1956 (en-tete L7-8, donnees L9-304) -----
    f2 = classeur["Puits forés depuis 1956"]
    lignes2 = lignes_donnees_standard(9, 304)
    section_distinctes(
        sortie,
        f2,
        [7, 8],
        lignes2,
        {
            13: ("STATUT / Resultats", False),
            14: ("TYPE", False),
            17: ("FORMATION au T.D", False),
            18: ("HORIZONS FORES", False),
            19: ("BLOC", False),
            20: ("OPERATEUR", False),
            21: ("CONTRACTEUR DE FORAGE", False),
        },
        "Puits forés depuis 1956",
    )
    section_manquants(
        sortie, f2, [7, 8], lignes2, min(f2.max_column, 25), "Puits forés depuis 1956"
    )

    # ----- Feuille 3 : Puits par blocs (en-tete L2, donnees L3-306) -----
    f3 = classeur["Puits par blocs"]
    lignes3 = lignes_donnees_standard(3, 306)
    section_distinctes(
        sortie,
        f3,
        [2],
        lignes3,
        {
            16: ("STATUS", False),
            17: ("TYPE", False),
            20: ("FORMATION au T.D", False),
            21: ("BLOCS", False),
            23: ("OPERATEUR", False),
        },
        "Puits par blocs",
    )
    section_manquants(sortie, f3, [2], lignes3, 25, "Puits par blocs")

    # ----- Feuille 4 : Doc forage depuis 2011 -----
    f4 = classeur["Doc forage depuis 2011"]
    lignes4, totaux, sections = lignes_donnees_doc_forage(f4, 5, f4.max_row)
    sortie.append("\n## Feuille « Doc forage depuis 2011 » — delimitation\n")
    sortie.append(f"- Lignes de forage nommees retenues : **{len(lignes4)}**\n")
    sortie.append(
        f"- Lignes de totaux/AFE exclues : **{len(totaux)}** (lignes {totaux})\n"
    )
    sortie.append(
        f"- Marqueurs de section annuelle : **{len(sections)}** (lignes {sections})\n"
    )
    section_distinctes(
        sortie,
        f4,
        [6],
        lignes4,
        {
            4: ("TYPE", False),
            5: ("BLOC", False),
            6: ("OPERATEUR", False),
            7: ("TYPE ET NOM DU RIG", False),
            18: ("OBJECTIF", False),
            19: ("HORIZONS FORES", False),
        },
        "Doc forage depuis 2011",
    )
    section_manquants(
        sortie, f4, [6], lignes4, min(f4.max_column, 25), "Doc forage depuis 2011"
    )

    CHEMIN_RAPPORT.parent.mkdir(parents=True, exist_ok=True)
    CHEMIN_RAPPORT.write_text("".join(sortie), encoding="utf-8")
    print(
        f"OK — rapport ecrit : {CHEMIN_RAPPORT} ({CHEMIN_RAPPORT.stat().st_size / 1024:.1f} Ko)"
    )


if __name__ == "__main__":
    principal()
