# -*- coding: utf-8 -*-
"""URL de l'application comptes — authentification (3.1.1.2) + admin comptes (3.1.2.1)."""

from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    # Authentification
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", views.DeconnexionView.as_view(), name="deconnexion"),
    path("changer-mot-de-passe/", views.ChangerMotDePasseView.as_view(), name="changer_mdp"),
    path("changement-reussi/", views.ChangementReussiView.as_view(), name="changement_reussi"),
    # Authentification à deux facteurs TOTP (#24)
    path("2fa/setup/", views.setup_2fa, name="setup_2fa"),
    path("2fa/verifier/", views.verifier_2fa, name="verifier_2fa"),
    path("2fa/desactiver/", views.desactiver_2fa, name="desactiver_2fa"),
    # Gestion des comptes (Admin uniquement)
    path("admin/journal/", views.journal_connexions, name="journal_connexions"),
    path("admin/utilisateurs/", views.liste_utilisateurs, name="liste_utilisateurs"),
    path("admin/utilisateurs/creer/", views.creer_utilisateur, name="creer_utilisateur"),
    path(
        "admin/utilisateurs/<int:pk>/modifier/",
        views.modifier_utilisateur,
        name="modifier_utilisateur",
    ),
    path(
        "admin/utilisateurs/<int:pk>/activation/",
        views.basculer_activation,
        name="basculer_activation",
    ),
    path(
        "admin/utilisateurs/<int:pk>/reinitialiser-mdp/",
        views.reinitialiser_mdp,
        name="reinitialiser_mdp",
    ),
]
