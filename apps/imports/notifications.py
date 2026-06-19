# -*- coding: utf-8 -*-
"""Notifications email pour les imports Excel (correction #22).

L'envoi est synchrone et encapsulé dans un try/except :
un échec d'envoi n'annule jamais un import déjà confirmé.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger(__name__)


def notifier_import_termine(entree, request=None):
    """Envoie un email de notification à tous les administrateurs actifs.

    Args:
        entree: instance de HistoriqueImport (statut CONFIRME).
        request: HttpRequest optionnel, utilisé pour construire l'URL absolue.
    """
    from apps.comptes.models import RoleUtilisateur, Utilisateur

    destinataires = list(
        Utilisateur.objects.filter(
            role=RoleUtilisateur.ADMIN,
            is_active=True,
        ).values_list("email", flat=True)
    )
    destinataires = [e for e in destinataires if e]

    if not destinataires:
        logger.info("Notification import #%s : aucun administrateur actif avec email.", entree.pk)
        return

    rapport = entree.rapport_json or {}
    feuilles = rapport.get("feuilles_importees")
    feuilles_str = ", ".join(feuilles) if feuilles else "Toutes"

    # URL du rapport (absolue si request fourni, relative sinon)
    url_rapport = f"/imports/{entree.pk}/resultat/"
    if request is not None:
        url_rapport = request.build_absolute_uri(url_rapport)

    contexte = {
        "nom_fichier": entree.nom_fichier,
        "date_import": timezone.localtime(entree.date_import).strftime("%d/%m/%Y à %H:%M"),
        "utilisateur": str(entree.utilisateur) if entree.utilisateur else "Système",
        "nb_lus": entree.nb_puits_lus,
        "nb_nouveaux": entree.nb_puits_nouveaux,
        "nb_mis_a_jour": entree.nb_puits_mis_a_jour,
        "nb_inchanges": entree.nb_puits_inchanges,
        "nb_quarantaine": entree.nb_quarantaine,
        "feuilles_importees": feuilles_str if feuilles else None,
        "url_rapport": url_rapport,
    }

    corps = render_to_string("imports/emails/import_termine.txt", contexte)
    sujet = f"Import terminé — {entree.nom_fichier} ({entree.nb_puits_nouveaux} nouveaux, {entree.nb_puits_mis_a_jour} mis à jour)"

    try:
        send_mail(
            subject=sujet,
            message=corps,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=destinataires,
            fail_silently=False,
        )
        logger.info(
            "Notification import #%s envoyée à %d destinataire(s).",
            entree.pk,
            len(destinataires),
        )
    except Exception as exc:
        logger.error(
            "Échec envoi notification import #%s : %s",
            entree.pk,
            exc,
        )
