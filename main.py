"""
Bot de veille d'offres cybersécurité, multi-profils (voir config.PROFILES) :
  - CDI consultant PAM / CyberArk (France, Suisse, Luxembourg)
  - Stage PFE cybersécurité 6 mois (Île-de-France)

Orchestration : pour chaque profil, interroge chaque source, filtre les
offres pertinentes, déduplique via seen_offers.json, et notifie les
nouveautés dans le salon Discord du profil.
"""
import logging
import os
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import notifier
from config import PROFILES
from sources import apec, france_travail, linkedin, wttj
from storage import load_seen, mark_seen, save_seen

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")

SOURCES = [
    ("france_travail", france_travail.fetch_offers),
    ("apec", apec.fetch_offers),
    ("linkedin", linkedin.fetch_offers),
    ("wttj", wttj.fetch_offers),
]


def collect_offers(profile):
    all_offers = []
    for name, fetch_fn in SOURCES:
        try:
            offers = fetch_fn(profile)
            logger.info("[%s] %s: %d offre(s) récupérée(s)", profile["name"], name, len(offers))
            all_offers.extend(offers)
        except Exception:
            logger.exception("[%s] %s: échec de la récupération, source ignorée pour ce run",
                             profile["name"], name)
    return all_offers


def run_profile(profile, seen):
    """Traite un profil. Retourne le nombre d'offres notifiées."""
    if not os.environ.get(profile["webhook_env"]):
        logger.warning("[%s] %s non configuré : profil ignoré pour ce run",
                       profile["name"], profile["webhook_env"])
        return 0

    offers = collect_offers(profile)
    relevant = []
    for o in offers:
        reason = profile["rejection_reason"](o)
        if reason is None:
            relevant.append(o)
        else:
            logger.info("[%s] rejetée (%s) : %s — %s",
                        profile["name"], reason, o.get("title"), o.get("city"))
    logger.info("[%s] %d offre(s) pertinente(s) sur %d récupérée(s)",
                profile["name"], len(relevant), len(offers))

    new_count = 0
    for offer in relevant:
        if offer["id"] in seen:
            continue
        try:
            notifier.send_offer(offer, profile)
        except Exception:
            logger.exception("[%s] Échec de la notification Discord pour %s, retentée au prochain run",
                             profile["name"], offer["id"])
            continue
        mark_seen(seen, offer["id"])
        new_count += 1
    return new_count


def run_test_mode():
    """BOT_TEST_MODE=1 : pour chaque profil, affiche le salon Discord visé
    par le webhook et y envoie un message de test. Aucune offre n'est
    notifiée et seen_offers.json n'est pas modifié."""
    for profile in PROFILES:
        try:
            logger.info("[%s] %s", profile["name"], notifier.describe_webhook(profile))
            notifier.send_test_message(profile)
            logger.info("[%s] message de test envoyé", profile["name"])
        except Exception:
            logger.exception("[%s] échec du test du webhook", profile["name"])


def main():
    if os.environ.get("BOT_TEST_MODE") == "1":
        run_test_mode()
        return

    seen = load_seen()
    total_new = 0
    for profile in PROFILES:
        try:
            logger.info("[%s] salon Discord : %s", profile["name"], notifier.describe_webhook(profile))
        except Exception:
            logger.exception("[%s] impossible d'interroger le webhook", profile["name"])
        total_new += run_profile(profile, seen)

    if total_new:
        save_seen(seen)
        logger.info("seen_offers.json mis à jour : %d nouvelle(s) offre(s) notifiée(s)", total_new)
    else:
        logger.info("Aucune nouvelle offre pertinente cette fois-ci")


if __name__ == "__main__":
    main()
