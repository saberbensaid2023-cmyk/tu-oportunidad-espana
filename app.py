import os
import logging
import re
import html
import unicodedata
import json
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests
from jobs_update import EURES_REGIONS, PROVINCES as PROVINCE_ALIASES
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


DAILY_TIPS = [
    ("Antes de aceptar un empleo", "Pide por escrito el salario bruto, horario, tipo de contrato, lugar de trabajo y duración. Guarda una copia del contrato y de tus nóminas."),
    ("Cuidado con las falsas ofertas", "Desconfía si te piden dinero para conseguir un trabajo, comprar material obligatorio o reservar una entrevista. Comprueba la empresa antes de enviar documentos."),
    ("Prepara tu CV", "Incluye teléfono y correo correctos, experiencia, tareas realizadas, idiomas, carnet de conducir y disponibilidad. Adapta el CV al puesto."),
    ("Antes de pedir una ayuda", "Comprueba los ingresos que se tienen en cuenta, la unidad familiar, el plazo y los documentos. Guarda el justificante de presentación."),
    ("Para una cita de extranjería", "Revisa el trámite exacto, lleva el justificante de cita y prepara originales y copias de los documentos indicados en la fuente oficial."),
    ("Busca formación útil", "Antes de inscribirte, pregunta si el curso es gratuito, si conduce a un certificado profesional, qué prácticas incluye y cuáles son los requisitos."),
    ("Guarda tus documentos", "Conserva contratos, nóminas, vida laboral, resoluciones, resguardos y justificantes en una carpeta segura, con copias digitales."),
    ("Evita estafas de alquiler", "No envíes reservas ni depósitos sin verificar la vivienda, la identidad de quien alquila y las condiciones por escrito."),
    ("Si pierdes tu empleo", "Solicita información al SEPE cuanto antes y comprueba los plazos aplicables a tu situación. No des por hecho que todas las bajas dan derecho a prestación."),
    ("Comprueba las noticias", "Antes de compartir una noticia sobre ayudas, extranjería o trabajo, busca la publicación oficial y comprueba su fecha.")
]

GUIDES = {
    "guia_cv": ("📝 Guía rápida para tu CV", "1. Usa un título profesional claro.\n2. Pon primero la experiencia relacionada con el puesto.\n3. Describe tareas concretas, no solo el nombre del cargo.\n4. Añade formación, idiomas y permisos relevantes.\n5. Revisa teléfono, correo y ortografía.\n6. Guarda el CV en PDF y adapta una versión a cada oferta.\n\nNo incluyas datos personales innecesarios como número de pasaporte o datos bancarios."),
    "guia_estafa": ("🛡️ Cómo reconocer una oferta falsa", "Desconfía si:\n• Te piden pagar para contratarte.\n• Prometen un sueldo extraordinario sin entrevista ni detalles.\n• Te presionan para enviar documentos o datos bancarios.\n• El correo no corresponde a la empresa.\n\nComprueba la empresa por canales independientes y no envíes dinero ni claves. Si sospechas de un fraude, conserva mensajes y justificantes."),
    "guia_cita": ("📅 Prepara tu cita de extranjería", "1. Confirma qué trámite has reservado.\n2. Comprueba los requisitos en la web oficial para ese trámite concreto.\n3. Prepara el formulario y la tasa que correspondan.\n4. Lleva pasaporte, TIE si procede, justificante de cita y documentos exigidos.\n5. Guarda el resguardo que te entreguen.\n\nLos documentos cambian según el trámite y tu situación. No uses una lista genérica como garantía de que tu expediente está completo."),
    "guia_curso": ("🎓 Elige bien un curso", "Antes de apuntarte, pregunta:\n• ¿Es gratuito o tiene costes?\n• ¿Qué certificado o acreditación obtendré?\n• ¿Está reconocido oficialmente?\n• ¿Incluye prácticas y dónde?\n• ¿Qué nivel de idioma o estudios exige?\n• ¿Es compatible con tu horario de trabajo?\n\nPide el nombre exacto de la acreditación y compruébalo con el centro o la administración.")
}

