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

from .decorators import permission_requise
from .forms import (
    FormulaireCreerUtilisateur,
    FormulaireModifierUtilisateur,
    FormulaireReinitialiserMDP,
)
from .models import RoleUtilisateur, Utilisateur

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
