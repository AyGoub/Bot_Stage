"""
Configuration éditable du bot de veille.

Le bot gère plusieurs "profils" de veille, chacun envoyé dans son propre
salon Discord (un webhook par salon) :

  - "cdi_pam"   : CDI consultant PAM / CyberArk — France, Suisse, Luxembourg
  - "stage_pfe" : stage PFE cybersécurité de 6 mois — Île-de-France

Modifiez ce fichier pour ajuster le ciblage (mots-clés, zone, exclusions)
sans toucher au reste du code.
"""
import re

# ===========================================================================
# Profil 1 — CDI consultant PAM / CyberArk (France, Suisse, Luxembourg)
# ===========================================================================
PAM_SEARCH_TERMS = [
    "CyberArk",
    "consultant CyberArk",
    "consultant PAM",
    "ingénieur PAM",
    "PAM cybersécurité",
    "Privileged Access Management",
    "gestion des accès à privilèges",
    "comptes à privilèges",
    "Wallix",
    "Delinea",
    "BeyondTrust",
]

PAM_INCLUDE_KEYWORDS = [
    "cyberark",
    "pam",
    "privileged access",
    "privileged access management",
    "privileged identity",
    "privileged account",
    "accès à privilèges",
    "acces a privileges",
    "accès privilégiés",
    "acces privilegies",
    "comptes à privilèges",
    "comptes privilégiés",
    "comptes a privileges",
    "comptes privilegies",
    "wallix",
    "delinea",
    "thycotic",
    "beyondtrust",
    "bastion d'administration",
]

# Exclus s'ils apparaissent dans le TITRE (pas dans la description, où
# "stage", "CDD"... peuvent apparaître dans un vrai CDI).
PAM_EXCLUDE_TITLE_KEYWORDS = [
    "stage",
    "stagiaire",
    "intern",
    "internship",
    "pfe",
    "alternance",
    "alternant",
    "apprentissage",
    "apprenti",
    "apprenticeship",
    "contrat de professionnalisation",
    "cdd",
    "freelance",
    "free-lance",
    "indépendant",
    "portage",
    "intérim",
    "interim",
    "temporary",
    "fixed-term",
    "fixed term",
    "contractor",
    "volontariat international",
]

# Exclus s'ils apparaissent n'importe où (titre + description).
PAM_EXCLUDE_ANYWHERE_KEYWORDS = [
    "contrat de professionnalisation",
    "volontariat international",
    "offre de stage",
    "stage de fin d'études",
    "en alternance",
]

# ===========================================================================
# Profil 2 — Stage PFE cybersécurité 6 mois (Île-de-France)
# ===========================================================================
STAGE_SEARCH_TERMS = [
    "stage cybersécurité",
    "stage cybersecurity",
    "stage sécurité informatique",
    "stage pentest",
    "stage SOC",
    "stage GRC",
    "stage red team",
    "stage sécurité offensive",
    "stage IAM",
    "cybersecurity intern",
    "cybersécurité",
    "pentest",
]

STAGE_INCLUDE_KEYWORDS = [
    "cybersécurité",
    "cybersecurite",
    "cybersecurity",
    "cyber sécurité",
    "cyber",
    "sécurité informatique",
    "sécurité des systèmes d'information",
    "sécurité si",
    "ssi",
    "sécurité réseau",
    "sécurité des données",
    "pentest",
    "pentester",
    "pénétration",
    "penetration",
    "red team",
    "redteam",
    "purple team",
    "blue team",
    "offensive",
    "ethical hacking",
    "intrusion",
    "vulnérabilité informatique",
    "vulnérabilités de sécurité",
    "soc",
    "grc",
    "iso 27001",
    "iam",
    "pam",
    "cyberark",
]

STAGE_EXCLUDE_ANYWHERE_KEYWORDS = [
    "alternance",
    "apprentissage",
    "contrat de professionnalisation",
    "volontariat international",
]

# Durée de stage visée, en mois. Une offre dont la description mentionne
# des durées toutes en dehors de cette fourchette est exclue. Sans durée
# détectée, l'offre est conservée (mieux vaut un faux positif qu'un raté).
STAGE_MIN_DURATION_MONTHS = 6
STAGE_MAX_DURATION_MONTHS = 6

# Île-de-France : codes départements + noms acceptés dans le champ "ville"
# des offres (filtre appliqué côté client sur toutes les sources).
IDF_DEPARTMENTS = ("75", "77", "78", "91", "92", "93", "94", "95")
IDF_NAMES = ("paris", "île-de-france", "ile-de-france", "ile de france", "île de france")

# ===========================================================================
# Paramètres de localisation par source, pour chaque profil.
# ===========================================================================
# France Travail : dict fusionné dans les paramètres de la requête HTTP.
#   region=11 = Île-de-France (code INSEE).
# APEC : liste de codes "lieu" internes APEC (vide = toute la France ; le
#   filtre Île-de-France est fait côté client pour le profil stage).
# LinkedIn : une recherche par entrée de la liste (texte libre).

# ===========================================================================
# Outils de filtrage communs
# ===========================================================================
_VIE_ACRONYM_RE = re.compile(r"\bVIE\b")
_DURATION_RANGE_RE = re.compile(r"(\d{1,2})\s*(?:à|a|-)\s*(\d{1,2})\s*mois", re.IGNORECASE)
_keyword_pattern_cache = {}


