# Référentiels initiaux (sous-tâche 1.3.1.1)

> Valeurs chargées par la migration de données
> `apps/referentiels/migrations/0002_donnees_initiales.py`.
> **Construites exclusivement** à partir des graphies réelles du fichier
> `Base de données actualisée forages réalisés_2025 - VF(1).xlsx`
> (rapport `docs/analyse_0_4_1_2_valeurs_distinctes.md`) et des tables
> R2/R3/R4 validées (`docs/tables_correspondance_R2_R3_R4.md`).
> Les cas demandant un jugement métier sont listés en §4 et soumis à
> validation utilisateur ; en cas de correction, la migration est amendée.
>
> Périmètre : blocs, opérateurs, formations (périmètre fixé par le plan
> 1.3.1.1). Les rigs (30 graphies très bruitées) et contracteurs (colonne
> 100 % vide) seront alimentés par l'ETL en Phase 2.

---

## 1. BLOCS — 40 codes canoniques

Obtenus en appliquant la regex R4 validée `^CI[\s\-_]*(\d{1,3})$` (après
`strip()`, insensible à la casse, zéros de tête conservés) à l'union des
graphies des 4 feuilles (45 + 35 + 37 + 26 graphies brutes), plus les deux
cas arbitrés en 0.4.1.3 (« 508 », « 519 » sans préfixe → CI-508, CI-519).
La graphie « onshore » (colonne BLOC, feuille 1956) est exclue (quarantaine,
décision 0.4.1.3).

```
CI-01  CI-02  CI-11  CI-12  CI-24  CI-26  CI-27  CI-40
CI-100 CI-101 CI-102 CI-103 CI-104 CI-105 CI-112
CI-202 CI-203 CI-205
CI-300 CI-301 CI-302 CI-303
CI-401
CI-500 CI-503 CI-504 CI-505 CI-508 CI-513 CI-514 CI-515 CI-516
CI-519 CI-520 CI-521 CI-522 CI-527 CI-528
CI-705 CI-802
```

`zone` (onshore/offshore) : **NULL pour tous** — non dérivable du fichier
(règle R10 : jamais de valeur inventée). La mention « Onshore » de la colonne
profondeur d'eau (feuille Chrono) alimentera `Puits.environnement` (R6),
pas la zone du bloc.

## 2. OPÉRATEURS — 14 noms canoniques

Style canonique : MAJUSCULES (graphie dominante du fichier).

| Canonique | Graphies sources couvertes (feuilles) |
|---|---|
| ANADARKO | «ANADARKO», «Anadarko», «Anardako» *(faute, cf. §4)* |
| CNR | «CNR», «       CNR», «C&L N. Resources» *(cf. §4)* |
| EDISON | «EDISON» |
| ENI | «ENI», «Eni C I », «ENI C I » |
| FOXTROT | «FOXTROT», «Foxtrot», «Foxtrot » |
| LUKOIL | «LUKOIL», «Lukoil», «LUKOIL » |
| OPHIR | «OPHIR» |
| PETROCI | «PETROCI HOLDING», «PETROCI CI-11» *(cf. §4)* |
| RIALTO | «RIALTO», «Rialto» |
| TOTAL | «TOTAL», «TOTAL E,P,», «Total E.P.», «TOTAL E.P.», «Total EPCI», «TOTAL E&P» *(cf. §4)* |
| TULLOW | «Tullow» |
| VANCO | «Vanco» |
| VIOCO PETROLEUM | «VIOCO PETROLEUM» |
| VITOL | «VITOL» |

« Anadarko/Tullow » (1 occurrence, feuille 1956) n'est **pas** une entrée de
référentiel : deux opérateurs sur une même ligne → rapport d'arbitrage R9
en Phase 2.

## 3. FORMATIONS — 24 libellés canoniques

