#!/usr/bin/env python3
"""Collecte prudente de flux Google Actualités RSS par domaine de veille."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import signal
import smtplib
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote
import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "agents.json"
DATA_DIR = ROOT / "data"
REPORT_DIR = ROOT / "reports"
HISTORY_PATH = DATA_DIR / "opportunities.json"
LATEST_PATH = REPORT_DIR / "latest.md"
STATUS_PATH = REPORT_DIR / "status.json"
TIMEOUT = 25
HEADERS = {"User-Agent": "Veille-Autonome-24-24/1.0 (RSS monitoring)"}


def request_with_retry(url: str, params: dict | None = None, attempts: int = 3, timeout: int = TIMEOUT):
    """Reprend automatiquement les réponses temporaires 429 et 5xx."""
    response = None
    for attempt in range(attempts):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
        except requests.RequestException:
            if attempt >= attempts - 1:
                raise
            time.sleep(min(3.0 * (attempt + 1), 10.0))
            continue
        if response.status_code == 429 or response.status_code in (500, 502, 503, 504):
            if attempt < attempts - 1:
                retry_after = response.headers.get("Retry-After", "")
                try:
                    delay = float(retry_after)
                except (TypeError, ValueError):
                    delay = 3.0 * (attempt + 1)
                time.sleep(min(max(delay, 1.0), 20.0))
                continue
        response.raise_for_status()
        return response
    response.raise_for_status()
    return response


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def parse_date(value: str | None) -> str:
    if not value:
        return ""
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError):
            return ""


def explicit_deadline(text: str) -> date | None:
    """Ne détecte une échéance que si elle est explicitement annoncée."""
    patterns = [
        r"(?:deadline|date limite|closing date|apply by|closes on|candidatures? jusqu'au)\D{0,35}(\d{4}-\d{2}-\d{2})",
        r"(?:deadline|date limite|closing date|apply by|closes on|candidatures? jusqu'au)\D{0,35}(\d{1,2}/\d{1,2}/\d{4})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            raw = match.group(1)
            try:
                if "-" in raw:
                    return date.fromisoformat(raw)
                day, month, year = (int(part) for part in raw.split("/"))
                return date(year, month, day)
            except ValueError:
                continue
    return None



def is_relevant(agent_id: str, title: str, description: str) -> bool:
    """Écarte les articles d'actualité générale sans signal concret d'opportunité."""
    text = clean_text(f"{title} {description}").casefold()
    exclusions = (
        "tendances du marché", "croissance du marché", "rapport de marché",
        "présidentielle", "programme électoral", "grossesse", "diabète",
        "crise carcérale", "peines alternatives", "cashback", "car wash",
        "intervenants dévoilés", "lauréats", "laureats", "a remporté",
    )
    if any(term in text for term in exclusions):
        return False

    signals = {
        "immigration_visas": (
            "visa", "immigration", "work permit", "permis de travail",
            "titre de séjour", "titre de sejour", "travailleur étranger",
            "travailleurs étrangers", "foreign worker", "migration", "migrant", "visado de trabajo", "permiso de trabajo", "inmigración", "trabajadores extranjeros", "visto de trabalho", "autorização de trabalho", "imigração", "trabalhadores estrangeiros", "arbeitsvisum", "arbeitserlaubnis", "aufenthaltstitel", "einwanderung", "ausländische arbeitskräfte",
            "immigrazione", "decreto flussi", "lavoratori stranieri",
            "nulla osta", "permesso di soggiorno", "lavoro stagionale",
            "ingresso per lavoro", "quote di ingresso", "sponsorship",
            "recrutement international", "réglementation", "reglementation",
            "circulaire", "nouvelle mesure",
        ),
        "emploi_international": (
            "recrutement", "recrute", "job", "emploi", "hiring", "vacancy",
            "worker", "travailleur", "poste à pourvoir", "offre d'emploi",
            "byggnadsarbetare", "betongarbetare", "armerare", "formbyggare",
            "murare", "lagerarbetare", "städare", "jordbruk", "säsongsarbete",
            "köksbiträde", "livsmedelsarbetare", "svetsare",
            "work permit", "visa sponsorship", "lavoro", "assunzione", "offerta di lavoro", "lavoratori stranieri", "reclutamento", "occupazione", "posizioni aperte", "empleo", "contratación", "vacantes", "oferta de empleo", "emprego", "recrutamento", "vagas", "oferta de emprego", "stellenangebot", "beschäftigung", "rekrutierung",
        ),
        "agriculture_saisonnier": (
            "saisonnier", "seasonal", "agriculture", "agricole", "farm worker",
            "harvest", "récolte", "recolte", "greenhouse", "ouvrier agricole",
            "travail agricole", "agricoltura", "lavoro stagionale", "raccolta", "lavoratori agricoli", "braccianti", "trabajo agrícola", "trabajo de temporada", "cosecha", "trabajadores agrícolas", "trabalho agrícola", "trabalho sazonal", "colheita", "trabalhadores agrícolas", "landwirtschaft", "saisonarbeit", "erntehelfer", "landarbeiter",
        ),
        "industrie_services": (
            "factory job", "warehouse job", "warehouse operative", "production operator", "production worker", "manufacturing operative", "packing operative", "food production operative", "machine operator", "food processing", "cleaning job", "cleaner", "housekeeper", "kitchen assistant",
            "hotel job", "logistique", "recrutement", "recrute", "offre d'emploi",
            "emploi", "worker", "poste à pourvoir", "fabbrica", "magazzino", "logistica", "pulizie", "hotel", "cucina", "lavoro in fabbrica", "industria alimentare", "trabajo en fábrica", "almacén", "logística", "limpieza", "hotel", "cocina", "trabalho em fábrica", "armazém", "logística", "limpeza", "cozinha", "fabrikarbeit", "lagerarbeit", "reinigung", "lebensmittelproduktion",
        ),
        "formation_etudes": (
            "scholarship", "bourse", "formation professionnelle",
            "formation gratuite", "apprentissage", "apprenticeship",
            "stage", "internship", "admission", "appel à candidatures",
            "appel a candidatures", "candidature", "borsa di studio", "formazione professionale", "apprendistato", "studi", "ammissione", "beca", "formación profesional", "aprendizaje", "bolsa de estudos", "formação profissional", "aprendizagem", "stipendium", "berufsausbildung", "ausbildung",
        ),
        "financements_projets": (
            "grant", "funding", "appel à projets", "appel a projets", "programma pubblico", "bando pubblico", "concorso", "iscrizioni", "agevolazione", "programa público", "convocatoria pública", "inscripción", "edital público", "inscrições", "öffentliches programm", "öffentliche ausschreibung",
            "subvention", "financement", "call for proposals",
            "call for expression of interest", "call for applications",
            "call for interest", "open call", "finanziamenti", "bando", "sovvenzioni", "progetti", "contributo", "subvención", "financiación", "convocatoria de proyectos", "financiamento", "edital", "subsídios", "fördermittel", "ausschreibung", "projektförderung", "appel à manifestation d'intérêt",
            "appel a manifestation d'interet", "candidature", "date limite",
        ),
        "programmes_publics": (
            "appel à candidatures", "appel a candidatures", "candidature",
            "inscription", "recrutement", "concours", "aide publique",
            "programme d'aide", "programme d’aide", "bourse", "formation",
            "appel à projets", "appel a projets",
        ),
        "voyage_mobilite": (
            "visa", "mobilité", "mobilite", "mobility programme",
            "mobility program", "relocation", "work permit",
            "permis de travail", "recrutement international",
            "programma di mobilità", "visto di lavoro", "trasferimento", "mobilità internazionale", "migrazione lavorativa", "seasonal work", "programme de mobilité", "programa de movilidad", "visado de trabajo", "movilidad internacional", "programa de mobilidade", "visto de trabalho", "mobilidade internacional", "mobilitätsprogramm", "arbeitsvisum", "internationale mobilität",
        ),
    }
    return any(term in text for term in signals.get(agent_id, ()))

def item_id(link: str, title: str, publisher: str) -> str:
    base = link.strip() or f"{title}|{publisher}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def parse_rss_content(content: bytes, agent: dict, max_age_days: int, publisher_fallback: str, source_type: str) -> list[dict]:
    """Parse un flux RSS, qu'il vienne d'un agrégateur ou d'une source officielle."""
    root = ET.fromstring(content)
    found = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    atom_ns = "{http://www.w3.org/2005/Atom}"
    nodes = root.findall("./channel/item")
    if not nodes:
        nodes = root.findall(".//item")
    is_atom = not nodes and root.tag.endswith("feed")
    if is_atom:
        nodes = root.findall(f".//{atom_ns}entry")
    for node in nodes:
        if len(found) >= int(agent.get("max_items", 30)):
            break
        if is_atom:
            title = clean_text(node.findtext(f"{atom_ns}title"))
            links = node.findall(f"{atom_ns}link")
            alternate = next((entry for entry in links if entry.get("rel", "alternate") == "alternate"), None)
            link_node = alternate if alternate is not None else (links[0] if links else None)
            link = (link_node.get("href", "") if link_node is not None else "").strip()
            description = clean_text(
                node.findtext(f"{atom_ns}summary")
                or node.findtext(f"{atom_ns}content")
                or ""
            )
            publisher = publisher_fallback
            raw_date = (
                node.findtext(f"{atom_ns}published")
                or node.findtext(f"{atom_ns}updated")
            )
        else:
            title = clean_text(node.findtext("title"))
            link = (node.findtext("link") or "").strip()
            description = clean_text(node.findtext("description") or node.findtext("summary") or "")
            publisher_node = node.find("source")
            publisher = clean_text(publisher_node.text if publisher_node is not None else "") or publisher_fallback
            raw_date = node.findtext("pubDate") or node.findtext("published") or node.findtext("updated")
            if not raw_date:
                raw_date = node.findtext("{http://purl.org/dc/elements/1.1/}date")
        published = parse_date(raw_date)
        if not title or not link or not is_relevant(agent["id"], title, description):
            continue
        if published and datetime.fromisoformat(published) < cutoff:
            continue
        deadline = explicit_deadline(title + " " + description)
        status = "EXPIRÉ" if deadline and deadline < date.today() else "À CONFIRMER"
        found.append({
            "id": item_id(link, title, publisher),
            "title": title,
            "description": description[:1200],
            "url": link,
            "publisher": publisher or "Éditeur non identifié",
            "published_at": published,
            "category": agent["name"],
            "agent": agent["id"],
            "deadline_detected": deadline.isoformat() if deadline else None,
            "status": status,
            "source_type": source_type,
            "verification_note": (
                "Source institutionnelle officielle ; vérifier la page d'origine et l'éligibilité."
                if source_type.startswith("official_")
                else "Piste issue d'un agrégateur RSS ; ouvrir la source originale et vérifier les conditions."
            ),
            "first_seen": datetime.now(timezone.utc).isoformat(),
        })
    return found


