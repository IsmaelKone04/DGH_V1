# -*- coding: utf-8 -*-
"""Petite bibliothèque d'icônes SVG en ligne (style Feather, license MIT),
pour remplacer les emojis bruts par une iconographie cohérente sans
dépendance JS/CDN supplémentaire (refonte UI/UX, pas de framework front)."""

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_ICONES = {
    "soleil": (
        '<circle cx="12" cy="12" r="5"></circle>'
        '<line x1="12" y1="1" x2="12" y2="3"></line>'
        '<line x1="12" y1="21" x2="12" y2="23"></line>'
        '<line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line>'
        '<line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line>'
        '<line x1="1" y1="12" x2="3" y2="12"></line>'
        '<line x1="21" y1="12" x2="23" y2="12"></line>'
        '<line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line>'
        '<line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line>'
    ),
    "lune": '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>',
    "etoile": (
        '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 '
        '12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>'
    ),
    "loupe": (
        '<circle cx="11" cy="11" r="8"></circle>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65"></line>'
    ),
    "aide": (
        '<circle cx="12" cy="12" r="10"></circle>'
        '<path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"></path>'
        '<line x1="12" y1="17" x2="12.01" y2="17"></line>'
    ),
    "base-donnees": (
        '<ellipse cx="12" cy="5" rx="9" ry="3"></ellipse>'
        '<path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"></path>'
        '<path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path>'
    ),
    "eclair": (
        '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>'
    ),
    "carte": (
        '<polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"></polygon>'
        '<line x1="8" y1="2" x2="8" y2="18"></line>'
        '<line x1="16" y1="6" x2="16" y2="22"></line>'
    ),
    "mallette": (
        '<rect x="2" y="7" width="20" height="14" rx="2" ry="2"></rect>'
        '<path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"></path>'
    ),
    "graphique": (
        '<line x1="18" y1="20" x2="18" y2="10"></line>'
        '<line x1="12" y1="20" x2="12" y2="4"></line>'
        '<line x1="6" y1="20" x2="6" y2="14"></line>'
    ),
    "horloge": (
        '<circle cx="12" cy="12" r="10"></circle>'
        '<polyline points="12 6 12 12 16 14"></polyline>'
    ),
    "dollar": (
        '<line x1="12" y1="1" x2="12" y2="23"></line>'
        '<path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"></path>'
    ),
    "tendance": (
        '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"></polyline>'
        '<polyline points="17 6 23 6 23 12"></polyline>'
    ),
    "puits": (
        '<line x1="6" y1="3" x2="6" y2="21"></line>'
        '<path d="M6 3a10 10 0 0 1 10 10v8"></path>'
        '<line x1="10" y1="3" x2="10" y2="10"></line>'
    ),
    "dossier": (
        '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>'
    ),
    "liste": (
        '<line x1="8" y1="6" x2="21" y2="6"></line>'
        '<line x1="8" y1="12" x2="21" y2="12"></line>'
        '<line x1="8" y1="18" x2="21" y2="18"></line>'
        '<line x1="3" y1="6" x2="3.01" y2="6"></line>'
        '<line x1="3" y1="12" x2="3.01" y2="12"></line>'
        '<line x1="3" y1="18" x2="3.01" y2="18"></line>'
    ),
    "televerser": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>'
        '<polyline points="17 8 12 3 7 8"></polyline>'
        '<line x1="12" y1="3" x2="12" y2="15"></line>'
    ),
    "telecharger": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>'
        '<polyline points="7 10 12 15 17 10"></polyline>'
        '<line x1="12" y1="15" x2="12" y2="3"></line>'
    ),
    "fichier-texte": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>'
        '<polyline points="14 2 14 8 20 8"></polyline>'
        '<line x1="16" y1="13" x2="8" y2="13"></line>'
        '<line x1="16" y1="17" x2="8" y2="17"></line>'
    ),
    "document": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>'
        '<polyline points="14 2 14 8 20 8"></polyline>'
    ),
    "plus": (
        '<line x1="12" y1="5" x2="12" y2="19"></line>'
        '<line x1="5" y1="12" x2="19" y2="12"></line>'
    ),
    "filtre": (
        '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"></polygon>'
    ),
    "chevron-bas": (
        '<polyline points="6 9 12 15 18 9"></polyline>'
    ),
    "utilisateur": (
        '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>'
        '<circle cx="12" cy="7" r="4"></circle>'
    ),
    "cadenas": (
        '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"></path>'
    ),
}


@register.simple_tag
def icone(nom, taille=18, css_class=""):
    """Rend une icône SVG en ligne. Utilisation : {% icone "soleil" taille=16 %}"""
    contenu = _ICONES.get(nom, "")
    return mark_safe(
        '<svg xmlns="http://www.w3.org/2000/svg" width="{t}" height="{t}" '
        'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" '
        'class="sg-icone {c}" aria-hidden="true">{svg}</svg>'.format(
            t=taille, c=css_class, svg=contenu
        )
    )
