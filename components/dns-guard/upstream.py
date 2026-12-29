"""dns-guard's upstream: only ever Cloudflare Families.

dnsmasq (dns-guard) asks unbound on 127.0.0.3, and unbound asks Families
over TLS (certificate checked) whenever TLS can get out, so nothing between
this machine and Cloudflare can change the answers; over plain DNS only
while it can't (a network that blocks port 853). The switch happens in
unbound (its small upstream file, reloaded in milliseconds), never by
reloading dnsmasq, which holds the whole blocklist and its cache.

dnsmasq asks Families directly only while unbound isn't answering at all.
On a company machine (--company-vpn) dnsmasq also sends the company's
internal domains to the DNS server its VPN pushed (written by the company
VPN refresher, which wakes this with SIGUSR1).
"""
import json
import os
import re
import secrets
import signal
import socket
import ssl
import struct
import subprocess
import time

DNSMASQ_FILE = "/var/lib/dns-guard/upstream.conf"
UNBOUND_FILE = "/var/lib/dns-guard/unbound-upstream.conf"
CA_CONF = "/var/lib/dns-guard/unbound-ca.conf"
COMPANY = "/run/tsfw-kit/company-dns-servers"
COMPANY_JSON = "/etc/tsfw-kit/company-vpn.json"

FAMILIES = ["1.1.1.3", "1.0.0.3", "2606:4700:4700::1113", "2606:4700:4700::1003"]
NAME = "family.cloudflare-dns.com"
VIA_UNBOUND = "# Families through unbound (127.0.0.3)\nserver=127.0.0.3\n"
DIRECT = "# Families directly (unbound isn't answering)\n" + "".join(f"server={a}\n" for a in FAMILIES)
# unbound uses Families' IPv4 addresses: where IPv6 has no route, unbound
# keeps trying the IPv6 ones and answers slowly (or, before 1.17, not at all).
# dnsmasq's direct fallback still has all four.
UNBOUND_TLS = ("# Cloudflare Families over TLS (written by dns-guard-upstream)\n"
               "forward-zone:\n  name: \".\"\n  forward-tls-upstream: yes\n"
               + "".join(f"  forward-addr: {a}@853#{NAME}\n" for a in FAMILIES[:2]))
UNBOUND_PLAIN = ("# Cloudflare Families, plain DNS: TLS can't get out on this network (written by dns-guard-upstream)\n"
                 "forward-zone:\n  name: \".\"\n"
                 + "".join(f"  forward-addr: {a}\n" for a in FAMILIES[:2]))


def query(name):
    return (struct.pack(">HHHHHH", secrets.randbits(16), 0x0100, 1, 0, 0, 0)
            + b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0"
            + struct.pack(">HH", 1, 1))


def replied(q, r):
    # Same id, and an answer from Cloudflare (NOERROR or NXDOMAIN; not SERVFAIL).
    return len(r) >= 12 and r[:2] == q[:2] and (r[3] & 0x0F) in (0, 3)


def fresh():
    # A new name each time, so the reply can't come from a cache.
    return f"probe-{secrets.token_hex(6)}.cloudflare.com"


def tls_works():
    """DNS over TLS straight to Families, its certificate checked."""
    ca = None
    try:
        m = re.search(r'tls-cert-bundle:\s*"([^"]+)"', open(CA_CONF).read())
        ca = m.group(1) if m else None
    except OSError:
        pass
    try:
        ctx = ssl.create_default_context(cafile=ca)
    except (OSError, ssl.SSLError):
        ctx = ssl.create_default_context()
    for addr in FAMILIES[:2]:
        q = query(fresh())
        try:
            with socket.create_connection((addr, 853), timeout=4) as s, \
                    ctx.wrap_socket(s, server_hostname=NAME) as t:
                t.sendall(struct.pack(">H", len(q)) + q)
                n = struct.unpack(">H", t.recv(2))[0]
                r = b""
                while len(r) < n:
                    chunk = t.recv(n - len(r))
                    if not chunk:
                        break
                    r += chunk
                if replied(q, r):
                    return True
        except (OSError, ssl.SSLError, struct.error):
            continue
    return False


def udp_answers(addr):
    q = query(fresh())
    try:
        with socket.socket(socket.AF_INET6 if ":" in addr else socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(3)
            s.sendto(q, (addr, 53))
            return replied(q, s.recv(4096))
    except OSError:
        return False


def read(path):
    try:
        return open(path).read()
    except OSError:
        return None


def write(path, content):
    tmp = path + ".new"
    with open(tmp, "w") as f:
        f.write(content)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def company():
    """server=/DOMAIN/IP lines for the company's internal domains only."""
    try:
        domains = set(json.load(open(COMPANY_JSON)).get("domains", []))
        lines = open(COMPANY).read().splitlines()
    except (OSError, ValueError):
        return ""
    ok = [l for l in lines if (m := re.fullmatch(r"server=/([a-z0-9.-]+)/([0-9a-fA-F.:]+)", l)) and m.group(1) in domains]
    return "".join(f"{l}\n" for l in ok)


def set_unbound(content, why):
    if read(UNBOUND_FILE) == content:
        return
    write(UNBOUND_FILE, content)
    subprocess.run(["systemctl", "kill", "-s", "HUP", "--kill-whom=main", "dns-guard-tls.service"], capture_output=True)
    print(why, flush=True)


def set_dnsmasq(content, why):
    extra = company()
    if extra:
        content += "# The company's internal domains, to the DNS its VPN pushed\n" + extra
    if read(DNSMASQ_FILE) == content:
        return
    write(DNSMASQ_FILE, content)
    subprocess.run(["systemctl", "kill", "-s", "HUP", "--kill-whom=main", "dns-guard.service"], capture_output=True)
    print(why, flush=True)


woken = False


def wake(*_):
    global woken
    woken = True


def main():
    global woken
    signal.signal(signal.SIGUSR1, wake)
    tls_fails = unbound_fails = 0
    start = time.time()
    while True:
        # unbound: TLS whenever it works; plain only after two misses, and
        # only if plain works (offline, both fail and nothing changes).
        if tls_works():
            tls_fails = 0
            set_unbound(UNBOUND_TLS, "using Cloudflare Families over TLS")
        else:
            tls_fails += 1
            if tls_fails >= 2 and read(UNBOUND_FILE) != UNBOUND_PLAIN and any(udp_answers(a) for a in FAMILIES[:2]):
                set_unbound(UNBOUND_PLAIN, "TLS to Cloudflare Families can't get out on this network: using plain DNS to Families")
        # dnsmasq: through unbound, unless unbound itself stopped answering.
        if udp_answers("127.0.0.3"):
            unbound_fails = 0
            set_dnsmasq(VIA_UNBOUND, "dns-guard asks Families through unbound")
        else:
            unbound_fails += 1
            if unbound_fails >= 3 and any(udp_answers(a) for a in FAMILIES[:2]):
                set_dnsmasq(DIRECT, "unbound isn't answering: dns-guard asks Families directly")
        # Quickly after boot or a change, then every 30 seconds (or at once
        # when the company VPN's DNS changes).
        woken = False
        quick = time.time() - start < 60 or tls_fails == 1 or 0 < unbound_fails < 3
        end = time.time() + (5 if quick else 30)
        while time.time() < end and not woken:
            time.sleep(1)


if __name__ == "__main__":
    main()
