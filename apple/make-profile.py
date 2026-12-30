#!/usr/bin/env python3
"""Makes a configuration profile (.mobileconfig) for an iPhone, iPad or Mac:
the Apple counterpart of tsfw-kit's DNS lock.

  apple/make-profile.py [--supervised] [--removal-password PW] [--no-app-installs] [-o FILE]

Without --supervised (any iPhone, iPad or Mac): every app's DNS goes to
Cloudflare Families over HTTPS (adult sites blocked, SafeSearch forced).
Apple lets whoever knows the device passcode (on a Mac, an admin) remove a
profile installed by hand, so Screen Time does the locking there (see
apple/README.md).

With --supervised (an iPhone or iPad supervised with Apple Configurator on a
Mac), the profile also:
  - can't be removed (or only with --removal-password, kept by someone else),
  - and its DNS setting can't be switched off,
  - turns on Apple's adult-site filter, with the kit's cloud-browser and
    bypass sites (components/dns-guard/extra-block.txt) never allowed,
  - stops VPNs being added, other profiles being installed, the phone being
    erased from Settings, and iCloud Private Relay,
  - with --no-app-installs, stops apps being installed (VPN apps, other
    browsers) until it is removed.
Those settings need supervision: an unsupervised device refuses them.
"""
import argparse
import os
import plistlib
import sys
import uuid

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAMILIES_DOH = "https://family.cloudflare-dns.com/dns-query"
FAMILIES = ["1.1.1.3", "1.0.0.3", "2606:4700:4700::1113", "2606:4700:4700::1003"]
ID = "io.github.thegodtune.tsfw-kit"


def payload(kind, key, name, **settings):
    return {"PayloadType": kind, "PayloadVersion": 1, "PayloadIdentifier": f"{ID}.{key}",
            "PayloadUUID": str(uuid.uuid4()).upper(), "PayloadDisplayName": name, **settings}


def deny_list():
    # Apple's filter matches these as text inside the address; at most 500.
    names = []
    for line in open(os.path.join(KIT, "components/dns-guard/extra-block.txt")):
        line = line.split("#", 1)[0].strip()
        if line and line not in names:
            names.append(line)
    return names[:500]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--supervised", action="store_true", help="the locked profile, for a supervised iPhone or iPad")
    ap.add_argument("--removal-password", help="with --supervised: the profile can be removed with this password only")
    ap.add_argument("--no-app-installs", action="store_true", help="with --supervised: no apps can be installed")
    ap.add_argument("-o", "--output", help="where to write it (default: tsfw-kit.mobileconfig or tsfw-kit-supervised.mobileconfig)")
    a = ap.parse_args()
    if (a.removal_password or a.no_app_installs) and not a.supervised:
        ap.error("--removal-password and --no-app-installs need --supervised (Apple ignores or refuses them otherwise)")

    dns = payload("com.apple.dnsSettings.managed", "dns", "Cloudflare Families DNS",
                  DNSSettings={"DNSProtocol": "HTTPS", "ServerURL": FAMILIES_DOH, "ServerAddresses": FAMILIES})
    content = [dns]
    if a.supervised:
        dns["ProhibitDisablement"] = True
        content.append(payload("com.apple.webcontent-filter", "webfilter", "Adult sites and cloud browsers",
                               FilterType="BuiltIn", AutoFilterEnabled=True, DenyListURLs=deny_list()))
        restrictions = {
            "allowVPNCreation": False,
            "allowUIConfigurationProfileInstallation": False,
            "allowEraseContentAndSettings": False,
            "allowCloudPrivateRelay": False,
            "allowExplicitContent": False,
        }
        if a.no_app_installs:
            restrictions["allowAppInstallation"] = False
        content.append(payload("com.apple.applicationaccess", "restrictions", "Restrictions", **restrictions))
        if a.removal_password:
            content.append(payload("com.apple.profileRemovalPassword", "removal-password", "Removal password",
                                   RemovalPassword=a.removal_password))

    profile = {
        "PayloadType": "Configuration", "PayloadVersion": 1,
        "PayloadIdentifier": ID + (".supervised" if a.supervised else ""),
        "PayloadUUID": str(uuid.uuid4()).upper(),
        "PayloadDisplayName": "tsfw-kit" + (" (supervised)" if a.supervised else ""),
        "PayloadDescription": "Filtered DNS (Cloudflare Families) for every app"
                              + (", Apple's adult-site filter, and locks against getting around them." if a.supervised else "."),
        "PayloadOrganization": "tsfw-kit",
        "PayloadContent": content,
    }
    if a.supervised:
        # With a removal password, removable with it; without one, not at all.
        profile["PayloadRemovalDisallowed"] = not a.removal_password
    out = a.output or ("tsfw-kit-supervised.mobileconfig" if a.supervised else "tsfw-kit.mobileconfig")
    with open(out, "wb") as f:
        plistlib.dump(profile, f)
    print(f"wrote {out}")
    if a.removal_password:
        print("The removal password is inside the file in plain text: keep the file private, and let whoever holds the password make it.", file=sys.stderr)


if __name__ == "__main__":
    main()
