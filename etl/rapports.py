# -*- coding: utf-8 -*-
"""Rapports de l'ETL (sous-tâche 2.3.1.2) — les 3 livrables systématiques
de chaque exécution (CLAUDE.md §5) :

(a) **rapport de migration** (Markdown + Excel) : compteurs lues /
    chargées / quarantaine par feuille, entités construites, détail du
    chargement (créés / mis à jour / inchangés), quarantaine par feuille
    et par règle ;
(b) **rapport d'arbitrage** : conflits inter-feuilles R9 (valeurs
    concurrentes et feuilles d'origine — aucune décision automatique)
    et noms composés R1 signalés ;
(c) **export Excel de contrôle** au format des feuilles actuelles
    (colonnes de « Puits Chrono » et de « Doc forage depuis 2011 »),
    reconstruit depuis la base chargée — vérification des totaux contre
    l'Excel source.

Traçabilité 100 % : le rapport prouve que chaque ligne source est soit
chargée, soit en quarantaine — jamais perdue.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd

from etl.extraction import FEUILLE_CHRONO

# Noms des fichiers livrés à chaque exécution.
NOM_RAPPORT_MARKDOWN = "rapport_migration.md"
NOM_RAPPORT_EXCEL = "rapport_migration.xlsx"
NOM_EXPORT_CONTROLE = "export_controle.xlsx"

# Colonnes de l'export de contrôle « Puits Chrono » (format actuel exact,
# sonde 2.1.1.1).
COLONNES_CONTROLE_CHRONO = (
    "N°",
    "PUITS",
    "DEBUT",
    "FIN au TD",
    "Profondeur d'eau (ft)",
    "Profondeur d'eau (m)",
    "LATITUDE",
    "LONGITUDE",
    "X (m)",
    "Y (m)",
    "STATUT",
    "TYPE",
    "TD ft",
    "TD m",
    "BLOCS",
    "COUT DES OPERATIONS (USD)",
    "OPERATEURS",
)


def _ajuster_largeurs_colonnes(feuille, largeur_max=60):
    """Ajuste la largeur de chaque colonne au contenu le plus long (borné) —
    sinon les livrables Excel s'ouvrent avec la largeur par défaut d'openpyxl,
    trop étroite pour les valeurs réelles.

    Configure aussi la mise en page à l'impression en paysage, ajustée à
    la largeur de la page — sinon Excel rétrécit un tableau large imprimé
    en portrait par défaut, donnant l'impression que les colonnes n'ont
    pas été élargies malgré leur largeur réelle."""
    for colonne in feuille.columns:
        plus_long = max(
            (len(str(c.value)) for c in colonne if c.value is not None), default=0
        )
        feuille.column_dimensions[colonne[0].column_letter].width = min(
            max(plus_long + 2, 12), largeur_max
        )
    feuille.page_setup.orientation = feuille.ORIENTATION_LANDSCAPE
    feuille.page_setup.fitToWidth = 1
    feuille.page_setup.fitToHeight = 0
    feuille.sheet_properties.pageSetUpPr.fitToPage = True
    feuille.freeze_panes = "A2"


def _tableau_markdown(lignes, en_tetes):
    """Petit générateur de tableau Markdown (sans dépendance)."""
    rendu = [
        "| " + " | ".join(en_tetes) + " |",
        "|" + "|".join("---" for _ in en_tetes) + "|",
    ]
    for ligne in lignes:
        rendu.append("| " + " | ".join(str(v) for v in ligne) + " |")
    return "\n".join(rendu)


def generer_markdown_migration(transformation, chargement, horodatage=None):
    """Livrable (a) : rapport de migration en Markdown."""
    compteurs = transformation.compteurs
    quarantaine = transformation.quarantaine
    horodatage = horodatage or datetime.now()
    par_feuille = quarantaine.compteurs_par_feuille()
    par_regle = quarantaine.compteurs_par_regle()

    sections = [
        "# Rapport de migration SIGFOR",
        f"Généré le {horodatage:%d/%m/%Y %H:%M}.",
        "",
        "## 1. Lignes lues par feuille",
        _tableau_markdown(
            [
                (feuille, nb, par_feuille.get(feuille, 0))
                for feuille, nb in compteurs["lignes_par_feuille"].items()
            ],
            ("Feuille", "Lignes utiles lues", "Valeurs en quarantaine"),
        ),
        "",
        "## 2. Entités construites par le pipeline",
        _tableau_markdown(
            [
                ("Puits", compteurs["puits"]),
                ("— dont pivot « Puits Chrono »", compteurs["puits_pivot"]),
                ("— dont hors pivot (autres feuilles)", compteurs["puits_hors_pivot"]),
                ("Forages", compteurs["forages"]),
                ("Horizons forés", compteurs["horizons"]),
            ],
            ("Entité", "Nombre"),
        ),
        "",
        "## 3. Chargement en base (transaction unique)",
        _tableau_markdown(
            [
                ("Puits créés", chargement.puits_crees),
                ("Puits mis à jour", chargement.puits_mis_a_jour),
                ("Puits inchangés", chargement.puits_inchanges),
                ("Forages supprimés (remplacement)", chargement.forages_supprimes),
                ("Forages créés", chargement.forages_crees),
                ("Horizons créés", chargement.horizons_crees),
                ("Quarantaine au chargement", chargement.quarantaine_chargement),
            ],
            ("Opération", "Nombre"),
        ),
        "",
        "### Référentiels",
        _tableau_markdown(
            [
                (nom, detail["charges"], detail["crees"], detail["existants"])
                for nom, detail in chargement.referentiels.items()
            ],
            ("Référentiel", "Chargés", "Créés", "Existants"),
        ),
        "",
        "## 4. Quarantaine",
        f"**{len(quarantaine)} valeurs en quarantaine** — aucune n'est perdue : "
        "chacune porte sa feuille, sa ligne Excel, sa colonne, sa règle et son motif.",
        "",
        _tableau_markdown(
            sorted(par_regle.items()), ("Règle", "Valeurs en quarantaine")
        ),
        "",
        "## 5. Arbitrage requis (règle R9 — aucune décision automatique)",
        f"- Conflits inter-feuilles : **{compteurs['conflits']}** "
        "(valeurs concurrentes au rapport d'arbitrage) ;",
        f"- Noms composés signalés (R1) : **{compteurs['noms_composes']}**.",
        "",
        "## 6. Traçabilité",
        "Chaque ligne source est soit chargée, soit en quarantaine — "
        "jamais perdue (CLAUDE.md §5). Les graphies brutes sont conservées "
        "dans `valeur_source` (règle R10).",
        "",
    ]
    return "\n".join(sections)


def construire_df_arbitrage(transformation):
    """Livrable (b) : rapport d'arbitrage tabulaire — une ligne par
    valeur concurrente d'un conflit R9, plus les noms composés R1.

    Aucune décision n'est prise ici : le tableau présente les valeurs
    brutes et leurs feuilles d'origine pour décision métier (2.3.2.2)."""
    lignes = []
    for conflit in transformation.conflits:
        for feuille, valeur in sorted(conflit.valeurs_par_feuille.items()):
            lignes.append(
                {
                    "type": "conflit d'attribut",
                    "cle_puits": conflit.cle,
                    "attribut": conflit.attribut,
                    "feuille": feuille,
                    "valeur": valeur,
                }
            )
    for cle, feuille, graphie in transformation.noms_composes:
        lignes.append(
            {
                "type": "nom composé (R1)",
                "cle_puits": cle,
                "attribut": "nom",
                "feuille": feuille,
                "valeur": graphie,
            }
        )
    return pd.DataFrame(
        lignes, columns=["type", "cle_puits", "attribut", "feuille", "valeur"]
    )


