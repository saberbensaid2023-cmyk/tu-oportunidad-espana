import json
import uuid
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import time

FEEDS = {
    "Administración": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Administracion.xml",
    "Agricultura y alimentación": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Agricultura_Jardineria_Alimentacion.xml",
    "Almacenes y logística": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Almacenes_Reponedores.xml",
    "Aprendices y primer empleo": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Aprendices_PrimerEmpleo.xml",
    "Arquitectura y diseño": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Arquitectura_Diseno.xml",
    "Comercial y ventas": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Comercial_Ventas.xml",
    "Comunicación y cultura": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Comunicacion_Cultura_Entretenimiento.xml",
    "Conductores y transporte": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Conductores_Transporte.xml",
    "Construcción": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Construccion.xml",
    "Dependientes y comercio": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Dependientes_Informacion.xml",
    "Derecho y ciencias sociales": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Derecho_Psicologia_CienciasSociales.xml",
    "Directivos": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Directivos.xml",
    "Educación y servicios sociales": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Educacion_ServiciosSociales.xml",
    "Electricidad y energía": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Electricidad_Electronica_Energia.xml",
    "Fábricas e industria": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Fabricas_Industria.xml",
    "Hostelería y turismo": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Hosteleria_Turismo.xml",
    "Informática y telecomunicaciones": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Informatica_Telecomunicaciones.xml",
    "Ingeniería y calidad": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Ingenieria_Calidad_Ciencias.xml",
    "Limpieza y cuidados": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Limpieza_CuidadoDePersonas.xml",
    "Metal y mecánica": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Metal_Mecanica.xml",
    "Peluquería y estética": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Peluqueria_Estetica.xml",
    "Salud y deporte": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Salud_Deporte.xml",
    "Vigilancia y servicios": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Vigilancia_Servicios.xml",
    "Ofertas para primer empleo": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Ofertas_PrimerEmpleo.xml",
    "Ofertas para personas con discapacidad": "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Ofertas_Discapacitados.xml",
}
EURES_REGIONS = {
    # Country-level EURES search complements the 19 regional searches and can catch nationwide / broadly located Spanish vacancies.
    "es": "España (búsqueda nacional)",
    "es11": "Galicia", "es12": "Asturias", "es13": "Cantabria",
    "es21": "País Vasco", "es22": "Navarra", "es23": "La Rioja",
    "es24": "Aragón", "es30": "Madrid", "es41": "Castilla y León",
    "es42": "Castilla-La Mancha", "es43": "Extremadura",
    "es51": "Cataluña", "es52": "Comunidad Valenciana",
    "es53": "Illes Balears", "es61": "Andalucía", "es62": "Murcia",
    "es63": "Ceuta", "es64": "Melilla", "es70": "Canarias"
}
NUTS3_PROVINCES = {
    "ES111": "A Coruña", "ES112": "Lugo", "ES113": "Ourense", "ES114": "Pontevedra",
    "ES120": "Asturias", "ES130": "Cantabria", "ES211": "Álava", "ES212": "Gipuzkoa",
    "ES213": "Bizkaia", "ES220": "Navarra", "ES230": "La Rioja",
    "ES241": "Huesca", "ES242": "Teruel", "ES243": "Zaragoza", "ES300": "Madrid",
    "ES411": "Ávila", "ES412": "Burgos", "ES413": "León", "ES414": "Palencia",
    "ES415": "Salamanca", "ES416": "Segovia", "ES417": "Soria", "ES418": "Valladolid", "ES419": "Zamora",
    "ES421": "Albacete", "ES422": "Ciudad Real", "ES423": "Cuenca", "ES424": "Guadalajara", "ES425": "Toledo",
    "ES431": "Badajoz", "ES432": "Cáceres",
    "ES511": "Barcelona", "ES512": "Girona", "ES513": "Lleida", "ES514": "Tarragona",
    "ES521": "Alicante", "ES522": "Castellón", "ES523": "Valencia", "ES531": "Illes Balears",
    "ES611": "Almería", "ES612": "Cádiz", "ES613": "Córdoba", "ES614": "Granada",
    "ES615": "Huelva", "ES616": "Jaén", "ES617": "Málaga", "ES618": "Sevilla",
    "ES620": "Murcia", "ES630": "Ceuta", "ES640": "Melilla",
    "ES705": "Las Palmas", "ES706": "Santa Cruz de Tenerife"
}
PROVINCES = {
    "Huelva": ["huelva", "moguer", "lepe", "ayamonte", "isla cristina", "alosno", "cartaya", "palos de la frontera", "trigueros", "bollullos par del condado", "rociana", "la palma del condado", "san juan del puerto", "punta umbria", "punta umbría", "aracena", "valverde del camino", "nerva", "cortegana"],
    "Sevilla": ["sevilla", "dos hermanas", "alcala de guadaira", "utrera", "carmona", "ecija", "mairena"],
    "Cádiz": ["cadiz", "cádiz", "jerez", "algeciras", "san fernando", "chiclana", "el puerto de santa maria", "rota", "arcos"],
    "Córdoba": ["cordoba", "córdoba", "lucena", "puente genil", "montilla"],
    "Málaga": ["malaga", "málaga", "marbella", "fuengirola", "antequera", "estepona", "torremolinos", "ronda"],
    "Granada": ["granada", "motril", "almunecar", "baza", "guadix"],
    "Almería": ["almeria", "almería", "el ejido", "roquetas", "nijar", "vera", "adraa"],
    "Jaén": ["jaen", "jaén", "ubeda", "baeza", "andujar"],
    "Asturias": ["asturias", "oviedo", "gijon", "aviles"],
    "A Coruña": ["a coruña", "coruna", "santiago de compostela", "ferrol"],
    "Álava": ["alava", "álava", "vitoria"],
    "Albacete": ["albacete", "hellin", "villarrobledo"],
    "Alicante": ["alicante", "elche", "benidorm", "torrevieja", "alcoy"],
    "Ávila": ["avila", "ávila"],
    "Badajoz": ["badajoz", "merida", "mérida", "don benito"],
    "Barcelona": ["barcelona", "terrassa", "sabadell", "badalona", "hospitalet"],
    "Bizkaia": ["bizkaia", "vizcaya", "bilbao", "barakaldo"],
    "Burgos": ["burgos", "miranda de ebro"],
    "Cáceres": ["caceres", "cáceres", "plasencia"],
    "Cantabria": ["cantabria", "santander", "torrelavega"],
    "Castellón": ["castellon", "castellón", "vila-real"],
    "Ciudad Real": ["ciudad real", "puertollano", "tomelloso"],
    "Cuenca": ["cuenca"],
    "Girona": ["girona", "gerona", "figueres"],
    "Guadalajara": ["guadalajara"],
    "Gipuzkoa": ["gipuzkoa", "guipuzcoa", "san sebastian", "donostia", "irun"],
    "Huesca": ["huesca", "monzon", "barbastro"],
    "La Rioja": ["la rioja", "logrono", "logroño", "calahorra"],
    "Las Palmas": ["las palmas", "gran canaria", "lanzarote", "fuerteventura"],
    "León": ["leon", "león", "ponferrada"],
    "Lleida": ["lleida", "lerida"],
    "Lugo": ["lugo", "monforte de lemos"],
    "Madrid": ["madrid", "alcala de henares", "mostoles", "getafe", "leganes", "fuenlabrada"],
    "Navarra": ["navarra", "pamplona", "tudela"],
    "Ourense": ["ourense", "orense"],
    "Palencia": ["palencia"],
    "Pontevedra": ["pontevedra", "vigo", "vilagarcia"],
    "Salamanca": ["salamanca"],
    "Santa Cruz de Tenerife": ["tenerife", "santa cruz de tenerife", "la laguna"],
    "Segovia": ["segovia"],
    "Soria": ["soria"],
    "Tarragona": ["tarragona", "reus", "tortosa"],
    "Teruel": ["teruel"],
    "Toledo": ["toledo", "talavera de la reina"],
    "Valencia": ["valencia", "torrent", "gandia", "paterna"],
    "Valladolid": ["valladolid"],
    "Zamora": ["zamora"],
    "Zaragoza": ["zaragoza"],
    "Ceuta": ["ceuta"],
    "Melilla": ["melilla"],
    "Illes Balears": ["illes balears", "islas baleares", "palma", "manacor", "ibiza", "eivissa", "menorca"],
    "Murcia": ["murcia", "cartagena", "lorca", "molina de segura"],
}
def fetch_eures_region(code, region_name):
    endpoint = 'https://europa.eu/eures/api/jv-searchengine/public/jv-search/search'
    found = []
    for page in range(1, 11):
        body = {
            'resultsPerPage': 50, 'page': page, 'sortSearch': 'MOST_RECENT',
            'keywords': [], 'publicationPeriod': None,
            'occupationUris': [], 'skillUris': [], 'requiredExperienceCodes': [],
            'positionScheduleCodes': [], 'sectorCodes': [], 'educationAndQualificationLevelCodes': [],
            'positionOfferingCodes': [], 'locationCodes': [code], 'euresFlagCodes': [],
            'otherBenefitsCodes': [], 'requiredLanguages': [], 'minNumberPost': None,
            'sessionId': 'tu-oportunidad-' + uuid.uuid4().hex,
            'userPreferredLanguage': 'es', 'requestLanguage': 'es'
        }
        req = Request(endpoint, data=json.dumps(body).encode('utf-8'), headers={
            'Content-Type': 'application/json', 'Accept': 'application/json',
            'User-Agent': 'TuOportunidadEspana/1.0'})
        last_error = None
        for attempt in range(2):
            try:
                with urlopen(req, timeout=20) as response:
                    data = json.loads(response.read().decode('utf-8'))
                last_error = None
                break
            except HTTPError as exc:
                body = exc.read().decode('utf-8', errors='replace').strip()
                detail = f"HTTP {exc.code}"
                if body:
                    detail += f": {body[:300]}"
                last_error = RuntimeError(detail)
                # A malformed request (4xx other than rate limiting) will not
                # become valid by retrying the same payload.
                if 400 <= exc.code < 500 and exc.code != 429:
                    raise last_error from exc
            except Exception as exc:
                last_error = exc
        if last_error:
            raise last_error
        vacancies = data.get('jvs', [])
        if not vacancies:
            break
        for item in vacancies:
            title = re.sub(r'\s+', ' ', item.get('title', '')).strip()
            desc = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', item.get('description', ''))).strip()
            vid = item.get('id', '')
            if not title or not vid:
                continue
            now = datetime.now(timezone.utc)
            def parse_eures_date(value):
                if value in (None, ''):
                    return None
                try:
                    numeric = float(value)
                    seconds = numeric / 1000 if numeric > 100000000000 else numeric
                    return datetime.fromtimestamp(seconds, tz=timezone.utc)
                except (TypeError, ValueError, OverflowError, OSError):
                    try:
                        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
                        if parsed.tzinfo is None:
                            parsed = parsed.replace(tzinfo=timezone.utc)
                        return parsed.astimezone(timezone.utc)
                    except (TypeError, ValueError, OverflowError):
                        return None
            published = parse_eures_date(item.get('creationDate'))
            deadline = next((parsed for field in ('expirationDate', 'expirationDateTime', 'applicationDeadline', 'deadline', 'endDate')
                             if (parsed := parse_eures_date(item.get(field))) is not None), None)
            # Match the compact-cache policy: an older listing remains eligible while
            # its application deadline is still open; otherwise require a verifiable
            # publication date inside the 30-day freshness window.
            if deadline and deadline.date() < now.date():
                continue
            if (not published or published < now - timedelta(days=MAX_AGE_DAYS)) and not deadline:
                continue
            locmap = item.get('locationMap') or {}
            codes = [str(c).upper() for vals in locmap.values() if isinstance(vals, list) for c in vals]
            provinces = sorted({NUTS3_PROVINCES[c] for c in codes if c in NUTS3_PROVINCES})
            found.append({
                'title': title[:240], 'description': desc[:900],
                'url': 'https://europa.eu/eures/portal/jv-se/jv-details/' + vid + '?lang=es',
                'sector': 'EURES — ' + region_name,
                'published': published.isoformat() if published else '',
                'deadline': deadline.isoformat() if deadline else '', 'province_hits': provinces,
                'checked_at': datetime.now(timezone.utc).isoformat(),
                'availability': 'eures_current_listing', 'source': 'EURES / Autoridad Laboral Europea'
            })
        if len(vacancies) < 50:
            break
    return found

