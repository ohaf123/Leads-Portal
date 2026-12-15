import re
import random
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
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

LI_IN = "linkedin.com" + "/in/"
LI_CO = "linkedin.com" + "/company/"
FB_DOM = "facebook.com" + "/"
IG_DOM = "instagram.com" + "/"
TH_DOM = "threads.net" + "/"
NOMINATIM_URL = "https://" + "nominatim.openstreetmap.org" + "/search"
METEO_URL = "https://" + "geocoding-api." + "open-meteo.com" + "/v1/search"
NPI_API_URL = "https://" + "npiregistry.cms.hhs.gov" + "/api/"
OVERPASS_URLS = (
    "https://" + "overpass-api.de" + "/api/interpreter",
    "https://" + "overpass.kumi.systems" + "/api/interpreter"
)

HEALTH_KEYWORDS = (
    "home care", "home health", "hospice", "nursing", "assisted living", "senior care",
    "mental health", "behavioral health", "therapy", "therapist", "counseling", "psychiatr",
    "dental", "dentist", "orthodont", "clinic", "medical", "physician", "doctor", "hospital",
    "chiropract", "physical therapy", "rehab", "pharmacy", "pediatric", "dermatolog", "optometr",
    "urgent care", "health", "wellness", "cardio", "oncolog", "surgical", "podiatr"
)

OSM_TAG_MAP = {
    "real estate": (("office", "estate_agent"), ("office", "property_management")),
    "realtor": (("office", "estate_agent"),),
    "cleaning": (("craft", "cleaning"), ("shop", "laundry"), ("office", "company")),
    "plumb": (("craft", "plumber"), ("shop", "trade")),
    "roof": (("craft", "roofer"),),
    "electric": (("craft", "electrician"),),
    "hvac": (("craft", "hvac"),),
    "construct": (("office", "construction_company"), ("craft", "builder")),
    "marketing": (("office", "advertising_agency"), ("office", "company")),
    "agency": (("office", "advertising_agency"), ("office", "employment_agency"), ("office", "company")),
    "software": (("office", "it"), ("office", "company")),
    "it ": (("office", "it"),),
    "law": (("office", "lawyer"),),
    "attorney": (("office", "lawyer"),),
    "account": (("office", "accountant"),),
    "insurance": (("office", "insurance"),),
    "dental": (("amenity", "dentist"), ("healthcare", "dentist")),
    "dentist": (("amenity", "dentist"), ("healthcare", "dentist")),
    "clinic": (("amenity", "clinic"), ("healthcare", "clinic")),
    "mental": (("healthcare", "psychotherapist"), ("healthcare", "counselling"), ("amenity", "clinic")),
    "home care": (("social_facility", "assisted_living"), ("healthcare", "homecare"), ("office", "company")),
    "fitness": (("leisure", "fitness_centre"), ("leisure", "sports_centre")),
    "coach": (("leisure", "fitness_centre"), ("office", "company")),
    "gym": (("leisure", "fitness_centre"),),
    "restaurant": (("amenity", "restaurant"),),
    "cafe": (("amenity", "cafe"),),
    "salon": (("shop", "hairdresser"), ("shop", "beauty")),
    "auto": (("shop", "car"), ("shop", "car_repair")),
    "hotel": (("tourism", "hotel"),)
}

_OVERTURE_CACHE = ""

def get_latest_overture_path() -> str:
    global _OVERTURE_CACHE
    if _OVERTURE_CACHE:
        return _OVERTURE_CACHE
    try:
        cat = requests.get("https://" + "stac.overturemaps.org" + "/catalog.json", timeout=5).json()
        latest = cat.get("latest") or ""
        if not latest:
            for link in cat.get("links", list()):
                href = str(link.get("href", ""))
                m = re.search(r"(202\d-\d{2}-\d{2}\.\d+)", href)
                if m:
                    latest = m.group(1)
        if latest:
            _OVERTURE_CACHE = f"s3://overturemaps-us-west-2/release/{latest}/theme=places/type=place/*"
            return _OVERTURE_CACHE
    except Exception:
        pass
    _OVERTURE_CACHE = "s3://overturemaps-us-west-2/release/2026-02-18.0/theme=places/type=place/*"
    return _OVERTURE_CACHE

