# Tu Oportunidad España

Bot de Telegram para orientar a personas que viven o buscan oportunidades en España.

## Funciones disponibles

- **Trabajo:** búsqueda en la caché diaria de anuncios de EURES, filtros por provincia y profesión, familias profesionales y enlaces a portales públicos y privados.
- **Vivienda:** consejos para evitar estafas y enlaces a portales de alquiler. El bot no verifica ni garantiza anuncios de terceros.
- **Extranjería:** accesos a información oficial, cita previa, consulta de expedientes y formularios.
- **Ayudas:** orientación inicial sobre IMV, SEPE, becas y buscadores públicos. No determina elegibilidad ni presenta solicitudes.
- **Formación:** enlaces a FP, cursos del SAE/SEPE, becas y Europass.
- **Herramientas y guías:** preparación de CV, prevención de estafas, preparación de citas y consejos prácticos.
- **Noticias:** enlaces a fuentes institucionales para comprobar novedades.

## Ofertas de empleo: alcance y límites

El flujo diario consulta 19 regiones de EURES y publica una caché JSON en la rama `jobs-cache`. La búsqueda puede filtrar por provincias cuando el anuncio incluye datos geográficos suficientes. La caché no representa todas las vacantes de España ni todos los portales privados. Algunos canales RSS del Sistema Nacional de Empleo pueden no responder desde el alojamiento; el bot debe informar de esa limitación y ofrecer buscadores alternativos.

La interfaz de búsqueda de EURES utilizada por el recopilador es una interfaz pública observada en el portal, no una API oficial documentada para integraciones. Puede cambiar sin aviso. Las ofertas deben abrirse en su fuente original para confirmar vigencia, requisitos y forma de solicitud.

## Despliegue

El servicio web usa Flask y Gunicorn:

- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app`
- Webhook: `/telegram`
- Variables de entorno: `TELEGRAM_INFO_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`
- `RENDER_EXTERNAL_URL` es proporcionada por Render cuando está disponible.

El workflow `.github/workflows/daily-jobs.yml` valida la sintaxis, actualiza la caché y publica `jobs_cache.json` en la rama `jobs-cache`. La caché se actualiza diariamente y también después de cambios relevantes en el código.

## Seguridad y privacidad

- Nunca publiques el token del bot ni el secreto del webhook.
- Si el token se expone, revócalo con BotFather y actualiza la variable en Render.
- No pidas contraseñas, números de cuenta ni documentos completos a los usuarios.
- Evita registrar mensajes personales o datos sensibles en los logs.

## Aviso

El bot ofrece orientación general y enlaces a fuentes. No sustituye a SEPE, Seguridad Social, Extranjería, servicios sociales, centros de formación ni asesoramiento jurídico, laboral o financiero individual. La disponibilidad, requisitos y plazos deben confirmarse en la fuente oficial correspondiente.
