# -*- coding: utf-8 -*-
"""Vues du journal d'audit — consultation, export CSV et export PDF (sous-tâche 3.2.1.2 + correction #26).

Accès réservé au rôle ADMIN (PermissionDenied → 403 pour les autres rôles).
Filtres : utilisateur, table (modèle), période, type d'action.
Export CSV  : paramètre GET format=csv.
Export PDF  : paramètre GET format=pdf (via xhtml2pdf).
"""

import csv
from datetime import date
from io import BytesIO
from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils import timezone

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import HistoricalForage, HistoricalForageHorizon, HistoricalPuits
from apps.referentiels.models import (
    HistoricalBloc,
    HistoricalContracteur,
    HistoricalFormation,
    HistoricalOperateur,
    HistoricalRig,
)

# Liste ordonnée des modèles historiques : (clé_filtre, libellé, classe)
MODELES_HISTORIQUES = [
    ("HistoricalPuits", "Puits", HistoricalPuits),
    ("HistoricalForage", "Forage", HistoricalForage),
    ("HistoricalForageHorizon", "Horizon de forage", HistoricalForageHorizon),
    ("HistoricalBloc", "Bloc", HistoricalBloc),
    ("HistoricalOperateur", "Opérateur", HistoricalOperateur),
    ("HistoricalContracteur", "Contracteur", HistoricalContracteur),
    ("HistoricalRig", "Rig", HistoricalRig),
    ("HistoricalFormation", "Formation", HistoricalFormation),
]

TYPES_ACTION = {
    "+": "Création",
    "~": "Modification",
    "-": "Suppression",
}

PAR_PAGE = 50


def _parse_date(valeur: str):
    """Convertit une chaîne 'YYYY-MM-DD' en objet date. Retourne None si invalide."""
    try:
        return date.fromisoformat(valeur)
    except (ValueError, TypeError):
        return None


def _construire_entrees(
    filtre_table="",
    filtre_user_id="",
    filtre_action="",
    date_debut=None,
    date_fin=None,
):
    """Agrège les entrées historiques de tous les modèles en une liste triée."""
    entrees = []
    for cle, label, modele in MODELES_HISTORIQUES:
        if filtre_table and filtre_table != cle:
            continue
        qs = modele.objects.select_related("history_user")
        if filtre_user_id:
            try:
                qs = qs.filter(history_user_id=int(filtre_user_id))
            except (ValueError, TypeError):
                pass
        if filtre_action:
            qs = qs.filter(history_type=filtre_action)
        if date_debut:
            qs = qs.filter(history_date__date__gte=date_debut)
        if date_fin:
            qs = qs.filter(history_date__date__lte=date_fin)
        for enreg in qs:
            entrees.append(
                {
                    "table": label,
                    "table_cle": cle,
                    "action": TYPES_ACTION.get(enreg.history_type, enreg.history_type),
                    "action_code": enreg.history_type,
                    "date": enreg.history_date,
                    "utilisateur": enreg.history_user,
                    "objet_id": enreg.id,
                }
            )
    entrees.sort(key=lambda e: e["date"], reverse=True)
    return entrees


def _export_pdf(entrees, filtres_actifs: str) -> HttpResponse:
    """Génère la réponse HTTP PDF du journal d'audit via xhtml2pdf."""
    from xhtml2pdf import pisa

    horodatage = timezone.now().strftime("%d/%m/%Y %H:%M:%S")
    nom_fichier = "audit_" + timezone.now().strftime("%Y%m%d_%H%M%S") + ".pdf"

    html = render_to_string(
        "audit/journal_pdf.html",
        {
            "entrees": entrees,
            "horodatage": horodatage,
            "total": len(entrees),
            "filtres_actifs": filtres_actifs,
        },
    )

    buf = BytesIO()
    resultat = pisa.CreatePDF(html, dest=buf, encoding="utf-8")
    if resultat.err:
        return HttpResponse("Erreur lors de la génération du PDF.", status=500)

    reponse = HttpResponse(buf.getvalue(), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


def _export_csv(entrees) -> HttpResponse:
    """Génère la réponse HTTP CSV du journal (BOM UTF-8 pour compatibilité Excel)."""
    horodatage = timezone.now().strftime("%Y%m%d_%H%M%S")
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="audit_{horodatage}.csv"'
    reponse.write("﻿")  # BOM UTF-8

    writer = csv.writer(reponse, delimiter=";")
    writer.writerow(["Date/Heure", "Table", "Action", "ID objet", "Utilisateur"])
    for e in entrees:
        writer.writerow(
            [
                e["date"].strftime("%d/%m/%Y %H:%M:%S") if e["date"] else "",
                e["table"],
                e["action"],
                e["objet_id"],
                str(e["utilisateur"]) if e["utilisateur"] else "(système)",
            ]
        )
    return reponse


@login_required
def journal(request):
    """Journal d'audit unifié — filtres, pagination, export CSV."""
    if request.user.role != RoleUtilisateur.ADMIN:
        raise PermissionDenied

    filtre_table = request.GET.get("table", "")
    filtre_user_id = request.GET.get("utilisateur", "")
    filtre_action = request.GET.get("action", "")
    date_debut = _parse_date(request.GET.get("date_debut", ""))
    date_fin = _parse_date(request.GET.get("date_fin", ""))
    format_export = request.GET.get("format", "")

    entrees = _construire_entrees(
        filtre_table=filtre_table,
        filtre_user_id=filtre_user_id,
        filtre_action=filtre_action,
        date_debut=date_debut,
        date_fin=date_fin,
    )

    if format_export == "csv":
        return _export_csv(entrees)

    if format_export == "pdf":
        # Construire une description textuelle des filtres actifs pour le rapport PDF
        fragments = []
        if filtre_table:
            label_table = next((lb for cl, lb, _ in MODELES_HISTORIQUES if cl == filtre_table), filtre_table)
            fragments.append(f"Table : {label_table}")
        if filtre_user_id:
            from apps.comptes.models import Utilisateur as _U
            try:
                u = _U.objects.get(pk=filtre_user_id)
                fragments.append(f"Utilisateur : {u.username}")
            except _U.DoesNotExist:
                pass
        if filtre_action:
            fragments.append(f"Action : {TYPES_ACTION.get(filtre_action, filtre_action)}")
        if date_debut:
            fragments.append(f"Du : {date_debut.strftime('%d/%m/%Y')}")
        if date_fin:
            fragments.append(f"Au : {date_fin.strftime('%d/%m/%Y')}")
        filtres_actifs = " · ".join(fragments) if fragments else ""
        return _export_pdf(entrees, filtres_actifs)

    paginator = Paginator(entrees, PAR_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    # Querystring des filtres actifs (sans page ni format) — utilisé par les liens CSV et pagination
    params_filtres = {k: v for k, v in request.GET.items() if k not in ("page", "format")}
    filtres_querystring = urlencode(params_filtres)

    contexte = {
        "page_obj": page_obj,
        "utilisateurs": Utilisateur.objects.order_by("username"),
        "tables": [(cle, label) for cle, label, _ in MODELES_HISTORIQUES],
        "types_action": list(TYPES_ACTION.items()),
        "filtre_table": filtre_table,
        "filtre_user_id": filtre_user_id,
        "filtre_action": filtre_action,
        "date_debut": date_debut.isoformat() if date_debut else "",
        "date_fin": date_fin.isoformat() if date_fin else "",
        "total": len(entrees),
        "filtres_querystring": filtres_querystring,
    }
    return render(request, "audit/journal.html", contexte)
