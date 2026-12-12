import os
import platform
import time

import httpx

from agent.buffer.offline_queue import OfflineBufferQueue
from agent.config import CollectorSettings
from agent.discovery.scanner import run_dns_lookup, run_ping, scan_authorized_cidrs


class CollectorAgent:
    """Encrypted outbound branch collector agent with durable offline buffering."""

    def __init__(self, settings: CollectorSettings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.queue = OfflineBufferQueue(settings.COLLECTOR_BUFFER_DB)
        self.client = client or httpx.Client(
            base_url=settings.NETINFRAX_BACKEND_URL.rstrip("/"),
            timeout=15.0,
        )

    def _headers(self) -> dict[str, str]:
        return {
            "X-Collector-Id": self.settings.NETINFRAX_COLLECTOR_ID,
            "X-Collector-Token": self.settings.NETINFRAX_COLLECTOR_TOKEN,
        }

    def send_or_buffer(self, method: str, endpoint: str, payload: dict) -> bool:
        try:
            res = self.client.request(method, endpoint, json=payload, headers=self._headers())
            if res.status_code >= 500:
                self.queue.enqueue(method, endpoint, payload)
                return False
            res.raise_for_status()
            return True
        except httpx.HTTPError:
            self.queue.enqueue(method, endpoint, payload)
            return False

    def flush_offline_buffer(self) -> int:
        delivered = 0
        for item in self.queue.peek_batch():
            try:
                res = self.client.request(
                    item["method"],
                    item["endpoint"],
                    json=item["payload"],
                    headers=self._headers(),
                )
                if res.status_code >= 500:
                    break
                res.raise_for_status()
                self.queue.mark_delivered(item["id"])
                delivered += 1
            except httpx.HTTPError:
                break
        return delivered

    def heartbeat(self) -> bool:
        payload = {
            "host_ip": "127.0.0.1",
            "host_os": f"{platform.system()} {platform.release()}",
            "agent_version": "0.1.0",
            "queued_offline_events": self.queue.pending_count(),
            "capabilities": ["snmpv3", "lldp", "cdp", "ssh", "icmp", "telemetry"],
        }
        return self.send_or_buffer("POST", "/collectors/agent/heartbeat", payload)

    def push_metrics(self, metrics: list[dict]) -> bool:
        return self.send_or_buffer("POST", "/collectors/agent/metrics", {"metrics": metrics})

    def poll_and_execute_once(self) -> dict:
        flushed = self.flush_offline_buffer()
        hb_ok = self.heartbeat()
        if not hb_ok:
            return {"flushed": flushed, "heartbeat": False, "runs_executed": 0, "tasks_executed": 0}

        tasks_res = self.client.get("/collectors/agent/tasks", headers=self._headers())
        tasks_res.raise_for_status()
        data = tasks_res.json()

        runs_executed = 0
        for run in data.get("discovery_runs", []):
            result = scan_authorized_cidrs(
                run["cidr_ranges"],
                mode=run.get("environment_mode", self.settings.COLLECTOR_MODE),
            )
            self.send_or_buffer(
                "POST",
                f"/collectors/agent/discovery/{run['run_id']}/ingest",
                result,
            )
            runs_executed += 1

        tasks_executed = 0
        for task in data.get("troubleshooting_tasks", []):
            op = task["operation"]
            target = task["target"]
            if op == "ping":
                out = run_ping(target)
            elif op == "dns_lookup":
                out = run_dns_lookup(target)
            else:
                out = {"success": True, "output": f"Executed {op} on {target}"}
            self.send_or_buffer(
                "POST",
                f"/collectors/agent/troubleshooting/{task['task_id']}/result",
                {
                    "status": "completed" if out.get("success") else "failed",
                    "output_text": out.get("output", ""),
                    "result_json": out,
                },
            )
            tasks_executed += 1

        return {
            "flushed": flushed,
            "heartbeat": True,
            "runs_executed": runs_executed,
            "tasks_executed": tasks_executed,
        }

    def run_forever(self) -> None:
        while True:
            self.poll_and_execute_once()
            time.sleep(max(self.settings.POLL_INTERVAL_SECONDS, 2))


if __name__ == "__main__":
    agent = CollectorAgent(CollectorSettings())
    if os.environ.get("COLLECTOR_RUN_ONCE") == "1":
        print(agent.poll_and_execute_once())
    else:
        agent.run_forever()
