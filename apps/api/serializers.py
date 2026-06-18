# -*- coding: utf-8 -*-
"""Sérialiseurs DRF SIGFOR (Phase 6.1.1.1 — lecture ; 6.1.1.2 — écriture)."""

from rest_framework import serializers

from apps.puits.models import Forage, ForageHorizon, Puits
from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig


# ─────────────────────────── Référentiels ────────────────────────────────────

class BlocSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bloc
        fields = ["id", "code", "zone", "actif"]


class OperateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Operateur
        fields = ["id", "nom", "actif"]


class ContracteurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contracteur
        fields = ["id", "nom", "actif"]


class RigSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rig
        fields = ["id", "nom", "type_rig", "actif"]


class FormationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Formation
        fields = ["id", "nom", "actif"]


# ─────────────────────────── ForageHorizon ───────────────────────────────────

class ForageHorizonSerializer(serializers.ModelSerializer):
    formation = serializers.StringRelatedField()

    class Meta:
        model = ForageHorizon
        fields = ["id", "formation", "prof_sommet_m", "prof_base_m", "rang"]


# ─────────────────────────── Forage ──────────────────────────────────────────

class ForageSerializer(serializers.ModelSerializer):
    """Sérialiseur Forage — masque les données financières selon le rôle."""

    puits_nom = serializers.CharField(source="puits.nom", read_only=True)
    operateur_nom = serializers.CharField(source="operateur.nom", read_only=True, default=None)
    rig_nom = serializers.CharField(source="rig.nom", read_only=True, default=None)
    contracteur_nom = serializers.CharField(source="contracteur.nom", read_only=True, default=None)
    horizons = ForageHorizonSerializer(many=True, read_only=True)

    class Meta:
        model = Forage
        fields = [
            "id",
            "puits", "puits_nom",
            "operateur", "operateur_nom",
            "rig", "rig_nom",
            "contracteur", "contracteur_nom",
            "annee", "date_debut", "date_fin", "duree_jours",
            "td_ft", "td_m",
            "budget_afe_usd", "cout_reel_usd", "fuel_conso_t",
            "objectif", "resultat", "observations",
            "horizons",
            "cree_le", "modifie_le",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and hasattr(request.user, "peut_voir_donnees_financieres"):
            if not request.user.peut_voir_donnees_financieres():
                data.pop("budget_afe_usd", None)
                data.pop("cout_reel_usd", None)
        return data


# ─────────────────────────── Puits (liste) ───────────────────────────────────

class PuitsListSerializer(serializers.ModelSerializer):
    """Vue liste : champs réduits pour les performances."""

    bloc_code = serializers.CharField(source="bloc.code", read_only=True, default=None)
    operateur_nom = serializers.CharField(source="operateur.nom", read_only=True, default=None)

    class Meta:
        model = Puits
        fields = [
            "id", "nom",
            "bloc", "bloc_code",
            "operateur", "operateur_nom",
            "statut", "type_puits", "environnement",
            "latitude_dd", "longitude_dd",
            "td_ft", "td_m",
            "date_fin_forage",
        ]


# ─────────────────────────── Puits (détail) ──────────────────────────────────

class PuitsDetailSerializer(serializers.ModelSerializer):
    """Vue détail : tous les champs + forages imbriqués."""

    bloc = BlocSerializer(read_only=True)
    operateur = OperateurSerializer(read_only=True)
    formation_td = FormationSerializer(read_only=True)
    forages = ForageSerializer(many=True, read_only=True)

    class Meta:
        model = Puits
        fields = [
            "id", "nom",
            "bloc", "operateur", "formation_td",
            "statut", "type_puits", "environnement",
            "latitude_dd", "longitude_dd",
            "latitude_fond_dd", "longitude_fond_dd",
            "kb_rt_ft", "profondeur_eau_m",
            "td_ft", "td_m",
            "date_fin_forage",
            "observations",
            "est_supprime",
            "forages",
            "cree_le", "modifie_le",
        ]


# ─────────────────────────── Écriture Puits (6.1.1.2) ────────────────────────

class PuitsEcritureSerializer(serializers.ModelSerializer):
    """Sérialiseur de création/modification de puits (Gestionnaire+)."""

    class Meta:
        model = Puits
        fields = [
            "nom", "bloc", "operateur", "formation_td",
            "statut", "type_puits", "environnement",
            "latitude_dd", "longitude_dd",
            "latitude_fond_dd", "longitude_fond_dd",
            "kb_rt_ft", "profondeur_eau_m",
            "td_ft", "td_m",
            "date_fin_forage",
            "observations",
        ]

    def validate_nom(self, valeur):
        from django.db.models import Value
        from django.db.models.functions import Replace, Upper

        nom_normalise = valeur.strip().upper().replace(" ", "")
        qs = Puits.objects.annotate(
            nom_n=Upper(Replace("nom", Value(" "), Value("")))
        ).filter(nom_n=nom_normalise)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                "Un puits avec ce nom (normalisé) existe déjà."
            )
        return valeur.strip()

    def validate(self, data):
        import datetime
        date_fin = data.get("date_fin_forage")
        if date_fin and date_fin > datetime.date.today():
            raise serializers.ValidationError(
                {"date_fin_forage": "La date de fin ne peut pas être dans le futur."}
            )
        td_ft = data.get("td_ft")
        td_m = data.get("td_m")
        if td_ft and not td_m:
            data["td_m"] = round(float(td_ft) * 0.3048, 2)
        return data


# ─────────────────────────── Écriture Forage (6.1.1.2) ───────────────────────

class ForageEcritureSerializer(serializers.ModelSerializer):
    """Sérialiseur de création/modification de forage (Gestionnaire+)."""

    class Meta:
        model = Forage
        fields = [
            "puits", "operateur", "rig", "contracteur",
            "annee", "date_debut", "date_fin", "duree_jours",
            "td_ft", "td_m",
            "budget_afe_usd", "cout_reel_usd", "fuel_conso_t",
            "objectif", "resultat", "observations",
        ]

    def validate(self, data):
        import datetime
        date_debut = data.get("date_debut")
        date_fin = data.get("date_fin")
        if date_debut and date_fin and date_fin < date_debut:
            raise serializers.ValidationError(
                {"date_fin": "La date de fin doit être ≥ à la date de début."}
            )
        annee = data.get("annee")
        if annee and annee > datetime.date.today().year:
            raise serializers.ValidationError(
                {"annee": "L'année ne peut pas être dans le futur."}
            )
        td_ft = data.get("td_ft")
        td_m = data.get("td_m")
        if td_ft and not td_m:
            data["td_m"] = round(float(td_ft) * 0.3048, 2)
        return data
