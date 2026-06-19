# -*- coding: utf-8 -*-
"""Vues SIGFOR — authentification (3.1.1.2) et gestion des comptes (3.1.2.1)."""

from django.contrib import messages
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy

from django.contrib.auth.decorators import login_required

from .decorators import permission_requise
from .forms import (
    FormulaireCreerUtilisateur,
    FormulaireModifierUtilisateur,
    FormulaireReinitialiserMDP,
)
from .models import DisposifTOTP, EvenementConnexion, JournalConnexion, RoleUtilisateur, Utilisateur

# ---------------------------------------------------------------------------
# Authentification (3.1.1.2)
# ---------------------------------------------------------------------------

_PERM_ADMIN_COMPTES = "comptes.change_utilisateur"


class ConnexionView(LoginView):
    """Écran de connexion — username + mot de passe."""

    template_name = "comptes/connexion.html"
    redirect_authenticated_user = True


class DeconnexionView(LogoutView):
    """Déconnexion (POST uniquement, Django 5+) ; redirige vers la connexion."""

    pass  # next_page = LOGOUT_REDIRECT_URL (configuré dans settings)


class ChangerMotDePasseView(PasswordChangeView):
    """Formulaire de changement de mot de passe (login obligatoire)."""

    template_name = "comptes/changer_mot_de_passe.html"
    success_url = reverse_lazy("comptes:changement_reussi")


class ChangementReussiView(PasswordChangeDoneView):
    """Page de confirmation après changement de mot de passe."""

    template_name = "comptes/changement_reussi.html"


# ---------------------------------------------------------------------------
# Gestion des comptes — réservé au rôle ADMIN (3.1.2.1)
# ---------------------------------------------------------------------------


@permission_requise(_PERM_ADMIN_COMPTES)
def liste_utilisateurs(request):
    """Tableau de bord des comptes : liste tous les utilisateurs, actifs ou non."""
    utilisateurs = Utilisateur.objects.all().order_by("role", "username")
    return render(
        request,
        "comptes/admin/liste_utilisateurs.html",
        {"utilisateurs": utilisateurs},
    )


@permission_requise(_PERM_ADMIN_COMPTES)
def creer_utilisateur(request):
    """Création d'un nouveau compte (Admin uniquement)."""
    if request.method == "POST":
        formulaire = FormulaireCreerUtilisateur(request.POST)
        if formulaire.is_valid():
            nouvel_utilisateur = formulaire.save()
            messages.success(
                request,
                f"Compte « {nouvel_utilisateur.username} » créé avec succès.",
            )
            return redirect("comptes:liste_utilisateurs")
    else:
        formulaire = FormulaireCreerUtilisateur()
    return render(request, "comptes/admin/creer_utilisateur.html", {"formulaire": formulaire})


@permission_requise(_PERM_ADMIN_COMPTES)
def modifier_utilisateur(request, pk):
    """Modification du rôle ou des informations d'un compte (Admin uniquement)."""
    utilisateur_cible = get_object_or_404(Utilisateur, pk=pk)
    if request.method == "POST":
        formulaire = FormulaireModifierUtilisateur(request.POST, instance=utilisateur_cible)
        if formulaire.is_valid():
            formulaire.save()
            messages.success(
                request, f"Compte « {utilisateur_cible.username} » mis à jour."
            )
            return redirect("comptes:liste_utilisateurs")
    else:
        formulaire = FormulaireModifierUtilisateur(instance=utilisateur_cible)
    return render(
        request,
        "comptes/admin/modifier_utilisateur.html",
        {"formulaire": formulaire, "utilisateur_cible": utilisateur_cible},
    )


