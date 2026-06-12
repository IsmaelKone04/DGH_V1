# Rapport d'arbitrage de la migration — décisions métier requises

Généré depuis le fichier source (sous-tâche 2.3.2.2). Tant qu'un conflit
n'est pas arbitré dans `etl/arbitrages.yaml`, la valeur chargée est celle
du pivot « Puits Chrono » (à défaut : 1956, puis Par blocs) et le conflit
reste listé ici. Les graphies sources restent dans `valeur_source` (R10).

## Conflits « statut » (43)

| Clé R1 | Puits Chrono | Puits forés depuis 1956 | Puits par blocs |
|---|---|---|---|
| ACAJOU2X |  | Huile | SEC |
| ACAJOU2XST |  | Huile | SEC |
| AIGLE1X | ABANDON | SEC | Sec |
| ASSINIE1X | GAZ / HUILE | GAZ | GAZ / HUILE |
| BUFFALO1X | GAZ / HUILE | sec | GAZ / HUILE |
| CALAO1X |  | SEC | CONDENSAT |
| COLIBRI1X | SEC | SEC | HUILE |
| DIAMOND | HUILE | positif | HUILE |
| EMERALD | HUILE | positif | HUILE |
| GANYMEDE | HUILE | positif |  |
| GARNET | HUILE | positif | HUILE |
| GAZELLEP3ST2 |  | positif | GAZ / HUILE |
| GAZELLEP4 | GAZ | positif | GAZ |
| HOMARD1X | GAZ  | positif | GAZ  |
| HYDRA | HUILE | positif | HUILE |
| IVCO10 | HUILE | SEC | HUILE |
| IVCO5 | SEC | HUILE | SEC |
| IVCO7 | SEC | HUILE | SEC |
| IVCO8 | GAZ / HUILE | HUILE | GAZ / HUILE |
| IVCO9 | GAZ / HUILE | HUILE | GAZ / HUILE |
| IVOIRE1X | HUILE | positif | NA |
| KOSSIPO1X | HUILE | SEC | HUILE |
| LIONA5 | HUILE | SEC | HUILE |
| MAHIA1 | GAZ | positif | GAZ |
| MAHIA2 |  | positif | GAZ |
| MANTAB1 | GAZ | positif | GAZ |
| MARLINB1 | GAZ & HUILE | positif | GAZ / HUILE |
| MARLINB2 |  | positif | HUILE |
| MARLINB3 | HUILE | positif | HUILE |
| MARLINB4 |  | positif | GAZ |
| MARS | HUILE | positif |  |
| NEPTUNE | HUILE | positif | HUILE |
| ORCA1XORCA1XBIS | GAZ / HUILE | SEC | GAZ / HUILE |
| PAON1X | HUILE | positif | HUILE |
| PAON2A | SEC | positif | SEC |
| PAON3AR | HUILE | positif | HUILE |
| PAON4A |  | positif | HUILE |
| RUBY |  | positif | HUILE |
| SAPHIR1XB | HUILE | positif | HUILE |
| SATURN | HUILE | positif |  |
| SEDNA | HUILE | positif |  |
| SHILPA | HUILE | positif | HUILE |
| VIRGO1X | GAZ | SEC | GAZ |

## Conflits « type » (57)

