"""Notification Discord via webhook."""
import logging
import os
import time

import requests

logger = logging.getLogger(__name__)

# Discord limite à ~5 messages / 2 s par webhook : on espace les envois et
# on respecte le délai "retry_after" renvoyé en cas de 429.
SEND_DELAY_SECONDS = 0.6
MAX_RETRIES = 5


def _post_with_retry(webhook_url, payload):
    for _ in range(MAX_RETRIES):
        resp = requests.post(webhook_url, json=payload, timeout=15)
        if resp.status_code == 429:
            try:
                wait = float(resp.json().get("retry_after", 2))
            except ValueError:
                wait = 2.0
            logger.info("Discord: limite de débit, nouvel essai dans %.1fs", wait)
            time.sleep(wait + 0.5)
            continue
        resp.raise_for_status()
        time.sleep(SEND_DELAY_SECONDS)
        return
    resp.raise_for_status()

SOURCE_COLORS = {
    "france_travail": 0x0056B3,
    "apec": 0xE4032E,
    "linkedin": 0x0A66C2,
    "wttj": 0xFFCF00,
}

SOURCE_LABELS = {
    "france_travail": "France Travail",
    "apec": "APEC",
    "linkedin": "LinkedIn",
    "wttj": "Welcome to the Jungle",
}


def send_offer(offer, profile):
    """Envoie l'offre dans le salon Discord du profil (un webhook par salon)."""
    webhook_env = profile["webhook_env"]
    webhook_url = os.environ.get(webhook_env)
    if not webhook_url:
        # Lève une exception plutôt que d'ignorer silencieusement : main.py
        # ne doit marquer une offre comme "vue" que si elle a vraiment été
        # notifiée, sinon une offre pertinente serait perdue définitivement
        # si le webhook n'est pas encore configuré au moment du run.
        raise RuntimeError(f"{webhook_env} non configuré")

    source = offer.get("source", "")
    embed = {
        "title": (offer.get("title") or f"Offre — {profile['label']}")[:256],
        "url": offer.get("url") or None,
        "color": SOURCE_COLORS.get(source, 0x2ECC71),
        "fields": [
            {"name": "Entreprise", "value": offer.get("company") or "Non précisée", "inline": True},
            {"name": "Ville", "value": offer.get("city") or "Non précisée", "inline": True},
            {"name": "Source", "value": SOURCE_LABELS.get(source, source), "inline": True},
        ],
    }
    if offer.get("published_date"):
        embed["fields"].append({
            "name": "Publiée le",
            "value": str(offer["published_date"]),
            "inline": True,
        })

    _post_with_retry(webhook_url, {"embeds": [embed]})


def describe_webhook(profile):
    """Interroge Discord pour savoir où publie le webhook du profil (nom du
    webhook, id du salon et du serveur). Le token n'est jamais loggé."""
    webhook_url = os.environ.get(profile["webhook_env"])
    if not webhook_url:
        return f"{profile['webhook_env']} non configuré"
    resp = requests.get(webhook_url, timeout=15)
    if resp.status_code != 200:
        return f"webhook invalide ou supprimé (HTTP {resp.status_code})"
    data = resp.json()
    return (f"webhook {data.get('name')!r} -> salon id {data.get('channel_id')} "
            f"(serveur id {data.get('guild_id')}) — lien : "
            f"https://discord.com/channels/{data.get('guild_id')}/{data.get('channel_id')}")


def send_test_message(profile):
    """Message de test, pour vérifier qu'un salon reçoit bien les alertes."""
    webhook_url = os.environ.get(profile["webhook_env"])
    if not webhook_url:
        raise RuntimeError(f"{profile['webhook_env']} non configuré")
    _post_with_retry(
        webhook_url,
        {"content": f"✅ Test du bot de veille : ce salon reçoit les alertes **{profile['label']}**."},
    )