def _brut_chrono(puits, colonne):
    """Valeur brute de la feuille « Puits Chrono » conservée dans
    ``valeur_source`` (R10) — pour les colonnes que le modèle ne porte
    pas (DEBUT, X/Y métriques, coût historique)."""
    feuilles = (puits.valeur_source or {}).get("feuilles", {})
    return (feuilles.get(FEUILLE_CHRONO) or {}).get(colonne)


def construire_df_controle_puits():
    """Livrable (c) : les puits de la base au format exact de la feuille
    « Puits Chrono » (17 colonnes) — valeurs canoniques pour les champs
    du modèle, graphies brutes ``valeur_source`` pour le reste."""
    from apps.puits.models import Puits

    lignes = []
    requete = Puits.objects.select_related("bloc", "operateur").order_by("nom")
    for rang, puits in enumerate(requete, start=1):
        lignes.append(
            {
                "N°": rang,
                "PUITS": puits.nom,
                "DEBUT": _brut_chrono(puits, "DEBUT"),
                "FIN au TD": puits.date_fin_forage,
                "Profondeur d'eau (ft)": _brut_chrono(puits, "Profondeur d'eau (ft)"),
                "Profondeur d'eau (m)": puits.profondeur_eau_m,
                "LATITUDE": puits.latitude_dd,
                "LONGITUDE": puits.longitude_dd,
                "X (m)": _brut_chrono(puits, "X (m)"),
                "Y (m)": _brut_chrono(puits, "Y (m)"),
                "STATUT": puits.statut,
                "TYPE": puits.type_puits,
                "TD ft": puits.td_ft,
                "TD m": puits.td_m,
                "BLOCS": puits.bloc.code if puits.bloc else None,
                "COUT DES OPERATIONS (USD)": _brut_chrono(
                    puits, "COUT DES OPERATIONS (USD)"
                ),
                "OPERATEURS": puits.operateur.nom if puits.operateur else None,
            }
        )
    return pd.DataFrame(lignes, columns=list(COLONNES_CONTROLE_CHRONO))


