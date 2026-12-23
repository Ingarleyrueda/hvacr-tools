from django.test import TestCase

from diagnosis.engine import SAFETY_NOTES, build_checklist


class CalculatorDefinitionTests(TestCase):
    def test_cfm_calculation(self):
        from .definitions import BY_SLUG

        result = BY_SLUG["cfm-requerido"]["compute"]({"btu_h": "12000", "delta_t_f": "20"})
        self.assertEqual(result, {"cfm": 555.6})

    def test_tons_conversion(self):
        from .definitions import BY_SLUG

        result = BY_SLUG["toneladas-desde-btu"]["compute"]({"btu_h": "36000"})
        self.assertEqual(result["tons"], 3.0)

    def test_screening_load(self):
        from .definitions import BY_SLUG

        result = BY_SLUG["carga-estimada-area"]["compute"](
            {"area_sqft": "1000", "ceiling_ft": "8", "occupants": "2"}
        )
        self.assertEqual(result["btu_h"], 25800)
        self.assertEqual(result["tons"], 2.15)

    def test_refrigerant_is_guidance_not_calculation(self):
        from .definitions import BY_SLUG

        result = BY_SLUG["carga-refrigerante"]["compute"](
            {"refrigerant": "R-410A", "line_set_ft": "25", "equipment_tons": "2"}
        )
        self.assertIn("no se calcula", result["message"].lower())


class DiagnosisEngineTests(TestCase):
    def test_checklist_includes_safety_and_symptom_steps(self):
        from types import SimpleNamespace

        session = SimpleNamespace(symptoms=["no_enfria"], readings={})
        result = build_checklist(session)
        self.assertGreaterEqual(len(result["steps"]), 4)
        self.assertTrue(result["next_steps"])
        self.assertTrue(SAFETY_NOTES)
        self.assertIn("refrigerante", " ".join(SAFETY_NOTES).lower())
