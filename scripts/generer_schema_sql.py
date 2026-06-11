# -*- coding: utf-8 -*-
"""Génération du livrable documentaire sql/schema_complet.sql (tâche 1.2.1).

⚠️ Source de vérité = modèles Django + migrations (CLAUDE.md §3). Ce script
produit un DDL équivalent en concaténant la sortie de `sqlmigrate` pour
chaque migration, dans l'ordre exact du plan d'application (`migrate`).
À ré-exécuter après toute nouvelle migration pour resynchroniser le SQL.

Usage : python scripts/generer_schema_sql.py
"""

import io
import os
import sys
from datetime import date

sys.path.insert(0, r"D:\SIGFOR")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django

django.setup()

# Ces imports exigent un Django initialisé : E402 inévitable ici.
from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402

# Rôle documentaire de chaque application dans le schéma (commentaires de section).
ROLES_APPS = {
    "contenttypes": "Django interne — registre des types de contenu (permissions).",
    "auth": "Django interne — groupes et permissions (le modèle User par défaut "
    "n'est PAS créé : remplacé par comptes.Utilisateur).",
    "comptes": "SIGFOR — utilisateur personnalisé (rôles ADMIN/GESTIONNAIRE/LECTEUR "
    "en Phase 3).",
    "referentiels": "SIGFOR — référentiels métier : Bloc, Operateur, Contracteur, "
    "Rig, Formation (valeurs issues de l'analyse Excel Phase 0.4).",
    "puits": "SIGFOR — cœur métier : Puits, Forage, ForageHorizon ; contraintes "
    "R1–R10 ; colonne PostGIS geom_point (migration 0002, RunSQL).",
    "admin": "Django interne — journal de l'interface d'administration.",
    "sessions": "Django interne — sessions authentifiées.",
}


def plan_migrations():
    """Retourne la liste des migrations dans l'ordre exact où `migrate`
    les appliquerait sur une base vierge."""
    executor = MigrationExecutor(connection)
    cibles = executor.loader.graph.leaf_nodes()
    return [
        migration for migration, _ in executor.migration_plan(cibles, clean_start=True)
    ]


def sql_d_une_migration(migration):
    """Capture la sortie de `manage.py sqlmigrate` pour une migration."""
    tampon = io.StringIO()
    call_command("sqlmigrate", migration.app_label, migration.name, stdout=tampon)
    sql = tampon.getvalue().strip()
    return sql or "-- (aucune opération SQL — migration de dépendance ou d'état pur)"


def generer():
    migrations = plan_migrations()
    lignes = [
        "-- ============================================================================",
        "-- SIGFOR — Schéma complet de la base de données (livrable documentaire)",
        "-- ============================================================================",
        "--",
        "-- ⚠️  SOURCE DE VÉRITÉ : les modèles Django (apps/) et leurs migrations",
        "--     (CLAUDE.md §3). Ce fichier est GÉNÉRÉ par scripts/generer_schema_sql.py",
        "--     et ne doit jamais être modifié à la main : en cas de divergence, les",
        "--     modèles Django font foi et ce script est régénéré.",
        "--",
        f"-- Généré le        : {date.today().isoformat()}",
        "-- SGBD cible       : PostgreSQL 16+ avec extension PostGIS",
        "-- Encodage         : UTF-8",
        "--",
        "-- Rejouabilité (hors Django, ex. poste DBA) :",
        "--   1. Créer une base vierge :  CREATE DATABASE sigfor;",
        "--   2. PostGIS doit être installable : soit l'extension est préinstallée",
        "--      dans template1 (cas du poste de dev), soit exécuter en tant que",
        "--      superutilisateur :  CREATE EXTENSION postgis;  (l'instruction",
        "--      CREATE EXTENSION IF NOT EXISTS du présent script est alors un no-op).",
        "--   3. psql -U <role> -d <base> -f sql/schema_complet.sql",
        "--",
        "-- Contenu : DDL de toutes les migrations, dans l'ordre exact du plan",
        "-- d'application de `manage.py migrate` sur une base vierge.",
        f"-- Migrations incluses : {len(migrations)}",
        "-- ============================================================================",
        "",
    ]

    app_courante = None
    for migration in migrations:
        if migration.app_label != app_courante:
            app_courante = migration.app_label
            role = ROLES_APPS.get(app_courante, "")
            lignes += [
                "",
                "-- " + "=" * 76,
                f"-- APPLICATION : {app_courante}",
                f"-- {role}" if role else "--",
                "-- " + "=" * 76,
            ]
        lignes += [
            "",
            f"-- ---- Migration {migration.app_label}.{migration.name} " + "-" * 20,
            sql_d_une_migration(migration),
        ]

    contenu = "\n".join(lignes) + "\n"
    chemin = os.path.join(r"D:\SIGFOR", "sql", "schema_complet.sql")
    with open(chemin, "w", encoding="utf-8", newline="\n") as fichier:
        fichier.write(contenu)
    print(f"Écrit : {chemin}")
    print(f"Migrations : {len(migrations)} | Lignes : {contenu.count(chr(10))}")
    for migration in migrations:
        print(f"  - {migration.app_label}.{migration.name}")


if __name__ == "__main__":
    generer()