def _keyword_pattern(keywords):
    """Regex à limites de mots, mis en cache. Nécessaire pour des mots
    courts comme "pam", "soc" ou "ssi" (sinon "société", "Pamela"...)."""
    key = tuple(keywords)
    if key not in _keyword_pattern_cache:
        pattern = "|".join(r"\b" + re.escape(kw) + r"\b" for kw in keywords)
        _keyword_pattern_cache[key] = re.compile(pattern, re.IGNORECASE)
    return _keyword_pattern_cache[key]


def _contains_any_keyword(text, keywords):
    return bool(_keyword_pattern(keywords).search(text or ""))


def extract_duration_months(text):
    """Durées (en mois) mentionnées dans le texte. "4 à 6 mois" donne
    [4, 6] : il suffit qu'une durée soit dans la fourchette visée."""
    if not text:
        return []
    durations = []
    for a, b in _DURATION_RANGE_RE.findall(text):
        durations += [int(a), int(b)]
    for m in re.finditer(r"(\d{1,2})\s*mois", text, re.IGNORECASE):
        durations.append(int(m.group(1)))
    return durations


def is_in_ile_de_france(city):
    """True si le champ ville ressemble à l'Île-de-France. Un champ vide
    est accepté (la source a déjà filtré côté serveur, ou ne le précise
    pas) : mieux vaut un faux positif qu'un raté."""
    if not city or not city.strip():
        return True
    c = city.lower()
    if any(name in c for name in IDF_NAMES):
        return True
    return bool(re.search(r"(?<!\d)(" + "|".join(IDF_DEPARTMENTS) + r")(?!\d)", c))


def pam_rejection_reason(offer):
    """Raison du rejet d'une offre pour le profil CDI PAM, ou None si elle
    est retenue. Les raisons sont loggées pour comprendre les rejets."""
    title = offer.get("title") or ""
    text = f"{title} {offer.get('description') or ''}"
    if not _contains_any_keyword(text, PAM_INCLUDE_KEYWORDS):
        return "aucun mot-clé PAM"
    if _contains_any_keyword(title, PAM_EXCLUDE_TITLE_KEYWORDS):
        return "titre exclu (stage/CDD/freelance...)"
    if _contains_any_keyword(text, PAM_EXCLUDE_ANYWHERE_KEYWORDS):
        return "texte exclu (alternance/stage...)"
    if _VIE_ACRONYM_RE.search(title):
        return "VIE"
    return None


def is_relevant_pam(offer):
    return pam_rejection_reason(offer) is None


def stage_rejection_reason(offer):
    """Raison du rejet d'une offre pour le profil stage, ou None si elle
    est retenue. Les raisons sont loggées pour comprendre les rejets."""
    title = offer.get("title") or ""
    description = offer.get("description") or ""
    text = f"{title} {description}"
    if not _contains_any_keyword(text, STAGE_INCLUDE_KEYWORDS):
        return "aucun mot-clé cyber"
    if _contains_any_keyword(text, STAGE_EXCLUDE_ANYWHERE_KEYWORDS):
        return "alternance/apprentissage"
    if _VIE_ACRONYM_RE.search(title):
        return "VIE"
    durations = extract_duration_months(text)
    if durations and not any(
        STAGE_MIN_DURATION_MONTHS <= d <= STAGE_MAX_DURATION_MONTHS for d in durations
    ):
        return f"durée hors cible {sorted(set(durations))} mois"
    if not is_in_ile_de_france(offer.get("city")):
        return f"hors Île-de-France ({offer.get('city')})"
    return None


def is_relevant_stage(offer):
    return stage_rejection_reason(offer) is None


# ===========================================================================
# Définition des profils (utilisée par main.py et les sources)
# ===========================================================================
PROFILES = [
    {
        "name": "cdi_pam",
        "label": "CDI PAM / CyberArk",
        "webhook_env": "DISCORD_WEBHOOK_URL",
        "contract": "cdi",
        "search_terms": PAM_SEARCH_TERMS,
        "is_relevant": is_relevant_pam,
        "rejection_reason": pam_rejection_reason,
        "france_travail_params": {},
        "apec_lieux": [],
        "linkedin_locations": ["France", "Switzerland", "Luxembourg"],
    },
    {
        "name": "stage_pfe",
        "label": "Stage PFE cyber IDF",
        "webhook_env": "DISCORD_WEBHOOK_URL_STAGE",
        "contract": "stage",
        "search_terms": STAGE_SEARCH_TERMS,
        "is_relevant": is_relevant_stage,
        "rejection_reason": stage_rejection_reason,
        "france_travail_params": {"region": "11"},  # Île-de-France
        "apec_lieux": [],
        # Recherche sur "France" puis filtre Île-de-France côté client
        # (is_in_ile_de_france) : la recherche directe sur "Île-de-France,
        # France" ne renvoyait aucun stage. "France" est le réglage qui
        # fonctionnait avec l'ancienne version du bot.
        "linkedin_locations": ["France"],
        "linkedin_max_results": 100,
    },
]


# Indices de stage dans un titre. Utilisé par France Travail (pas de type de
# contrat "Stage" dans son API) et LinkedIn (filtre f_JT=I peu fiable en
# anonyme) pour le profil stage.
INTERNSHIP_TITLE_HINTS = ("stage", "stagiaire", "intern", "internship", "pfe")


def looks_like_internship(title):
    return _contains_any_keyword(title, INTERNSHIP_TITLE_HINTS)
