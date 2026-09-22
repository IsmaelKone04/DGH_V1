# -*- coding: utf-8 -*-
"""Tag d'état actif pour la navbar (refonte UI/UX — remplace les `{% if
request.resolver_match... %}` dupliqués par lien)."""

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def actif(context, app=None, url_name=None, contient=None, sauf_contient=None):
    """Retourne "active" si la route courante correspond aux critères
    donnés (tous optionnels, combinables) :

    - ``app`` : ``resolver_match.app_name`` exact.
    - ``url_name`` : ``resolver_match.url_name`` exact.
    - ``contient`` : sous-chaîne présente dans ``url_name``.
    - ``sauf_contient`` : sous-chaîne absente de ``url_name``.
    """
    request = context.get("request")
    rm = getattr(request, "resolver_match", None)
    if rm is None:
        return ""
    if app is not None and rm.app_name != app:
        return ""
    if url_name is not None and rm.url_name != url_name:
        return ""
    if contient is not None and contient not in rm.url_name:
        return ""
    if sauf_contient is not None and sauf_contient in rm.url_name:
        return ""
    return "active"


@register.inclusion_tag("partials/fil_ariane.html")
def fil_ariane(*niveaux):
    """Fil d'Ariane partagé (remplace le markup Bootstrap dupliqué par
    page). Usage : alterner label, url, label, url, ..., dernier label
    seul (sans url — c'est l'étape courante, non cliquable) :

        {% url 'puits:liste' as url_puits %}
        {% fil_ariane "Puits" url_puits puits.nom %}
    """
    items = []
    i = 0
    n = len(niveaux)
    while i < n - 1:
        items.append({"label": niveaux[i], "url": niveaux[i + 1]})
        i += 2
    if i < n:
        items.append({"label": niveaux[i], "url": None})
    return {"items": items}
