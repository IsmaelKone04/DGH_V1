# -*- coding: utf-8 -*-
"""Vues d'authentification SIGFOR (3.1.1.2).

Connexion (LoginView), déconnexion (LogoutView) et changement de mot de
passe (PasswordChangeView) encapsulant les vues Django standard.
"""

from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.urls import reverse_lazy


class ConnexionView(LoginView):
    """Écran de connexion — username + mot de passe."""

    template_name = "comptes/connexion.html"
    redirect_authenticated_user = True


class DeconnexionView(LogoutView):
    """Déconnexion (POST uniquement, Django 5+) ; redirige vers la connexion."""

    pass  # next_page = LOGOUT_REDIRECT_URL (configuré dans settings)


class ChangerMotDePasseView(PasswordChangeView):
    """Formulaire de changement de mot de passe (login obligatoire)."""

    template_name = "comptes/changer_mot_de_passe.html"
    success_url = reverse_lazy("comptes:changement_reussi")


class ChangementReussiView(PasswordChangeDoneView):
    """Page de confirmation après changement de mot de passe."""

    template_name = "comptes/changement_reussi.html"
