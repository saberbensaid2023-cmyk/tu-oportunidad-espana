# Tu Oportunidad España | فرصتك في إسبانيا

Bot de Telegram con menú interactivo y enlaces oficiales sobre ayudas, noticias, empleo, extranjería y formación.

## Estado de esta primera versión
El bot muestra enlaces a portales oficiales. Todavía no recopila ni verifica automáticamente convocatorias, noticias u ofertas en tiempo real. Comprueba siempre fechas y requisitos en la fuente oficial.

## Configuración
1. Crea el bot con @BotFather.
2. En el alojamiento añade la variable secreta TELEGRAM_INFO_BOT_TOKEN con el token. No publiques el token ni lo compartas.
3. Despliega como servicio Background Worker con el comando de instalación: pip install -r requirements.txt
4. Comando de inicio: python bot.py
5. En Telegram envía /start.

## Render
El archivo render.yaml define un Background Worker. El plan configurado puede tener coste; comprueba el precio vigente antes de desplegar. El bot usa polling y necesita un proceso que permanezca ejecutándose; un workflow programado de GitHub Actions no lo sustituye.

## Seguridad y avisos
- Guarda el token únicamente como variable de entorno.
- Si se expone, revócalo con BotFather y crea otro.
- El bot es informativo y no sustituye a organismos públicos ni asesoramiento jurídico o laboral.