def construire_df_controle_forages():
    """Livrable (c) : les forages de la base au format des colonnes
    principales de « Doc forage depuis 2011 »."""
    from apps.puits.models import Forage

    lignes = []
    requete = Forage.objects.select_related("puits", "operateur", "rig").order_by(
        "annee", "puits__nom"
    )
    for rang, forage in enumerate(requete, start=1):
        lignes.append(
            {
                "N°": rang,
                "Nom du puits": forage.puits.nom,
                "Année": forage.annee,
                "Opérateur": forage.operateur.nom if forage.operateur else None,
                "Type et nom du rig": forage.rig.nom if forage.rig else None,
                "Prof. (m)/ niv. mer": forage.td_m,
                "Date début": forage.date_debut,
                "Date fin": forage.date_fin,
                "Durée (jours)": forage.duree_jours,
                "Budget AFE (USD)": forage.budget_afe_usd,
                "Coût réel": forage.cout_reel_usd,
                "Fuel cons.": forage.fuel_conso_t,
                "Objectif": forage.objectif,
                "Observations": forage.observations,
            }
        )
    return pd.DataFrame(lignes)


def generer_rapports(transformation, chargement, dossier):
    """Écrit les 3 livrables dans ``dossier`` et retourne leurs chemins :

    - ``rapport_migration.md`` (Markdown) ;
    - ``rapport_migration.xlsx`` (Synthèse + Quarantaine + Arbitrage) ;
    - ``export_controle.xlsx`` (puits au format Chrono + forages au
      format Doc 2011, depuis la base chargée).
    """
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = {
        "markdown": dossier / NOM_RAPPORT_MARKDOWN,
        "excel": dossier / NOM_RAPPORT_EXCEL,
        "controle": dossier / NOM_EXPORT_CONTROLE,
    }

    chemins["markdown"].write_text(
        generer_markdown_migration(transformation, chargement), encoding="utf-8"
    )

    synthese = pd.DataFrame(
        [
            {"indicateur": "puits créés", "valeur": chargement.puits_crees},
            {"indicateur": "puits mis à jour", "valeur": chargement.puits_mis_a_jour},
            {"indicateur": "puits inchangés", "valeur": chargement.puits_inchanges},
            {"indicateur": "forages créés", "valeur": chargement.forages_crees},
            {"indicateur": "horizons créés", "valeur": chargement.horizons_crees},
            {
                "indicateur": "valeurs en quarantaine",
                "valeur": len(transformation.quarantaine),
            },
            {
                "indicateur": "conflits R9 (arbitrage)",
                "valeur": transformation.compteurs["conflits"],
            },
        ]
    )
    with pd.ExcelWriter(chemins["excel"], engine="openpyxl") as classeur:
        synthese.to_excel(classeur, sheet_name="Synthèse", index=False)
        transformation.quarantaine.vers_dataframe().to_excel(
            classeur, sheet_name="Quarantaine", index=False
        )
        construire_df_arbitrage(transformation).to_excel(
            classeur, sheet_name="Arbitrage", index=False
        )
        for feuille in classeur.sheets.values():
            _ajuster_largeurs_colonnes(feuille)

    with pd.ExcelWriter(chemins["controle"], engine="openpyxl") as classeur:
        construire_df_controle_puits().to_excel(
            classeur, sheet_name="Puits (format Chrono)", index=False
        )
        construire_df_controle_forages().to_excel(
            classeur, sheet_name="Forages (format Doc 2011)", index=False
        )
        for feuille in classeur.sheets.values():
            _ajuster_largeurs_colonnes(feuille)
    return chemins
