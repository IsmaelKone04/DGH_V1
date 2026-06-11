# -*- coding: utf-8 -*-
"""
Sous-tache 0.4.1.1 — Inventaire du fichier Excel source SIGFOR.

Pour chaque feuille du classeur :
  - dimensions declarees et reelles,
  - detection de la ligne d'en-tete,
  - noms et positions des colonnes,
  - nombre de lignes utiles (au moins une cellule non vide),
  - apercu des 5 premieres lignes de donnees.

Lecture avec data_only=True : les formules sont lues comme valeurs calculees.
"""

import sys
from pathlib import Path

from openpyxl import load_workbook

CHEMIN_EXCEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)

# Nombre max de colonnes a inspecter par feuille (garde-fou)
MAX_COLONNES = 40
# Nombre de lignes d'apercu
N_APERCU = 5


def tronquer(valeur, longueur=28):
    """Represente une cellule en chaine courte pour l'apercu."""
    if valeur is None:
        return ""
    texte = str(valeur)
    return texte if len(texte) <= longueur else texte[: longueur - 1] + "…"


def ligne_non_vide(feuille, num_ligne, max_col):
    """Vraie si la ligne contient au moins une cellule non vide."""
    for cellule in feuille[num_ligne][:max_col]:
        if cellule.value is not None and str(cellule.value).strip() != "":
            return True
    return False


def compter_cellules_texte(feuille, num_ligne, max_col):
    """Compte les cellules texte non vides d'une ligne (indice d'en-tete)."""
    n = 0
    for cellule in feuille[num_ligne][:max_col]:
        v = cellule.value
        if v is not None and isinstance(v, str) and v.strip() != "":
            n += 1
    return n


def detecter_ligne_entete(feuille, max_col, limite=15):
    """Heuristique : la ligne d'en-tete est la premiere ligne (parmi les
    `limite` premieres) comptant le plus de cellules texte non vides."""
    meilleur = (0, None)  # (nb_textes, num_ligne)
    for num in range(1, min(limite, feuille.max_row) + 1):
        nb = compter_cellules_texte(feuille, num, max_col)
        if nb > meilleur[0]:
            meilleur = (nb, num)
    return meilleur[1]


def analyser_feuille(feuille):
    max_col = min(feuille.max_column, MAX_COLONNES)
    print("=" * 100)
    print(f"FEUILLE : {feuille.title!r}")
    print(
        f"  Dimensions declarees : {feuille.max_row} lignes x {feuille.max_column} colonnes"
    )

    # Lignes utiles reelles
    lignes_utiles = [
        n for n in range(1, feuille.max_row + 1) if ligne_non_vide(feuille, n, max_col)
    ]
    if not lignes_utiles:
        print("  >>> FEUILLE VIDE")
        return
    print(
        f"  Lignes non vides : {len(lignes_utiles)} (de la ligne {lignes_utiles[0]} a la ligne {lignes_utiles[-1]})"
    )

    # Ligne d'en-tete
    entete = detecter_ligne_entete(feuille, max_col)
    print(f"  Ligne d'en-tete detectee (heuristique) : ligne {entete}")

    # Colonnes
    print("  Colonnes (position -> intitule) :")
    for idx, cellule in enumerate(feuille[entete][:max_col], start=1):
        v = cellule.value
        if v is not None and str(v).strip() != "":
            print(f"    col {idx:>2} ({cellule.coordinate}) : {tronquer(v, 60)}")

    # Lignes de donnees apres l'en-tete
    donnees = [n for n in lignes_utiles if n > entete]
    print(f"  Lignes de donnees apres l'en-tete : {len(donnees)}")

    # Apercu
    print(f"  Apercu des {N_APERCU} premieres lignes de donnees :")
    for n in donnees[:N_APERCU]:
        valeurs = [tronquer(c.value) for c in feuille[n][:max_col]]
        # retirer les colonnes vides en fin de ligne pour lisibilite
        while valeurs and valeurs[-1] == "":
            valeurs.pop()
        print(f"    L{n:>4} | " + " | ".join(valeurs))


def principal():
    if not CHEMIN_EXCEL.exists():
        print(f"ERREUR : fichier introuvable : {CHEMIN_EXCEL}")
        sys.exit(1)

    print(f"Fichier : {CHEMIN_EXCEL.name}")
    print(f"Taille  : {CHEMIN_EXCEL.stat().st_size / 1024:.1f} Ko")

    classeur = load_workbook(CHEMIN_EXCEL, data_only=True, read_only=False)
    print(f"Feuilles ({len(classeur.sheetnames)}) : {classeur.sheetnames}")

    for nom in classeur.sheetnames:
        analyser_feuille(classeur[nom])

    print("=" * 100)
    print("FIN DE L'INVENTAIRE")


if __name__ == "__main__":
    principal()
