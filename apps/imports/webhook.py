# -*- coding: utf-8 -*-
"""Webhook post-import : notification HTTP configurable après un import confirmé (correction #30).

Après chaque import confirmé, envoie un POST JSON vers toutes les URLs actives
configurées dans ConfigurationWebhook. Le corps est signé via HMAC-SHA256
(en-tête X-Sigfor-Signature) si un secret est renseigné.

En cas d'échec (réseau, timeout, code HTTP ≥ 400), l'erreur est journalisée
mais jamais propagée : l'import reste confirmé.
"""

import hashlib
import hmac
import json
import logging

import requests
from django.utils import timezone

logger = logging.getLogger(__name__)

TIMEOUT_SECONDES = 10


def _construire_payload(entree):
    """Construit le dictionnaire JSON envoyé dans le webhook."""
    return {
        "evenement": "import_confirme",
        "import_id": entree.pk,
        "nom_fichier": entree.nom_fichier,
        "date_import": entree.date_import.isoformat(),
        "utilisateur": str(entree.utilisateur) if entree.utilisateur else None,
        "nb_puits_lus": entree.nb_puits_lus,
        "nb_puits_nouveaux": entree.nb_puits_nouveaux,
        "nb_puits_mis_a_jour": entree.nb_puits_mis_a_jour,
        "nb_puits_inchanges": entree.nb_puits_inchanges,
        "nb_quarantaine": entree.nb_quarantaine,
        "timestamp": timezone.now().isoformat(),
    }


def _signer_payload(corps_bytes, secret):
    """Calcule la signature HMAC-SHA256 du corps sérialisé."""
    return hmac.new(
        secret.encode("utf-8"),
        corps_bytes,
        hashlib.sha256,
    ).hexdigest()


def declencher_webhook(entree):
    """Envoie le webhook à toutes les ConfigurationWebhook actives.

    Idempotent : peut être appelée plusieurs fois sans risque — chaque appel
    déclenche un POST indépendant vers chaque endpoint actif.
    """
    from .models import ConfigurationWebhook

    configs = list(ConfigurationWebhook.objects.filter(actif=True))
    if not configs:
        return

    payload = _construire_payload(entree)
    corps_bytes = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")

    for config in configs:
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "SIGFOR-Webhook/1.0",
        }
        if config.secret:
            signature = _signer_payload(corps_bytes, config.secret)
            headers["X-Sigfor-Signature"] = f"sha256={signature}"

        try:
            reponse = requests.post(
                config.url,
                data=corps_bytes,
                headers=headers,
                timeout=TIMEOUT_SECONDES,
            )
            logger.info(
                "Webhook import #%s → %s : HTTP %s",
                entree.pk,
                config.url,
                reponse.status_code,
            )
        except Exception as exc:
            logger.error(
                "Webhook import #%s → %s : échec (%s)",
                entree.pk,
                config.url,
                exc,
            )
