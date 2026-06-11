# -*- coding: utf-8 -*-
"""
Colonne PostGIS `geom_point` générée + index spatial GiST (sous-tâche 1.1.3.3).

Pourquoi une migration RunSQL plutôt qu'un champ django.contrib.gis (CLAUDE.md §3,
exception documentée) :
- django.contrib.gis exige les bibliothèques natives GDAL/GEOS/PROJ, dont
  l'installation sous Windows écrit sur C: (OSGeo4W) — interdit (CLAUDE.md §0).
- La colonne est GÉNÉRÉE par PostgreSQL (GENERATED ALWAYS ... STORED) à partir
  de latitude_dd/longitude_dd : elle ne peut jamais diverger des coordonnées,
  aucune logique applicative n'est nécessaire pour la maintenir.
- Les modèles Django restent la source de vérité pour les champs métier ;
  cette colonne est un dérivé technique géré par la base, absent de l'état
  Django (aucun champ modèle), donc invisible pour makemigrations.

SRID 4326 (WGS84) conformément à la règle R5. ST_MakePoint(lon, lat) :
longitude d'abord (convention PostGIS x=lon, y=lat).
"""

from django.db import migrations

SQL_AJOUT = """
-- L'extension PostGIS doit exister avant la colonne geom_point. Sur la
-- distribution Windows (EDB), PostGIS n'est pas « trusted » : seul un
-- superutilisateur peut l'installer. Elle est donc préinstallée dans
-- template1 (héritée par toute nouvelle base, dont la base de test pytest) ;
-- le IF NOT EXISTS ci-dessous est alors un no-op sans privilège requis.
CREATE EXTENSION IF NOT EXISTS postgis;

ALTER TABLE puits_puits
    ADD COLUMN geom_point geometry(Point, 4326)
    GENERATED ALWAYS AS (
        CASE
            WHEN longitude_dd IS NOT NULL AND latitude_dd IS NOT NULL
            THEN ST_SetSRID(
                ST_MakePoint(
                    longitude_dd::double precision,
                    latitude_dd::double precision
                ),
                4326
            )
        END
    ) STORED;

COMMENT ON COLUMN puits_puits.geom_point IS
    'Point WGS84 (SRID 4326) généré automatiquement depuis longitude_dd/latitude_dd (règle R5). Colonne gérée par PostgreSQL, hors état Django.';

CREATE INDEX ix_puits_geom_point ON puits_puits USING GIST (geom_point);
"""

SQL_RETRAIT = """
DROP INDEX IF EXISTS ix_puits_geom_point;
ALTER TABLE puits_puits DROP COLUMN IF EXISTS geom_point;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("puits", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AJOUT, reverse_sql=SQL_RETRAIT),
    ]
