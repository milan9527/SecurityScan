#!/usr/bin/env python3
"""Stop the retained EC2 through OS shutdown after 600 seconds of model idle."""
import json
import re
import subprocess
import time
import urllib.request

IDLE_SECONDS = 600
INTERVAL = 10
METRICS_URL = "http://127.0.0.1:8000/metrics"
REQUEST_COUNTERS = {
    "sglang:num_requests_total",
    "sglang:prompt_tokens_total",
    "sglang:generation_tokens_total",
}


def activity(text):
    gauges, counters = {}, {}
    for line in text.splitlines():
        match = re.match(r"([a-zA-Z_:][a-zA-Z0-9_:]*)(\{.*\})?\s+([0-9.eE+-]+)$", line)
        if not match:
            continue
        name, labels, value = match.groups()
        if name in ("sglang:num_running_reqs", "sglang:num_queue_reqs"):
            gauges[name + (labels or "")] = float(value)
        if name in REQUEST_COUNTERS:
            counters[name + (labels or "")] = float(value)
    if not any(k.startswith("sglang:num_running_reqs") for k in gauges):
        raise ValueError("running request metrics missing")
    if not any(k.startswith("sglang:num_queue_reqs") for k in gauges):
        raise ValueError("queued request metrics missing")
    if not counters:
        raise ValueError("request counters missing")
    return sum(gauges.values()), counters


def main():
    last_activity = time.monotonic()
    previous = None
    ready = False
    while True:
        try:
            with urllib.request.urlopen(METRICS_URL, timeout=5) as response:
                running, counters = activity(response.read().decode())
            now = time.monotonic()
            if previous is None or running > 0 or counters != previous:
                last_activity = now
            previous = counters
            if not ready:
                print(json.dumps({"event": "monitoring", "idle_seconds": IDLE_SECONDS}), flush=True)
                ready = True
            if now - last_activity >= IDLE_SECONDS:
                print(json.dumps({"event": "idle_stop", "idle_seconds": now - last_activity}), flush=True)
                subprocess.run(["/usr/sbin/shutdown", "-h", "now"], check=True)
                return
        except Exception as exc:
            # Unknown telemetry is never evidence that the model is idle.
            last_activity = time.monotonic()
            previous = None
            if ready:
                print(json.dumps({"event": "metrics_unavailable", "error": type(exc).__name__}), flush=True)
            ready = False
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