def normalize_domain(url: str) -> str:
    if not url:
        return ""
    if not url.startswith("http"):
        url = "https://" + url
    return urlparse(url).netloc.lower().replace("www.", "").strip()

def clean_social_url(url: str, platform: str) -> str:
    if not url:
        return ""
    u = url.strip().split("?").pop(0).split("#").pop(0).rstrip("/")
    lu = u.lower()
    junk = (
        "/sharer", "/share", "/intent/", "/plugins/", "/tr?", "dialog/share",
        "addtoany", "sharethis", "/groups/", "/events/", "/posts/", "/p/", "/reel/", "/watch"
    )
    if any(j in lu for j in junk):
        return ""
    if platform == "LI":
        if (LI_CO in lu or LI_IN in lu) and not lu.endswith(("linkedin.com", "/company", "/in")):
            return u
    elif platform == "FB":
        if (FB_DOM in lu or "https://fb.com" in lu) and not lu.endswith(("facebook.com", "fb.com")):
            return u
    elif platform == "IG":
        if IG_DOM in lu and not lu.endswith(("instagram.com", "/explore", "/accounts")):
            return u
    elif platform == "TH":
        if TH_DOM in lu and not lu.endswith("threads.net"):
            return u
    return ""

def clean_niche_text(text: str) -> str:
    t = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?|practices?|providers?)\b", "", text, flags=re.I)
    return " ".join(t.split()).strip(" ,-") or text.strip()

def parse_query(
    raw_q: str,
    sector_choice: str = "All / Single Keyword Search",
    state_choice: str = "All U.S. States (Nationwide)"
):
    q = raw_q.strip()
    ql = q.lower()
    terms = list((q,)) if q else list()

    if sector_choice in NAICS_SECTORS:
        sub_terms = NAICS_SECTORS.get(sector_choice, ())
        terms = list(f"{q} {t}".strip() for t in sub_terms[:5]) if q else list(sub_terms)

    matched_state = None
    if state_choice and state_choice != "All U.S. States (Nationwide)":
        st_lower = state_choice.split("(").pop(0).strip().lower()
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
        niche = q or next(iter(terms), "business")
        return niche, terms or list((niche,)), hubs[:24], "USA Nationwide", "US", False

    if matched_state:
        hubs = USA_STATE_HUBS.get(matched_state, DEFAULT_TOP_HUBS)
        region_lbl = matched_state.title()
        st_code = US_STATES_MAP.get(matched_state, "US")
        niche = q or next(iter(terms), "business")
        return niche, terms or list((niche,)), hubs, region_lbl, st_code, True

    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[-1].strip():
        niche = parts.pop(0).strip() or next(iter(terms), "business")
        city_str = parts.pop(0).strip()
        return niche, terms or list((niche,)), list((city_str,)), city_str, "US", True

    hubs = list(DEFAULT_TOP_HUBS)
    random.shuffle(hubs)
    niche = q or next(iter(terms), "business")
    return niche, terms or list((niche,)), hubs[:20], "USA Nationwide", "US", False

def find_place(query: str, region_lbl: str = ""):
    parts = re.split(r"\b(?:in|near|around)\b", query, maxsplit=1, flags=re.IGNORECASE)
    loc_q = parts[-1].strip() if len(parts) == 2 else (
        f"{region_lbl}, USA" if region_lbl and region_lbl != "USA Nationwide" else ""
    )
    if not loc_q:
        return None
    try:
        hits = requests.get(
            NOMINATIM_URL,
            params={"q": loc_q, "format": "json", "limit": 1, "addressdetails": 1},
            headers={"User-Agent": "QuarryLeadEngine/3.0"},
            timeout=8
        ).json()
        if not hits:
            return None
        hit = next(iter(hits))
        raw_niche = parts.pop(0) if len(parts) == 2 else re.sub(re.escape(region_lbl), "", query, flags=re.I)
        hit["niche"] = clean_niche_text(raw_niche).lower()
        return hit
    except Exception:
        return None

