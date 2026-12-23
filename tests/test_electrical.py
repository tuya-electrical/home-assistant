"""Run without an account or a network connection."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from custom_components.tuya_electrical import ElectricalCoordinator
from custom_components.tuya_electrical.cloud import ROOT, Cloud
from custom_components.tuya_electrical.model import points


def power(**overrides):
    return {
        "code": "power",
        "type": "instant",
        "data_spec": {"type": "value", "scale": 1, "unit": "W"},
        **overrides,
    }


class ModelTests(TestCase):
    def test_raw_and_display(self):
        (p,) = points([power()])
        self.assertEqual(p.parse(1205), 120.5)
        self.assertEqual(p.unit, "W")
        for raw in ("nan", "inf", None, "bad"):
            self.assertIsNone(p.parse(raw))
        (displayed,) = points([power(value_encoding="display")])
        self.assertEqual(displayed.parse("120.5"), 120.5)

    def test_alarm(self):
        (p,) = points(
            [{"code": "fault", "type": "alarm", "data_spec": {"type": "boolean"}}]
        )
        self.assertTrue(p.alarm)
        self.assertIs(p.parse(1), True)
        self.assertIs(p.parse("false"), False)
        self.assertIsNone(p.parse("unavailable"))

    def test_ambiguous_unsupported_and_hidden(self):
        self.assertEqual(points([power(), power()]), [])
        for row in (
            None,
            {},
            power(data_spec={"type": "raw"}),
            power(is_disabled=True),
            power(access="wo"),
            power(data_spec={"type": "value", "scale": -1}),
        ):
            self.assertEqual(points([row]), [])

    def test_out_of_order_and_device_isolation(self):
        c = SimpleNamespace(
            timestamps={},
            cloud=SimpleNamespace(specs={k: points([power()]) for k in ("a", "b")}),
        )

        def update(value, stamp):
            return [{"code": "power", "value": value, "time": stamp}]

        data = ElectricalCoordinator.merge(
            c, None, {"a": update(1205, 10), "b": update(1205, 10)}
        )
        later = ElectricalCoordinator.merge(
            c,
            data,
            {
                "a": update(2125, 12) + update(31, 11),
                "unknown": update(5, 13),
                "b": [{"code": "extra", "value": 3}],
            },
        )
        self.assertEqual(later, {("a", "power"): 2125, ("b", "power"): 1205})
        self.assertEqual(data[("a", "power")], 1205)

    @patch("custom_components.tuya_electrical.cloud.Manager")
    def test_energy_requests(self, manager):
        manager.return_value.home_repository.query_homes.return_value = [
            SimpleNamespace(id="h")
        ]
        cloud = Cloud(
            dict.fromkeys(("user_code", "terminal_id", "endpoint", "token_info")),
            lambda _: None,
        )
        calls = []

        def request(path, params):
            calls.append((path, params))
            if path == ROOT + "home/devices":
                result = [
                    {"id": k, "category": k} for k in ("zndb", "dlq", "cz", "dlq")
                ]
            elif path.endswith("/specifications"):
                result = [power()]
            else:
                result = [{"code": "power", "value": 1205}]
            return {"success": True, "result": result}

        cloud.api.get.side_effect = request
        cloud.discover()
        self.assertEqual(set(cloud.devices), {"zndb", "dlq"})
        self.assertEqual(set(cloud.snapshot()), {"zndb", "dlq"})
        self.assertEqual(len(calls), 5)
        for category in ("dlq", "zndb"):
            self.assertIn(
                (ROOT + category + "/energy/specifications", {"new_version": "true"}),
                calls,
            )
            self.assertIn((ROOT + category + "/energy/properties", None), calls)