MAX_AGE_DAYS = 30
OUT = Path("jobs_cache.json")

def text(node, names):
    for name in names:
        found = node.find(".//" + name)
        if found is not None and found.text:
            return re.sub(r"\s+", " ", found.text).strip()
    return ""

def parse_date(value):
    if not value:
        return None
    value = value.strip()
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None

def probe_rss_host():
    """Probe independent category feeds; one broken category must not disable all 25 RSS sources."""
    probe_sectors = ("Construcción", "Agricultura y alimentación", "Hostelería y turismo")
    errors = []
    for sector in probe_sectors:
        url = FEEDS.get(sector)
        if not url:
            continue
        req = Request(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; TuOportunidadEspana/1.2)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
            "Cache-Control": "no-cache"
        })
        try:
            with urlopen(req, timeout=8) as response:
                response.read(64)
            return ""
        except HTTPError as exc:
            # Any HTTP response other than a server failure proves the host is reachable.
            # Let each category report its own 4xx/429 response during the real fetch.
            if exc.code < 500:
                return ""
            errors.append(f"{sector}: HTTP {exc.code}")
        except Exception as exc:
            errors.append(f"{sector}: {type(exc).__name__}: {str(exc)[:100]}")
    return "All representative RSS feeds failed: " + "; ".join(errors)[:180]