@permission_requise(_PERM_ADMIN_COMPTES)
def basculer_activation(request, pk):
    """Active ou désactive un compte (jamais de suppression physique — règle 3.1.2.1).

    Règle ≥ 2 admins actifs : le basculement est refusé si la désactivation d'un
    administrateur laisserait moins de 2 administrateurs actifs.
    """
    if request.method != "POST":
        return redirect("comptes:liste_utilisateurs")

    utilisateur_cible = get_object_or_404(Utilisateur, pk=pk)

    if utilisateur_cible.pk == request.user.pk:
        messages.error(request, "Vous ne pouvez pas désactiver votre propre compte.")
        return redirect("comptes:liste_utilisateurs")

    # Règle ≥ 2 admins actifs : bloque la désactivation si nécessaire.
    if utilisateur_cible.is_active and utilisateur_cible.role == RoleUtilisateur.ADMIN:
        admins_restants = (
            Utilisateur.objects.filter(role=RoleUtilisateur.ADMIN, is_active=True)
            .exclude(pk=utilisateur_cible.pk)
            .count()
        )
        if admins_restants < 2:
            messages.error(
                request,
                "Impossible de désactiver ce compte : il doit toujours rester "
                "au moins 2 administrateurs actifs.",
            )
            return redirect("comptes:liste_utilisateurs")

    utilisateur_cible.is_active = not utilisateur_cible.is_active
    utilisateur_cible.save(update_fields=["is_active"])
    action = "activé" if utilisateur_cible.is_active else "désactivé"
    messages.success(request, f"Compte « {utilisateur_cible.username} » {action}.")
    return redirect("comptes:liste_utilisateurs")


# ---------------------------------------------------------------------------
# Authentification à deux facteurs TOTP (correction #24)
# ---------------------------------------------------------------------------


@login_required
def setup_2fa(request):
    """Configuration initiale de la 2FA (ou reconfiguration).

    GET : génère un secret provisoire (stocké en session) et affiche le QR code.
    POST : vérifie le code OTP saisi ; si valide, active le dispositif.
    """
    import base64
    import io

    import pyotp
    import qrcode

    if request.method == "POST":
        code = request.POST.get("code_otp", "").strip()
        secret_provisoire = request.session.get("_2fa_secret_provisoire")
        if not secret_provisoire:
            messages.error(request, "Session expirée. Veuillez recommencer la configuration.")
            return redirect("comptes:setup_2fa")

        totp = pyotp.TOTP(secret_provisoire)
        if totp.verify(code, valid_window=1):
            # Créer ou mettre à jour le dispositif
            dispositif, _ = DisposifTOTP.objects.get_or_create(utilisateur=request.user)
            dispositif.secret = secret_provisoire
            dispositif.save(update_fields=["secret", "est_active", "date_activation"])
            dispositif.activer()
            # Marquer la session comme vérifiée
            request.session["_2fa_verifie"] = True
            request.session.pop("_2fa_secret_provisoire", None)
            messages.success(request, "Authentification à deux facteurs activée avec succès.")
            return redirect(request.GET.get("next", "/"))
        else:
            messages.error(request, "Code invalide. Vérifiez l'heure de votre appareil et réessayez.")

    # GET (ou POST échoué) : générer / récupérer un secret provisoire
    secret_provisoire = request.session.get("_2fa_secret_provisoire") or pyotp.random_base32()
    request.session["_2fa_secret_provisoire"] = secret_provisoire

    # Construire l'URI otpauth et le QR code
    totp = pyotp.TOTP(secret_provisoire)
    uri = totp.provisioning_uri(
        name=request.user.email,
        issuer_name="SIGFOR",
    )
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    return render(request, "comptes/2fa_setup.html", {
        "qr_b64": qr_b64,
        "secret_manuel": secret_provisoire,
    })


@login_required
def verifier_2fa(request):
    """Demande du code OTP après la connexion (dispositif déjà configuré).

    GET : affiche le formulaire de saisie.
    POST : vérifie le code ; si valide, marque la session comme vérifiée.
    """
    # Si l'utilisateur n'a pas de dispositif actif, renvoyer vers le setup
    try:
        dispositif = request.user.dispositif_totp
        if not dispositif.est_active:
            return redirect("comptes:setup_2fa")
    except DisposifTOTP.DoesNotExist:
        return redirect("comptes:setup_2fa")

    if request.method == "POST":
        code = request.POST.get("code_otp", "").strip()
        if dispositif.verifier_code(code):
            request.session["_2fa_verifie"] = True
            return redirect(request.GET.get("next", "/"))
        messages.error(request, "Code invalide. Réessayez.")

    return render(request, "comptes/2fa_verifier.html", {
        "next": request.GET.get("next", "/"),
    })


