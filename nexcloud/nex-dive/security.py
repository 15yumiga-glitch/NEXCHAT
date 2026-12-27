"""Loopback and browser-origin checks for the local NEX DIVE agent."""
import ipaddress

HOST = "127.0.0.1"
PORT = 8765


def is_allowed_local_request(client_ip, host, origin=None, referer=None):
    try:
        if not ipaddress.ip_address(client_ip).is_loopback:
            return False
    except ValueError:
        return False
    if str(host or "").lower() not in {f"{HOST}:{PORT}", f"localhost:{PORT}"}:
        return False
    if origin and origin not in {f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"}:
        return False
    if referer and not (referer.startswith(f"http://{HOST}:{PORT}/") or referer.startswith(f"http://localhost:{PORT}/")):
        return False
    return True
