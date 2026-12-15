import os
import unittest
from unittest.mock import patch

os.environ.setdefault("TELEGRAM_INFO_BOT_TOKEN", "test-token")
os.environ.setdefault("TELEGRAM_WEBHOOK_SECRET", "")

import app as app_module

from app import classify_message, specialist_reply, filter_family_jobs, family_provinces_keyboard, profession_keyboard, fetch_text_jobs


class AssistantToolTests(unittest.TestCase):
    def reply(self, message):
        result = specialist_reply(message)
        self.assertIsNotNone(result, f"No respondió a: {message}")
        return result[0]

    def test_profession_family_filters_cached_jobs_and_province(self):
        jobs = [
            {"title": "Peón agrícola", "description": "Recolección de fresas", "province_hits": ["Huelva"], "published": "2026-12-10"},
            {"title": "Electricista industrial", "description": "Mantenimiento", "province_hits": ["Sevilla"], "published": "2026-12-11"},
            {"title": "Limpiador de oficinas", "description": "Limpieza", "province_hits": ["Huelva"], "published": "2026-12-09"},
            {"title": "Comercial / Agente comercial", "description": "Captación de clientes en Campo Real", "province_hits": ["Madrid"], "published": "2026-12-08"},
            {"title": "Delineante BIM", "description": "Planos en el campo de obra civil", "province_hits": ["Madrid"], "published": "2026-12-07"},
            {"title": "Auxiliares de enfermería", "description": "Ayuda con la alimentación de residentes", "province_hits": ["Huelva"], "published": "2026-12-06"},
            {"title": "Técnicos administrativos", "description": "Gestión de entrada y salida de fruta", "province_hits": ["Huelva"], "published": "2026-12-05"},
            {"title": "Peones de la industria de la alimentación", "description": "Envasado y producción alimentaria", "province_hits": ["Huelva"], "published": "2026-12-04"},
        ]
        self.assertEqual(
            [j["title"] for j in filter_family_jobs(jobs, 4)],
            ["Peón agrícola", "Peones de la industria de la alimentación"]
        )
        self.assertEqual([j["title"] for j in filter_family_jobs(jobs, 6, "Huelva")], ["Limpiador de oficinas"])
        self.assertEqual(filter_family_jobs(jobs, 99), [])
    def test_family_province_keyboard_preserves_selected_family(self):
        keyboard = family_provinces_keyboard(4)
        callbacks = [button["callback_data"] for row in keyboard["inline_keyboard"] for button in row]
        self.assertIn("familia_prov_4_22", callbacks)
        self.assertIn("familia_4", callbacks)
        self.assertEqual(family_provinces_keyboard(99), profession_keyboard())

    def test_employment_status_reports_cache_freshness_and_source_health(self):
        cache = {
            "updated_at": "2026-12-15T10:00:00+00:00",
            "successful_sources": 20,
            "source_count": 45,
            "source_errors": [{"sector": "RSS feed " + str(i)} for i in range(25)],
            "jobs": [{"title": "Peón agrícola"}],
            "retained_failed_source_jobs": 3,
        }
        with patch.object(app_module, "load_job_cache", return_value=cache):
            result = app_module.employment_status_text()
        self.assertIn("Anuncios guardados: 1", result)
        self.assertIn("20/45", result)
        self.assertIn("EURES: 20/20", result)
        self.assertIn("RSS del Sistema Nacional de Empleo: 0/25", result)
        self.assertIn("Canales temporalmente sin respuesta: 25", result)
        self.assertIn("Anuncios conservados de canales con fallos: 3", result)

    def test_employment_status_handles_unavailable_cache_safely(self):
        with patch.object(app_module, "load_job_cache", side_effect=RuntimeError("offline")):
            result = app_module.employment_status_text()
        self.assertIn("no significa que no haya empleo", result)

    def test_status_button_returns_live_job_cache_report(self):
        update = {"callback_query": {
            "id": "status-callback", "data": "estado_ofertas",
            "message": {"chat": {"id": 123}, "message_id": 456}
        }}
        cache = {
            "updated_at": "2026-12-15T10:00:00+00:00",
            "successful_sources": 20,
            "source_count": 45,
            "source_errors": [{"sector": "RSS feed"}],
            "jobs": [{"title": "Peón agrícola"}],
        }
        with patch.object(app_module, "tg") as telegram, patch.object(
            app_module, "load_job_cache", return_value=cache
        ):
            response = app_module.app.test_client().post("/telegram", json=update)
        self.assertEqual(response.status_code, 200)
        edit = next(call for call in telegram.call_args_list if call.args[0] == "editMessageText")
        self.assertIn("Anuncios guardados: 1", edit.args[1]["text"])
        self.assertIn("20/45", edit.args[1]["text"])
        callbacks = [button.get("callback_data") for row in edit.args[1]["reply_markup"]["inline_keyboard"] for button in row]
        self.assertIn("empleo", callbacks)

    def test_health_endpoint_reports_service_status(self):
        response = app_module.app.test_client().get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_webhook_rejects_invalid_secret(self):
        original = app_module.WEBHOOK_SECRET
        try:
            app_module.WEBHOOK_SECRET = "expected-secret"
            response = app_module.app.test_client().post("/telegram", json={})
            self.assertEqual(response.status_code, 403)
        finally:
            app_module.WEBHOOK_SECRET = original

    def test_huelva_agriculture_results_include_official_sae_link(self):
        cache = {"updated_at": "2026-12-15T10:00:00+00:00", "successful_sources": 19,
                 "source_count": 44, "jobs": [
            {"title": "Tractoristas-manipuladores agrícolas", "description": "Labores agrícolas",
             "province_hits": ["Huelva"], "published": "2026-12-14",
             "url": "https://europa.eu/eures/portal/jv-se/jv-details/example?lang=es",
             "sector": "EURES — Andalucía", "availability": "eures_current_listing"}
        ]}
        with patch.object(app_module, "load_job_cache", return_value=cache):
            result = app_module.fetch_family_jobs(4, "Huelva")
        self.assertIn("saempleo.es/ags/candidaturas/lista-ofertas-publicas/lista", result)
        self.assertIn("Tractoristas-manipuladores agrícolas", result)

    def test_telegram_text_is_split_below_api_limit(self):
        original = "A" * 3900 + "\\n\\n" + "B" * 3900
        chunks = app_module.split_telegram_text(original)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 3800 for chunk in chunks))
        self.assertEqual("".join(chunks).replace("\\n\\n", ""), original.replace("\\n\\n", ""))

    def test_long_family_callback_sends_all_chunks_and_keeps_buttons(self):
        update = {"callback_query": {
            "id": "long-callback", "data": "familia_4",
            "message": {"chat": {"id": 123}, "message_id": 456}
        }}
        long_result = "Oferta agrícola\\n\\n" + ("Descripción y detalles. " * 400)
        with patch.object(app_module, "tg") as telegram, patch.object(
            app_module, "fetch_family_jobs", return_value=long_result
        ):
            response = app_module.app.test_client().post("/telegram", json=update)
        self.assertEqual(response.status_code, 200)
        edit = next(call for call in telegram.call_args_list if call.args[0] == "editMessageText")
        self.assertLessEqual(len(edit.args[1]["text"]), 4096)
        self.assertTrue(edit.args[1]["reply_markup"]["inline_keyboard"])
        sent = [call.args[1]["text"] for call in telegram.call_args_list if call.args[0] == "sendMessage"]
        self.assertTrue(sent)
        self.assertTrue(all(len(chunk) <= 4096 for chunk in sent))

    def test_family_callback_shows_province_filter_for_same_family(self):
        update = {"callback_query": {
            "id": "callback-1", "data": "familia_4",
            "message": {"chat": {"id": 123}, "message_id": 456}
        }}
        with patch.object(app_module, "tg") as telegram, patch.object(
            app_module, "fetch_family_jobs", return_value="Resultados de prueba"
        ):
            response = app_module.app.test_client().post("/telegram", json=update)
        self.assertEqual(response.status_code, 200)
        edit = next(call for call in telegram.call_args_list if call.args[0] == "editMessageText")
        buttons = [button for row in edit.args[1]["reply_markup"]["inline_keyboard"] for button in row]
        self.assertIn("familia_provincia_4", [button.get("callback_data") for button in buttons])

    def test_expired_callback_ack_does_not_block_button_action(self):
        update = {"callback_query": {
            "id": "expired-callback", "data": "familia_4",
            "message": {"chat": {"id": 123}, "message_id": 456}
        }}

        def telegram_call(method, payload):
            if method == "answerCallbackQuery":
                raise RuntimeError("query is too old")
            return {"message_id": 789}

        with patch.object(app_module, "tg", side_effect=telegram_call) as telegram, patch.object(
            app_module, "fetch_family_jobs", return_value="Resultados de prueba"
        ):
            response = app_module.app.test_client().post("/telegram", json=update)

        self.assertEqual(response.status_code, 200)
        methods = [call.args[0] for call in telegram.call_args_list]
        self.assertIn("answerCallbackQuery", methods)
        self.assertIn("editMessageText", methods)

    def test_family_province_callback_filters_selected_province(self):
        update = {"callback_query": {
            "id": "callback-2", "data": "familia_prov_4_22",
            "message": {"chat": {"id": 123}, "message_id": 456}
        }}
        with patch.object(app_module, "tg") as telegram, patch.object(
            app_module, "fetch_family_jobs", return_value="Resultados de Huelva"
        ) as search:
            response = app_module.app.test_client().post("/telegram", json=update)
        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(4, "Huelva")
        edit = next(call for call in telegram.call_args_list if call.args[0] == "editMessageText")
        self.assertIn("Huelva", edit.args[1]["text"])

    def test_failed_telegram_delivery_returns_retryable_status(self):
        update = {"message": {"text": "/start", "chat": {"id": 123}}}
        with patch.object(app_module, "tg", side_effect=RuntimeError("test failure")):
            response = app_module.app.test_client().post("/telegram", json=update)
        self.assertEqual(response.status_code, 500)

    def test_arabic_job_search_filters_huelva_and_agriculture(self):
        cache = {"updated_at": "2026-12-15T10:00:00+00:00", "successful_sources": 19,
                 "source_count": 44, "jobs": [
            {"title": "Peón agrícola", "description": "Recolección de fresas", "province_hits": ["Huelva"], "published": "2026-12-14"},
            {"title": "Limpiador de oficinas", "description": "Limpieza", "province_hits": ["Huelva"], "published": "2026-12-13"},
            {"title": "Peón agrícola", "description": "Campaña de fruta", "province_hits": ["Sevilla"], "published": "2026-12-12"},
            {"title": "Comercial / Agente comercial", "description": "Captación de clientes en el campo de golf", "province_hits": ["Huelva"], "published": "2026-12-11"},
            {"title": "Delineante BIM", "description": "Planos para proyectos del campo de obra civil", "province_hits": ["Huelva"], "published": "2026-12-10"}
        ]}
        with patch.object(app_module, "load_job_cache", return_value=cache):
            result = fetch_text_jobs("أبحث عن عمل زراعي في هويلفا")
        self.assertIn("Huelva", result)
        self.assertIn("Peón agrícola", result)
        self.assertNotIn("Limpiador de oficinas", result)
        self.assertNotIn("Sevilla", result)

    def test_municipality_name_resolves_to_its_province(self):
        cache = {"updated_at": "2026-12-15T10:00:00+00:00", "successful_sources": 44,
                 "source_count": 44, "jobs": [
            {"title": "Peón agrícola", "description": "Recolección", "province_hits": ["Huelva"], "published": "2026-12-14"},
            {"title": "Electricista industrial", "description": "Mantenimiento", "province_hits": ["Sevilla"], "published": "2026-12-13"}
        ]}
        with patch.object(app_module, "load_job_cache", return_value=cache):
            result = fetch_text_jobs("Busco trabajo en Alcalá de Guadaíra")
        self.assertIn("Sevilla", result)
        self.assertIn("Electricista industrial", result)
        self.assertNotIn("Peón agrícola", result)

    def test_arabic_job_intent_is_classified(self):
        self.assertEqual(classify_message("أبحث عن وظيفة في هويلفا"), "servicio_trabajo")

    def test_gross_hourly_pay_calculation(self):
        result = self.reply("calcula 38 horas a 9,50 euros")
        self.assertIn("38", result)
        self.assertIn("9.50 €", result)
        self.assertIn("361.00 €", result)

    def test_cv_template_is_converted_to_spanish_draft(self):
        message = (
            "Puesto que buscas: Peón agrícola\n"
            "Experiencia (puesto, empresa o sector y fechas): 2 campañas agrícolas\n"
            "Estudios y cursos: PRL básico\n"
            "Idiomas y nivel: árabe nativo, español básico"
        )
        result = self.reply(message)
        self.assertIn("CURRÍCULUM VITAE", result)
        self.assertIn("Peón agrícola", result)
        self.assertIn("EXPERIENCIA", result)

    def test_scam_check_warns_about_advance_payment(self):
        result = self.reply("Creo que es una estafa: me piden pagar una reserva por el trabajo")
        self.assertIn("REVISIÓN INICIAL", result)
        self.assertIn("dinero", result.lower())

    def test_pasted_official_letter_extracts_agency_and_deadline(self):
        message = (
            "No entiendo esta carta del SEPE. Se le requiere aportar documentación "
            "en el plazo de 10 días hábiles desde la notificación. Fecha: 15/12/2026. "
            "Debe presentar los documentos indicados en su oficina electrónica."
        )
        result = self.reply(message)
        self.assertIn("SEPE", result)
        self.assertIn("10 días hábiles", result)
        self.assertIn("no calculo aquí la fecha límite", result.lower())

    def test_immigration_intake_asks_for_procedure_not_sensitive_ids(self):
        result = self.reply("Quiero renovar mi residencia")
        self.assertIn("Fecha de caducidad", result)
        self.assertIn("No envíes NIE", result)


if __name__ == "__main__":
    unittest.main()
