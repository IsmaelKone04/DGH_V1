# Tables de correspondance R2 / R3 / R4 (sous-tâche 0.4.1.3)

> **Statut : VALIDÉ le 2026-06-11** (validation utilisateur par délégation :
> « si tu estimes que ces tables sont justes alors je valide » — un arbitrage
> amélioré : «positif» → `POSITIF` au lieu d'`INCONNU`, voir §1.2).
> Construites exclusivement à partir des graphies réelles relevées dans le fichier
> `Base de données actualisée forages réalisés_2025 - VF(1).xlsx`
> (rapport `docs/analyse_0_4_1_2_valeurs_distinctes.md`).
> Aucune table ne sera utilisée dans le code avant validation.
> Toute valeur absente de ces tables ira en **quarantaine** (jamais de rejet silencieux).

---

## 1. Table R2 — STATUTS

Valeurs canoniques retenues (ENUM PostgreSQL via `choices` Django) :
`SEC`, `GAZ`, `HUILE`, `GAZ_HUILE`, `GAZ_CONDENSAT`, `POSITIF`, `EN_SERVICE`,
`ABANDON`, `INCONNU`.

### 1.1 Correspondances proposées (toutes les graphies sont issues du fichier)

| Graphie source (brute) | Feuille(s) d'origine | Occurrences | → Canonique |
|---|---|---|---|
| «SEC» | Chrono, 1956, Par blocs | 75+71+78 | SEC |
| «Sec» | Chrono, 1956, Par blocs | 1+2+3 | SEC |
| «sec» | 1956 | 6 | SEC |
| «Negatif» | Chrono, 1956 | 4+4 | SEC |
| «NEGATIF» | Par blocs | 1 | SEC |
| «GAZ» | Chrono, 1956, Par blocs | 28+22+37 | GAZ |
| «gaz» | Chrono, 1956 | 6+6 | GAZ |
| «GAZ » *(espace final)* | Chrono, Par blocs | 3+4 | GAZ |
| «HUILE» | Chrono, 1956, Par blocs | 116+54+127 | HUILE |
| «Huile» | Chrono, 1956 | 1+27 | HUILE |
| «GAZ / HUILE» | Chrono, 1956, Par blocs | 37+20+40 | GAZ_HUILE |
| «GAZ & HUILE» | Chrono | 2 | GAZ_HUILE |
| «GAZ / COND» | Chrono | 1 | GAZ_CONDENSAT |
| «En service» | Chrono, 1956 | 2+2 | EN_SERVICE |
| «NA» | Chrono, 1956, Par blocs | 1+1+1 | INCONNU |
| *(cellule vide)* | toutes | 18 / 43 / 11 | NULL (R10 — inconnu) |

### 1.2 Cas arbitrés (validation utilisateur du 2026-06-11, par délégation)

| Graphie source | Feuille | Occ. | Décision retenue | Justification |
|---|---|---|---|---|
| «positif» | 1956 | 38 | valeur canonique **`POSITIF`** (découverte non précisée) | un puits « positif » est une découverte avérée dont seul le fluide est inconnu ; le fondre dans `INCONNU` détruirait une information réelle (contraire à R10). Le rapprochement R9 avec Puits Chrono affinera puits par puits. |
| «ABANDON» | Chrono (2), Par blocs (1) | 3 | valeur canonique **`ABANDON`** | statut métier réel, distinct des résultats de découverte |
| «CONDENSAT» | Par blocs | 1 | **`GAZ_CONDENSAT`** | cohérent avec «GAZ / COND» |

---

## 2. Table R3 — TYPES

Valeurs canoniques proposées :
`EXPLORATION`, `DEVELOPPEMENT`, `EVALUATION`, `PRODUCTION`, `INJECTION`.

### 2.1 Correspondances proposées

| Graphie source (brute) | Feuille(s) d'origine | Occurrences | → Canonique |
|---|---|---|---|
| «Expl» | Chrono, 1956, Par blocs | 115+122+132 | EXPLORATION |
| «Explo» | Chrono, 1956, Par blocs, Doc 2011 | 3+4+2+21 | EXPLORATION |
| «explo» | Chrono, 1956 | 8+8 | EXPLORATION |
| «EXPL» | Par blocs | 4 | EXPLORATION |
| «Exp» | Doc 2011 | 5 | EXPLORATION |
| «exploration» | 1956 | 3 | EXPLORATION |
| «Eploration» *(faute)* | Doc 2011 | 6 | EXPLORATION |
| «Dével» | Chrono, 1956, Par blocs, Doc 2011 | 74+121+132+20 | DEVELOPPEMENT |
| «Devel» | Chrono, 1956 | 14+14 | DEVELOPPEMENT |
| «DEV» | Chrono, Par blocs | 48+4 | DEVELOPPEMENT |
| «Eval» | Chrono, 1956, Par blocs, Doc 2011 | 6+5+6+12 | EVALUATION |
| «EVAL» | Chrono, Par blocs | 3+5 | EVALUATION |
| «évaluation» | 1956 | 1 | EVALUATION |
| «PROD» | Chrono, 1956, Par blocs | 23+9+6 | PRODUCTION |
| «Prod» | Doc 2011 | 20 | PRODUCTION |
| «INJ» | Chrono, 1956, Par blocs | 3+2+1 | INJECTION |
| «Inject» | Doc 2011 | 3 | INJECTION |
| *(cellule vide)* | 1956, Par blocs, Doc 2011 | 7 / 2 / 1 | NULL (R10) |

### 2.2 Cas arbitrés (validation utilisateur du 2026-06-11, par délégation)

| Graphie source | Feuille | Occ. | Décision retenue | Justification |
|---|---|---|---|---|
| «Pod» | Doc 2011 | 2 | **`PRODUCTION`** | faute de frappe de « Prod » (même feuille que la faute avérée « Eploration », « Prod » y est la graphie dominante) ; les 2 puits concernés seront signalés dans le rapport de migration |
| «Expl/Dével» | Par blocs | 3 | **quarantaine** + rapport d'arbitrage | un puits Expl reclassé Dével est une réalité métier à trancher cas par cas |
| «Expl/Eval» | Par blocs | 2 | **quarantaine** + rapport d'arbitrage | idem |
| «MISE EN PROD» | Par blocs | 3 | **quarantaine** | décrit un état d'exploitation, pas un type de forage |
| «RENDU/PROD» | Par blocs | 1 | **quarantaine** | idem |
| «ABANDON» *(dans la colonne TYPE)* | Par blocs | 1 | **quarantaine** | c'est un statut, pas un type |

---

## 3. Table R4 — BLOCS

### 3.1 Règle de normalisation proposée

Format canonique : **`CI-NNN`** (chiffres conservés tels quels, y compris le zéro
de tête : «CI - 01» → `CI-01`).

Expression régulière (insensible à la casse, appliquée après `strip()`) :

```
^CI[\s\-_]*(\d{1,3})$   →   CI-<groupe 1>
```

Elle couvre toutes les graphies observées : `CI - 26`, `CI-26`, `CI -519`,
`CI  -505` (double espace), `CI- 103`, `CI-_802` (underscore), `CI - 705`, etc.
→ 45 graphies (Chrono) + 35 (1956) + 37 (Par blocs) + 26 (Doc 2011) se réduisent
à **~40 blocs canoniques distincts**.

### 3.2 Cas arbitrés (validation utilisateur du 2026-06-11, par délégation)

| Graphie source | Feuille | Occ. | Décision retenue | Justification |
|---|---|---|---|---|
| «508», «519» *(sans préfixe CI)* | Par blocs | 1+1 | compléter en **`CI-508` / `CI-519`** | la colonne est « BLOCS » et ces numéros existent ailleurs avec le préfixe CI |
| «onshore» *(dans la colonne BLOC)* | 1956 | 1 | **quarantaine** | ce n'est pas un bloc ; alimentera éventuellement `environnement` après arbitrage |
| Conflit inter-feuilles VITRE-1 : bloc «CI-303» (1956) vs «CI -520» (Chrono) | 1956 / Chrono | — | **rapport d'arbitrage R9** (aucune décision automatique) | divergence métier inter-feuilles |

### 3.3 Remarque sur le zéro de tête

Le fichier distingue `CI-01`, `CI-02`, `CI-11`, `CI-12`… La normalisation **ne
supprime pas** les zéros de tête (`01` ≠ `1`) : la graphie numérique source est
conservée à l'identique dans le code canonique.

---

## 4. Devenir de ces tables

Après validation :
- elles seront versionnées en YAML (`etl/correspondances.yaml`) et consommées par
  les modules `etl/regles/r2_statuts.py`, `r3_types.py`, `r4_blocs.py` (Phase 2) ;
- les valeurs canoniques alimenteront les `choices` des modèles Django (Phase 1) ;
- chaque entrée fera l'objet d'un test unitaire (une graphie réelle → sa valeur
  canonique ; une graphie inconnue → quarantaine).
