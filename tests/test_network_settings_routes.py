import os
import unittest
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from app import global_network, network_settings_routes, request_metrics_routes


class NetworkSettingsRoutes(unittest.TestCase):
    def tearDown(self):
        global_network.configure(0)

    def test_persistence_validation_and_environment_flag(self):
        values, events = {}, []
        app = FastAPI()
        network_settings_routes.install(app, lambda k, default=None: values.get(k, default),
                                        lambda k, v: values.update({k: v}),
                                        lambda level, msg: events.append(msg))
        with patch.dict(os.environ, {"CINK_API_PERFORMANCE_ENABLED": "false"}):
            routes = {next(iter(r.methods)): r.endpoint for r in app.routes
                      if getattr(r, "path", "") == "/api/settings/network"}
            self.assertEqual(routes["GET"](), {"rate_kib": 0, "enabled": False, "api_performance_enabled": False})
            routes["PUT"](network_settings_routes.NetworkSettings(rate_kib=128))
            self.assertEqual(values["global_bandwidth_kib"], 128)
            self.assertEqual(global_network.current_rate(), 128)
            for value in (-1, 2147483648, "12", True):
                with self.assertRaises(ValidationError):
                    network_settings_routes.NetworkSettings(rate_kib=value)
            self.assertEqual(len(events), 1)

    def test_disabled_limit_retains_rate_across_restart_and_legacy_settings(self):
        values = {"global_bandwidth_kib": 128}
        read = lambda key, default=None: values.get(key, default)
        global_network.restore(read)
        self.assertEqual(global_network.current_rate(), 128)
        app = FastAPI()
        network_settings_routes.install(app, read, lambda k, v: values.update({k: v}), lambda *_: None)
        route = next(r for r in app.routes if getattr(r, "path", "") == "/api/settings/network" and "PUT" in r.methods)
        result = route.endpoint(network_settings_routes.NetworkSettings(rate_kib=128, enabled=False))
        self.assertEqual((result["rate_kib"], result["enabled"]), (128, False))
        global_network.configure(0)
        global_network.restore(read)
        self.assertEqual(global_network.current_rate(), 0)
        route.endpoint(network_settings_routes.NetworkSettings(rate_kib=128, enabled=True))
        self.assertEqual(global_network.current_rate(), 128)
        with self.assertRaises(HTTPException):
            route.endpoint(network_settings_routes.NetworkSettings(rate_kib=0, enabled=True))

    def test_disabled_performance_endpoint(self):
        app = FastAPI()
        request_metrics_routes.install(app)
        with patch.dict(os.environ, {"CINK_API_PERFORMANCE_ENABLED": "false"}):
            route = next(r for r in app.routes if getattr(r, "path", "") == "/api/performance")
            with self.assertRaises(HTTPException) as error:
                route.endpoint(None)
            self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