Style canonique : libellé français accentué à capitale initiale (cohérent
avec l'aide du modèle `Formation` : « Maestrichtien, Campanien, Albien »).
Sources : colonnes « FORMATION au T.D » (feuilles 1956 et Par blocs, 33 + 27
graphies) + étages cités dans les horizons forés (feuille Doc 2011, règle R8).

| Canonique | Graphies sources couvertes |
|---|---|
| Albien | «ALBIEN», «albien», «Albien», «ALBIEN », «ALBIAN», «Albian» |
| Albien carbonaté | «Albien carbonaté», «Albien carbonate», «Albian carbonates» |
| Albien inférieur | «ALBIEN INF.», «ALBIEN INF» |
| Albo-Aptien | «ALBO/APTIEN», «APTO/ALBIEN», «ALBO-APTIEN» |
| Antécambrien | «ANTECAMBRIEN» |
| Aptien | «APTIEN» |
| Campanien | «Campanien» (horizons R8) |
| Cénomanien | «CENOMANIEN», «Cénomacien» *(faute, cf. §4)*, « CENOMANIEN.», «cénomanien», «CENOMANIAN», «Cenomanien» |
| Cénomanien inférieur | «CENOMA INF.», «CENOMANIEN INF» |
| Coniacien | «Conacien» *(faute)*, «Coniacian», «Santonien/Conacien» *(composé, ETL)* |
| Crétacé | «CRETACE» |
| Crétacé supérieur | «CRETACE SUP» |
| Éocène | «Eocène» (horizons R8) |
| Maestrichtien | «MAESTRICHTIEN», «Maestrichtien», «Maaestrichien» *(faute)* |
| Miocène | «Miocène» (horizons R8) |
| Paléocène | «Paleocène», «Paléoncène» *(faute récurrente, cf. §4)* |
| Paon A | «Paon A» |
| Post-Albien | «Post albien» |
| Sable diorite | «SABLE DIORITE» |
| Santonien | «Santonien» (composés + horizons R8) |
| Sénonien | «SENONIEN», «senonien» |
| Sénonien inférieur | «SENONIEN  INF.» |
| Sénonien supérieur | «SENONIEN SUP» |
| Turonien | «TURONIEN», «Turonien», «Turonian» |

Exclusions (→ quarantaine/arbitrage ETL, jamais des entrées de référentiel) :
- «#a» (valeur aberrante) ;
- «Base du campnien» (qualificatif + faute : à arbitrer en Phase 2) ;
- tous les libellés **composés** («Turonien/Cénomacien», «SENON. / CENOMA.»,
  «CENOMANIEN/ALBIEN», «MESTRICH. SUP. / CENOMANIEN INF.»,
  «CENOMANIEN    ALBIEN», etc.) : `formation_td` est une FK simple ; le
  composé sera décomposé ou arbitré par l'ETL (R8/R9).

## 4. Cas arbitrés soumis à validation (1.3.1.1)

| Cas | Décision proposée | Justification |
|---|---|---|
| «Anardako» (2 occ., 1956) | = ANADARKO | faute de frappe évidente, même feuille où ANADARKO domine |
| «C&L N. Resources» (2 occ., Doc 2011) | = CNR | CNR = Canadian Natural Resources ; graphie déformée du même groupe (« C&L N. Resources » ≈ « C. Natural Resources ») |
| «PETROCI CI-11» / «PETROCI HOLDING» | une seule entrée PETROCI | « CI-11 » est le bloc, pas le nom ; HOLDING = même entité |
| Variantes TOTAL (E,P, / E.P. / EPCI / E&P) | une seule entrée TOTAL | même compagnie (Total E&P Côte d'Ivoire) ; les graphies sources restent tracées dans `valeur_source` (R10) |
| «Cénomacien» (11 occ.) | = Cénomanien | faute récurrente d'un étage géologique réel (le « Cénomacien » n'existe pas) |
| «Paléoncène» (faute récurrente, Doc 2011) | = Paléocène | idem |
| Abréviations « INF. » / « SUP » | développées (« inférieur » / « supérieur ») | lisibilité du référentiel ; graphies sources tracées par l'ETL |
| `Bloc.zone` | NULL partout | non présent dans le fichier (R10) |

## 5. Traçabilité

- Chargement : `python manage.py migrate referentiels` (idempotent,
  `get_or_create`) ; retour arrière : `migrate referentiels 0001`.
- Les correspondances graphie source → canonique de ce document seront
  reprises dans `etl/correspondances.yaml` (Phase 2) avec un test unitaire
  par graphie.
