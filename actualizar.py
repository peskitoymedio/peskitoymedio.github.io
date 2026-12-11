#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Actualiza la web de Peskito y Medio con los episodios nuevos del feed del podcast.

Uso:
    python actualizar.py              # actualiza la web
    python actualizar.py --dry-run    # solo comprueba, sin escribir nada
    python actualizar.py --feed RUTA  # usa otro feed local o URL (para pruebas)

Qué hace:
  - Descarga el feed oficial del podcast desde Feedburner.
  - Detecta los episodios que aún no están en js/episodes.js.
  - Descarga su portada en img/episodes/ (con nombre estable por ID de iVoox).
  - Guarda la descripción completa en HTML (sin imágenes) y un resumen recortado.
  - Lee los capítulos Podlove (psc:chapters) y descarga sus imágenes si las hay.
  - Descarga las transcripciones completas de PodTranscript, las guarda en
    transcripciones/ y las añade a cada ficha con un enlace de descarga SRT.
  - Actualiza spotify_cache.json desde la página pública de Spotify y valida con oEmbed.
  - Añade los episodios y regenera js/episodes.js.
  - Genera una página HTML por episodio en episodios/ con datos estructurados
    PodcastEpisode, además del archivo completo en episodios/index.html.
  - Sincroniza sitemap.xml con la portada, el archivo, el juego de BSOs y todas las páginas,
    usando la fecha real del último cambio de cada archivo como lastmod.
  - Comprueba que el juego de BSOs (HTML y og-image.png) sigue presente y lo
    incluye en la navegación generada de las fichas de episodio.
  - Genera en index.html un bloque de episodios en HTML estático (rastreable sin JS).
  - Notifica las URLs cambiadas a IndexNow (api.indexnow.org y Bing).
  - Guarda feed.xml y episodes-raw.json como copia de referencia.

No necesita dependencias externas: solo Python 3.9 o superior.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FEED_URL = "https://feeds.feedburner.com/PeskitoYMedio"
EPISODES_JS = ROOT / "js" / "episodes.js"
INDEX_HTML = ROOT / "index.html"
IMG_DIR = ROOT / "img" / "episodes"
CHAPTER_IMG_DIR = ROOT / "img" / "chapters"
SPOTIFY_SHOW_ID = "3dxYih3F7UfO4Oeser3W0I"
SPOTIFY_SHOW_URL = "https://open.spotify.com/show/" + SPOTIFY_SHOW_ID
SPOTIFY_OEEMBED_URL = "https://open.spotify.com/oembed"
SPOTIFY_CACHE_FILE = ROOT / "spotify_cache.json"
EPISODES_DIR = ROOT / "episodios"
TEMAS_DIR = ROOT / "temas"
GAME_BSOS_DIR = ROOT / "juegos" / "juegobsos"
TRANSCRIPTS_DIR = ROOT / "transcripciones"
TRANSCRIPT_MISSING_FILE = TRANSCRIPTS_DIR / "ausentes.json"
TRANSCRIPT_RECHECK_DAYS = 30
TRANSCRIPT_RECENT_DAYS = 60
POD_TRANSCRIPT_PODCAST_ID = "1453280178"
POD_TRANSCRIPT_API = (
    "https://www.pod-transcript.com/api/podcasts/" + POD_TRANSCRIPT_PODCAST_ID
)
RAW_JSON = ROOT / "episodes-raw.json"
FEED_XML = ROOT / "feed.xml"
PRE_FEEDBURNER_XML = ROOT / "util" / "pre-feedburner.xml"
SITEMAP_XML = ROOT / "sitemap.xml"
SITE_URL = "https://www.peskitoymedio.es/"
GAME_BSOS_URL = SITE_URL + "juegos/juegobsos/"
GAME_RANKING_URL = SITE_URL + "juegos/juegobsos/ranking.html"
SITE_HOST = urllib.parse.urlparse(SITE_URL).netloc
FALLBACK_IMG = "img/logo-800.jpg"
GENERATED_MARKER = "<!-- Página generada automáticamente por actualizar.py. No editar a mano. -->"
HOME_EPISODES_START = "<!-- HOME_EPISODES_START: bloque generado por actualizar.py. No editar a mano. -->"
HOME_EPISODES_END = "<!-- HOME_EPISODES_END -->"
HOME_EPISODE_LIMIT = 12
PODCAST_HAS_PART_LIMIT = 6
INDEXNOW_ENDPOINTS = (
    "https://api.indexnow.org/indexnow",
    "https://www.bing.com/indexnow",
)

TYPE_LABEL = {
    "programa": "Programa",
    "especial": "Especial",
    "promo": "Promo",
    "colaboracion": "Colaboración",
}

MONTHS_ES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# La vista web móvil incluye los episodios más recientes en su HTML público.
SPOTIFY_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Mobile/15E148 Safari/604.1"
)

PROMO_HTML_PREFIX = re.compile(
    r"^\s*(?:<a\b[^>]*>\s*)?¡Vótame en los Premios iVoox.*?!\s*(?:</a>)?\s*(?:<br\s*/?>\s*)*",
    re.IGNORECASE | re.DOTALL,
)

# Minutajes dentro de una descripción: 01:15, 1:02:30…
DESCRIPTION_TIMESTAMP_RE = re.compile(r"(?<![\d:])(\d{1,2}:\d{2}(?::\d{2})?)(?![\d:])")
DESCRIPTION_LINE_BREAK_RE = re.compile(r"(<br\s*/?>)", re.IGNORECASE)

# Texto promocional que algunos episodios repiten al final de la descripción.
_DESCRIPTION_ANCHOR_OR_URL = r"(?:<a\b[^>]*>.*?</a>|https?://[^\s<]+)"
_TRAILING_DESCRIPTION_PATTERNS = (
    r"Enlace al programa en iVoox\s*:\s*" + _DESCRIPTION_ANCHOR_OR_URL,
    r"S[íi]guenos en nuestras redes sociales\s*:\s*" + _DESCRIPTION_ANCHOR_OR_URL,
    r"(?:<a\b[^>]*>\s*)?Suscr[íi]bete en iVoox(?:\s*</a>)?"
    r"(?:\s*y\s*dale\s+a\s*(?:<a\b[^>]*>\s*)?Me gusta(?:\s*</a>)?)?[.!]?",
)
TRAILING_DESCRIPTION_BOILERPLATE = re.compile(
    r"(?:(?:\s|<br\s*/?>)*)(?:"
    + "|".join(_TRAILING_DESCRIPTION_PATTERNS)
    + r")(?:(?:\s|<br\s*/?>)*)$",
    re.IGNORECASE | re.DOTALL,
)

# Expresión regular para detectar URLs en texto plano
URL_RE = re.compile(r"https?://[^\s<\"\']+", re.IGNORECASE)

# Invitación al canal de Telegram que aparece en mitad del bloque final.
TELEGRAM_DESCRIPTION_BLOCK = re.compile(
    r"Te recordamos que si quieres[^<]*(?:<a\b[^>]*>[^<]*</a>|https?://[^\s<]+)",
    re.IGNORECASE,
)

# Etiquetas que se conservan en las descripciones completas. Todo lo demás
# (imágenes, scripts, iframes…) se descarta.
ALLOWED_DESCRIPTION_TAGS = {
    "a", "b", "blockquote", "br", "em", "h3", "h4", "i", "li",
    "ol", "p", "span", "strong", "u", "ul",
}
VOID_DESCRIPTION_TAGS = {"br"}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def local_name(tag: str) -> str:
    """Devuelve el nombre de una etiqueta XML sin su namespace."""
    return tag.rsplit("}", 1)[-1].lower()


def fetch_bytes(url: str, timeout: int = 60) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Referer": "https://www.ivoox.com/",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def child_text(element: ET.Element, name: str) -> str:
    for child in element:
        if local_name(child.tag) == name:
            return (child.text or "").strip()
    return ""


def child_attr(element: ET.Element, name: str, attribute: str) -> str:
    for child in element:
        if local_name(child.tag) == name:
            return (child.get(attribute) or "").strip()
    return ""


def chapter_seconds(value: str) -> int:
    """Convierte un minutaje Podlove ('HH:MM:SS', 'MM:SS' o segundos) a segundos."""
    raw = str(value or "").strip().replace(",", ".")
    if not raw:
        return 0
    parts = raw.split(":")
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        return 0
    if not numbers:
        return 0
    total = 0.0
    for number in numbers:
        total = total * 60 + number
    return max(0, int(total))


def chapter_time_label(value: str) -> str:
    """Minutaje compacto para mostrar: 00:00, 06:50 o 1:32:25."""
    total = chapter_seconds(value)
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return str(hours) + ":" + f"{minutes:02d}" + ":" + f"{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def parse_chapters(item: ET.Element) -> list[dict]:
    """Lee los capítulos Podlove (psc:chapters) de un episodio del feed."""
    chapters: list[dict] = []
    for container in item:
        if container.tag != "{http://podlove.org/simple-chapters}chapters":
            continue
        for chapter in container:
            if local_name(chapter.tag) != "chapter":
                continue
            start = (chapter.get("start") or "").strip()
            title = (chapter.get("title") or "").strip()
            if not start or not title:
                continue
            entry = {"start": start, "title": title}
            href = (chapter.get("href") or "").strip()
            image = (chapter.get("image") or "").strip()
            if re.match(r"^https?://", href, re.IGNORECASE):
                entry["href"] = href
            if re.match(r"^https?://", image, re.IGNORECASE):
                entry["image"] = image
            chapters.append(entry)
    return chapters


# ---------------------------------------------------------------------------
# Feed
# ---------------------------------------------------------------------------