def configured_search_profiles(agent: dict, default_region: str, default_language: str) -> list[dict]:
    profiles = [{"language": default_language, "region": default_region, "query": agent["query"]}]
    for profile in agent.get("additional_searches", []):
        if profile.get("active", True) and profile.get("query") and profile.get("language") and profile.get("region"):
            profiles.append({"language": profile["language"], "region": profile["region"], "query": profile["query"]})
    return profiles


def collect_agent(agent: dict, region: str, language: str, max_age_days: int) -> list[dict]:
    query = agent["query"]
    url = (
        "https://news.google.com/rss/search?q=" + quote(query)
        + "&hl=" + quote(language)
        + "&gl=" + quote(region)
        + "&ceid=" + quote(region + ":" + language)
    )
    response = request_with_retry(url)
    response.raise_for_status()
    return parse_rss_content(
        response.content, agent, max_age_days, "Google Actualités", "news_aggregator"
    )


def collect_official_feed(feed: dict, agents_by_id: dict[str, dict], max_age_days: int, max_items: int) -> list[dict]:
    """Collecte un flux institutionnel déclaré dans la configuration."""
    agent = dict(agents_by_id[feed["agent"]])
    agent["max_items"] = int(feed.get("max_items", max_items))
    response = request_with_retry(feed["url"])
    response.raise_for_status()
    return parse_rss_content(
        response.content, agent, max_age_days, feed["publisher"], feed.get("source_type", "official_rss")
    )


