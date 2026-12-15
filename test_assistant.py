import os
import unittest

os.environ.setdefault("TELEGRAM_INFO_BOT_TOKEN", "test-token")
os.environ.setdefault("TELEGRAM_WEBHOOK_SECRET", "")

from app import classify_message, specialist_reply


class AssistantToolTests(unittest.TestCase):
    def reply(self, message):
        result = specialist_reply(message)
        self.assertIsNotNone(result, f"No respondió a: {message}")
        return result[0]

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

    def test_immigration_intake_asks_for_procedure_not_sensitive_ids(self):
        result = self.reply("Quiero renovar mi residencia")
        self.assertIn("Fecha de caducidad", result)
        self.assertIn("No envíes NIE", result)


if __name__ == "__main__":
    unittest.main()