def parse_feed(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    episodes: list[dict] = []

    for item in root.iter():
        if local_name(item.tag) != "item":
            continue

        title = child_text(item, "title")
        link = child_text(item, "link")
        pub_date = child_text(item, "pubdate")
        duration = child_text(item, "duration") or "00:00"
        description = child_text(item, "description") or child_text(item, "encoded")

        image = child_attr(item, "image", "href")
        if not image:
            for child in item:
                if local_name(child.tag) == "image":
                    image = child_text(child, "url")
                    break

        audio = ""
        social_uri = ""
        for child in item:
            if local_name(child.tag) == "enclosure":
                audio = (child.get("url") or "").strip()
            elif local_name(child.tag) == "socialinteract":
                social_uri = (child.get("uri") or "").strip()

        try:
            iso_date = parsedate_to_datetime(pub_date).date().isoformat()
        except (TypeError, ValueError):
            iso_date = pub_date[:10]

        episodes.append(
            {
                "title": title,
                "link": link,
                "date": pub_date,
                "duration": duration,
                "image": image,
                "audio": audio,
                "socialUri": social_uri,
                "chapters": parse_chapters(item),
                "desc": description,
                "_iso": iso_date,
            }
        )

    return episodes


def episode_key(link: str, audio: str) -> str:
    """ID estable del episodio (el número de audio de iVoox)."""
    for value in (link, audio):
        match = re.search(r"(?:rf_|_mf_)(\d+)", value or "")
        if match:
            return match.group(1)
    return hashlib.sha1(((link or "") + "|" + (audio or "")).encode("utf-8")).hexdigest()[:12]


class _DescriptionHTMLParser(HTMLParser):
    """Reconstruye una descripción conservando solo etiquetas y enlaces seguros."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag not in ALLOWED_DESCRIPTION_TAGS:
            return
        if tag == "br":
            self.parts.append("<br>")
            return
        if tag == "a":
            href = ""
            for name, value in attrs:
                if name.lower() == "href":
                    href = (value or "").strip()
                    break
            if not re.match(r"^(?:https?://|mailto:)", href, re.IGNORECASE):
                return
            self.parts.append(
                '<a href="' + escape(href, quote=True) + '" target="_blank" rel="noopener">'
            )
            self.stack.append("a")
            return
        self.parts.append("<" + tag + ">")
        self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_DESCRIPTION_TAGS and tag.lower() in self.stack:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in VOID_DESCRIPTION_TAGS or tag not in ALLOWED_DESCRIPTION_TAGS:
            return
        if tag not in self.stack:
            return
        while self.stack:
            open_tag = self.stack.pop()
            self.parts.append("</" + open_tag + ">")
            if open_tag == tag:
                break

    def handle_data(self, data: str) -> None:
        if "a" in self.stack:
            self.parts.append(escape(data, quote=False))
            return

        last_idx = 0
        for match in URL_RE.finditer(data):
            start, end = match.span()
            if start > last_idx:
                self.parts.append(escape(data[last_idx:start], quote=False))

            url = match.group(0)
            trailing = ""
            while url and url[-1] in ".,;:?!)]":
                if url[-1] == ")" and "(" in url:
                    break
                trailing = url[-1] + trailing
                url = url[:-1]

            if url:
                self.parts.append(
                    '<a href="'
                    + escape(url, quote=True)
                    + '" target="_blank" rel="noopener">'
                    + escape(url, quote=False)
                    + "</a>"
                )
            if trailing:
                self.parts.append(escape(trailing, quote=False))

            last_idx = end - len(trailing)

        if last_idx < len(data):
            self.parts.append(escape(data[last_idx:], quote=False))

    def result(self) -> str:
        while self.stack:
            self.parts.append("</" + self.stack.pop() + ">")
        return "".join(self.parts)


def sanitize_description_html(raw: str) -> str:
    """Devuelve el HTML de la descripción sin imágenes ni contenido peligroso."""
    parser = _DescriptionHTMLParser()
    parser.feed(raw or "")
    parser.close()
    return parser.result()


def clean_description_html(raw: str) -> str:
    """Descripción completa en HTML, sin imágenes, promo ni autopromoción final."""
    html = sanitize_description_html(raw)
    html = html.replace("\r\n", "\n").replace("\r", "\n")
    html = PROMO_HTML_PREFIX.sub("", html)
    html = TELEGRAM_DESCRIPTION_BLOCK.sub("", html)
    html = strip_trailing_description_boilerplate(html)
    html = re.sub(r"^(?:\s|<br\s*/?>)+", "", html, flags=re.IGNORECASE)
    html = re.sub(r"(?:\s|<br\s*/?>)+$", "", html, flags=re.IGNORECASE)
    html = re.sub(r"(?:<br\s*/?>\s*){3,}", "<br><br>", html, flags=re.IGNORECASE)
    html = linkify_timestamp_lines(html)
    return html.strip()


def strip_trailing_description_boilerplate(html: str) -> str:
    """Elimina el bloque final de autopromoción (iVoox, redes y suscripción)."""
    previous = None
    while previous != html:
        previous = html
        html = TRAILING_DESCRIPTION_BOILERPLATE.sub("", html)
    return html


def timestamp_line_html(line: str) -> str:
    """Convierte una línea con minutaje en un control para saltar al audio."""
    match = DESCRIPTION_TIMESTAMP_RE.search(line)
    if not match:
        return line

    stamp = match.group(1)
    seconds = chapter_seconds(stamp)
    label = chapter_time_label(stamp)
    before = line[:match.start()]
    after = line[match.end():]
    text = plain_text_html(line)
    aria = "Escuchar desde " + label + (": " + text if text else "")
    role_attrs = "" if re.search(r"<a\b", line, re.IGNORECASE) else ' role="button" tabindex="0"'

    return (
        '<span class="ep-desc-line"'
        + role_attrs
        + ' data-desc-seek="'
        + str(seconds)
        + '" aria-label="'
        + attr(aria)
        + '">'
        + '<span class="ep-desc-line-text">'
        + before
        + '<span class="ep-desc-line-time"><i class="fa-solid fa-play" aria-hidden="true"></i>'
        + escape(label)
        + "</span>"
        + after
        + "</span>"
        + '<i class="fa-solid fa-headphones ep-desc-line-icon" aria-hidden="true"></i>'
        + "</span>"
    )


def linkify_timestamp_lines(html: str) -> str:
    """Hace clicables las líneas de la descripción que contienen un minutaje."""
    if not DESCRIPTION_TIMESTAMP_RE.search(html):
        return html

    result: list[str] = []
    for part in DESCRIPTION_LINE_BREAK_RE.split(html):
        if DESCRIPTION_LINE_BREAK_RE.fullmatch(part):
            result.append(part)
            continue
        if not DESCRIPTION_TIMESTAMP_RE.search(part):
            result.append(part)
            continue

        rendered: list[str] = []
        for line in part.split("\n"):
            if DESCRIPTION_TIMESTAMP_RE.search(line):
                rendered.append(timestamp_line_html(line.strip()))
            else:
                rendered.append(line)
        result.append("\n".join(rendered))

    cleaned = "".join(result)
    card_end = (
        r'(<i class="fa-solid fa-headphones ep-desc-line-icon" aria-hidden="true"></i></span>)'
    )
    card_start = r'(<span class="ep-desc-line")'
    # Las tarjetas ya son bloques: los <br> y saltos que las rodean solo añaden aire.
    cleaned = re.sub(card_end + r"(?:\s|<br\s*/?>)+", r"\1", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?:\s|<br\s*/?>)+" + card_start, r"\1", cleaned, flags=re.IGNORECASE)
    return cleaned


def plain_text_html(html: str) -> str:
    """Convierte HTML en texto plano de una sola línea (sin etiquetas)."""
    text = re.sub(r"<[^>]+>", " ", html or "")
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def summarize_html(html: str, limit: int = 190) -> str:
    """Convierte el HTML en texto plano y lo recorta con puntos suspensivos."""
    text = plain_text_html(html)

    if len(text) > limit:
        cut = text[:limit]
        last_space = cut.rfind(" ")
        if last_space > 0:
            cut = cut[:last_space]
        text = cut.rstrip(" .,-") + "…"

    return text


def classify(title: str) -> str:
    if re.match(r"^promo\b", title, re.IGNORECASE):
        return "promo"
    if not re.match(r"^PYM\b", title, re.IGNORECASE):
        return "colaboracion"
    # Solo es un especial si la palabra aparece con la E mayúscula. Así títulos
    # como "Todo es especial hoy" no se clasifican como especial por error.
    if re.search(r"\bEspecial\b", title):
        return "especial"
    # "Star Wars Special" también identifica a los especiales de Star Wars.
    if re.search(r"\bStar Wars Special\b", title):
        return "especial"
    return "programa"


def episode_number(title: str):
    match = re.match(r"^PYM\s+(\d+)", title, re.IGNORECASE)
    return int(match.group(1)) if match else None


def social_uri_for(episode: dict) -> str:
    """URL de conversación del episodio en X (feed o hashtag por número)."""
    uri = str(episode.get("socialUri") or "").strip()
    if uri:
        return uri
    number = episode.get("n")
    if number is not None:
        return "https://x.com/search?q=%23PYM" + str(number)
    return ""


# ---------------------------------------------------------------------------
# Slugs y URLs de las páginas de episodio
# ---------------------------------------------------------------------------

def slugify(text: str, limit: int = 90) -> str:
    """Convierte un título en un slug ASCII, estable y legible."""
    value = unescape(text or "")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")

    if len(value) > limit:
        value = value[:limit].rsplit("-", 1)[0].rstrip("-")

    return value


def build_slug(episode: dict) -> str:
    base = slugify(episode.get("title", ""))
    if not base:
        base = "episodio-" + str(episode.get("id", "x"))
    return base


def ensure_slugs(episodes: list[dict]) -> int:
    """Asigna un slug único y estable a cada episodio que aún no lo tenga.

    Primero se reservan todos los slugs existentes para no cambiar la URL de un
    episodio antiguo cuando uno nuevo genere el mismo slug.
    """
    used: set[str] = set()
    pending: list[dict] = []

    for episode in episodes:
        slug = str(episode.get("slug") or "").strip()
        if slug and slug not in used:
            used.add(slug)
        else:
            pending.append(episode)

    changed = 0
    for episode in pending:
        base = build_slug(episode)
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = base + "-" + str(suffix)
            suffix += 1

        episode["slug"] = candidate
        used.add(candidate)
        changed += 1

    return changed


def episode_url(episode: dict) -> str:
    return SITE_URL + "episodios/" + episode["slug"] + ".html"


def episode_path(episode: dict) -> Path:
    return EPISODES_DIR / (episode["slug"] + ".html")


def absolute_url(path: str) -> str:
    return SITE_URL + str(path or "").lstrip("/")


def iso_duration(value: str) -> str:
    """Convierte '01:24:12', '84:12' o '00:00' a formato ISO 8601 (PT1H24M12S)."""
    parts = [part.strip() for part in str(value or "").split(":")]
    if not parts or not all(part.isdigit() for part in parts if part):
        return ""
    try:
        numbers = [int(part) for part in parts if part != ""]
    except ValueError:
        return ""
    if not numbers:
        return ""
    while len(numbers) < 3:
        numbers.insert(0, 0)
    hours, minutes, seconds = numbers[-3:]
    return "PT" + str(hours) + "H" + str(minutes) + "M" + str(seconds) + "S"


def format_date_es(value: str) -> str:
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        return value or ""
    return str(parsed.day) + " de " + MONTHS_ES[parsed.month - 1] + " de " + str(parsed.year)


def podcast_episode_ld(episode: dict, url: str) -> dict:
    """Ficha mínima reutilizable para hasPart y para el ItemList del archivo."""
    item = {
        "@type": "PodcastEpisode",
        "@id": url + "#episode",
        "url": url,
        "name": episode.get("title", ""),
        "datePublished": episode.get("date", ""),
        "image": absolute_url(episode.get("img") or FALLBACK_IMG),
        "partOfSeries": {"@id": SITE_URL + "#podcast"},
    }
    if episode.get("n") is not None:
        item["episodeNumber"] = episode["n"]
    duration = iso_duration(episode.get("duration", ""))
    if duration:
        item["duration"] = duration
    return item


def archive_list_item(position: int, episode: dict) -> dict:
    url = episode_url(episode)
    return {
        "@type": "ListItem",
        "position": position,
        "url": url,
        "item": podcast_episode_ld(episode, url),
    }


def episode_badge(episode: dict) -> str:
    if episode.get("n") is not None:
        return "PYM " + str(episode["n"])
    if episode.get("type") == "promo":
        return "Promo"
    return "Colaboración" if episode.get("type") == "colaboracion" else "Especial"


def short_title(episode: dict) -> str:
    return re.sub(r"^PYM\s+\d+\.\s*", "", episode.get("title", ""))


def xml_text(value: str) -> str:
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def attr(value: str) -> str:
    return escape(str(value or ""), quote=True)


def json_ld(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return (
        '<script type="application/ld+json">\n'
        + payload
        + "\n  </script>"
    )


# ---------------------------------------------------------------------------
# Integración con Spotify (página pública y oEmbed oficial)
# ---------------------------------------------------------------------------

def load_spotify_cache() -> dict:
    """Carga el mapa título → URL de Spotify."""
    if not SPOTIFY_CACHE_FILE.exists():
        return {}

    try:
        data = json.loads(SPOTIFY_CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    if not isinstance(data, dict):
        return {}
    return {str(title): str(url or "") for title, url in data.items()}


def normalize_spotify_title(title: str) -> str:
    """Normaliza títulos para compararlos sin depender de mayúsculas o espacios."""
    value = unicodedata.normalize("NFKC", str(title or "")).casefold()
    return re.sub(r"\s+", " ", value).strip()


def spotify_titles_match(first: str, second: str) -> bool:
    """Compara títulos de forma tolerante a truncamientos y diferencias menores."""
    left = normalize_spotify_title(first)
    right = normalize_spotify_title(second)
    if left == right:
        return True
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    if len(shorter) < 25:
        return False
    return longer.startswith(shorter)


def program_number(title: str) -> str:
    """Número de programa de un título (PYM 63, PYM 4.1, ...)."""
    match = re.match(r"^\s*pym\s*(\d+(?:[.\-]\d+)?)", str(title or ""), re.IGNORECASE)
    return match.group(1) if match else ""


def fetch_spotify_bytes(url: str, accept: str = "*/*", timeout: int = 30) -> bytes:
    """Descarga una URL pública de Spotify usando la vista web móvil."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": SPOTIFY_USER_AGENT,
            "Accept": accept,
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


class SpotifyEpisodeParser(HTMLParser):
    """Extrae título e ID de los enlaces públicos /episode/ del HTML de Spotify."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.episodes: dict[str, str] = {}
        self._episode_id = ""
        self._title_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href") or ""
        match = re.search(r"/episode/([A-Za-z0-9]{22})(?:[/?#]|$)", href)
        if match:
            self._episode_id = match.group(1)
            self._title_parts = []

    def handle_data(self, data: str) -> None:
        if self._episode_id:
            self._title_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "a" or not self._episode_id:
            return

        title = " ".join("".join(self._title_parts).split())
        if title and self._episode_id not in self.episodes:
            self.episodes[self._episode_id] = title
        self._episode_id = ""
        self._title_parts = []


def discover_spotify_episodes() -> dict[str, str]:
    """Obtiene los episodios recientes de la página pública del programa."""
    raw = fetch_spotify_bytes(
        SPOTIFY_SHOW_URL,
        "text/html,application/xhtml+xml",
    )
    parser = SpotifyEpisodeParser()
    parser.feed(raw.decode("utf-8", errors="replace"))
    return {
        title: "https://open.spotify.com/episode/" + episode_id
        for episode_id, title in parser.episodes.items()
    }


def validate_spotify_episode(url: str, expected_title: str) -> bool:
    """Valida una URL mediante la API oficial oEmbed de Spotify.

    Se acepta el título exacto, uno truncado o uno renombrado que conserve el
    número de programa (PYM 62, PYM 4.1, ...).
    """
    query = urllib.parse.urlencode({"url": url})
    raw = fetch_spotify_bytes(
        SPOTIFY_OEEMBED_URL + "?" + query,
        "application/json",
    )
    data = json.loads(raw.decode("utf-8"))
    if data.get("provider_name") != "Spotify":
        return False

    title = data.get("title", "")
    if spotify_titles_match(title, expected_title):
        return True
    number = program_number(title)
    return bool(number) and number == program_number(expected_title)


def print_pending(prefix: str, titles: list[str], limit: int = 5) -> None:
    """Muestra los episodios pendientes, empezando por los más recientes."""
    if not titles:
        return
    for title in titles[:limit]:
        print(prefix + title[:90])
    if len(titles) > limit:
        print(prefix + "... y " + str(len(titles) - limit) + " más")


def refresh_spotify_cache(
    episodes: list[dict], dry_run: bool = False
) -> tuple[dict, int, list[str]]:
    """Actualiza la caché desde la página pública de Spotify y valida cada alta.

    Los episodios que Spotify todavía no ofrece se vuelven a comprobar en cada
    actualización, así que en cuanto se publican quedan enlazados.
    """
    cache = load_spotify_cache()
    original = dict(cache)
    episode_titles = [
        str(episode.get("title") or "").strip()
        for episode in episodes
        if str(episode.get("title") or "").strip()
    ]

    try:
        discovered = discover_spotify_episodes()
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        print("AVISO: no se pudo consultar la página pública de Spotify.")
        print("       Se conserva la caché actual. " + str(error))
        pending = [title for title in episode_titles if not cache.get(title)]
        return cache, 0, pending

    # Solo se acepta un título si la página pública lo ofrece de forma única.
    candidates: dict[str, list[str]] = {}
    for title, url in discovered.items():
        candidates.setdefault(normalize_spotify_title(title), []).append(url)

    updated = 0
    assigned: set[str] = {url for url in cache.values() if url}

    for title in episode_titles:
        normalized = normalize_spotify_title(title)
        urls = candidates.get(normalized, [])
        if len(urls) != 1:
            continue

        url = urls[0]
        if cache.get(title) == url:
            continue

        try:
            valid = validate_spotify_episode(url, title)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            valid = False
        if not valid:
            continue

        cache[title] = url
        assigned.add(url)
        updated += 1

    # Segunda pasada: títulos con diferencias menores o episodios renombrados.
    for title in episode_titles:
        if cache.get(title):
            continue
        normalized = normalize_spotify_title(title)
        if normalized in candidates:
            continue

        matches = [
            url
            for other, url in discovered.items()
            if url not in assigned and spotify_titles_match(title, other)
        ]
        if len(matches) != 1:
            number = program_number(title)
            matches = [
                url
                for other, url in discovered.items()
                if url not in assigned
                and number
                and program_number(other) == number
            ]
        if len(matches) != 1:
            continue

        url = matches[0]
        try:
            valid = validate_spotify_episode(url, title)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            valid = False
        if not valid:
            continue

        cache[title] = url
        assigned.add(url)
        updated += 1

    # Mantiene una entrada por episodio, también si Spotify todavía no lo ofrece.
    for title in episode_titles:
        cache.setdefault(title, "")

    ordered_cache: dict[str, str] = {}
    for episode in sorted(episodes, key=lambda item: item.get("date", ""), reverse=True):
        title = str(episode.get("title") or "").strip()
        if title:
            ordered_cache[title] = cache.get(title, "")
    for title, url in cache.items():
        ordered_cache.setdefault(title, url)

    if not dry_run and ordered_cache != original:
        SPOTIFY_CACHE_FILE.write_text(
            json.dumps(ordered_cache, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    pending = [title for title in episode_titles if not cache.get(title)]
    return ordered_cache, updated, pending


def get_spotify_episode_url(episode: dict, cache: dict) -> str:
    """Obtiene la URL de Spotify para el episodio desde la caché local."""
    title = episode.get("title", "")
    if not title:
        return ""

    url = cache.get(title, "")
    if url:
        return url

    normalized = normalize_spotify_title(title)
    for cached_title, cached_url in cache.items():
        if cached_url and normalize_spotify_title(cached_title) == normalized:
            return cached_url
    return ""


# ---------------------------------------------------------------------------
# Transcripciones
# ---------------------------------------------------------------------------

_TRANSCRIPT_INDEX: dict[str, str] | None = None
_TRANSCRIPT_ERRORS: list[str] = []
_TRANSCRIPT_MISSING: dict[str, str] | None = None


def load_missing_transcripts() -> dict[str, str]:
    """Episodios sin transcripción y fecha de la última comprobación."""
    global _TRANSCRIPT_MISSING
    if _TRANSCRIPT_MISSING is None:
        _TRANSCRIPT_MISSING = {}
        try:
            data = json.loads(
                TRANSCRIPT_MISSING_FILE.read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            data = {}
        if isinstance(data, dict):
            _TRANSCRIPT_MISSING = {
                str(key): str(value) for key, value in data.items()
            }
    return _TRANSCRIPT_MISSING


def save_missing_transcripts() -> None:
    missing = load_missing_transcripts()
    if not missing:
        return
    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    TRANSCRIPT_MISSING_FILE.write_text(
        json.dumps(missing, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def episode_is_recent(episode: dict, days: int) -> bool:
    """True si el episodio es lo bastante nuevo como para reintentarlo siempre."""
    raw = str(episode.get("date") or "").strip()[:10]
    try:
        published = date.fromisoformat(raw)
    except ValueError:
        return True
    return (date.today() - published).days <= days


def transcript_is_missing(audio_id: str, episode: dict) -> bool:
    """True si ya se comprobó que no hay transcripción y toca volver a mirar.

    Los episodios recientes se vuelven a comprobar en cada actualización: el
    servicio puede publicar la transcripción días después de salir el episodio.
    """
    if episode_is_recent(episode, TRANSCRIPT_RECENT_DAYS):
        return False
    checked = load_missing_transcripts().get(audio_id)
    if not checked:
        return False
    try:
        last = date.fromisoformat(checked)
    except ValueError:
        return False
    return (date.today() - last).days < TRANSCRIPT_RECHECK_DAYS


def clean_transcript_text(text: str) -> str:
    """Normaliza espacios de una línea de transcripción sin tocar el contenido."""
    return re.sub(r"\s+", " ", unescape(text or "").replace("\u00a0", " ")).strip()


def srt_timestamp(seconds: float) -> str:
    total = max(0, int(round(float(seconds) * 1000)))
    hours, total = divmod(total, 3_600_000)
    minutes, total = divmod(total, 60_000)
    secs, millis = divmod(total, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def parse_srt(raw: str) -> list[dict]:
    """Devuelve las cues de un SRT con su texto y sus tiempos en segundos."""
    cues: list[dict] = []
    normalized = (
        (raw or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    )
    for block in re.split(r"\n\s*\n", normalized):
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        time_index = next(
            (index for index, line in enumerate(lines) if "-->" in line), None
        )
        if time_index is None:
            continue
        match = re.search(
            r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
            r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})",
            lines[time_index],
        )
        if not match:
            continue
        parts = [int(value) for value in match.groups()]
        start = parts[0] * 3600 + parts[1] * 60 + parts[2] + parts[3] / 1000
        end = parts[4] * 3600 + parts[5] * 60 + parts[6] + parts[7] / 1000
        text = clean_transcript_text(" ".join(lines[time_index + 1:]))
        if text:
            cues.append({"start": start, "end": end, "text": text})
    return cues


def build_srt(segments: list[dict]) -> str:
    """Convierte los segmentos de PodTranscript en un SRT estándar."""
    blocks: list[str] = []
    for segment in segments:
        text = clean_transcript_text(str(segment.get("text") or ""))
        if not text:
            continue
        start = float(segment.get("start") or 0)
        end = max(start, float(segment.get("end") or start))
        blocks.append(
            f"{len(blocks) + 1}\n{srt_timestamp(start)} --> {srt_timestamp(end)}\n{text}"
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def read_transcript_file(path: Path, audio_id: str) -> dict | None:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        return None

    cues = parse_srt(raw)
    if not cues:
        return None
    return {
        "id": audio_id,
        "cues": cues,
        "text": " ".join(cue["text"] for cue in cues),
    }


def fetch_pod_transcript_json(url: str, timeout: int) -> dict:
    """Consulta la API de PodTranscript con las cabeceras que espera."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Referer": "https://www.pod-transcript.com/",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def pod_transcript_index() -> dict[str, str]:
    """Mapa ID de iVoox → GUID de episodio en PodTranscript."""
    global _TRANSCRIPT_INDEX
    if _TRANSCRIPT_INDEX is not None:
        return _TRANSCRIPT_INDEX

    _TRANSCRIPT_INDEX = {}
    try:
        payload = fetch_pod_transcript_json(
            POD_TRANSCRIPT_API + "/episodes?limit=200", timeout=30
        )
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        print("AVISO: no se pudo consultar el catálogo de PodTranscript.")
        print("       " + str(error))
        return _TRANSCRIPT_INDEX

    for item in payload.get("results") or []:
        guid = str(item.get("episodeGuid") or "")
        match = re.search(r"ivoox\.com/(\d+)/?$", guid)
        if match:
            _TRANSCRIPT_INDEX[match.group(1)] = guid
    return _TRANSCRIPT_INDEX


def fetch_pod_transcript(guid: str) -> list[dict]:
    """Descarga los segmentos con tiempos de un episodio en PodTranscript."""
    url = (
        POD_TRANSCRIPT_API
        + "/transcript?episodeGuid="
        + urllib.parse.quote(guid, safe="")
    )
    payload = fetch_pod_transcript_json(url, timeout=60)
    if not payload.get("found"):
        return []
    return list(payload.get("segments") or [])


def transcript_file_path(audio_id: str) -> Path:
    return TRANSCRIPTS_DIR / (audio_id + ".srt")


def load_transcript(
    audio_id: str, episode: dict, allow_fetch: bool = True
) -> dict | None:
    """Devuelve la transcripción del episodio y la guarda como SRT si falta."""
    path = transcript_file_path(audio_id)
    transcript = read_transcript_file(path, audio_id)
    if transcript:
        load_missing_transcripts().pop(audio_id, None)
        return transcript

    if not allow_fetch or not audio_id.isdigit():
        return None

    # Los episodios antiguos sin transcripción solo se vuelven a mirar cada
    # TRANSCRIPT_RECHECK_DAYS días; los recientes, en cada actualización.
    if transcript_is_missing(audio_id, episode):
        return None

    # Si PodTranscript no responde, no bloqueamos la actualización con esperas.
    if len(_TRANSCRIPT_ERRORS) >= 3:
        return None

    guid = pod_transcript_index().get(audio_id)
    if not guid:
        load_missing_transcripts()[audio_id] = date.today().isoformat()
        return None

    try:
        segments = fetch_pod_transcript(guid)
    except urllib.error.HTTPError as error:
        if error.code in (400, 404):
            segments = []
        else:
            _TRANSCRIPT_ERRORS.append(audio_id + ": " + str(error))
            return None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        _TRANSCRIPT_ERRORS.append(audio_id + ": " + str(error))
        return None

    content = build_srt(segments)
    if not content:
        load_missing_transcripts()[audio_id] = date.today().isoformat()
        return None

    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    load_missing_transcripts().pop(audio_id, None)
    transcript = read_transcript_file(path, audio_id)
    if transcript:
        transcript["new"] = True
    return transcript


def add_transcript_to_pre_feedburner(audio_id: str, dry_run: bool = False) -> bool:
    """Añade el podcast:transcript del episodio a pre-feedburner.xml si falta."""
    if not audio_id.isdigit() or not PRE_FEEDBURNER_XML.exists():
        return False

    original = PRE_FEEDBURNER_XML.read_bytes().decode("utf-8")
    salto = "\r\n" if "\r\n" in original else "\n"
    contenido = original.replace("\r\n", "\n")

    for match in re.finditer(r"<item\b.*?</item>", contenido, re.DOTALL):
        bloque = match.group(0)
        en_guid = "ivoox.com/" + audio_id + "<" in bloque
        en_enlace = re.search(r"(?:rf_|mf_)" + re.escape(audio_id) + r"(?!\d)", bloque)
        if not (en_guid or en_enlace):
            continue
        if "<podcast:transcript" in bloque:
            return False

        cierre = bloque.rfind("</item>")
        if cierre == -1:
            return False
        etiqueta = (
            '\t<podcast:transcript url="https://www.peskitoymedio.es/transcripciones/'
            + audio_id
            + '.srt" type="application/x-subrip" rel="captions" language="es"/>'
        )
        nuevo_bloque = bloque[:cierre] + etiqueta + "\n" + bloque[cierre:]
        actualizado = contenido[: match.start()] + nuevo_bloque + contenido[match.end() :]
        if salto == "\r\n":
            actualizado = actualizado.replace("\n", "\r\n")
        datos = actualizado.encode("utf-8")
        if datos == PRE_FEEDBURNER_XML.read_bytes():
            return False
        if not dry_run:
            PRE_FEEDBURNER_XML.write_bytes(datos)
        return True
    return False


def prepare_transcripts(episodes: list[dict], dry_run: bool = False) -> dict[str, dict]:
    """Carga o descarga las transcripciones y devuelve un mapa por ID de iVoox."""
    transcripts: dict[str, dict] = {}
    downloaded = 0
    pre_feed_updated = 0
    pending: list[str] = []

    for episode in episodes:
        audio_id = episode_key(episode.get("link", ""), episode.get("audio", ""))
        if not audio_id.isdigit():
            continue
        transcript = load_transcript(audio_id, episode, allow_fetch=not dry_run)
        if not transcript:
            pending.append(str(episode.get("title") or audio_id))
            continue
        transcripts[audio_id] = transcript
        if transcript.get("new"):
            downloaded += 1
        if add_transcript_to_pre_feedburner(audio_id, dry_run=dry_run):
            pre_feed_updated += 1

    total = len(episodes)
    available = len(transcripts)
    print(
        "Transcripciones: "
        + str(available)
        + "/"
        + str(total)
        + " ("
        + str(downloaded)
        + " descargadas ahora)"
    )
    if total > available:
        print("Episodios sin transcripción: " + str(total - available))
        print_pending("  · ", pending)
    if pre_feed_updated:
        accion = "que se añadirían" if dry_run else "añadidas"
        print("Etiquetas de transcripción " + accion + " a pre-feedburner: " + str(pre_feed_updated))
    if _TRANSCRIPT_ERRORS:
        print(
            "Avisos al descargar transcripciones: "
            + str(len(_TRANSCRIPT_ERRORS))
        )
    if not dry_run:
        save_missing_transcripts()

    return transcripts


def transcript_time_label(seconds: float) -> str:
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def transcript_paragraphs(cues: list[dict], limit: int = 700) -> list[dict]:
    """Agrupa las cues del SRT en párrafos legibles con su minuto de inicio."""
    paragraphs: list[dict] = []
    parts: list[str] = []
    size = 0
    start = 0.0

    for cue in cues:
        if not parts:
            start = float(cue["start"])
        parts.append(cue["text"])
        size += len(cue["text"]) + 1
        if size >= limit:
            paragraphs.append({"start": start, "text": " ".join(parts)})
            parts = []
            size = 0
    if parts:
        paragraphs.append({"start": start, "text": " ".join(parts)})
    return paragraphs


def transcript_paragraphs_html(cues: list[dict]) -> str:
    items: list[str] = []
    for paragraph in transcript_paragraphs(cues):
        label = transcript_time_label(paragraph["start"])
        items.append(
            '            <p class="ep-transcript-seg" role="button" tabindex="0"'
            ' data-desc-seek="'
            + f"{paragraph['start']:.1f}"
            + '"><span class="sr-only">Escuchar desde </span>'
            + '<span class="ep-transcript-time">'
            + '<i class="fa-solid fa-play" aria-hidden="true"></i> '
            + escape(label)
            + "</span>"
            + '<span class="ep-transcript-text">'
            + escape(paragraph["text"])
            + "</span>"
            + "</p>"
        )
    return "\n".join(items)


def transcript_html(transcript: dict | None) -> str:
    if not transcript:
        return ""

    body = transcript_paragraphs_html(transcript.get("cues") or [])

    return f"""    <section class="ep-transcript-section" id="transcripcion" aria-labelledby="transcript-title">
      <div class="container">
        <div class="ep-transcript-card">
          <div class="ep-transcript-head reveal">
            <div>
              <span class="section-kicker">Transcripción</span>
              <h2 id="transcript-title">Este Peskito, por <span class="marker marker--yellow">escrito</span></h2>
            </div>
          </div>
          <div class="ep-transcript-search">
            <label class="sr-only" for="transcript-search">Buscar en la transcripción</label>
            <i class="fa-solid fa-magnifying-glass" aria-hidden="true"></i>
            <input type="search" id="transcript-search" data-transcript-search placeholder="Buscar en la transcripción…" autocomplete="off" spellcheck="false">
          </div>
          <p class="ep-transcript-status" data-transcript-search-status role="status" aria-live="polite"></p>
          <p class="ep-transcript-note">Transcripción completa generada automáticamente a partir del audio. Puede contener errores.</p>
          <details class="ep-transcript">
            <summary>Leer la transcripción <i class="fa-solid fa-chevron-down" aria-hidden="true"></i></summary>
            <div class="ep-transcript-body">
{body}
            </div>
          </details>
        </div>
      </div>
    </section>

"""


# ---------------------------------------------------------------------------
# Datos actuales
# ---------------------------------------------------------------------------

def load_existing() -> list[dict]:
    if not EPISODES_JS.exists():
        return []

    text = EPISODES_JS.read_text(encoding="utf-8-sig")
    match = re.search(r"const\s+EPISODES\s*=\s*(\[.*\])\s*;", text, re.DOTALL)
    if not match:
        raise RuntimeError(
            "No se pudo leer js/episodes.js. ¿Se ha modificado su estructura?"
        )
    return json.loads(match.group(1))


def write_episodes(episodes: list[dict]) -> None:
    clean = []
    for episode in episodes:
        clean.append(
            {
                "id": episode["id"],
                "n": episode["n"],
                "type": episode["type"],
                "title": episode["title"],
                "date": episode["date"],
                "duration": episode["duration"],
                "link": episode["link"],
                "img": episode["img"],
                "audio": episode["audio"],
                "socialUri": episode.get("socialUri", ""),
                "chapters": episode.get("chapters", []),
                "desc": episode["desc"],
                "descHtml": episode.get("descHtml", ""),
                "slug": episode.get("slug", ""),
            }
        )

    body = json.dumps(clean, ensure_ascii=False, indent=4)
    EPISODES_JS.write_text(
        "/* Datos reales generados desde el feed oficial de Peskito y Medio (iVoox) */\n"
        "const EPISODES = " + body + ";\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Sitemap
# ---------------------------------------------------------------------------

def latest_episode_date(episodes: list[dict]) -> str:
    """Fecha ISO del episodio más reciente."""
    dates = [
        episode.get("date", "")
        for episode in episodes
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", episode.get("date", ""))
    ]
    return max(dates) if dates else ""


def file_lastmod(path: Path, changed: bool = False) -> str:
    """Fecha ISO del último cambio real del archivo.

    En GitHub Actions, ``actions/checkout`` asigna la hora del checkout a todos
    los ficheros, así que el ``mtime`` no es fiable: se prefiere la fecha del
    último commit que modificó el archivo. Si el propio script acaba de
    reescribirlo, se usa la fecha de hoy.
    """
    if changed:
        return date.today().isoformat()
    try:
        relative = path.relative_to(ROOT).as_posix()
        result = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", relative],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        committed = result.stdout.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", committed):
            return committed
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        return date.fromtimestamp(path.stat().st_mtime).isoformat()
    except OSError:
        return ""


def game_lastmod() -> str:
    """Fecha de modificación del juego (HTML + imagen OG) para el sitemap."""
    return max(
        (file_lastmod(GAME_BSOS_DIR / name) for name in ("index.html", "og-image.png")),
        default="",
    )


def ranking_lastmod() -> str:
    """Fecha de modificación de la página del ranking para el sitemap."""
    return file_lastmod(GAME_BSOS_DIR / "ranking.html")


def check_game_assets() -> None:
    """Avisa si faltan la imagen social o el 404 además de los assets del juego."""
    for name in ("img/og-default.jpg", "404.html"):
        path = ROOT / name
        if not path.is_file():
            print("AVISO: falta el archivo del sitio: " + name)
    for name in ("index.html", "og-image.png", "ranking.html", "sw.js"):
        path = GAME_BSOS_DIR / name
        if not path.is_file():
            print("AVISO: falta el archivo del juego de BSOs: " + path.relative_to(ROOT).as_posix())


def build_sitemap(
    episodes: list[dict],
    lastmod: str,
    changed_urls: set[str] | None = None,
) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    changed_urls = changed_urls or set()

    def add(location: str, modified: str, changefreq: str, priority: str) -> None:
        lines.extend(
            [
                "  <url>",
                "    <loc>" + xml_text(location) + "</loc>",
                "    <lastmod>" + xml_text(modified) + "</lastmod>",
                "    <changefreq>" + changefreq + "</changefreq>",
                "    <priority>" + priority + "</priority>",
                "  </url>",
            ]
        )

    def modified(path: Path, url: str, fallback: str = "") -> str:
        return file_lastmod(path, url in changed_urls) or fallback or lastmod

    add(SITE_URL, modified(INDEX_HTML, SITE_URL), "weekly", "1.0")
    add(
        SITE_URL + "episodios/",
        modified(EPISODES_DIR / "index.html", SITE_URL + "episodios/"),
        "weekly",
        "0.8",
    )
    if GAME_BSOS_DIR.is_dir():
        add(GAME_BSOS_URL, game_lastmod() or lastmod, "monthly", "0.7")
        if (GAME_BSOS_DIR / "ranking.html").is_file():
            add(GAME_RANKING_URL, ranking_lastmod() or lastmod, "weekly", "0.6")
    for spec in HUB_SPECS:
        topic_url = hub_url(spec)
        add(topic_url, modified(hub_path(spec), topic_url), "monthly", "0.7")
    for episode in episodes:
        if not episode.get("slug"):
            continue
        url = episode_url(episode)
        add(
            url,
            modified(episode_path(episode), url, episode.get("date") or ""),
            "monthly",
            "0.6",
        )

    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def sync_sitemap(
    episodes: list[dict],
    changed_urls: set[str] | None = None,
    dry_run: bool = False,
) -> None:
    lastmod = latest_episode_date(episodes)
    if not lastmod:
        return

    new = build_sitemap(episodes, lastmod, changed_urls)
    old = SITEMAP_XML.read_text(encoding="utf-8") if SITEMAP_XML.exists() else ""

    if new == old:
        return
    if not dry_run:
        try:
            SITEMAP_XML.write_text(new, encoding="utf-8")
        except OSError as error:
            print("AVISO: no se pudo actualizar sitemap.xml.")
            print("  " + str(error))
            return

    if dry_run:
        print("Sitemap que se actualizaría: " + str(new.count("<url>")) + " URLs")
    else:
        print("Sitemap actualizado: " + str(new.count("<url>")) + " URLs")


# ---------------------------------------------------------------------------
# Páginas de episodio y archivo
# ---------------------------------------------------------------------------

def write_if_changed(path: Path, content: str, dry_run: bool = False) -> bool:
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == content:
        return False
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return True


def cover_url(episode: dict, prefix: str) -> str:
    image = str(episode.get("img") or FALLBACK_IMG).lstrip("/")
    return prefix + image


def cover_source(episode: dict, prefix: str) -> str:
    """Ruta de la portada para <img>: WebP si ya existe, JPEG si no."""
    image = str(episode.get("img") or FALLBACK_IMG).lstrip("/")
    webp = Path(image).with_suffix(".webp")
    if (ROOT / webp).is_file():
        return prefix + webp.as_posix()
    return cover_url(episode, prefix)


def _clean_description_text(text: str) -> str:
    """Quita minutajes, URLs y relleno de las notas del episodio."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    # URLs sueltas o entre paréntesis.
    text = re.sub(r"\s*\(\s*https?://[^)]*\)", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"https?://\S+", " ", text, flags=re.IGNORECASE)
    text = re.sub(
        r"^\s*(?:vamos con el men[uú] del d[ií]a|men[uú] del d[ií]a)\s*:?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(?:en )?el men[uú] del d[ií]a hay\s*:?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(?:en )?el men[uú] de hoy\s*:?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    # Minutajes sueltos ("00:00 - ") que hayan quedado en el texto.
    text = re.sub(
        r"(?<![\d:])\d{1,2}:\d{2}(?::\d{2})?(?![\d:])\s*[-–—]?\s*",
        "",
        text,
    )
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip(" .-–—·")


def _trim_description(text: str, limit: int = 158) -> str:
    """Recorta en límite de frase o de cláusula, sin cortes a media palabra."""
    if len(text) <= limit:
        return text
    window = text[:limit]
    cut = max(window.rfind(". "), window.rfind("! "), window.rfind("? "))
    if cut >= 85:
        return window[: cut + 1].strip()
    clause = max(window.rfind(": "), window.rfind("; "), window.rfind(" · "))
    if clause >= 85:
        return window[:clause].rstrip(" :;·") + "."
    last_space = window.rfind(" ")
    if last_space > 0:
        window = window[:last_space]
    return window.rstrip(" .,-–—:;") + "…"


def meta_description(episode: dict, limit: int = 158) -> str:
    """Resumen natural para meta description, sin menús de capítulos ni cortes raros."""
    html = str(episode.get("descHtml") or "")
    # Fuera las tarjetas de capítulos (span.ep-desc-line) completas.
    prose = re.sub(
        r'<span class="ep-desc-line".*?ep-desc-line-icon[^>]*>\s*</i>\s*</span>',
        " ",
        html,
        flags=re.DOTALL,
    )
    text = _clean_description_text(plain_text_html(prose))
    if len(text) < 80:
        text = _clean_description_text(plain_text_html(html))
    if len(text) < 80:
        fallback = "Escucha " + str(episode.get("title") or "").strip()
        fallback += " en Peskito y Medio, el podcast friki en español."
        return _trim_description(fallback, limit)
    return _trim_description(text, limit)


def seo_title(episode: dict, limit: int = 68) -> str:
    """Título de pestaña: conserva el título completo del H1 y solo añade la
    marca cuando cabe. Las keywords de producto no se recortan nunca."""
    title = re.sub(r"\s+", " ", str(episode.get("title") or "")).strip()
    brand = " · Peskito y Medio"
    if not title:
        return "Peskito y Medio"
    if len(title) + len(brand) <= limit:
        return title + brand
    return title


def social_title(episode: dict, limit: int = 68) -> str:
    """Título corto solo para tarjetas sociales: recorta por segmentos."""
    title = re.sub(r"\s+", " ", str(episode.get("title") or "")).strip()
    if not title:
        return "Peskito y Medio"
    if len(title) <= limit:
        return title
    parts = re.split(r"\s+[-–—/|]\s+", title)
    head = parts[0]
    for part in parts[1:]:
        candidate = head + " - " + part
        if len(candidate) > limit:
            break
        head = candidate
    if len(head) >= 30:
        return head
    cut = title[:limit]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" .,-–—:;|")


def asset_url(page_dir: Path, ref: str) -> str:
    """Añade ``?v=<hash>`` a una referencia local a CSS o JS.

    Evita que el navegador sirva una versión antigua cacheada tras un cambio
    de estilos o scripts. El hash solo cambia cuando cambia el archivo.

    Se calcula sobre el contenido con saltos de línea normalizados a ``\\n``:
    Windows guarda los ficheros en CRLF y el runner de GitHub en LF, así que
    hashear los bytes crudos producía un hash distinto en cada plataforma y
    reescribía todas las páginas en cada ejecución del actualizador.
    """
    if ref.startswith(("http://", "https://", "//", "data:")):
        return ref
    clean = ref.split("?")[0]
    base = ROOT if clean.startswith("/") else page_dir
    try:
        data = (base / clean.lstrip("/")).resolve().read_bytes()
    except OSError:
        return ref
    digest = hashlib.sha1(data.replace(b"\r\n", b"\n")).hexdigest()[:8]
    return clean + "?v=" + digest


def stamp_static_assets(dry_run: bool = False) -> int:
    """Versiona las referencias a CSS/JS de las páginas HTML estáticas."""
    pattern = re.compile(
        r'(?P<attr>href|src)="(?P<ref>(?:/|(?:\.\./)+|\./)?(?:css|js)/[^"?#]+)'
        r'(?:\?v=[0-9a-f]+)?"'
    )
    updated = 0
    for relative in (
        "index.html",
        "404.html",
        "privacidad.html",
        "juegos/juegobsos/index.html",
        "juegos/juegobsos/ranking.html",
    ):
        path = ROOT / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")

        def replace(match: re.Match, page_dir: Path = path.parent) -> str:
            return (
                match.group("attr")
                + '="'
                + asset_url(page_dir, match.group("ref"))
                + '"'
            )

        stamped = pattern.sub(replace, text)
        if stamped != text and write_if_changed(path, stamped, dry_run):
            updated += 1
    return updated


def site_header(prefix: str, cta_html: str, active: str = "") -> str:
    home = prefix or "./"

    def nav_link(label: str, href: str, key: str) -> str:
        current = ' class="is-active" aria-current="page"' if key == active else ""
        return f'<a href="{prefix}{href}"{current}>{label}</a>'

    nav_links = "\n".join(
        "        " + nav_link(label, href, key)
        for label, href, key in (
            ("El podcast", "#sobre", "podcast"),
            ("Presentación", "#presentacion", "presentacion"),
            ("Últimos episodios", "#episodios", "ultimos"),
            ("Todos los episodios", "episodios/", "todos"),
            ("Equipo", "#equipo", "equipo"),
            ("Reconocimientos", "#reconocimientos", "reconocimientos"),
            ("Juego BSOs", "juegos/juegobsos/", "juego"),
            ("Escúchanos", "#escuchanos", "escuchanos"),
        )
    )

    return f"""  <header class="site-header" id="site-header">
    <div class="container nav-inner">
      <a class="brand" href="{home}" aria-label="Peskito y Medio, ir al inicio">
        <span class="brand-badge"><img src="{prefix}img/logo-badge.webp" alt="Logo de Peskito y Medio" width="46" height="46"></span>
        <span class="brand-text">
          <span class="brand-name">Peskito</span>
          <span class="brand-sub">y Medio</span>
        </span>
      </a>

      <nav class="nav" id="nav" aria-label="Navegación principal">
{nav_links}
      </nav>

      {cta_html}

      <button class="nav-toggle" id="nav-toggle" type="button" aria-expanded="false" aria-controls="nav" aria-label="Abrir menú">
        <span></span><span></span><span></span>
      </button>
    </div>
  </header>"""


def site_footer(prefix: str) -> str:
    year = str(date.today().year)
    home = prefix or "./"
    return f"""  <footer class="site-footer">
    <div class="container footer-grid">
      <div class="footer-brand">
        <a class="brand brand--footer" href="{home}" aria-label="Peskito y Medio, ir al inicio">
          <span class="brand-badge"><img src="{prefix}img/logo-badge.webp" alt="Logo de Peskito y Medio" width="46" height="46"></span>
          <span class="brand-text">
            <span class="brand-name">Peskito</span>
            <span class="brand-sub">y Medio</span>
          </span>
        </a>
        <p>Tu podcast friki. Series, cómics, juegos de mesa, doramas, bandas sonoras y muchas risas entre amig@s.</p>
        <div class="footer-social" aria-label="Redes sociales">
          <a href="https://www.instagram.com/peskitoymedio" target="_blank" rel="noopener" aria-label="Instagram"><i class="fa-brands fa-instagram" aria-hidden="true"></i></a>
          <a href="https://x.com/peskito3" target="_blank" rel="noopener" aria-label="X / Twitter"><i class="fa-brands fa-x-twitter" aria-hidden="true"></i></a>
          <a href="https://facebook.com/PeskitoYMedio" target="_blank" rel="noopener" aria-label="Facebook"><i class="fa-brands fa-facebook-f" aria-hidden="true"></i></a>
          <a href="https://mastodon.social/@PeskitoyMedio" target="_blank" rel="noopener" aria-label="Mastodon"><i class="fa-brands fa-mastodon" aria-hidden="true"></i></a>
          <a href="https://vm.tiktok.com/ZMFQnXacU/" target="_blank" rel="noopener" aria-label="TikTok"><i class="fa-brands fa-tiktok" aria-hidden="true"></i></a>
          <a href="https://t.me/peskiters3" target="_blank" rel="noopener" aria-label="Telegram"><i class="fa-brands fa-telegram" aria-hidden="true"></i></a>
        </div>
      </div>

      <div class="footer-col">
        <h3>Explora</h3>
        <a href="{prefix}#sobre">El podcast</a>
        <a href="{prefix}#presentacion">Presentación</a>
        <a href="{prefix}episodios/">Todos los episodios</a>
        <a href="{prefix}#equipo">Equipo</a>
        <a href="{prefix}#reconocimientos">Reconocimientos</a>
        <a href="{prefix}juegos/juegobsos/">Juego BSOs</a>
        <a href="{prefix}#escuchanos">Escúchanos</a>
      </div>

      <div class="footer-col">
        <h3>Escúchanos</h3>
        <a href="https://www.ivoox.com/podcast-peskito-medio-tu-podcast-friki_sq_f1661614_1.html" target="_blank" rel="noopener">iVoox</a>
        <a href="https://open.spotify.com/show/3dxYih3F7UfO4Oeser3W0I" target="_blank" rel="noopener">Spotify</a>
        <a href="https://itunes.apple.com/es/podcast/peskito-y-medio/id1453280178" target="_blank" rel="noopener">Apple Podcasts</a>
        <a href="https://youtube.com/channel/UCXAHPVKfZA6GyViUag-nBgw" target="_blank" rel="noopener">YouTube</a>
        <a href="https://feeds.feedburner.com/PeskitoYMedio" target="_blank" rel="noopener">RSS</a>
      </div>

      <div class="footer-col">
        <h3>Contacto</h3>
        <a href="mailto:peskitoymedio@gmail.com">peskitoymedio@gmail.com</a>
        <a href="https://t.me/peskiters3" target="_blank" rel="noopener">Grupo de peskiters</a>
        <a href="https://x.com/peskito3" target="_blank" rel="noopener">@peskito3</a>
        <a href="https://t.me/frikinews" target="_blank" rel="noopener">Canal de noticias frikis en Telegram</a>
      </div>
    </div>

{hub_footer_topics(prefix)}

    <div class="container footer-bottom">
      <p>© <span id="year">{year}</span> Peskito y Medio · Tu Podcast Friki. Hecho con ukelele, risas y mucho cariño.</p>
      <p class="footer-credits">Datos y portadas: <a href="https://www.ivoox.com/podcast-peskito-medio-tu-podcast-friki_sq_f1661614_1.html" target="_blank" rel="noopener">iVoox</a> · Web estática hecha por un peskito. · <a href="{prefix}privacidad.html">Política de privacidad</a></p>
    </div>
  </footer>"""


def topbar(prefix: str, latest: dict | None, current: bool = False) -> str:
    if current:
        link = prefix + "#episodios"
        label = "Peskito y Medio"
        detail = "Tu podcast friki"
    elif latest:
        link = prefix + "episodios/" + latest["slug"] + ".html"
        label = "Último programa:"
        detail = episode_badge(latest) + " · " + short_title(latest)
    else:
        link = prefix + "#episodios"
        label = "Peskito y Medio"
        detail = "Tu podcast friki"

    return f"""  <div class="topbar">
    <div class="container topbar-inner">
      <a class="topbar-item topbar-latest" href="{attr(link)}">
        <span class="topbar-dot" aria-hidden="true"></span>
        <span class="topbar-latest-label">{escape(label)}</span>
        <strong>{escape(detail)}</strong>
      </a>
    </div>
  </div>"""


def player_html(episode: dict) -> str:
    audio = str(episode.get("audio") or "")
    subtitle = (
        "Peskito y Medio · "
        + TYPE_LABEL.get(episode.get("type", ""), "Episodio")
        + " · "
        + str(episode.get("duration") or "")
    )
    return f"""  <div class="mini-player" id="player" aria-hidden="true"
       data-audio="{attr(audio)}"
       data-title="{attr(episode.get('title', ''))}"
       data-image="{attr(cover_source(episode, '../'))}"
       data-subtitle="{attr(subtitle)}"
       data-cover-alt="{attr('Portada de ' + episode.get('title', ''))}">
    <div class="player-inner">
      <img class="player-cover" id="player-cover" src="{cover_source(episode, '../')}" alt="{attr('Portada de ' + episode.get('title', ''))}" width="56" height="56">
      <div class="player-info">
        <strong class="player-title" id="player-title">{escape(episode.get('title', ''))}</strong>
        <span class="player-sub" id="player-sub">{escape(subtitle)}</span>
      </div>
      <div class="player-progress-wrap">
        <input class="player-progress" id="player-progress" type="range" min="0" max="100" step="0.1" value="0" aria-label="Progreso del episodio">
        <div class="player-time">
          <span id="player-current">0:00</span>
          <span id="player-duration">{escape(episode.get('duration', '0:00'))}</span>
        </div>
      </div>
      <button class="player-btn" id="player-toggle" type="button" aria-label="Reproducir o pausar">
        <i class="fa-solid fa-play" aria-hidden="true"></i>
      </button>
      <button class="player-close" id="player-close" type="button" aria-label="Cerrar reproductor">
        <i class="fa-solid fa-xmark" aria-hidden="true"></i>
      </button>
      <audio id="audio" preload="metadata" src="{attr(audio)}"></audio>
    </div>
  </div>"""


def episode_card(
    episode: dict,
    index: int = 0,
    with_search_text: bool = False,
    prefix: str = "../",
    link_prefix: str = "",
    note: str = "",
) -> str:
    title = escape(episode.get("title", ""), quote=True)
    link = link_prefix + episode["slug"] + ".html"
    badge = escape(episode_badge(episode))
    type_name = episode.get("type", "programa")
    type_label = TYPE_LABEL.get(type_name, "Episodio")
    image = cover_source(episode, prefix)
    pick_note = ""
    if note:
        pick_note = '\n          <p class="ep-pick">' + escape(note) + "</p>"
    search_text = ""
    if with_search_text:
        search_text = (
            '\n          <div class="ep-search-text" hidden>'
            + escape(plain_text_html(episode.get("descHtml") or episode.get("desc", "")))
            + "</div>"
        )
    return f"""      <article class="ep-card" style="--i:{index % 12}" data-type="{attr(type_name)}">
        <div class="ep-cover">
          <a class="ep-cover-link" href="{link}" aria-label="Ver la ficha de {title}">
            <img src="{attr(image)}" alt="Portada del episodio: {title}" loading="lazy" width="400" height="400">
          </a>
          <span class="ep-badge">{badge}</span>
          <span class="ep-duration"><i class="fa-regular fa-clock" aria-hidden="true"></i> {escape(episode.get('duration', ''))}</span>
        </div>
        <div class="ep-body">
          <div class="ep-meta">
            <span class="ep-type ep-type--{attr(type_name)}">{escape(type_label)}</span>
            <time datetime="{attr(episode.get('date', ''))}">{escape(format_date_es(episode.get('date', '')))}</time>
          </div>{pick_note}
          <h3 class="ep-title"><a class="ep-title-link" href="{link}">{escape(episode.get('title', ''))}</a></h3>
          <p class="ep-desc">{escape(episode.get('desc', ''))}</p>{search_text}
          <a class="ep-link" href="{link}">Ver el episodio <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></a>
        </div>
      </article>"""


def related_episodes(episodes: list[dict], current: dict, limit: int = 3) -> list[dict]:
    others = [episode for episode in episodes if episode.get("slug") != current.get("slug")]
    chosen = [episode for episode in others if episode.get("type") == current.get("type")][:limit]
    for episode in others:
        if len(chosen) >= limit:
            break
        if episode not in chosen:
            chosen.append(episode)
    return chosen[:limit]


def chapters_html(episode: dict) -> str:
    """Sección de capítulos Podlove con enlace al minuto correspondiente."""
    chapters = episode.get("chapters") or []
    if not chapters:
        return ""

    items: list[str] = []
    for chapter in chapters:
        title = str(chapter.get("title") or "")
        start = str(chapter.get("start") or "")
        seconds = chapter_seconds(start)
        label = chapter_time_label(start)
        href = str(chapter.get("href") or "")
        media = local_chapter_image(episode, chapter) or str(chapter.get("image") or "")

        extra_parts: list[str] = []
        if media:
            thumb_src = "../" + media if media.startswith("img/") else media
            thumb = (
                '<img src="'
                + attr(thumb_src)
                + '" alt="'
                + attr("Imagen de la sección: " + title)
                + '" loading="lazy" width="72" height="72">'
            )
            if href:
                extra_parts.append(
                    '<a class="ep-chapter-thumb" href="'
                    + attr(href)
                    + '" target="_blank" rel="noopener" aria-label="'
                    + attr("Abrir el enlace de " + title)
                    + '">'
                    + thumb
                    + "</a>"
                )
            else:
                extra_parts.append('<span class="ep-chapter-thumb">' + thumb + "</span>")
        if href:
            extra_parts.append(
                '<a class="ep-chapter-link" href="'
                + attr(href)
                + '" target="_blank" rel="noopener">Ver enlace '
                + '<i class="fa-solid fa-arrow-up-right-from-square" aria-hidden="true"></i></a>'
            )

        extra = ""
        if extra_parts:
            extra = (
                '\n              <div class="ep-chapter-extra">'
                + "".join(extra_parts)
                + "</div>"
            )

        items.append(
            f"""            <li class="ep-chapter-item">
              <button class="ep-chapter" type="button" data-chapter-start="{seconds}"
                      aria-label="{attr('Escuchar desde ' + label + ': ' + title)}">
                <span class="ep-chapter-time"><i class="fa-solid fa-play" aria-hidden="true"></i> {escape(label)}</span>
                <span class="ep-chapter-title">{escape(title)}</span>
                <i class="fa-solid fa-headphones ep-chapter-icon" aria-hidden="true"></i>
              </button>{extra}
            </li>"""
        )

    count = len(chapters)
    count_label = str(count) + (" sección" if count == 1 else " secciones")
    return f"""          <section class="ep-chapters" aria-labelledby="chapters-title">
            <div class="ep-chapters-head">
              <h2 id="chapters-title"><i class="fa-solid fa-list-ul" aria-hidden="true"></i> Secciones</h2>
              <span class="ep-chapters-count">{count_label}</span>
            </div>
            <p class="ep-chapters-hint">Pincha en una sección para escucharla desde ese minuto.</p>
            <ol class="ep-chapters-list">
{chr(10).join(items)}
            </ol>
          </section>"""


def build_episode_page(episode: dict, episodes: list[dict], latest: dict | None, spotify_url: str = "", transcript: dict | None = None) -> str:
    url = episode_url(episode)
    image = absolute_url(episode.get("img") or FALLBACK_IMG)
    description = meta_description(episode)
    title = episode.get("title", "")
    title_tag = seo_title(episode)
    twitter_title = social_title(episode)
    badge = episode_badge(episode)
    type_name = episode.get("type", "programa")
    type_label = TYPE_LABEL.get(type_name, "Episodio")
    date_es = format_date_es(episode.get("date", ""))
    duration_iso = iso_duration(episode.get("duration", ""))
    social_uri = social_uri_for(episode)

    index = next(
        (position for position, item in enumerate(episodes) if item.get("slug") == episode.get("slug")),
        -1,
    )
    newer = episodes[index - 1] if index > 0 else None
    older = episodes[index + 1] if 0 <= index < len(episodes) - 1 else None

    episode_ld = {
        "@context": "https://schema.org",
        "@type": "PodcastEpisode",
        "@id": url + "#episode",
        "url": url,
        "name": title,
        "description": description,
        "datePublished": episode.get("date", ""),
        "inLanguage": "es-ES",
        "image": image,
    }
    if episode.get("n") is not None:
        episode_ld["episodeNumber"] = episode["n"]
    if duration_iso:
        episode_ld["duration"] = duration_iso
    if episode.get("audio"):
        episode_ld["associatedMedia"] = {
            "@type": "MediaObject",
            "contentUrl": episode["audio"],
            "encodingFormat": "audio/mpeg",
        }
    if transcript:
        episode_ld["transcript"] = (
            SITE_URL + "transcripciones/" + transcript["id"] + ".srt"
        )
        episode_ld["accessibilityFeature"] = "transcript"
    episode_ld["partOfSeries"] = {
        "@type": "PodcastSeries",
        "@id": SITE_URL + "#podcast",
        "name": "Peskito y Medio - Tu Podcast Friki",
        "url": SITE_URL,
        "webFeed": "https://feeds.feedburner.com/PeskitoYMedio",
        "numberOfEpisodes": len([item for item in episodes if item.get("slug")]),
    }
    episode_ld["author"] = {
        "@type": "Organization",
        "@id": SITE_URL + "#organization",
        "name": "Peskito y Medio",
        "url": SITE_URL,
    }

    organization_ld = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": SITE_URL + "#organization",
        "name": "Peskito y Medio",
        "alternateName": "PYM",
        "url": SITE_URL,
        "logo": SITE_URL + "img/logo-800.jpg",
        "sameAs": [
            "https://www.ivoox.com/podcast-peskito-medio-tu-podcast-friki_sq_f1661614_1.html",
            "https://open.spotify.com/show/3dxYih3F7UfO4Oeser3W0I",
            "https://itunes.apple.com/es/podcast/peskito-y-medio/id1453280178",
            "https://music.amazon.com/podcasts/02bd09ae-faf8-4bad-9bf4-cb2c8bb3e054/peskito-y-medio-tu-podcast-friki",
            "https://youtube.com/channel/UCXAHPVKfZA6GyViUag-nBgw",
            "https://www.instagram.com/peskitoymedio",
            "https://x.com/peskito3",
            "https://facebook.com/PeskitoYMedio",
            "https://mastodon.social/@PeskitoyMedio",
            "https://vm.tiktok.com/ZMFQnXacU/",
            "https://linktr.ee/peskitoymedio",
        ],
    }
    website_ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "@id": SITE_URL + "#website",
        "name": "Peskito y Medio",
        "url": SITE_URL,
        "inLanguage": "es-ES",
        "publisher": {"@id": SITE_URL + "#organization"},
    }

    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": SITE_URL},
            {
                "@type": "ListItem",
                "position": 2,
                "name": "Episodios",
                "item": SITE_URL + "episodios/",
            },
            {"@type": "ListItem", "position": 3, "name": title, "item": url},
        ],
    }

    notes = episode.get("descHtml") or "<p>" + escape(episode.get("desc", "")) + "</p>"
    topics_html = episode_topics_html(episode)
    spotify_notes_cta = ""
    if spotify_url:
        spotify_notes_cta = (
            '<a class="btn btn-sm ep-notes-spotify" href="'
            + attr(spotify_url)
            + '" target="_blank" rel="noopener">'
            '<i class="fa-brands fa-spotify" aria-hidden="true"></i> '
            "Episodio en Spotify "
            '<i class="fa-solid fa-arrow-up-right-from-square" aria-hidden="true"></i>'
            "</a>"
        )

    notes_cta = (
        '<div class="ep-notes-cta">'
        '<a class="btn btn-primary btn-sm ep-notes-ivoox" href="'
        + attr(episode.get("link") or "#")
        + '" target="_blank" rel="noopener">'
        '<span class="ivoox-icon" aria-hidden="true"></span> '
        "Episodio en iVoox "
        '<i class="fa-solid fa-arrow-up-right-from-square" aria-hidden="true"></i>'
        "</a>"
        + spotify_notes_cta
        + "</div>"
    )

    pager = ""
    if newer or older:
        parts = []
        if older:
            parts.append(
                f"""        <a class="ep-pager-link" href="{older['slug']}.html">
          <span><i class="fa-solid fa-arrow-left" aria-hidden="true"></i> Episodio anterior</span>
          <strong>{escape(older.get('title', ''))}</strong>
        </a>"""
            )
        else:
            parts.append('        <span class="ep-pager-empty" aria-hidden="true"></span>')
        if newer:
            parts.append(
                f"""        <a class="ep-pager-link ep-pager-link--next" href="{newer['slug']}.html">
          <span>Episodio siguiente <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></span>
          <strong>{escape(newer.get('title', ''))}</strong>
        </a>"""
            )
        pager = (
            '      <nav class="ep-pager" aria-label="Navegación entre episodios">\n'
            '        <div class="container ep-pager-grid">\n'
            + "\n".join(parts)
            + "\n        </div>\n      </nav>"
        )

    related = related_episodes(episodes, episode)
    related_html = ""
    if related:
        cards = "\n".join(episode_card(item, position) for position, item in enumerate(related))
        related_html = f"""    <section class="ep-related" aria-labelledby="related-title">
      <div class="container">
        <div class="section-head reveal">
          <div>
            <span class="section-kicker">Sigue escuchando</span>
            <h2 id="related-title">Más <span class="marker marker--orange">Peskito</span></h2>
          </div>
          <a class="btn btn-ghost" href="../episodios/">Ver todo el archivo <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></a>
        </div>
        <div class="episode-grid">
{cards}
        </div>
      </div>
    </section>"""

    facts_social = ""
    if social_uri:
        facts_social = f"""          <a class="ep-facts-link ep-facts-link--x" href="{attr(social_uri)}" target="_blank" rel="noopener">
            Comenta en X <i class="fa-brands fa-x-twitter" aria-hidden="true"></i>
          </a>"""

    facts_telegram = """          <a class="ep-facts-link ep-facts-link--telegram" href="https://t.me/peskiters3" target="_blank" rel="noopener">
            Comenta en Telegram <i class="fa-brands fa-telegram" aria-hidden="true"></i>
          </a>"""

    facts_spotify = ""
    hero_spotify = ""
    if spotify_url:
        facts_spotify = f"""          <a class="ep-facts-link ep-facts-link--spotify" href="{attr(spotify_url)}" target="_blank" rel="noopener">
            Comenta en Spotify <i class="fa-brands fa-spotify" aria-hidden="true"></i>
          </a>"""
        hero_spotify = f"""
            <a class="btn btn-spotify btn-lg ep-detail-spotify" href="{attr(spotify_url)}" target="_blank" rel="noopener">
              Escuchar en Spotify <i class="fa-brands fa-spotify" aria-hidden="true"></i>
            </a>"""

    chapters = chapters_html(episode)

    facts_transcript = ""
    if transcript:
        facts_transcript = """
          <a class="ep-facts-link ep-facts-link--transcript" href="#transcripcion">
            Leer la transcripción <i class="fa-solid fa-align-left" aria-hidden="true"></i>
          </a>"""

    transcript_section = transcript_html(transcript)

    cta = (
        '<button class="btn btn-primary btn-sm nav-cta" type="button" data-episode-play>'
        '<i class="fa-solid fa-play" aria-hidden="true"></i> Dale al play</button>'
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title_tag)}</title>
  <meta name="description" content="{attr(description)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
  <meta name="author" content="Peskito y Medio">
  <meta name="theme-color" content="#0B1B2D">
  <link rel="canonical" href="{attr(url)}">
  <link rel="icon" type="image/png" href="../img/favicon.png">
  <link rel="apple-touch-icon" href="../img/apple-touch-icon.png">
  <link rel="sitemap" type="application/xml" title="Sitemap" href="../sitemap.xml">
  <link rel="alternate" type="application/rss+xml" title="Peskito y Medio · RSS" href="https://feeds.feedburner.com/PeskitoYMedio">

  <!-- Open Graph -->
  <meta property="og:type" content="article">
  <meta property="og:locale" content="es_ES">
  <meta property="og:site_name" content="Peskito y Medio">
  <meta property="og:title" content="{attr(title)}">
  <meta property="og:description" content="{attr(description)}">
  <meta property="og:url" content="{attr(url)}">
  <meta property="og:image" content="{attr(image)}">
  <meta property="og:image:width" content="600">
  <meta property="og:image:height" content="600">
  <meta property="og:image:alt" content="{attr('Portada del episodio: ' + title)}">
  <meta property="article:published_time" content="{attr(episode.get('date', ''))}">
  <meta property="article:section" content="{attr(type_label)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@peskito3">
  <meta name="twitter:title" content="{attr(twitter_title)}">
  <meta name="twitter:description" content="{attr(description)}">
  <meta name="twitter:image" content="{attr(image)}">
  <meta name="twitter:image:alt" content="{attr('Portada del episodio: ' + title)}">

  <!-- Fuentes e iconos -->
  <link rel="stylesheet" href="{asset_url(EPISODES_DIR, '../css/icons.css')}">
  <link rel="stylesheet" href="{asset_url(EPISODES_DIR, '../css/styles.css')}">
  <link rel="stylesheet" href="{asset_url(EPISODES_DIR, '../css/episodio.css')}">

  <!-- Datos estructurados -->
  {json_ld(organization_ld)}
  {json_ld(website_ld)}
  {json_ld(episode_ld)}
  {json_ld(breadcrumb_ld)}
</head>
<body>
  {GENERATED_MARKER}
  <a class="skip-link" href="#main">Saltar al contenido</a>

{topbar("../", latest, current=True)}

{site_header("../", cta, active="todos")}

  <main id="main">
    <div class="container">
      <nav class="ep-breadcrumb" aria-label="Migas de pan">
        <ol>
          <li><a href="../">Inicio</a></li>
          <li><a href="../episodios/">Episodios</a></li>
          <li aria-current="page">{escape(badge)}</li>
        </ol>
      </nav>
    </div>

    <section class="ep-detail" aria-labelledby="episode-title">
      <div class="ep-detail-bg" aria-hidden="true"></div>
      <div class="container ep-detail-grid">
        <figure class="ep-detail-cover reveal">
          <img src="{attr(cover_source(episode, '../'))}" alt="{attr('Portada del episodio: ' + title)}" width="600" height="600" fetchpriority="high">
        </figure>

        <div class="ep-detail-copy">
          <span class="eyebrow"><i class="fa-solid fa-microphone-lines" aria-hidden="true"></i> Archivo peskiter</span>
          <h1 class="ep-detail-title" id="episode-title">{escape(title)}</h1>

          <div class="ep-detail-meta">
            <span class="ep-type ep-type--{attr(type_name)}">{escape(type_label)}</span>
            <time datetime="{attr(episode.get('date', ''))}"><i class="fa-regular fa-calendar" aria-hidden="true"></i> {escape(date_es)}</time>
            <span><i class="fa-regular fa-clock" aria-hidden="true"></i> {escape(episode.get('duration', ''))}</span>
          </div>

          <div class="ep-detail-actions">
            <button class="btn btn-primary btn-lg" type="button" data-episode-play>
              <span class="btn-play-icon"><i class="fa-solid fa-play" aria-hidden="true"></i></span>
              Escuchar aquí
            </button>
            <a class="btn btn-ghost btn-lg" href="{attr(episode.get('link', '#'))}" target="_blank" rel="noopener">
              Escuchar en iVoox <span class="ivoox-icon" aria-hidden="true"></span>
            </a>{hero_spotify}
          </div>
        </div>
      </div>
    </section>

    <section class="ep-notes-section">
      <div class="container ep-notes-layout">
        <article class="ep-notes reveal">
          <span class="section-kicker">Notas del episodio</span>
          <h2>De qué va este <span class="marker marker--teal">Peskito</span></h2>
          <div class="ep-notes-body">
            {notes}
          </div>
          {notes_cta}
{topics_html}
        </article>

        <aside class="ep-sidebar reveal{' ep-sidebar--chapters' if chapters else ''}" aria-label="Información del episodio">
          <div class="ep-facts">
            <h2 id="facts-title">Ficha rápida</h2>
            <dl>
              <div><dt>Programa</dt><dd>{escape(badge)}</dd></div>
              <div><dt>Tipo</dt><dd>{escape(type_label)}</dd></div>
              <div><dt>Publicado</dt><dd>{escape(date_es)}</dd></div>
              <div><dt>Duración</dt><dd>{escape(episode.get('duration', ''))}</dd></div>
            </dl>
            <a class="ep-facts-link" href="{attr(episode.get('link', '#'))}" target="_blank" rel="noopener">
              Comenta en iVoox <span class="ivoox-icon" aria-hidden="true"></span>
            </a>
{facts_social}
{facts_telegram}
{facts_spotify}{facts_transcript}
            <a class="ep-facts-link ep-facts-link--soft" href="../episodios/">
              Ver todos los episodios <i class="fa-solid fa-arrow-right" aria-hidden="true"></i>
            </a>
          </div>
{chapters}
        </aside>
      </div>
    </section>

{transcript_section}{pager}

{related_html}
  </main>

{site_footer("../")}

{player_html(episode)}

  <script src="{asset_url(EPISODES_DIR, '../js/episode.js')}" defer></script>
</body>
</html>
"""


def build_archive_page(episodes: list[dict], latest: dict | None) -> str:
    url = SITE_URL + "episodios/"
    description = (
        "Archivo completo de Peskito y Medio: todos los episodios, especiales, "
        "colaboraciones y promos del podcast friki. Escucha cada programa y sus notas."
    )

    cards = "\n".join(
        episode_card(episode, index, with_search_text=True)
        for index, episode in enumerate(episodes)
    )
    type_counts = {"all": len(episodes)}
    for episode in episodes:
        type_name = episode.get("type", "programa")
        type_counts[type_name] = type_counts.get(type_name, 0) + 1

    collection_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": url + "#archive",
        "url": url,
        "name": "Todos los episodios de Peskito y Medio",
        "description": description,
        "inLanguage": "es-ES",
        "isPartOf": {
            "@type": "WebSite",
            "@id": SITE_URL + "#website",
            "name": "Peskito y Medio",
            "url": SITE_URL,
        },
        "mainEntity": {
            "@type": "ItemList",
            "name": "Episodios de Peskito y Medio",
            "numberOfItems": len(episodes),
            "itemListOrder": "https://schema.org/ItemListOrderDescending",
            "itemListElement": [
                archive_list_item(position, episode)
                for position, episode in enumerate(episodes, start=1)
            ],
        },
    }

    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": SITE_URL},
            {"@type": "ListItem", "position": 2, "name": "Episodios", "item": url},
        ],
    }

    cta = (
        '<a class="btn btn-primary btn-sm nav-cta" href="../#episodios">'
        '<i class="fa-solid fa-play" aria-hidden="true"></i> Dale al play</a>'
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Todos los episodios · Peskito y Medio</title>
  <meta name="description" content="{attr(description)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
  <meta name="author" content="Peskito y Medio">
  <meta name="theme-color" content="#0B1B2D">
  <link rel="canonical" href="{attr(url)}">
  <link rel="icon" type="image/png" href="../img/favicon.png">
  <link rel="apple-touch-icon" href="../img/apple-touch-icon.png">
  <link rel="sitemap" type="application/xml" title="Sitemap" href="../sitemap.xml">
  <link rel="alternate" type="application/rss+xml" title="Peskito y Medio · RSS" href="https://feeds.feedburner.com/PeskitoYMedio">

  <meta property="og:type" content="website">
  <meta property="og:locale" content="es_ES">
  <meta property="og:site_name" content="Peskito y Medio">
  <meta property="og:title" content="Todos los episodios · Peskito y Medio">
  <meta property="og:description" content="{attr(description)}">
  <meta property="og:url" content="{attr(url)}">
  <meta property="og:image" content="{attr(absolute_url('img/og-default.jpg'))}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="Peskito y Medio, tu podcast friki en español">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@peskito3">
  <meta name="twitter:title" content="Todos los episodios · Peskito y Medio">
  <meta name="twitter:description" content="{attr(description)}">
  <meta name="twitter:image" content="{attr(absolute_url('img/og-default.jpg'))}">
  <meta name="twitter:image:alt" content="Peskito y Medio, tu podcast friki en español">

  <link rel="stylesheet" href="{asset_url(EPISODES_DIR, '../css/icons.css')}">
  <link rel="stylesheet" href="{asset_url(EPISODES_DIR, '../css/styles.css')}">
  <link rel="stylesheet" href="{asset_url(EPISODES_DIR, '../css/episodio.css')}">

  {json_ld(collection_ld)}
  {json_ld(breadcrumb_ld)}
</head>
<body>
  {GENERATED_MARKER}
  <a class="skip-link" href="#main">Saltar al contenido</a>

{topbar("../", latest)}

{site_header("../", cta, active="todos")}

  <main id="main">
    <div class="container">
      <nav class="ep-breadcrumb" aria-label="Migas de pan">
        <ol>
          <li><a href="../">Inicio</a></li>
          <li aria-current="page">Episodios</li>
        </ol>
      </nav>
    </div>

    <section class="archive-intro">
      <div class="container">
        <span class="eyebrow"><i class="fa-solid fa-box-archive" aria-hidden="true"></i> Archivo peskiter</span>
        <h1>Todos los <span class="marker marker--orange">episodios</span></h1>
        <p>Aquí tienes el archivo completo de Peskito y Medio: programas, especiales, colaboraciones y promos. Cada episodio tiene su ficha con sus notas, su ficha rápida y su reproductor. Elige uno y dale al play.</p>
        <p class="archive-intro-meta"><strong>{len(episodes)}</strong> episodios publicados · del más reciente al más antiguo · <a href="../#episodios">Ver solo los últimos episodios</a></p>
      </div>
    </section>

    <section class="episodes" id="episodios">
      <div class="episodes-bg" aria-hidden="true"></div>
      <div class="container">
        <div class="episode-controls reveal">
          <div class="filters" role="group" aria-label="Filtrar episodios">
            <button class="filter is-active" type="button" data-filter="all">Todos <span class="filter-count" data-count="all">{type_counts.get('all', 0)}</span></button>
            <button class="filter" type="button" data-filter="programa">Programas normales <span class="filter-count" data-count="programa">{type_counts.get('programa', 0)}</span></button>
            <button class="filter" type="button" data-filter="especial">Especiales <span class="filter-count" data-count="especial">{type_counts.get('especial', 0)}</span></button>
            <button class="filter" type="button" data-filter="promo">Promos <span class="filter-count" data-count="promo">{type_counts.get('promo', 0)}</span></button>
            <button class="filter" type="button" data-filter="colaboracion">Colaboraciones <span class="filter-count" data-count="colaboracion">{type_counts.get('colaboracion', 0)}</span></button>
          </div>
          <label class="search">
            <i class="fa-solid fa-magnifying-glass" aria-hidden="true"></i>
            <span class="sr-only">Buscar episodios</span>
            <input type="search" id="archive-search" placeholder="Buscar por título o tema…" autocomplete="off">
          </label>
        </div>

        <p class="episode-count" id="archive-count" aria-live="polite">Mostrando {len(episodes)} de {len(episodes)} episodios</p>

        <div class="episode-grid" id="archive-grid">
{cards}
          <div class="empty-state" id="archive-empty" hidden><strong>No hay resultados</strong>Prueba con otra búsqueda o cambia el filtro. ¡Seguro que hay un Peskito para ti!</div>
        </div>
      </div>
    </section>
  </main>

{site_footer("../")}

  <script src="{asset_url(EPISODES_DIR, '../js/episode.js')}" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Temas (hubs)
# ---------------------------------------------------------------------------

HUB_SPECS = [
    {
        "slug": "bandas-sonoras",
        "name": "Bandas sonoras",
        "h1": "Bandas sonoras",
        "h1_html": 'Bandas <span class="marker marker--orange">sonoras</span>',
        "icon": "fa-music",
        "accent": "#F07000",
        "description": (
            "Episodios de Peskito y Medio sobre bandas sonoras: John Williams, "
            "Hans Zimmer, música de cine y videojuegos, Oscars y concursos de BSOs."
        ),
        "intro": [
            "La música es uno de los pilares de Peskito y Medio. En cada programa "
            "Malcolm abre el atril para hablar de compositores, temas y momentos que "
            "hacen que una escena funcione en el cine: desde el John Williams más épico "
            "hasta las melodías de videojuegos que se han ganado un hueco en la historia. "
            "Aquí encontrarás monográficos, concursos como «¿Oscar, sí o no?» o «Especial "
            "Fantasía», repasos a las carreras de Hans Zimmer, Jerry Goldsmith, Michael "
            "Giacchino o Alan Silvestri, y debates sobre si una canción original puede "
            "arruinar o salvar una película.",
            "Si te gusta escuchar una banda sonora con auriculares y adivinar en qué "
            "película suena cada compás, este es tu tema. También puedes poner a prueba "
            "tu oído con el juego de bandas sonoras del podcast.",
        ],
        "patterns": [
            r"\bbso(?:s)?\b",
            r"bandas? sonoras?",
            r"bandasoner",
            r"john williams",
            r"hans zimmer",
            r"morricone",
            r"silvestri",
            r"giacchino",
            r"goldsmith",
            r"lin-manuel",
            r"m[uú]sica de (?:cine|pel[ií]culas)",
            r"m[uú]sica cl[aá]sica en el cine",
        ],
        "scope": "title",
        "picks": [
            (
                "pym-54-entre-dos-finales-la-musica-de-john-williams-bsos-compito-conmigo",
                "Monográfico sobre la música de John Williams.",
            ),
            (
                "pym-56-xiv-jornadas-de-juegos-de-mesa-queremos-jugar-melo-movie-bandas-sonoras-de-juegos",
                "Bandas sonoras de videojuegos.",
            ),
            (
                "pym-5-hora-de-peskitos-nobuta-wo-produce-gyoza-bsos-oscars-si-o-no-la-forma-del-agua",
                "El clásico «¿Oscar, sí o no?» de los primeros programas.",
            ),
        ],
        "game_link": ("Jugar al juego de BSOs", "juegos/juegobsos/"),
    },
    {
        "slug": "juegos-de-mesa",
        "name": "Juegos de mesa",
        "h1": "Juegos de mesa y rol",
        "h1_html": 'Juegos de <span class="marker marker--teal">mesa y rol</span>',
        "icon": "fa-dice",
        "accent": "#3DB9C0",
        "description": (
            "Episodios sobre juegos de mesa y rol en Peskito y Medio: mansiones, "
            "festivales, jornadas y recomendaciones lúdicas para todos los públicos."
        ),
        "intro": [
            "Phoebe y el resto del equipo tienen una mesa camilla siempre preparada. En "
            "este tema reunimos los episodios en los que los juegos de mesa y de rol son "
            "protagonistas: desde clásicos como Mansiones de la Locura, Lords of Xidit o "
            "Rising for the Throne hasta las novedades que se prueban en el Festival "
            "Internacional de Juegos de Córdoba y en las Jornadas «¡Queremos Jugar!». "
            "También hay hueco para los juegos perrunos, los familiares y esas partidas "
            "que acaban en discusión amistosa.",
            "Cada recomendación viene con su explicación, su contexto y, a menudo, alguna "
            "anécdota de sobremesa. Si estás buscando el próximo juego para tu grupo, o si "
            "simplemente te gusta escuchar cómo se explica un reglamento sin que se pierda "
            "nadie, empieza por aquí.",
        ],
        "patterns": [
            r"juegos? de mesa",
            r"juegos? de rol",
            r"jornadas de juegos",
            r"festival (?:internacional|int\.) de juegos",
            r"juego de tutanitos",
            r"mansiones de la locura",
            r"rising for the throne",
            r"lords of xidit",
            r"everdell",
            r"dragon castle",
            r"hanamikoji",
            r"dice flick",
            r"the resistance",
            r"rock hard 1977",
            r"axia",
            r"slayer combo",
            r"forever home",
            r"dog park",
            r"manchas\b",
            r"dog lover",
            r"yokai pagoda",
            r"la batalla de hoth",
            r"zenith\b",
            r"el bosque de los susurros",
            r"draftosaurus",
            r"wavelength",
        ],
        "scope": "both",
        "picks": [
            (
                "pym-63-pikmin-bloom-festival-int-de-juegos-de-mesa-cordoba-2026-axia-slayer-combo-bsos",
                "Festival Internacional de Juegos de Córdoba 2026.",
            ),
            (
                "pym-6-vamos-a-jugar-y-el-ultimo-hombre-rising-for-the-throne-lords-of-xidit-bsos",
                "Clásicos de la casa: Rising for the Throne y Lords of Xidit.",
            ),
            (
                "pym-56-xiv-jornadas-de-juegos-de-mesa-queremos-jugar-melo-movie-bandas-sonoras-de-juegos",
                "XIV Jornadas «¡Queremos Jugar!».",
            ),
        ],
    },
    {
        "slug": "corea",
        "name": "Corea",
        "h1": "Corea: doramas, K-pop y comida",
        "h1_html": 'Corea: <span class="marker marker--yellow">doramas</span>, K-pop y comida',
        "icon": "fa-bowl-rice",
        "accent": "#FFC531",
        "description": (
            "Doramas, K-pop, cine y cocina coreana en Peskito y Medio: episodios con "
            "recomendaciones de series, películas y platos de Corea del Sur."
        ),
        "intro": [
            "Las Noona Sisters tienen un rincón fijo en Peskito y Medio. Aquí reunimos "
            "los episodios en los que Corea del Sur se cuela en el menú: doramas como "
            "«Boys Over Flowers», «It's Okay to Not Be Okay», «Navillera», «Las células "
            "de Yumi» o «Melo Movie»; películas como «Train to Busan»; y una despensa "
            "que va del kimchi al tteokbokki, el jajangmyeon, el samgyeopsal o el pollo "
            "coreano. También hay espacio para el K-pop, los webtoons y las adaptaciones "
            "que saltan del cómic a la pantalla.",
            "No hace falta saber coreano para entrar: basta con tener hambre de historias "
            "(y de comida). Cada episodio trae su recomendación explicada y su contexto, "
            "con ese punto de entusiasmo que caracteriza a Joy y Mildre cuando algo les "
            "gusta de verdad.",
        ],
        "patterns": [
            r"corea|corean[oa]s?",
            r"\bk-?drama\b",
            r"k-?pop",
            r"se[uú]l",
            r"kimchi",
            r"tteokbokki",
            r"jajangmyeon",
            r"samgyeopsal",
            r"bulgogi",
            r"danmuji",
            r"japchae",
            r"bingsu",
            r"bibimbap",
            r"pollo coreano",
            r"boys over flowers",
            r"my first first love",
            r"it'?s okay to not be okay",
            r"when the weather is fine",
            r"thirty-nine",
            r"navillera",
            r"atypical family",
            r"c[eé]lulas de yumi",
            r"melo movie",
            r"de se[uú]l al cielo",
            r"extraordinary you",
            r"hotel del luna",
            r"el juego de la muerte",
            r"anomal[ií]as",
            r"love is for the dogs",
            r"emperador goblin",
            r"walking to busan",
        ],
        "scope": "both",
        "picks": [
            (
                "pym-3-lisa-hoy-es-tu-cumple-boys-over-flowers-kimchi-geralt-de-rivia-comics-de-regreso-al",
                "Boys Over Flowers, kimchi y el primer viaje a Corea.",
            ),
            (
                "pym-19-la-peskita-caballero-spiderlight-it-s-okay-to-not-be-okay-bsos-duelo-de-leyendas",
                "It's Okay to Not Be Okay.",
            ),
            (
                "pym-61-el-imperio-del-silencio-las-celulas-de-yumi-bsos-pelis-de-videojuegos",
                "Las células de Yumi, la novela coreana del momento.",
            ),
        ],
    },
    {
        "slug": "videojuegos",
        "name": "Videojuegos",
        "h1": "Videojuegos para jugones",
        "h1_html": 'Videojuegos <span class="marker marker--teal">para jugones</span>',
        "icon": "fa-gamepad",
        "accent": "#7FA83A",
        "description": (
            "Episodios de Peskito y Medio sobre videojuegos: indie, consolas, BSOs de "
            "juegos y especiales temáticos para jugones."
        ),
        "intro": [
            "De la Game Boy al PC, de los indies a las grandes franquicias. En este tema "
            "reunimos los episodios de Peskito y Medio en los que los videojuegos son los "
            "protagonistas: recomendaciones de títulos como Owlboy, Dave the Diver, Dredge, "
            "Punch Club, Absolum o Snufkin; especiales monográficos sobre videojuegos; y "
            "esos programas temáticos en los que los juegos se cuelan en cada sección. "
            "También hay hueco para las bandas sonoras de videojuegos y las "
            "conversaciones sobre por qué un píxel bien puesto puede emocionar más que un "
            "presupuesto de doscientos millones.",
            "Si eres de los que leen los créditos hasta el final y guardan la caja de su "
            "juego favorito, este es tu rincón.",
        ],
        "patterns": [
            r"videojuegos?",
            r"pikmin",
            r"zelda",
            r"mario",
            r"pok[eé]mon",
            r"owlboy",
            r"dave the diver",
            r"dredge",
            r"hollow knight",
            r"punch club",
            r"jedi fallen order",
            r"dragon mania legends",
            r"absolum",
            r"snufkin",
            r"the wild at heart",
            r"galaxy pass",
            r"nintendo",
            r"playstation",
            r"xbox",
            r"steam",
            r"game boy",
            r"arcade",
            r"stardew valley",
            r"mass effect",
            r"myst\b",
            r"rogue legacy",
        ],
        "scope": "both",
        "picks": [
            (
                "pym-48-tuta-tutanitos-especial-videojuegos",
                "Especial monográfico sobre videojuegos.",
            ),
            (
                "pym-50-de-nada-kung-fu-contra-los-7-vampiros-de-oro-hija-de-la-frontera-dave-the-diver",
                "Dave the Diver.",
            ),
            (
                "pym-34-peskiraemon-jedi-fallen-order-dice-flick-hanamikoji-promesa-de-sangre-bsos-marvel",
                "Jedi Fallen Order.",
            ),
        ],
    },
    {
        "slug": "comics",
        "name": "Cómics",
        "h1": "Cómics, mangas y webtoons",
        "h1_html": 'Cómics, mangas y <span class="marker marker--orange">webtoons</span>',
        "icon": "fa-book-open",
        "accent": "#D9452E",
        "description": (
            "Cómics, mangas, webtoons y novelas gráficas en Peskito y Medio: "
            "recomendaciones de Marvel, Panini, Mortadelo y cómic europeo."
        ),
        "intro": [
            "Del tebeo de kiosco a la novela gráfica de autor. Aquí reunimos los episodios "
            "en los que el cómic se convierte en el centro de la conversación: superhéroes "
            "de Marvel y DC, clásicos como Mortadelo, cómic italiano, manga, webtoons y esas "
            "obras que llegan desde Corea y Japón con una fuerza enorme. Pasan por aquí "
            "«Patrulla-X: La maldición de los mutantes», «La bruja escarlata», «Molly Wind. "
            "Bibliotecarias a caballo» y muchos otros títulos que el equipo recomienda con "
            "todo el entusiasmo del mundo.",
            "Si estás empezando, no te preocupes: no hace falta conocer la continuidad "
            "entera para disfrutar de una buena historia. Estas charlas están pensadas para "
            "quien quiere descubrir qué leer después, con explicaciones claras, sin spoilers "
            "innecesarios y con algún que otro debate sobre adaptaciones.",
        ],
        "patterns": [
            r"\bc[oó]mics?\b",
            r"tebeos?",
            r"webtoons?",
            r"mangas?",
            r"novelas? gr[aá]ficas?",
            r"vi[nñ]etas?",
            r"mortadelo",
            r"bruja escarlata",
            r"patrulla-x",
            r"panini comics",
        ],
        "scope": "both",
        "picks": [
            (
                "pym-58-molly-wind-bibliotecarias-a-caballo-festival-internacional-de-juegos-de-cordoba",
                "Molly Wind, el cómic que recomendó Mildre.",
            ),
            (
                "pym-52-peskito-y-miedo-especial-jawelin",
                "Patrulla-X: La maldición de los mutantes.",
            ),
            (
                "pym-1-todo-es-especial-hoy-veneno-inc-mansiones-de-la-locura-elantris",
                "Veneno INC., el cómic del primer episodio.",
            ),
        ],
    },
    {
        "slug": "star-wars",
        "name": "Star Wars",
        "h1": "Star Wars de principio a fin",
        "h1_html": 'Star Wars <span class="marker marker--yellow">de principio a fin</span>',
        "icon": "fa-star",
        "accent": "#FFC531",
        "description": (
            "Episodios de Peskito y Medio sobre Star Wars: películas, series, libros, "
            "droides y especiales con y sin spoilers."
        ),
        "intro": [
            "Hace mucho tiempo, en un podcast muy cercano… Seidon McFly es el gran valedor "
            "de la galaxia en Peskito y Medio, y en este tema reunimos todos los episodios "
            "en los que Star Wars ocupa un lugar destacado. Hay especiales sobre la trilogía "
            "de secuelas, charlas sobre «The Mandalorian», «Star Wars Rebels», «The Clone "
            "Wars» o «Tales of the Jedi», repasos a los droides del universo expandido y "
            "debates sobre libros y cómics que amplían la saga. También encontrarás "
            "programas temáticos —robots, espacio, mitología— en los que la Fuerza aparece "
            "de forma inesperada.",
            "Tanto si eres de los que discuten sobre el orden de visionado como si acabas de "
            "llegar a la galaxia, aquí hay material para rato. Y sí, hay opiniones muy "
            "personales sobre el Episodio IX: avisados quedáis.",
        ],
        "patterns": [
            r"star wars",
            r"\bjedi\b",
            r"\bsith\b",
            r"mandalorian[oa]?",
            r"clone wars",
            r"skywalker",
            r"\brebels\b",
            r"\bandor\b",
            r"remesa mala",
            r"the bad batch",
            r"alta rep[uú]blica",
            r"droides? de star wars",
        ],
        "scope": "both",
        "exclude_slugs": [r"trivial-la-magia-del-musical", r"pym-58-"],
        "picks": [
            (
                "pym-11-2-vive-y-se-feliz-star-wars-special-con-spoilers-episodio-ix",
                "Especial del Episodio IX con spoilers.",
            ),
            (
                "pym-21-eran-4-5-y-6-star-wars-rebels-when-the-weather-is-fine-owlboy-bsos-secuelas",
                "Star Wars Rebels y el regreso de las Noona Sisters.",
            ),
            (
                "pym-47-peskinger-z-especial-robots",
                "Droides de Star Wars y robots de todo tipo.",
            ),
        ],
    },
    {
        "slug": "trivial",
        "name": "Trivial",
        "h1": "Trivial y concursos",
        "h1_html": 'Trivial y <span class="marker marker--teal">concursos</span>',
        "icon": "fa-circle-question",
        "accent": "#3DB9C0",
        "description": (
            "Trivial, concursos y especiales de preguntas de Peskito y Medio: de los "
            "juguetes de nuestra infancia a Ghibli, Pixar o los musicales."
        ),
        "intro": [
            "Malcolm es el maestro de ceremonias de los concursos de Peskito y Medio, y "
            "aquí reunimos las citas en las que las preguntas mandan. Hay especiales sobre "
            "los juguetes y los dibujos animados de nuestra infancia, viajes en el tiempo y "
            "programas de televisión, además de las colaboraciones en las que el equipo se "
            "enfrenta a un trivial de Ghibli, de Pixar o de los musicales.",
            "Son episodios ideales para jugar en casa: pausa, responde, comprueba y discute "
            "con quien tengas al lado. También sirven para recordar esos detalles de la "
            "cultura pop que creíamos olvidados. Si te gusta acertar antes que nadie (o "
            "reírte de tus propios fallos), este tema es una mina. Y si tienes una idea para "
            "un trivial futuro, ya sabes dónde encontrarnos.",
        ],
        "patterns": [r"trivial"],
        "scope": "both",
        "picks": [
            (
                "trivial-la-magia-del-musical",
                "Trivial sobre musicales en colaboración.",
            ),
            (
                "26-estudio-ghibli-el-trivial-ghibli-el-sueno-de-miyazaki",
                "El trivial de Ghibli, con Miyazaki de fondo.",
            ),
            (
                "iniciativa-pixar-27-el-trivial",
                "El trivial de Pixar de la Iniciativa Pixar.",
            ),
        ],
    },
]


def hub_url(spec: dict) -> str:
    return SITE_URL + "temas/" + spec["slug"] + "/"


def hub_path(spec: dict) -> Path:
    return TEMAS_DIR / spec["slug"] / "index.html"


def _hub_matches(spec: dict, episode: dict) -> bool:
    if episode.get("type") == "promo" or not episode.get("slug"):
        return False
    slug = episode["slug"]
    if any(re.search(pattern, slug, re.IGNORECASE) for pattern in spec.get("exclude_slugs", [])):
        return False
    title = episode.get("title", "")
    if spec.get("scope") == "title":
        haystack = title
    else:
        haystack = title + " " + plain_text_html(
            episode.get("descHtml") or episode.get("desc", "")
        )
    return bool(re.search("|".join(spec["patterns"]), haystack, re.IGNORECASE))


def hub_members(spec: dict, episodes: list[dict]) -> list[dict]:
    return [episode for episode in episodes if _hub_matches(spec, episode)]


def episode_hubs(episode: dict) -> list[dict]:
    return [spec for spec in HUB_SPECS if _hub_matches(spec, episode)]


def hub_footer_topics(prefix: str = "") -> str:
    items = "\n".join(
        '        <li><a href="'
        + attr(prefix + "temas/" + spec["slug"] + "/")
        + '"><i class="fa-solid '
        + attr(spec["icon"])
        + '" aria-hidden="true"></i>'
        + escape(spec["name"])
        + "</a></li>"
        for spec in HUB_SPECS
    )
    return f"""    <nav class="container footer-topics" aria-labelledby="footer-topics-title">
      <h3 id="footer-topics-title">Explora por tema</h3>
      <ul class="footer-topic-list">
{items}
      </ul>
    </nav>"""


def episode_topics_html(episode: dict) -> str:
    hubs = episode_hubs(episode)
    if not hubs:
        return ""
    items = "\n".join(
        '            <li><a href="'
        + attr("../temas/" + spec["slug"] + "/")
        + '"><i class="fa-solid '
        + attr(spec["icon"])
        + '" aria-hidden="true"></i> '
        + escape(spec["name"])
        + "</a></li>"
        for spec in hubs
    )
    return f"""          <div class="ep-topics">
            <h3>{"Más sobre este tema" if len(hubs) == 1 else "Más sobre estos temas"}</h3>
            <ul class="ep-topics-list">
{items}
            </ul>
          </div>"""


def build_hub_page(spec: dict, members: list[dict], latest: dict | None) -> str:
    url = hub_url(spec)
    prefix = "../../"
    title_tag = spec["h1"] + " · Peskito y Medio"
    description = spec["description"]
    intro_html = "\n".join(
        "          <p>" + escape(paragraph) + "</p>" for paragraph in spec["intro"]
    )
    cards = "\n".join(
        episode_card(
            episode, index, prefix=prefix, link_prefix=prefix + "episodios/"
        )
        for index, episode in enumerate(members)
    )

    by_slug = {episode["slug"]: episode for episode in members}
    pick_cards = []
    for slug, note in spec["picks"]:
        picked = by_slug.get(slug)
        if picked:
            pick_cards.append(
                episode_card(
                    picked,
                    len(pick_cards),
                    prefix=prefix,
                    link_prefix=prefix + "episodios/",
                    note=note,
                )
            )
    picks_grid = "\n".join(pick_cards)
    picks_html = ""
    if pick_cards:
        picks_html = f"""    <section class="hub-picks" aria-labelledby="hub-picks-title">
      <div class="container">
        <div class="hub-section-head">
          <span class="section-kicker">Por dónde empezar</span>
          <h2 id="hub-picks-title">Tres <span class="marker marker--orange">puertas</span> de entrada</h2>
        </div>
        <div class="episode-grid">
{picks_grid}
        </div>
      </div>
    </section>
"""

    game_html = ""
    if spec.get("game_link"):
        label, game_path = spec["game_link"]
        game_html = f"""    <section class="hub-game" aria-labelledby="hub-game-title">
      <div class="container">
        <div class="hub-game-card">
          <div>
            <span class="section-kicker">Minijuego</span>
            <h2 id="hub-game-title">{escape(label)}</h2>
            <p>Demuestra cuánto sabes de música de cine y compite por el podio del ranking.</p>
          </div>
          <a class="btn btn-primary" href="{attr(prefix + game_path)}">{escape(label)} <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></a>
        </div>
      </div>
    </section>
"""

    others = "\n".join(
        '          <li><a href="'
        + attr("../" + other["slug"] + "/")
        + '"><i class="fa-solid '
        + attr(other["icon"])
        + '" aria-hidden="true"></i> '
        + escape(other["name"])
        + "</a></li>"
        for other in HUB_SPECS
        if other["slug"] != spec["slug"]
    )

    collection_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": url + "#topic",
        "url": url,
        "name": spec["h1"],
        "description": description,
        "inLanguage": "es-ES",
        "isPartOf": {
            "@type": "WebSite",
            "@id": SITE_URL + "#website",
            "name": "Peskito y Medio",
            "url": SITE_URL,
        },
        "mainEntity": {
            "@type": "ItemList",
            "name": "Episodios sobre " + spec["name"],
            "numberOfItems": len(members),
            "itemListOrder": "https://schema.org/ItemListOrderDescending",
            "itemListElement": [
                archive_list_item(position, episode)
                for position, episode in enumerate(members, start=1)
            ],
        },
    }
    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": SITE_URL},
            {"@type": "ListItem", "position": 2, "name": spec["name"], "item": url},
        ],
    }

    cta = (
        '<a class="btn btn-primary btn-sm nav-cta" href="' + prefix + 'episodios/">'
        '<i class="fa-solid fa-play" aria-hidden="true"></i> Ver episodios</a>'
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title_tag)}</title>
  <meta name="description" content="{attr(description)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
  <meta name="author" content="Peskito y Medio">
  <meta name="theme-color" content="#0B1B2D">
  <link rel="canonical" href="{attr(url)}">
  <link rel="icon" type="image/png" href="../../img/favicon.png">
  <link rel="apple-touch-icon" href="../../img/apple-touch-icon.png">
  <link rel="sitemap" type="application/xml" title="Sitemap" href="../../sitemap.xml">
  <link rel="alternate" type="application/rss+xml" title="Peskito y Medio · RSS" href="https://feeds.feedburner.com/PeskitoYMedio">

  <meta property="og:type" content="website">
  <meta property="og:locale" content="es_ES">
  <meta property="og:site_name" content="Peskito y Medio">
  <meta property="og:title" content="{attr(title_tag)}">
  <meta property="og:description" content="{attr(description)}">
  <meta property="og:url" content="{attr(url)}">
  <meta property="og:image" content="{attr(absolute_url('img/og-default.jpg'))}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{attr('Peskito y Medio · ' + spec['name'])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@peskito3">
  <meta name="twitter:title" content="{attr(title_tag)}">
  <meta name="twitter:description" content="{attr(description)}">
  <meta name="twitter:image" content="{attr(absolute_url('img/og-default.jpg'))}">
  <meta name="twitter:image:alt" content="{attr('Peskito y Medio · ' + spec['name'])}">

  <link rel="stylesheet" href="{asset_url(TEMAS_DIR / spec['slug'], prefix + 'css/icons.css')}">
  <link rel="stylesheet" href="{asset_url(TEMAS_DIR / spec['slug'], prefix + 'css/styles.css')}">
  <link rel="stylesheet" href="{asset_url(TEMAS_DIR / spec['slug'], prefix + 'css/episodio.css')}">

  {json_ld(collection_ld)}
  {json_ld(breadcrumb_ld)}