def jobstream_feed_window(last_run: str | None, now: datetime | None = None) -> dict[str, str]:
    """Construit une fenêtre incrémentale JobStream avec chevauchement anti-perte."""
    end = now or datetime.now(timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    end = end.astimezone(timezone.utc)
    start = end - timedelta(hours=1)
    if last_run:
        try:
            previous = datetime.fromisoformat(last_run.replace("Z", "+00:00"))
            if previous.tzinfo is None:
                previous = previous.replace(tzinfo=timezone.utc)
            start = previous.astimezone(timezone.utc) - timedelta(minutes=10)
        except (TypeError, ValueError, OverflowError):
            pass
    if end - start > timedelta(days=1):
        start = end - timedelta(days=1)
    fmt = lambda value: value.strftime("%Y-%m-%dT%H:%M:%S")
    return {"date": fmt(start), "updated-before-date": fmt(end)}


def previous_run_timestamp(source_id: str) -> str | None:
    try:
        status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        return status.get("source_watermarks", {}).get(source_id)
    except (OSError, json.JSONDecodeError, AttributeError):
        return None


def collect_jobstream_feed(feed: dict, agents_by_id: dict[str, dict], max_age_days: int, max_items: int) -> list[dict]:
    """Récupère les annonces modifiées depuis la dernière collecte (JobStream Atom)."""
    agent = dict(agents_by_id[feed["agent"]])
    agent["max_items"] = int(feed.get("max_items", max_items))
    params = jobstream_feed_window(previous_run_timestamp(feed.get("id", feed["publisher"])))
    response = request_with_retry(feed["url"], params=params)
    response.raise_for_status()
    return parse_rss_content(
        response.content, agent, max_age_days, feed["publisher"], feed.get("source_type", "official_job_feed")
    )




def _job_date(value) -> str:
    """Normalise les dates d'offres ATS (ISO ou epoch millisecondes)."""
    if value in (None, ""):
        return ""
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(float(value) / 1000, tz=timezone.utc).isoformat()
        return parse_date(str(value)) or datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def collect_greenhouse_board(board: dict, agent: dict, max_age_days: int) -> list[dict]:
    """Lit les offres publiques d'un tableau Greenhouse (lecture sans clé)."""
    token = board["token"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{quote(token, safe='')}/jobs"
    response = request_with_retry(url, params={"content": "true"})
    payload = response.json()
    jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
    if not isinstance(jobs, list):
        raise ValueError(f"Réponse Greenhouse inattendue pour {token}: liste d'offres absente")
    return _normalise_ats_jobs(jobs, board, agent, max_age_days, "greenhouse")


def collect_lever_board(board: dict, agent: dict, max_age_days: int) -> list[dict]:
    """Lit les offres publiques Lever, sans utiliser l'API privée de candidature."""
    token = board["token"]
    # La région des offres ("Europe") ne détermine pas l'hébergement du tenant Lever.
    # On respecte api_region si fourni, puis on essaie l'autre endpoint en cas de 404.
    preferred = "eu" if str(board.get("api_region", "")).lower() in ("eu", "europe") else "global"
    hosts = ["api.eu.lever.co", "api.lever.co"] if preferred == "eu" else ["api.lever.co", "api.eu.lever.co"]
    last_error = None
    for host in hosts:
        url = f"https://{host}/v0/postings/{quote(token, safe='')}"
        try:
            response = request_with_retry(url, params={"mode": "json"})
            payload = response.json()
            jobs = payload if isinstance(payload, list) else payload.get("data", []) if isinstance(payload, dict) else []
            if not isinstance(jobs, list):
                raise ValueError(f"Réponse Lever inattendue pour {token}: liste d'offres absente")
            return _normalise_ats_jobs(jobs, board, agent, max_age_days, "lever")
        except requests.HTTPError as exc:
            last_error = exc
            if getattr(exc.response, "status_code", None) != 404 or host == hosts[-1]:
                raise
    raise last_error or RuntimeError(f"Impossible de joindre le tableau Lever {token}")


def _normalise_ats_jobs(jobs: list[dict], board: dict, agent: dict, max_age_days: int, provider: str) -> list[dict]:
    """Convertit les annonces ATS en fiches d'emploi dédupliquables."""
    found = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    for job in jobs:
        if not isinstance(job, dict):
            continue
        if provider == "greenhouse":
            title = clean_text(job.get("title"))
            location = clean_text((job.get("location") or {}).get("name"))
            description = clean_text(job.get("content"))
            link = job.get("absolute_url", "")
            published = _job_date(job.get("updated_at"))
            department = ", ".join(clean_text(x.get("name")) for x in job.get("departments", []) if x.get("name"))
            job_id = str(job.get("id", ""))
        else:
            title = clean_text(job.get("text"))
            categories = job.get("categories") or {}
            location = clean_text(categories.get("location"))
            department = clean_text(categories.get("team") or categories.get("department"))
            description = clean_text(job.get("descriptionPlain") or job.get("description"))
            link = job.get("hostedUrl") or job.get("applyUrl") or ""
            published = _job_date(job.get("createdAt"))
            job_id = str(job.get("id", ""))
        if not title or not link:
            continue
        if published:
            try:
                if datetime.fromisoformat(published) < cutoff:
                    continue
            except ValueError:
                pass
        combined = f"{title} {department} {location} {description}"
        if not is_relevant(agent["id"], title, combined):
            continue
        publisher = board.get("company") or board["token"]
        found.append({
            "id": item_id(link, title, publisher),
            "title": title,
            "description": description[:5000],
            "url": link,
            "application_url": job.get("absolute_url") or job.get("applyUrl") or link,
            "publisher": publisher,
            "company": publisher,
            "job_id": job_id,
            "location": location,
            "department": department,
            "published_at": published,
            "category": agent["name"],
            "agent": agent["id"],
            "deadline_detected": None,
            "status": "À CONFIRMER",
            "source_type": "direct_employer_job",
            "ats_provider": provider,
            "verification_note": "Annonce publiée sur le tableau carrière public de l'employeur ; vérifier le droit au travail, le parrainage et l'éligibilité depuis le Sénégal.",
            "first_seen": datetime.now(timezone.utc).isoformat(),
        })
    return found


def load_history() -> dict[str, dict]:
    if not HISTORY_PATH.exists():
        return {}
    try:
        raw = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        return {item["id"]: item for item in raw if isinstance(item, dict) and item.get("id")}
    except (json.JSONDecodeError, OSError, TypeError) as exc:
        # Ne jamais transformer une erreur de lecture en historique vide :
        # cela écraserait les données au prochain cycle.
        raise RuntimeError(
            f"Historique illisible ({HISTORY_PATH}); fichier préservé, aucune écriture effectuée: {exc}"
        ) from exc


def make_report(items: list[dict], new_ids: set[str], errors: list[str], checked_at: str, max_age_days: int, source_health: list[dict], portal_guides: list[dict] | None = None, email_alerts_configured: bool = False) -> str:
    lines = [
        "# Rapport de veille automatisée",
        "",
        f"- Dernière collecte : **{checked_at}**",
        f"- Résultats conservés : **{len(items)}**",
        f"- Nouveaux résultats détectés : **{len(new_ids)}**",
        f"- Sources en erreur : **{len(errors)}**",
        "",
        "> Les résultats sont des pistes de recherche, pas des offres validées. Vérifiez toujours la page d'origine, l'employeur, les dates et les conditions de visa.",
        "",
        f"- Période de fraîcheur retenue : **{max_age_days} jours**",
        "",
        "## État des sources",
        "",
    ]
    for source in source_health:
        lines.append(
            f"- {source['source']} : **{source['status']}** — {source['items']} résultat(s)"
        )
    guides = [guide for guide in (portal_guides or []) if guide.get("active", True)]
    lines.extend(["", "## Portails officiels à consulter directement", ""])
    lines.append(
        "> Ces portails sont des accès de consultation, pas des flux de collecte. Ils sont listés ici parce que leurs conditions d’utilisation, leurs accès API ou les droits d’extraction ne permettent pas une collecte automatisée ouverte."
    )
    lines.append("")
    for guide in guides:
        lines.extend([
            f"### {guide['title']}",
            f"- Zone : {guide.get('region', 'Non précisée')}",
            f"- Mode : **{guide.get('mode', 'CONSULTATION_MANUELLE')}**",
            f"- Accès : {guide['url']}",
            f"- À savoir : {guide.get('note', 'Vérifier les conditions directement sur le portail.')}",
            "",
        ])
    if not guides:
        lines.append("Aucun portail manuel configuré.")
    lines.extend(["", "## Dernières pistes récentes", ""])
    newest = sorted(items, key=lambda x: x.get("published_at") or x.get("first_seen") or "", reverse=True)
    if not newest:
        lines.append("Aucune piste récente trouvée dans la période retenue.")
    for item in newest[:100]:
        lines.extend([
            f"### {item['title']}",
            f"- Domaine : {item['category']}",
            f"- Éditeur : {item['publisher']}",
            f"- Source : {'offre publiée directement par l’employeur' if item.get('source_type') == 'direct_employer_job' else ('institution officielle' if str(item.get('source_type', '')).startswith('official_') else 'agrégateur de presse')}",
            f"- Date : {item.get('published_at') or 'Non précisée'}",
            f"- Statut : **{item['status']}**" + (" — nouvelle détection" if item["id"] in new_ids else ""),
            f"- Lien : {item['url']}",
            "",
        ])
    lines.extend(["## Erreurs de collecte", ""])
    lines.extend([f"- {error}" for error in errors] or ["Aucune erreur signalée."])
    lines.extend([
        "",
        "## Portée actuelle",
        "",
        "La collecte couvre les huit domaines configurés dans config/agents.json.",
        f"Alertes e-mail sortantes : **{'CONFIGURÉES' if email_alerts_configured else 'À CONFIGURER — secrets GitHub manquants'}**. Elles ne sont envoyées que lorsqu'une nouvelle piste est détectée.",
        "Gmail entrant n'est pas connecté. Aucun message n'est lu, aucune candidature n'est envoyée et aucun paiement n'est effectué.",
        "",
    ])
    return "\n".join(lines)


def email_alerts_configured() -> bool:
    return bool(os.getenv("SMTP_USER") and os.getenv("SMTP_PASSWORD") and os.getenv("ALERT_EMAIL_TO"))


def send_email(report: str, new_count: int) -> None:
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")
    recipient = os.getenv("ALERT_EMAIL_TO")
    if not (user and password and recipient and new_count > 0):
        return
    message = EmailMessage()
    message["Subject"] = f"Veille autonome : {new_count} nouvelle(s) piste(s)"
    message["From"] = user
    message["To"] = recipient
    message.set_content(report)
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=25) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(message)


def run_cycle() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    history = load_history()
    new_ids: set[str] = set()
    errors: list[str] = []
    source_health: list[dict] = []
    checked_at = datetime.now(timezone.utc).isoformat()

    agents = [agent for agent in config.get("agents", []) if agent.get("active", False)]
    agents_by_id = {agent["id"]: agent for agent in agents}
    max_age_days = int(config.get("max_age_days", 90))
    max_items = int(config.get("max_items_per_agent", 30))

    def merge_found(found: list[dict]) -> None:
        for item in found:
            if item["id"] not in history:
                new_ids.add(item["id"])
                history[item["id"]] = item
            else:
                old = history[item["id"]]
                first_seen = old.get("first_seen") or item.get("first_seen")
                old.update(item)
                old["first_seen"] = first_seen
                old["last_seen"] = datetime.now(timezone.utc).isoformat()

    for agent in agents:
        profiles = configured_search_profiles(agent, config.get("region", "SN"), config.get("language", "fr"))
        for profile in profiles:
            label = f"{profile['language']}-{profile['region']}"
            source_label = f"Google Actualités [{label}] — {agent['name']}"
            try:
                search_agent = dict(agent)
                search_agent["query"] = profile["query"]
                search_agent["max_items"] = max_items
                found = collect_agent(search_agent, profile["region"], profile["language"], max_age_days)
                merge_found(found)
                source_health.append({
                    "source": source_label,
                    "source_type": "news_aggregator",
                    "status": "OK" if found else "OK_SANS_RESULTAT",
                    "items": len(found),
                    "checked_at": checked_at,
                })
                print(f"{agent['id']} [{label}] (Google Actualités): {len(found)} résultat(s)")
            except Exception as exc:
                message = f"{source_label}: {type(exc).__name__}: {exc}"
                errors.append(message)
                source_health.append({
                    "source": source_label,
                    "source_type": "news_aggregator",
                    "status": "ERREUR",
                    "items": 0,
                    "error": f"{type(exc).__name__}: {exc}",
                    "checked_at": checked_at,
                })
                print(message, file=sys.stderr)
            finally:
                delay = float(config.get("google_news_delay_seconds", 1.0))
                if delay > 0:
                    time.sleep(min(delay, 5.0))

    for feed in config.get("official_feeds", []):
        try:
            if feed.get("active", True) and feed.get("agent") in agents_by_id:
                found = (
                    collect_jobstream_feed(feed, agents_by_id, max_age_days, max_items)
                    if feed.get("collector") == "jobstream_feed"
                    else collect_official_feed(feed, agents_by_id, max_age_days, max_items)
                )
                merge_found(found)
                source_health.append({
                    "source": feed["publisher"],
                    "source_type": feed.get("source_type", "official_rss"),
                    "status": "OK" if found else "OK_SANS_RESULTAT",
                    "items": len(found),
                    "checked_at": checked_at,
                })
                print(f"{feed['publisher']} (flux officiel): {len(found)} résultat(s)")
        except Exception as exc:
            message = f"{feed.get('publisher', feed.get('url', 'Flux officiel'))}: {type(exc).__name__}: {exc}"
            errors.append(message)
            source_health.append({
                "source": feed.get("publisher", feed.get("url", "Flux officiel")),
                "source_type": feed.get("source_type", "official_rss"),
                "status": "ERREUR",
                "items": 0,
                "error": f"{type(exc).__name__}: {exc}",
                "checked_at": checked_at,
            })
            print(message, file=sys.stderr)


    for board in config.get("job_boards", []):
        try:
            if not board.get("active", True) or board.get("agent") not in agents_by_id:
                continue
            collector = collect_greenhouse_board if board.get("provider") == "greenhouse" else collect_lever_board if board.get("provider") == "lever" else None
            if collector is None:
                raise ValueError(f"Fournisseur ATS non pris en charge : {board.get('provider')}")
            found = collector(board, agents_by_id[board["agent"]], max_age_days)
            merge_found(found)
            source_health.append({
                "source": f"{board.get('company', board['token'])} — offres directes ({board['provider']})",
                "source_type": "direct_employer_job",
                "status": "OK" if found else "OK_SANS_RESULTAT",
                "items": len(found),
                "checked_at": checked_at,
            })
            print(f"{board.get('company', board['token'])} (offres directes): {len(found)}")
        except Exception as exc:
            message = f"{board.get('company', board.get('token', 'Tableau carrière'))}: {type(exc).__name__}: {exc}"
            errors.append(message)
            source_health.append({
                "source": board.get("company", board.get("token", "Tableau carrière")),
                "source_type": "direct_employer_job",
                "status": "ERREUR",
                "items": 0,
                "error": f"{type(exc).__name__}: {exc}",
                "checked_at": checked_at,
            })
            print(message, file=sys.stderr)

    max_age_days = int(config.get("max_age_days", 90))
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    recent_history = []
    for item in history.values():
        if not is_relevant(item.get("agent", ""), item.get("title", ""), item.get("description", "")):
            continue
        published = item.get("published_at")
        if not published:
            recent_history.append(item)
            continue
        try:
            if datetime.fromisoformat(published) >= cutoff:
                recent_history.append(item)
        except ValueError:
            recent_history.append(item)

    ordered = sorted(
        recent_history,
        key=lambda x: x.get("published_at") or x.get("first_seen") or "",
        reverse=True,
    )[: int(config.get("history_limit", 2500))]
    history_tmp = HISTORY_PATH.with_suffix(".json.tmp")
    history_tmp.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    history_tmp.replace(HISTORY_PATH)
    report = make_report(ordered, new_ids, errors, checked_at, max_age_days, source_health, config.get("portal_guides", []), email_alerts_configured())
    LATEST_PATH.write_text(report, encoding="utf-8")
    source_watermarks = {}
    try:
        previous_status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        source_watermarks = dict(previous_status.get("source_watermarks", {}))
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    for feed in config.get("official_feeds", []):
        if feed.get("collector") == "jobstream_feed":
            source = next((entry for entry in source_health if entry["source"] == feed["publisher"]), None)
            if source and source["status"] in ("OK", "OK_SANS_RESULTAT"):
                source_watermarks[feed.get("id", feed["publisher"])] = checked_at

    STATUS_PATH.write_text(json.dumps({
        "last_run_utc": checked_at,
        "source_watermarks": source_watermarks,
        "agents_configured": len(config.get("agents", [])),
        "new_items": len(new_ids),
        "history_items": len(ordered),
        "errors": errors,
        "sources": source_health,
        "official_sources_ok": sum(1 for source in source_health if str(source["source_type"]).startswith("official_") and source["status"] in ("OK", "OK_SANS_RESULTAT")),
        "official_sources_errors": sum(1 for source in source_health if str(source["source_type"]).startswith("official_") and source["status"] == "ERREUR"),
        "gmail_monitoring": "disabled",
        "outgoing_email_alerts": "CONFIGURED" if email_alerts_configured() else "NEEDS_GITHUB_SECRETS",
        "portal_guides_count": len([guide for guide in config.get("portal_guides", []) if guide.get("active", True)]),
        "portal_guides": config.get("portal_guides", []),
        "scheduler": {"provider": "GitHub Actions", "cron_utc": "17,47 * * * *", "interval_minutes": 30, "mode": "scheduled/best-effort", "manual_dispatch": True},
        "execution": "GitHub Actions scheduled/best-effort",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if os.getenv("DISABLE_EMAIL") != "1":
        try:
            send_email(report, len(new_ids))
        except Exception as exc:
            print(f"Échec de l'alerte e-mail : {exc}", file=sys.stderr)

    attempted_sources = len(source_health)
    failed_sources = sum(1 for source in source_health if source.get("status") == "ERREUR")
    print(f"Collecte terminée : {len(new_ids)} nouveau(x), {len(ordered)} conservé(s), {len(errors)} erreur(s).")
    # Un cycle entièrement en échec doit remonter comme échec à GitHub Actions.
    if attempted_sources > 0 and failed_sources == attempted_sources:
        return 1
    return 0


def write_worker_status(**values) -> None:
    """Écrit un état local lisible pour diagnostiquer le moteur Android."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    current = {}
    try:
        current = json.loads(WORKER_STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    current.update(values)
    current["updated_at"] = datetime.now(timezone.utc).isoformat()
    temporary = WORKER_STATUS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(WORKER_STATUS_PATH)


WORKER_STATUS_PATH = REPORT_DIR / "worker_status.json"


def run_worker(interval_seconds: int) -> int:
    """Boucle persistante : une collecte, une pause, puis la collecte suivante."""
    import fcntl

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = DATA_DIR / "worker.lock"
    lock_handle = lock_path.open("w", encoding="utf-8")
    try:
        try:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Un autre moteur de veille fonctionne déjà sur ce dossier.", file=sys.stderr)
            return 2

        stopping = False

        def request_stop(signum, frame):
            nonlocal stopping
            stopping = True
            print(f"Arrêt demandé (signal {signum}); fin après le cycle en cours.")

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)

        started_at = datetime.now(timezone.utc).isoformat()
        write_worker_status(
            state="RUNNING",
            pid=os.getpid(),
            started_at=started_at,
            interval_seconds=interval_seconds,
            last_cycle_started_at=None,
            last_cycle_finished_at=None,
            next_cycle_at=None,
            last_exit_code=None,
            last_error=None,
        )
        cycle_number = 0
        while not stopping:
            cycle_number += 1
            cycle_started = datetime.now(timezone.utc)
            write_worker_status(
                state="RUNNING",
                cycle_number=cycle_number,
                last_cycle_started_at=cycle_started.isoformat(),
                next_cycle_at=None,
                last_error=None,
            )
            exit_code = 1
            last_error = None
            try:
                exit_code = run_cycle()
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                print(f"Erreur générale du cycle : {last_error}", file=sys.stderr)

            cycle_finished = datetime.now(timezone.utc)
            next_cycle = cycle_finished + timedelta(seconds=interval_seconds)
            write_worker_status(
                state="RUNNING",
                last_cycle_finished_at=cycle_finished.isoformat(),
                next_cycle_at=next_cycle.isoformat() if not stopping else None,
                last_exit_code=exit_code,
                last_error=last_error,
            )

            remaining = interval_seconds
            while remaining > 0 and not stopping:
                pause = min(5, remaining)
                time.sleep(pause)
                remaining -= pause

        write_worker_status(state="STOPPED", stopped_at=datetime.now(timezone.utc).isoformat(), next_cycle_at=None)
        return 0
    finally:
        lock_handle.close()


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Moteur de veille autonome")
    parser.add_argument("--loop", action="store_true", help="recommencer les collectes en continu")
    parser.add_argument("--interval", type=int, default=1800, help="intervalle entre les cycles, en secondes (défaut : 1800)")
    args = parser.parse_args()
    if args.interval < 60:
        parser.error("--interval doit être au minimum de 60 secondes")
    return run_worker(args.interval) if args.loop else run_cycle()


if __name__ == "__main__":
    raise SystemExit(main())
