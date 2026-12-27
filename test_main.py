import unittest
from unittest.mock import Mock, patch

import main


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.source = {"result": {"date_updated": "2024-03-14", "resources": [
            {"format": "GeoJSON", "url": "https://example.org/data"}
        ]}}
        self.target = {"metadata": {"data_source": {"title": "14.03.2024"}}}
        self.responses = {
            main.BERLIN_DE_API_URL: Mock(status_code=200, **{"json.return_value": self.source}),
            main.WO_IST_MARKT_DE_WEBSITE_URL: Mock(status_code=200, **{"json.return_value": self.target}),
            main.BERLIN_DE_WEBSITE_URL: Mock(status_code=200),
            "https://example.org/data": Mock(status_code=200),
        }
        get = patch("main.requests.get", side_effect=lambda url, **kw: self.responses[url])
        self.get = get.start()
        self.addCleanup(get.stop)

    def test_success(self):
        self.assertEqual(main.main(), 0)
        self.assertEqual(self.get.call_count, 4)

    def test_redirect_still_compares_dates(self):
        self.responses[main.BERLIN_DE_WEBSITE_URL] = Mock(
            status_code=301, headers={"Location": "/new"})
        with patch("builtins.print") as output:
            self.assertEqual(main.main(), 1)
        self.assertFalse(self.get.call_args_list[0].kwargs["allow_redirects"])
        self.assertIn("/new", str(output.call_args_list))
        output.assert_any_call("✅ The dates do match.")

    def test_missing_geojson(self):
        self.source["result"]["resources"] = []
        self.assertEqual(main.main(), 1)

    def test_unavailable_api_still_checks_target(self):
        self.responses[main.BERLIN_DE_API_URL] = Mock(status_code=404, headers={})
        self.assertEqual(main.main(), 1)
        self.assertIn(main.WO_IST_MARKT_DE_WEBSITE_URL,
                      [call.args[0] for call in self.get.call_args_list])

    def test_invalid_json(self):
        self.responses[main.BERLIN_DE_API_URL].json.side_effect = ValueError()
        self.assertEqual(main.main(), 1)

    def test_dates_differ(self):
        self.source["result"]["date_updated"] = "2024-03-15"
        self.assertEqual(main.main(), 1)

    def test_timeout(self):
        self.get.side_effect = main.requests.Timeout()
        self.assertEqual(main.main(), 1)
        self.assertEqual(self.get.call_count, 3)
