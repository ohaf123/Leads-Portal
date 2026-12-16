import re
import json
import random
from urllib.parse import urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bs4 import BeautifulSoup
from geo_naics import NAICS_SECTORS, US_STATES_MAP, USA_STATE_HUBS, DEFAULT_TOP_HUBS

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

try:
    import duckdb
except ImportError:
    duckdb = None

NON_BIZ = (
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "wikipedia.org", "reddit.com", "quora.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "yelp.com", "yellowpages.com", "clutch.co", "bbb.org", "tripadvisor.com",
    "crunchbase.com", "dnb.com", "manta.com", "whitepages.com", "alignable.com", "bizapedia.com",
    "care.com", "caring.com", "aplaceformom.com", "angi.com", "homeadvisor.com", "thumbtack.com",
    "indeed.com", "glassdoor.com", "bloomberg.com", "forbes.com", "mapquest.com", "foursquare.com",
    "goodfirms.co", "upcity.com", "expertise.com", "healthgrades.com", "zocdoc.com", "chamberofcommerce.com"
)

LI_IN = "linkedin.com/in/"
LI_CO = "linkedin.com/company/"
FB_DOM = "facebook.com/"
IG_DOM = "instagram.com/"
TH_DOM = "threads.net/"

OSM_TAG_MAP = {
    "real estate": (("office", "estate_agent"), ("office", "property_management")),
    "cleaning": (("craft", "cleaning"), ("shop", "laundry"), ("office", "company")),
    "plumb": (("craft", "plumber"), ("shop", "trade")),
    "roof": (("craft", "roofer"),),
    "electric": (("craft", "electrician"),),
    "hvac": (("craft", "hvac"),),
    "construct": (("office", "construction_company"), ("craft", "builder")),
    "remodel": (("office", "construction_company"), ("craft", "builder")),
    "landscap": (("craft", "gardener"), ("shop", "garden_centre")),
    "pest": (("craft", "pest_control"),),
    "paint": (("craft", "painter"),),
    "marketing": (("office", "advertising_agency"), ("office", "company")),
    "agency": (("office", "advertising_agency"), ("office", "employment_agency"), ("office", "company")),
    "consult": (("office", "consulting"), ("office", "company")),
    "coach": (("leisure", "fitness_centre"), ("office", "company")),
    "software": (("office", "it"), ("office", "company")),
    "law": (("office", "lawyer"),),
    "account": (("office", "accountant"),),
    "insurance": (("office", "insurance"),),
    "dental": (("amenity", "dentist"), ("healthcare", "dentist")),
    "clinic": (("amenity", "clinic"), ("healthcare", "clinic")),
    "mental": (("healthcare", "psychotherapist"), ("healthcare", "counselling"), ("amenity", "clinic")),
    "home care": (("social_facility", "assisted_living"), ("healthcare", "homecare"), ("office", "company")),
    "home health": (("healthcare", "homecare"), ("amenity", "clinic")),
    "fitness": (("leisure", "fitness_centre"), ("leisure", "sports_centre")),
    "restaurant": (("amenity", "restaurant"),),
    "cafe": (("amenity", "cafe"),),
    "salon": (("shop", "hairdresser"), ("shop", "beauty")),
    "auto": (("shop", "car"), ("shop", "car_repair")),
    "hotel": (("tourism", "hotel"),)
}

USER_AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

ROLE_PATTERN = r"(Owner|Co-Founder|Founder|Chief Executive Officer|CEO|President|Managing Director|Executive Director|Administrator|Practice Manager|Principal|General Manager)"
PERSON_BEFORE_ROLE = re.compile(rf"\b([A-Z][a-z]{{1,15}}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{{1,18}})\s*(?:,|\-|\–|\||is\s+the|is)?\s*\b{ROLE_PATTERN}\b")
ROLE_BEFORE_PERSON = re.compile(rf"\b{ROLE_PATTERN}\s*(?::|\-|\–|\||,)?\s*\b([A-Z][a-z]{{1,15}}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{{1,18}})\b")
BAD_NAME_WORDS = {"our ", "the ", "meet ", "about ", "contact ", "home ", "read ", "view ", "click ", "learn "}
_OVERTURE_CACHE = ""


def normalize_domain(url: str) -> str:
    if not url:
        return ""
    if not url.startswith("http"):
        url = "https://" + url
    return urlparse(url).netloc.lower().replace("www.", "").strip()


def clean_social_url(url: str, platform: str) -> str:
    if not url:
        return ""
    u = url.strip().split("?")[0].split("#")[0].rstrip("/")
    lu = u.lower()
    if any(j in lu for j in ("/sharer", "/share", "/intent/", "/plugins/", "/groups/", "/events/", "/posts/", "/p/", "/reel/", "/watch")):
        return ""
    if platform == "LI" and (LI_CO in lu or LI_IN in lu) and not lu.endswith(("linkedin.com", "/company", "/in")):
        return u
    if platform == "FB" and ("facebook.com/" in lu or "fb.com/" in lu) and not lu.endswith(("facebook.com", "fb.com")):
        return u
    if platform == "IG" and IG_DOM in lu and not lu.endswith(("instagram.com", "/explore", "/accounts")):
        return u
    if platform == "TH" and TH_DOM in lu and not lu.endswith("threads.net"):
        return u
    return ""


