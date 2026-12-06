"""Les huit variables du modèle. Ce fichier sert à l'entraînement ET à l'API."""

import ipaddress
import re
from urllib.parse import urlsplit

FEATURES = [
    "longueur_url", "longueur_domaine", "nb_points", "nb_tirets",
    "nb_chiffres", "presence_arobase", "https", "longueur_chemin",
]
DESCRIPTIONS = {
    "longueur_url": "Nombre de caractères de l'URL complète",
    "longueur_domaine": "Nombre de caractères du nom d'hôte",
    "nb_points": "Nombre de points dans l'URL complète",
    "nb_tirets": "Nombre de tirets dans l'URL complète",
    "nb_chiffres": "Nombre de chiffres ASCII dans l'URL complète",
    "presence_arobase": "Présence de @ : 1 si présent, 0 sinon",
    "https": "Protocole HTTPS : 1 si présent, 0 sinon",
    "longueur_chemin": "Nombre de caractères du chemin, hors paramètres",
}


def valider_url(valeur):
    """Vérifie une adresse HTTP(S), sans aucune connexion au site."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError("Saisis une URL complète, par exemple https://example.com.")
    url = valeur.strip()
    if len(url) > 4096:
        raise ValueError("L'URL doit contenir au maximum 4 096 caractères.")
    if any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        raise ValueError("L'URL contient un espace ou un caractère non autorisé.")
    try:
        parties = urlsplit(url)
        hote = parties.hostname
        port = parties.port  # Déclenche une erreur si le port est invalide.
        if parties.scheme.lower() not in ("http", "https") or not hote:
            raise ValueError()
        try:
            ipaddress.ip_address(hote)
        except ValueError:
            ascii_hote = hote.encode("idna").decode("ascii").rstrip(".")
            etiquettes = ascii_hote.split(".")
            if len(ascii_hote) > 253 or len(etiquettes) < 2:
                raise ValueError()
            if not all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", x)
                       for x in etiquettes):
                raise ValueError()
    except (ValueError, UnicodeError):
        raise ValueError("Indique une URL HTTP ou HTTPS avec un domaine valide.") from None
    return url


def extraire_variables(valeur):
    """Transforme une URL en huit nombres, dans un ordre constant."""
    url = valider_url(valeur)
    parties = urlsplit(url)
    return {
        "longueur_url": len(url),
        "longueur_domaine": len(parties.hostname),
        "nb_points": url.count("."),
        "nb_tirets": url.count("-"),
        "nb_chiffres": sum(c in "0123456789" for c in url),
        "presence_arobase": int("@" in url),
        "https": int(parties.scheme.lower() == "https"),
        "longueur_chemin": len(parties.path),
    }
