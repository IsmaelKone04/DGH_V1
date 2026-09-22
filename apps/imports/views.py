# -*- coding: utf-8 -*-
"""Vues Import Excel récurrent — réservé Admin (5.1.1.1 / 5.1.2.2)."""

import io
import os

import openpyxl
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import FormulaireImport
from .models import HistoriqueImport, StatutImport
from .notifications import notifier_import_termine
from .services import executer_dry_run, executer_import_confirme, rollback_import
from .webhook import declencher_webhook


def _ajuster_largeurs_colonnes(feuille, largeur_max=60):
    """Ajuste la largeur de chaque colonne au contenu le plus long (borné),
    plutôt qu'à la largeur par défaut d'openpyxl — sinon les motifs de
    quarantaine et valeurs sources restent tronqués à l'ouverture.

    Configure aussi la mise en page à l'impression en paysage, ajustée à
    la largeur de la page — sinon Excel rétrécit un tableau large imprimé
    en portrait par défaut, donnant l'impression que les colonnes n'ont
    pas été élargies malgré leur largeur réelle."""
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


def _verifier_admin(request):
    """Lève PermissionDenied si l'utilisateur n'est pas ADMIN."""
    from apps.comptes.models import RoleUtilisateur
    if not request.user.is_authenticated:
        raise PermissionDenied
    if request.user.role != RoleUtilisateur.ADMIN:
        raise PermissionDenied


@login_required
def index(request):
    """Écran d'accueil import : liste des imports passés + formulaire upload."""
    _verifier_admin(request)
    historique = HistoriqueImport.objects.select_related("utilisateur").all()[:50]
    formulaire = FormulaireImport()
    return render(request, "imports/index.html", {
        "formulaire": formulaire,
        "historique": historique,
    })


@login_required
def televerser(request):
    """POST : reçoit le fichier, le valide, lance le dry-run, redirige vers la prévisualisation."""
    _verifier_admin(request)
    if request.method != "POST":
        return redirect("imports:index")

    formulaire = FormulaireImport(request.POST, request.FILES)
    if not formulaire.is_valid():
        historique = HistoriqueImport.objects.select_related("utilisateur").all()[:50]
        return render(request, "imports/index.html", {
            "formulaire": formulaire,
            "historique": historique,
        })

    fichier = formulaire.cleaned_data["fichier"]
    nom_fichier = fichier.name
    feuilles = formulaire.cleaned_data.get("feuilles") or None

    # Sauvegarder dans un dossier temporaire dédié sous MEDIA_ROOT
    dossier_tmp = os.path.join(settings.MEDIA_ROOT, "imports_tmp")
    os.makedirs(dossier_tmp, exist_ok=True)
    chemin_tmp = os.path.join(dossier_tmp, nom_fichier)
    with open(chemin_tmp, "wb") as dest:
        for chunk in fichier.chunks():
            dest.write(chunk)

    # Créer l'entrée historique
    entree = HistoriqueImport.objects.create(
        utilisateur=request.user,
        nom_fichier=nom_fichier,
        statut=StatutImport.EN_ATTENTE,
    )

    # Stocker la sélection de feuilles en session (réutilisée lors de la confirmation)
    request.session[f"import_{entree.pk}_feuilles"] = feuilles

    # Dry-run
    try:
        rapport = executer_dry_run(chemin_tmp, feuilles=feuilles)
        entree.statut = StatutImport.DRY_RUN
        entree.nb_puits_lus = rapport.get("nb_lus", 0)
        entree.nb_puits_nouveaux = rapport.get("nb_nouveaux", 0)
        entree.nb_puits_mis_a_jour = rapport.get("nb_mis_a_jour", 0)
        entree.nb_puits_inchanges = rapport.get("nb_inchanges", 0)
        entree.nb_quarantaine = rapport.get("nb_quarantaine", 0)
        entree.rapport_json = rapport
        entree.save()
    except Exception as exc:
        entree.statut = StatutImport.ERREUR
        entree.message_erreur = str(exc)
        entree.save()
        return render(request, "imports/erreur.html", {"entree": entree, "erreur": str(exc)})

    # Stocker le chemin en session pour la confirmation
    request.session[f"import_{entree.pk}_chemin"] = chemin_tmp
    return redirect("imports:previsualiser", pk=entree.pk)


