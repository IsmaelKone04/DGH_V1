/* raccourcis.js — Raccourcis clavier SIGFOR (correction #33)
 *
 * Raccourcis disponibles :
 *   ?          Afficher / masquer l'aide des raccourcis
 *   /          Focaliser la barre de recherche
 *   Escape     Fermer le modal ou quitter le champ de recherche
 *   g h        Aller à l'accueil
 *   g p        Aller à la liste des puits
 *   g f        Aller à la liste des forages
 *   g c        Aller à la carte
 */
(function () {
    'use strict';

    /* Renvoie true si l'élément actif est un champ de saisie */
    function dansChamSaisie() {
        var el = document.activeElement;
        if (!el) return false;
        var tag = el.tagName.toLowerCase();
        return tag === 'input' || tag === 'textarea' || tag === 'select' || el.isContentEditable;
    }

    /* Navigue vers une URL si elle est définie */
    function naviguerVers(url) {
        if (url) window.location.href = url;
    }

    /* Ouvre/ferme le modal d'aide */
    function basculerModalAide() {
        var modalEl = document.getElementById('modal-raccourcis');
        if (!modalEl) return;
        var bsModal = bootstrap.Modal.getOrCreateInstance(modalEl);
        bsModal.toggle();
    }

    /* Focalise la barre de recherche de la navbar */
    function focuserRecherche() {
        var input = document.querySelector('.sg-search-form input[name="q"]');
        if (input) {
            input.focus();
            input.select();
        }
    }

    /* Gestion de la séquence « g puis lettre » */
    var attenteG = false;
    var timerG = null;

    function reinitialiserSequenceG() {
        attenteG = false;
        clearTimeout(timerG);
    }

    document.addEventListener('keydown', function (e) {
        /* Ignorer les combinaisons avec Ctrl / Alt / Meta */
        if (e.ctrlKey || e.altKey || e.metaKey) return;

        var cle = e.key;

        /* Escape — fermer modal ou quitter le focus */
        if (cle === 'Escape') {
            reinitialiserSequenceG();
            var modalEl = document.getElementById('modal-raccourcis');
            if (modalEl && modalEl.classList.contains('show')) {
                bootstrap.Modal.getInstance(modalEl).hide();
                return;
            }
            if (document.activeElement &&
                    document.activeElement.tagName.toLowerCase() === 'input') {
                document.activeElement.blur();
            }
            return;
        }

        /* Ne pas intercepter les autres touches si le focus est dans un champ */
        if (dansChamSaisie()) {
            reinitialiserSequenceG();
            return;
        }

        /* « ? » → aide */
        if (cle === '?') {
            e.preventDefault();
            basculerModalAide();
            return;
        }

        /* « / » → focuser la recherche */
        if (cle === '/') {
            e.preventDefault();
            focuserRecherche();
            return;
        }

        /* Séquence « g + lettre » — navigation */
        if (cle === 'g' && !attenteG) {
            attenteG = true;
            timerG = setTimeout(reinitialiserSequenceG, 1500);
            return;
        }

        if (attenteG) {
            reinitialiserSequenceG();
            var urls = window.SIGFOR_URLS || {};
            switch (cle) {
                case 'h': naviguerVers(urls.accueil);  break;
                case 'p': naviguerVers(urls.puits);    break;
                case 'f': naviguerVers(urls.forages);  break;
                case 'c': naviguerVers(urls.carte);    break;
            }
        }
    });

}());
