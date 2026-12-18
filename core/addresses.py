"""Resolve Cupertino APNs against primary address points without guessing a unit."""
from collections import Counter, defaultdict
from contextlib import closing
import json
import re
import sqlite3
from urllib.parse import urlencode

import httpx

URL = "https://gis.cupertino.org/cupgis/rest/services/Public/Address_Points_Primary/FeatureServer/0/query"


def normalize(apn):
    digits = re.sub(r"[\s-]", "", apn or "")
    if re.fullmatch("[0-9]{8}", digits):
        return f"{digits[:3]} {digits[3:5]} {digits[5:]}"


def fetch(client, batch):
    values = ",".join(f"'{key}'" for key in batch)
    response = client.get(URL, params={
        "where": f"APN_SPACE IN ({values})", "outSR": 4326, "f": "json",
        "outFields": "APN_SPACE,ADDRESS,City,STATE,ZIP,STREET_NAM",
    })
    response.raise_for_status()
    data = response.json()
    if "error" in data or "features" not in data:
        raise ValueError(f"Address lookup failed: {data.get('error')}")
    if data.get("exceededTransferLimit"):
        if len(batch) == 1:
            raise ValueError("Too many addresses for one parcel")
        mid = len(batch) // 2
        return fetch(client, batch[:mid]) + fetch(client, batch[mid:])
    return data["features"]


def refresh(db):
    parcels = db.execute_query("SELECT id, apn FROM properties WHERE lower(jurisdiction)='cupertino'")
    keys = sorted({normalize(p["apn"]) for p in parcels} - {None})
    found = defaultdict(dict)
    with httpx.Client(timeout=30) as client:
        for start in range(0, len(keys), 25):
            batch = keys[start:start + 25]
            for feature in fetch(client, batch):
                a = feature["attributes"]
                key = normalize(a["APN_SPACE"])
                address = " ".join((a["ADDRESS"] or "").upper().split())
                if key not in batch or not address or normalize(address) == key:
                    continue
                point = feature.get("geometry") or {}
                city = a.get("City") or "Cupertino"
                state = a.get("STATE") or "CA"
                zipcode = str(a.get("ZIP") or "").split("-")[0]
                full = f"{address}, {city}, {state} {zipcode}".strip()
                found[key][full] = dict(address=full, street=a.get("STREET_NAM") or address,
                                        lat=point.get("y"), lon=point.get("x"))
    counts = Counter()
    with closing(sqlite3.connect(db.db_path)) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS parcel_addresses (
            property_id INTEGER PRIMARY KEY, candidates TEXT NOT NULL, assigned TEXT)""")
        for p in parcels:
            choices = list(found[normalize(p["apn"])].values())
            counts[status(choices)] += 1
            assigned = choices[0]["address"] if len(choices) == 1 else None
            # Replace only empty fields or a previous assignment made by this resolver.
            conn.execute("""UPDATE properties SET address=? WHERE id=? AND
                (COALESCE(TRIM(address),'')='' OR address=(SELECT assigned FROM parcel_addresses
                WHERE property_id=?))""", (assigned, p["id"], p["id"]))
            conn.execute("INSERT OR REPLACE INTO parcel_addresses VALUES (?, ?, ?)",
                         (p["id"], json.dumps(choices), assigned))
    return dict(counts)


def status(choices):
    return "Multiple" if len(choices) > 1 else "Unique" if choices else "Unmatched"


def candidates(db):
    if not db.execute_query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='parcel_addresses'"):
        return {}
    return {r["property_id"]: json.loads(r["candidates"])
            for r in db.execute_query("SELECT * FROM parcel_addresses")}


def links(choice):
    address = choice["address"]
    result = {"Maps": "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": address})}
    if choice["lat"] is not None and choice["lon"] is not None:
        result["Street View"] = "https://www.google.com/maps/@" + "?" + urlencode({
            "api": 1, "map_action": "pano", "viewpoint": f"{choice['lat']},{choice['lon']}"})
    for site in ("Zillow", "Redfin"):
        result[site] = "https://www.google.com/search?" + urlencode({"q": f"site:{site.lower()}.com {address}"})
    return result


def enrich(rows, lookup, street="", match="All"):
    result = []
    for row in rows:
        choices = lookup.get(row["property_id"], [])
        label = status(choices) if row["property_id"] in lookup else "Not checked"
        if match != "All" and match != label:
            continue
        if street and not any(street.casefold() in (c["street"] + " " + c["address"].split(",")[0]).casefold()
                              for c in choices):
            continue
        item = dict(row, match=label, candidates=" | ".join(c["address"] for c in choices))
        if len(choices) == 1:
            item.update(links(choices[0]), address=choices[0]["address"])
        elif choices:
            item["address"] = None
        result.append(item)
    return result
