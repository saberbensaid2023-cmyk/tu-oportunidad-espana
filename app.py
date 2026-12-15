import os
import logging
import re
import html
import xml.etree.ElementTree as ET

import requests
from flask import Flask, request, jsonify

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

TOKEN = os.environ["TELEGRAM_INFO_BOT_TOKEN"]
PUBLIC_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
API = f"https://api.telegram.org/bot{TOKEN}"

SECTIONS = {
    "ayudas": ("💶 Ayudas y subvenciones", "Encuentra ayudas públicas y comprueba siempre los requisitos, plazos e ingresos permitidos.\n\n• Ayudas generales y convocatorias estatales.\n• Prestaciones y subsidios por desempleo.\n• Ingreso Mínimo Vital y Seguridad Social.\n• Becas y ayudas al estudio.\n\nImportante: presentar una solicitud no garantiza que la ayuda sea concedida."),
    "noticias": ("📰 Noticias de España", "Consulta información y cambios oficiales antes de compartirlos.\n\n• Normas publicadas en el BOE.\n• Comunicados del Gobierno de España.\n• Noticias y servicios de la Junta de Andalucía.\n\nConsejo: comprueba la fecha y la fuente original; no te fíes solo de titulares o mensajes reenviados."),
    "empleo": ("💼 Ofertas de empleo", "Selecciona un sector para consultar ofertas publicadas en el Portal Único de Empleo del Sistema Nacional de Empleo."),
    "residencia": ("🪪 Extranjería y residencia", "Información oficial para orientarte en trámites de extranjería.\n\n• Autorizaciones iniciales y modificaciones.\n• Renovaciones y documentación.\n• Cita previa para huellas y trámites de Policía.\n• Consulta del estado de expedientes.\n\nAntes de presentar nada, revisa la hoja informativa y los requisitos vigentes. Los plazos y documentos dependen de tu autorización y situación. Este bot ofrece orientación general, no asesoramiento jurídico individual."),
    "estudios": ("🎓 Formación y estudios", "Busca formación gratuita o subvencionada y acredita tus competencias.\n\n• Formación Profesional y certificados profesionales.\n• Cursos para personas desempleadas u ocupadas.\n• Becas y ayudas al estudio.\n• CV y perfil profesional europeo (Europass).\n\nComprueba con el centro si hay plazas, si el curso es gratuito y qué requisitos de acceso tiene."),
}

SECTION_LINKS = {
    "ayudas": [
        ("🔎 Buscador oficial de ayudas", "https://administracion.gob.es/pagFront/empleoBecas/ayudasSubvenciones.htm"),
        ("💼 Prestaciones y subsidios SEPE", "https://www.sepe.es/"),
        ("🏠 Ingreso Mínimo Vital", "https://www.seg-social.es/"),
        ("🎓 Becas de educación", "https://www.becaseducacion.gob.es/"),
        ("🇦🇩 Ayudas Junta de Andalucía", "https://www.juntadeandalucia.es/servicios.html"),
    ],
    "noticias": [
        ("📜 Boletín Oficial del Estado", "https://www.boe.es/"),
        ("🏛️ La Moncloa", "https://www.lamoncloa.gob.es/"),
        ("🇦🇩 Junta de Andalucía", "https://www.juntadeandalucia.es/organismos.html"),
        ("📰 Agencia EFE", "https://efe.com/"),
    ],
    "residencia": [
        ("🪪 Portal oficial de Inmigración", "https://www.inclusion.gob.es/web/migraciones/"),
        ("📅 Cita previa Extranjería / Policía", "https://sede.administracionespublicas.gob.es/pagina/index/directorio/icpplus"),
        ("📂 Consulta estado de expediente", "https://sede.administracionespublicas.gob.es/infoext2/"),
        ("💻 Sede electrónica", "https://sede.administracionespublicas.gob.es/"),
        ("📋 Formularios oficiales", "https://www.inclusion.gob.es/web/migraciones/modelos-generales"),
    ],
    "estudios": [
        ("🎓 Formación Profesional - TodoFP", "https://www.todofp.es/"),
        ("📚 Becas y ayudas", "https://www.becaseducacion.gob.es/"),
        ("🧰 Cursos y formación SAE", "https://www.juntadeandalucia.es/organismos/sae/areas/formacion.html"),
        ("🧑‍🏭 Formación para el empleo - SEPE", "https://www.sepe.es/"),
        ("🌍 Europass - CV europeo", "https://europa.eu/europass/es"),
    ],
}

