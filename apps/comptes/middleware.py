# -*- coding: utf-8 -*-
"""Middleware 2FA — impose la vérification TOTP aux Admin et Gestionnaire.

Logique :
  1. Utilisateur non authentifié → laissé passer (redirect vers login géré ailleurs).
  2. Rôle LECTEUR → 2FA non requise, laissé passer.
  3. Rôle ADMIN ou GESTIONNAIRE, clé de session ``_2fa_verifie`` présente → laissé passer.
  4. URL exclue (connexion, déconnexion, pages 2FA, API, admin Django, static) → laissé passer.
  5. Sinon → redirect vers setup (pas de dispositif) ou vers vérification (dispositif présent).
"""

from django.shortcuts import redirect

# URLs qui ne doivent jamais être bloquées par le middleware 2FA
_PREFIXES_EXCLUS = [
    "/comptes/connexion/",
    "/comptes/deconnexion/",
    "/comptes/2fa/",
    "/admin/",          # admin Django natif
    "/api/",            # API REST (auth par token, pas par session)
    "/static/",
    "/media/",
]


class Middleware2FA:
    """Contrôle d'accès 2FA pour les rôles Admin et Gestionnaire."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._doit_intercepter(request):
            return self._rediriger(request)
        return self.get_response(request)

    # ------------------------------------------------------------------
    # Méthodes internes
    # ------------------------------------------------------------------

    def _doit_intercepter(self, request):
        """Retourne True si la requête doit être bloquée en attente de 2FA."""
        user = request.user
        if not user.is_authenticated:
            return False
        if not user.necessite_2fa():
            return False
        if request.session.get("_2fa_verifie"):
            return False
        path = request.path
        for prefix in _PREFIXES_EXCLUS:
            if path.startswith(prefix):
                return False
        return True

    def _rediriger(self, request):
        """Redirige vers setup (pas de dispositif) ou vers vérification."""
        try:
            dispositif = request.user.dispositif_totp
            if dispositif.est_active:
                return redirect("comptes:verifier_2fa")
            return redirect("comptes:setup_2fa")
        except Exception:
            return redirect("comptes:setup_2fa")
