"""dns-guard's upstream: only ever Cloudflare Families.

dnsmasq (dns-guard) asks unbound on 127.0.0.3, which asks Families over TLS
(certificate checked), so nothing between this machine and Cloudflare can
change the answers. Only while TLS can't get out (a network that blocks
port 853), or unbound isn't answering, does dnsmasq ask Families' plain
addresses directly. Switching reloads dnsmasq, so it happens only when
that changes, not back and forth.
On a company machine (--company-vpn) dnsmasq also sends the company's
internal domains to the DNS server its VPN pushed (written by the company
VPN refresher; a change is picked up within a second).
"""
import json
import os
import re
import secrets
import socket
import ssl
import struct
import subprocess
import time

DNSMASQ_FILE = "/var/lib/dns-guard/upstream.conf"
CA_CONF = "/var/lib/dns-guard/unbound-ca.conf"
COMPANY = "/run/tsfw-kit/company-dns-servers"
COMPANY_JSON = "/etc/tsfw-kit/company-vpn.json"

FAMILIES = ["1.1.1.3", "1.0.0.3", "2606:4700:4700::1113", "2606:4700:4700::1003"]
NAME = "family.cloudflare-dns.com"
VIA_UNBOUND = "# Cloudflare Families over TLS, through unbound (127.0.0.3)\nserver=127.0.0.3\n"
DIRECT = "# Cloudflare Families, plain DNS (TLS isn't working on this network)\n" + "".join(f"server={a}\n" for a in FAMILIES)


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




def set_dnsmasq(content, why):
    extra = company()
    if extra:
        content += "# The company's internal domains, to the DNS its VPN pushed\n" + extra
    if read(DNSMASQ_FILE) == content:
        return
    write(DNSMASQ_FILE, content)
    subprocess.run(["systemctl", "kill", "-s", "HUP", "dns-guard.service"], capture_output=True)
    print(why, flush=True)


def stamp(path):
    try:
        st = os.stat(path)
        return st.st_mtime_ns, st.st_size
    except OSError:
        return None


def main():
    # The company DNS file is watched, not signalled: a signal sent while
    # this is (re)starting would kill it before a handler is set.
    fails = 0
    start = time.time()
    while True:
        seen = stamp(COMPANY)
        # Through unbound when TLS gets out and unbound answers; directly
        # (plain) only after three misses, and only if plain works (offline,
        # everything fails and nothing changes).
        if tls_works() and udp_answers("127.0.0.3"):
            fails = 0
            set_dnsmasq(VIA_UNBOUND, "using Cloudflare Families over TLS")
        else:
            fails += 1
            if fails >= 3 and any(udp_answers(a) for a in FAMILIES[:2]):
                set_dnsmasq(DIRECT, "TLS to Cloudflare Families isn't working on this network: asking its plain addresses")
        # Quickly after boot or a change, then every 30 seconds (or at once
        # when the company VPN's DNS changes).
        quick = time.time() - start < 60 or 0 < fails < 3
        end = time.time() + (5 if quick else 30)
        while time.time() < end and stamp(COMPANY) == seen:
            time.sleep(1)


def once():
    """At install, before dnsmasq starts: write the right file from the start,
    so dnsmasq never has to switch (and stall) right after."""
    import sys
    for _ in range(8):
        if tls_works() and udp_answers("127.0.0.3"):
            write(DNSMASQ_FILE, VIA_UNBOUND)
            print("tls")
            return
        time.sleep(2)
    write(DNSMASQ_FILE, DIRECT)
    print("plain")
    sys.exit(0)


if __name__ == "__main__":
    import sys
    once() if sys.argv[1:] == ["--once"] else main()
