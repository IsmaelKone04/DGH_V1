# -*- coding: utf-8 -*-
"""Migration de données 1.3.1.1 — référentiels initiaux issus du fichier Excel.

Valeurs construites EXCLUSIVEMENT depuis l'analyse du fichier réel en
Phase 0.4 (docs/analyse_0_4_1_2_valeurs_distinctes.md) :
- 40 blocs canoniques : regex R4 validée appliquée à l'union des graphies
  des 4 feuilles, plus les deux cas arbitrés « 508 »/« 519 » → CI-508/CI-519 ;
- 14 opérateurs canoniques (graphies harmonisées, arbitrages documentés) ;
- 24 formations canoniques (étages géologiques attestés, fautes corrigées).

Détail des correspondances et arbitrages : docs/referentiels_initiaux_1_3_1_1.md.
`Bloc.zone` reste NULL (non dérivable du fichier — règle R10).
Chargement idempotent (get_or_create) ; retrait limité aux valeurs semées.
"""

from django.db import migrations

BLOCS = [
    "CI-01",
    "CI-02",
    "CI-11",
    "CI-12",
    "CI-24",
    "CI-26",
    "CI-27",
    "CI-40",
    "CI-100",
    "CI-101",
    "CI-102",
    "CI-103",
    "CI-104",
    "CI-105",
    "CI-112",
    "CI-202",
    "CI-203",
    "CI-205",
    "CI-300",
    "CI-301",
    "CI-302",
    "CI-303",
    "CI-401",
    "CI-500",
    "CI-503",
    "CI-504",
    "CI-505",
    "CI-508",
    "CI-513",
    "CI-514",
    "CI-515",
    "CI-516",
    "CI-519",
    "CI-520",
    "CI-521",
    "CI-522",
    "CI-527",
    "CI-528",
    "CI-705",
    "CI-802",
]

OPERATEURS = [
    "ANADARKO",
    "CNR",
    "EDISON",
    "ENI",
    "FOXTROT",
    "LUKOIL",
    "OPHIR",
    "PETROCI",
    "RIALTO",
    "TOTAL",
    "TULLOW",
    "VANCO",
    "VIOCO PETROLEUM",
    "VITOL",
]

FORMATIONS = [
    "Albien",
    "Albien carbonaté",
    "Albien inférieur",
    "Albo-Aptien",
    "Antécambrien",
    "Aptien",
    "Campanien",
    "Cénomanien",
    "Cénomanien inférieur",
    "Coniacien",
    "Crétacé",
    "Crétacé supérieur",
    "Éocène",
    "Maestrichtien",
    "Miocène",
    "Paléocène",
    "Paon A",
    "Post-Albien",
    "Sable diorite",
    "Santonien",
    "Sénonien",
    "Sénonien inférieur",
    "Sénonien supérieur",
    "Turonien",
]


def charger(apps, schema_editor):
    """Insère les référentiels initiaux (idempotent)."""
    Bloc = apps.get_model("referentiels", "Bloc")
    Operateur = apps.get_model("referentiels", "Operateur")
    Formation = apps.get_model("referentiels", "Formation")
    for code in BLOCS:
        Bloc.objects.get_or_create(code=code)
    for nom in OPERATEURS:
        Operateur.objects.get_or_create(nom=nom)
    for nom in FORMATIONS:
        Formation.objects.get_or_create(nom=nom)


def retirer(apps, schema_editor):
    """Retire uniquement les valeurs semées par cette migration."""
    apps.get_model("referentiels", "Bloc").objects.filter(code__in=BLOCS).delete()
    apps.get_model("referentiels", "Operateur").objects.filter(
        nom__in=OPERATEURS
    ).delete()
    apps.get_model("referentiels", "Formation").objects.filter(
        nom__in=FORMATIONS
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0001_initial")]

    operations = [migrations.RunPython(charger, retirer)]
