# -*- coding: utf-8 -*-
from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _synchroniser_groupes_apres_migrate(sender, **kwargs):
    """Aligne les groupes Lecteurs / Gestionnaires / Administrateurs sur
    la matrice versionnée (``permissions.py``) après chaque ``migrate``.

    L'app ``comptes`` est la dernière d'INSTALLED_APPS : les permissions
    de ``referentiels`` et ``puits`` existent déjà quand ce signal part.
    """
    from apps.comptes.permissions import synchroniser_groupes

    synchroniser_groupes()


class ComptesConfig(AppConfig):
    """Comptes utilisateurs, rôles (Admin / Gestionnaire / Lecteur) et permissions."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.comptes"
    verbose_name = "Comptes et rôles"

    def ready(self):
        post_migrate.connect(_synchroniser_groupes_apres_migrate, sender=self)
        # Signaux de journal de connexions (#25)
        import apps.comptes.signals  # noqa: F401
