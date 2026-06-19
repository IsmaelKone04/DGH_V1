# -*- coding: utf-8 -*-
"""Migration 0005 — Ajout du choix VERROUILLAGE dans EvenementConnexion.

La contrainte CHECK ck_journal_connexion_action est recréée avec la liste
élargie ['CONNEXION', 'ECHEC', 'DECONNEXION', 'VERROUILLAGE'].
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("comptes", "0004_journal_connexions"),
    ]

    operations = [
        # 1. Supprimer l'ancienne contrainte CHECK (3 valeurs)
        migrations.RemoveConstraint(
            model_name="journalconnexion",
            name="ck_journal_connexion_action",
        ),
        # 2. Mettre à jour les choices du champ (documentaire, pas de DDL)
        migrations.AlterField(
            model_name="journalconnexion",
            name="action",
            field=models.CharField(
                choices=[
                    ("CONNEXION", "Connexion réussie"),
                    ("ECHEC", "Échec de connexion"),
                    ("DECONNEXION", "Déconnexion"),
                    ("VERROUILLAGE", "Compte verrouillé"),
                ],
                db_index=True,
                max_length=15,
                verbose_name="action",
            ),
        ),
        # 3. Recréer la contrainte CHECK avec les 4 valeurs
        migrations.AddConstraint(
            model_name="journalconnexion",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    action__in=["CONNEXION", "ECHEC", "DECONNEXION", "VERROUILLAGE"]
                ),
                name="ck_journal_connexion_action",
            ),
        ),
    ]
