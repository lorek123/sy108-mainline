#!/usr/bin/env python3
"""Build packages/udx-cellular/files/usr/share/udx-cellular/providers.json.

Inputs are the two pinned upstream APN databases, downloaded beforehand:

  providers.py SERVICEPROVIDERS_XML APNS_FULL_CONF_XML OUTPUT_JSON

GNOME mobile-broadband-provider-info (serviceproviders.xml) and the AOSP APN
database (device/sample etc/apns-full-conf.xml) at the commits in SOURCES.
Only Internet APNs that the cellular service accepts are kept (see
profile_validate in data.c and apn_auth_validate in apn.c). Per PLMN the AOSP
rows rank own-network before MVNO/reseller, dual-stack or IPv4 before
IPv6-only, then AOSP before GNOME: the automatic fallback takes the first
non-MVNO row for the SIM's home PLMN.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

SOURCES = [
    {
        "name": "GNOME mobile-broadband-provider-info",
        "commit": "70908ea88cceaa35b5259706f192ff72c8f92b66",
        "url": "https://raw.githubusercontent.com/GNOME/mobile-broadband-provider-info/"
        "70908ea88cceaa35b5259706f192ff72c8f92b66/serviceproviders.xml",
    },
    {
        "name": "AOSP APN database",
        "commit": "73f904fbeb872f5675cb5f18cd9dfb15856425a6",
        "url": "https://android.googlesource.com/device/sample/+/"
        "73f904fbeb872f5675cb5f18cd9dfb15856425a6/etc/apns-full-conf.xml",
    },
]

APN_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9.-]{0,99})?$")
PLMN_RE = re.compile(r"^[0-9]{5,6}$")
AOSP_AUTH = {"0": "none", "1": "pap", "2": "chap", "3": "chap"}


def credential(value):
    return len(value) <= 64 and all(32 <= ord(c) <= 126 and c not in '"\\' for c in value)


def row(plmn, name, country, apn, pdp, user, password, auth, source, mvno=None, primary=True):
    if not PLMN_RE.match(plmn) or not APN_RE.match(apn):
        return None
    if pdp not in ("IP", "IPV6", "IPV4V6"):
        return None
    if not credential(user) or not credential(password):
        return None
    if not user and not password:
        auth = "none"
    elif auth == "none":
        # Credentials without a stated method: PAP is what such carriers use.
        auth = "pap"
    r = {
        "plmn": plmn,
        "name": name.strip()[:64] or plmn,
        "country": country,
        "apn": apn,
        "pdp_type": pdp,
        "username": user,
        "password": password,
        "auth_method": auth,
        "source": source,
    }
    if mvno:
        r["mvno_type"] = mvno
    if not primary:
        # GNOME lists resellers on their host network's ID without a marker.
        r["primary"] = False
    return r


def gnome(path):
    rows = []
    for country in ET.parse(path).getroot().iter("country"):
        cc = country.get("code", "")
        for provider in country.iter("provider"):
            name = provider.findtext("name") or ""
            primary = provider.get("primary")  # "true", "false" or unmarked
            for gsm in provider.iter("gsm"):
                ids = [n.get("mcc", "") + n.get("mnc", "") for n in gsm.iter("network-id")]
                for apn in gsm.iter("apn"):
                    usages = [u.get("type", "") for u in apn.iter("usage")]
                    if usages and not any("internet" in u for u in usages):
                        continue
                    auth = apn.find("authentication")
                    method = (auth.get("method") if auth is not None else "") or "none"
                    for plmn in ids:
                        r = row(plmn, name, cc, apn.get("value", ""), "IPV4V6",
                                (apn.findtext("username") or "").strip(),
                                (apn.findtext("password") or "").strip(),
                                method if method in ("pap", "chap") else "none", "gnome",
                                primary=primary != "false")
                        if r:
                            r["_marked"] = primary == "true"
                            rows.append(r)
    # Unmarked providers sharing a PLMN with an explicit primary="true" one
    # are resellers on that network (e.g. Multimo and INEA on Orange PL).
    marked = {r["plmn"] for r in rows if r["_marked"]}
    for r in rows:
        if r["plmn"] in marked and not r.pop("_marked"):
            r["primary"] = False
        r.pop("_marked", None)
    return rows


def aosp(path):
    rows = []
    for apn in ET.parse(path).getroot().iter("apn"):
        types = [t.strip() for t in apn.get("type", "default").split(",")]
        if "default" not in types and "*" not in types:
            continue
        r = row(apn.get("mcc", "") + apn.get("mnc", ""), apn.get("carrier", ""), "",
                apn.get("apn", ""), apn.get("protocol", "IP"), apn.get("user", ""),
                apn.get("password", ""), AOSP_AUTH.get(apn.get("authtype", "0"), "none"),
                "aosp", apn.get("mvno_type") or None)
        if r:
            rows.append(r)
    return rows


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    g, a = gnome(argv[1]), aosp(argv[2])
    country = {}
    for r in g:
        country.setdefault(r["plmn"], r["country"])
    for r in a:
        if not r["country"]:
            r["country"] = country.get(r["plmn"], "")
    # Own-network entries first; IPv6-only last, as it needs CLAT for IPv4
    # (e.g. a WireGuard endpoint); AOSP's carrier-tuned rows before GNOME.
    rank = lambda r: ("mvno_type" in r or r.get("primary") is False,
                      r["pdp_type"] == "IPV6", r["source"] != "aosp")
    out, seen = [], set()
    for r in sorted(a + g, key=lambda r: (r["plmn"],) + rank(r)):
        key = (r["plmn"], r["apn"].lower(), r["username"], r.get("mvno_type"))
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    with open(argv[3], "w") as f:
        json.dump({"sources": SOURCES, "providers": out}, f, separators=(",", ":"), ensure_ascii=False)
        f.write("\n")
    print(f"{len(out)} rows, {len({r['plmn'] for r in out})} PLMNs, "
          f"{len({r['plmn'][:3] for r in out})} MCCs (gnome {len(g)}, aosp {len(a)})")


if __name__ == "__main__":
    main(sys.argv)