def fetch_one(source):
    sector, url = source
    now = datetime.now(timezone.utc)
    req = Request(url, headers={"User-Agent": "TuOportunidadEspana/1.0"})
    root = None
    last_error = None
    # Public employment RSS endpoints can be slow or intermittently unavailable.
    # Retry with a short backoff instead of marking a source failed after one timeout.
    for attempt in range(2):
        try:
            with urlopen(req, timeout=12) as response:
                root = ET.fromstring(response.read())
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            if attempt < 1:
                time.sleep(2)
    if last_error:
        raise last_error
    items = root.findall(".//item") or root.findall(".//{*}entry")
    result = []
    for item in items:
        title = text(item, ["title", "{*}title"])
        desc = text(item, ["description", "{*}summary", "{*}content"])
        link = text(item, ["link", "{*}link"])
        if not link:
            node = item.find("{*}link")
            if node is not None:
                link = node.attrib.get("href", "")
        if not title or not link:
            continue
        pub_raw = text(item, ["pubDate", "{*}published", "{*}updated", "{*}date", "{*}publicationDate"])
        published = parse_date(pub_raw)
        if published and published < now - timedelta(days=MAX_AGE_DAYS):
            continue
        expiry_raw = text(item, ["expirationDate", "expiryDate", "deadline", "applicationDeadline", "fechaFin", "fecha_fin", "fechaFinInscripcion", "finInscripcion", "{*}expirationDate", "{*}deadline"])
        expiry = parse_date(expiry_raw)
        if expiry and expiry.date() < now.date():
            continue
        searchable = " " + re.sub(r"[^a-z0-9áéíóúüñ]+", " ", (title + " " + desc).lower()) + " "
        province_hits = []
        for province, terms in PROVINCES.items():
            if any((" " + re.sub(r"[^a-z0-9áéíóúüñ]+", " ", term.lower()).strip() + " ") in searchable for term in terms):
                province_hits.append(province)
        result.append({
            "title": title[:240], "description": desc[:900], "url": link,
            "sector": sector, "published": published.isoformat() if published else "",
            "deadline": expiry.isoformat() if expiry else "", "province_hits": province_hits,
            "checked_at": now.isoformat(),
            "availability": "deadline_not_expired" if expiry else "source_listed_not_confirmed",
            "source": "Portal Único de Empleo / Sistema Nacional de Empleo"
        })
    return result

