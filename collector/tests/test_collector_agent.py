import httpx
import pytest

from agent.config import CollectorSettings
from agent.discovery.scanner import scan_authorized_cidrs, validate_target
from agent.main import CollectorAgent


def test_offline_buffer_stores_when_backend_down_and_flushes_on_recovery(tmp_path):
    backend_online = {"up": False}
    received_endpoints = []

    def handler(request: httpx.Request) -> httpx.Response:
        if not backend_online["up"]:
            raise httpx.ConnectError("Backend unreachable")
        received_endpoints.append(request.url.path)
        if request.url.path.endswith("/tasks"):
            return httpx.Response(200, json={"discovery_runs": [], "troubleshooting_tasks": []})
        return httpx.Response(200, json={"status": "online"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport, base_url="http://mock-backend/api/v1")

    settings = CollectorSettings(
        NETINFRAX_BACKEND_URL="http://mock-backend/api/v1",
        NETINFRAX_COLLECTOR_ID="col-test-01",
        NETINFRAX_COLLECTOR_TOKEN="nxc_secret",
        COLLECTOR_BUFFER_DB=str(tmp_path / "buf.db"),
    )
    agent = CollectorAgent(settings, client=client)

    # Backend down -> heartbeat & metrics are queued in SQLite
    ok = agent.heartbeat()
    ok_metrics = agent.push_metrics([{"device_id": "00000000-0000-0000-0000-000000000001", "status": "online", "cpu_percent": 42.0}])
    assert ok is False
    assert ok_metrics is False
    assert agent.queue.pending_count() == 2

    # Backend recovers -> flush delivers queued heartbeat and telemetry
    backend_online["up"] = True
    summary = agent.poll_and_execute_once()
    assert summary["flushed"] == 2
    assert summary["heartbeat"] is True
    assert agent.queue.pending_count() == 0
    assert "/api/v1/collectors/agent/heartbeat" in received_endpoints
    assert "/api/v1/collectors/agent/metrics" in received_endpoints


def test_target_validation_blocks_shell_injection_and_lab_scan_works():
    with pytest.raises(ValueError):
        validate_target("8.8.8.8; rm -rf /")

    lab = scan_authorized_cidrs(["10.250.0.0/24"], mode="lab")
    assert len(lab["devices"]) == 2
    assert len(lab["neighbors"]) == 1