JOB_FEEDS = {
    "job_admin": ("🗂️ Administración", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Administracion.xml"),
    "job_agri": ("🌱 Agricultura y alimentación", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Agricultura_Jardineria_Alimentacion.xml"),
    "job_warehouse": ("📦 Almacenes y logística", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Almacenes_Reponedores.xml"),
    "job_first": ("🧑‍🎓 Aprendices y primer empleo", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Aprendices_PrimerEmpleo.xml"),
    "job_arch": ("📐 Arquitectura y diseño", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Arquitectura_Diseno.xml"),
    "job_sales": ("🛍️ Comercial y ventas", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Comercial_Ventas.xml"),
    "job_culture": ("🎭 Comunicación y cultura", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Comunicacion_Cultura_Entretenimiento.xml"),
    "job_drivers": ("🚚 Conductores y transporte", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Conductores_Transporte.xml"),
    "job_build": ("🏗️ Construcción y reformas", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Construccion.xml"),
    "job_shop": ("🧾 Dependientes y comercio", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Dependientes_Informacion.xml"),
    "job_social": ("⚖️ Derecho y ciencias sociales", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Derecho_Psicologia_CienciasSociales.xml"),
    "job_exec": ("👔 Dirección y gerencia", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Directivos.xml"),
    "job_education": ("🎓 Educación y servicios sociales", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Educacion_ServiciosSociales.xml"),
    "job_electric": ("⚡ Electricidad y energía", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Electricidad_Electronica_Energia.xml"),
    "job_factory": ("🏭 Fábricas e industria", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Fabricas_Industria.xml"),
    "job_hotel": ("🏨 Hostelería y turismo", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Hosteleria_Turismo.xml"),
    "job_it": ("💻 Informática y telecomunicaciones", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Informatica_Telecomunicaciones.xml"),
    "job_engineer": ("🧪 Ingeniería y calidad", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Ingenieria_Calidad_Ciencias.xml"),
    "job_clean": ("🧹 Limpieza y cuidados", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Limpieza_CuidadoDePersonas.xml"),
    "job_metal": ("🔧 Metal y mecánica", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Metal_Mecanica.xml"),
    "job_beauty": ("💇 Peluquería y estética", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Peluqueria_Estetica.xml"),
    "job_health": ("🩺 Salud y deporte", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Salud_Deporte.xml"),
    "job_security": ("🛡️ Vigilancia y servicios", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Vigilancia_Servicios.xml"),
    "job_first_special": ("🧰 Ofertas para primer empleo", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Ofertas_PrimerEmpleo.xml"),
    "job_disability": ("♿ Ofertas para personas con discapacidad", "https://bnde.sistemanacionalempleo.es/es/portaltrabaja/resources/rss/Ofertas_Discapacitados.xml"),
}
JOB_FAMILIES = [
    ("🏗️ Construcción y obras", [
        "Albañil", "Peón de obra", "Encofrador", "Ferrallista", "Yesero / Pladurista",
        "Pintor", "Alicatador / Solador", "Fontanero", "Impermeabilización",
        "Operador de maquinaria", "Jefe de obra", "Encargado de obra"
    ]),
    ("⚡ Electricidad y energía", [
        "Electricista de obra", "Electricista industrial", "Instalador de placas solares",
        "Técnico de mantenimiento eléctrico", "Instalador de telecomunicaciones",
        "Técnico de climatización y aire acondicionado", "Frigorista", "Reparación de averías"
    ]),
    ("⚙️ Mecánica e industria", [
        "Mecánico de coches", "Electromecánico", "Mecánico industrial",
        "Mantenimiento de maquinaria", "Soldador", "Tornero / Fresador CNC",
        "Operario de producción", "Montador industrial", "Técnico hidráulico / neumático"
    ]),
    ("🚛 Transporte y logística", [
        "Conductor B", "Conductor C / C+E", "Repartidor", "Carretillero",
        "Mozo de almacén", "Preparador de pedidos", "Operador logístico"
    ]),
    ("🌱 Campo y alimentación", [
        "Peón agrícola", "Recolector", "Tractorista", "Encargado agrícola",
        "Manipulador de alimentos", "Operario de fábrica alimentaria", "Jardinero"
    ]),
    ("🏨 Hostelería y comercio", [
        "Camarero", "Cocinero", "Ayudante de cocina", "Recepcionista",
        "Dependiente", "Cajero", "Atención al cliente"
    ]),
    ("🧹 Limpieza, cuidados y servicios", [
        "Limpiador", "Cristalero", "Conserje", "Cuidador de personas",
        "Auxiliar de ayuda a domicilio", "Lavandería"
    ]),
    ("💻 Administración y tecnología", [
        "Administrativo", "Contable", "Comercial", "Informático",
        "Soporte técnico", "Diseñador", "Técnico de redes"
    ]),
    ("🩺 Sanidad y educación", [
        "Auxiliar de enfermería", "Celador", "Personal sociosanitario",
        "Monitor", "Educador infantil", "Profesor / Formador"
    ]),
]

FAMILY_SEARCH_TERMS = {
    0: ["albañil", "peon de obra", "peón de obra", "encofrador", "ferrallista", "yesero", "pladur", "pintor", "alicatador", "solador", "fontanero", "construccion", "construcción"],
    1: ["electricista", "placas solares", "fotovolta", "mantenimiento electrico", "mantenimiento eléctrico", "telecomunicaciones", "climatizacion", "climatización", "frigorista"],
    2: ["mecanico", "mecánico", "electromecanico", "electromecánico", "soldador", "tornero", "fresador", "cnc", "operario produccion", "operario de producción", "montador industrial"],
    3: ["conductor", "repartidor", "carretillero", "mozo de almacen", "mozo de almacén", "preparador pedidos", "logistica", "logística", "transportista"],
    4: ["agricola", "agricultura", "peon agricola", "recolector", "tractorista", "manipulador alimentos", "operario agricola", "jardinero", "fruta", "fresa", "fruticultura", "cultivo", "invernadero", "fitosanitario", "riego", "asesor agricola", "tecnico agricola", "alimentacion", "industria alimentaria"],
    5: ["camarero", "cocinero", "ayudante cocina", "recepcionista", "dependiente", "cajero", "atencion al cliente", "atención al cliente", "hosteleria", "hostelería"],
    6: ["limpieza", "limpiador", "personal de limpieza", "cristalero", "conserje", "cuidador", "auxiliar ayuda domicilio", "ayuda a domicilio", "lavanderia", "lavandería", "lavandero"],
    7: ["administrativo", "contable", "comercial", "informatico", "informático", "soporte tecnico", "soporte técnico", "diseñador", "tecnico de redes", "técnico de redes"],
    8: ["auxiliar enfermeria", "auxiliar de enfermería", "celador", "sociosanitario", "monitor", "educador infantil", "profesor", "formador", "docente"]
}

def normalize_search_text(value):
    return "".join(
        char for char in unicodedata.normalize("NFKD", str(value or ""))
        if not unicodedata.combining(char)
    ).casefold()


def filter_family_jobs(jobs, family_index, province=None):
    """Filter cached vacancies by profession family and optionally by province."""
    terms = FAMILY_SEARCH_TERMS.get(family_index)
    if not terms:
        return []
    selected = []
    for job in jobs:
        if province and province not in job.get("province_hits", []):
            continue
        title = normalize_search_text(job.get("title", ""))
        description = normalize_search_text(job.get("description", ""))
        if family_index == 4:
            # For agriculture/food, generic words such as "campo", "fruta" or
            # "alimentación" in an unrelated description caused false positives.
            # Match clear job titles, or specific agricultural/food-production tasks.
            title_terms = [
                "agricola", "agricultura", "peon agricola", "peon forestal",
                "recolector", "tractorista", "manipulador de alimentos", "jardinero",
                "fruta", "frutas", "clasificador de frutas", "industria de la alimentacion",
                "industria alimentaria", "industria carnica", "operario alimentario",
                "peon de la industria", "tecnico agricola", "asesor agricola",
                "encargado agricola", "trabajador agricola", "cultivador"
            ]
            description_terms = [
                "recoleccion de fresas", "recoleccion de fruta", "labores agricolas",
                "trabajos agricolas", "maquinaria agricola", "cultivo y laboreo",
                "tecnicas de cultivo", "cuaderno de campo", "productos fitosanitarios",
                "industria carnica", "industria alimentaria", "manipulacion de productos carnicos",
                "manipulacion de alimentos", "envasado de alimentos",
                "produccion de alimentos", "operaciones de produccion alimentaria"
            ]
            relevant = any(term in title for term in title_terms) or any(
                term in description for term in description_terms
            )
        else:
            searchable = normalize_search_text(" ".join((job.get("title", ""), job.get("description", ""), job.get("sector", ""))))
            relevant = any(term in searchable for term in terms)
        if relevant:
            selected.append(job)
    selected.sort(key=lambda item: item.get("published") or "", reverse=True)
    return selected

def fetch_family_jobs(family_index, province=None):
    family, _ = JOB_FAMILIES[family_index]
    payload = load_job_cache()
    jobs = filter_family_jobs(payload.get("jobs", []), family_index, province)
    heading = "🔎 OFERTAS — " + family + (" — " + province if province else " — toda España")
    return format_job_results(jobs, heading, payload)

def profession_keyboard():
    rows = [
        [{"text": "🏗️ Construcción y obras", "callback_data": "familia_0"}],
        [{"text": "⚡ Electricidad y energía", "callback_data": "familia_1"}],
        [{"text": "⚙️ Mecánica e industria", "callback_data": "familia_2"}],
        [{"text": "🚛 Transporte y logística", "callback_data": "familia_3"}],
        [{"text": "🌱 Campo y alimentación", "callback_data": "familia_4"}],
        [{"text": "🏨 Hostelería y comercio", "callback_data": "familia_5"}],
        [{"text": "🧹 Limpieza y cuidados", "callback_data": "familia_6"}],
        [{"text": "💻 Administración y tecnología", "callback_data": "familia_7"}],
        [{"text": "🩺 Sanidad y educación", "callback_data": "familia_8"}],
        [{"text": "🔎 Ver ofertas por sector", "callback_data": "empleo_feeds"}],
        [{"text": "🏠 Menú principal", "callback_data": "menu"}]
    ]
    return {"inline_keyboard": rows}

def keyboard():
    # A compact home screen: users may tap a service or simply write what they need.
    rows = [
        [{"text": "💼 Trabajo", "callback_data": "empleo"},
         {"text": "🏠 Vivienda", "callback_data": "servicio_vivienda"}],
        [{"text": "🪪 Papeles", "callback_data": "servicio_papeles"},
         {"text": "💶 Ayudas y dinero", "callback_data": "servicio_dinero"}],
        [{"text": "🎓 Formación", "callback_data": "servicio_formacion"},
         {"text": "🧰 Herramientas", "callback_data": "servicio_herramientas"}],
        [{"text": "📊 Estado de las ofertas", "callback_data": "estado_ofertas"}],
        [{"text": "💡 Consejo", "callback_data": "consejo"},
         {"text": "🧭 Guías", "callback_data": "guias"}],
        [{"text": "📰 Noticias oficiales", "callback_data": "noticias"},
         {"text": "🎓 Estudios y becas", "callback_data": "estudios"}],
        [{"text": "📚 Recursos de extranjería", "callback_data": "residencia"},
         {"text": "💶 Ayudas detalladas", "callback_data": "ayudas"}],
        [{"text": "📢 Compartir", "url": "https://t.me/share/url?url=https%3A%2F%2Ft.me%2FTuOportunidadES_bot&text=Un%20asistente%20pr%C3%A1ctico%20para%20vivir%20y%20trabajar%20en%20Espa%C3%B1a."}]
    ]
    return {"inline_keyboard": rows}

def welcome_text():
    return ("🇪🇸 Tu Oportunidad España\n"
            "Un asistente práctico para vivir y trabajar en España.\n\n"
            "Escribe directamente lo que necesitas, sin tener que buscar botones. "
            "Ejemplos: «busco trabajo en Huelva», «necesito habitación», "
            "«quiero renovar mi residencia» o «no entiendo esta carta».\n\n"
            "Te orientamos paso a paso. No envíes contraseñas ni datos bancarios.")


PROVINCIAS = [
    "A Coruña", "Álava", "Albacete", "Alicante", "Almería", "Asturias", "Ávila",
    "Badajoz", "Barcelona", "Bizkaia", "Burgos", "Cáceres", "Cádiz", "Cantabria",
    "Castellón", "Ciudad Real", "Córdoba", "Cuenca", "Girona", "Granada",
    "Guadalajara", "Gipuzkoa", "Huelva", "Huesca", "Illes Balears", "Jaén",
    "La Rioja", "Las Palmas", "León", "Lleida", "Lugo", "Madrid", "Málaga",
    "Murcia", "Navarra", "Ourense", "Palencia", "Pontevedra", "Salamanca",
    "Santa Cruz de Tenerife", "Segovia", "Sevilla", "Soria", "Tarragona",
    "Teruel", "Toledo", "Valencia", "Valladolid", "Zamora", "Zaragoza"
]

def provinces_keyboard():
    rows = []
    for i in range(0, len(PROVINCIAS), 2):
        pair = PROVINCIAS[i:i + 2]
        rows.append([{"text": name, "callback_data": "prov_" + str(PROVINCIAS.index(name))}
                     for name in pair])
    rows.append([{"text": "⬅️ Volver a trabajo", "callback_data": "empleo"}])
    rows.append([{"text": "🏠 Menú principal", "callback_data": "menu"}])
    return {"inline_keyboard": rows}

def family_provinces_keyboard(family_index):
    if not isinstance(family_index, int) or not 0 <= family_index < len(JOB_FAMILIES):
        return profession_keyboard()
    rows = []
    for i in range(0, len(PROVINCIAS), 2):
        pair = PROVINCIAS[i:i + 2]
        rows.append([{"text": name, "callback_data": "familia_prov_" + str(family_index) + "_" + str(PROVINCIAS.index(name))}
                     for name in pair])
    rows.append([{"text": "⬅️ Volver a esta familia", "callback_data": "familia_" + str(family_index)}])
    rows.append([{"text": "🏠 Menú principal", "callback_data": "menu"}])
    return {"inline_keyboard": rows}

def feeds_keyboard():
    rows = [[{"text": label, "callback_data": key}] for key, (label, _) in JOB_FEEDS.items()]
    rows.append([{"text": "⬅️ Volver al menú", "callback_data": "menu"}])
    return {"inline_keyboard": rows}



AYUDA_DETAILS = {
    "ayuda_imv": ("🏠 Ingreso Mínimo Vital (IMV)",
        "El IMV es una prestación dirigida a personas y unidades de convivencia que cumplen requisitos de residencia, ingresos y patrimonio. La cuantía depende de la composición del hogar y de los ingresos computables.\n\n"
        "No basta con tener ingresos bajos: hay que revisar la unidad de convivencia, residencia legal y efectiva, patrimonio y posibles excepciones. La Seguridad Social determina el derecho en cada expediente."),
    "ayuda_sepe": ("💼 Paro y subsidios del SEPE",
        "La prestación contributiva por desempleo depende, entre otros requisitos, de las cotizaciones por desempleo no utilizadas y de la situación legal de desempleo. Los subsidios tienen requisitos propios de rentas, responsabilidades familiares, edad y cotización.\n\n"
        "Comprueba el plazo de solicitud y tu vida laboral. No todas las bajas o finalizaciones de contrato dan derecho automáticamente a una prestación."),
    "ayuda_becas": ("🎓 Becas de estudio",
        "Las becas dependen del tipo de estudios, requisitos académicos, económicos, residencia y convocatoria vigente. Revisa siempre el plazo, los estudios incluidos y la documentación exigida en la convocatoria oficial."),
    "ayuda_general": ("📋 Otras ayudas públicas",
        "Las ayudas pueden depender de la comunidad autónoma, municipio, ingresos, convivencia, discapacidad, alquiler, empleo o situación familiar. Comprueba quién convoca la ayuda, el plazo, los requisitos y si admite solicitudes en este momento.")
}

SERVICE_TEXTS = {
    "servicio_trabajo": ("💼 ENCONTRAR TRABAJO",
        "Vamos a enfocar la búsqueda para que no pierdas tiempo. Indica municipio o zona, profesión, experiencia, si tienes coche/carnet y horarios disponibles.\n\n"
        "Ejemplo: «Busco almacén o agricultura cerca de Huelva, tengo coche y puedo trabajar a turnos».\n"
        "Comprueba siempre empresa, salario, jornada, tipo de contrato y fecha de publicación. No mostraremos anuncios como actuales si no podemos verificarlos."),
    "servicio_vivienda": ("🏠 VIVIENDA Y HABITACIÓN",
        "Antes de pagar una reserva: visita la vivienda o verifica la identidad y autorización de quien alquila; pide contrato y recibo; no envíes dinero ni documentos a desconocidos; pregunta por empadronamiento, suministros, fianza y duración.\n\n"
        "Escribe municipio, presupuesto y si buscas habitación o piso. Te ayudaremos a preparar la búsqueda y revisar señales de estafa. No somos inmobiliaria ni garantizamos anuncios de terceros."),
    "servicio_papeles": ("🪪 EXTRANJERÍA Y TRÁMITES",
        "Dinos qué trámite necesitas: renovación, huellas/TIE, arraigo, modificación a cuenta ajena o propia, reagrupación, nacionalidad o estado del expediente.\n\n"
        "Los requisitos cambian según la autorización y la situación personal. Te orientaremos con fuentes oficiales y separaremos la información general del asesoramiento jurídico individual."),
    "servicio_dinero": ("💶 AYUDAS, INGRESOS Y GASTOS",
        "Podemos ayudarte a comprobar qué requisitos importan: ingresos y patrimonio, unidad de convivencia, cotizaciones, motivo del fin del contrato, residencia, empadronamiento y plazo.\n\n"
        "Escribe qué buscas: paro, subsidio, IMV, ayuda al alquiler, beca u otra ayuda. No compartas números de cuenta, contraseñas ni documentos completos."),
    "servicio_formacion": ("🎓 CURSOS Y CERTIFICADOS",
        "Antes de apuntarte, comprueba si es gratuito, qué acreditación obtienes, si está reconocida oficialmente, requisitos de acceso, horario, prácticas y ubicación.\n\n"
        "Escribe tu municipio y el oficio que quieres aprender. Priorizaremos formación oficial y convocatorias públicas."),
    "servicio_herramientas": ("🧰 HERRAMIENTAS PRÁCTICAS",
        "Este espacio está pensado para resolver tareas: preparar un CV, entender una carta, organizar documentos y hacer cálculos laborales sencillos.\n\n"
        "Puedes pegar el texto de una carta ocultando antes tus datos personales, o describir qué necesitas calcular.")
}

def classify_message(text):
    value = (text or "").lower()
    groups = [
        ("vivienda", ["alquiler", "alquilar", "habitación", "habitacion", "piso", "vivienda", "empadron", "كراء", "سكن", "غرفة"]),
        ("papeles", ["extranjería", "extranjeria", "residencia", "renovar", "renovación", "renovacion", "huellas", "tie", "nie", "arraigo", "nacionalidad", "cita previa", "إقامة", "أوراق"]),
        ("dinero", ["ayuda", "subsidio", "paro", "imv", "ingreso mínimo", "ingreso minimo", "beca", "مساعدة", "بطالة"]),
        ("formacion", ["curso", "formación", "formacion", "certificado", "fp", "estudiar", "تكوين", "دراسة"]),
        ("trabajo", ["trabajo", "empleo", "oferta", "contrato", "nómina", "nomina", "salario", "sueldo", "agricultura", "almacén", "almacen", "limpieza", "busco trabajo", "عمل", "وظيفة"]),
        ("herramientas", ["currículum", "curriculum", "cv", "carta", "horas trabajadas", "días trabajados", "dias trabajados", "vida laboral", "رسالة"])
    ]
    for category, words in groups:
        if any(word in value for word in words):
            return "servicio_" + category
    return None

def analyze_official_letter(value):
    """Extract clear signals from pasted Spanish administrative letters without guessing legal outcomes."""
    low = (value or "").lower()
    agencies = [
        ("SEPE", ("sepe", "servicio público de empleo")),
        ("Extranjería", ("extranjería", "extranjeria", "oficina de extranjeros")),
        ("Seguridad Social", ("seguridad social", "instituto nacional de la seguridad social", "inss")),
        ("Agencia Tributaria", ("agencia tributaria", "aeat", "hacienda")),
        ("Junta de Andalucía", ("junta de andalucía", "junta de andalucia", "sae")),
        ("Ayuntamiento", ("ayuntamiento", "padrón", "padron"))
    ]
    detected_agencies = [name for name, terms in agencies if any(term in low for term in terms)]
    signals = []
    if any(term in low for term in ("requerimiento", "subsanación", "subsanacion", "aportar documentación", "aportar documentacion")):
        signals.append("La carta parece pedir que aportes documentos o corrijas información.")
    if any(term in low for term in ("resolución favorable", "resolucion favorable", "concedida", "estimada")):
        signals.append("El texto contiene una expresión de resultado favorable; confirma a qué solicitud se refiere.")
    if any(term in low for term in ("denegada", "denegación", "denegacion", "desestimada", "desestimación", "desestimacion")):
        signals.append("El texto contiene una expresión de denegación o desestimación.")
    if any(term in low for term in ("archivo del expediente", "se acuerda el archivo", "archivar el expediente")):
        signals.append("El texto menciona el archivo del expediente.")
    if any(term in low for term in ("recurso de alzada", "recurso potestativo de reposición", "recurso de reposicion")):
        signals.append("La carta menciona una vía de recurso. Hay que comprobar el tipo de recurso y su plazo exacto.")
    if not signals:
        signals.append("No se identifica con seguridad el tipo de decisión. Revisa el apartado «RESUELVE», «ACUERDA» o «REQUERIMIENTO».")
    deadline = re.search(r"(?:plazo(?: de)?|en el plazo de|dentro del plazo de)\s*(?:un máximo de\s*)?(\d{1,3})\s*(d[ií]as(?:\s+h[aá]biles)?|mes(?:es)?)", low)
    dates = re.findall(r"\b\d{1,2}[/-]\d{1,2}[/-](?:\d{2}|\d{4})\b", value)
    lines = ["📄 LECTURA INICIAL DE LA CARTA", ""]
    if detected_agencies:
        lines.append("Organismo que aparece: " + ", ".join(detected_agencies))
    lines.extend(["", "Lo que indica el texto:"])
    lines.extend("• " + item for item in signals)
    if deadline:
        lines.extend(["", "Plazo mencionado literalmente: " + deadline.group(1) + " " + deadline.group(2) + ".",
                      "No calculo aquí la fecha límite: puede depender de la fecha de notificación, días hábiles y reglas específicas."])
    if dates:
        lines.extend(["", "Fechas encontradas en el texto: " + ", ".join(dict.fromkeys(dates)) + ".",
                      "Comprueba cuál es la fecha de la resolución y cuál la de notificación."])
    lines.extend(["", "Qué hacer ahora:",
                  "1. Comprueba la fecha en que recibiste la notificación.",
                  "2. Localiza el apartado que indica qué debes hacer y cómo presentarlo.",
                  "3. Guarda la carta y el justificante de cualquier presentación.",
                  "4. Si hay denegación, recurso o plazo próximo, pide revisión profesional cuanto antes.",
                  "", "Esta lectura automática orienta sobre el texto; no determina tus derechos ni sustituye asesoramiento jurídico."])
    return "\n".join(lines)[:3500]


def specialist_reply(incoming):
    """Deterministic practical tools; no external AI or paid API required."""
    # Keep core assistance available without paid model/API dependencies.
    value = (incoming or "").strip()
    low = value.lower()

    # Basic gross-pay calculator: accepts e.g. 'calcula 38 horas a 9,50 euros'.
    if any(w in low for w in ("calcula", "calcular", "cuanto cobro", "cuánto cobro", "horas trabajadas", "احسب", "كم سأقبض")):
        nums = re.findall(r"(?<![a-z])\d+(?:[.,]\d+)?", low)
        if len(nums) >= 2 and any(w in low for w in ("hora", "horas", "€/h", "euros", "euro", "hora", "ساعة", "ساعات")):
            try:
                hours, rate = (float(x.replace(",", ".")) for x in nums[:2])
                if 0 < hours <= 400 and 0 < rate <= 500:
                    total = hours * rate
                    return ("🧮 CÁLCULO ORIENTATIVO DE SALARIO\n\n"
                            f"Horas indicadas: {hours:g}\nPrecio por hora: {rate:.2f} €\n"
                            f"Total bruto estimado: {total:.2f} €\n\n"
                            "Es una multiplicación simple, antes de cotizaciones, IRPF u otros conceptos. "
                            "Si tu salario es diario o mensual, o hay horas extra, festivos o pagas prorrateadas, "
                            "escribe esos datos para calcularlo correctamente.", None)
            except ValueError:
                pass
        return ("🧮 CALCULADORA DE TRABAJO\n\n"
                "Escribe las horas y el precio por hora así: «calcula 38 horas a 9,50 euros». "
                "También puedo ayudarte a revisar días trabajados y nóminas, pero oculta datos personales.", None)

    # Turn a completed CV intake template into a clean Spanish CV draft.
    if "puesto que buscas:" in low and ("experiencia" in low or "estudios" in low):
        fields = {}
        for line in value.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                key = key.strip(" •-\t").lower()
                val = val.strip()
                if val:
                    fields[key] = val
        labels = [
            ("puesto que buscas", "OBJETIVO PROFESIONAL"),
            ("experiencia (puesto, empresa o sector y fechas)", "EXPERIENCIA"),
            ("estudios y cursos", "FORMACIÓN"),
            ("idiomas y nivel", "IDIOMAS"),
            ("carnet de conducir / vehículo", "MOVILIDAD"),
            ("habilidades", "COMPETENCIAS")
        ]
        lines = ["CURRÍCULUM VITAE", ""]
        for key, label in labels:
            if fields.get(key):
                lines.extend([label, fields[key], ""])
        lines.append("Revisa los datos y añade tú mismo nombre, teléfono y correo antes de enviarlo.")
        return ("\n".join(lines)[:3800], None)

    # CV assistant: provide a copyable data template and explain what not to send.
    if any(w in low for w in ("hacer cv", "crear cv", "preparar cv", "mi curriculum", "mi currículum", "quiero un cv", "سيرة ذاتية", "cv")):
        return ("📝 VAMOS A PREPARAR TU CV EN ESPAÑOL\n\n"
                "Copia este esquema y rellena solo lo que quieras compartir:\n"
                "• Puesto que buscas:\n• Municipio/provincia:\n• Experiencia (puesto, empresa o sector y fechas):\n"
                "• Estudios y cursos:\n• Idiomas y nivel:\n• Carnet de conducir / vehículo:\n"
                "• Habilidades:\n• Teléfono o email (opcional; mejor añadirlos tú al final).\n\n"
                "Con esos datos redactaré un CV claro y adaptado al puesto. No envíes DNI, NIE, dirección completa ni documentos.", None)

    # Analyze pasted letter text when enough content is provided.
    if len(value) > 90 and any(w in low for w in ("carta", "resolución", "resolucion", "requerimiento", "notificación", "notificacion", "sepe", "extranjería", "extranjeria")):
        return (analyze_official_letter(value), None)

    # Explain a letter: privacy-safe prompt, no false claim of OCR or legal review.
    if any(w in low for w in ("no entiendo esta carta", "explicar carta", "explica esta carta", "carta de extranjeria", "carta del sepe", "وصلتني رسالة", "لا أفهم الرسالة")):
        return ("📄 TE AYUDO A ENTENDER LA CARTA\n\n"
                "Pega aquí el texto de la carta o las partes que no entiendes. Antes, tapa nombre, NIE, domicilio, "
                "número de expediente, códigos y cualquier dato personal.\n"
                "Te explicaré qué comunica, qué plazo menciona y qué pasos conviene comprobar. "
                "No sustituye una revisión jurídica del expediente.", None)

    # Scam checklist.
    if any(w in low for w in ("estafa", "fraude", "oferta falsa", "me piden dinero", "pagar reserva", "scam", "احتيال", "نصب")):
        flags = []
        checks = [
            (("pagar", "bizum", "transferencia", "reserva", "adelanto"), "Te piden dinero antes de verificar el servicio o la vivienda."),
            (("dni", "nie", "pasaporte", "documento"), "Te piden documentos personales demasiado pronto."),
            (("whatsapp", "telegram", "solo mensaje"), "La comunicación se limita a mensajería y evita canales verificables."),
            (("demasiado bueno", "salario alto", "sin experiencia"), "Prometen condiciones extraordinarias sin explicar el puesto.")
        ]
        for words, label in checks:
            if any(w in low for w in words):
                flags.append("• " + label)
        body = "🛡️ REVISIÓN INICIAL DE POSIBLE ESTAFA\n\n"
        body += ("Señales detectadas en tu mensaje:\n" + "\n".join(flags) if flags else
                 "Cuéntame qué te ofrecen, qué empresa aparece y qué te están pidiendo. No incluyas datos personales.")
        body += "\n\nNo pagues ni envíes documentos hasta verificar la empresa, identidad, dirección y contrato por una vía independiente."
        return (body, None)

    # Guided immigration intake.
    if any(w in low for w in ("renovar mi tie", "renovar mi residencia", "renovar residencia", "renovacion de residencia", "renovación de residencia", "arraigo", "modificar a cuenta propia", "modificacion cuenta propia", "huellas", "cita de extranjeria", "تجديد الإقامة", "بصمات")):
        return ("🪪 VAMOS A IDENTIFICAR TU TRÁMITE\n\n"
                "Para orientarte sin confundir procedimientos, escribe:\n"
                "1) Tipo de tarjeta/autorización que tienes (nombre exacto si lo sabes).\n"
                "2) Fecha de caducidad.\n3) Qué quieres hacer: renovar, huellas, modificar, arraigo u otro.\n"
                "4) Provincia donde tramitas.\n\n"
                "No envíes NIE, número de expediente ni fotos completas de la tarjeta. Los requisitos dependen de tu autorización y de la normativa vigente.", None)

    # Housing search intake and fraud warning.
    if any(w in low for w in ("busco habitacion", "busco habitación", "busco piso", "alquiler", "habitacion en", "habitación en", "كراء", "غرفة")):
        return ("🏠 VAMOS A AFINAR LA BÚSQUEDA DE VIVIENDA\n\n"
                "Dime municipio, presupuesto máximo al mes, habitación o piso completo, fecha de entrada y si necesitas empadronamiento.\n\n"
                "Importante: no pagues una reserva sin comprobar la vivienda y la identidad/representación del arrendador; pide contrato y justificante. No envíes documentos completos a desconocidos.", None)

    # Course finder intake.
    if any(w in low for w in ("quiero un curso", "buscar cursos", "curso gratuito", "certificado profesional", "دورة مجانية", "تكوين مهني")):
        return ("🎓 BUSQUEMOS FORMACIÓN ÚTIL\n\n"
                "Indica municipio/provincia, oficio que te interesa, si estás trabajando o inscrito como demandante de empleo y qué horario puedes.\n"
                "Priorizaré certificados profesionales y cursos públicos; confirma siempre plazas, gratuidad y acreditación con el centro.", None)
    return None


def service_reply(incoming):
    key = classify_message(incoming)
    if key == "servicio_trabajo":
        try:
            body = fetch_text_jobs(incoming)
            return body, {"inline_keyboard": [
                [{"text": "🔎 Empléate", "url": "https://empleate.gob.es/empleo/"}],
                [{"text": "🇪🇸 Sistema Nacional de Empleo", "url": "https://www.sistemanacionalempleo.es/OfertaDifusionWEB/busquedaOfertas.do?modo=inicio"}],
                [{"text": "🇦🇩 SAE Andalucía", "url": "https://saempleo.es/ags/candidaturas/lista-ofertas-publicas/lista"}],
                [{"text": "🌍 EURES", "url": "https://eures.europa.eu/index_es"}],
                [{"text": "🔎 InfoJobs", "url": "https://www.infojobs.net/"}],
                [{"text": "🔎 Indeed", "url": "https://es.indeed.com/"}],
                [{"text": "🔎 Randstad", "url": "https://www.randstad.es/"}],
                [{"text": "🔎 Adecco", "url": "https://www.adecco.com/es-es"}],
                [{"text": "⬅️ Ver servicios", "callback_data": "menu"}]
            ]}
        except Exception:
            log.exception("Employment text search failed")
    if key:
        title, body = SERVICE_TEXTS[key]
        return title + "\n\n" + body, {"inline_keyboard": [
            [{"text": "⬅️ Ver servicios", "callback_data": "menu"}]
        ]}
    return ("Te leo. Cuéntame con tus propias palabras qué necesitas resolver en España.\n\n"
            "Ejemplos: «busco trabajo en Sevilla», «necesito habitación en Cádiz», "
            "«tengo que renovar mi TIE», «quiero saber si puedo pedir el paro» o "
            "«no entiendo una carta».\n\n"
            "No envíes contraseñas, números de cuenta ni documentos con datos personales.",
            {"inline_keyboard": [[{"text": "Ver servicios", "callback_data": "menu"}]]})

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def feed_date(value):
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except Exception:
            return None

def load_job_cache():
    cache_url = "https://raw.githubusercontent.com/saberbensaid2023-cmyk/tu-oportunidad-espana/jobs-cache/jobs_cache.json"
    response = requests.get(cache_url, timeout=12, headers={"User-Agent": "TuOportunidadEspana/1.0"})
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError("Invalid employment cache")
    return payload

def format_job_results(jobs, heading, payload):
    lines = [heading, "Anuncios recientes de los canales oficiales consultados.", ""]
    updated = feed_date(payload.get("updated_at", ""))
    if updated:
        lines.append("Última actualización: " + updated.astimezone().strftime("%d/%m/%Y %H:%M"))
        if datetime.now(timezone.utc) - updated > timedelta(hours=36):
            lines.append("⚠️ La actualización está retrasada; confirma cada anuncio en la fuente antes de solicitar.")
    lines.append("")
    if not jobs:
        lines.append("No se han encontrado anuncios coincidentes en los canales consultados.")
        lines.append("Esto NO significa que no haya empleo. Abre también los buscadores oficiales.")
    else:
        for i, job in enumerate(jobs[:8], 1):
            lines.append(str(i) + ". " + job.get("title", "Oferta sin título"))
            lines.append("Sector: " + job.get("sector", "Sin clasificar"))
            if job.get("published"):
                lines.append("Publicado: " + job["published"][:10])
            if job.get("availability") == "eures_current_listing":
                lines.append("Estado: aparece como oferta vigente en la base actual de EURES.")
            elif job.get("deadline"):
                lines.append("Fecha límite indicada: " + job["deadline"][:10])
            else:
                lines.append("⚠️ La fuente no indica fecha límite; confirma que sigue abierta en el anuncio original.")
            if job.get("description"):
                lines.append(job["description"][:220])
            lines.append("Solicitar / detalles: " + job.get("url", ""))
            lines.append("")
    errors = payload.get("source_errors", [])
    lines.append("Fuentes oficiales consultadas: " + str(payload.get("successful_sources", 0)) + "/" + str(payload.get("source_count", 0)) + ".")
    if errors:
        lines.append("Algunos canales no respondieron; la búsqueda puede estar incompleta.")
    lines.append("Los anuncios sin plazo final explícito deben comprobarse en la web original.")
    if "Huelva" in heading or "Andalucía" in heading:
        lines.extend([
            "",
            "📍 Más ofertas oficiales de Andalucía (SAE):",
            "https://saempleo.es/ags/candidaturas/lista-ofertas-publicas/lista",
            "Para inscribirte en ofertas del SAE puede ser necesario tener activa tu demanda de servicios de empleo."
        ])
    return "\n".join(lines)[:3900]

def employment_status_text():
    """Show the user whether the published job cache is fresh and how complete its sources are."""
    try:
        payload = load_job_cache()
    except Exception:
        log.exception("Could not load employment cache for status report")
        return ("📊 ESTADO DE LAS OFERTAS\n\n"
                "Ahora mismo no puedo consultar la base de ofertas. "
                "Esto no significa que no haya empleo; inténtalo de nuevo más tarde.")
    jobs = payload.get("jobs", [])
    updated = feed_date(payload.get("updated_at", ""))
    successful = int(payload.get("successful_sources", 0) or 0)
    total = int(payload.get("source_count", 0) or 0)
    errors = payload.get("source_errors", [])
    eures_total = len(EURES_REGIONS)
    eures_failed = sum(1 for item in errors if str(item.get("sector", "")).startswith("EURES "))
    rss_total = max(0, total - eures_total)
    rss_failed = max(0, len(errors) - eures_failed)
    lines = [
        "📊 ESTADO DE LAS OFERTAS",
        "",
        "Anuncios guardados: " + str(len(jobs)),
        "Fuentes oficiales que respondieron: " + str(successful) + "/" + str(total),
        "EURES: " + str(max(0, eures_total - eures_failed)) + "/" + str(eures_total) + " búsquedas activas.",
        "RSS del Sistema Nacional de Empleo: " + str(max(0, rss_total - rss_failed)) + "/" + str(rss_total) + " canales activos.",
    ]
    if updated:
        lines.append("Última actualización: " + updated.astimezone().strftime("%d/%m/%Y %H:%M"))
        age = datetime.now(timezone.utc) - updated
        if age > timedelta(hours=36):
            lines.append("⚠️ La base está desactualizada; confirma las ofertas en su fuente original.")
        else:
            lines.append("✅ La base se ha actualizado recientemente.")
    else:
        lines.append("⚠️ No consta la fecha de actualización.")
    if errors:
        lines.append("Canales temporalmente sin respuesta: " + str(len(errors)) + ".")
        lines.append("La cobertura puede ser parcial; se muestran también resultados EURES cuando coinciden.")
    retained = int(payload.get("retained_failed_source_jobs", 0) or 0)
    if retained:
        lines.append("Anuncios conservados de canales con fallos: " + str(retained) + ".")
    lines.append("")
    lines.append("Comprueba siempre la vigencia y los requisitos en el anuncio original.")
    return "\n".join(lines)


def fetch_province_jobs(province):
    payload = load_job_cache()
    jobs = [job for job in payload.get("jobs", []) if province in job.get("province_hits", [])]
    jobs.sort(key=lambda x: x.get("published") or "", reverse=True)
    return format_job_results(jobs, "📍 OFERTAS RECIENTES — " + province, payload)

def fetch_text_jobs(incoming):
    payload = load_job_cache()
    value = (incoming or "").lower()
    normalized_value = " " + normalize_search_text(value) + " "
    province = next((p for p in PROVINCIAS
                     if " " + normalize_search_text(p) + " " in normalized_value), None)
    if not province:
        province = next((name for name, aliases in PROVINCE_ALIASES.items()
                         if any(" " + normalize_search_text(alias) + " " in normalized_value
                                for alias in aliases)), None)
    arabic_places = {
        "Huelva": ("هويلفا", "ويلبا", "ويلفا", "موغير", "ليبي", "أيّامونتي", "ايامونتي", "إيسلا كريستينا"),
        "Cádiz": ("قادس", "كاديز", "خيريث"),
        "Sevilla": ("إشبيلية", "اشبيلية"),
        "Córdoba": ("قرطبة",),
        "Málaga": ("مالقة", "مالاغا"),
        "Granada": ("غرناطة",),
        "Almería": ("ألميريا", "الميريا"),
        "Jaén": ("خاين", "جيان"),
        "Madrid": ("مدريد",),
        "Barcelona": ("برشلونة",),
        "Valencia": ("فالنسيا",),
        "Murcia": ("مورسيا",),
        "Zaragoza": ("سرقسطة",),
        "Toledo": ("طليطلة",)
    }
    if not province:
        province = next((name for name, aliases in arabic_places.items()
                         if any(alias in value for alias in aliases)), None)
    if not province and any(alias in value for alias in ("moguer", "lepe", "ayamonte", "isla cristina", "cartaya", "palos de la frontera", "almonte", "hinojos", "aracena", "punta umbria", "punta umbría")):
        province = "Huelva"
    jobs = list(payload.get("jobs", []))
    if province:
        jobs = [job for job in jobs if province in job.get("province_hits", [])]
    place_words = {
        word for aliases in PROVINCE_ALIASES.values()
        for alias in aliases for word in normalize_search_text(alias).split()
    }
    ignored = {"busco", "buscar", "trabajo", "empleo", "oferta", "ofertas", "quiero", "necesito", "para", "cerca", "the", "job"}
    terms = [t for t in re.findall(r"[a-záéíóúüñ]{4,}", normalize_search_text(value))
             if t not in ignored and t not in place_words
             and t not in {normalize_search_text(p) for p in PROVINCIAS}]
    agriculture_requested = any(term in value for term in (
        "زراعة", "فلاحة", "زراعي", "فلاحي", "عامل فلاحي", "جني الفراولة",
        "جمع الفراولة", "recoleccion", "recolección", "agricultura", "agricola",
        "agrícola", "peon agricola", "peón agrícola", "tractorista", "recolector"
    ))
    arabic_job_terms = {
        "تنظيف": ("limpieza", "limpiador", "personal de limpieza"),
        "كهرباء": ("electricista", "electricidad", "mantenimiento electrico"),
        "ميكانيكي": ("mecanico", "electromecanico", "mecanica"),
        "سائق": ("conductor", "repartidor", "transportista"),
        "مخزن": ("almacen", "mozo de almacen", "carretillero"),
        "مطعم": ("camarero", "cocinero", "hosteleria"),
        "فندق": ("hotel", "hosteleria", "recepcionista"),
        "بناء": ("construccion", "albañil", "peon de obra"),
        "حراسة": ("vigilante", "seguridad")
    }
    for arabic, equivalents in arabic_job_terms.items():
        if arabic in value:
            terms.extend(equivalents)
    if agriculture_requested:
        jobs = filter_family_jobs(jobs, 4, province)
    elif terms:
        matched = [j for j in jobs if any(normalize_search_text(t) in normalize_search_text(j.get("title", "") + " " + j.get("description", "") + " " + j.get("sector", "")) for t in terms)]
        jobs = matched
    jobs.sort(key=lambda x: x.get("published") or "", reverse=True)
    heading = "🔎 RESULTADOS DE EMPLEO" + (" — " + province if province else "")
    return format_job_results(jobs, heading, payload)

def fetch_jobs(key):
    label, url = JOB_FEEDS[key]
    sector_terms = {
        "job_admin": ["administrativ", "secretari", "contable", "recepcionist"],
        "job_agri": ["agricult", "agrari", "campo", "recolec", "fruta", "jardin"],
        "job_warehouse": ["almac", "mozo", "carretill", "logistic", "reponed", "pedido"],
        "job_first": ["aprendiz", "practicas", "junior", "sin experiencia"],
        "job_arch": ["arquitect", "diseñ", "interior"],
        "job_sales": ["comercial", "ventas", "vendedor", "dependient"],
        "job_culture": ["comunic", "cultura", "periodist", "audiovisual"],
        "job_drivers": ["conductor", "chofer", "transport", "repart"],
        "job_build": ["albañil", "constru", "obra", "fontan", "encofr", "pladur"],
        "job_shop": ["dependient", "cajero", "comercio", "vendedor"],
        "job_social": ["psicolog", "trabajador social", "abogado", "integrador social"],
        "job_exec": ["director", "gerente", "responsable", "jefe"],
        "job_education": ["profesor", "docente", "educador", "formador", "maestro"],
        "job_electric": ["electric", "energia", "fotovolta", "solar", "electromec"],
        "job_factory": ["operario", "produccion", "fabrica", "industria", "montador"],
        "job_hotel": ["camarero", "cocinero", "hotel", "restaur", "turismo", "hostel"],
        "job_it": ["informatic", "software", "programador", "sistemas", "telecom"],
        "job_engineer": ["ingenier", "calidad", "tecnico", "analista"],
        "job_clean": ["limpieza", "limpiador", "cuidador", "asistente domiciliario"],
        "job_metal": ["mecanico", "soldador", "metal", "tornero", "fresador"],
        "job_beauty": ["peluquer", "estetic", "belleza"],
        "job_health": ["medico", "enfermer", "sanitario", "deporte", "fisioterap"],
        "job_security": ["vigilante", "seguridad", "guardia"],
        "job_first_special": ["aprendiz", "practicas", "primer empleo"],
        "job_disability": []
    }
    try:
        payload = load_job_cache()
        terms = sector_terms.get(key, [])
        jobs = [job for job in payload.get("jobs", [])
                if terms and any(term in (job.get("title", "") + " " + job.get("description", "")).lower() for term in terms)]
        if jobs:
            jobs.sort(key=lambda x: x.get("published") or "", reverse=True)
            return format_job_results(jobs, label + " — ofertas EURES y fuentes oficiales", payload)
    except Exception:
        log.exception("Could not search cached EURES employment listings")
    response = requests.get(url, timeout=12, headers={"User-Agent": "TuOportunidadEspana/1.0"})
    response.raise_for_status()
    root = ET.fromstring(response.content)
    items = root.findall(".//item") or root.findall(".//{*}entry")
    now = datetime.now(timezone.utc)
    lines = [label, "Ofertas recientes del canal oficial del Sistema Nacional de Empleo:", ""]
    count = 0
    seen = set()
    for item in items:
        title = clean_text(item.findtext("title") or item.findtext("{*}title"))
        link = clean_text(item.findtext("link") or "")
        if not link:
            link_node = item.find("{*}link")
            if link_node is not None:
                link = link_node.attrib.get("href", "")
        if not title or not link:
            continue
        key_norm = re.sub(r"[^a-z0-9]", "", (title + link).lower())
        if key_norm in seen:
            continue
        seen.add(key_norm)
        description = clean_text(item.findtext("description") or item.findtext("{*}summary") or item.findtext("{*}content") or "")
        published_raw = clean_text(item.findtext("pubDate") or item.findtext("{*}published") or item.findtext("{*}updated") or "")
        published = feed_date(published_raw)
        if published and published < now - timedelta(days=30):
            continue
        deadline_raw = ""
        for tag in ("expirationDate", "expiryDate", "deadline", "applicationDeadline", "fechaFin", "fecha_fin", "fechaFinInscripcion", "finInscripcion"):
            node = item.find(".//" + tag)
            if node is not None and node.text:
                deadline_raw = clean_text(node.text)
                break
        deadline = feed_date(deadline_raw)
        if deadline and deadline.date() < now.date():
            continue
        count += 1
        lines.append(str(count) + ". " + title)
        if published:
            lines.append("Publicado: " + published.date().isoformat())
        if deadline:
            lines.append("Plazo indicado: hasta " + deadline.date().isoformat())
        else:
            lines.append("⚠️ La fuente no indica fecha final; confirma que sigue abierta al entrar.")
        if description:
            lines.append(description[:320])
        lines.append("Ver oferta y solicitar: " + link)
        lines.append("")
        if count >= 8:
            break
    if count == 0:
        return label + "\nNo se han encontrado anuncios recientes en este canal. Esto no significa que no haya empleo; consulta también los buscadores oficiales."
    lines.append("Fuente: RSS oficial del Portal Único de Empleo / Sistema Nacional de Empleo.")
    lines.append("Se excluyen anuncios con publicación de más de 30 días y plazos explícitos vencidos.")
    return "\n".join(lines)[:3900]

def split_telegram_text(text, limit=3800):
    """Split long replies into Telegram-safe chunks without losing content."""
    text = str(text or "")
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut < 1:
            cut = limit
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text or not chunks:
        chunks.append(text)
    return chunks


def send_telegram_text(chat_id, text, reply_markup=None):
    chunks = split_telegram_text(text)
    for index, chunk in enumerate(chunks):
        payload = {"chat_id": chat_id, "text": chunk,
                   "disable_web_page_preview": True}
        if index == 0 and reply_markup is not None:
            payload["reply_markup"] = reply_markup
        tg("sendMessage", payload)


def tg(method, payload):
    # Never include the bot-token URL in an exception or log message.
    try:
        r = requests.post(f"{API}/{method}", json=payload, timeout=20)
        try:
            data = r.json()
        except ValueError:
            data = {}
        if not r.ok or not data.get("ok"):
            description = data.get("description", "respuesta no válida de Telegram")
            raise RuntimeError(f"Telegram {method} failed (HTTP {r.status_code}): {description}")
        return data.get("result")
    except requests.RequestException as exc:
        raise RuntimeError(f"Telegram {method} network error: {type(exc).__name__}") from None

app = Flask(__name__)

@app.get("/")
def health():
    return "Tu Oportunidad España está activa", 200

@app.get("/healthz")
def healthz():
    return jsonify({"status": "ok", "service": "tu-oportunidad-espana"}), 200

@app.post("/telegram")
def telegram_webhook():
    if WEBHOOK_SECRET and request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        return "Forbidden", 403
    update = request.get_json(silent=True) or {}
    try:
        message = update.get("message") or update.get("edited_message")
        if message and message.get("text"):
            incoming = message.get("text", "").strip()
            command = incoming.split(" ", 1)[0].lower().split("@", 1)[0]
            chat_id = message["chat"]["id"]
            if command in ("/start", "/help", "/menu"):
                send_telegram_text(chat_id, welcome_text(), keyboard())
            elif command in ("/estado", "/status"):
                send_telegram_text(chat_id, employment_status_text(), keyboard())
            else:
                specialist = specialist_reply(incoming)
                if specialist:
                    reply_text, reply_markup = specialist
                    if reply_markup is None:
                        reply_markup = {"inline_keyboard": [[{"text": "🏠 Menú principal", "callback_data": "menu"}]]}
                else:
                    reply_text, reply_markup = service_reply(incoming)
                send_telegram_text(chat_id, reply_text, reply_markup)
        callback = update.get("callback_query")
        if callback:
            # A sleeping free web service can wake after Telegram's callback
            # acknowledgement window. A failed/expired acknowledgement must
            # never prevent the actual button action from being processed.
            try:
                tg("answerCallbackQuery", {"callback_query_id": callback["id"]})
            except Exception as ack_error:
                log.warning("Callback acknowledgement failed; continuing action: %s", ack_error)
            data = callback.get("data", "")
            msg = callback.get("message", {})
            chat_id = msg.get("chat", {}).get("id")
            message_id = msg.get("message_id")
            if data == "menu":
                text = welcome_text()
                markup = keyboard()
            elif data == "ayudas":
                text = "💶 Ayudas y subvenciones\n\n¿Qué necesitas consultar? Elige una opción para ver quién puede solicitarla, los requisitos básicos y dónde comprobar tu caso."
                markup = {"inline_keyboard": [
                    [{"text": "🏠 Ingreso Mínimo Vital", "callback_data": "ayuda_imv"}],
                    [{"text": "💼 Paro y subsidios SEPE", "callback_data": "ayuda_sepe"}],
                    [{"text": "🎓 Becas de estudio", "callback_data": "ayuda_becas"}],
                    [{"text": "📋 Otras ayudas públicas", "callback_data": "ayuda_general"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data in AYUDA_DETAILS:
                title, body = AYUDA_DETAILS[data]
                text = title + "\n\n" + body
                if data == "ayuda_imv":
                    links = [
                        [{"text": "🧮 Simulador y solicitud oficial IMV", "url": "https://imv.seg-social.es/"}],
                        [{"text": "📄 Requisitos oficiales", "url": "https://www.seg-social.es/wps/portal/wss/internet/Trabajadores/PrestacionesPensionesTrabajadores/65850d68-8d06-4645-bde7-05374ee42ac7/serviciossobreimv"}]
                    ]
                elif data == "ayuda_sepe":
                    links = [[{"text": "🔎 Prestaciones y subsidios SEPE", "url": "https://www.sepe.es/"}]]
                elif data == "ayuda_becas":
                    links = [[{"text": "🎓 Portal oficial de becas", "url": "https://www.becaseducacion.gob.es/"}]]
                else:
                    links = [[{"text": "🔎 Buscador oficial de ayudas", "url": "https://administracion.gob.es/pagFront/empleoBecas/ayudasSubvenciones.htm"}],
                             [{"text": "🇦🇩 Ayudas de la Junta de Andalucía", "url": "https://www.juntadeandalucia.es/servicios.html"}]]
                markup = {"inline_keyboard": links + [
                    [{"text": "⬅️ Volver a ayudas", "callback_data": "ayudas"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data in SERVICE_TEXTS and data != "servicio_trabajo":
                title, body = SERVICE_TEXTS[data]
                text = title + "\n\n" + body
                service_links = {
                    "servicio_vivienda": [
                        ("🏠 Idealista — alquileres", "https://www.idealista.com/alquiler-viviendas/"),
                        ("🏘️ Fotocasa — alquileres", "https://www.fotocasa.es/es/alquiler/viviendas/"),
                        ("🏡 Pisos.com — alquileres", "https://www.pisos.com/alquiler/"),
                        ("🇦🇩 Vivienda — Junta de Andalucía", "https://www.juntadeandalucia.es/organismos/fomentoarticulaciondelterritorioyvivienda.html")
                    ],
                    "servicio_papeles": [
                        ("🪪 Portal oficial de Extranjería", "https://www.inclusion.gob.es/web/migraciones/"),
                        ("📅 Cita previa", "https://sede.administracionespublicas.gob.es/pagina/index/directorio/icpplus"),
                        ("📂 Estado del expediente", "https://sede.administracionespublicas.gob.es/infoext2/"),
                        ("📋 Formularios oficiales", "https://www.inclusion.gob.es/web/migraciones/modelos-generales")
                    ],
                    "servicio_dinero": [
                        ("💼 Prestaciones y subsidios SEPE", "https://www.sepe.es/"),
                        ("🏠 Ingreso Mínimo Vital", "https://imv.seg-social.es/"),
                        ("🔎 Buscador de ayudas públicas", "https://administracion.gob.es/pagFront/empleoBecas/ayudasSubvenciones.htm"),
                        ("🇦🇩 Ayudas Junta de Andalucía", "https://www.juntadeandalucia.es/servicios.html")
                    ],
                    "servicio_formacion": [
                        ("🎓 Formación Profesional — TodoFP", "https://www.todofp.es/"),
                        ("🧰 Cursos SAE", "https://www.juntadeandalucia.es/organismos/sae/areas/formacion.html"),
                        ("💼 Formación para el empleo — SEPE", "https://www.sepe.es/"),
                        ("🌍 CV europeo — Europass", "https://europa.eu/europass/es"),
                        ("📚 Becas de estudio", "https://www.becaseducacion.gob.es/")
                    ],
                    "servicio_herramientas": [
                        ("🧭 Guías prácticas", None),
                        ("🌍 Crear CV europeo — Europass", "https://europa.eu/europass/es"),
                        ("📄 Informe de vida laboral — Importass", "https://portal.seg-social.gob.es/"),
                        ("🧾 Consultar derechos laborales — SEPE", "https://www.sepe.es/")
                    ]
                }
                rows = []
                for label, url in service_links.get(data, []):
                    if url:
                        rows.append([{"text": label, "url": url}])
                    else:
                        rows.append([{"text": label, "callback_data": "guias"}])
                rows.append([{"text": "⬅️ Volver a servicios", "callback_data": "menu"}])
                markup = {"inline_keyboard": rows}
            elif data in ("empleo", "servicio_trabajo"):
                text = ("💼 TRABAJO EN ESPAÑA\n\n"
                        "Elige una profesión o familia profesional. Hay oficios de obra, electricidad, mecánica, industria, transporte, hostelería, campo y servicios.\n\n"
                        "Puedes escribir también el nombre exacto de tu oficio y tu ciudad. "
                        "O buscar todas las oportunidades de una provincia.")
                markup = {"inline_keyboard": [
                    [{"text": "📍 Elegir provincia y ver cómo buscar", "callback_data": "provincia"}],
                    [{"text": "🏗️ Construcción y obras", "callback_data": "familia_0"}],
                    [{"text": "⚡ Electricidad y energía", "callback_data": "familia_1"}],
                    [{"text": "⚙️ Mecánica e industria", "callback_data": "familia_2"}],
                    [{"text": "🚛 Transporte y logística", "callback_data": "familia_3"}],
                    [{"text": "🌱 Campo y alimentación", "callback_data": "familia_4"}],
                    [{"text": "🏨 Hostelería y comercio", "callback_data": "familia_5"}],
                    [{"text": "🧹 Limpieza y cuidados", "callback_data": "familia_6"}],
                    [{"text": "💻 Administración y tecnología", "callback_data": "familia_7"}],
                    [{"text": "🩺 Sanidad y educación", "callback_data": "familia_8"}],
                    [{"text": "🔎 Ver ofertas por sector", "callback_data": "empleo_feeds"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data == "provincia":
                text = ("📍 BUSCAR TRABAJO POR PROVINCIA\n\n"
                        "Elige la provincia (Provincia). Por ejemplo, Huelva es una provincia; "
                        "Moguer, Lepe e Isla Cristina son municipios de esa provincia.\n\n"
                        "El bot buscará anuncios actuales de EURES para esa provincia y te ofrecerá buscadores oficiales adicionales.")
                markup = provinces_keyboard()
            elif data.startswith("prov_"):
                try:
                    province_index = int(data.split("_", 1)[1])
                    province = PROVINCIAS[province_index]
                    try:
                        text = fetch_province_jobs(province)
                    except Exception:
                        log.exception("Could not read daily employment cache for province: %s", province)
                        text = (f"📍 OFERTAS DE TRABAJO — {province}\n\n"
                                "El recopilador diario todavía no ha publicado su primera actualización o no está disponible. "
                                "Esto no significa que no existan ofertas. Consulta los buscadores oficiales:")
                    markup = {"inline_keyboard": [
                        [{"text": f"🔎 Buscar ofertas en {province} (Empléate)",
                          "url": "https://empleate.gob.es/empleo/"}],
                        [{"text": "🇦🇩 Buscar en SAE Andalucía",
                          "url": "https://saempleo.es/ags/candidaturas/lista-ofertas-publicas/lista"}],
                        [{"text": "🇪🇸 Sistema Nacional de Empleo",
                          "url": "https://www.sistemanacionalempleo.es/OfertaDifusionWEB/busquedaOfertas.do?modo=inicio"}],
                        [{"text": "🌍 EURES — Europa",
                          "url": "https://eures.europa.eu/index_es"}],
                        [{"text": "🔎 InfoJobs",
                          "url": "https://www.infojobs.net/"}],
                        [{"text": "🔎 Indeed",
                          "url": "https://es.indeed.com/"}],
                        [{"text": "📂 Ver ofertas por sector", "callback_data": "empleo_feeds"}],
                        [{"text": "📍 Elegir otra provincia", "callback_data": "provincia"}],
                        [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                    ]}
                except (ValueError, IndexError):
                    text = "No he reconocido esa provincia. Elige una de la lista."
                    markup = provinces_keyboard()
            elif data == "empleo_feeds":
                text = "🔎 Ofertas por sector\n\nSelecciona una profesión. Buscaremos anuncios actuales en EURES y, cuando responda, en los canales oficiales del Sistema Nacional de Empleo."
                markup = {"inline_keyboard": [[{"text": label, "callback_data": key}] for key, (label, _) in JOB_FEEDS.items()] + [
                    [{"text": "⬅️ Volver a profesiones", "callback_data": "empleo"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data.startswith("familia_provincia_"):
                try:
                    idx = int(data.rsplit("_", 1)[1])
                    if not 0 <= idx < len(JOB_FAMILIES):
                        raise ValueError("invalid family")
                    family = JOB_FAMILIES[idx][0]
                    text = "📍 FILTRAR " + family + "\n\nElige la provincia para limitar los anuncios de esta profesión."
                    markup = family_provinces_keyboard(idx)
                except (ValueError, IndexError):
                    text = "No he encontrado esa familia profesional."
                    markup = profession_keyboard()
            elif data.startswith("familia_prov_"):
                try:
                    parts = data.split("_")
                    family_idx, province_idx = int(parts[2]), int(parts[3])
                    if not 0 <= family_idx < len(JOB_FAMILIES) or not 0 <= province_idx < len(PROVINCIAS):
                        raise ValueError("invalid family or province")
                    family, occupations = JOB_FAMILIES[family_idx]
                    province = PROVINCIAS[province_idx]
                    try:
                        text = fetch_family_jobs(family_idx, province)
                    except Exception:
                        log.exception("Could not load family/province employment results")
                        text = "No se pudo cargar la caché de ofertas ahora mismo. Esto no significa que no haya empleo; consulta los buscadores oficiales."
                    text += "\n\nFamilia: " + family + " | Provincia: " + province
                    markup = {"inline_keyboard": [
                        [{"text": "📍 Cambiar provincia", "callback_data": "familia_provincia_" + str(family_idx)}],
                        [{"text": "⬅️ Volver a profesiones", "callback_data": "empleo"}],
                        [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                    ]}
                except (ValueError, IndexError):
                    text = "No he reconocido la familia o provincia."
                    markup = profession_keyboard()
            elif data.startswith("familia_"):
                try:
                    idx = int(data.split("_", 1)[1])
                    if not 0 <= idx < len(JOB_FAMILIES):
                        raise ValueError("invalid family")
                    family, occupations = JOB_FAMILIES[idx]
                    try:
                        text = fetch_family_jobs(idx)
                    except Exception:
                        log.exception("Could not load family employment results")
                        text = "No se pudo cargar la caché de ofertas ahora mismo. Esto no significa que no haya empleo; consulta los buscadores oficiales."
                    text += "\n\nProfesiones de esta familia: " + ", ".join(occupations[:6]) + "."
                    markup = {"inline_keyboard": [
                        [{"text": "📍 Filtrar por provincia", "callback_data": "familia_provincia_" + str(idx)}],
                        [{"text": "🔎 Buscar otra profesión", "callback_data": "empleo"}],
                        [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                    ]}
                except (ValueError, IndexError):
                    text = "No he encontrado esa familia profesional."
                    markup = profession_keyboard()
            elif data == "estado_ofertas":
                text = employment_status_text()
                markup = {"inline_keyboard": [
                    [{"text": "💼 Buscar trabajo", "callback_data": "empleo"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data == "consejo":
                title, tip = DAILY_TIPS[(date.today().timetuple().tm_yday - 1) % len(DAILY_TIPS)]
                text = "💡 Consejo del día\n\n" + title + "\n\n" + tip + "\n\nVuelve mañana para leer otro consejo."
                markup = {"inline_keyboard": [
                    [{"text": "🧭 Guías prácticas", "callback_data": "guias"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data == "guias":
                text = "🧭 Guías prácticas\n\nElige el tema que necesitas:"
                markup = {"inline_keyboard": [
                    [{"text": "📝 Preparar un CV", "callback_data": "guia_cv"}],
                    [{"text": "🛡️ Evitar ofertas falsas", "callback_data": "guia_estafa"}],
                    [{"text": "📅 Preparar cita de extranjería", "callback_data": "guia_cita"}],
                    [{"text": "🎓 Elegir un curso", "callback_data": "guia_curso"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
            elif data in GUIDES:
                text = GUIDES[data][0] + "\n\n" + GUIDES[data][1]
                markup = {"inline_keyboard": [
                    [{"text": "⬅️ Volver a las guías", "callback_data": "guias"}],
                    [{"text": "🏠 Menú principal", "callback_data": "menu"}]
                ]}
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
                        [{"text": "🔎 Empléate", "url": "https://empleate.gob.es/empleo/"}],
                        [{"text": "🇦🇩 Ofertas activas SAE", "url": "https://saempleo.es/ags/candidaturas/lista-ofertas-publicas/lista"}],
                        [{"text": "🌍 EURES", "url": "https://eures.europa.eu/index_es"}],
                        [{"text": "🔎 InfoJobs", "url": "https://www.infojobs.net/"}],
                        [{"text": "🔎 Indeed", "url": "https://es.indeed.com/"}],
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
            chunks = split_telegram_text(text)
            first_payload = {"chat_id": chat_id, "text": chunks[0],
                             "reply_markup": markup,
                             "disable_web_page_preview": True}
            try:
                # Telegram limits each message to 4096 characters.
                tg("editMessageText", {"chat_id": chat_id, "message_id": message_id,
                                       "text": chunks[0], "reply_markup": markup,
                                       "disable_web_page_preview": True})
            except Exception as edit_error:
                log.warning("Could not edit callback message; sending a new one: %s", edit_error)
                tg("sendMessage", first_payload)
            for chunk in chunks[1:]:
                tg("sendMessage", {"chat_id": chat_id, "text": chunk,
                                   "disable_web_page_preview": True})
    except Exception:
        log.exception("Error processing Telegram update")
        # A non-2xx response lets Telegram retry a failed update instead of silently dropping it.
        return jsonify({"ok": False, "error": "temporary_processing_failure"}), 500
    return jsonify({"ok": True})

if PUBLIC_URL:
    try:
        result = tg("setWebhook", {"url": PUBLIC_URL + "/telegram",
            "secret_token": WEBHOOK_SECRET} if WEBHOOK_SECRET else {"url": PUBLIC_URL + "/telegram"})
        log.info("Telegram webhook configured: %s", result)
    except Exception:
        # Keep the web service bootable during a temporary Telegram API/network outage.
        log.exception("Telegram webhook configuration failed; service startup will continue")
