# -*- coding: utf-8 -*-
"""Vues CRUD des puits SIGFOR (4.1.2.1 / 4.2.1.1).

Permissions (matrice §3.1.1.1) :
  - Lecteur      : view uniquement → liste et détail en lecture seule
  - Gestionnaire : add + change → créer + modifier
  - Admin        : idem + delete → suppression logique + restauration
"""

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Value
from django.db.models.functions import Replace
from django.shortcuts import get_object_or_404, redirect, render

from apps.referentiels.models import Bloc, Operateur

from .forms import ForageForm, HorizonFormSet, PuitsForm
from .models import Environnement, Forage, Puits, StatutPuits, TypePuits

PAR_PAGE = 25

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


@login_required
def liste(request):
    """Liste paginée des puits avec filtres multicritères (4.2.1.1)."""
    if not request.user.has_perm("puits.view_puits"):
        raise PermissionDenied

    qs = Puits.objects.select_related("bloc", "operateur")

    # Recherche par nom : insensible à la casse ET aux espaces (R1)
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
            td_min = ""

    td_max = request.GET.get("td_max", "").strip()
    if td_max:
        try:
            qs = qs.filter(td_ft__lte=Decimal(td_max))
        except (InvalidOperation, ValueError):
            td_max = ""

    annee_min = request.GET.get("annee_min", "").strip()
    if annee_min:
        try:
            qs = qs.filter(date_fin_forage__year__gte=int(annee_min))
        except (ValueError, TypeError):
            annee_min = ""

    annee_max = request.GET.get("annee_max", "").strip()
    if annee_max:
        try:
            qs = qs.filter(date_fin_forage__year__lte=int(annee_max))
        except (ValueError, TypeError):
            annee_max = ""

    afficher_supprimes = request.GET.get("supprimes") == "1"
    if not afficher_supprimes:
        qs = qs.filter(est_supprime=False)

    tri = request.GET.get("tri", "nom")
    qs = qs.order_by(_CHAMPS_TRI.get(tri, "nom"))

    paginator = Paginator(qs, PAR_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "puits/liste.html",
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
            "peut_ajouter": request.user.has_perm("puits.add_puits"),
            "peut_modifier": request.user.has_perm("puits.change_puits"),
            "peut_supprimer": request.user.has_perm("puits.delete_puits"),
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
        return redirect("puits:detail", pk=obj.pk)
    return render(
        request,
        "puits/form.html",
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
        return redirect("puits:detail", pk=obj.pk)
    return render(
        request,
        "puits/form.html",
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
        return redirect("puits:forage_detail", puits_pk=puits.pk, pk=forage.pk)
    return render(
        request,
        "puits/forage_form.html",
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
        return redirect("puits:forage_detail", puits_pk=puits.pk, pk=forage.pk)
    return render(
        request,
        "puits/forage_form.html",
        {
            "puits": puits,
            "forage": forage,
            "formulaire": formulaire,
            "formset_horizons": formset,
            "action": "Modifier",
        },
    )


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
