import unittest
from unittest.mock import patch

import requests

from amap_agent import Amap, plan_routes


class RouteTests(unittest.TestCase):
    def test_missing_key(self):
        with patch.dict("os.environ", {"AMAP_KEY": ""}), patch("amap_agent.dotenv_values", return_value={}), patch("requests.post") as post:
            self.assertIn("AMAP_KEY", plan_routes({}, "", "步行")[1])
            post.assert_not_called()

    def test_ambiguous_stop_no_shortcut(self):
        client = Amap("test", "步行")
        with patch.object(client, "get", return_value={"pois": [{"name": "公园"}]*2}):
            self.assertIsNone(client.locate("杭州", "公园"))
        points = [("甲", "1,1"), None, ("乙", "2,2")]
        with patch.object(client, "locate", side_effect=points), patch.object(client, "route") as route:
            day = client.plan_day({"day": 1, "city": "杭州", "stops": ["甲", "公园", "乙"]})
            self.assertEqual(day["count"], 0)
            route.assert_not_called()

    def test_modes(self):
        for mode in ["公交", "驾车", "步行"]:
            client = Amap("test", mode)
            field = "transits" if mode == "公交" else "paths"
            data = {"route": {field: [{"distance": "1200", "duration": "360"}]}}
            with patch.object(client, "get", return_value=data):
                self.assertEqual(client.route("杭州", "1,1", "2,2"), (1200, 360))

    def test_order_verified_with_duration(self):
        client = Amap("test", "驾车")
        points = [(str(i), f"{i},1") for i in (1, 3, 2, 4)]
        with patch.object(client, "route", return_value=(300, 60)):
            self.assertIn("1 → 2 → 3 → 4", client.faster_order("杭州", points, 300))
            self.assertFalse(client.faster_order("杭州", points, 120))

    @patch("requests.get", side_effect=requests.Timeout("key=secret"))
    def test_redaction(self, get):
        client = Amap("secret", "步行")
        self.assertIsNone(client.locate("杭州", "西湖"))
        self.assertTrue(client.stop_reason)
        self.assertNotIn("secret", client.stop_reason)
