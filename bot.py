import logging
import os

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

SECTIONS = {
    'ayudas': ('💶 Ayudas y subvenciones', 'Consulta convocatorias y requisitos en fuentes oficiales.\n\n' 
        '• Buscador de ayudas: https://administracion.gob.es/pag_Home/atencionCiudadana/BuscadorAyudas.html\n' 
        '• Becas: https://www.becaseducacion.gob.es/\n' 
        '• Junta de Andalucía: https://www.juntadeandalucia.es/servicios.html'),
    'noticias': ('📰 Noticias de España', 'Fuentes oficiales para contrastar noticias y normas.\n\n' 
        '• La Moncloa: https://www.lamoncloa.gob.es/\n' 
        '• BOE: https://www.boe.es/\n' 
        '• Junta de Andalucía: https://www.juntadeandalucia.es/organismos.html'),
    'empleo': ('💼 Ofertas de empleo', 'Portales públicos para buscar trabajo.\n\n' 
        '• Empléate (SEPE): https://empleate.gob.es/\n' 
        '• Servicio Andaluz de Empleo: https://www.juntadeandalucia.es/organismos/sae.html\n' 
        '• EURES: https://eures.europa.eu/index_es\n\n' 
        'Desconfía de ofertas que exijan pagos por adelantado.'),
    'residencia': ('🪪 Extranjería y residencia', 'Consulta trámites y fuentes oficiales.\n\n' 
        '• Portal de Inmigración: https://www.inclusion.gob.es/web/migraciones/\n' 
        '• Cita previa: https://sede.administracionespublicas.gob.es/pagina/index/directorio/icpplus\n' 
        '• Sede electrónica: https://sede.administracionespublicas.gob.es/\n\n' 
        'La respuesta depende de cada expediente; esto no es asesoramiento jurídico individual.'),
    'estudios': ('🎓 Formación y estudios', 'Recursos para formación, becas y acreditaciones.\n\n' 
        '• TodoFP: https://www.todofp.es/\n' 
        '• Becas: https://www.becaseducacion.gob.es/\n' 
        '• Formación para el empleo en Andalucía: https://www.juntadeandalucia.es/organismos/sae/areas/formacion.html\n' 
        '• Europass: https://europa.eu/europass/es'),
}

def menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton('💶 Ayudas y subvenciones', callback_data='ayudas')],
        [InlineKeyboardButton('📰 Noticias de España', callback_data='noticias')],
        [InlineKeyboardButton('💼 Ofertas de empleo', callback_data='empleo')],
        [InlineKeyboardButton('🪪 Extranjería y residencia', callback_data='residencia')],
        [InlineKeyboardButton('🎓 Formación y estudios', callback_data='estudios')],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        '🇪🇸 ¡Bienvenido/a a Tu Oportunidad España!\n\nElige una sección:',
        reply_markup=menu())

async def section(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    title, body = SECTIONS[query.data]
    back = InlineKeyboardMarkup([[InlineKeyboardButton('⬅️ Volver al menú', callback_data='menu')]])
    await query.edit_message_text(title + '\n\n' + body, reply_markup=back, disable_web_page_preview=True)

async def back_to_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text('🇪🇸 Tu Oportunidad España\n\nElige una sección:', reply_markup=menu())

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text('Escribe /start para abrir el menú.')

async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.exception('Error al procesar actualización', exc_info=context.error)

def main():
    token = os.getenv('TELEGRAM_INFO_BOT_TOKEN')
    if not token:
        raise RuntimeError('Falta TELEGRAM_INFO_BOT_TOKEN en las variables de entorno')
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('help', help_command))
    app.add_handler(CallbackQueryHandler(back_to_menu, pattern='^menu$'))
    app.add_handler(CallbackQueryHandler(section, pattern='^(ayudas|noticias|empleo|residencia|estudios)$'))
    app.add_error_handler(on_error)
    logger.info('Bot iniciado')
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
