"""Work mode (remote / hybrid / on-site) and a country, from the location string and the text.

The gazetteer here is a small built-in list of countries and large cities, a stand-in for GeoNames (CC BY 4.0), which is loaded in the
snapshot kernel. Anything not found is "unknown": that is reported, not guessed."""

from __future__ import annotations

import re
from dataclasses import dataclass

VERSION = 2  # 2: more countries and cities, US state codes, and the title is searched when the location field is empty (Hacker News)
COUNTRIES = {
    "united states": "US", "usa": "US", "us": "US", "united kingdom": "GB", "uk": "GB", "england": "GB", "germany": "DE", "deutschland": "DE",
    "france": "FR", "spain": "ES", "portugal": "PT", "italy": "IT", "netherlands": "NL", "ireland": "IE", "poland": "PL", "sweden": "SE",
    "norway": "NO", "denmark": "DK", "finland": "FI", "switzerland": "CH", "austria": "AT", "belgium": "BE", "india": "IN", "canada": "CA",
    "australia": "AU", "singapore": "SG", "japan": "JP", "brazil": "BR", "mexico": "MX", "israel": "IL", "estonia": "EE", "romania": "RO",
    "korea": "KR", "china": "CN", "hong kong": "HK", "thailand": "TH", "vietnam": "VN", "indonesia": "ID", "philippines": "PH", "uae": "AE",
    "saudi arabia": "SA", "turkey": "TR", "greece": "GR", "czech": "CZ", "hungary": "HU", "argentina": "AR", "colombia": "CO", "chile": "CL",
    "nigeria": "NG", "kenya": "KE", "south africa": "ZA", "new zealand": "NZ", "taiwan": "TW", "ukraine": "UA", "lithuania": "LT", "latvia": "LV",
}  # fmt: skip
CITIES = {
    "new york": "US", "nyc": "US", "san francisco": "US", "seattle": "US", "austin": "US", "boston": "US", "chicago": "US", "los angeles": "US",
    "london": "GB", "manchester": "GB", "edinburgh": "GB", "berlin": "DE", "munich": "DE", "hamburg": "DE", "paris": "FR", "madrid": "ES",
    "barcelona": "ES", "lisbon": "PT", "amsterdam": "NL", "dublin": "IE", "warsaw": "PL", "stockholm": "SE", "oslo": "NO", "copenhagen": "DK",
    "helsinki": "FI", "zurich": "CH", "vienna": "AT", "bangalore": "IN", "bengaluru": "IN", "mumbai": "IN", "hyderabad": "IN", "pune": "IN",
    "delhi": "IN", "toronto": "CA", "vancouver": "CA", "sydney": "AU", "melbourne": "AU", "tokyo": "JP", "tel aviv": "IL", "tallinn": "EE",
    "washington": "US", "palo alto": "US", "denver": "US", "atlanta": "US", "philadelphia": "US", "pittsburgh": "US", "san diego": "US", "san jose": "US",
    "portland": "US", "miami": "US", "dallas": "US", "houston": "US", "nashville": "US", "raleigh": "US", "durham": "US", "mclean": "US", "bay area": "US",
    "montreal": "CA", "ottawa": "CA", "seoul": "KR", "sao paulo": "BR", "são paulo": "BR", "mexico city": "MX", "dubai": "AE", "gurugram": "IN",
    "chennai": "IN", "kolkata": "IN", "noida": "IN", "kraków": "PL", "krakow": "PL", "brussels": "BE", "prague": "CZ", "budapest": "HU", "athens": "GR",
    "frankfurt": "DE", "cologne": "DE", "bremen": "DE", "utrecht": "NL", "rotterdam": "NL", "lyon": "FR", "milan": "IT", "rome": "IT", "cork": "IE",
    "bristol": "GB", "cambridge": "GB", "osaka": "JP", "bangkok": "TH", "hanoi": "VN", "jakarta": "ID", "manila": "PH", "taipei": "TW", "auckland": "NZ",
}  # fmt: skip
_US_STATE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b(?!\w)"
)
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
    country = _country(location) or _country(title.split("\n", 1)[0])  # Hacker News has no location field: its first line names the place
    return Place(mode, country)


def _country(where: str) -> str:
    low = where.lower()
    for name, code in {**CITIES, **COUNTRIES}.items():
        if re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", low):
            return code
    return "US" if _US_STATE.search(where) else ""