def get_latest_overture_path() -> str:
    global _OVERTURE_CACHE
    if _OVERTURE_CACHE:
        return _OVERTURE_CACHE
    try:
        cat = requests.get("https://stac.overturemaps.org/catalog.json", timeout=4).json()
        latest = cat.get("latest") or ""
        if not latest:
            for link in cat.get("links", []):
                m = re.search(r"(202\d-\d{2}-\d{2}\.\d+)", str(link.get("href", "")))
                if m:
                    latest = m.group(1)
        if latest:
            _OVERTURE_CACHE = f"s3://overturemaps-us-west-2/release/{latest}/theme=places/type=place/*"
            return _OVERTURE_CACHE
    except Exception:
        pass
    _OVERTURE_CACHE = "s3://overturemaps-us-west-2/release/2026-02-18.0/theme=places/type=place/*"
    return _OVERTURE_CACHE


def parse_query(raw_q: str, sector_choice: str, state_choice: str, city_override: str):
    q = raw_q.strip()
    terms = [q] if q else []
    if sector_choice in NAICS_SECTORS:
        sub_terms = NAICS_SECTORS[sector_choice]
        terms = [f"{q} {t}".strip() for t in sub_terms] if q else list(sub_terms)

    matched_state = None
    if state_choice and state_choice != "All U.S. States (Nationwide)":
        st_lower = state_choice.split("(")[0].strip().lower()
        if st_lower in USA_STATE_HUBS:
            matched_state = st_lower

    if city_override.strip():
        c = city_override.strip()
        st_code = US_STATES_MAP.get(matched_state, "US") if matched_state else "US"
        full_city = f"{c}, {st_code}" if st_code != "US" and st_code.lower() not in c.lower() else c
        niche = q or (terms[0] if terms else "business")
        hubs = [full_city, f"North {full_city}", f"South {full_city}", f"East {full_city}", f"West {full_city}", f"Downtown {full_city}"]
        return niche, terms, hubs, full_city, st_code, True

    if matched_state:
        hubs = USA_STATE_HUBS.get(matched_state, DEFAULT_TOP_HUBS)
        st_code = US_STATES_MAP.get(matched_state, "US")
        niche = q or (terms[0] if terms else "business")
        return niche, terms, hubs, matched_state.title(), st_code, True

    hubs = list(DEFAULT_TOP_HUBS)
    random.shuffle(hubs)
    niche = q or (terms[0] if terms else "business")
    return niche, terms, hubs[:24], "USA Nationwide", "US", False


def find_place(location_name: str):
    if not location_name or "Nationwide" in location_name:
        return None
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": location_name, "format": "json", "limit": 1, "addressdetails": 1},
            headers={"User-Agent": "QuarryPortal/1.0"},
            timeout=5
        ).json()
        if r:
            bb = r[0].get("boundingbox", [])
            return {
                "lat": float(r[0]["lat"]),
                "lon": float(r[0]["lon"]),
                "bbox": [float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])] if len(bb) == 4 else None,
                "address": r[0].get("address", {})
            }
    except Exception:
        pass
    return None


def search_overture(place: dict, terms: list) -> dict:
    results = {}
    if duckdb is None or not place or not place.get("bbox"):
        return results
    s, n, w, e = place["bbox"]
    s, n, w, e = s - 0.35, n + 0.35, w - 0.35, e + 0.35
    stems = list({w_tok.lower()[:5] for t in terms[:12] for w_tok in re.findall(r"[a-zA-Z]{4,}", t)})
    if not stems:
        return results
    like_clauses = " OR ".join(
        f"LOWER(names.primary) LIKE '%{st}%' OR LOWER(CAST(categories.primary AS VARCHAR)) LIKE '%{st}%'"
        for st in stems[:10]
    )
    path = get_latest_overture_path()
    sql = f"""
        INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';
        SELECT names.primary, websites[1], phones[1], emails[1], socials, addresses[1].locality, addresses[1].region
        FROM read_parquet('{path}', hive_partitioning=1)
        WHERE bbox.xmin >= {w} AND bbox.xmax <= {e} AND bbox.ymin >= {s} AND bbox.ymax <= {n}
          AND ({like_clauses})
        LIMIT 3000
    """
    try:
        con = duckdb.connect()
        rows = con.execute(sql).fetchall()
        for name, web, ph, em, socials, city, reg in rows:
            if not name:
                continue
            dom = normalize_domain(web or "")
            key = dom or re.sub(r"\W+", "", name.lower())
            soc_list = socials if isinstance(socials, list) else []
            results[key] = {
                "Business Name": str(name).strip(),
