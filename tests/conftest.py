# -*- coding: utf-8 -*-
"""Fixtures et helpers partagés par toute la suite de tests SIGFOR."""


def connecter(client, utilisateur):
    """Connecte un utilisateur de test et satisfait la 2FA si son rôle
    l'exige, pour ne pas re-tester le middleware 2FA (déjà couvert par
    tests/test_2fa.py) dans chaque test de vue métier."""
    client.force_login(utilisateur)
    if utilisateur.necessite_2fa():
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
