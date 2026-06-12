# -*- coding: utf-8 -*-
"""Formulaires de gestion des comptes utilisateurs (sous-tâche 3.1.2.1)."""

from django import forms
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import RoleUtilisateur, Utilisateur


class FormulaireCreerUtilisateur(forms.ModelForm):
    """Création d'un compte par un administrateur."""

    mot_de_passe = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirmer_mdp = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = Utilisateur
        fields = ["username", "email", "first_name", "last_name", "role"]
        labels = {
            "username": "Identifiant",
            "email": "Adresse électronique",
            "first_name": "Prénom",
            "last_name": "Nom",
            "role": "Rôle",
        }

    def clean_mot_de_passe(self):
        mdp = self.cleaned_data.get("mot_de_passe")
        if mdp:
            validate_password(mdp)
        return mdp

    def clean(self):
        cleaned_data = super().clean()
        mdp = cleaned_data.get("mot_de_passe")
        confirmer = cleaned_data.get("confirmer_mdp")
        if mdp and confirmer and mdp != confirmer:
            self.add_error("confirmer_mdp", "Les mots de passe ne correspondent pas.")
        return cleaned_data

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data["mot_de_passe"])
        if commit:
            utilisateur.save()
        return utilisateur


class FormulaireModifierUtilisateur(forms.ModelForm):
    """Modification du rôle et informations d'un utilisateur (Admin uniquement).

    Règle métier : le changement de rôle ADMIN → autre est refusé si moins de
    2 administrateurs actifs resteraient après l'opération (≥ 2 admins actifs).
    """

    class Meta:
        model = Utilisateur
        fields = ["first_name", "last_name", "email", "role"]
        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "Adresse électronique",
            "role": "Rôle",
        }

    def clean_role(self):
        nouveau_role = self.cleaned_data.get("role")
        instance = self.instance
        if (
            instance.pk
            and instance.role == RoleUtilisateur.ADMIN
            and nouveau_role != RoleUtilisateur.ADMIN
        ):
            admins_restants = (
                Utilisateur.objects.filter(role=RoleUtilisateur.ADMIN, is_active=True)
                .exclude(pk=instance.pk)
                .count()
            )
            if admins_restants < 2:
                raise ValidationError(
                    "Impossible : il doit toujours rester au moins 2 administrateurs "
                    "actifs. Promouvez d'abord un autre utilisateur au rôle Administrateur."
                )
        return nouveau_role


class FormulaireReinitialiserMDP(SetPasswordForm):
    """Réinitialisation du MDP d'un utilisateur par un Admin (sans l'ancien MDP)."""
