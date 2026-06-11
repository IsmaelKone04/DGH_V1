# -*- coding: utf-8 -*-
"""
Modèle utilisateur SIGFOR.

Créé dès la première migration car Django impose de définir AUTH_USER_MODEL
AVANT d'appliquer les migrations `auth` (changer de modèle utilisateur après
coup oblige à recréer la base). Ce modèle est volontairement minimal ici :
il sera enrichi en Phase 3 (rôles ADMIN / GESTIONNAIRE / LECTEUR, email
obligatoire, règles de désactivation).
"""

from django.contrib.auth.models import AbstractUser


class Utilisateur(AbstractUser):
    """Utilisateur de l'application (enrichi en Phase 3.1.1.1)."""

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    def __str__(self):
        return self.get_full_name() or self.username
