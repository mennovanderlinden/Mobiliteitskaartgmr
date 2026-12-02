"""Meet de beschikbaarheid van OV-fietsen bij de stations op de kaart.

Bron: de openbare OV-fietsfeed van openOV (http://fiets.openov.nl/locaties.json),
die de NS-gegevens over beschikbare huurfietsen doorgeeft.

Elke run slaat de actuele stand op als 'laatst'. Valt de run op een dinsdag
tussen 07:00 en 10:00 Nederlandse tijd, dan telt de meting ook mee voor het
gemiddelde op dinsdagochtend. De GitHub Action draait daarvoor elke dinsdag
om het half uur.
"""
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = "http://fiets.openov.nl/locaties.json"
OUT = os.path.join(ROOT, "data", "ovfiets.json")
NL = ZoneInfo("Europe/Amsterdam")
VENSTER = (7, 10)  # dinsdag 07:00 tot 10:00


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    y = math.radians(c - a)
    return 6371 * math.hypot(x, y)


def main():
    stations = json.load(open(os.path.join(ROOT, "data", "stations.json")))
    req = urllib.request.Request(FEED, headers={"User-Agent": "mobiliteitskaart-gmr (gedragsbeweging.nl)"})
    feed = json.load(urllib.request.urlopen(req, timeout=60))["locaties"]

    nu = datetime.now(timezone.utc)
    lokaal = nu.astimezone(NL)
    telt = lokaal.weekday() == 1 and VENSTER[0] <= lokaal.hour < VENSTER[1]
    slot = f"{lokaal.hour:02d}:{30 if lokaal.minute >= 30 else 0:02d}"

    try:
        data = json.load(open(OUT))
    except FileNotFoundError:
        data = {"locaties": {}}
    loc = data["locaties"]

    for code, v in feed.items():
        if "lat" not in v:
            continue
        # koppel aan het dichtstbijzijnde station op de kaart (binnen 600 m)
        best = min(stations, key=lambda s: km(v["lat"], v["lng"], s["lat"], s["lng"]))
        if km(v["lat"], v["lng"], best["lat"], best["lng"]) > 0.6:
            continue
        extra = v.get("extra", {})
        n = extra.get("rentalBikes")
        ft = extra.get("fetchTime")
        vers = ft is not None and abs(nu.timestamp() - ft) < 3 * 3600
        soort = "OV-ebike" if "ebike" in v.get("name", "").lower() else "OV-fiets"
        e = loc.setdefault(code.lower(), {"metingen": []})
        e.update({"station": best["code"], "naam": best["naam"], "soort": soort,
                  "lat": v["lat"], "lng": v["lng"]})
        if n is None or not vers:
            e["laatst"] = {"t": lokaal.isoformat(timespec="minutes"), "n": None}
            continue
        n = int(n)
        e["laatst"] = {"t": lokaal.isoformat(timespec="minutes"), "n": n}
        if telt:
            dag = lokaal.date().isoformat()
            if not any(m[0] == dag and m[1] == slot for m in e["metingen"]):
                e["metingen"].append([dag, slot, n])

    # samenvatting per locatie
    for e in loc.values():
        ms = e["metingen"][-400:]  # ruim een jaar aan dinsdagen
        e["metingen"] = ms
        if ms:
            vals = [m[2] for m in ms]
            per_slot = {}
            for _, s, n in ms:
                per_slot.setdefault(s, []).append(n)
            e["dinsdag"] = {
                "gem": round(sum(vals) / len(vals), 1),
                "min": min(vals),
                "max": max(vals),
                "leegAandeel": round(sum(1 for x in vals if x == 0) / len(vals), 2),
                "metingen": len(vals),
                "dagen": len({m[0] for m in ms}),
                "perTijd": {s: round(sum(v) / len(v), 1) for s, v in sorted(per_slot.items())},
            }
        else:
            e.pop("dinsdag", None)

    data["bijgewerkt"] = lokaal.isoformat(timespec="minutes")
    data["venster"] = "dinsdag 07:00-10:00"
    with open(OUT, "w") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(loc)} locaties, meting telt mee: {telt} ({lokaal:%a %H:%M})")


if __name__ == "__main__":
    sys.exit(main())
