import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tripmate-skill" / "scripts"))
from question_flow import collect


class SkillTests(unittest.TestCase):
    def test_stage_order(self):
        form = dict(destination="南京", days=5)
        for fields, expected in [
            ({}, "NEED_TRIP_INFO"),
            (dict(origin="武汉"), "NEED_DATE"),
            (dict(date_status="skipped"), "NEED_TRAVEL_INFO"),
            (dict(people=2, budget=3000, round_trip_mode="高铁", city_transport="公交"), "NEED_BUDGET_SCOPE"),
            (dict(include_round_trip=True), "NEED_PREFERENCES"),
            (dict(preference="轻松", special="无特殊要求", lodging="经济实惠"), "NEED_SERVICES"),
            (dict(external_services=["高德路线"]), "READY"),
        ]:
            form.update(fields)
            self.assertEqual(collect(form)["status"], expected)
        self.assertFalse(collect(form)["data"]["meituan"])
