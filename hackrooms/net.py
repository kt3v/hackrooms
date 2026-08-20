from __future__ import annotations

import os
import socket
import subprocess
import sys


def local_ipv4() -> list[str]:
    found: list[str] = []

    def add(ip: str | None) -> None:
        if not ip or ip.startswith("127.") or ip in found:
            return
        found.append(ip)

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("1.1.1.1", 80))
        add(sock.getsockname()[0])
        sock.close()
    except OSError:
        pass

    if sys.platform == "darwin":
        for iface in ("en0", "en1", "en2", "bridge0"):
            try:
                ip = subprocess.check_output(
                    ["ipconfig", "getifaddr", iface],
                    text=True,
                    stderr=subprocess.DEVNULL,
                ).strip()
                add(ip)
            except (OSError, subprocess.CalledProcessError):
                pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            add(info[4][0])
    except OSError:
        pass

    extra = os.environ.get("HACKROOMS_EXTRA_HOSTS", "")
    for item in extra.split(","):
        add(item.strip())
    return found


def public_urls(port: int) -> list[str]:
    urls = [f"http://127.0.0.1:{port}"]
    urls.extend(f"http://{ip}:{port}" for ip in local_ipv4())
    return urls


def transport_allowlists(port: int) -> tuple[list[str], list[str]]:
    bases = ["localhost", "127.0.0.1", "[::1]", *local_ipv4()]
    try:
        hn = socket.gethostname()
        if hn and hn not in bases:
            bases.append(hn)
    except OSError:
        pass
    hosts: list[str] = []
    origins: list[str] = []
    for base in bases:
        hosts.extend([base, f"{base}:*", f"{base}:{port}"])
        if base.startswith("["):
            origins.extend(
                [
                    f"http://{base}",
                    f"http://{base}:*",
                    f"http://{base}:{port}",
                ]
            )
        else:
            origins.extend(
                [
                    f"http://{base}",
                    f"http://{base}:*",
                    f"http://{base}:{port}",
                ]
            )
    # unique, stable order
    hosts = list(dict.fromkeys(hosts))
    origins = list(dict.fromkeys(origins))
    return hosts, origins
