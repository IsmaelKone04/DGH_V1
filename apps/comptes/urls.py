# -*- coding: utf-8 -*-
"""URL de l'application comptes (3.1.1.2)."""

from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", views.DeconnexionView.as_view(), name="deconnexion"),
    path("changer-mot-de-passe/", views.ChangerMotDePasseView.as_view(), name="changer_mdp"),
    path("changement-reussi/", views.ChangementReussiView.as_view(), name="changement_reussi"),
]
