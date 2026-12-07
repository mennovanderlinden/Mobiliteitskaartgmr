"""Wegwerkzaamheden met veel hinder in de GMR, uit Melvin (NDW open data).

Bron: de planningsfeed wegwerkzaamheden en evenementen van NDW
(https://opendata.ndw.nu/planningsfeed_wegwerkzaamheden_en_evenementen.xml.gz, DATEX II v3).
Daarin staan alle werkzaamheden die wegbeheerders in Melvin invoeren, ook die van Rijkswaterstaat.

Het script bewaart alleen meldingen die
- (deels) in een van de GMR-gemeenten liggen (de omleidingsroutes tellen niet mee),
- nog niet voorbij zijn en binnen twaalf maanden beginnen,
- hinderklasse 3 of 4 hebben (10 minuten of meer verwachte vertraging)
  of hindercategorie A of B,
- minstens drie dagen duren (losse nacht- en weekendafsluitingen vallen af).

Gebruik: python3 scrape/melvin.py [pad-naar-planningsfeed.xml.gz]
Zonder pad downloadt het script de feed zelf.
"""
import gzip
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://opendata.ndw.nu/planningsfeed_wegwerkzaamheden_en_evenementen.xml.gz"
OUT = os.path.join(ROOT, "data", "werkzaamheden.json")
GEM = os.path.join(ROOT, "data", "gemeenten.json")

SIT = "{http://datex2.eu/schema/3/situation}"
LOC = "{http://datex2.eu/schema/3/locationReferencing}"
COM = "{http://datex2.eu/schema/3/common}"
NLE = "{http://datex2.eu/schema/3/nlExtensions}"
XSI = "{http://www.w3.org/2001/XMLSchema-instance}type"

VERTRAGING = {0: "geen vertraging", 1: "minder dan 5 minuten", 2: "5 tot 10 minuten",
              3: "10 tot 30 minuten", 4: "meer dan 30 minuten"}


def ringen(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [p[0] for p in polys]


def in_ring(x, y, ring):
    binnen = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            binnen = not binnen
        j = i
    return binnen


def tijd(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def dunner(pts, n=60):
    if len(pts) <= n:
        return pts
    stap = (len(pts) - 1) / (n - 1)
    return [pts[round(i * stap)] for i in range(n)]


def main():
    gem = json.load(open(GEM, encoding="utf-8"))
    rs = [r for g in gem for r in ringen(g["geom"])]
    bbox = (min(p[0] for r in rs for p in r), max(p[0] for r in rs for p in r),
            min(p[1] for r in rs for p in r), max(p[1] for r in rs for p in r))

    def in_gmr(lon, lat):
        if not (bbox[0] <= lon <= bbox[1] and bbox[2] <= lat <= bbox[3]):
            return False
        return any(in_ring(lon, lat, r) for r in rs)

    if len(sys.argv) > 1:
        bron = gzip.open(sys.argv[1])
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "mobiliteitskaart-gmr"})
        bron = gzip.GzipFile(fileobj=urllib.request.urlopen(req, timeout=300))

    nu = datetime.now(timezone.utc)
    grens = nu + timedelta(days=365)
    uit = []
    for _, el in ET.iterparse(bron):
        if el.tag != SIT + "situation":
            continue
        recs = [r for r in el.iter(SIT + "situationRecord") if not r.get(XSI, "").endswith("ReroutingManagement")]
        lijnen, punten = [], []
        for r in recs:
            for p in r.iter(LOC + "posList"):
                v = [float(x) for x in p.text.split()]
                pts = [[round(v[i + 1], 5), round(v[i], 5)] for i in range(0, len(v) - 1, 2)]
                (lijnen if len(pts) > 1 else punten).append(pts if len(pts) > 1 else pts[0])
            for pc in r.iter(LOC + "pointCoordinates"):
                punten.append([round(float(pc.findtext(LOC + "longitude")), 5), round(float(pc.findtext(LOC + "latitude")), 5)])
        alle = [p for l in lijnen for p in l] + punten
        if not alle or not any(in_gmr(x, y) for x, y in alle):
            el.clear()
            continue
        start = [tijd(x.text) for x in el.iter(COM + "overallStartTime")]
        eind = [tijd(x.text) for x in el.iter(COM + "overallEndTime")]
        if not start:
            el.clear()
            continue
        s, e = min(start), (max(eind) if eind else None)
        if (e and e < nu) or s > grens:
            el.clear()
            continue
        klassen = [int(x.text[-1]) for x in el.iter(NLE + "roadworkHindranceClass") if x.text]
        cats = [x.text[-1] for x in el.iter(NLE + "roadworkHindranceCategory") if x.text]
        k = max(klassen) if klassen else None
        c = min(cats) if cats else None
        if not ((k or 0) >= 3 or c in ("A", "B")) or (e and (e - s).days < 3):
            el.clear()
            continue
        maatregel = sorted({x.text for x in el.iter(SIT + "roadOrCarriagewayOrLaneManagementType")})
        opm = [x.findtext(f"{SIT}comment/{COM}values/{COM}value") for x in el.iter(SIT + "generalPublicComment")]
        opm = [re.sub(r"\s+", " ", o).strip() for o in opm if o and o.strip()]
        titel = re.sub(r"\s*\(\d+\)\s*$", "", opm[0]) if opm else ""
        oorzaak = el.findtext(f".//{SIT}cause/{SIT}causeDescription/{COM}values/{COM}value") or ""
        afz = "weg dicht" if "roadClosed" in maatregel or any("dicht in beide" in o.lower() for o in opm) else (
            "rijbaan dicht" if "carriagewayClosures" in maatregel else (
                "rijstroken dicht" if "laneClosures" in maatregel else ""))
        uit.append({
            "id": el.get("id"),
            "titel": titel or oorzaak or "Wegwerkzaamheden",
            "oorzaak": oorzaak,
            "toelichting": [o for o in opm[1:4] if not o.lower().startswith(("beperking", "project:"))][:2],
            "bron": el.findtext(f".//{SIT}source/{COM}sourceName/{COM}values/{COM}value") or "",
            "start": s.date().isoformat(),
            "eind": e.date().isoformat() if e else None,
            "dagen": (e - s).days if e else None,
            "klasse": k,
            "vertraging": VERTRAGING.get(k),
            "categorie": c,
            "afsluiting": afz,
            "lijnen": [dunner(l) for l in lijnen if any(in_gmr(x, y) for x, y in l)],
            "punten": [p for p in punten if in_gmr(*p)][:5],
        })
        el.clear()

    uit.sort(key=lambda w: (w["start"], w["titel"]))
    json.dump({"bijgewerkt": nu.isoformat(timespec="minutes"),
               "bron": "Melvin, NDW open data (planningsfeed wegwerkzaamheden en evenementen)",
               "filter": "in de GMR, binnen 12 maanden, hinderklasse 3-4 of hindercategorie A-B, minstens 3 dagen",
               "werkzaamheden": uit}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{len(uit)} werkzaamheden opgeslagen in {OUT}")


if __name__ == "__main__":
    main()