| Clé R1 | Puits Chrono | Puits forés depuis 1956 | Puits par blocs |
|---|---|---|---|
| ACAJOU2X |  | Dével | Expl |
| ACAJOU2XST |  | Dével | Expl |
| ANTELOPE1 | Dével | Expl | Expl |
| B110X | Dével | Expl |  |
| B19X | Dével | Expl |  |
| BAOBAB1X | Dével | Expl | Expl |
| BAOBAB2X | Expl | Dével | Expl |
| C111XST | Dével | Expl | Dével |
| C11X | Expl | Dével | Expl |
| C18X | Expl | Dével | Expl |
| COLIBRI1X | Expl | Expl | EVAL |
| CROCODILE1X | Dével | Expl | Expl |
| CROCODILE2X | Dével | Expl | Expl |
| DIAMOND | PROD | Dével | Dével |
| EASTGRANDLAHOU1 | Dével | Expl | Expl |
| EMERALD | PROD | Dével | Dével |
| EP5 | Dével | Expl | Dével |
| FOXTROT1 | Dével | Eval | Expl |
| GANYMEDE | PROD | Dével |  |
| GARNET | PROD | Dével | Dével |
| GAZELLE | Dével | Expl | Expl |
| GAZELLE2 | Dével | Dével | Expl |
| HIPPO1X | Dével | Expl | Expl |
| HYDRA | PROD | Dével |  |
| IBEX1 | Dével | Expl | Expl |
| INDEPEDANCE2A | Expl |  | Eval |
| IVCO21 | Dével | Expl | Expl |
| IVCO25 | Dével | Expl | Expl |
| KUDU1 | Dével | Dével | Expl |
| KUDU2 | Dével | Dével | Expl |
| LEOPARD1 | Dével | Expl | Expl |
| LION1 | Dével | Expl |  |
| LIONA3 | Expl | Dével | Dével |
| LIONA4 |  | Expl | Dével |
| LIONB6 | Expl | Dével | Dével |
| LIONB7 | Expl | Dével | Dével |
| MAHIA1 | Expl | Dével | Dével |
| MANTAB1 | PROD | Dével | DEV |
| MARLINB1 | PROD | Dével | Dével |
| MARLINB3 | PROD | Dével | DEV |
| MARS | PROD | Dével |  |
| NEPTUNE | PROD | Dével | Dével |
| OCELOT1 | Dével | Expl | Expl |
| OUTPOST1 | Dével | Eval |  |
| PAON2A | Eval | Dével | Eval |
| PAON3AR | Eval | Dével | Eval |
| PAON4A |  | Dével | EVAL |
| RUBY |  | Expl | Dével |
| SAPHIRE | PROD |  | Dével |
| SATURN | PROD | Dével |  |
| SEDNA | PROD | Dével |  |
| SHILPA | PROD | Dével | PROD |
| SIMBA1 | Dével | Expl | Expl |
| SOUTHGRANDLAHOU1X | DEV |  | Expl |
| VANTH | INJ | Dével | INJ |
| WESTKUDU1 | Expl | Expl | Dével |
| WP11 | Expl | Dével | Dével |

## Conflits « bloc » (19)

| Clé R1 | Puits Chrono | Puits forés depuis 1956 | Puits par blocs |
|---|---|---|---|
| ACAJOU2X |  | CI-40 | CI - 26 |
| ACAJOU2XST |  | CI-40 | CI - 26 |
| EBOINDA1BIS | CI -521 | CI-303  | CI-521 |
| EBOINDA2 | CI -522 | CI-303  | CI-522 |
| GAZELLE | CI - 202 | CI-02 | CI - 202 |
| GAZELLE2 | CI - 202 | CI-02 | CI - 202 |
| GDLAHOU1 | CI -519 | CI-300 | 519 |
| GDLAHOUPCI | CI -519 | CI-303 | 519 |
| GROGUIDA1 | CI -519 | CI-300 | 519 |
| IVCO12 | CI - 202 | CI-02 | CI - 202 |
| IVCO14 | CI - 202 | CI-02 | CI - 202 |
| IVCO16 | CI -503 | CI-26 | CI-503 |
| IVCO21 | CI - 202 | CI-02 | CI - 202 |
| IVCO3 | CI  -505 | CI-01 | CI-505 |
| SANPEDRO1 | CI -508 | CI-112 | 508 |
| SIMBA1 | CI -500 | CI-11 | CI-500 |
| VITRE1 | CI -520 | CI-303 | CI-520 |
| VITRE2 | CI -520 | CI-303 | CI-520 |
| ZAIZOU1X | CI - 504 | CI-40 | CI-504 |

