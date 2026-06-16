# -*- coding: utf-8 -*-
"""Formulaires de saisie pour les puits SIGFOR (4.1.2.1)."""

from decimal import Decimal

from django import forms
from django.db.models import Value
from django.db.models.functions import Replace, Upper
from django.utils import timezone

from apps.referentiels.models import Bloc, Formation, Operateur

from .models import Puits


class PuitsForm(forms.ModelForm):
    class Meta:
        model = Puits
        fields = [
            "nom",
            "bloc",
            "operateur",
            "statut",
            "type_puits",
            "environnement",
            "latitude_dd",
            "longitude_dd",
            "latitude_fond_dd",
            "longitude_fond_dd",
            "kb_rt_ft",
            "profondeur_eau_m",
            "td_ft",
            "formation_td",
            "date_fin_forage",
            "observations",
        ]
        # td_m est auto-calculé (règle R6) ; valeur_source et est_supprime sont gérés hors formulaire
        widgets = {
            "nom": forms.TextInput(attrs={"class": "form-control"}),
            "bloc": forms.Select(attrs={"class": "form-select"}),
            "operateur": forms.Select(attrs={"class": "form-select"}),
            "statut": forms.Select(attrs={"class": "form-select"}),
            "type_puits": forms.Select(attrs={"class": "form-select"}),
            "environnement": forms.Select(attrs={"class": "form-select"}),
            "latitude_dd": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.000001",
                    "placeholder": "ex. 4.123456",
                }
            ),
            "longitude_dd": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.000001",
                    "placeholder": "ex. -5.678901",
                }
            ),
            "latitude_fond_dd": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.000001"}
            ),
            "longitude_fond_dd": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.000001"}
            ),
            "kb_rt_ft": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01"}
            ),
            "profondeur_eau_m": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01"}
            ),
            "td_ft": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "placeholder": "pieds"}
            ),
            "formation_td": forms.Select(attrs={"class": "form-select"}),
            "date_fin_forage": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "observations": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Restreindre les FK aux référentiels actifs
        self.fields["bloc"].queryset = Bloc.objects.filter(actif=True).order_by("code")
        self.fields["operateur"].queryset = Operateur.objects.filter(
            actif=True
        ).order_by("nom")
        self.fields["formation_td"].queryset = Formation.objects.filter(
            actif=True
        ).order_by("nom")

    def clean_nom(self):
        nom = self.cleaned_data.get("nom", "").strip()
        if not nom:
            raise forms.ValidationError("Le nom du puits est requis.")
        # Unicité fonctionnelle : upper(nom sans espaces) — clé R1
        cle = nom.upper().replace(" ", "")
        qs = Puits.objects.annotate(
            cle_norm=Upper(Replace("nom", Value(" "), Value("")))
        ).filter(cle_norm=cle)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(
                f"Un puits au nom équivalent existe déjà : « {qs.first().nom} »."
            )
        return nom

    def clean_date_fin_forage(self):
        date = self.cleaned_data.get("date_fin_forage")
        if date and date > timezone.now().date():
            raise forms.ValidationError(
                "La date de fin de forage ne peut pas être dans le futur."
            )
        return date

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Recalcul automatique td_m depuis td_ft (règle R6 : pieds = source de vérité)
        if instance.td_ft is not None:
            instance.td_m = round(Decimal(str(instance.td_ft)) * Decimal("0.3048"), 2)
        else:
            instance.td_m = None
        if commit:
            instance.save()
        return instance