JOB_FEEDS = {
    "job_agri": ("🌱 Agricultura y alimentación", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Agricultura_Jardineria_Alimentacion.xml"),
    "job_warehouse": ("📦 Almacenes y reponedores", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Almacenes_Reponedores.xml"),
    "job_hotel": ("🏨 Hostelería y turismo", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Hosteleria_Turismo.xml"),
    "job_clean": ("🧹 Limpieza y cuidados", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Limpieza_CuidadoDePersonas.xml"),
    "job_metal": ("🔧 Metal y mecánica", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Metal_Mecanica.xml"),
    "job_drivers": ("🚚 Conductores y transporte", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Conductores_Transporte.xml"),
    "job_build": ("🏗️ Construcción", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Construccion.xml"),
}

def keyboard():
    labels = [("ayudas", "💶 Ayudas y subvenciones"), ("noticias", "📰 Noticias de España"),
              ("empleo", "💼 Ofertas de empleo"), ("residencia", "🪪 Extranjería y residencia"),
              ("estudios", "🎓 Formación y estudios")]
    return {"inline_keyboard": [[{"text": label, "callback_data": key}] for key, label in labels]}

def jobs_keyboard():
    rows = [[{"text": label, "callback_data": key}] for key, (label, _) in JOB_FEEDS.items()]
    rows.append([{"text": "⬅️ Volver al menú", "callback_data": "menu"}])
    return {"inline_keyboard": rows}

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def fetch_jobs(key):
    label, url = JOB_FEEDS[key]
    response = requests.get(url, timeout=15, headers={"User-Agent": "TuOportunidadEspana/1.0"})
    response.raise_for_status()
    root = ET.fromstring(response.content)
    items = root.findall(".//item")
    if not items:
        items = root.findall(".//{*}entry")
    lines = [label, "Ofertas recientes del Portal Único de Empleo (ámbito estatal):", ""]
    count = 0
    for item in items[:5]:
        title = clean_text(item.findtext("title") or item.findtext("{*}title"))
        link = clean_text(item.findtext("link") or "")
        if not link:
            link_node = item.find("{*}link")
            if link_node is not None:
                link = link_node.attrib.get("href", "")
        description = clean_text(item.findtext("description") or item.findtext("{*}summary") or "")
        date = clean_text(item.findtext("pubDate") or item.findtext("{*}published") or "")
        if not title:
            continue
        count += 1
        lines.append(f"{count}. {title}")
        if date:
            lines.append(f"Fecha: {date}")
        if description:
            lines.append(description[:350])
        if link:
            lines.append(f"Inscripción / detalles: {link}")
        lines.append("")
    if count == 0:
        return label + "\nNo se han podido leer ofertas en este momento. Inténtalo más tarde o consulta el portal oficial."
    lines.append("Fuente oficial RSS: Portal Único de Empleo / Sistema Nacional de Empleo.")
    lines.append("Comprueba los requisitos y que el plazo siga abierto antes de solicitar.")
    return "\n".join(lines)[:4000]

def tg(method, payload):
    r = requests.post(f"{API}/{method}", json=payload, timeout=20)
    r.raise_for_status()
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram API error: {data}")
    return data.get("result")

app = Flask(__name__)

@app.get("/")
def health():
    return "Tu Oportunidad España está activa", 200

@app.post("/telegram")
def telegram_webhook():
    if WEBHOOK_SECRET and request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        return "Forbidden", 403
    update = request.get_json(silent=True) or {}
    try:
        message = update.get("message") or update.get("edited_message")
        if message and message.get("text", "").split(" ", 1)[0] in ("/start", "/help"):
            chat_id = message["chat"]["id"]
            tg("sendMessage", {"chat_id": chat_id,
                "text": "🇪🇸 ¡Bienvenido/a a Tu Oportunidad España!\n\nElige una sección:",
                "reply_markup": keyboard()})
        callback = update.get("callback_query")
        if callback:
            tg("answerCallbackQuery", {"callback_query_id": callback["id"]})
            data = callback.get("data", "")
            msg = callback.get("message", {})
            chat_id = msg.get("chat", {}).get("id")
            message_id = msg.get("message_id")
            if data == "menu":
                text = "🇪🇸 Tu Oportunidad España\n\nElige una sección:"
                markup = keyboard()
            elif data == "empleo":
                text = SECTIONS["empleo"][0] + "\n\n" + SECTIONS["empleo"][1]
                markup = jobs_keyboard()
            elif data in JOB_FEEDS:
                try:
                    text = fetch_jobs(data)
                except Exception:
                    log.exception("Could not fetch employment RSS feed: %s", data)
                    text = (JOB_FEEDS[data][0]
                            + "\n\nNo podemos cargar las ofertas en directo en este momento."
                            + "\nPuedes consultar y solicitar ofertas en el portal oficial gratuito Empléate:"
                            + "\nhttps://empleate.gob.es/empleo/")
                    markup = {"inline_keyboard": [
                        [{"text": "🔎 Buscar ofertas oficiales", "url": "https://empleate.gob.es/empleo/"}],
                        [{"text": "⬅️ Sectores de empleo", "callback_data": "empleo"}],
                        [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                    ]}
                else:
                    markup = {"inline_keyboard": [[{"text": "⬅️ Sectores de empleo", "callback_data": "empleo"}],
                                                   [{"text": "🏠 Menú principal", "callback_data": "menu"}]]}
            elif data in SECTIONS:
                title, body = SECTIONS[data]
                text = title + "\n\n" + body
                rows = [[{"text": label, "url": url}] for label, url in SECTION_LINKS.get(data, [])]
                rows.append([{"text": "⬅️ Volver al menú", "callback_data": "menu"}])
                markup = {"inline_keyboard": rows}
            else:
                return jsonify({"ok": True})
            tg("editMessageText", {"chat_id": chat_id, "message_id": message_id,
                                   "text": text, "reply_markup": markup,
                                   "disable_web_page_preview": True})
    except Exception:
        log.exception("Error processing Telegram update")
    return jsonify({"ok": True})

if PUBLIC_URL:
    result = tg("setWebhook", {"url": PUBLIC_URL + "/telegram",
        "secret_token": WEBHOOK_SECRET} if WEBHOOK_SECRET else {"url": PUBLIC_URL + "/telegram"})
    log.info("Telegram webhook configured: %s", result)