## Conflits « operateur » (15)

| Clé R1 | Puits Chrono | Puits forés depuis 1956 | Puits par blocs |
|---|---|---|---|
| ALBACORE1X | LUKOIL | Vanco | LUKOIL  |
| AZOBE1X | TOTAL | TOTAL | TOTAL E&P |
| CALAO1X |  | Tullow | ANADARKO |
| GAZELLEP3ST2 |  | Rialto | VIOCO PETROLEUM |
| GAZELLEP4 | RIALTO | Rialto | VIOCO PETROLEUM |
| GUEPARD1X | FOXTROT | FOXTROT | CNR |
| IVOIRE1X | TOTAL | TOTAL E,P, | TOTAL E&P |
| PAON1X | ANADARKO | Tullow | ANADARKO |
| PAON2A | ANADARKO | Tullow | ANADARKO |
| PAON3AR | ANADARKO | Anadarko/Tullow | ANADARKO |
| PELICAN1X | ANADARKO | Anardako | ANADARKO |
| PUMA1X | FOXTROT | FOXTROT | CNR |
| ROSSIGNOL1X | ANADARKO | Anardako | ANADARKO |
| SAPHIR1XB | TOTAL | Total EPCI | TOTAL |
| ZAIZOU1X | CNR |  | LUKOIL  |

## Noms composés R1 (61) — politique actuelle : CONSERVER

