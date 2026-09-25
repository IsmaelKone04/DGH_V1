# -*- coding: utf-8 -*-
"""Vues CRUD des puits SIGFOR (4.1.2.1 / 4.2.1.1 / 4.3.1.1).

Permissions (matrice §3.1.1.1) :
  - Lecteur      : view uniquement → liste et détail en lecture seule
  - Gestionnaire : add + change → créer + modifier
  - Admin        : idem + delete → suppression logique + restauration
"""

import csv
import io
import json
import math
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles import finders
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count, FloatField, Q, Sum, Value
from django.db.models.expressions import ExpressionWrapper
from django.db.models.functions import ACos, Cos, Radians, Replace, Sin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

import openpyxl
from openpyxl.styles import Font, PatternFill

from apps.referentiels.models import Bloc, Contracteur, Operateur, Rig

from .forms import ForageForm, HorizonFormSet, PuitsForm
from .models import Environnement, FavoriPuits, Forage, Puits, StatutPuits, TypePuits

PAR_PAGE = 25

# ── Correction #14 : sélection de colonnes visibles ────────────────────────
_COLONNES_FORAGES_DISPO = [
    ("puits", "Puits"),
    ("bloc", "Bloc"),
    ("operateur", "Opérateur"),
    ("contracteur", "Contracteur"),
    ("rig", "Rig"),
    ("annee", "Année"),
    ("date_debut", "Début"),
    ("date_fin", "Fin"),
    ("duree_jours", "Durée (j)"),
    ("td_m", "TD (m)"),
    ("resultat", "Résultat"),
]
_COLONNES_FORAGES_DEFAUT = frozenset(
    ["puits", "bloc", "operateur", "rig", "annee", "date_debut", "date_fin", "td_m", "resultat"]
)

_COLONNES_PUITS_DISPO = [
    ("nom", "Nom"),
    ("bloc", "Bloc"),
    ("statut", "Statut"),
    ("type_puits", "Type"),
    ("environnement", "Env."),
    ("td_m", "TD (m)"),
    ("date_fin_forage", "Date fin"),
    ("etat", "État"),
]
_COLONNES_PUITS_DEFAUT = frozenset(
    ["nom", "bloc", "statut", "type_puits", "environnement", "td_m", "date_fin_forage", "etat"]
)


def _resoudre_colonnes(request, dispo, defaut, col_obligatoire):
    """Résout les colonnes visibles depuis ?cols= (comma-separated) (#14).

    Retourne (frozenset des IDs visibles, chaîne cols pour URL).
    La colonne `col_obligatoire` est toujours incluse.
    """
    cols_param = request.GET.get("cols", "").strip()
    if cols_param:
        demandees = frozenset(c.strip() for c in cols_param.split(",") if c.strip())
        valides = {c[0] for c in dispo}
        visibles = (demandees & valides) | {col_obligatoire}
    else:
        visibles = defaut
    return visibles, ",".join(c[0] for c in dispo if c[0] in visibles)


def _fmt_millions_usd(valeur):
    """Formate un montant USD en M$ ou K$ selon l'ordre de grandeur."""
    if valeur is None:
        return None
    v = float(valeur)
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f} M$"
    if v >= 1_000:
        return f"{v / 1_000:.0f} K$"
    return f"{v:.0f} $"


def service_worker(request):
    """Sert le service worker à la racine (/sw.js) pour une portée PWA sur tout le site.

    Django sert les statiques sous /static/, ce qui limiterait la portée du
    service worker à ce préfixe. On le ré-expose donc ici, à la racine, sans
    authentification (il doit pouvoir s'enregistrer depuis la page de connexion).
    """
    with open(finders.find("js/sw.js"), "rb") as f:
        return HttpResponse(f.read(), content_type="application/javascript")


@login_required
def accueil(request):
    """Tableau de bord d'accueil SIGFOR."""
    from apps.referentiels.models import Operateur

    nb_puits = Puits.objects.filter(est_supprime=False).count()
    nb_forages = Forage.objects.count()
    nb_blocs = Bloc.objects.filter(actif=True).count()
    nb_operateurs = Operateur.objects.filter(actif=True).count()

    par_statut = list(
        Puits.objects.filter(est_supprime=False)
        .exclude(statut__isnull=True)
        .values("statut")
        .annotate(n=Count("id"))
        .order_by("-n")
    )
    par_type = list(
        Puits.objects.filter(est_supprime=False)
        .exclude(type_puits__isnull=True)
        .values("type_puits")
        .annotate(n=Count("id"))
        .order_by("-n")
    )
    forages_recents = (
        Forage.objects.select_related("puits", "puits__bloc", "operateur")
        .order_by("-annee", "-date_debut")[:8]
    )
    forages_par_annee = list(
        Forage.objects.exclude(annee__isnull=True)
        .values("annee")
        .annotate(n=Count("id"))
        .order_by("-annee")[:14]
    )
    max_forages_annee = max((r["n"] for r in forages_par_annee), default=1)

    statut_choices = {v: l for v, l in StatutPuits.choices}
    type_choices = {v: l for v, l in TypePuits.choices}

    # ── KPI améliorés (#9) ──────────────────────────────────────────────────
    agregats = Forage.objects.aggregate(
        somme_afe=Sum("budget_afe_usd"),
        somme_cout=Sum("cout_reel_usd"),
        duree_moy=Avg("duree_jours"),
    )

    # Taux de succès : puits producteurs / puits avec statut connu (hors INCONNU)
    _STATUTS_SUCCES = [
        StatutPuits.GAZ, StatutPuits.HUILE, StatutPuits.GAZ_HUILE,
        StatutPuits.GAZ_CONDENSAT, StatutPuits.EN_SERVICE, StatutPuits.POSITIF,
    ]
    nb_succes = Puits.objects.filter(
        est_supprime=False, statut__in=_STATUTS_SUCCES
    ).count()
    nb_avec_statut = (
        Puits.objects.filter(est_supprime=False)
        .exclude(statut__isnull=True)
        .exclude(statut=StatutPuits.INCONNU)
        .count()
    )
    taux_succes = round(nb_succes / nb_avec_statut * 100) if nb_avec_statut else None

    # Ratio coût réel / AFE (dépassement budgétaire)
    somme_afe = agregats["somme_afe"]
    somme_cout = agregats["somme_cout"]
    if somme_afe and somme_cout and float(somme_afe) > 0:
        ratio_cout_afe = round(float(somme_cout) / float(somme_afe) * 100)
    else:
        ratio_cout_afe = None

    duree_moy = round(float(agregats["duree_moy"]), 1) if agregats["duree_moy"] else None

    favoris_accueil = list(
        FavoriPuits.objects.filter(utilisateur=request.user)
        .select_related("puits", "puits__bloc")
        .order_by("-epingle_le")[:6]
    )

    return render(request, "accueil.html", {
        "nb_puits": nb_puits,
        "nb_forages": nb_forages,
        "nb_blocs": nb_blocs,
        "nb_operateurs": nb_operateurs,
        "par_statut": par_statut,
        "par_type": par_type,
        "forages_recents": forages_recents,
        "forages_par_annee": forages_par_annee,
        "max_forages_annee": max_forages_annee,
        "statut_choices": statut_choices,
        "type_choices": type_choices,
        "total_statut": sum(r["n"] for r in par_statut) or 1,
        "total_type": sum(r["n"] for r in par_type) or 1,
        # KPI améliorés (#9)
        "taux_succes": taux_succes,
        "nb_succes": nb_succes,
        "nb_avec_statut": nb_avec_statut,
        "duree_moy": duree_moy,
        "somme_afe_fmt": _fmt_millions_usd(somme_afe),
        "somme_cout_fmt": _fmt_millions_usd(somme_cout),
        "ratio_cout_afe": ratio_cout_afe,
        # Favoris (#34)
        "favoris_accueil": favoris_accueil,
    })