def search_overture(place: dict):
    if not place or "boundingbox" not in place:
        return {}
    word = place.get("niche", "").strip()
    if not word:
        return {}

    tokens = list(w for w in re.findall(r"[a-z]{3,}", word) if w not in ("the", "and", "for"))
    if not tokens:
        return {}
    pattern_main = "%" + "%".join(tokens[:2]) + "%"
    pattern_first = "%" + tokens.pop(0)[:5] + "%"

    south, north, west, east = (float(v) for v in place["boundingbox"])
    if abs(north - south) < 0.25:
        south -= 0.18
        north += 0.18
        west -= 0.18
        east += 0.18

    address = place.get("address", {})
    region = ""
    if address.get("country_code") == "us" and place.get("addresstype") == "state":
        region = address.get("ISO3166-2-lvl4", "").split("-").pop()

def search_npi_registry(niche: str, hubs: list, st_code: str):
    health_kws = (
        "home care", "home health", "hospice", "nursing", "assisted living", "senior care",
        "mental health", "behavioral health", "therapy", "therapist", "counseling", "psychiatr",
        "dental", "dentist", "orthodont", "clinic", "medical", "physician", "doctor", "hospital",
        "chiropract", "physical therapy", "rehab", "pharmacy", "pediatric", "dermatolog", "optometr",
        "urgent care", "health", "wellness", "cardio", "oncolog", "surgical", "podiatr"
    )
    nl = niche.lower()
    if not any(k in nl for k in health_kws):
        return {}

    leads = {}
    tax_term = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?|practices?|providers?)\b", "", niche, flags=re.I)
    tax_term = " ".join(tax_term.split()).strip(" ,-") or niche.strip()
    cities = list(dict.fromkeys(h.split(",").pop(0).strip() for h in hubs[:14]))
    npi_url = "https://" + "npiregistry.cms." + "hhs.gov" + "/api/"

    def query_npi(city_name):
        out = {}
        params = {
            "version": "2.1",
            "enumeration_type": "NPI-2",
            "taxonomy_description": tax_term,
            "limit": 200
        }
        if st_code and len(st_code) == 2 and st_code != "US":
            params["state"] = st_code
        if city_name:
            params["city"] = city_name
        try:
            res = requests.get(npi_url, params=params, timeout=8).json()
            for r in res.get("results", list()):
                basic = r.get("basic", {})
                b_name = (basic.get("organization_name") or "").strip().title()
                if not b_name:
                    continue
                addrs = r.get("addresses", list())
                loc_addr = next((a for a in addrs if a.get("address_purpose") == "LOCATION"), next(iter(addrs), {}))
                street = (loc_addr.get("address_1") or "").title()
                city = (loc_addr.get("city") or city_name).title()
                state = loc_addr.get("state") or st_code
                full_loc = ", ".join(x for x in (street, city, state) if x)

                ao_first = (basic.get("authorized_official_first_name") or "").strip().title()
                ao_last = (basic.get("authorized_official_last_name") or "").strip().title()
                ao_title = (basic.get("authorized_official_title_or_position") or "Authorized Official").strip().title()
                ao_phone = (basic.get("authorized_official_telephone_number") or loc_addr.get("telephone_number") or "").strip()

                leaders = list()
                if ao_first or ao_last:
                    leaders.append((f"{ao_first} {ao_last}".strip(), ao_title, ""))

                npi_num = str(r.get("number", ""))
                out[f"npi_{npi_num}"] = dict([
                    ("Business Name", b_name), ("Location", full_loc), ("Website", ""),
                    ("Seed Phone", ao_phone), ("Seed Email", ""),
                    ("Seed FB", ""), ("Seed IG", ""), ("Seed LI", ""),
                    ("Leaders", leaders)
                ])
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed(list(ex.submit(query_npi, c) for c in cities)):
            leads.update(fut.result())
    return leads