| Clé R1 | Feuille | Graphie source |
|---|---|---|
| A12XA12XDIR | Puits Chrono | A1-2X & A1-2X dir |
| ACAJOU2XACAJOU2XST | Puits Chrono | ACAJOU - 2X /ACAJOU-2X ST |
| BAOBABDCNP1BAOBABDCNP1A | Puits Chrono | BAOBAB DCN -P1 & BAOBAB DCN -P1a |
| BAOBABDCNP1BAOBABDCNP1A | Puits par blocs | BAOBAB DCN -P1 & BAOBAB DCN -P1A |
| BAOBABDCNP1P1A | Puits forés depuis 1956 | BAOBAB DCN -P1/P1-A |
| BAOBABDCNP5P5RA | Puits forés depuis 1956 | BAOBAB DCN -P5&P5ra |
| BAOBABDCSP6BAOBABDCSP6A | Puits Chrono | BAOBAB DCS-P6 & BAOBAB DCS-P6a |
| BAOBABDCSP6BAOBABDCSP6A | Puits par blocs | BAOBAB DCS -P6 & BAOBAB DCS P6A |
| BAOBABDCSP7BAOBABDCSP7A | Puits Chrono | BAOBAB DCS -P7 & BAOBAB DCS-P7A |
| BAOBABDCSP7BAOBABDCSP7A | Puits par blocs | BAOBAB DCS-P7 & BAOBAB DCS-P7A |
| BAOBABWIN1BAOBABWIN1A | Puits Chrono | BAOBAB WIN-1 & BAOBAB WIN-1A |
| BAOBABWIN1BAOBABWIN1A | Puits par blocs | BAOBAB WIN-1 & BAOBAB WIN-1A |
| CALAO1XCALAO1XST | Puits Chrono | CALAO-1X / CALAO-1X ST |
| CAMPAGNEBAOBAB4PUITS | Puits forés depuis 1956 | Campagne BAOBAB: 4 puits |
| EI1EI1A | Puits Chrono | EI -1 & EI-1A |
| EI1EI1A | Puits forés depuis 1956 | EI-1 & EI-1A |
| EI1EI1A | Puits par blocs | EI -1& EI-1A |
| EI2EI2A | Puits Chrono | EI 2 & EI - 2A |
| EI2EI2A | Puits forés depuis 1956 | EI-2 & EI - 2A |
| EI2EI2A | Puits par blocs | EI -2 & EI-2A |
| EI3EI3A | Puits Chrono | EI -3 & EI-3A |
| EI3EI3A | Puits forés depuis 1956 | EI -3 & EI - 3A |
| EI3EI3A | Puits par blocs | EI -3 & EI-3A |
| EI4AEI4A | Puits forés depuis 1956 | EI-4A & EI-4A |
| EI4EI4A | Puits Chrono | EI-4 & EI - 4A |
| EI4EI4A | Puits par blocs | EI-4 & EI -4A |
| EP10IN4EP10A | Puits Chrono | EP- 10 (IN-4) & EP-10A |
| EP10IN4EP10A | Puits forés depuis 1956 | EP-10 (IN-4) & EP-10A |
| EP10IN4EP10A | Puits par blocs | EP- 10 (IN-4) & EP-10A |
| EP1EP1A | Puits forés depuis 1956 | EP-1 & EP-1A |
| EP2EP2A | Puits Chrono | EP-2 & EP-2A |
| EP2EP2A | Puits forés depuis 1956 | EP-2 & EP-2A |
| EP2EP2A | Puits par blocs | EP - 2 & EP - 2A |
| EP3EP3A | Puits forés depuis 1956 | EP-3 & EP-3A |
| EP4EP4A | Puits Chrono | EP-4 & EP-4A |
| EP4EP4A | Puits forés depuis 1956 | EP-4 & EP-4A |
| EP4EP4A | Puits par blocs | EP - 4 & EP - 4A |
| FOXTROTFA5HFOXTROTFA5HST1 | Puits Chrono | FOXTROT FA-5 H / FOXTROT FA-5 H ST1 |
| GAZELLEP3GAZELLEP3ST1 | Puits par blocs | GAZELLE-P3 & GAZELLE-P3 ST1 |
| GAZELLEP3GAZELLEP3ST1GAZELLEP3ST2 | Puits Chrono | GAZELLE-P3 & GAZELLE-P3 ST1 / GAZELLE-P3 ST2 |
| KOLOKOLORD | Doc forage depuis 2011 | Kolo/ Kolo RD |
| LIONA4LIONA4ST | Puits Chrono | LION A4 /LION-A4ST |
| LIONB4LIONB4ST | Puits Chrono | LION-B4 /LION-B4ST |
| MAHIA2MAHIA2ST1 | Puits Chrono | MAHI-A2 / MAHI-A2 ST1 |
| OPALOPALST | Doc forage depuis 2011 | Opal/ Opal ST |
| ORCA1XORCA1XBIS | Puits Chrono | ORCA-1X & ORCA-1XBIS |
| ORCA1XORCA1XBIS | Puits par blocs | ORCA-1X & ORCA-1XBIS |
| ORIBI1ORIBI1ST | Puits Chrono | ORIBI-1 / ORIBI-1ST |
| WP10WP4ST | Puits Chrono | WP-10 & WP-4st |
| WP10WP4ST | Puits par blocs | WP-10 & WP-4st |
| WP13WP05AWP05SATURN | Puits par blocs | WP13 ,(WP05A,WP 05)SATURN |
| WP14WP08GANYMEDE | Puits par blocs | WP 14 & WP08 GANYMEDE |
| WP15WP04WP01AWP01SEDNA | Puits par blocs | WP15,WP04,WP01A,WP01 SEDNA |
| WP16WP03MARS | Puits par blocs | WP 16,WP03 MARS |
| WP1WP1A | Puits Chrono | WP-1 & WP-1A |
| WP1WP1A | Puits par blocs | WP-1 & WP-1A |
| WP5WP5A | Puits Chrono | WP-5 & WP-5A |
| WP5WP5A | Puits par blocs | WP-5 & WP-5A |
| WP7WP7A | Puits Chrono | WP-7 & WP-7A |
| WP7WP7A | Puits par blocs | WP-7 & WP-7A |
| WP9WP9AWP9BWP9C | Puits par blocs | WP-9, WP-9a, WP-9b & WP-9c |
