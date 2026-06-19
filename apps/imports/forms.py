# -*- coding: utf-8 -*-
"""Formulaire d'upload du fichier Excel (5.1.1.1 + #21 import partiel)."""

from django import forms

TAILLE_MAX_OCTETS = 20 * 1024 * 1024  # 20 Mo

TOUTES_FEUILLES = [
    "Puits Chrono",
    "Puits forés depuis 1956",
    "Puits par blocs",
    "Doc forage depuis 2011",
]

CHOIX_FEUILLES = [(f, f) for f in TOUTES_FEUILLES]


class FormulaireImport(forms.Form):
    fichier = forms.FileField(
        label="Fichier Excel (.xlsx)",
        help_text="Taille maximale : 20 Mo.",
    )
    feuilles = forms.MultipleChoiceField(
        choices=CHOIX_FEUILLES,
        initial=TOUTES_FEUILLES,
        widget=forms.CheckboxSelectMultiple,
        label="Feuilles à importer",
        help_text="Sélectionnez au moins une feuille.",
        required=True,
    )

    def clean_fichier(self):
        """Vérifie extension, taille et format Excel (sans vérifier les feuilles)."""
        f = self.cleaned_data["fichier"]
        if not f.name.endswith(".xlsx"):
            raise forms.ValidationError("Seuls les fichiers .xlsx sont acceptés.")
        if f.size > TAILLE_MAX_OCTETS:
            raise forms.ValidationError(
                f"Le fichier dépasse la taille maximale autorisée ({TAILLE_MAX_OCTETS // (1024 * 1024)} Mo)."
            )
        import openpyxl
        try:
            wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
            wb.close()
        except Exception:
            raise forms.ValidationError("Le fichier est corrompu ou n'est pas un fichier Excel valide.")
        f.seek(0)
        return f

    def clean(self):
        """Validation croisée : vérifie que les feuilles sélectionnées sont présentes."""
        cleaned = super().clean()
        fichier = cleaned.get("fichier")
        feuilles = cleaned.get("feuilles", [])
        if not fichier or not feuilles:
            return cleaned
        import openpyxl
        try:
            wb = openpyxl.load_workbook(fichier, read_only=True, data_only=True)
            presentes = set(wb.sheetnames)
            wb.close()
            fichier.seek(0)
        except Exception:
            return cleaned  # déjà géré dans clean_fichier
        manquantes = set(feuilles) - presentes
        if manquantes:
            raise forms.ValidationError(
                f"Feuilles sélectionnées absentes du fichier : {', '.join(sorted(manquantes))}."
            )
        return cleaned