@login_required
def desactiver_2fa(request):
    """Désactive la 2FA de l'utilisateur connecté (confirmation par code OTP requise).

    Réservé à l'utilisateur lui-même.
    POST uniquement.
    """
    if request.method != "POST":
        return redirect("/")

    try:
        dispositif = request.user.dispositif_totp
    except DisposifTOTP.DoesNotExist:
        messages.info(request, "Aucun dispositif 2FA à désactiver.")
        return redirect("/")

    code = request.POST.get("code_otp", "").strip()
    if dispositif.verifier_code(code):
        dispositif.est_active = False
        dispositif.date_activation = None
        dispositif.save(update_fields=["est_active", "date_activation"])
        request.session.pop("_2fa_verifie", None)
        messages.success(request, "Authentification à deux facteurs désactivée.")
    else:
        messages.error(request, "Code invalide. La 2FA n'a pas été désactivée.")

    return redirect("/")


@permission_requise(_PERM_ADMIN_COMPTES)
def journal_connexions(request):
    """Journal de connexions — Admin uniquement.

    Filtres optionnels (GET) : ``utilisateur_id``, ``action``, ``date_debut``, ``date_fin``.
    """
    from django.utils.dateparse import parse_date

    entrees = JournalConnexion.objects.select_related("utilisateur").order_by("-date_heure")

    # Filtres
    utilisateur_id = request.GET.get("utilisateur_id")
    action = request.GET.get("action")
    date_debut = request.GET.get("date_debut")
    date_fin = request.GET.get("date_fin")

    if utilisateur_id:
        entrees = entrees.filter(utilisateur_id=utilisateur_id)
    if action and action in EvenementConnexion.values:
        entrees = entrees.filter(action=action)
    if date_debut:
        d = parse_date(date_debut)
        if d:
            entrees = entrees.filter(date_heure__date__gte=d)
    if date_fin:
        d = parse_date(date_fin)
        if d:
            entrees = entrees.filter(date_heure__date__lte=d)

    # Pagination (50 lignes par page)
    from django.core.paginator import Paginator
    paginator = Paginator(entrees, 50)
    page_num = request.GET.get("page", 1)
    page = paginator.get_page(page_num)

    utilisateurs = Utilisateur.objects.filter(is_active__in=[True, False]).order_by("username")

    return render(request, "comptes/admin/journal_connexions.html", {
        "page": page,
        "utilisateurs": utilisateurs,
        "actions": EvenementConnexion.choices,
        "filtres": {
            "utilisateur_id": utilisateur_id or "",
            "action": action or "",
            "date_debut": date_debut or "",
            "date_fin": date_fin or "",
        },
    })


@permission_requise(_PERM_ADMIN_COMPTES)
def reinitialiser_mdp(request, pk):
    """Réinitialisation du MDP d'un utilisateur par un Admin (sans l'ancien MDP)."""
    utilisateur_cible = get_object_or_404(Utilisateur, pk=pk)
    if request.method == "POST":
        formulaire = FormulaireReinitialiserMDP(utilisateur_cible, request.POST)
        if formulaire.is_valid():
            formulaire.save()
            messages.success(
                request,
                f"Mot de passe de « {utilisateur_cible.username} » réinitialisé.",
            )
            return redirect("comptes:liste_utilisateurs")
    else:
        formulaire = FormulaireReinitialiserMDP(utilisateur_cible)
    return render(
        request,
        "comptes/admin/reinitialiser_mdp.html",
        {"formulaire": formulaire, "utilisateur_cible": utilisateur_cible},
    )
