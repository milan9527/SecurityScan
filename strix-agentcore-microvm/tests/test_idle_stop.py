import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock

spec = importlib.util.spec_from_file_location(
    "idle_stop", Path(__file__).resolve().parents[1] / "gpu-idle-stop.py"
)
idle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(idle)


def metrics(requests=1, queued=0, background=10):
    return f"""
sglang:num_running_reqs{{model_name="glm-5.3"}} 0
sglang:num_queue_reqs{{model_name="glm-5.3"}} {queued}
sglang:num_requests_total{{model_name="glm-5.3"}} {requests}
sglang:scheduler_idle_seconds_total {background}
sglang:process_cpu_seconds_total {background}
sglang:http_requests_total{{path="/v1/models"}} {background}
"""


class IdleMetricsTests(unittest.TestCase):
    def test_background_and_health_polls_are_not_activity(self):
        self.assertEqual(idle.activity(metrics()), idle.activity(metrics(background=50)))

    def test_brief_request_between_polls_is_activity(self):
        self.assertNotEqual(idle.activity(metrics()), idle.activity(metrics(requests=2)))

    def test_queued_requests_prevent_idle(self):
        self.assertEqual(idle.activity(metrics(queued=1))[0], 1)

    def test_missing_telemetry_is_not_idle(self):
        for text in ("", "sglang:num_running_reqs 0\nsglang:num_queue_reqs 0"):
            with self.assertRaises(ValueError):
                idle.activity(text)

    def test_stops_only_after_full_ten_minutes(self):
        clock = [0]
        response = MagicMock()
        response.__enter__.return_value.read.return_value = metrics().encode()

        def advance(seconds):
            clock[0] += seconds

        with patch.object(idle.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(idle.time, "sleep", side_effect=advance), \
             patch.object(idle.urllib.request, "urlopen", return_value=response), \
             patch.object(idle.subprocess, "run") as shutdown, \
             patch("builtins.print"):
            idle.main()
        self.assertEqual(clock[0], 600)
        shutdown.assert_called_once_with(["/usr/sbin/shutdown", "-h", "now"], check=True)
