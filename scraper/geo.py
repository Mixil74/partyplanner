"""Coordinates for venues: source data first, then a cache, then OpenStreetMap
Nominatim (max 1 request/second per their usage policy), then the city centre."""
import json
import os
import time

from .cities import lookup_city
from .common import norm

NOMINATIM = "https://nominatim.openstreetmap.org/search"
# Rough bounding box for NL + Flemish border region, to reject wrong matches.
BBOX = (50.65, 3.2, 53.7, 7.3)


def in_bbox(lat, lon):
    return lat is not None and lon is not None and BBOX[0] <= lat <= BBOX[2] and BBOX[1] <= lon <= BBOX[3]


class Geocoder:
    def __init__(self, cache_path, http, user_agent, max_lookups=150, log=print):
        self.path = cache_path
        self.http = http
        self.ua = user_agent
        self.max = max_lookups
        self.used = 0
        self.log = log
        self.cache = {}
        if os.path.exists(cache_path):
            with open(cache_path, encoding="utf-8") as f:
                self.cache = json.load(f)

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=1, sort_keys=True)

    def _nominatim(self, q):
        if self.used >= self.max:
            return None
        self.used += 1
        time.sleep(1.1)
        try:
            r = self.http.s.get(NOMINATIM, params={"q": q, "format": "jsonv2", "limit": 1,
                                                   "countrycodes": "nl,be"},
                                headers={"User-Agent": self.ua}, timeout=20)
            r.raise_for_status()
            res = r.json()
            if res:
                lat, lon = float(res[0]["lat"]), float(res[0]["lon"])
                if in_bbox(lat, lon):
                    return {"lat": lat, "lon": lon, "city": None, "how": "nominatim", "q": q}
        except Exception as e:  # noqa: BLE001
            self.log(f"geocoder: {q!r} mislukt: {e}")
        return None

    def locate(self, ev):
        """Fill ev lat/lon (+ city if missing). Sets ev['approx']=True for city-centre fallback."""
        city_hit = lookup_city(ev.get("city"))
        if city_hit:
            ev["city"] = city_hit[0]
        if in_bbox(ev.get("lat"), ev.get("lon")):
            self._remember(ev, "source")
            return
        key = f"{norm(ev.get('venue'))}|{norm(ev.get('city'))}"
        hit = self.cache.get(key)
        if hit is None and ev.get("venue"):
            parts = [ev["venue"], ev.get("address"), ev.get("city")]
            hit = self._nominatim(", ".join(p for p in parts if p))
            if not hit and ev.get("address") and ev.get("city"):
                hit = self._nominatim(f"{ev['address']}, {ev['city']}")
            if not hit and ev.get("city"):
                hit = self._nominatim(f"{ev['venue']}, {ev['city']}")
            # Cache misses too, so we don't hammer Nominatim every day.
            self.cache[key] = hit or {"miss": True}
        if hit and not hit.get("miss"):
            ev["lat"], ev["lon"] = hit["lat"], hit["lon"]
            if not ev.get("city") and hit.get("city"):
                ev["city"] = hit["city"]
            return
        if city_hit:
            ev["lat"], ev["lon"] = city_hit[1], city_hit[2]
            ev["approx"] = True

    def _remember(self, ev, how):
        if not ev.get("venue"):
            return
        key = f"{norm(ev.get('venue'))}|{norm(ev.get('city'))}"
        if key not in self.cache or self.cache[key].get("miss"):
            self.cache[key] = {"lat": ev["lat"], "lon": ev["lon"], "city": ev.get("city"), "how": how}