@login_required
def recherche_globale(request):
    """Recherche unifiée : puits, forages et blocs depuis une seule barre (#10)."""
    q = request.GET.get("q", "").strip()
    resultats_puits = []
    resultats_forages = []
    resultats_blocs = []
    nb_total = 0

    if len(q) >= 2:
        resultats_puits = list(
            Puits.objects.filter(est_supprime=False, nom__icontains=q)
            .select_related("bloc", "operateur")
            .order_by("nom")[:15]
        )
        puits_ids_trouves = {p.pk for p in resultats_puits}

        # Forages : puits dont le nom contient q, hors puits déjà dans la section Puits
        resultats_forages = list(
            Forage.objects.filter(puits__nom__icontains=q)
            .exclude(puits_id__in=puits_ids_trouves)
            .select_related("puits", "puits__bloc", "operateur", "rig")
            .order_by("puits__nom", "-annee")[:15]
        )

        resultats_blocs = list(
            Bloc.objects.filter(actif=True, code__icontains=q)
            .order_by("code")[:15]
        )

        nb_total = len(resultats_puits) + len(resultats_forages) + len(resultats_blocs)

    return render(request, "puits/recherche_globale.html", {
        "q": q,
        "resultats_puits": resultats_puits,
        "resultats_forages": resultats_forages,
        "resultats_blocs": resultats_blocs,
        "nb_total": nb_total,
    })


# Bornes géographiques du projet (Côte d'Ivoire)
_LAT_MIN, _LAT_MAX = 1.0, 8.0
_LON_MIN, _LON_MAX = -9.0, -2.0
_RAYON_MAX_KM = 500.0


@login_required
def recherche_gps(request):
    """Recherche les puits dans un rayon (km) autour d'un point GPS (#13).

    Paramètres GET : lat, lon, rayon_km.
    Utilise la formule Haversine via les fonctions trigonométriques PostgreSQL.
    """
    params = {
        "lat": request.GET.get("lat", "").strip(),
        "lon": request.GET.get("lon", "").strip(),
        "rayon_km": request.GET.get("rayon_km", "").strip(),
    }

    erreurs = {}
    resultats = []
    recherche_effectuee = False

    lat_centre = lon_centre = rayon_km = None

    if any(params.values()):
        # Validation latitude
        try:
            lat_centre = float(params["lat"])
            if not (_LAT_MIN <= lat_centre <= _LAT_MAX):
                erreurs["lat"] = f"Latitude hors bornes [{_LAT_MIN}, {_LAT_MAX}]."
        except (ValueError, TypeError):
            erreurs["lat"] = "Latitude invalide (ex. 4.5)."

        # Validation longitude
        try:
            lon_centre = float(params["lon"])
            if not (_LON_MIN <= lon_centre <= _LON_MAX):
                erreurs["lon"] = f"Longitude hors bornes [{_LON_MIN}, {_LON_MAX}]."
        except (ValueError, TypeError):
            erreurs["lon"] = "Longitude invalide (ex. -4.5)."

        # Validation rayon
        try:
            rayon_km = float(params["rayon_km"])
            if rayon_km <= 0 or rayon_km > _RAYON_MAX_KM:
                erreurs["rayon_km"] = f"Rayon hors bornes (0 < rayon ≤ {_RAYON_MAX_KM} km)."
        except (ValueError, TypeError):
            erreurs["rayon_km"] = "Rayon invalide (ex. 50)."

        if not erreurs:
            recherche_effectuee = True
            # Haversine pré-calculé pour le point centre
            lat_r = math.radians(lat_centre)
            lon_r = math.radians(lon_centre)

            distance_expr = ExpressionWrapper(
                Value(6371.0) * ACos(
                    # Clamper à 1.0 pour éviter les erreurs d'arrondi sur acos
                    Value(min(1.0, math.sin(lat_r))) * Sin(Radians("latitude_dd"))
                    + Value(math.cos(lat_r)) * Cos(Radians("latitude_dd"))
                    * Cos(Radians("longitude_dd") - Value(lon_r))
                ),
                output_field=FloatField(),
            )

            resultats = list(
                Puits.objects.filter(
                    est_supprime=False,
                    latitude_dd__isnull=False,
                    longitude_dd__isnull=False,
                )
                .select_related("bloc", "operateur")
                .annotate(distance_km=distance_expr)
                .filter(distance_km__lte=rayon_km)
                .order_by("distance_km")[:100]
            )

    return render(request, "puits/recherche_gps.html", {
        "params": params,
        "erreurs": erreurs,
        "resultats": resultats,
        "recherche_effectuee": recherche_effectuee,
        "nb_resultats": len(resultats),
    })


_CHAMPS_TRI = {
    "nom": "nom",
    "-nom": "-nom",
    "bloc": "bloc__code",
    "-bloc": "-bloc__code",
    "statut": "statut",
    "-statut": "-statut",
    "td_m": "td_m",
    "-td_m": "-td_m",
    "date": "date_fin_forage",
    "-date": "-date_fin_forage",
}

def _ajuster_largeurs_colonnes(feuille, largeur_max=60):
    """Ajuste la largeur de chaque colonne au contenu le plus long (borné),
    plutôt qu'à la seule longueur de l'en-tête — sinon une donnée plus
    longue que son titre de colonne reste tronquée à l'ouverture.

    Configure aussi la mise en page à l'impression en paysage, ajustée à
    la largeur de la page — un tableau de 15+ colonnes imprimé en portrait
    par défaut est rétréci automatiquement par Excel, donnant l'impression
    que les colonnes n'ont pas été élargies malgré leur largeur réelle."""
    for colonne in feuille.columns:
        plus_long = max(
            (len(str(c.value)) for c in colonne if c.value is not None), default=0
        )
        feuille.column_dimensions[colonne[0].column_letter].width = min(
            max(plus_long + 2, 12), largeur_max
        )
    feuille.page_setup.orientation = feuille.ORIENTATION_LANDSCAPE
    feuille.page_setup.fitToWidth = 1
    feuille.page_setup.fitToHeight = 0
    feuille.sheet_properties.pageSetUpPr.fitToPage = True
    feuille.freeze_panes = "A2"


# Colonnes export — correspondance avec les feuilles Excel source (4.3.1.1)
_EN_TETES_EXPORT = [
    "Nom",
    "Bloc",
    "Opérateur",
    "Statut",
    "Type",
    "Environnement",
    "TD (ft)",
    "TD (m)",
    "KB/RT (ft)",
    "Profondeur eau (m)",
    "Formation au TD",
    "Latitude tête (°)",
    "Longitude tête (°)",
    "Latitude fond (°)",
    "Longitude fond (°)",
    "Date fin forage",
    "État",
]


def _ligne_puits(p):
    """Convertit un objet Puits en liste de valeurs pour l'export."""
    return [
        p.nom,
        p.bloc.code if p.bloc else "",
        p.operateur.nom if p.operateur else "",
        p.get_statut_display() if p.statut else "",
        p.get_type_puits_display() if p.type_puits else "",
        p.get_environnement_display() if p.environnement else "",
        float(p.td_ft) if p.td_ft is not None else "",
        float(p.td_m) if p.td_m is not None else "",
        float(p.kb_rt_ft) if p.kb_rt_ft is not None else "",
        float(p.profondeur_eau_m) if p.profondeur_eau_m is not None else "",
        p.formation_td.nom if p.formation_td else "",
        float(p.latitude_dd) if p.latitude_dd is not None else "",
        float(p.longitude_dd) if p.longitude_dd is not None else "",
        float(p.latitude_fond_dd) if p.latitude_fond_dd is not None else "",
        float(p.longitude_fond_dd) if p.longitude_fond_dd is not None else "",
        str(p.date_fin_forage) if p.date_fin_forage else "",
        "Supprimé" if p.est_supprime else "Actif",
    ]


