#!/bin/bash
# For a company's IT: the signing key for --company-key, and signed updates
# for --company-update. Needs OpenSSL 3.
#
#   tools/company-vpn-sign.sh key NAME
#       makes NAME.key (private: keep it safe, never on the laptops) and
#       NAME.pub (give it at the first install: --company-key NAME.pub)
#   tools/company-vpn-sign.sh sign NAME.key UPDATE.json
#       writes UPDATE.json.sig. Send both files; on each laptop:
#       sudo /opt/tsfw-kit/install.sh --company-update UPDATE.json
#
# UPDATE.json (every field replaces the current one; serial must go up):
#   {"tsfw-kit-company-vpn": 1, "serial": 2,
#    "servers": ["vpn.example.com:1194/udp", "vpn2.example.com:443/tcp"],
#    "domains": ["corp.example.com"], "dns": ["10.0.0.53"]}
# "dns" may be left out: the DNS server the VPN pushes is used. A "new_key"
# field (a PEM public key) replaces the key for later updates.
set -euo pipefail
case ${1:-} in
  key)
    [ -n "${2:-}" ] && [ ! -e "$2.key" ] || { echo "usage: $0 key NAME (NAME.key must not exist)"; exit 64; }
    (umask 077; openssl genpkey -algorithm ed25519 -out "$2.key")
    openssl pkey -in "$2.key" -pubout -out "$2.pub"
    echo "private key: $2.key (keep it off the laptops)"; echo "public key:  $2.pub (--company-key $2.pub)" ;;
  sign)
    [ -r "${2:-}" ] && [ -r "${3:-}" ] || { echo "usage: $0 sign NAME.key UPDATE.json"; exit 64; }
    python3 -c 'import json,sys; u=json.load(open(sys.argv[1])); assert u.get("tsfw-kit-company-vpn")==1 and isinstance(u.get("serial"),int) and u.get("servers")' "$3" \
      || { echo "$3: needs \"tsfw-kit-company-vpn\": 1, an integer \"serial\" and \"servers\""; exit 1; }
    openssl pkeyutl -sign -inkey "$2" -rawin -in "$3" -out "$3.sig"
    echo "signed: $3.sig" ;;
  *) sed -n '2,17p' "$0"; exit 64 ;;
esac