def listing_is_current(item, now):
    """Keep recent listings and older listings with a still-open application deadline."""
    if not isinstance(item, dict):
        return False
    published = parse_date(str(item.get("published") or ""))
    deadline = parse_date(str(item.get("deadline") or ""))
    if deadline and deadline.date() < now.date():
        return False
    if deadline and deadline.date() >= now.date():
        return True
    return bool(published and published >= now - timedelta(days=MAX_AGE_DAYS))


def build_cache_payload(jobs, errors, now, previous=None, source_count=None):
    """Keep useful fallback listings without allowing stale or expired jobs to live forever."""
    source_count = source_count if source_count is not None else len(FEEDS) + len(EURES_REGIONS)
    previous = previous if isinstance(previous, dict) else {}
    previous_jobs = previous.get("jobs", [])
    if not isinstance(previous_jobs, list):
        previous_jobs = []
    failed_sectors = {item.get("sector") for item in errors}
    fresh_jobs = list(jobs)
    # Failed feeds may retain only verifiably recent listings or listings with an open deadline.
    retained = [
        item for item in previous_jobs
        if item.get("sector") in failed_sectors and listing_is_current(item, now)
    ]
    combined = []
    seen = set()
    for item in fresh_jobs + retained:
        key = item.get("url") or (item.get("title", "") + item.get("sector", ""))
        if key not in seen:
            seen.add(key)
            combined.append(item)
    if not fresh_jobs and previous_jobs:
        # Even when every source returns no jobs, age out expired and unverifiable fallback entries.
        valid_previous = [item for item in previous_jobs if listing_is_current(item, now)]
        payload = dict(previous)
        payload["jobs"] = sorted(valid_previous, key=lambda x: x.get("published") or "", reverse=True)
        payload["last_attempt_at"] = now.isoformat()
        payload["source_count"] = source_count
        payload["successful_sources"] = max(0, source_count - len(errors))
        payload["source_errors"] = errors
        payload["retained_failed_source_jobs"] = len(valid_previous)
        payload["warning"] = (
            "No se recibieron anuncios nuevos; se conserva solo la caché vigente."
            if len(errors) < source_count else
            "No se pudo actualizar ninguna fuente; se conserva solo la caché vigente."
        )
        return payload
    return {
        "updated_at": now.isoformat(),
        "max_age_days": MAX_AGE_DAYS,
        "source_count": source_count,
        "successful_sources": max(0, source_count - len(errors)),
        "jobs": sorted(combined, key=lambda x: x.get("published") or "", reverse=True),
        "source_errors": errors,
        "retained_failed_source_jobs": len(retained)
    }