@login_required
def previsualiser(request, pk):
    """Affiche le rapport dry-run et propose de confirmer ou d'annuler."""
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)
    if entree.statut not in (StatutImport.DRY_RUN,):
        return redirect("imports:index")
    return render(request, "imports/previsualisation.html", {"entree": entree})


@login_required
def confirmer(request, pk):
    """POST : applique l'import de façon transactionnelle."""
    _verifier_admin(request)
    if request.method != "POST":
        return redirect("imports:previsualiser", pk=pk)

    entree = get_object_or_404(HistoriqueImport, pk=pk)
    if entree.statut != StatutImport.DRY_RUN:
        return redirect("imports:index")

    chemin_tmp = request.session.get(f"import_{entree.pk}_chemin")
    if not chemin_tmp or not os.path.exists(chemin_tmp):
        entree.statut = StatutImport.ERREUR
        entree.message_erreur = "Fichier temporaire introuvable — veuillez re-téléverser le fichier."
        entree.save()
        return render(request, "imports/erreur.html", {"entree": entree, "erreur": entree.message_erreur})

    feuilles = request.session.get(f"import_{entree.pk}_feuilles")
    try:
        rapport = executer_import_confirme(
            chemin_tmp, utilisateur=request.user, historique_id=entree.pk, feuilles=feuilles
        )
        entree.statut = StatutImport.CONFIRME
        entree.nb_puits_lus = rapport.get("nb_lus", 0)
        entree.nb_puits_nouveaux = rapport.get("nb_nouveaux", 0)
        entree.nb_puits_mis_a_jour = rapport.get("nb_mis_a_jour", 0)
        entree.nb_puits_inchanges = rapport.get("nb_inchanges", 0)
        entree.nb_quarantaine = rapport.get("nb_quarantaine", 0)
        entree.rapport_json = rapport
        entree.save()
        # Nettoyer la session
        request.session.pop(f"import_{entree.pk}_chemin", None)
        request.session.pop(f"import_{entree.pk}_feuilles", None)
        # Notification email aux administrateurs (#22) — non bloquante
        notifier_import_termine(entree, request=request)
        # Webhook post-import (#30) — non bloquant
        declencher_webhook(entree)
    except Exception as exc:
        entree.statut = StatutImport.ERREUR
        entree.message_erreur = str(exc)
        entree.save()
        return render(request, "imports/erreur.html", {"entree": entree, "erreur": str(exc)})

    return redirect("imports:resultat", pk=entree.pk)


@login_required
def resultat(request, pk):
    """Affiche le résultat final de l'import."""
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)
    return render(request, "imports/resultat.html", {"entree": entree})


