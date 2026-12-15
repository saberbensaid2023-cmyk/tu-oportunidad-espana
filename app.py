import os
import logging
import requests
from flask import Flask, request, jsonify

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

TOKEN = os.environ["TELEGRAM_INFO_BOT_TOKEN"]
PUBLIC_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
API = f"https://api.telegram.org/bot{TOKEN}"

SECTIONS = {
    "ayudas": ("💶 Ayudas y subvenciones", "Consulta convocatorias y requisitos en fuentes oficiales.\n\n• Buscador de ayudas: https://administracion.gob.es/pag_Home/atencionCiudadana/BuscadorAyudas.html\n• Becas: https://www.becaseducacion.gob.es/\n• Junta de Andalucía: https://www.juntadeandalucia.es/servicios.html"),
    "noticias": ("📰 Noticias de España", "Fuentes oficiales para contrastar noticias y normas.\n\n• La Moncloa: https://www.lamoncloa.gob.es/\n• BOE: https://www.boe.es/\n• Junta de Andalucía: https://www.juntadeandalucia.es/organismos.html"),
    "empleo": ("💼 Ofertas de empleo", "Portales públicos para buscar trabajo.\n\n• Empléate (SEPE): https://empleate.gob.es/\n• Servicio Andaluz de Empleo: https://www.juntadeandalucia.es/organismos/sae.html\n• EURES: https://eures.europa.eu/index_es\n\nDesconfía de ofertas que exijan pagos por adelantado."),
    "residencia": ("🪪 Extranjería y residencia", "Consulta trámites y fuentes oficiales.\n\n• Portal de Inmigración: https://www.inclusion.gob.es/web/migraciones/\n• Cita previa: https://sede.administracionespublicas.gob.es/pagina/index/directorio/icpplus\n• Sede electrónica: https://sede.administracionespublicas.gob.es/\n\nLa respuesta depende de cada expediente; esto no es asesoramiento jurídico individual."),
    "estudios": ("🎓 Formación y estudios", "Recursos para formación, becas y acreditaciones.\n\n• TodoFP: https://www.todofp.es/\n• Becas: https://www.becaseducacion.gob.es/\n• Formación para el empleo en Andalucía: https://www.juntadeandalucia.es/organismos/sae/areas/formacion.html\n• Europass: https://europa.eu/europass/es"),
}

def keyboard():
    labels = [("ayudas", "💶 Ayudas y subvenciones"), ("noticias", "📰 Noticias de España"),
              ("empleo", "💼 Ofertas de empleo"), ("residencia", "🪪 Extranjería y residencia"),
              ("estudios", "🎓 Formación y estudios")]
    return {"inline_keyboard": [[{"text": label, "callback_data": key}] for key, label in labels]}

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
            elif data in SECTIONS:
                title, body = SECTIONS[data]
                text = title + "\n\n" + body
                markup = {"inline_keyboard": [[{"text": "⬅️ Volver al menú", "callback_data": "menu"}]]}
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

