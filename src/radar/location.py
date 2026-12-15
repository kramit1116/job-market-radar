"""Work mode (remote / hybrid / on-site) and a country, from the location string and the text.

The gazetteer here is a small built-in list of countries and large cities, a stand-in for GeoNames (CC BY 4.0), which is loaded in the
snapshot kernel. Anything not found is "unknown": that is reported, not guessed."""

from __future__ import annotations

import re
from dataclasses import dataclass

VERSION = 1
COUNTRIES = {
    "united states": "US", "usa": "US", "us": "US", "united kingdom": "GB", "uk": "GB", "england": "GB", "germany": "DE", "deutschland": "DE",
    "france": "FR", "spain": "ES", "portugal": "PT", "italy": "IT", "netherlands": "NL", "ireland": "IE", "poland": "PL", "sweden": "SE",
    "norway": "NO", "denmark": "DK", "finland": "FI", "switzerland": "CH", "austria": "AT", "belgium": "BE", "india": "IN", "canada": "CA",
    "australia": "AU", "singapore": "SG", "japan": "JP", "brazil": "BR", "mexico": "MX", "israel": "IL", "estonia": "EE", "romania": "RO",
}  # fmt: skip
CITIES = {
    "new york": "US", "nyc": "US", "san francisco": "US", "seattle": "US", "austin": "US", "boston": "US", "chicago": "US", "los angeles": "US",
    "london": "GB", "manchester": "GB", "edinburgh": "GB", "berlin": "DE", "munich": "DE", "hamburg": "DE", "paris": "FR", "madrid": "ES",
    "barcelona": "ES", "lisbon": "PT", "amsterdam": "NL", "dublin": "IE", "warsaw": "PL", "stockholm": "SE", "oslo": "NO", "copenhagen": "DK",
    "helsinki": "FI", "zurich": "CH", "vienna": "AT", "bangalore": "IN", "bengaluru": "IN", "mumbai": "IN", "hyderabad": "IN", "pune": "IN",
    "delhi": "IN", "toronto": "CA", "vancouver": "CA", "sydney": "AU", "melbourne": "AU", "tokyo": "JP", "tel aviv": "IL", "tallinn": "EE",
}  # fmt: skip
_REMOTE = re.compile(r"\b(remote|work from home|wfh|distributed|anywhere)\b", re.I)
_HYBRID = re.compile(r"\b(hybrid)\b", re.I)
_ONSITE = re.compile(r"\b(on-?site|in[- ]office|in[- ]person)\b", re.I)
_NOT_REMOTE = re.compile(r"\b(no remote|not remote|remote is not|onsite only|on-?site only)\b", re.I)


@dataclass(frozen=True, slots=True)
class Place:
    mode: str  # remote | hybrid | onsite | unknown
    country: str  # ISO code or ""


def classify(location: str, title: str = "", text: str = "") -> Place:
    head = f"{location} {title}"
    blob = f"{head} {text[:1500]}"
    if _NOT_REMOTE.search(blob):
        mode = "onsite"
    elif _HYBRID.search(blob):
        mode = "hybrid"
    elif _REMOTE.search(head):
        mode = "remote"
    elif _ONSITE.search(blob):
        mode = "onsite"
    elif _REMOTE.search(text[:1500]):
        mode = "remote"
    else:
        mode = "onsite" if location.strip() else "unknown"
    low = location.lower()
    country = ""
    for name, code in {**CITIES, **COUNTRIES}.items():
        if re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", low):
            country = code
            break
    return Place(mode, country)