@login_required
def telecharger_rapport(request, pk):
    """Télécharge le rapport d'import complet au format Excel."""
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)
    if not entree.rapport_json:
        raise Http404

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Résumé"
    ws.append(["Fichier", entree.nom_fichier])
    ws.append(["Date", str(entree.date_import)])
    ws.append(["Utilisateur", str(entree.utilisateur or "—")])
    ws.append(["Statut", entree.get_statut_display()])
    ws.append([])
    ws.append(["Puits lus", entree.nb_puits_lus])
    ws.append(["Nouveaux", entree.nb_puits_nouveaux])
    ws.append(["Mis à jour", entree.nb_puits_mis_a_jour])
    ws.append(["Inchangés", entree.nb_puits_inchanges])
    ws.append(["Quarantaine", entree.nb_quarantaine])

    mises_a_jour = entree.rapport_json.get("mises_a_jour_details", [])
    if mises_a_jour:
        ws_maj = wb.create_sheet("Modifications")
        ws_maj.append(["Puits", "Champ", "Avant", "Après"])
        for diff in mises_a_jour:
            for champ in diff.get("champs", []):
                ws_maj.append([diff["nom"], champ["champ"], champ["avant"], champ["apres"]])
        _ajuster_largeurs_colonnes(ws_maj)

    _ajuster_largeurs_colonnes(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    nom = f"rapport_import_{entree.pk}.xlsx"
    response = HttpResponse(
        buf.read(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{nom}"'
    return response


@login_required
def telecharger_quarantaine(request, pk):
    """Télécharge la quarantaine de l'import au format Excel."""
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Quarantaine"
    ws.append(["Feuille", "Ligne", "Règle", "Motif", "Valeur source"])
    details = (entree.rapport_json or {}).get("quarantaine_details", [])
    for q in details:
        ws.append([
            q.get("feuille", ""),
            q.get("ligne", ""),
            q.get("regle", ""),
            q.get("motif", ""),
            q.get("valeur", ""),
        ])

    _ajuster_largeurs_colonnes(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    nom = f"quarantaine_import_{entree.pk}.xlsx"
    response = HttpResponse(
        buf.read(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{nom}"'
    return response


@login_required
def confirmer_rollback(request, pk):
    """GET : page de confirmation du rollback. POST : exécute le rollback transactionnel."""
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)
    if entree.statut != StatutImport.CONFIRME:
        return redirect("imports:resultat", pk=pk)

    if request.method != "POST":
        return render(request, "imports/confirmer_rollback.html", {"entree": entree})

    try:
        from django.utils import timezone
        compteurs = rollback_import(entree)
        entree.statut = StatutImport.ANNULE
        entree.date_annulation = timezone.now()
        entree.utilisateur_annulation = request.user
        entree.nb_puits_annules = compteurs["nb_puits_supprimes"] + compteurs["nb_puits_restaures"]
        entree.nb_forages_annules = compteurs["nb_forages"]
        entree.save()
    except Exception as exc:
        return render(
            request,
            "imports/erreur.html",
            {"entree": entree, "erreur": f"Rollback échoué : {exc}"},
        )

    return redirect("imports:resultat", pk=pk)


@login_required
def annuler(request, pk):
    """Annule un import en attente (dry-run non confirmé)."""
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)
    if entree.statut == StatutImport.DRY_RUN:
        chemin_tmp = request.session.pop(f"import_{entree.pk}_chemin", None)
        if chemin_tmp and os.path.exists(chemin_tmp):
            os.remove(chemin_tmp)
        entree.delete()
    return redirect("imports:index")


@login_required
def quarantaine_import(request, pk):
    """Page de consultation dédiée à la quarantaine d'un import (#19).

    Accessible aux Admin uniquement. Propose des filtres par feuille, règle
    et recherche textuelle sur le motif et la valeur source.
    """
    _verifier_admin(request)
    entree = get_object_or_404(HistoriqueImport, pk=pk)

    toutes = (entree.rapport_json or {}).get("quarantaine_details", [])

    # Valeurs distinctes pour les listes déroulantes de filtres
    feuilles_dispo = sorted({e["feuille"] for e in toutes if e.get("feuille")})
    regles_dispo = sorted({e["regle"] for e in toutes if e.get("regle")})

    # Filtres GET
    filtre_feuille = request.GET.get("feuille", "").strip()
    filtre_regle = request.GET.get("regle", "").strip()
    filtre_q = request.GET.get("q", "").strip().lower()

    lignes = toutes
    if filtre_feuille:
        lignes = [e for e in lignes if e.get("feuille") == filtre_feuille]
    if filtre_regle:
        lignes = [e for e in lignes if e.get("regle") == filtre_regle]
    if filtre_q:
        lignes = [
            e for e in lignes
            if filtre_q in (e.get("motif") or "").lower()
            or filtre_q in (e.get("valeur") or "").lower()
        ]

    # Statistiques par règle et par feuille (sur toutes les entrées, pas filtrées)
    stats_regle: dict = {}
    stats_feuille: dict = {}
    for e in toutes:
        r = e.get("regle") or "—"
        f = e.get("feuille") or "—"
        stats_regle[r] = stats_regle.get(r, 0) + 1
        stats_feuille[f] = stats_feuille.get(f, 0) + 1

    return render(request, "imports/quarantaine.html", {
        "entree": entree,
        "lignes": lignes,
        "nb_total": len(toutes),
        "nb_affiches": len(lignes),
        "feuilles_dispo": feuilles_dispo,
        "regles_dispo": regles_dispo,
        "filtre_feuille": filtre_feuille,
        "filtre_regle": filtre_regle,
        "filtre_q": filtre_q,
        "stats_regle": stats_regle,
        "stats_feuille": stats_feuille,
    })
