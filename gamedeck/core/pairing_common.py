"""Shared LAN-address policy and result-retention constants for phone pairing."""
import ipaddress
import socket

RESULT_GRACE = 20.0
UNREAD_WIPE = 120.0


def _rfc1918(ip):
    """True only for classic private IPv4 LAN ranges (not CGNAT/mesh 100.64/10)."""
    try:
        a = ipaddress.ip_address(str(ip))
    except ValueError:
        return False
    if a.version != 4:
        return False
    return (a in ipaddress.ip_network("10.0.0.0/8") or
            a in ipaddress.ip_network("172.16.0.0/12") or
            a in ipaddress.ip_network("192.168.0.0/16"))


def lan_ip():
    """Pick an RFC1918 address, preferring the default route."""
    candidates = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        candidates.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_DGRAM):
            candidates.append(info[4][0])
    except OSError:
        pass
    for ip in candidates:
        if _rfc1918(ip):
            return ip
    raise RuntimeError("Aucune adresse LAN privée (10/8, 172.16/12 ou 192.168/16) : connecter la machine au Wi-Fi/Ethernet")
