# -*- coding: utf-8 -*-
"""Formulaires de saisie pour les référentiels SIGFOR (4.1.1.1)."""

from django import forms

from .models import Bloc, Contracteur, Formation, Operateur, Rig


class BlocForm(forms.ModelForm):
    class Meta:
        model = Bloc
        fields = ["code", "zone", "actif"]
        labels = {"code": "Code bloc", "zone": "Zone", "actif": "Actif"}
        help_texts = {
            "code": "Format canonique CI-NNN (ex. CI-01, CI-520).",
            "zone": "Laisser vide si inconnu.",
        }
        widgets = {
            "code": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "CI-"}
            ),
            "zone": forms.Select(attrs={"class": "form-select"}),
            "actif": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class OperateurForm(forms.ModelForm):
    class Meta:
        model = Operateur
        fields = ["nom", "actif"]
        labels = {"nom": "Nom", "actif": "Actif"}
        widgets = {
            "nom": forms.TextInput(attrs={"class": "form-control"}),
            "actif": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class ContracteurForm(forms.ModelForm):
    class Meta:
        model = Contracteur
        fields = ["nom", "actif"]
        labels = {"nom": "Nom", "actif": "Actif"}
        widgets = {
            "nom": forms.TextInput(attrs={"class": "form-control"}),
            "actif": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class RigForm(forms.ModelForm):
    class Meta:
        model = Rig
        fields = ["nom", "type_rig", "actif"]
        labels = {"nom": "Nom", "type_rig": "Type de rig", "actif": "Actif"}
        help_texts = {"type_rig": "Laisser vide si inconnu."}
        widgets = {
            "nom": forms.TextInput(attrs={"class": "form-control"}),
            "type_rig": forms.TextInput(attrs={"class": "form-control"}),
            "actif": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class FormationForm(forms.ModelForm):
    class Meta:
        model = Formation
        fields = ["nom", "actif"]
        labels = {"nom": "Nom", "actif": "Actif"}
        widgets = {
            "nom": forms.TextInput(attrs={"class": "form-control"}),
            "actif": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
