# -*- coding: utf-8 -*-
"""Vérification de la rejouabilité du livrable sql/schema_complet.sql (1.2.1.2).

Protocole :
  1. Création de deux bases vierges jetables (PostGIS hérité de template1) :
     - sigfor_verif_sql : on y rejoue sql/schema_complet.sql via psycopg2 ;
     - sigfor_verif_dj  : on y applique `manage.py migrate`.
  2. Extraction de la signature de schéma de chacune (tables, colonnes,
     contraintes, index) depuis les catalogues PostgreSQL.
  3. Comparaison : toute différence est listée ; équivalence = succès.
  4. Suppression des deux bases jetables.

Différence attendue et exclue : la table `django_migrations` (journal interne
créé par `migrate`, absent par construction du DDL `sqlmigrate`). Les tables
PostGIS (`spatial_ref_sys`) sont également exclues (portées par l'extension).

Usage : python scripts/verifier_schema_sql.py
"""

import os
import sys

sys.path.insert(0, r"D:\SIGFOR")
# La base ciblée par `migrate` est imposée AVANT le chargement des settings
# (read_env ne remplace pas une variable déjà présente dans l'environnement).
os.environ["DB_NAME"] = "sigfor_verif_dj"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django

django.setup()

# Ces imports exigent un Django initialisé : E402 inévitable ici.
import psycopg2  # noqa: E402
from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connections  # noqa: E402

PARAMS = settings.DATABASES["default"]
BASE_SQL = "sigfor_verif_sql"
BASE_DJANGO = "sigfor_verif_dj"
TABLES_EXCLUES = ("django_migrations", "spatial_ref_sys")


def executer(nom_base, instructions):
    """Exécute des instructions en autocommit puis ferme la connexion.

    NB : `with conn:` est proscrit ici — depuis psycopg2 2.9, le gestionnaire
    de contexte ouvre une transaction même en autocommit, ce qui interdit
    CREATE/DROP DATABASE.
    """
    conn = psycopg2.connect(
        dbname=nom_base,
        user=PARAMS["USER"],
        password=PARAMS["PASSWORD"],
        host=PARAMS["HOST"],
        port=PARAMS["PORT"],
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            for instruction in instructions:
                cur.execute(instruction)
                if cur.description is not None:
                    return cur.fetchall()
    finally:
        conn.close()


def recreer_bases_vierges():
    """(Re)crée les deux bases jetables — exige le droit CREATEDB."""
    for base in (BASE_SQL, BASE_DJANGO):
        executer(
            "postgres",
            [f'DROP DATABASE IF EXISTS "{base}"', f'CREATE DATABASE "{base}"'],
        )


def supprimer_bases():
    # La connexion ouverte par `migrate` doit être fermée avant le DROP.
    connections.close_all()
    for base in (BASE_SQL, BASE_DJANGO):
        executer("postgres", [f'DROP DATABASE IF EXISTS "{base}"'])


def rejouer_script_sql():
    """Rejoue sql/schema_complet.sql tel quel (BEGIN/COMMIT inclus)."""
    with open(r"D:\SIGFOR\sql\schema_complet.sql", encoding="utf-8") as fichier:
        ddl = fichier.read()
    executer(BASE_SQL, [ddl])


def signature_schema(nom_base):
    """Signature comparable du schéma public : tables, colonnes, contraintes,
    index — hors éléments exclus (django_migrations, PostGIS)."""
    exclues = "', '".join(TABLES_EXCLUES)
    requetes = {
        "tables": f"""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
              AND table_name NOT IN ('{exclues}')""",
        "colonnes": f"""
            SELECT table_name, column_name, data_type, is_nullable,
                   COALESCE(character_maximum_length, -1),
                   COALESCE(numeric_precision, -1), COALESCE(numeric_scale, -1),
                   is_generated
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name NOT IN ('{exclues}')""",
        "contraintes": f"""
            SELECT rel.relname, con.conname, con.contype,
                   pg_get_constraintdef(con.oid)
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace ns ON ns.oid = rel.relnamespace
            WHERE ns.nspname = 'public' AND rel.relname NOT IN ('{exclues}')""",
        "index": f"""
            SELECT tablename, indexname, indexdef FROM pg_indexes
            WHERE schemaname = 'public' AND tablename NOT IN ('{exclues}')""",
    }
    signature = {}
    for volet, sql in requetes.items():
        signature[volet] = {tuple(ligne) for ligne in executer(nom_base, [sql])}
    return signature


def comparer(sig_sql, sig_django):
    """Retourne la liste des différences (vide si schémas équivalents)."""
    differences = []
    for volet in sig_sql:
        seulement_sql = sig_sql[volet] - sig_django[volet]
        seulement_django = sig_django[volet] - sig_sql[volet]
        for element in sorted(seulement_sql):
            differences.append(f"[{volet}] uniquement côté script SQL : {element}")
        for element in sorted(seulement_django):
            differences.append(f"[{volet}] uniquement côté migrate    : {element}")
    return differences


def verifier():
    print("1/5 Création des bases vierges…")
    recreer_bases_vierges()
    try:
        print(f"2/5 Rejeu de sql/schema_complet.sql sur {BASE_SQL}…")
        rejouer_script_sql()
        print(f"3/5 manage.py migrate sur {BASE_DJANGO}…")
        call_command("migrate", verbosity=0)
        print("4/5 Extraction et comparaison des signatures…")
        sig_sql = signature_schema(BASE_SQL)
        sig_django = signature_schema(BASE_DJANGO)
        differences = comparer(sig_sql, sig_django)
        for volet in sig_sql:
            print(
                f"    {volet:<12}: {len(sig_sql[volet])} (SQL) "
                f"vs {len(sig_django[volet])} (migrate)"
            )
        if differences:
            print(f"\n❌ {len(differences)} différence(s) :")
            for difference in differences:
                print("  " + difference)
            return 1
        print("\n✅ Schémas ÉQUIVALENTS : le script SQL est rejouable de zéro.")
        return 0
    finally:
        print("5/5 Suppression des bases jetables…")
        supprimer_bases()


if __name__ == "__main__":
    sys.exit(verifier())
