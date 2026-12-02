"""Bushaltes in en rond de GMR met het aantal busvertrekken op dinsdagochtend.

Bron: de landelijke GTFS-dienstregeling van OVapi (https://gtfs.ovapi.nl/nl/gtfs-nl.zip).
Per halte (stoparea, beide richtingen samen) telt het script de vertrekken tussen
07:00 en 10:00 op de eerstvolgende dinsdag, en welke lijnen er stoppen.

Gebruik: python3 scrape/bus.py [pad-naar-gtfs-nl.zip]
Zonder pad downloadt het script de GTFS zelf.
"""
import csv
import io
import json
import math
import os
import sys
import urllib.request
import zipfile
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://gtfs.ovapi.nl/nl/gtfs-nl.zip"
OUT = os.path.join(ROOT, "data", "bushaltes.json")
VAN, TOT = 7 * 3600, 10 * 3600
BUS = {"3", "11", "700", "704", "715"}  # bus, trolleybus en varianten
BBOX = (51.70, 52.12, 5.50, 6.36)  # lat_min, lat_max, lon_min, lon_max
BIJ_TERREIN_M = 800


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    y = math.radians(c - a)
    return 6371 * math.hypot(x, y)


def sec(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def rows(z, name):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))


def main():
    pad = sys.argv[1] if len(sys.argv) > 1 else None
    if not pad:
        pad = "/tmp/gtfs-nl.zip"
        urllib.request.urlretrieve(URL, pad)
    z = zipfile.ZipFile(pad)

    d = date.today()
    while d.weekday() != 1:
        d += timedelta(days=1)
    dag = d.strftime("%Y%m%d")

    diensten = {r["service_id"] for r in rows(z, "calendar_dates.txt")
                if r["date"] == dag and r["exception_type"] == "1"}
    routes = {r["route_id"]: r for r in rows(z, "routes.txt") if r["route_type"] in BUS}
    trips = {}
    for r in rows(z, "trips.txt"):
        if r["service_id"] in diensten and r["route_id"] in routes:
            trips[r["trip_id"]] = r["route_id"]

    stops, areas = {}, {}
    for r in rows(z, "stops.txt"):
        lat, lon = float(r["stop_lat"]), float(r["stop_lon"])
        if r["location_type"] == "1":
            areas[r["stop_id"]] = r
        elif r["location_type"] in ("0", "") and BBOX[0] < lat < BBOX[1] and BBOX[2] < lon < BBOX[3]:
            stops[r["stop_id"]] = r

    vertrek = {}  # stop_id -> list of (trip_id, route_id)
    for r in rows(z, "stop_times.txt"):
        s = r["stop_id"]
        if s not in stops:
            continue
        t = r["trip_id"]
        if t not in trips or r["pickup_type"] == "1" or not r["departure_time"]:
            continue
        if VAN <= sec(r["departure_time"]) < TOT:
            vertrek.setdefault(s, []).append((t, trips[t]))

    # alle haltes met een busvertrek op dinsdagochtend, gegroepeerd per stoparea
    groepen = {}
    for sid, s in stops.items():
        if sid not in vertrek:
            continue
        key = s["parent_station"] or ("los:" + sid)
        groepen.setdefault(key, []).append(sid)

    terr = json.load(open(os.path.join(ROOT, "data", "terreinen.json")))["terreinen"]
    gem = json.load(open(os.path.join(ROOT, "data", "gemeenten.json")))

    out = []
    for key, sids in groepen.items():
        lat = sum(float(stops[s]["stop_lat"]) for s in sids) / len(sids)
        lon = sum(float(stops[s]["stop_lon"]) for s in sids) / len(sids)
        naam = areas.get(key, stops[sids[0]])["stop_name"] if not key.startswith("los:") else stops[sids[0]]["stop_name"]
        ritten = {t for s in sids for t, _ in vertrek[s]}
        lijnen = sorted({routes[r]["route_short_name"] for s in sids for _, r in vertrek[s]},
                        key=lambda x: (len(x), x))
        dichtst = min((min(km(lat, lon, p, q) for p, q in t["locs"]) for t in terr), default=99)
        out.append({
            "id": key, "naam": naam, "lat": round(lat, 6), "lng": round(lon, 6),
            "vertrekPerUur": round(len(ritten) / 3, 1),
            "lijnen": lijnen,
            "perrons": len(sids),
            "bijTerrein": dichtst * 1000 <= BIJ_TERREIN_M,
        })

    out.sort(key=lambda h: -h["vertrekPerUur"])
    json.dump({"dag": d.isoformat(), "venster": "07:00-10:00", "bijTerreinM": BIJ_TERREIN_M,
               "bron": "GTFS-dienstregeling OVapi (CC0)", "haltes": out},
              open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"{len(out)} haltes, waarvan {sum(h['bijTerrein'] for h in out)} bij een terrein; dag {d}")


if __name__ == "__main__":
    main()