</head>
<body>
  {GENERATED_MARKER}
  <a class="skip-link" href="#main">Saltar al contenido</a>

{topbar("../../", latest)}

{site_header("../../", cta, active="")}

  <main id="main">
    <div class="container">
      <nav class="ep-breadcrumb" aria-label="Migas de pan">
        <ol>
          <li><a href="../../">Inicio</a></li>
          <li aria-current="page">{escape(spec['name'])}</li>
        </ol>
      </nav>
    </div>

    <section class="hub-hero" style="--hub-accent: {attr(spec['accent'])}">
      <div class="container">
        <span class="eyebrow"><i class="fa-solid {attr(spec['icon'])}" aria-hidden="true"></i> Tema peskiter</span>
        <h1>{spec['h1_html']}</h1>
        <p class="hub-lede">{escape(description)}</p>
        <p class="hub-hero-meta"><strong>{len(members)}</strong> episodios publicados · <a href="{prefix}episodios/">Ver todo el archivo</a></p>
      </div>
    </section>

    <section class="hub-intro">
      <div class="container">
        <div class="hub-intro-body">
{intro_html}
        </div>
      </div>
    </section>
{game_html}{picks_html}
    <section class="episodes hub-episodes" id="episodios">
      <div class="episodes-bg" aria-hidden="true"></div>
      <div class="container">
        <div class="hub-section-head">
          <span class="section-kicker">Todo el tema</span>
          <h2>Todos los episodios de <span class="marker marker--orange">{escape(spec['name'])}</span></h2>
        </div>
        <div class="episode-grid">
{cards}
        </div>
      </div>
    </section>

    <section class="hub-related" aria-labelledby="hub-related-title">
      <div class="container">
        <div class="hub-section-head">
          <span class="section-kicker">Sigue explorando</span>
          <h2 id="hub-related-title">Otros <span class="marker marker--teal">temas</span></h2>
        </div>
        <ul class="hub-topics-list">
{others}
        </ul>
      </div>
    </section>
  </main>

