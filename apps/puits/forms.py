# -*- coding: utf-8 -*-
"""Formulaires de saisie pour les puits et forages SIGFOR (4.1.2.1 / 4.1.2.2)."""

from datetime import date
from decimal import Decimal

from django import forms
from django.db.models import Value
from django.db.models.functions import Replace, Upper
from django.forms import inlineformset_factory
from django.utils import timezone

from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig

from .models import Forage, ForageHorizon, Puits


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


class ForageForm(forms.ModelForm):
    """Formulaire de saisie d'un forage (4.1.2.2).

    Le FK ``puits`` est injecté par la vue (non présent dans le formulaire).
    Règles appliquées :
    - R6 : td_m recalculé automatiquement depuis td_ft ; duree_jours depuis les dates.
    - R7 : dates bornées [1956-01-01, aujourd'hui] ; date_fin ≥ date_debut.
    - R10 : NULL conservé, tous les champs sont optionnels sauf la clé FK puits.
    """

    class Meta:
        model = Forage
        fields = [
            "operateur",
            "rig",
            "contracteur",
            "annee",
            "date_debut",
            "date_fin",
            "td_ft",
            "budget_afe_usd",
            "cout_reel_usd",
            "fuel_conso_t",
            "objectif",
            "resultat",
            "observations",
        ]
        # td_m, duree_jours auto-calculés (R6) ; puits géré par la vue
        widgets = {
            "operateur": forms.Select(attrs={"class": "form-select"}),
            "rig": forms.Select(attrs={"class": "form-select"}),
            "contracteur": forms.Select(attrs={"class": "form-select"}),
            "annee": forms.NumberInput(
                attrs={"class": "form-control", "min": "1956", "max": "2099"}
            ),
            "date_debut": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "date_fin": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "td_ft": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "placeholder": "pieds"}
            ),
            "budget_afe_usd": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01"}
            ),
            "cout_reel_usd": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01"}
            ),
            "fuel_conso_t": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01"}
            ),
            "objectif": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "resultat": forms.TextInput(attrs={"class": "form-control"}),
            "observations": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["operateur"].queryset = Operateur.objects.filter(
            actif=True
        ).order_by("nom")
        self.fields["rig"].queryset = Rig.objects.filter(actif=True).order_by("nom")
        self.fields["contracteur"].queryset = Contracteur.objects.filter(
            actif=True
        ).order_by("nom")

    def clean(self):
        cleaned = super().clean()
        date_debut = cleaned.get("date_debut")
        date_fin = cleaned.get("date_fin")
        today = timezone.now().date()
        borne_min = date(1956, 1, 1)
        if date_debut:
            if date_debut < borne_min:
                self.add_error(
                    "date_debut", "La date de début ne peut pas être antérieure à 1956."
                )
            elif date_debut > today:
                self.add_error(
                    "date_debut", "La date de début ne peut pas être dans le futur."
                )
        if date_fin:
            if date_fin > today:
                self.add_error(
                    "date_fin", "La date de fin ne peut pas être dans le futur."
                )
        if date_debut and date_fin and not self.errors:
            if date_fin < date_debut:
                self.add_error(
                    "date_fin", "La date de fin doit être ≥ à la date de début."
                )
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        # R6 : td_m = td_ft × 0.3048
        if instance.td_ft is not None:
            instance.td_m = round(Decimal(str(instance.td_ft)) * Decimal("0.3048"), 2)
        else:
            instance.td_m = None
        # R6 : duree_jours recalculée depuis les dates quand les deux sont présentes
        date_debut = self.cleaned_data.get("date_debut")
        date_fin = self.cleaned_data.get("date_fin")
        if date_debut and date_fin:
            instance.duree_jours = (date_fin - date_debut).days
        if commit:
            instance.save()
        return instance


HorizonFormSet = inlineformset_factory(
    Forage,
    ForageHorizon,
    fields=["formation", "prof_sommet_m", "prof_base_m", "rang"],
    extra=3,
    can_delete=True,
    widgets={
        "formation": forms.Select(attrs={"class": "form-select form-select-sm"}),
        "prof_sommet_m": forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "step": "0.01",
                "placeholder": "m",
            }
        ),
        "prof_base_m": forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "step": "0.01",
                "placeholder": "m",
            }
        ),
        "rang": forms.NumberInput(
            attrs={"class": "form-control form-control-sm", "min": "1"}
        ),
    },
)
