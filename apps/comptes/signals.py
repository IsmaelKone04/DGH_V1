# -*- coding: utf-8 -*-
"""Signaux de connexion/déconnexion — alimentent le JournalConnexion (#25)."""

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .models import EvenementConnexion, JournalConnexion


def _adresse_ip(request):
    """Extrait l'IP réelle en tenant compte des proxies HTTP_X_FORWARDED_FOR."""
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _user_agent(request):
    if request is None:
        return ""
    return request.META.get("HTTP_USER_AGENT", "")[:300]


@receiver(user_logged_in)
def enregistrer_connexion(sender, request, user, **kwargs):
    """Enregistre une connexion réussie."""
    JournalConnexion.objects.create(
        utilisateur=user,
        nom_utilisateur=user.get_username(),
        adresse_ip=_adresse_ip(request),
        action=EvenementConnexion.CONNEXION,
        user_agent=_user_agent(request),
    )


@receiver(user_login_failed)
def enregistrer_echec(sender, credentials, request, **kwargs):
    """Enregistre un échec de connexion (mauvais mot de passe, compte verrouillé…)."""
    from apps.comptes.models import Utilisateur

    nom_saisi = credentials.get("username", "")
    # Tenter de retrouver l'utilisateur correspondant (si le compte existe)
    utilisateur = Utilisateur.objects.filter(username=nom_saisi).first()

    JournalConnexion.objects.create(
        utilisateur=utilisateur,
        nom_utilisateur=nom_saisi,
        adresse_ip=_adresse_ip(request),
        action=EvenementConnexion.ECHEC,
        user_agent=_user_agent(request),
    )


@receiver(user_logged_out)
def enregistrer_deconnexion(sender, request, user, **kwargs):
    """Enregistre une déconnexion (user peut être None si session expirée)."""
    nom = user.get_username() if user else ""
    JournalConnexion.objects.create(
        utilisateur=user if user and user.is_authenticated else None,
        nom_utilisateur=nom,
        adresse_ip=_adresse_ip(request),
        action=EvenementConnexion.DECONNEXION,
        user_agent=_user_agent(request),
    )