def _construire_qs(request):
    """Construit le queryset filtré (partagé par liste, export Excel et CSV)."""
    qs = Puits.objects.select_related("bloc", "operateur", "formation_td")

    recherche = request.GET.get("q", "").strip()
    if recherche:
        terme_norm = recherche.replace(" ", "")
        qs = qs.annotate(
            _nom_norm=Replace("nom", Value(" "), Value(""))
        ).filter(_nom_norm__icontains=terme_norm)

    statut = request.GET.get("statut", "")
    if statut:
        qs = qs.filter(statut=statut)

    type_puits = request.GET.get("type_puits", "")
    if type_puits:
        qs = qs.filter(type_puits=type_puits)

    environnement = request.GET.get("environnement", "")
    if environnement:
        qs = qs.filter(environnement=environnement)

    bloc_id = request.GET.get("bloc", "")
    if bloc_id:
        qs = qs.filter(bloc_id=bloc_id)

    operateur_id = request.GET.get("operateur", "")
    if operateur_id:
        qs = qs.filter(operateur_id=operateur_id)

    td_min = request.GET.get("td_min", "").strip()
    if td_min:
        try:
            qs = qs.filter(td_ft__gte=Decimal(td_min))
        except (InvalidOperation, ValueError):
            pass

    td_max = request.GET.get("td_max", "").strip()
    if td_max:
        try:
            qs = qs.filter(td_ft__lte=Decimal(td_max))
        except (InvalidOperation, ValueError):
            pass

    annee_min = request.GET.get("annee_min", "").strip()
    if annee_min:
        try:
            qs = qs.filter(date_fin_forage__year__gte=int(annee_min))
        except (ValueError, TypeError):
            pass

    annee_max = request.GET.get("annee_max", "").strip()
    if annee_max:
        try:
            qs = qs.filter(date_fin_forage__year__lte=int(annee_max))
        except (ValueError, TypeError):
            pass

    afficher_supprimes = request.GET.get("supprimes") == "1"
    if not afficher_supprimes:
        qs = qs.filter(est_supprime=False)

    tri = request.GET.get("tri", "nom")
    qs = qs.order_by(_CHAMPS_TRI.get(tri, "nom"))

    return qs, afficher_supprimes


@login_required
def liste(request):
    """Liste paginée des puits avec filtres multicritères (4.2.1.1)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    qs, afficher_supprimes = _construire_qs(request)

    # Récupération des paramètres individuels pour ré-affichage dans le template
    recherche = request.GET.get("q", "").strip()
    statut = request.GET.get("statut", "")
    type_puits = request.GET.get("type_puits", "")
    environnement = request.GET.get("environnement", "")
    bloc_id = request.GET.get("bloc", "")
    operateur_id = request.GET.get("operateur", "")
    td_min = request.GET.get("td_min", "").strip()
    td_max = request.GET.get("td_max", "").strip()
    annee_min = request.GET.get("annee_min", "").strip()
    annee_max = request.GET.get("annee_max", "").strip()
    tri = request.GET.get("tri", "nom")

    # Colonnes visibles (#14)
    cols_visibles, cols_str = _resoudre_colonnes(
        request, _COLONNES_PUITS_DISPO, _COLONNES_PUITS_DEFAUT, "nom"
    )

    paginator = Paginator(qs, PAR_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)
    if cols_str:
        params["cols"] = cols_str
    elif "cols" in params:
        del params["cols"]

    filtres_dict = {
        "q": recherche,
        "statut": statut,
        "type_puits": type_puits,
        "environnement": environnement,
        "bloc": bloc_id,
        "operateur": operateur_id,
        "td_min": td_min,
        "td_max": td_max,
        "annee_min": annee_min,
        "annee_max": annee_max,
        "tri": tri,
        "cols": cols_str,
    }

    puits_favoris_ids = set(
        FavoriPuits.objects.filter(utilisateur=request.user)
        .values_list("puits_id", flat=True)
    )

    gabarit = (
        "puits/_resultats_puits.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/liste.html"
    )

    return render(
        request,
        gabarit,
        {
            "page_obj": page_obj,
            "recherche": recherche,
            "statut_actif": statut,
            "type_actif": type_puits,
            "environnement_actif": environnement,
            "bloc_actif": bloc_id,
            "operateur_actif": operateur_id,
            "td_min": td_min,
            "td_max": td_max,
            "annee_min": annee_min,
            "annee_max": annee_max,
            "tri": tri,
            "afficher_supprimes": afficher_supprimes,
            "statuts": StatutPuits.choices,
            "types": TypePuits.choices,
            "environnements": Environnement.choices,
            "blocs": Bloc.objects.filter(actif=True).order_by("code"),
            "operateurs": Operateur.objects.filter(actif=True).order_by("nom"),
            "params_filtres": params.urlencode(),
            "filtres_dict": filtres_dict,
            "colonnes_disponibles": _COLONNES_PUITS_DISPO,
            "colonnes_visibles": cols_visibles,
            "colonnes_visibles_str": cols_str,
            "peut_ajouter": request.user.has_perm("puits.add_puits"),
            "peut_modifier": request.user.has_perm("puits.change_puits"),
            "peut_supprimer": request.user.has_perm("puits.delete_puits"),
            "puits_favoris_ids": puits_favoris_ids,
        },
    )


@login_required
def detail(request, pk):
    """Fiche consolidée d'un puits (4.2.1.2) : identité, forages + horizons, audit."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=pk)

    forages = (
        puits.forages
        .select_related("operateur", "rig", "contracteur")
        .prefetch_related("horizons__formation")
        .order_by("annee", "date_debut")
    )

    # Historique d'audit visible par Gestionnaire et Admin uniquement
    peut_voir_audit = request.user.has_perm("puits.change_puits")
    historique_audit = []
    if peut_voir_audit:
        records = list(
            puits.history.select_related("history_user").order_by("-history_date")[:15]
        )
        for i, rec in enumerate(records):
            prev = records[i + 1] if i + 1 < len(records) else None
            changements = []
            if prev:
                try:
                    delta = rec.diff_against(prev)
                    changements = [
                        {"champ": c.field, "avant": c.old, "apres": c.new}
                        for c in delta.changes
                    ]
                except Exception:
                    pass
            historique_audit.append(
                {
                    "date": rec.history_date,
                    "utilisateur": rec.history_user,
                    "type": rec.get_history_type_display(),
                    "changements": changements,
                }
            )

    est_favori = FavoriPuits.objects.filter(utilisateur=request.user, puits=puits).exists()

    return render(
        request,
        "puits/detail.html",
        {
            "puits": puits,
            "forages": forages,
            "peut_modifier": request.user.has_perm("puits.change_puits"),
            "peut_supprimer": request.user.has_perm("puits.delete_puits"),
            "peut_voir_audit": peut_voir_audit,
            "historique_audit": historique_audit,
            "est_favori": est_favori,
        },
    )


@login_required
def liste_chronologique(request):
    """Tous les puits actifs triés chronologiquement par date_fin_forage (4.2.1.2)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied
    qs = (
        Puits.objects.filter(est_supprime=False)
        .select_related("bloc", "operateur")
        .order_by("date_fin_forage", "nom")
    )
    paginator = Paginator(qs, PAR_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "puits/liste_chronologique.html", {"page_obj": page_obj})


@login_required
def liste_par_bloc(request):
    """Puits actifs regroupés par bloc (4.2.1.2)."""
    from itertools import groupby

    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied
    puits_qs = list(
        Puits.objects.filter(est_supprime=False)
        .select_related("bloc", "operateur")
        .order_by("bloc__code", "nom")
    )
    groupes = []
    for code_bloc, puits_iter in groupby(
        puits_qs, key=lambda p: p.bloc.code if p.bloc else None
    ):
        groupes.append(
            {
                "code_bloc": code_bloc or "Sans bloc",
                "puits": list(puits_iter),
            }
        )
    return render(
        request,
        "puits/liste_par_bloc.html",
        {
            "groupes": groupes,
            "total": len(puits_qs),
        },
    )


@login_required
def exporter_excel(request):
    """Export Excel de la liste filtrée (4.3.1.1) — colonnes = feuilles Excel source."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    qs, _ = _construire_qs(request)

    classeur = openpyxl.Workbook()
    feuille = classeur.active
    feuille.title = "Puits"

    # En-tête en gras sur fond gris clair
    en_tete_style = Font(bold=True)
    fond_gris = PatternFill(fill_type="solid", fgColor="D9D9D9")
    for col_idx, titre in enumerate(_EN_TETES_EXPORT, start=1):
        cellule = feuille.cell(row=1, column=col_idx, value=titre)
        cellule.font = en_tete_style
        cellule.fill = fond_gris

    for row_idx, p in enumerate(qs, start=2):
        for col_idx, valeur in enumerate(_ligne_puits(p), start=1):
            feuille.cell(row=row_idx, column=col_idx, value=valeur)

    _ajuster_largeurs_colonnes(feuille)

    date_export = timezone.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"sigfor_puits_{date_export}.xlsx"

    buffer = io.BytesIO()
    classeur.save(buffer)
    buffer.seek(0)

    reponse = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