def main():
    now = datetime.now(timezone.utc)
    previous = {}
    if OUT.exists():
        try:
            candidate = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(candidate, dict) and isinstance(candidate.get("jobs"), list):
                previous = candidate
        except Exception:
            previous = {}
    jobs, errors, seen = [], [], set()
    # The official RSS categories share a host, but individual feed paths can fail independently.
    # Probe several representative categories before deciding the whole host is unavailable.
    # Failed categories retain their last known listings; EURES refreshes independently.
    rss_host_error = probe_rss_host()
    if rss_host_error:
        print("RSS_HOST_PREFLIGHT_FAILED: " + rss_host_error)
        for sector in FEEDS:
            errors.append({"sector": sector, "error": "RSSHostUnavailable", "detail": rss_host_error[:180]})
    with ThreadPoolExecutor(max_workers=4) as rss_pool, ThreadPoolExecutor(max_workers=8) as eures_pool:
        futures = {}
        if not rss_host_error:
            for source in FEEDS.items():
                futures[rss_pool.submit(fetch_one, source)] = source[0]
        for code, region_name in EURES_REGIONS.items():
            futures[eures_pool.submit(fetch_eures_region, code, region_name)] = "EURES " + region_name
        for future in as_completed(futures):
            sector = futures[future]
            try:
                for job in future.result():
                    key = re.sub(r"[^a-z0-9]", "", (job["title"] + job["url"]).lower())
                    if key not in seen:
                        seen.add(key)
                        jobs.append(job)
            except Exception as exc:
                errors.append({"sector": sector, "error": type(exc).__name__, "detail": str(exc)[:180]})
    payload = build_cache_payload(jobs, errors, now, previous)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Sources OK: {len(FEEDS) + len(EURES_REGIONS)-len(errors)}/{len(FEEDS) + len(EURES_REGIONS)}; recent listings: {len(jobs)}; failed sources: {len(errors)}")
    for error in errors:
        print("SOURCE ERROR " + error["sector"] + ": " + error.get("error", "") + " " + error.get("detail", ""))

if __name__ == "__main__":
    main()
