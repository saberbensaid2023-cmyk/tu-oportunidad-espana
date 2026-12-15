import os
import unittest

os.environ.setdefault("TELEGRAM_INFO_BOT_TOKEN", "test-token")
os.environ.setdefault("TELEGRAM_WEBHOOK_SECRET", "")

from app import classify_message, specialist_reply, filter_family_jobs, family_provinces_keyboard, profession_keyboard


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
        ]
        self.assertEqual([j["title"] for j in filter_family_jobs(jobs, 4)], ["Peón agrícola"])
        self.assertEqual([j["title"] for j in filter_family_jobs(jobs, 6, "Huelva")], ["Limpiador de oficinas"])
        self.assertEqual(filter_family_jobs(jobs, 99), [])
    def test_family_province_keyboard_preserves_selected_family(self):
        keyboard = family_provinces_keyboard(4)
        callbacks = [button["callback_data"] for row in keyboard["inline_keyboard"] for button in row]
        self.assertIn("familia_prov_4_22", callbacks)
        self.assertIn("familia_4", callbacks)
        self.assertEqual(family_provinces_keyboard(99), profession_keyboard())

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