@login_required
def exporter_csv(request):
    """Export CSV de la liste filtrée (4.3.1.1) — colonnes = feuilles Excel source."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    qs, _ = _construire_qs(request)

    date_export = timezone.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"sigfor_puits_{date_export}.csv"

    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    reponse.write("﻿")  # BOM UTF-8 pour compatibilité Excel

    writer = csv.writer(reponse, delimiter=";")
    writer.writerow(_EN_TETES_EXPORT)
    for p in qs:
        writer.writerow(_ligne_puits(p))

    return reponse


@login_required
def exporter_pdf(request, pk):
    """Export PDF de la fiche puits via WeasyPrint (4.3.1.2)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied
    from weasyprint import HTML as WeasyHTML  # import lazy — requiert GTK système
    puits = get_object_or_404(Puits, pk=pk)
    forages = (
        puits.forages
        .select_related("operateur", "rig", "contracteur")
        .prefetch_related("horizons__formation")
        .order_by("annee", "date_debut")
    )
    peut_voir_finances = request.user.has_perm("puits.change_puits")
    contexte = {
        "puits": puits,
        "forages": forages,
        "peut_voir_finances": peut_voir_finances,
        "date_generation": timezone.now().strftime("%d/%m/%Y %H:%M"),
        "utilisateur": str(request.user),
    }
    html_str = render_to_string("puits/fiche_pdf.html", contexte, request=request)
    pdf_bytes = WeasyHTML(
        string=html_str, base_url=request.build_absolute_uri("/")
    ).write_pdf()
    nom = puits.nom.replace(" ", "_").replace("/", "-")
    nom_fichier = f"sigfor_{nom}_{timezone.now().strftime('%Y%m%d')}.pdf"
    reponse = HttpResponse(pdf_bytes, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


@login_required
def creer(request):
    """Formulaire de création d'un puits."""
    if not request.user.has_perm("puits.add_puits"):
        raise PermissionDenied
    formulaire = PuitsForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        obj = formulaire.save(commit=False)
        obj._history_user = request.user
        obj.save()
        messages.success(request, f"Puits « {obj} » créé avec succès.")
        if request.headers.get("HX-Request") == "true":
            return HttpResponse(
                headers={"HX-Redirect": reverse("puits:detail", args=[obj.pk])}
            )
        return redirect("puits:detail", pk=obj.pk)
    gabarit = (
        "puits/_form_modal.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/form.html"
    )
    return render(
        request,
        gabarit,
        {"formulaire": formulaire, "action": "Créer"},
    )


@login_required
def modifier(request, pk):
    """Formulaire de modification d'un puits."""
    if not request.user.has_perm("puits.change_puits"):
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=pk)
    formulaire = PuitsForm(request.POST or None, instance=puits)
    if request.method == "POST" and formulaire.is_valid():
        obj = formulaire.save(commit=False)
        obj._history_user = request.user
        obj.save()
        messages.success(request, f"Puits « {obj} » modifié avec succès.")
        if request.headers.get("HX-Request") == "true":
            return HttpResponse(
                headers={"HX-Redirect": reverse("puits:detail", args=[obj.pk])}
            )
        return redirect("puits:detail", pk=obj.pk)
    gabarit = (
        "puits/_form_modal.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/form.html"
    )
    return render(
        request,
        gabarit,
        {"formulaire": formulaire, "action": "Modifier", "puits": puits},
    )


@login_required
def supprimer(request, pk):
    """Suppression logique d'un puits (POST uniquement, Admin)."""
    if not request.user.has_perm("puits.delete_puits"):
        raise PermissionDenied
    if request.method != "POST":
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=pk, est_supprime=False)
    puits.est_supprime = True
    puits._history_user = request.user
    puits.save(update_fields=["est_supprime", "modifie_le"])
    messages.success(request, f"Puits « {puits} » supprimé (suppression logique).")
    return redirect("puits:liste")


@login_required
def restaurer(request, pk):
    """Restauration d'un puits supprimé (POST uniquement, Admin)."""
    if not request.user.has_perm("puits.delete_puits"):
        raise PermissionDenied
    if request.method != "POST":
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=pk, est_supprime=True)
    puits.est_supprime = False
    puits._history_user = request.user
    puits.save(update_fields=["est_supprime", "modifie_le"])
    messages.success(request, f"Puits « {puits} » restauré.")
    return redirect("puits:detail", pk=puits.pk)


# ---------------------------------------------------------------------------
# Vues Forage (4.1.2.2)
# ---------------------------------------------------------------------------

_EN_TETES_EXPORT_FORAGES = [
    "Nom du puits",
    "Bloc",
    "Opérateur",
    "Contracteur",
    "Rig",
    "Année",
    "Date début",
    "Date fin",
    "Durée (j)",
    "TD (ft)",
    "TD (m)",
    "Objectif",
    "Résultat",
    "Budget AFE (USD)",
    "Coût réel (USD)",
]

_COLONNES_TRI_FORAGES = {
    "puits": "puits__nom",
    "bloc": "puits__bloc__code",
    "operateur": "operateur__nom",
    "contracteur": "contracteur__nom",
    "rig": "rig__nom",
    "annee": "annee",
    "debut": "date_debut",
    "fin": "date_fin",
    "duree": "duree_jours",
    "td": "td_m",
}


def _ligne_forage(f):
    """Convertit un objet Forage en liste de valeurs pour l'export."""
    return [
        f.puits.nom,
        f.puits.bloc.code if f.puits.bloc else "",
        f.operateur.nom if f.operateur else "",
        f.contracteur.nom if f.contracteur else "",
        f.rig.nom if f.rig else "",
        f.annee or "",
        str(f.date_debut) if f.date_debut else "",
        str(f.date_fin) if f.date_fin else "",
        f.duree_jours or "",
        float(f.td_ft) if f.td_ft is not None else "",
        float(f.td_m) if f.td_m is not None else "",
        f.objectif or "",
        f.resultat or "",
        float(f.budget_afe_usd) if f.budget_afe_usd is not None else "",
        float(f.cout_reel_usd) if f.cout_reel_usd is not None else "",
    ]


