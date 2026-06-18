# -*- coding: utf-8 -*-
"""Formulaire d'upload du fichier Excel (5.1.1.1)."""

from django import forms

TAILLE_MAX_OCTETS = 20 * 1024 * 1024  # 20 Mo
FEUILLES_ATTENDUES = {"Puits Chrono", "Puits forés depuis 1956", "Puits par blocs", "Doc forage depuis 2011"}


class FormulaireImport(forms.Form):
    fichier = forms.FileField(
        label="Fichier Excel (.xlsx)",
        help_text="Taille maximale : 20 Mo. Le fichier doit contenir les 4 feuilles SIGFOR.",
    )

    def clean_fichier(self):
        f = self.cleaned_data["fichier"]
        if not f.name.endswith(".xlsx"):
            raise forms.ValidationError("Seuls les fichiers .xlsx sont acceptés.")
        if f.size > TAILLE_MAX_OCTETS:
            raise forms.ValidationError(
                f"Le fichier dépasse la taille maximale autorisée ({TAILLE_MAX_OCTETS // (1024*1024)} Mo)."
            )
        # Vérification des feuilles
        import openpyxl
        try:
            wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        except Exception:
            raise forms.ValidationError("Le fichier est corrompu ou n'est pas un fichier Excel valide.")
        feuilles_presentes = set(wb.sheetnames)
        wb.close()
        manquantes = FEUILLES_ATTENDUES - feuilles_presentes
        if manquantes:
            raise forms.ValidationError(
                f"Feuilles manquantes : {', '.join(sorted(manquantes))}."
            )
        # Rembobiner pour la vue
        f.seek(0)
        return f
