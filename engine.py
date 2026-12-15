import re
import random
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
import streamlit as st
from bs4 import BeautifulSoup

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

NAICS_EXPANSIONS = {
    "agriculture": ["crop farming", "livestock farm", "greenhouse nursery", "commercial fishing", "timber forestry"],
    "mining": ["oil and gas drilling", "stone quarrying", "mineral extraction", "mining company"],
    "utilities": ["electric power generation", "natural gas distribution", "water treatment utility"],
    "construction": ["commercial general contractor", "residential home builder", "plumbing HVAC contractor", "electrical contractor"],
    "manufacturing": ["food processing plant", "chemical manufacturing", "industrial machinery manufacturer", "electronics manufacturer"],
    "wholesale": ["B2B wholesale distributor", "industrial supply distributor", "medical equipment wholesaler", "auto parts distributor"],
    "retail": ["grocery store chain", "clothing boutique", "auto dealership", "pharmacy store"],
    "transportation": ["freight trucking company", "logistics supply chain", "courier delivery service", "cold storage warehouse"],
    "information": ["software SaaS company", "telecommunications provider", "digital media publisher", "data processing firm"],
    "finance": ["commercial bank", "credit union", "investment management firm", "insurance agency"],
    "real estate": ["real estate brokerage", "property management company", "commercial leasing", "equipment rental"],
    "professional": ["law firm", "CPA accounting firm", "digital marketing agency", "IT consulting engineering"],
    "management": ["corporate headquarters", "holding company", "enterprise management group"],
    "administrative": ["staffing recruiting agency", "commercial janitorial services", "landscaping company", "security guard agency"],
    "education": ["private school academy", "college university", "trade vocational school", "tutoring center"],
    "healthcare": ["medical clinic", "dental office", "home health care agency", "nursing facility hospital"],
    "arts": ["gym fitness center", "golf course club", "museum theater", "recreation center"],
    "hospitality": ["hotel resort", "restaurant group", "cafe bakery", "catering company"],
    "other services": ["auto repair shop", "hair beauty salon", "dry cleaners", "nonprofit civic organization"],
    "public administration": ["municipal government agency", "public works department", "county office"]
}

US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO",
    "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH",
    "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY"
}

USA_HUBS = {
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX", "El Paso, TX", "Plano, TX", "Arlington, TX", "Frisco, TX", "McKinney, TX"],
    "california": ["Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA", "Sacramento, CA", "Oakland, CA", "Irvine, CA", "Riverside, CA", "Anaheim, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "Fort Lauderdale, FL", "West Palm Beach, FL", "St. Petersburg, FL", "Boca Raton, FL", "Sarasota, FL"],
    "new york": ["New York City, NY", "Brooklyn, NY", "Queens, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY"],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Joliet, IL", "Rockford, IL"],
    "georgia": ["Atlanta, GA", "Savannah, GA", "Augusta, GA", "Columbus, GA", "Macon, GA"],
    "north carolina": ["Charlotte, NC", "Raleigh, NC", "Greensboro, NC", "Durham, NC", "Winston-Salem, NC"],
    "ohio": ["Columbus, OH", "Cleveland, OH", "Cincinnati, OH", "Toledo, OH", "Akron, OH"],
    "pennsylvania": ["Philadelphia, PA", "Pittsburgh, PA", "Allentown, PA", "Erie, PA"],
    "usa": [
        "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
        "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
        "Jacksonville, FL", "Columbus, OH", "Charlotte, NC", "Seattle, WA", "Denver, CO",
        "Boston, MA", "Atlanta, GA", "Miami, FL", "Minneapolis, MN", "Detroit, MI",
        "Nashville, TN", "Portland, OR", "Las Vegas, NV", "Orlando, FL", "Tampa, FL"
    ]
}

NON_BIZ = (
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "wikipedia.org", "reddit.com", "quora.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "yelp.com", "yellowpages.com", "clutch.co", "bbb.org", "tripadvisor.com",
    "crunchbase.com", "dnb.com", "manta.com", "whitepages.com", "alignable.com", "bizapedia.com",
    "care.com", "caring.com", "aplaceformom.com", "angi.com", "homeadvisor.com", "thumbtack.com",
    "indeed.com", "glassdoor.com", "bloomberg.com", "forbes.com", "mapquest.com"
)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0"
]

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }

def parse_smart_query(raw_q: str):
    q = raw_q.strip()
    ql = q.lower()

    expanded_niches = [q]
    for sector, sub_terms in NAICS_EXPANSIONS.items():
        if sector in ql:
            expanded_niches = sub_terms
            break

    for s_name, code in US_STATES.items():
        if re.search(rf"\b{re.escape(s_name)}\b", ql):
            niche = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(s_name)}\b", "", q, flags=re.I).strip(" ,-")
            clean_niche = niche or q
            hubs = USA_HUBS.get(s_name, [f"{s_name.title()}, USA"])
            return clean_niche, expanded_niches, hubs, s_name.title(), code, True

    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[1].strip():
        clean_niche = parts[0].strip()
        loc_str = parts[1].strip()
        return clean_niche, [clean_niche], [loc_str], loc_str, None, True

    shuffled_hubs = USA_HUBS["usa"].copy()
    random.shuffle(shuffled_hubs)
    return q, expanded_niches, shuffled_hubs[:15], "USA & Major Commercial Hubs", None, False

def find_place(query: str):
    parts = re.split(r"\b(?:in|near|around)\b", query, maxsplit=1, flags=re.I)
    if len(parts) != 2 or not parts[1].strip():
        return None
    try:
        res = requests.get(
            "https://openstreetmap.org",
            params={"q": parts[1].strip(), "format": "json", "limit": 1, "addressdetails": 1},
            headers={"User-Agent": "QuarryLeadPortal/2.0"},
            timeout=8
        ).json()
        if not res:
            return None
        hit = res[0]
        niche = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?)\b", "", parts[0], flags=re.I)
        hit["niche"] = " ".join(niche.lower().split())
        return hit
    except Exception:
        return None

OVERTURE_PATH = "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*"

@st.cache_data(ttl=1800, show_spinner=False)
def overture_rows(word: str, south: float, north: float, west: float, east: float, region: str):
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='600MB'; SET threads=4;")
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
    return con.execute(sql + " LIMIT 2000", args).fetchall()

def source_overture(place: dict):
    if not place or "boundingbox" not in place:
        return {}
    syn = {
        "dental": "dent", "dentists": "dent", "lawyers": "law", "roofing": "roof",
        "plumbers": "plumb", "realtors": "real estate", "home care": "home health"
    }
    word = syn.get(place["niche"], re.sub(r"s$", "", re.sub(r"ies$", "y", place["niche"])))
    if not word:
        return {}
    s, n, w, e = (float(v) for v in place["boundingbox"])
    addr = place.get("address", {})
    reg = addr.get("ISO3166-2-lvl4", "").split("-")[-1] if (addr.get("country_code") == "us" and place.get("addresstype") == "state") else ""
    try:
        rows = overture_rows(word, s, n, w, e, reg)
