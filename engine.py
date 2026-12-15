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

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
]

ROLE_PATTERN = (
    r"(Owner|Co-Founder|Founder|Chief Executive Officer|CEO|President|Managing Director|"
    r"Executive Director|Associate Director|Administrator|Practice Manager|Principal|General Manager)"
)
PERSON_BEFORE_ROLE = re.compile(
    rf"\b([A-Z][a-z]{{1,15}}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{{1,18}})\s*(?:,|\-|\–|\||is\s+the|is)?\s*\b{ROLE_PATTERN}\b"
)
ROLE_BEFORE_PERSON = re.compile(
    rf"\b{ROLE_PATTERN}\s*(?::|\-|\–|\||,)?\s*\b([A-Z][a-z]{{1,15}}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{{1,18}})\b"
)
BAD_NAME_WORDS = {"our ", "the ", "meet ", "about ", "contact ", "home ", "read ", "view ", "click ", "learn "}

OVERTURE_PATH = "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*"

OSM_CATEGORIES = {
    "real estate": [("office", "estate_agent")], "realtor": [("office", "estate_agent")],
    "restaurant": [("amenity", "restaurant")], "cafe": [("amenity", "cafe")], "bakery": [("shop", "bakery")],
    "dental": [("amenity", "dentist")], "dentist": [("amenity", "dentist")], "clinic": [("amenity", "clinic")],
    "pharmacy": [("amenity", "pharmacy")], "hospital": [("amenity", "hospital")],
    "lawyer": [("office", "lawyer")], "law": [("office", "lawyer")], "account": [("office", "accountant")],
    "insurance": [("office", "insurance")], "software": [("office", "it")], "it": [("office", "it")],
    "marketing": [("office", "advertising_agency"), ("office", "company")],
    "agency": [("office", "advertising_agency"), ("office", "employment_agency"), ("office", "company")],
    "roofing": [("craft", "roofer")], "plumb": [("craft", "plumber")], "electric": [("craft", "electrician")],
    "construction": [("office", "construction_company"), ("craft", "builder")],
    "salon": [("shop", "hairdresser"), ("shop", "beauty")], "gym": [("leisure", "fitness_centre")],
    "hotel": [("tourism", "hotel")], "school": [("amenity", "school")], "car dealer": [("shop", "car")],
    "car repair": [("shop", "car_repair")], "bank": [("amenity", "bank")], "travel": [("shop", "travel_agency")]
}


def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }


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
    junk = (
        "/sharer", "/share", "/intent/", "/plugins/", "/tr?", "dialog/share",
        "addtoany", "sharethis", "/groups/", "/events/", "/posts/", "/p/", "/reel/", "/watch"
    )
    if any(j in lu for j in junk):
        return ""
    if platform == "LI":
        if ("https://linkedin.com" in lu or "https://linkedin.com" in lu) and not lu.endswith(("linkedin.com", "/company", "/in")):
            return u
    elif platform == "FB":
        if ("https://facebook.com" in lu or "https://fb.com" in lu) and not lu.endswith(("facebook.com", "fb.com")):
            return u
    elif platform == "IG":
        if "https://instagram.com" in lu and not lu.endswith(("instagram.com", "/explore", "/accounts")):
            return u
    elif platform == "TH":
        if "threads.net/" in lu and not lu.endswith("threads.net"):
            return u
    return ""


