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

OVERTURE_PATH = "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*"
LI_IN = "linkedin.com" + "/in/"
LI_CO = "linkedin.com" + "/company/"
FB_DOM = "facebook.com" + "/"
IG_DOM = "instagram.com" + "/"
TH_DOM = "threads.net" + "/"
NOMINATIM_URL = "https://" + "nominatim.openstreetmap.org" + "/search"
METEO_URL = "https://" + "https://open-meteo.com" + "/v1/search"
OVERPASS_URLS = (
    "https://" + "overpass-api.de" + "/api/interpreter",
    "https://" + "overpass.kumi.systems" + "/api/interpreter"
)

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
        terms = list(f"{q} {t}".strip() for t in sub_terms[:4]) if q else list(sub_terms)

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
        return niche, terms or list((niche,)), hubs[:20], "USA Nationwide", "US", False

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
    return niche, terms or list((niche,)), hubs[:18], "USA Nationwide", "US", False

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
            headers={"User-Agent": "QuarryLeadEngine/2.0"},
            timeout=8
        ).json()
        if not hits:
            return None
        hit = next(iter(hits))
        raw_niche = parts.pop(0) if len(parts) == 2 else re.sub(re.escape(region_lbl), "", query, flags=re.I)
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
        region = address.get("ISO3166-2-lvl4", "").split("-").pop()

    try:
        import duckdb
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
        con.execute("SET memory_limit='600MB'; SET threads=4;")
        sql = (
            "SELECT id, names.primary, addresses.freeform, addresses.locality, "
            "addresses.region, websites, phones, emails, socials "
            f"FROM read_parquet('{OVERTURE_PATH}') "
            "WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ? "
            "AND (taxonomy.primary ILIKE ? OR basic_category ILIKE ? OR names.primary ILIKE ?)"
        )
        like = "%" + word.replace(" ", "_") + "%"
        args = list((west, east, south, north, like, like, "%" + word + "%"))
        if region:
            sql = sql + " AND addresses.region = ?"
            args.append(region)
        rows = con.execute(sql + " LIMIT 2000", args).fetchall()
    except Exception:
        return {}

    leads = {}
    intl = address.get("country_code") != "us"
    for pid, name, street, city, reg, site, phone, email, socials in rows:
        if not name:
            continue
        site = (site or "").strip()
        if site and not site.startswith("http"):
            site = "https://" + site
        dom = normalize_domain(site)
        if dom and any(b in dom for b in NON_BIZ):
            continue
        s_list = list(socials) if socials is not None else list()
        fb = next((clean_social_url(u, "FB") for u in s_list if "facebook" in u.lower() or "fb.com" in u.lower()), "")
        ig = next((clean_social_url(u, "IG") for u in s_list if "instagram" in u.lower()), "")
        li = next((clean_social_url(u, "LI") for u in s_list if "linkedin" in u.lower()), "")
        key = dom or f"ov_{pid}"
        leads[key] = dict([
            ("Business Name", name.strip()), ("Location", ", ".join(x for x in (street, city, reg) if x)),
            ("Website", site), ("Seed Phone", phone or ""), ("Seed Email", email or ""),
            ("Seed FB", fb), ("Seed IG", ig), ("Seed LI", li), ("Leaders", list()), ("Intl", intl)
        ])
    return leads

def search_live_web(niche: str, terms: list, hubs: list, has_loc: bool, region_lbl: str):
    leads = {}
    if DDGS is None:
        return leads

    queries = list()
    loc_tag = region_lbl if has_loc else "USA"
    for t in terms[:4]:
        queries.extend((
            f'"{t}" {loc_tag} contact email',
            f'"{t}" {loc_tag} site:{LI_CO.rstrip("/")}',
            f'"{t}" {loc_tag} site:{FB_DOM.rstrip("/")}',
            f'"{t}" {loc_tag} site:{IG_DOM.rstrip("/")}',
            f'"{t}" {loc_tag} Owner OR Founder OR CEO OR Director site:{LI_IN.rstrip("/")}'
        ))
    for h in hubs[:16]:
        queries.extend((
            f'{niche} in {h}',
            f'{niche} {h} site:{IG_DOM.rstrip("/")} OR site:{FB_DOM.rstrip("/")} OR site:{LI_CO.rstrip("/")}'
        ))

    unique_qs = list(dict.fromkeys(queries))
    random.shuffle(unique_qs)

    def worker(qs):
        out = {}
        try:
            with DDGS() as ddgs:
                for it in ddgs.text(qs, max_results=35):
                    href = it.get("href", "").strip()
