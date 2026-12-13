import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
from urllib.parse import urljoin, urlparse
import time

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="The Home of Data | B2B Lead Intelligence",
    page_icon="🌐",
    layout="wide"
)

# ==========================================
# MULTI-CITY COMMERCIAL HUB SLICER
# ==========================================
LOCATION_HUBS = {
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX", "El Paso, TX"],
    "california": ["Los Angeles, CA", "San Francisco, CA", "San Diego, CA", "San Jose, CA", "Sacramento, CA", "Fresno, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "Fort Lauderdale, FL", "St. Petersburg, FL"],
    "new york": ["New York City, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY"],
    "usa": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Miami, FL", "Dallas, TX", "Atlanta, GA"],
    "united states": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Miami, FL", "Dallas, TX", "Atlanta, GA"],
    "uk": ["London, UK", "Manchester, UK", "Birmingham, UK", "Leeds, UK", "Glasgow, UK", "Bristol, UK"],
    "united kingdom": ["London, UK", "Manchester, UK", "Birmingham, UK", "Leeds, UK", "Glasgow, UK", "Bristol, UK"],
    "pakistan": ["Karachi, Pakistan", "Lahore, Pakistan", "Islamabad, Pakistan", "Rawalpindi, Pakistan", "Faisalabad, Pakistan", "Sialkot, Pakistan"],
    "uae": ["Dubai, UAE", "Abu Dhabi, UAE", "Sharjah, UAE", "Ajman, UAE", "Ras Al Khaimah, UAE"],
    "saudi arabia": ["Riyadh, Saudi Arabia", "Jeddah, Saudi Arabia", "Dammam, Saudi Arabia", "Khobar, Saudi Arabia", "Mecca, Saudi Arabia"],
    "qatar": ["Doha, Qatar", "Al Rayyan, Qatar", "Al Wakrah, Qatar"],
    "canada": ["Toronto, Canada", "Vancouver, Canada", "Montreal, Canada", "Calgary, Canada", "Ottawa, Canada", "Edmonton, Canada"],
    "australia": ["Sydney, Australia", "Melbourne, Australia", "Brisbane, Australia", "Perth, Australia", "Adelaide, Australia"],
    "india": ["Mumbai, India", "Bengaluru, India", "Delhi, India", "Hyderabad, India", "Pune, India", "Chennai, India"],
    "germany": ["Berlin, Germany", "Munich, Germany", "Hamburg, Germany", "Frankfurt, Germany", "Cologne, Germany"],
    "france": ["Paris, France", "Lyon, France", "Marseille, France", "Toulouse, France", "Nice, France"],
    "turkey": ["Istanbul, Turkey", "Ankara, Turkey", "Izmir, Turkey", "Bursa, Turkey", "Antalya, Turkey"],
    "singapore": ["Singapore Central", "Jurong, Singapore", "Tampines, Singapore", "Woodlands, Singapore"],
    "japan": ["Tokyo, Japan", "Osaka, Japan", "Yokohama, Japan", "Nagoya, Japan", "Fukuoka, Japan"],
    "south africa": ["Johannesburg, South Africa", "Cape Town, South Africa", "Durban, South Africa", "Pretoria, South Africa"],
    "brazil": ["Sao Paulo, Brazil", "Rio de Janeiro, Brazil", "Brasilia, Brazil", "Belo Horizonte, Brazil", "Curitiba, Brazil"],
    "mexico": ["Mexico City, Mexico", "Guadalajara, Mexico", "Monterrey, Mexico", "Puebla, Mexico", "Tijuana, Mexico"],
    "italy": ["Milan, Italy", "Rome, Italy", "Turin, Italy", "Naples, Italy", "Bologna, Italy"],
    "spain": ["Madrid, Spain", "Barcelona, Spain", "Valencia, Spain", "Seville, Spain", "Bilbao, Spain"],
    "netherlands": ["Amsterdam, Netherlands", "Rotterdam, Netherlands", "The Hague, Netherlands", "Utrecht, Netherlands"],
    "sweden": ["Stockholm, Sweden", "Gothenburg, Sweden", "Malmo, Sweden"],
    "switzerland": ["Zurich, Switzerland", "Geneva, Switzerland", "Basel, Switzerland"],
    "egypt": ["Cairo, Egypt", "Alexandria, Egypt", "Giza, Egypt"],
    "nigeria": ["Lagos, Nigeria", "Abuja, Nigeria", "Port Harcourt, Nigeria"],
    "kenya": ["Nairobi, Kenya", "Mombasa, Kenya", "Kisumu, Kenya"],
    "malaysia": ["Kuala Lumpur, Malaysia", "George Town, Malaysia", "Johor Bahru, Malaysia"],
    "indonesia": ["Jakarta, Indonesia", "Surabaya, Indonesia", "Bandung, Indonesia"],
    "philippines": ["Manila, Philippines", "Cebu City, Philippines", "Davao City, Philippines"]
}

BLOCKED_DOMAINS = {
    "yelp.com", "yellowpages.com", "zoominfo.com", "apollo.io", "lusha.com",
    "clutch.co", "linkedin.com", "facebook.com", "instagram.com", "twitter.com",
    "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "glassdoor.com", "indeed.com", "bbb.org", "mapquest.com", "foursquare.com",
    "tripadvisor.com", "crunchbase.com", "dnb.com", "opencorporates.com",
    "wikipedia.org", "reddit.com", "quora.com", "medium.com", "goodfirms.co",
    "upcity.com", "expertise.com", "thumbtack.com", "angi.com", "homeadvisor.com",
    "healthgrades.com", "zocdoc.com", "webmd.com", "care.com", "caring.com",
    "aplaceformom.com", "senioradvisor.com", "google.com", "bing.com", "yahoo.com"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==========================================
# QUERY PARSING & MULTI-CITY EXPANSION
# ==========================================
def parse_and_slice_query(raw_query: str):
    q_lower = raw_query.lower().strip()
    matched_region = None
    for region in sorted(LOCATION_HUBS.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(region)}\b", q_lower):
            matched_region = region
            break

    if matched_region:
        niche = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(matched_region)}\b", "", raw_query, flags=re.IGNORECASE).strip()
        niche = re.sub(r"\s+", " ", niche).strip(" ,-")
        hubs = LOCATION_HUBS[matched_region]
        return niche if niche else raw_query, hubs, matched_region.title()
    else:
        parts = re.split(r"\b(?:in|near|around)\b", raw_query, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[1].strip():
            return parts[0].strip(), [parts[1].strip()], parts[1].strip()
        return raw_query, [raw_query], "Custom Query"

# ==========================================
# DISCOVERY ENGINE 1: OPENSTREETMAP + OPEN-METEO
# ==========================================
def discover_osm_leads(niche: str, hubs: list):
    osm_leads = {}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2]

    for hub in hubs[:5]:
        try:
            geo_res = requests.get(
                "https://open-meteo.com",
                params={"name": hub.split(",")[0], "count": 1, "language": "en", "format": "json"},
                timeout=6
            ).json()
            if not geo_res.get("results"):
                continue
            lat = geo_res["results"][0]["latitude"]
            lon = geo_res["results"][0]["longitude"]

            overpass_query = f"""
            [out:json][timeout:12];
            (
              node(around:18000,{lat},{lon})["name"]["website"];
              way(around:18000,{lat},{lon})["name"]["website"];
            );
            out center 150;
            """
            ov_res = requests.post(
                "https://overpass-api.de",
                data={"data": overpass_query},
                timeout=14
            ).json()

            for el in ov_res.get("elements", []):
                tags = el.get("tags", {})
                name = tags.get("name", "").strip()
                website = tags.get("website") or tags.get("contact:website") or ""
                if not name or not website:
                    continue

                tag_blob = " ".join([str(v).lower() for v in tags.values()])
                if keywords and not any(k in tag_blob for k in keywords):
                    continue

                if not website.startswith("http"):
                    website = "https://" + website
                parsed_w = urlparse(website)
                domain = parsed_w.netloc.lower().replace("www.", "")
                if not domain or any(b in domain for b in BLOCKED_DOMAINS):
                    continue

                if domain not in osm_leads:
                    osm_leads[domain] = {
                        "Business Name": name,
                        "Website": f"{parsed_w.scheme}://{parsed_w.netloc}",
                        "Domain": domain,
                        "Hub": hub,
                        "OSM Phone": tags.get("phone") or tags.get("contact:phone") or "",
                        "OSM Email": tags.get("email") or tags.get("contact:email") or ""
                    }
        except Exception:
            continue

    return osm_leads

# ==========================================
# DISCOVERY ENGINE 2: DUCKDUCKGO WEB DISCOVERY
# ==========================================
def discover_ddg_leads(niche: str, hubs: list):
    ddg_leads = {}
    queries = []
    for hub in hubs:
        queries.append(f'"{niche}" "{hub}" contact OR about')
        queries.append(f'{niche} in {hub} official website')

    with DDGS() as ddgs:
        for q in queries[:10]:
            try:
                results = list(ddgs.text(q, max_results=15))
                for r in results:
                    href = r.get("href", "")
                    title = r.get("title", "")
                    if not href.startswith("http"):
                        continue
                    parsed = urlparse(href)
                    domain = parsed.netloc.lower().replace("www.", "")
                    if not domain or any(b in domain for b in BLOCKED_DOMAINS):
                        continue
                    if any(domain.endswith(ext) for ext in [".gov", ".edu", ".org"]):
                        continue

                    clean_name = re.split(r"\s[\|\-\–\—\:]\s", title)[0].strip()