def _construire_qs_forages(request):
    """Construit le queryset filtré des forages (partagé liste + exports)."""
    from datetime import date as date_type
    qs = Forage.objects.select_related(
        "puits", "puits__bloc", "puits__operateur",
        "operateur", "rig", "contracteur",
    )

    q_puits = request.GET.get("puits", "").strip()
    q_bloc = request.GET.get("bloc", "")
    q_operateur = request.GET.get("operateur", "")
    q_contracteur = request.GET.get("contracteur", "")
    q_rig = request.GET.get("rig", "")
    q_annee = request.GET.get("annee", "").strip()
    q_resultat = request.GET.get("resultat", "").strip()
    q_date_debut_min = request.GET.get("date_debut_min", "").strip()
    q_date_debut_max = request.GET.get("date_debut_max", "").strip()
    q_td_min = request.GET.get("td_min", "").strip()
    q_td_max = request.GET.get("td_max", "").strip()

    if q_puits:
        qs = qs.filter(puits__nom__icontains=q_puits)
    if q_bloc:
        qs = qs.filter(puits__bloc_id=q_bloc)
    if q_operateur:
        qs = qs.filter(operateur_id=q_operateur)
    if q_contracteur:
        qs = qs.filter(contracteur_id=q_contracteur)
    if q_rig:
        qs = qs.filter(rig_id=q_rig)
    if q_annee:
        qs = qs.filter(annee=q_annee)
    if q_resultat:
        qs = qs.filter(resultat__icontains=q_resultat)

    # Filtre date début — on parse silencieusement les valeurs invalides (#11)
    date_min_ok = None
    date_max_ok = None
    if q_date_debut_min:
        try:
            date_min_ok = date_type.fromisoformat(q_date_debut_min)
            qs = qs.filter(date_debut__gte=date_min_ok)
        except ValueError:
            q_date_debut_min = ""
    if q_date_debut_max:
        try:
            date_max_ok = date_type.fromisoformat(q_date_debut_max)
            qs = qs.filter(date_debut__lte=date_max_ok)
        except ValueError:
            q_date_debut_max = ""

    # Filtre profondeur TD en mètres — valeurs invalides ignorées silencieusement (#12)
    if q_td_min:
        try:
            qs = qs.filter(td_m__gte=float(q_td_min))
        except ValueError:
            q_td_min = ""
    if q_td_max:
        try:
            qs = qs.filter(td_m__lte=float(q_td_max))
        except ValueError:
            q_td_max = ""

    tri = request.GET.get("tri", "annee")
    ordre = request.GET.get("ordre", "desc")
    champ_tri = _COLONNES_TRI_FORAGES.get(tri, "annee")
    if ordre == "asc":
        qs = qs.order_by(champ_tri, "puits__nom")
    else:
        qs = qs.order_by(f"-{champ_tri}", "puits__nom")

    filtres = {
        "puits": q_puits,
        "bloc": q_bloc,
        "operateur": q_operateur,
        "contracteur": q_contracteur,
        "rig": q_rig,
        "annee": q_annee,
        "resultat": q_resultat,
        "date_debut_min": q_date_debut_min,
        "date_debut_max": q_date_debut_max,
        "td_min": q_td_min,
        "td_max": q_td_max,
        "tri": tri,
        "ordre": ordre,
    }
    return qs, filtres


@login_required
def liste_forages(request):
    """Liste globale de tous les forages avec filtres multicritères."""
    if not request.user.has_perm("puits.view_forage"):
        raise PermissionDenied

    qs, filtres = _construire_qs_forages(request)

    # Colonnes visibles (#14)
    cols_visibles, cols_str = _resoudre_colonnes(
        request, _COLONNES_FORAGES_DISPO, _COLONNES_FORAGES_DEFAUT, "puits"
    )
    filtres["cols"] = cols_str

    paginator = Paginator(qs, PAR_PAGE)
    page = paginator.get_page(request.GET.get("page"))

    annees = (
        Forage.objects.exclude(annee=None)
        .values_list("annee", flat=True)
        .distinct()
        .order_by("-annee")
    )

    gabarit = (
        "puits/_resultats_forages.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/forage_liste.html"
    )

    return render(request, gabarit, {
        "page_obj": page,
        "blocs": Bloc.objects.filter(actif=True).order_by("code"),
        "operateurs": Operateur.objects.filter(actif=True).order_by("nom"),
        "contracteurs": Contracteur.objects.filter(actif=True).order_by("nom"),
        "rigs": Rig.objects.filter(actif=True).order_by("nom"),
        "annees": annees,
        "filtres": filtres,
        "total": qs.count(),
        "colonnes_disponibles": _COLONNES_FORAGES_DISPO,
        "colonnes_visibles": cols_visibles,
        "colonnes_visibles_str": cols_str,
    })


@login_required
def exporter_excel_forages(request):
    """Export Excel de la liste filtrée des forages."""
    if not request.user.has_perm("puits.view_forage"):
        raise PermissionDenied

    qs, _ = _construire_qs_forages(request)

    classeur = openpyxl.Workbook()
    feuille = classeur.active
    feuille.title = "Forages"

    en_tete_style = Font(bold=True)
    fond_gris = PatternFill(fill_type="solid", fgColor="D9D9D9")
    for col_idx, titre in enumerate(_EN_TETES_EXPORT_FORAGES, start=1):
        cellule = feuille.cell(row=1, column=col_idx, value=titre)
        cellule.font = en_tete_style
        cellule.fill = fond_gris

    for row_idx, f in enumerate(qs, start=2):
        for col_idx, valeur in enumerate(_ligne_forage(f), start=1):
            feuille.cell(row=row_idx, column=col_idx, value=valeur)

    _ajuster_largeurs_colonnes(feuille)

    date_export = timezone.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"sigfor_forages_{date_export}.xlsx"

    buffer = io.BytesIO()
    classeur.save(buffer)
    buffer.seek(0)

    reponse = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


@login_required
def exporter_csv_forages(request):
    """Export CSV de la liste filtrée des forages."""
    if not request.user.has_perm("puits.view_forage"):
        raise PermissionDenied

    qs, _ = _construire_qs_forages(request)

    date_export = timezone.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"sigfor_forages_{date_export}.csv"

    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    reponse.write("﻿")  # BOM UTF-8

    writer = csv.writer(reponse, delimiter=";")
    writer.writerow(_EN_TETES_EXPORT_FORAGES)
    for f in qs:
        writer.writerow(_ligne_forage(f))

    return reponse


@login_required
def exporter_pdf_forages(request):
    """Export PDF de la liste filtrée des forages via WeasyPrint (#15)."""
    if not request.user.has_perm("puits.view_forage"):
        raise PermissionDenied

    from weasyprint import HTML as WeasyHTML

    qs, filtres = _construire_qs_forages(request)
    peut_voir_finances = request.user.has_perm("puits.change_puits")

    if peut_voir_finances:
        en_tetes = _EN_TETES_EXPORT_FORAGES
    else:
        en_tetes = _EN_TETES_EXPORT_FORAGES[:-2]

    lignes = []
    for f in qs:
        valeurs = _ligne_forage(f)
        if not peut_voir_finances:
            valeurs = valeurs[:-2]
        lignes.append(valeurs)

    filtres_actifs = {
        k: v for k, v in filtres.items()
        if v and k not in ("tri", "ordre", "cols")
    }

    contexte = {
        "en_tetes": en_tetes,
        "lignes": lignes,
        "total": len(lignes),
        "filtres_actifs": filtres_actifs,
        "date_generation": timezone.now().strftime("%d/%m/%Y %H:%M"),
        "utilisateur": str(request.user),
    }

    html_str = render_to_string(
        "puits/forage_liste_pdf.html", contexte, request=request
    )
    pdf_bytes = WeasyHTML(
        string=html_str, base_url=request.build_absolute_uri("/")
    ).write_pdf()

    date_export = timezone.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"sigfor_forages_{date_export}.pdf"

    reponse = HttpResponse(pdf_bytes, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


@login_required
def forage_detail(request, puits_pk, pk):
    """Fiche de consultation d'un forage avec ses horizons."""
    if not request.user.has_perm("puits.view_forage"):
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=puits_pk)
    forage = get_object_or_404(Forage, pk=pk, puits=puits)
    return render(
        request,
        "puits/forage_detail.html",
        {
            "puits": puits,
            "forage": forage,
            "horizons": forage.horizons.select_related("formation").order_by("rang"),
            "peut_modifier": request.user.has_perm("puits.change_forage"),
            "peut_supprimer": request.user.has_perm("puits.delete_forage"),
            "forage_label": f"Forage {forage.annee}" if forage.annee else "Forage",
        },
    )


@login_required
def forage_creer(request, puits_pk):
    """Formulaire de création d'un forage + horizons inline."""
    if not request.user.has_perm("puits.add_forage"):
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=puits_pk, est_supprime=False)
    formulaire = ForageForm(request.POST or None)
    formset = HorizonFormSet(request.POST or None)
    if request.method == "POST" and formulaire.is_valid() and formset.is_valid():
        forage = formulaire.save(commit=False)
        forage.puits = puits
        forage._history_user = request.user
        forage.save()
        formset.instance = forage
        horizons = formset.save(commit=False)
        for h in horizons:
            h._history_user = request.user
            h.save()
        for h in formset.deleted_objects:
            h.delete()
        messages.success(request, f"Forage créé pour le puits « {puits} ».")
        if request.headers.get("HX-Request") == "true":
            return HttpResponse(
                headers={
                    "HX-Redirect": reverse(
                        "puits:forage_detail", args=[puits.pk, forage.pk]
                    )
                }
            )
        return redirect("puits:forage_detail", puits_pk=puits.pk, pk=forage.pk)
    gabarit = (
        "puits/_forage_form_modal.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/forage_form.html"
    )
    return render(
        request,
        gabarit,
        {
            "puits": puits,
            "formulaire": formulaire,
            "formset_horizons": formset,
            "action": "Créer",
        },
    )


