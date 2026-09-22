# -*- coding: utf-8 -*-
"""Commande ``python manage.py seed_demo`` — jeu de données FICTIF pour tests
d'interface en local uniquement.

Ne remplace en rien le pipeline ETL réel (``migrer_excel``) : toutes les
valeurs créées ici sont explicitement identifiables comme fictives (préfixe
« DEMO » dans les noms, observations qui le rappellent), pour ne jamais
pouvoir être confondues avec les ~300 forages réels de la DGH. Réservée au
développement local, jamais destinée à un environnement de production.
"""

import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.puits.models import (
    Environnement,
    Forage,
    Puits,
    StatutPuits,
    TypePuits,
)
from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig

OBSERVATION_DEMO = (
    "Donnée de démonstration fictive, générée pour tester l'interface — "
    "ne représente aucun forage réel de la DGH."
)


class Command(BaseCommand):
    help = (
        "Insère un jeu de données fictif (blocs, opérateurs, puits, forages) "
        "pour tester l'interface SIGFOR en local. Toutes les valeurs sont "
        "clairement marquées DEMO et n'ont aucune valeur documentaire."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--purger",
            action="store_true",
            help="Supprime d'abord tout jeu de démo précédemment inséré (nom commençant par DEMO-).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["purger"]:
            supprimes, _ = Puits.objects.filter(nom__startswith="DEMO-").delete()
            self.stdout.write(f"Purge : {supprimes} enregistrement(s) DEMO supprimé(s).")

        blocs = [
            Bloc.objects.get_or_create(code="CI-901", defaults={"zone": Environnement.OFFSHORE})[0],
            Bloc.objects.get_or_create(code="CI-902", defaults={"zone": Environnement.ONSHORE})[0],
        ]
        operateurs = [
            Operateur.objects.get_or_create(nom="Opérateur Démo A")[0],
            Operateur.objects.get_or_create(nom="Opérateur Démo B")[0],
        ]
        contracteurs = [
            Contracteur.objects.get_or_create(nom="Contracteur Démo A")[0],
            Contracteur.objects.get_or_create(nom="Contracteur Démo B")[0],
        ]
        rigs = [
            Rig.objects.get_or_create(nom="RIG-DEMO-1", defaults={"type_rig": "Jack-up"})[0],
            Rig.objects.get_or_create(nom="RIG-DEMO-2", defaults={"type_rig": "Semi-submersible"})[0],
        ]
        formations = [
            Formation.objects.get_or_create(nom="Formation Démo Alpha")[0],
            Formation.objects.get_or_create(nom="Formation Démo Beta")[0],
        ]

        statuts = list(StatutPuits.values)
        types_puits = list(TypePuits.values)
        rng = random.Random(42)

        nb_crees = 0
        for i in range(1, 21):
            nom = f"DEMO-PUITS-{i:02d}"
            puits, cree = Puits.objects.get_or_create(
                nom=nom,
                defaults={
                    "bloc": rng.choice(blocs),
                    "operateur": rng.choice(operateurs),
                    "statut": rng.choice(statuts),
                    "type_puits": rng.choice(types_puits),
                    "environnement": rng.choice(list(Environnement.values)),
                    "latitude_dd": round(rng.uniform(2.0, 7.0), 6),
                    "longitude_dd": round(rng.uniform(-8.0, -3.0), 6),
                    "td_ft": round(rng.uniform(3000, 15000), 2),
                    "formation_td": rng.choice(formations),
                    "date_fin_forage": date(2026, 1, 1)
                    - timedelta(days=rng.randint(0, 365 * 40)),
                    "observations": OBSERVATION_DEMO,
                },
            )
            if not cree:
                continue
            nb_crees += 1

            for j in range(rng.randint(1, 2)):
                debut = puits.date_fin_forage - timedelta(days=rng.randint(10, 90))
                Forage.objects.create(
                    puits=puits,
                    operateur=puits.operateur,
                    rig=rng.choice(rigs),
                    contracteur=rng.choice(contracteurs),
                    annee=debut.year,
                    date_debut=debut,
                    date_fin=puits.date_fin_forage,
                    duree_jours=(puits.date_fin_forage - debut).days,
                    td_ft=puits.td_ft,
                    budget_afe_usd=round(rng.uniform(500_000, 8_000_000), 2),
                    cout_reel_usd=round(rng.uniform(500_000, 9_000_000), 2),
                    objectif="Objectif fictif (démonstration).",
                    resultat=rng.choice(["Sec", "Découverte", "En cours d'analyse"]),
                    observations=OBSERVATION_DEMO,
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Jeu de démo prêt : {nb_crees} puits créés (sur 20 demandés), "
                f"forages associés, référentiels DEMO/CI-90x."
            )
        )
