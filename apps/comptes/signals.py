# -*- coding: utf-8 -*-
"""Signaux de connexion/déconnexion — alimentent le JournalConnexion (#25 / #27)."""

from axes.signals import user_locked_out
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


@receiver(user_locked_out)
def notifier_verrouillage(sender, request, username, **kwargs):
    """Enregistre un verrouillage de compte et notifie les admins actifs par e-mail."""
    from django.core.mail import send_mail
    from django.utils import timezone

    from apps.comptes.models import RoleUtilisateur, Utilisateur

    ip = _adresse_ip(request) if request else None
    nom = username or ""

    # Retrouver le compte verrouillé (peut ne pas exister si login inconnu)
    utilisateur = Utilisateur.objects.filter(username=nom).first()

    JournalConnexion.objects.create(
        utilisateur=utilisateur,
        nom_utilisateur=nom,
        adresse_ip=ip,
        action=EvenementConnexion.VERROUILLAGE,
        user_agent=_user_agent(request) if request else "",
    )

    # Envoi d'e-mail à tous les administrateurs actifs
    admins_actifs = Utilisateur.objects.filter(
        role=RoleUtilisateur.ADMIN,
        is_active=True,
        email__isnull=False,
    ).exclude(email="").values_list("email", flat=True)

    destinataires = list(admins_actifs)
    if not destinataires:
        return

    horodatage = timezone.now().strftime("%d/%m/%Y à %H:%M:%S")
    sujet = f"[SIGFOR] Compte verrouillé : {nom}"
    corps = (
        f"SIGFOR — Alerte de sécurité\n\n"
        f"Le compte « {nom} » a été verrouillé automatiquement après plusieurs "
        f"échecs de connexion consécutifs.\n\n"
        f"Adresse IP : {ip or 'inconnue'}\n"
        f"Date et heure : {horodatage}\n\n"
        f"Vous pouvez consulter le journal de connexions depuis l'interface "
        f"d'administration SIGFOR.\n"
        f"Pour débloquer le compte, connectez-vous à SIGFOR > Administration > "
        f"Comptes et utilisez l'option de déverrouillage.\n"
    )

    try:
        send_mail(
            sujet,
            corps,
            None,  # utilise DEFAULT_FROM_EMAIL
            destinataires,
            fail_silently=True,
        )
    except Exception:
        pass  # l'alerte e-mail est non bloquante