@login_required
def forage_modifier(request, puits_pk, pk):
    """Formulaire de modification d'un forage + horizons inline."""
    if not request.user.has_perm("puits.change_forage"):
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=puits_pk, est_supprime=False)
    forage = get_object_or_404(Forage, pk=pk, puits=puits)
    formulaire = ForageForm(request.POST or None, instance=forage)
    formset = HorizonFormSet(request.POST or None, instance=forage)
    if request.method == "POST" and formulaire.is_valid() and formset.is_valid():
        obj = formulaire.save(commit=False)
        obj._history_user = request.user
        obj.save()
        horizons = formset.save(commit=False)
        for h in horizons:
            h._history_user = request.user
            h.save()
        for h in formset.deleted_objects:
            h.delete()
        messages.success(request, "Forage modifié.")
        if request.headers.get("HX-Request") == "true":
            return HttpResponse(
                headers={
                    "HX-Redirect": reverse(
                        "puits:forage_detail", args=[puits.pk, forage.pk]
                    )
                }
            )
        return redirect("puits:forage_detail", puits_pk=puits.pk, pk=forage.pk)
    gabarit = (
        "puits/_forage_form_modal.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/forage_form.html"
    )
    return render(
        request,
        gabarit,
        {
            "puits": puits,
            "forage": forage,
            "formulaire": formulaire,
            "formset_horizons": formset,
            "action": "Modifier",
        },
    )