{site_footer("../../")}

  <script src="{asset_url(TEMAS_DIR / spec['slug'], prefix + 'js/episode.js')}" defer></script>
</body>
</html>
"""


def build_home_episodes(episodes: list[dict]) -> str:
    """Bloque de tarjetas en HTML estático para la portada (sin depender de JS)."""
    ordered = sorted(episodes, key=lambda item: item.get("date", ""), reverse=True)
    cards = []
    usable = [item for item in ordered if item.get("slug")]
    for index, episode in enumerate(usable[:HOME_EPISODE_LIMIT]):
        card = episode_card(episode, index, prefix="", link_prefix="/episodios/")
        cards.extend("        " + line for line in card.splitlines())
    return "\n".join([HOME_EPISODES_START, *cards, "        " + HOME_EPISODES_END])


def latest_label(episode: dict) -> str:
    title = re.sub(r"^PYM\s+\d+\.\s*", "", str(episode.get("title", "")))
    if episode.get("n"):
        return "PYM " + str(episode["n"]) + " · " + title
    return str(episode.get("title", ""))


def update_podcast_series_ld(text: str, episodes: list[dict]) -> tuple[str, bool]:
    """Mantiene al día el hasPart del bloque PodcastSeries de index.html."""
    pattern = re.compile(
        r'(<script type="application/ld\+json">)(.*?)(</script>)', re.DOTALL
    )
    for match in pattern.finditer(text):
        if '"PodcastSeries"' not in match.group(2):
            continue
        try:
            data = json.loads(match.group(2))
        except ValueError:
            continue
        data["hasPart"] = [
            podcast_episode_ld(episode, episode_url(episode))
            for episode in episodes[:PODCAST_HAS_PART_LIMIT]
            if episode.get("slug")
        ]
        data["numberOfEpisodes"] = len(
            [episode for episode in episodes if episode.get("slug")]
        )
        if episodes:
            data["dateModified"] = max(
                (episode.get("date", "") for episode in episodes), default=""
            )
        data["keywords"] = (
            "podcast friki, series, cómics, juegos de mesa, bandas sonoras, "
            "rol, cine, videojuegos, doramas, ciencia ficción, fantasía"
        )
        return text[: match.start()] + json_ld(data) + text[match.end() :], True
    return text, False


def sync_homepage(
    episodes: list[dict],
    dry_run: bool = False,
    changed_urls: set[str] | None = None,
) -> bool:
    """Actualiza el bloque estático y los textos del último episodio en index.html."""
    ordered = sorted(episodes, key=lambda item: item.get("date", ""), reverse=True)
    try:
        old = INDEX_HTML.read_text(encoding="utf-8")
    except OSError as error:
        print("AVISO: no se pudo leer index.html.")
        print("  " + str(error))
        return False

    start = old.find(HOME_EPISODES_START)
    end = old.find(HOME_EPISODES_END)
    if start < 0 or end < 0 or end < start:
        print("AVISO: no se encontraron los marcadores de episodios en index.html.")
        return False

    new = old[:start] + build_home_episodes(ordered) + old[end + len(HOME_EPISODES_END):]
    new, series_updated = update_podcast_series_ld(new, ordered)

    if ordered:
        label = escape(latest_label(ordered[0]))
        new = re.sub(
            r'(<strong id="topbar-latest">).*?(</strong>)',
            lambda match: match.group(1) + label + match.group(2),
            new,
            count=1,
            flags=re.S,
        )
        new = re.sub(
            r'(<button[^>]*id="hero-latest"[^>]*>).*?(</button>)',
            lambda match: match.group(1) + label + match.group(2),
            new,
            count=1,
            flags=re.S,
        )

    if new == old:
        return False
    if not dry_run:
        try:
            INDEX_HTML.write_text(new, encoding="utf-8")
        except OSError as error:
            print("AVISO: no se pudo actualizar index.html.")
            print("  " + str(error))
            return False
    if changed_urls is not None:
        changed_urls.add(SITE_URL)
    print(
        "Portada actualizada: "
        + str(min(len([item for item in ordered if item.get("slug")]), HOME_EPISODE_LIMIT))
        + " episodios en HTML estático."
        + (
            " PodcastSeries.hasPart con "
            + str(min(len([item for item in ordered if item.get("slug")]), PODCAST_HAS_PART_LIMIT))
            + " episodios."
            if series_updated
            else ""
        )
    )
    return True


def find_indexnow_keys() -> list[str]:
    """Claves IndexNow válidas: archivos <clave>.txt en la raíz con ese mismo contenido."""
    keys = []
    for path in sorted(ROOT.glob("*.txt")):
        key = path.stem
        if not re.fullmatch(r"[0-9a-fA-F]{32}", key):
            continue
        try:
            content = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if content.lower() == key.lower():
            keys.append(key)
    return keys


def notify_indexnow(urls: list[str], dry_run: bool = False) -> int:
    """Envía las URLs cambiadas a IndexNow. Los errores nunca detienen la actualización."""
    unique = list(dict.fromkeys(url for url in urls if url))
    if not unique:
        return 0

    keys = find_indexnow_keys()
    if not keys:
        print("AVISO: no hay ninguna clave IndexNow válida (archivo <clave>.txt en la raíz).")
        return 0

    if dry_run:
        print(
            "IndexNow (simulación): "
            + str(len(unique))
            + " URLs a "
            + ", ".join(INDEXNOW_ENDPOINTS)
        )
        return len(unique)

    sent = 0
    for key in keys:
        payload = {
            "host": SITE_HOST,
            "key": key,
            "keyLocation": SITE_URL + key + ".txt",
            "urlList": unique,
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        for endpoint in INDEXNOW_ENDPOINTS:
            request = urllib.request.Request(
                endpoint,
                data=data,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "User-Agent": USER_AGENT,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    response.read()
                    status = response.status
            except urllib.error.HTTPError as error:
                print("AVISO: IndexNow devolvió " + str(error.code) + " en " + endpoint + ".")
                continue
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                print("AVISO: no se pudo contactar con " + endpoint + ": " + str(error))
                continue
            if status in (200, 202):
                sent += len(unique)
                print(
                    "IndexNow: "
                    + str(len(unique))
                    + " URLs enviadas a "
                    + endpoint
                    + "."
                )
            else:
                print("AVISO: IndexNow devolvió " + str(status) + " en " + endpoint + ".")
    return sent


def cleanup_stale_pages(expected: set[str], dry_run: bool = False) -> int:
    """Elimina solo páginas generadas que ya no corresponden a ningún episodio."""
    if not EPISODES_DIR.exists():
        return 0

    removed = 0
    for path in EPISODES_DIR.glob("*.html"):
        if path.name in expected:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if GENERATED_MARKER not in content:
            continue
        if not dry_run:
            try:
                path.unlink()
            except OSError:
                continue
        removed += 1
    return removed


def cleanup_stale_hubs(dry_run: bool = False) -> int:
    """Elimina carpetas de temas generadas que ya no existen en HUB_SPECS."""
    if not TEMAS_DIR.is_dir():
        return 0

    removed = 0
    keep = {spec["slug"] for spec in HUB_SPECS}
    for folder in TEMAS_DIR.iterdir():
        if not folder.is_dir() or folder.name in keep:
            continue
        page = folder / "index.html"
        try:
            content = page.read_text(encoding="utf-8")
        except OSError:
            continue
        if GENERATED_MARKER not in content:
            continue
        if not dry_run:
            try:
                shutil.rmtree(folder)
            except OSError:
                continue
        removed += 1
    return removed


def generate_site(
    episodes: list[dict],
    dry_run: bool = False,
    changed_urls: set[str] | None = None,
) -> tuple[int, int]:
    """Genera las páginas de episodio y el archivo. Devuelve (escritas, eliminadas)."""
    check_game_assets()
    ordered = sorted(episodes, key=lambda item: item.get("date", ""), reverse=True)
    latest = ordered[0] if ordered else None
    spotify_cache, spotify_updated, spotify_pending = refresh_spotify_cache(
        ordered,
        dry_run=dry_run,
    )
    spotify_available = len(ordered) - len(spotify_pending)
    if dry_run:
        if spotify_updated:
            print("URLs de Spotify que se actualizarían: " + str(spotify_updated))
    else:
        print("URLs de Spotify actualizadas: " + str(spotify_updated))
    print(
        "URLs de Spotify disponibles: "
        + str(spotify_available)
        + "/"
        + str(len(ordered))
    )
    if spotify_pending:
        print("Episodios sin URL de Spotify: " + str(len(spotify_pending)))
        print_pending("  · ", spotify_pending)

    transcripts = prepare_transcripts(ordered, dry_run=dry_run)

    written = 0
    expected = {"index.html"}
    for episode in ordered:
        if not episode.get("slug"):
            continue
        expected.add(episode["slug"] + ".html")
        spotify_url = get_spotify_episode_url(episode, spotify_cache)
        transcript = transcripts.get(
            episode_key(episode.get("link", ""), episode.get("audio", ""))
        )
        if write_if_changed(
            episode_path(episode),
            build_episode_page(episode, ordered, latest, spotify_url, transcript),
            dry_run,
        ):
            written += 1
            if changed_urls is not None:
                changed_urls.add(episode_url(episode))

    if write_if_changed(
        EPISODES_DIR / "index.html",
        build_archive_page(ordered, latest),
        dry_run,
    ):
        written += 1
        if changed_urls is not None:
            changed_urls.add(SITE_URL + "episodios/")

    removed = cleanup_stale_pages(expected, dry_run)

    hub_count = 0
    for spec in HUB_SPECS:
        members = hub_members(spec, ordered)
        if not members:
            continue
        hub_count += 1
        if write_if_changed(
            hub_path(spec),
            build_hub_page(spec, members, latest),
            dry_run,
        ):
            written += 1
            if changed_urls is not None:
                changed_urls.add(hub_url(spec))

    removed += cleanup_stale_hubs(dry_run)

    stamp_static_assets(dry_run)

    if dry_run:
        if written or removed:
            print(
                "Páginas que se generarían: "
                + str(written)
                + " · temas: "
                + str(hub_count)
                + (" · se eliminarían " + str(removed) if removed else "")
            )
    else:
        print(
            "Páginas de episodio actualizadas: "
            + str(written)
            + " · temas: "
            + str(hub_count)
            + (" · eliminadas " + str(removed) if removed else "")
        )

    return written, removed


# ---------------------------------------------------------------------------
# Portadas
# ---------------------------------------------------------------------------

def save_webp(source: Path, max_size: int = 600) -> bool:
    """Crea la versión WebP de una portada a partir del JPEG/PNG original."""
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return False
    destination = source.with_suffix(".webp")
    try:
        if destination.exists() and destination.stat().st_mtime >= source.stat().st_mtime:
            return True
        with Image.open(source) as image:
            image = image.convert("RGB")
            image.thumbnail((max_size, max_size), Image.LANCZOS)
            image.save(destination, "WEBP", quality=82, method=6)
        return True
    except Exception:
        return False


def optimize_cover(path: Path, max_size: int = 600) -> str | None:
    """Reduce la portada si hay Pillow o ffmpeg disponibles. Devuelve el método usado."""
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail((max_size, max_size), Image.LANCZOS)
            image.save(path, "JPEG", quality=84, optimize=True, progressive=True)
        save_webp(path, max_size=max_size)
        return "Pillow"
    except ImportError:
        pass
    except Exception:
        pass

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        temporary = path.with_suffix(".tmp.jpg")
        try:
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(path),
                    "-vf",
                    "scale=" + str(max_size) + ":" + str(max_size)
                    + ":force_original_aspect_ratio=decrease",
                    "-q:v",
                    "3",
                    str(temporary),
                ],
                check=True,
                timeout=120,
            )
            temporary.replace(path)
            return "ffmpeg"
        except (subprocess.SubprocessError, OSError):
            temporary.unlink(missing_ok=True)

    return None


def download_cover(url: str, destination: Path) -> str | None:
    """Descarga la portada. Devuelve el método de optimización o None si no había que descargar."""
    if destination.exists() and destination.stat().st_size > 1000:
        save_webp(destination)
        return None
    if not url:
        return None

    data = fetch_bytes(url)
    if len(data) < 1000:
        raise ValueError("la imagen descargada es demasiado pequeña")

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)

    return optimize_cover(destination) or "sin optimizar"


# ---------------------------------------------------------------------------
# Imágenes de los capítulos
# ---------------------------------------------------------------------------

def chapter_image_name(episode: dict, chapter: dict) -> str:
    """Nombre estable y local para la imagen de un capítulo."""
    extension = Path(urllib.parse.urlparse(str(chapter.get("image") or "")).path).suffix.lower()
    if extension in {".jpeg"}:
        extension = ".jpg"
    if extension not in {".jpg", ".png", ".gif", ".webp", ".avif"}:
        extension = ".jpg"
    key = episode_key(episode.get("link", ""), episode.get("audio", ""))
    return (
        "ch-"
        + key
        + "-"
        + str(chapter_seconds(chapter.get("start", "")))
        + extension
    )


def local_chapter_image(episode: dict, chapter: dict) -> str:
    """Ruta local de la imagen del capítulo si ya se ha descargado."""
    name = chapter_image_name(episode, chapter)
    if (CHAPTER_IMG_DIR / name).exists():
        return "img/chapters/" + name
    return ""


def sync_chapter_images(episodes: list[dict], dry_run: bool = False) -> int:
    """Descarga las imágenes asociadas a capítulos para servirlas desde el sitio."""
    if dry_run:
        return 0

    downloaded = 0
    for episode in episodes:
        for chapter in episode.get("chapters") or []:
            image = str(chapter.get("image") or "")
            if not re.match(r"^https?://", image, re.IGNORECASE):
                continue

            destination = CHAPTER_IMG_DIR / chapter_image_name(episode, chapter)
            if destination.exists() and destination.stat().st_size > 1000:
                continue

            try:
                data = fetch_bytes(image)
                if len(data) < 1000:
                    raise ValueError("la imagen descargada es demasiado pequeña")
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
                optimize_cover(destination, max_size=360)
                downloaded += 1
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
                print("  AVISO: no se pudo descargar la imagen del capítulo «" + chapter.get("title", "") + "»")
                print("         " + str(error))

    return downloaded



# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Añade a la web los episodios nuevos del feed de Peskito y Medio."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="muestra los episodios nuevos sin descargar ni escribir nada",
    )
    parser.add_argument(
        "--feed",
        default=FEED_URL,
        help="URL o ruta de un feed alternativo (para pruebas)",
    )
    parser.add_argument(
        "--no-indexnow",
        action="store_true",
        help="no enviar las URLs cambiadas a IndexNow",
    )
    args = parser.parse_args()

    try:
        if re.match(r"^https?://", args.feed, re.IGNORECASE):
            xml_bytes = fetch_bytes(args.feed)
        else:
            xml_bytes = Path(args.feed).read_bytes()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        print("ERROR: no se pudo descargar el feed.")
        print("  " + str(error))
        print("Comprueba tu conexión a internet y vuelve a intentarlo.")
        return 1

    feed_episodes = parse_feed(xml_bytes)
    if not feed_episodes:
        print("ERROR: el feed no contiene episodios.")
        return 1

    try:
        existing = load_existing()
    except (RuntimeError, json.JSONDecodeError) as error:
        print("ERROR: " + str(error))
        return 1

    # Reclasificar el archivo existente con las reglas actuales
    reclassified = 0
    for episode in existing:
        expected = classify(episode.get("title", ""))
        if episode.get("type") != expected:
            episode["type"] = expected
            reclassified += 1

    # Refrescar las descripciones completas con el contenido actual del feed
    feed_by_key = {
        episode_key(item["link"], item["audio"]): item for item in feed_episodes
    }
    descriptions_updated = 0
    social_updated = 0
    chapters_updated = 0
    for episode in existing:
        item = feed_by_key.get(
            episode_key(episode.get("link", ""), episode.get("audio", ""))
        )
        if not item:
            continue
        desc_html = clean_description_html(item["desc"])
        desc_text = summarize_html(desc_html)
        if episode.get("descHtml") != desc_html or episode.get("desc") != desc_text:
            episode["descHtml"] = desc_html
            episode["desc"] = desc_text
            descriptions_updated += 1
        social_uri = item.get("socialUri", "")
        if (episode.get("socialUri") or "") != social_uri:
            episode["socialUri"] = social_uri
            social_updated += 1
        chapters = item.get("chapters", [])
        if (episode.get("chapters") or []) != chapters:
            episode["chapters"] = chapters
            chapters_updated += 1

    slugs_updated = ensure_slugs(existing)

    known_keys = {
        episode_key(episode.get("link", ""), episode.get("audio", ""))
        for episode in existing
    }
    next_id = max((episode.get("id", 0) for episode in existing), default=0) + 1

    new_episodes: list[tuple[str, dict]] = []
    for item in feed_episodes:
        key = episode_key(item["link"], item["audio"])
        if key in known_keys:
            continue

        desc_html = clean_description_html(item["desc"])
        new_episodes.append(
            (
                key,
                {
                    "id": next_id,
                    "n": episode_number(item["title"]),
                    "type": classify(item["title"]),
                    "title": item["title"],
                    "date": item["_iso"],
                    "duration": item["duration"],
                    "link": item["link"],
                    "img": "img/episodes/ep-" + key + ".jpg",
                    "audio": item["audio"],
                    "socialUri": item.get("socialUri", ""),
                    "chapters": item.get("chapters", []),
                    "desc": summarize_html(desc_html),
                    "descHtml": desc_html,
                    "_image_url": item["image"],
                },
            )
        )
        known_keys.add(key)
        next_id += 1

    if not new_episodes:
        changed = (
            reclassified
            + descriptions_updated
            + social_updated
            + chapters_updated
            + slugs_updated
        )
        if changed and args.dry_run:
            if reclassified:
                print(
                    "Episodios que se reclasificarían con las reglas actuales: "
                    + str(reclassified)
                )
            if descriptions_updated:
                print(
                    "Descripciones que se actualizarían desde el feed: "
                    + str(descriptions_updated)
                )
            if social_updated:
                print(
                    "Enlaces sociales que se actualizarían desde el feed: "
                    + str(social_updated)
                )
            if chapters_updated:
                print(
                    "Capítulos que se actualizarían desde el feed: "
                    + str(chapters_updated)
                )
            if slugs_updated:
                print("Páginas de episodio a las que se asignaría slug: " + str(slugs_updated))
        elif changed:
            try:
                write_episodes(existing)
            except OSError as error:
                print("ERROR: no se pudo escribir js/episodes.js.")
                print("  " + str(error))
                return 1
            if reclassified:
                print(
                    "Episodios reclasificados con las reglas actuales: "
                    + str(reclassified)
                )
            if descriptions_updated:
                print(
                    "Descripciones actualizadas desde el feed: "
                    + str(descriptions_updated)
                )
            if social_updated:
                print(
                    "Enlaces sociales actualizados desde el feed: "
                    + str(social_updated)
                )
            if chapters_updated:
                print("Capítulos actualizados desde el feed: " + str(chapters_updated))
            if slugs_updated:
                print("Slugs asignados: " + str(slugs_updated))
        chapter_images = sync_chapter_images(existing, args.dry_run)
        if chapter_images:
            print("Imágenes de capítulos descargadas: " + str(chapter_images))
        changed_urls: set[str] = set()
        generate_site(existing, args.dry_run, changed_urls)
        sync_homepage(existing, args.dry_run, changed_urls)
        sync_sitemap(existing, changed_urls, args.dry_run)
        if not args.no_indexnow:
            notify_indexnow(sorted(changed_urls), args.dry_run)
        print("Todo al día: no hay episodios nuevos en el feed.")
        print("Episodios en la web: " + str(len(existing)))
        return 0

    print("Episodios nuevos detectados: " + str(len(new_episodes)))
    for key, episode in new_episodes:
        number = "PYM " + str(episode["n"]) if episode["n"] else "Sin número"
        print("  + " + number + " · " + episode["title"])
        print("    " + episode["date"] + " · " + episode["type"] + " · " + episode["duration"])

    if args.dry_run:
        print("")
        print("Simulación: no se ha descargado ni modificado ningún archivo.")
        return 0

    # Descargar portadas nuevas
    downloaded = 0
    for key, episode in new_episodes:
        destination = IMG_DIR / ("ep-" + key + ".jpg")
        try:
            method = download_cover(episode["_image_url"], destination)
            if method:
                downloaded += 1
                size_kb = round(destination.stat().st_size / 1024)
                detail = "" if method == "sin optimizar" else " (optimizada con " + method + ")"
                print(
                    "  Portada descargada: "
                    + destination.relative_to(ROOT).as_posix()
                    + detail
                    + " · "
                    + str(size_kb)
                    + " KB"
                )
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            print("  AVISO: no se pudo descargar la portada de " + episode["title"])
            print("         " + str(error))
            episode["img"] = FALLBACK_IMG

    # Quitar campos auxiliares y ordenar por fecha (más reciente primero)
    for _, episode in new_episodes:
        episode.pop("_image_url", None)

    merged = [episode for _, episode in new_episodes] + existing
    merged.sort(key=lambda episode: episode.get("date", ""), reverse=True)
    ensure_slugs(merged)

    try:
        write_episodes(merged)
    except OSError as error:
        print("ERROR: no se pudo escribir js/episodes.js.")
        print("  " + str(error))
        return 1

    FEED_XML.write_bytes(xml_bytes)

    raw = []
    for item in feed_episodes:
        raw.append(
            {
                "title": item["title"],
                "link": item["link"],
                "date": item["date"],
                "duration": item["duration"],
                "image": item["image"],
                "audio": item["audio"],
                "chapters": item.get("chapters", []),
                "desc": item["desc"],
            }
        )
    RAW_JSON.write_text(
        json.dumps(raw, ensure_ascii=False, indent=4),
        encoding="utf-8",
    )

    chapter_images = sync_chapter_images(merged, args.dry_run)
    if chapter_images:
        print("Imágenes de capítulos descargadas: " + str(chapter_images))

    changed_urls: set[str] = set()
    generate_site(merged, args.dry_run, changed_urls)
    sync_homepage(merged, args.dry_run, changed_urls)
    sync_sitemap(merged, changed_urls, args.dry_run)
    if not args.no_indexnow:
        notify_indexnow(sorted(changed_urls), args.dry_run)

    print("")
    print("Listo. La web ya tiene " + str(len(merged)) + " episodios.")
    print("Portadas nuevas descargadas: " + str(downloaded))
    if descriptions_updated:
        print("Descripciones actualizadas desde el feed: " + str(descriptions_updated))
    if social_updated:
        print("Enlaces sociales actualizados desde el feed: " + str(social_updated))
    if chapters_updated:
        print("Capítulos actualizados desde el feed: " + str(chapters_updated))
    print("Archivos actualizados: index.html, js/episodes.js, episodios/ y sitemap.xml")
    print("")
    print("El workflow de GitHub Actions publicará los cambios automáticamente.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