def parse_query(
    raw_q: str,
    sector_choice: str = "All / Single Keyword Search",
    state_choice: str = "All U.S. States (Nationwide)"
):
    q = raw_q.strip()
    ql = q.lower()
    terms = [q] if q else []

    if sector_choice in NAICS_SECTORS:
        sub_terms = NAICS_SECTORS[sector_choice]
        terms = [f"{q} {t}".strip() for t in sub_terms[:4]] if q else list(sub_terms)

    matched_state = None
    if state_choice and state_choice != "All U.S. States (Nationwide)":
        st_lower = state_choice.split("(")[0].strip().lower()
        if st_lower in USA_STATE_HUBS:
            matched_state = st_lower

    if not matched_state:
        for st_name in US_STATES_MAP:
            if re.search(rf"\b{re.escape(st_name)}\b", ql):
                matched_state = st_name
                q = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(st_name)}\b", "", q, flags=re.I).strip(" ,-")
                break

    if not matched_state and re.search(r"\b(usa|united states)\b", ql):
        q = re.sub(r"\b(in|near|around|across)?\s*(usa|united states)\b", "", q, flags=re.I).strip(" ,-")
        hubs = list(DEFAULT_TOP_HUBS)
        random.shuffle(hubs)
        niche = q or (terms[0] if terms else "business")
        return niche, terms or [niche], hubs[:20], "USA Nationwide", "US", False

    if matched_state:
        hubs = USA_STATE_HUBS.get(matched_state, DEFAULT_TOP_HUBS)
        region_lbl = matched_state.title()
        st_code = US_STATES_MAP.get(matched_state, "US")
        niche = q or (terms[0] if terms else "business")
        return niche, terms or [niche], hubs, region_lbl, st_code, True

    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[1].strip():
        niche = parts[0].strip() or (terms[0] if terms else "business")
        city_str = parts[1].strip()
        return niche, terms or [niche], [city_str], city_str, "US", True

    hubs = list(DEFAULT_TOP_HUBS)
    random.shuffle(hubs)
    niche = q or (terms[0] if terms else "business")
    return niche, terms or [niche], hubs[:18], "USA Nationwide", "US", False


def find_place(query: str, region_lbl: str = ""):
    parts = re.split(r"\b(?:in|near|around)\b", query, maxsplit=1, flags=re.IGNORECASE)
    loc_q = parts[1].strip() if (len(parts) == 2 and parts[1].strip()) else (
        f"{region_lbl}, USA" if region_lbl and region_lbl != "USA Nationwide" else ""
    )
    if not loc_q:
        return None
    try:
        hits = requests.get(
            "https://openstreetmap.org",
            params={"q": loc_q, "format": "json", "limit": 1, "addressdetails": 1},
            headers={"User-Agent": "QuarryLeadEngine/2.0"},
            timeout=8
        ).json()
        if not hits:
            return None
        hit = hits[0]
        raw_niche = parts[0] if len(parts) == 2 else re.sub(re.escape(region_lbl), "", query, flags=re.I)
        niche = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?)\b", "", raw_niche, flags=re.IGNORECASE)
        hit["niche"] = " ".join(niche.lower().split()) or raw_niche.strip().lower()
        return hit
    except Exception:
        return None


def search_overture(place: dict):
    if not place or "boundingbox" not in place:
        return {}
    synonyms = {
        "dental": "dent", "dentists": "dent", "lawyers": "law", "roofing": "roof", "roofers": "roof",
        "plumbers": "plumb", "plumbing": "plumb", "realtors": "real estate", "salons": "salon",
        "marketing": "advertising", "digital marketing": "advertising", "agency": "agency"
    }
    word = place.get("niche", "")
    word = synonyms.get(word, re.sub(r"s$", "", re.sub(r"ies$", "y", word)))
    if not word:
        return {}

    south, north, west, east = (float(v) for v in place["boundingbox"])
    address = place.get("address", {})
    region = ""
    if address.get("country_code") == "us" and place.get("addresstype") == "state":
        region = address.get("ISO3166-2-lvl4", "").split("-")[-1]

    try:
        import duckdb
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
        con.execute("SET memory_limit='600MB'; SET threads=4;")
        sql = f"""
            SELECT id, names.primary, addresses[1].freeform, addresses[1].locality,
                   addresses[1].region, websites[1], phones[1], emails[1], socials
            FROM read_parquet('{OVERTURE_PATH}')
            WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
              AND (taxonomy.primary ILIKE ? OR basic_category ILIKE ? OR names.primary ILIKE ?)
        """
        like = "%" + word.replace(" ", "_") + "%"
        args = [west, east, south, north, like, like, "%" + word + "%"]
        if region:
            sql += " AND addresses[1].region = ?"
            args.append(region)
        rows = con.execute(sql + " LIMIT 2000", args).fetchall()
    except Exception:
        return {}

    leads = {}
