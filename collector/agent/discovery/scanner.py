import ipaddress
import platform
import re
import socket
import subprocess

SAFE_TARGET_RE = re.compile(r"^[a-zA-Z0-9.\-:]+$")


def validate_target(target: str) -> str:
    cleaned = target.strip()
    if not cleaned or len(cleaned) > 255 or not SAFE_TARGET_RE.match(cleaned):
        raise ValueError(f"Unsafe or invalid network target: {target!r}")
    return cleaned


def run_ping(target: str, count: int = 2) -> dict:
    host = validate_target(target)
    flag = "-n" if platform.system().lower().startswith("win") else "-c"
    try:
        proc = subprocess.run(
            ["ping", flag, str(count), host],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return {
            "success": proc.returncode == 0,
            "output": (proc.stdout or proc.stderr or "").strip(),
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {"success": False, "output": f"Ping execution failed: {exc}"}


def run_dns_lookup(target: str) -> dict:
    host = validate_target(target)
    try:
        try:
            ipaddress.ip_address(host)
            rev, _, _ = socket.gethostbyaddr(host)
            return {"success": True, "output": f"PTR {host} -> {rev}", "resolved": [rev]}
        except ValueError:
            _, _, ips = socket.gethostbyname_ex(host)
            return {"success": True, "output": f"A {host} -> {', '.join(ips)}", "resolved": ips}
    except OSError as exc:
        return {"success": False, "output": f"DNS lookup failed: {exc}", "resolved": []}


def probe_tcp(ip: str, ports: tuple[int, ...] = (22, 80, 443, 161)) -> list[int]:
    open_ports = []
    for port in ports:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.25)
            if sock.connect_ex((ip, port)) == 0:
                open_ports.append(port)
    return open_ports


def scan_authorized_cidrs(cidr_ranges: list[str], mode: str = "production", max_hosts: int = 64) -> dict:
    """Scan only explicitly authorized CIDR blocks. In lab mode, emits clearly labeled lab fixtures."""
    networks = [ipaddress.ip_network(c.strip(), strict=False) for c in cidr_ranges]
    if not networks:
        raise ValueError("No authorized CIDR ranges provided")

    if mode == "lab":
        first_net = networks[0]
        prefix = "10.250.0"
        if first_net.version == 4:
            prefix = ".".join(str(first_net.network_address).split(".")[:3])
        return {
            "devices": [
                {
                    "name": "Lab-Core-Router",
                    "hostname": "lab-core-rtr",
                    "device_type": "router",
                    "manufacturer": "Cisco",
                    "management_ip": f"{prefix}.1",
                    "status": "online",
                    "interfaces": [{"port_number": 1, "port_name": "Gi0/1", "status": "up", "speed_mbps": 1000}],
                },
                {
                    "name": "Lab-Access-Switch",
                    "hostname": "lab-acc-sw",
                    "device_type": "l2_switch",
                    "manufacturer": "Aruba",
                    "management_ip": f"{prefix}.2",
                    "status": "online",
                    "interfaces": [{"port_number": 24, "port_name": "1/1/24", "status": "up", "speed_mbps": 1000}],
                },
            ],
            "neighbors": [
                {
                    "local_hostname": "lab-core-rtr",
                    "local_port": "Gi0/1",
                    "remote_hostname": "lab-acc-sw",
                    "remote_ip": f"{prefix}.2",
                    "remote_port": "1/1/24",
                    "protocol": "lldp",
                    "verified": True,
                }
            ],
        }

    discovered_devices = []
    scanned = 0
    for net in networks:
        if net.version != 4:
            continue
        for host in net.hosts():
            if scanned >= max_hosts:
                break
            scanned += 1
            ip_str = str(host)
            open_ports = probe_tcp(ip_str, (22, 80, 443))
            if open_ports:
                try:
                    hostname = socket.gethostbyaddr(ip_str)[0]
                except OSError:
                    hostname = ip_str
                discovered_devices.append(
                    {
                        "name": hostname,
                        "hostname": hostname,
                        "device_type": "router" if 22 in open_ports and 443 in open_ports else "server",
                        "management_ip": ip_str,
                        "status": "online",
                        "interfaces": [],
                    }
                )
    return {"devices": discovered_devices, "neighbors": []}
