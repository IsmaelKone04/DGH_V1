# -*- coding: utf-8 -*-
"""Vues CRUD des référentiels SIGFOR (4.1.1.1).

Chaque référentiel (Bloc, Opérateur, Contracteur, Rig, Formation) partage
la même logique via le registre REGISTRE_REFS. La désactivation est logique
(basculement du champ `actif`) — aucune suppression physique.

Permissions (matrice §3.1.1.1) :
  - Lecteur    : view uniquement → liste en lecture seule
  - Gestionnaire : add + change → créer + modifier
  - Admin      : idem + delete (désactiver/réactiver)
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import BlocForm, ContracteurForm, FormationForm, OperateurForm, RigForm
from .models import Bloc, Contracteur, Formation, Operateur, Rig

# ---------------------------------------------------------------------------
# Registre des référentiels
# ---------------------------------------------------------------------------

REGISTRE_REFS = {
    "blocs": {
        "modele": Bloc,
        "formulaire": BlocForm,
        "label": "Bloc",
        "label_pluriel": "Blocs",
        "perm_view": "referentiels.view_bloc",
        "perm_add": "referentiels.add_bloc",
        "perm_change": "referentiels.change_bloc",
        "perm_delete": "referentiels.delete_bloc",
        "champ_affiche": "code",
    },
    "operateurs": {
        "modele": Operateur,
        "formulaire": OperateurForm,
        "label": "Opérateur",
        "label_pluriel": "Opérateurs",
        "perm_view": "referentiels.view_operateur",
        "perm_add": "referentiels.add_operateur",
        "perm_change": "referentiels.change_operateur",
        "perm_delete": "referentiels.delete_operateur",
        "champ_affiche": "nom",
    },
    "contracteurs": {
        "modele": Contracteur,
        "formulaire": ContracteurForm,
        "label": "Contracteur",
        "label_pluriel": "Contracteurs",
        "perm_view": "referentiels.view_contracteur",
        "perm_add": "referentiels.add_contracteur",
        "perm_change": "referentiels.change_contracteur",
        "perm_delete": "referentiels.delete_contracteur",
        "champ_affiche": "nom",
    },
    "rigs": {
        "modele": Rig,
        "formulaire": RigForm,
        "label": "Rig",
        "label_pluriel": "Rigs",
        "perm_view": "referentiels.view_rig",
        "perm_add": "referentiels.add_rig",
        "perm_change": "referentiels.change_rig",
        "perm_delete": "referentiels.delete_rig",
        "champ_affiche": "nom",
    },
    "formations": {
        "modele": Formation,
        "formulaire": FormationForm,
        "label": "Formation",
        "label_pluriel": "Formations",
        "perm_view": "referentiels.view_formation",
        "perm_add": "referentiels.add_formation",
        "perm_change": "referentiels.change_formation",
        "perm_delete": "referentiels.delete_formation",
        "champ_affiche": "nom",
    },
}

PAR_PAGE = 25


def _conf(type_ref):
    """Retourne la configuration du référentiel ou lève 404."""
    conf = REGISTRE_REFS.get(type_ref)
    if conf is None:
        from django.http import Http404

        raise Http404(f"Type de référentiel inconnu : {type_ref}")
    return conf


# ---------------------------------------------------------------------------
# Vues
# ---------------------------------------------------------------------------


@login_required
def liste(request, type_ref):
    """Liste paginée avec filtre texte et colonne actif/inactif."""
    conf = _conf(type_ref)
    if not request.user.has_perm(conf["perm_view"]):
        raise PermissionDenied

    qs = conf["modele"].objects.all()

    recherche = request.GET.get("q", "").strip()
    if recherche:
        champ = conf["champ_affiche"]
        qs = qs.filter(**{f"{champ}__icontains": recherche})

    afficher_inactifs = request.GET.get("inactifs") == "1"
    if not afficher_inactifs:
        qs = qs.filter(actif=True)

    paginator = Paginator(qs, PAR_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    gabarit = (
        "referentiels/_resultats_referentiel.html"
        if request.headers.get("HX-Request") == "true"
        else "referentiels/liste.html"
    )

    return render(
        request,
        gabarit,
        {
            "type_ref": type_ref,
            "conf": conf,
            "page_obj": page_obj,
            "recherche": recherche,
            "afficher_inactifs": afficher_inactifs,
            "peut_ajouter": request.user.has_perm(conf["perm_add"]),
            "peut_modifier": request.user.has_perm(conf["perm_change"]),
            "peut_desactiver": request.user.has_perm(conf["perm_delete"]),
        },
    )


@login_required
def creer(request, type_ref):
    """Formulaire de création d'un référentiel."""
    conf = _conf(type_ref)
    if not request.user.has_perm(conf["perm_add"]):
        raise PermissionDenied

    formulaire = conf["formulaire"](request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        obj = formulaire.save(commit=False)
        obj._history_user = request.user
        obj.save()
        messages.success(request, f"{conf['label']} « {obj} » créé avec succès.")
        if request.headers.get("HX-Request") == "true":
            return HttpResponse(
                headers={"HX-Redirect": reverse("referentiels:liste", args=[type_ref])}
            )
        return redirect("referentiels:liste", type_ref=type_ref)

    gabarit = (
        "referentiels/_form_modal.html"
        if request.headers.get("HX-Request") == "true"
        else "referentiels/form.html"
    )
    return render(
        request,
        gabarit,
        {
            "type_ref": type_ref,
            "conf": conf,
            "formulaire": formulaire,
            "action": "Créer",
        },
    )


@login_required
def modifier(request, type_ref, pk):
    """Formulaire de modification d'un référentiel existant."""
    conf = _conf(type_ref)
    if not request.user.has_perm(conf["perm_change"]):
        raise PermissionDenied

    obj = get_object_or_404(conf["modele"], pk=pk)
    formulaire = conf["formulaire"](request.POST or None, instance=obj)
    if request.method == "POST" and formulaire.is_valid():
        instance = formulaire.save(commit=False)
        instance._history_user = request.user
        instance.save()
        messages.success(request, f"{conf['label']} « {obj} » modifié avec succès.")
        if request.headers.get("HX-Request") == "true":
            return HttpResponse(
                headers={"HX-Redirect": reverse("referentiels:liste", args=[type_ref])}
            )
        return redirect("referentiels:liste", type_ref=type_ref)

    gabarit = (
        "referentiels/_form_modal.html"
        if request.headers.get("HX-Request") == "true"
        else "referentiels/form.html"
    )
    return render(
        request,
        gabarit,
        {
            "type_ref": type_ref,
            "conf": conf,
            "formulaire": formulaire,
            "action": "Modifier",
            "objet": obj,
        },
    )


@login_required
def basculer_actif(request, type_ref, pk):
    """Désactive ou réactive un référentiel (suppression logique, POST uniquement)."""
    conf = _conf(type_ref)
    if not request.user.has_perm(conf["perm_delete"]):
        raise PermissionDenied

    if request.method != "POST":
        raise PermissionDenied

    obj = get_object_or_404(conf["modele"], pk=pk)
    obj.actif = not obj.actif
    obj._history_user = request.user
    obj.save(update_fields=["actif", "modifie_le"])

    etat = "réactivé" if obj.actif else "désactivé"
    messages.success(request, f"{conf['label']} « {obj} » {etat}.")
    return redirect("referentiels:liste", type_ref=type_ref)