@login_required
def rapport_statistiques(request):
    """Rapport statistique : puits actifs par statut/type/bloc/opérateur/décennie (4.3.2.1)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    base = Puits.objects.filter(est_supprime=False)
    total = base.count()

    statuts_map = dict(StatutPuits.choices)
    types_map = dict(TypePuits.choices)

    par_statut = [
        {"key": r["statut"] or "", "label": statuts_map.get(r["statut"], r["statut"] or "—"), "total": r["total"]}
        for r in base.values("statut").annotate(total=Count("id")).order_by("-total")
    ]

    par_type = [
        {"key": r["type_puits"] or "", "label": types_map.get(r["type_puits"], r["type_puits"] or "—"), "total": r["total"]}
        for r in base.values("type_puits").annotate(total=Count("id")).order_by("-total")
    ]

    par_bloc = [
        {"label": r["bloc__code"] or "Sans bloc", "total": r["total"]}
        for r in base.values("bloc__code").annotate(total=Count("id")).order_by("-total")
    ]

    par_operateur = [
        {"label": r["operateur__nom"] or "Non renseigné", "total": r["total"]}
        for r in base.values("operateur__nom").annotate(total=Count("id")).order_by("-total")
    ]

    decennies: dict = defaultdict(int)
    for d in base.exclude(date_fin_forage=None).values_list("date_fin_forage", flat=True):
        decennies[(d.year // 10) * 10] += 1
    par_decennie = [{"label": f"{dec}s", "total": n} for dec, n in sorted(decennies.items())]
    sans_date = base.filter(date_fin_forage=None).count()
    if sans_date:
        par_decennie.append({"label": "Date inconnue", "total": sans_date})

    couleurs_statut = {
        "SEC": "#6c757d", "GAZ": "#0d6efd", "HUILE": "#198754",
        "GAZ_HUILE": "#0dcaf0", "GAZ_CONDENSAT": "#fd7e14",
        "EN_SERVICE": "#20c997", "INCONNU": "#adb5bd",
    }
    couleurs_type = {
        "EXPLORATION": "#0d2137", "DEVELOPPEMENT": "#163352",
        "EVALUATION": "#c87800", "PRODUCTION": "#198754", "INJECTION": "#6f42c1",
    }

    json_statut = json.dumps({
        "labels": [r["label"] for r in par_statut],
        "data": [r["total"] for r in par_statut],
        "couleurs": [couleurs_statut.get(r["key"], "#adb5bd") for r in par_statut],
    })
    json_type = json.dumps({
        "labels": [r["label"] for r in par_type],
        "data": [r["total"] for r in par_type],
        "couleurs": [couleurs_type.get(r["key"], "#adb5bd") for r in par_type],
    })
    json_decennie = json.dumps({
        "labels": [r["label"] for r in par_decennie],
        "data": [r["total"] for r in par_decennie],
    })
    top_operateurs = par_operateur[:10]
    json_operateur = json.dumps({
        "labels": [r["label"] for r in top_operateurs],
        "data": [r["total"] for r in top_operateurs],
    })

    return render(
        request,
        "puits/rapport_statistiques.html",
        {
            "total": total,
            "par_statut": par_statut,
            "par_type": par_type,
            "par_bloc": par_bloc,
            "par_operateur": par_operateur,
            "par_decennie": par_decennie,
            "json_statut": json_statut,
            "json_type": json_type,
            "json_decennie": json_decennie,
            "json_operateur": json_operateur,
        },
    )


@login_required
def exporter_pdf_statistiques(request):
    """Export PDF du rapport statistique des puits actifs via WeasyPrint (#16)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    from weasyprint import HTML as WeasyHTML

    base = Puits.objects.filter(est_supprime=False)
    total = base.count()

    statuts_map = dict(StatutPuits.choices)
    types_map = dict(TypePuits.choices)

    par_statut = [
        {"key": r["statut"] or "", "label": statuts_map.get(r["statut"], r["statut"] or "—"), "total": r["total"]}
        for r in base.values("statut").annotate(total=Count("id")).order_by("-total")
    ]
    par_type = [
        {"key": r["type_puits"] or "", "label": types_map.get(r["type_puits"], r["type_puits"] or "—"), "total": r["total"]}
        for r in base.values("type_puits").annotate(total=Count("id")).order_by("-total")
    ]
    par_bloc = [
        {"label": r["bloc__code"] or "Sans bloc", "total": r["total"]}
        for r in base.values("bloc__code").annotate(total=Count("id")).order_by("-total")
    ]
    par_operateur = [
        {"label": r["operateur__nom"] or "Non renseigné", "total": r["total"]}
        for r in base.values("operateur__nom").annotate(total=Count("id")).order_by("-total")
    ]
    decennies: dict = defaultdict(int)
    for d in base.exclude(date_fin_forage=None).values_list("date_fin_forage", flat=True):
        decennies[(d.year // 10) * 10] += 1
    par_decennie = [{"label": f"{dec}s", "total": n} for dec, n in sorted(decennies.items())]
    sans_date = base.filter(date_fin_forage=None).count()
    if sans_date:
        par_decennie.append({"label": "Date inconnue", "total": sans_date})

    contexte = {
        "total": total,
        "par_statut": par_statut,
        "par_type": par_type,
        "par_bloc": par_bloc,
        "par_operateur": par_operateur,
        "par_decennie": par_decennie,
        "date_generation": timezone.now().strftime("%d/%m/%Y %H:%M"),
        "utilisateur": str(request.user),
    }
    html_str = render_to_string("puits/rapport_statistiques_pdf.html", contexte, request=request)
    pdf_bytes = WeasyHTML(string=html_str, base_url=request.build_absolute_uri("/")).write_pdf()
    date_export = timezone.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"sigfor_statistiques_{date_export}.pdf"
    reponse = HttpResponse(pdf_bytes, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


@login_required
def rapport_operateur(request):
    """Rapport par opérateur : synthèse puits/forages/durée/coût (#17)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    # Puits actifs par opérateur
    puits_par_op = {
        r["operateur__nom"] or "": r["nb_puits"]
        for r in Puits.objects.filter(est_supprime=False)
        .values("operateur__nom")
        .annotate(nb_puits=Count("id"))
    }

    # Forages par opérateur (sur puits actifs)
    forages_qs = (
        Forage.objects.filter(puits__est_supprime=False)
        .values("operateur__nom")
        .annotate(
            nb_forages=Count("id"),
            duree_totale=Sum("duree_jours"),
            cout_total=Sum("cout_reel_usd"),
        )
    )
    forages_par_op = {
        r["operateur__nom"] or "": {
            "nb_forages": r["nb_forages"],
            "duree_totale": r["duree_totale"],
            "cout_total": r["cout_total"],
        }
        for r in forages_qs
    }

    # Fusion : tous les opérateurs connus (puits ou forages)
    tous_ops = sorted(puits_par_op.keys() | forages_par_op.keys())
    lignes = []
    for op in tous_ops:
        fg = forages_par_op.get(op, {})
        lignes.append({
            "operateur": op or "Non renseigné",
            "nb_puits": puits_par_op.get(op, 0),
            "nb_forages": fg.get("nb_forages", 0),
            "duree_totale": fg.get("duree_totale"),
            "cout_total": fg.get("cout_total"),
        })
    # Tri décroissant par nb_puits
    lignes.sort(key=lambda r: r["nb_puits"], reverse=True)

    totaux = {
        "nb_puits": sum(r["nb_puits"] for r in lignes),
        "nb_forages": sum(r["nb_forages"] for r in lignes),
        "duree_totale": sum((r["duree_totale"] or 0) for r in lignes) or None,
        "cout_total": sum((r["cout_total"] or 0) for r in lignes) or None,
    }

    return render(request, "puits/rapport_operateur.html", {
        "lignes": lignes,
        "totaux": totaux,
        "nb_operateurs": len(lignes),
    })


@login_required
def carte_puits(request):
    """Carte interactive Leaflet.js des puits avec coordonnées GPS (#7)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    statuts_map = dict(StatutPuits.choices)
    couleurs_statut = {
        "SEC": "#6c757d",
        "GAZ": "#0d6efd",
        "HUILE": "#198754",
        "GAZ_HUILE": "#0dcaf0",
        "GAZ_CONDENSAT": "#fd7e14",
        "EN_SERVICE": "#20c997",
        "INCONNU": "#adb5bd",
    }

    puits_qs = (
        Puits.objects
        .filter(est_supprime=False)
        .exclude(latitude_dd__isnull=True)
        .exclude(longitude_dd__isnull=True)
        .select_related("bloc", "operateur")
    )

    points = []
    for p in puits_qs:
        points.append({
            "nom": p.nom,
            "lat": float(p.latitude_dd),
            "lon": float(p.longitude_dd),
            "statut": p.statut or "",
            "statut_label": statuts_map.get(p.statut, p.statut or "—"),
            "couleur": couleurs_statut.get(p.statut, "#adb5bd"),
            "bloc": p.bloc.code if p.bloc else "—",
            "operateur": p.operateur.nom if p.operateur else "—",
            "td_m": float(p.td_m) if p.td_m is not None else None,
            "url": f"/puits/{p.pk}/",
        })

    legende = [
        {"statut": k, "label": v, "couleur": couleurs_statut.get(k, "#adb5bd")}
        for k, v in statuts_map.items()
    ]

    blocs = sorted({p["bloc"] for p in points if p["bloc"] != "—"})
    operateurs = sorted({p["operateur"] for p in points if p["operateur"] != "—"})

    return render(request, "puits/carte.html", {
        "points": points,
        "nb_points": len(points),
        "nb_sans_coords": Puits.objects.filter(est_supprime=False).count() - len(points),
        "legende": legende,
        "blocs": blocs,
        "operateurs": operateurs,
    })


@login_required
def rapport_rig(request):
    """Rapport par rig : utilisation dans le temps (#18).

    Agrège pour chaque rig : nombre de forages, puits distincts, durée totale,
    première et dernière année d'activité. Détail par année disponible en contexte.
    """
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    from django.db.models import Max, Min

    # Agrégation principale par rig
    qs_rigs = (
        Forage.objects.filter(puits__est_supprime=False)
        .values("rig__nom")
        .annotate(
            nb_forages=Count("id"),
            nb_puits=Count("puits_id", distinct=True),
            duree_totale=Sum("duree_jours"),
            premiere_annee=Min("annee"),
            derniere_annee=Max("annee"),
        )
        .order_by("-nb_forages", "rig__nom")
    )

    lignes = []
    for r in qs_rigs:
        nom = r["rig__nom"] or "Non renseigné"
        nb_ans = None
        if r["premiere_annee"] and r["derniere_annee"]:
            nb_ans = r["derniere_annee"] - r["premiere_annee"] + 1
        lignes.append({
            "rig": nom,
            "nb_forages": r["nb_forages"],
            "nb_puits": r["nb_puits"],
            "duree_totale": r["duree_totale"],
            "premiere_annee": r["premiere_annee"],
            "derniere_annee": r["derniere_annee"],
            "nb_annees_actif": nb_ans,
        })

    # Détail par (rig, année) pour l'histogramme textuel
    detail_annee_qs = (
        Forage.objects.filter(puits__est_supprime=False, annee__isnull=False)
        .values("rig__nom", "annee")
        .annotate(nb=Count("id"))
        .order_by("rig__nom", "annee")
    )
    detail_par_rig = defaultdict(list)
    for row in detail_annee_qs:
        detail_par_rig[row["rig__nom"] or "Non renseigné"].append({
            "annee": row["annee"],
            "nb": row["nb"],
        })

    # Totaux
    totaux = {
        "nb_forages": sum(l["nb_forages"] for l in lignes),
        "nb_puits": sum(l["nb_puits"] for l in lignes),
        "duree_totale": sum((l["duree_totale"] or 0) for l in lignes) or None,
    }

    return render(request, "puits/rapport_rig.html", {
        "lignes": lignes,
        "detail_par_rig": dict(detail_par_rig),
        "totaux": totaux,
        "nb_rigs": len(lignes),
    })


@login_required
def timeline_rigs(request):
    """Timeline Gantt des forages par rig (#8) : qui a foré quoi et quand."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    from datetime import date as date_cls

    filtre_rig = request.GET.get("rig", "").strip()

    qs = (
        Forage.objects
        .select_related("puits", "rig")
        .order_by("rig__nom", "date_debut", "annee")
    )
    if filtre_rig:
        qs = qs.filter(rig__nom=filtre_rig)

    couleurs_statut = {
        "SEC": "#6c757d",
        "GAZ": "#0d6efd",
        "HUILE": "#198754",
        "GAZ_HUILE": "#0dcaf0",
        "GAZ_CONDENSAT": "#fd7e14",
        "EN_SERVICE": "#20c997",
        "POSITIF": "#6610f2",
        "ABANDON": "#dc3545",
        "INCONNU": "#adb5bd",
    }

    rigs_noms = set()
    segments_raw = []

    for f in qs:
        debut = f.date_debut
        fin = f.date_fin
        est_estime = False
        if not debut and f.annee:
            debut = date_cls(f.annee, 1, 1)
            fin = date_cls(f.annee, 12, 31)
            est_estime = True
        if not debut:
            continue
        if not fin:
            fin = debut

        rig_nom = f.rig.nom if f.rig else "Rig non renseigné"
        rigs_noms.add(rig_nom)

        duree_j = (fin - debut).days if not est_estime else None

        segments_raw.append({
            "rig": rig_nom,
            "puits": f.puits.nom,
            "debut": debut.isoformat(),
            "fin": fin.isoformat(),
            "duree_j": duree_j,
            "annee": f.annee,
            "est_estime": est_estime,
            "statut_puits": f.puits.statut or "",
            "couleur": couleurs_statut.get(f.puits.statut, "#0d2137"),
            "puits_url": f"/puits/{f.puits.pk}/",
        })

    rigs_liste = sorted(rigs_noms)
    rig_index = {r: i for i, r in enumerate(rigs_liste)}
    for s in segments_raw:
        s["rig_idx"] = rig_index[s["rig"]]

    tous_les_rigs = list(Rig.objects.values_list("nom", flat=True).order_by("nom"))

    nb_sans_dates = Forage.objects.filter(
        date_debut__isnull=True, annee__isnull=True
    ).count()

    return render(request, "puits/timeline.html", {
        "json_rigs": json.dumps(rigs_liste),
        "json_segments": json.dumps(segments_raw),
        "nb_forages": len(segments_raw),
        "nb_rigs": len(rigs_liste),
        "nb_sans_dates": nb_sans_dates,
        "tous_les_rigs": tous_les_rigs,
        "filtre_rig": filtre_rig,
    })


@login_required
def rapport_financier(request):
    """Rapport AFE vs coût réel par forage — réservé Gestionnaire+ (4.3.2.2)."""
    if not request.user.has_perm("puits.change_puits"):
        raise PermissionDenied

    qs = (
        Forage.objects
        .filter(Q(budget_afe_usd__isnull=False) | Q(cout_reel_usd__isnull=False))
        .select_related("puits", "operateur")
        .order_by("puits__nom", "annee", "date_debut")
    )

    lignes = []
    total_afe = Decimal(0)
    total_reel = Decimal(0)
    nb_afe = 0
    nb_reel = 0

    for f in qs:
        afe = f.budget_afe_usd
        reel = f.cout_reel_usd
        if afe is not None and reel is not None:
            ecart = reel - afe
            try:
                pct = float(ecart / afe * 100) if afe != 0 else None
            except (InvalidOperation, ZeroDivisionError):
                pct = None
        else:
            ecart = None
            pct = None
        if afe is not None:
            total_afe += afe
            nb_afe += 1
        if reel is not None:
            total_reel += reel
            nb_reel += 1
        lignes.append({
            "puits": f.puits.nom,
            "annee": f.annee,
            "operateur": f.operateur.nom if f.operateur else "—",
            "afe": afe,
            "reel": reel,
            "ecart": ecart,
            "pct": round(pct, 1) if pct is not None else None,
        })

    total_ecart = total_reel - total_afe if nb_afe and nb_reel else None

    return render(request, "puits/rapport_financier.html", {
        "lignes": lignes,
        "nb_forages": len(lignes),
        "total_afe": total_afe if nb_afe else None,
        "total_reel": total_reel if nb_reel else None,
        "total_ecart": total_ecart,
    })


@login_required
def forage_supprimer(request, puits_pk, pk):
    """Suppression physique d'un forage (POST uniquement, Admin)."""
    if not request.user.has_perm("puits.delete_forage"):
        raise PermissionDenied
    if request.method != "POST":
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=puits_pk)
    forage = get_object_or_404(Forage, pk=pk, puits=puits)
    forage._history_user = request.user
    forage.delete()
    messages.success(request, "Forage supprimé.")
    return redirect("puits:detail", pk=puits.pk)


# ── Favoris (#34) ────────────────────────────────────────────────────────────

@login_required
def basculer_favori(request, pk):
    """Épingle ou retire un puits des favoris de l'utilisateur (POST uniquement)."""
    if request.method != "POST":
        return redirect("puits:detail", pk=pk)
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied
    puits = get_object_or_404(Puits, pk=pk)
    favori, cree = FavoriPuits.objects.get_or_create(utilisateur=request.user, puits=puits)
    if not cree:
        favori.delete()
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect("puits:detail", pk=pk)


@login_required
def favoris(request):
    """Liste des puits épinglés par l'utilisateur courant (correction #34)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied
    qs = (
        FavoriPuits.objects.filter(utilisateur=request.user)
        .select_related("puits", "puits__bloc", "puits__operateur")
        .order_by("-epingle_le")
    )
    paginator = Paginator(qs, PAR_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "puits/favoris.html", {"page_obj": page_obj})


# ── Comparaison côte à côte (#35) ────────────────────────────────────────────

_ATTRIBUTS_COMPARAISON = [
    ("Bloc", lambda p: p.bloc.code if p.bloc else None),
    ("Opérateur", lambda p: p.operateur.nom if p.operateur else None),
    ("Statut", lambda p: p.get_statut_display() if p.statut else None),
    ("Type", lambda p: p.get_type_puits_display() if p.type_puits else None),
    ("Environnement", lambda p: p.get_environnement_display() if p.environnement else None),
    ("TD (ft)", lambda p: str(p.td_ft) if p.td_ft is not None else None),
    ("TD (m)", lambda p: str(p.td_m) if p.td_m is not None else None),
    ("KB/RT (ft)", lambda p: str(p.kb_rt_ft) if p.kb_rt_ft is not None else None),
    ("Profondeur eau (m)", lambda p: str(p.profondeur_eau_m) if p.profondeur_eau_m is not None else None),
    ("Latitude tête (°)", lambda p: str(p.latitude_dd) if p.latitude_dd is not None else None),
    ("Longitude tête (°)", lambda p: str(p.longitude_dd) if p.longitude_dd is not None else None),
    ("Date fin forage", lambda p: str(p.date_fin_forage) if p.date_fin_forage else None),
    ("Formation au TD", lambda p: p.formation_td.nom if p.formation_td else None),
    ("Nb forages", lambda p: str(getattr(p, "_nb_forages", p.forages.count()))),
]


def _construire_lignes_comparaison(puits_liste):
    """Construit les lignes du tableau de comparaison.

    Retourne une liste de dicts :
      { "libelle": str, "valeurs": [v1, v2, ...], "divergent": bool }
    divergent = True si les valeurs ne sont pas toutes identiques.
    """
    lignes = []
    for libelle, extracteur in _ATTRIBUTS_COMPARAISON:
        valeurs = [extracteur(p) for p in puits_liste]
        divergent = len(set(valeurs)) > 1
        lignes.append({"libelle": libelle, "valeurs": valeurs, "divergent": divergent})
    return lignes


@login_required
def comparer(request):
    """Comparaison côte à côte de 2 à 4 puits (correction #35)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    pks_bruts = request.GET.get("puits", "").strip()
    erreur = None
    puits_liste = []
    lignes = []
    pks_valides = []

    if pks_bruts:
        try:
            pks = [int(pk.strip()) for pk in pks_bruts.split(",") if pk.strip()]
        except ValueError:
            erreur = "Identifiants de puits invalides."
            pks = []

        if not erreur and len(pks) > 4:
            erreur = "La comparaison est limitée à 4 puits maximum."
            pks = pks[:4]  # tronquer plutôt que perdre toute la sélection en cours

        if pks:
            puits_qs = list(
                Puits.objects.filter(pk__in=pks)
                .select_related("bloc", "operateur", "formation_td")
                .order_by("nom")
            )
            # Injecter le nb de forages sans passer par une annotation ORM
            # (évite un conflit de nom avec le related_name "forages")
            for p in puits_qs:
                p._nb_forages = p.forages.count()
            puits_liste = puits_qs
            # Toujours exposer la sélection valide, même sous le seuil de 2 —
            # c'est ce qui alimente le state JS lors d'un ajout puits par puits
            # (sinon chaque ajout écrase le précédent au lieu de s'y cumuler).
            pks_valides = [p.pk for p in puits_liste]

            if not erreur:
                if len(pks) < 2:
                    erreur = "Sélectionnez au moins 2 puits pour effectuer une comparaison."
                elif len(puits_liste) < 2:
                    erreur = "Certains puits sélectionnés sont introuvables."
                else:
                    lignes = _construire_lignes_comparaison(puits_liste)

    tous_puits = (
        Puits.objects.filter(est_supprime=False)
        .only("pk", "nom")
        .order_by("nom")
    )

    gabarit = (
        "puits/_comparaison_resultat.html"
        if request.headers.get("HX-Request") == "true"
        else "puits/comparer.html"
    )

    return render(request, gabarit, {
        "puits_liste": puits_liste,
        "lignes": lignes,
        "erreur": erreur,
        "pks_bruts": pks_bruts,
        "pks_valides": pks_valides,
        "tous_puits": tous_puits,
    })
