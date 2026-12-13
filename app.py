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
# HIGH-DENSITY COMMERCIAL HUB SLICER (20-25 HUBS PER STATE/COUNTRY)
# ==========================================
LOCATION_HUBS = {
    "texas": [
        "Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX",
        "El Paso, TX", "Arlington, TX", "Corpus Christi, TX", "Plano, TX", "Lubbock, TX",
        "Laredo, TX", "Irving, TX", "Garland, TX", "Frisco, TX", "McKinney, TX",
        "Amarillo, TX", "Grand Prairie, TX", "Brownsville, TX", "Killeen, TX", "Pasadena, TX",
        "Mesquite, TX", "McAllen, TX", "Denton, TX", "Waco, TX", "Midland, TX"
    ],
    "california": [
        "Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA",
        "Sacramento, CA", "Long Beach, CA", "Oakland, CA", "Bakersfield, CA", "Anaheim, CA",
        "Santa Ana, CA", "Riverside, CA", "Stockton, CA", "Irvine, CA", "Chula Vista, CA",
        "Fremont, CA", "San Bernardino, CA", "Modesto, CA", "Fontana, CA", "Moreno Valley, CA",
        "Glendale, CA", "Huntington Beach, CA", "Santa Clarita, CA", "Garden Grove, CA", "Oceanside, CA"
    ],
    "florida": [
        "Jacksonville, FL", "Miami, FL", "Tampa, FL", "Orlando, FL", "St. Petersburg, FL",
        "Hialeah, FL", "Port St. Lucie, FL", "Cape Coral, FL", "Tallahassee, FL", "Fort Lauderdale, FL",
        "Pembroke Pines, FL", "Hollywood, FL", "Gainesville, FL", "Miramar, FL", "Coral Springs, FL",
        "Palm Bay, FL", "West Palm Beach, FL", "Clearwater, FL", "Lakeland, FL", "Pompano Beach, FL",
        "Miami Gardens, FL", "Davie, FL", "Boca Raton, FL", "Sunrise, FL", "Deltona, FL"
    ],
    "new york": [
        "New York City, NY", "Brooklyn, NY", "Queens, NY", "Bronx, NY", "Staten Island, NY",
        "Buffalo, NY", "Rochester, NY", "Yonkers, NY", "Syracuse, NY", "Albany, NY",
        "New Rochelle, NY", "Mount Vernon, NY", "Schenectady, NY", "Utica, NY", "White Plains, NY",
        "Hempstead, NY", "Troy, NY", "Niagara Falls, NY", "Binghamton, NY", "Long Beach, NY"
    ],
    "usa": [
        "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
        "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
        "Jacksonville, FL", "Fort Worth, TX", "Columbus, OH", "Charlotte, NC", "Indianapolis, IN",
        "San Francisco, CA", "Seattle, WA", "Denver, CO", "Nashville, TN", "Oklahoma City, OK",
        "Boston, MA", "Las Vegas, NV", "Portland, OR", "Atlanta, GA", "Miami, FL"
    ],
    "united states": [
        "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
        "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
        "Jacksonville, FL", "Fort Worth, TX", "Columbus, OH", "Charlotte, NC", "Indianapolis, IN",
        "San Francisco, CA", "Seattle, WA", "Denver, CO", "Nashville, TN", "Oklahoma City, OK",
        "Boston, MA", "Las Vegas, NV", "Portland, OR", "Atlanta, GA", "Miami, FL"
    ],
    "uk": [
        "London, UK", "Birmingham, UK", "Manchester, UK", "Leeds, UK", "Glasgow, UK",
        "Liverpool, UK", "Bristol, UK", "Sheffield, UK", "Edinburgh, UK", "Leicester, UK",
        "Coventry, UK", "Bradford, UK", "Cardiff, UK", "Belfast, UK", "Nottingham, UK",
        "Kingston upon Hull, UK", "Newcastle upon Tyne, UK", "Stoke-on-Trent, UK", "Southampton, UK", "Derby, UK"
    ],
    "united kingdom": [
        "London, UK", "Birmingham, UK", "Manchester, UK", "Leeds, UK", "Glasgow, UK",
        "Liverpool, UK", "Bristol, UK", "Sheffield, UK", "Edinburgh, UK", "Leicester, UK",
        "Coventry, UK", "Bradford, UK", "Cardiff, UK", "Belfast, UK", "Nottingham, UK",
        "Kingston upon Hull, UK", "Newcastle upon Tyne, UK", "Stoke-on-Trent, UK", "Southampton, UK", "Derby, UK"
    ],
    "pakistan": [
        "Karachi, Pakistan", "Lahore, Pakistan", "Islamabad, Pakistan", "Rawalpindi, Pakistan", "Faisalabad, Pakistan",
        "Multan, Pakistan", "Peshawar, Pakistan", "Quetta, Pakistan", "Sialkot, Pakistan", "Gujranwala, Pakistan",
        "Hyderabad, Pakistan", "Bahawalpur, Pakistan", "Sargodha, Pakistan", "Sukkur, Pakistan", "Abbottabad, Pakistan"
    ],
    "uae": [
        "Dubai, UAE", "Abu Dhabi, UAE", "Sharjah, UAE", "Al Ain, UAE", "Ajman, UAE",
        "Ras Al Khaimah, UAE", "Fujairah, UAE", "Umm Al Quwain, UAE", "Dubai Marina, UAE", "Business Bay Dubai, UAE",
        "Deira Dubai, UAE", "JLT Dubai, UAE", "Al Barsha Dubai, UAE", "Khalifa City Abu Dhabi, UAE", "Mussafah Abu Dhabi, UAE"
    ],
    "saudi arabia": [
        "Riyadh, Saudi Arabia", "Jeddah, Saudi Arabia", "Mecca, Saudi Arabia", "Medina, Saudi Arabia", "Dammam, Saudi Arabia",
        "Khobar, Saudi Arabia", "Tabuk, Saudi Arabia", "Buraidah, Saudi Arabia", "Khamis Mushait, Saudi Arabia", "Abha, Saudi Arabia",
        "Najran, Saudi Arabia", "Jubail, Saudi Arabia", "Yanbu, Saudi Arabia", "Taif, Saudi Arabia", "Hail, Saudi Arabia"
    ],
    "qatar": [
        "Doha, Qatar", "Al Rayyan, Qatar", "Al Wakrah, Qatar", "Al Khor, Qatar", "Lusail, Qatar",
        "Umm Salal, Qatar", "West Bay Doha, Qatar", "Al Sadd Doha, Qatar"
    ],
    "canada": [
        "Toronto, Canada", "Montreal, Canada", "Vancouver, Canada", "Calgary, Canada", "Edmonton, Canada",
        "Ottawa, Canada", "Winnipeg, Canada", "Quebec City, Canada", "Hamilton, Canada", "Kitchener, Canada",
        "London, Canada", "Victoria, Canada", "Halifax, Canada", "Oshawa, Canada", "Windsor, Canada"
    ],
    "australia": [
        "Sydney, Australia", "Melbourne, Australia", "Brisbane, Australia", "Perth, Australia", "Adelaide, Australia",
        "Gold Coast, Australia", "Canberra, Australia", "Newcastle, Australia", "Wollongong, Australia", "Logan City, Australia",
        "Geelong, Australia", "Hobart, Australia", "Townsville, Australia", "Cairns, Australia", "Darwin, Australia"
    ],
    "india": [
        "Mumbai, India", "Delhi, India", "Bengaluru, India", "Hyderabad, India", "Ahmedabad, India",
        "Chennai, India", "Kolkata, India", "Surat, India", "Pune, India", "Jaipur, India",
        "Lucknow, India", "Kanpur, India", "Nagpur, India", "Indore, India", "Thane, India",
        "Bhopal, India", "Visakhapatnam, India", "Patna, India", "Vadodara, India", "Gurugram, India"
    ],
    "germany": [
        "Berlin, Germany", "Hamburg, Germany", "Munich, Germany", "Cologne, Germany", "Frankfurt, Germany",
        "Stuttgart, Germany", "Dusseldorf, Germany", "Leipzig, Germany", "Dortmund, Germany", "Essen, Germany",
        "Bremen, Germany", "Dresden, Germany", "Hanover, Germany", "Nuremberg, Germany", "Duisburg, Germany"
    ],
    "france": [
        "Paris, France", "Marseille, France", "Lyon, France", "Toulouse, France", "Nice, France",
        "Nantes, France", "Montpellier, France", "Strasbourg, France", "Bordeaux, France", "Lille, France"
    ],
    "turkey": [
        "Istanbul, Turkey", "Ankara, Turkey", "Izmir, Turkey", "Bursa, Turkey", "Adana, Turkey",
        "Gaziantep, Turkey", "Konya, Turkey", "Antalya, Turkey", "Kayseri, Turkey", "Mersin, Turkey"
    ],
    "singapore": [
        "Singapore Central", "Jurong East, Singapore", "Tampines, Singapore", "Woodlands, Singapore",
        "Orchard, Singapore", "Raffles Place, Singapore", "Bugis, Singapore", "Paya Lebar, Singapore"
    ],
    "japan": [
        "Tokyo, Japan", "Yokohama, Japan", "Osaka, Japan", "Nagoya, Japan", "Sapporo, Japan",
        "Fukuoka, Japan", "Kobe, Japan", "Kyoto, Japan", "Kawasaki, Japan", "Saitama, Japan"
    ],
    "south africa": [
        "Johannesburg, South Africa", "Cape Town, South Africa", "Durban, South Africa", "Pretoria, South Africa",
        "Port Elizabeth, South Africa", "Bloemfontein, South Africa", "Sandton, South Africa", "Midrand, South Africa"
    ],
    "brazil": [
        "Sao Paulo, Brazil", "Rio de Janeiro, Brazil", "Brasilia, Brazil", "Salvador, Brazil", "Fortaleza, Brazil",
        "Belo Horizonte, Brazil", "Manaus, Brazil", "Curitiba, Brazil", "Recife, Brazil", "Porto Alegre, Brazil"
    ],
    "mexico": [
        "Mexico City, Mexico", "Tijuana, Mexico", "Ecatepec, Mexico", "Leon, Mexico", "Puebla, Mexico",
        "Ciudad Juarez, Mexico", "Guadalajara, Mexico", "Zapopan, Mexico", "Monterrey, Mexico", "Merida, Mexico"
    ]
}

# Sub-districts to expand single-city searches so small locations also yield 100-300+ leads
CITY_ZONES = [
    "", "Downtown", "North", "South", "East", "West", "Central", "Metro Area"
]

BLOCKED_DOMAINS = {
    "yelp.com", "yellowpages.com", "zoominfo.com", "apollo.io", "lusha.com",
    "clutch.co", "linkedin.com", "facebook.com", "instagram.com", "twitter.com",
    "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "glassdoor.com", "indeed.com", "bbb.org", "mapquest.com", "foursquare.com",
    "tripadvisor.com", "crunchbase.com", "dnb.com", "opencorporates.com",
    "wikipedia.org", "reddit.com", "quora.com", "medium.com", "goodfirms.co",
    "upcity.com", "expertise.com", "thumbtack.com", "angi.com", "homeadvisor.com",
    "healthgrades.com", "zocdoc.com", "webmd.com", "care.com", "caring.com",
    "aplaceformom.com", "senioradvisor.com", "google.com", "bing.com", "yahoo.com",
    "yellowbook.com", "superpages.com", "manta.com", "whitepages.com", "spokeo.com",
    "alignable.com", "nextdoor.com", "chamberofcommerce.com", "bizapedia.com",
    "opencorporates.com", "dnb.com", "bloomberg.com", "reuters.com", "forbes.com"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==========================================
# QUERY PARSING & MULTI-CITY / ZONE EXPANSION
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
        return niche if niche else raw_query, hubs, matched_region.title(), True
    else:
        parts = re.split(r"\b(?:in|near|around)\b", raw_query, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[1].strip():
            niche = parts[0].strip()
            city = parts[1].strip()
            hubs = [f"{z} {city}".strip() for z in CITY_ZONES]
            return niche, hubs, city, False
        return raw_query, [raw_query], "Custom Query", False

# ==========================================
# DISCOVERY ENGINE 1: OPENSTREETMAP + OPEN-METEO
# ==========================================
def discover_osm_leads(niche: str, hubs: list, max_hubs: int = 12):
    osm_leads = {}
    stop_words = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc"}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stop_words]

    def fetch_hub_osm(hub):
        local_results = {}
        try:
            city_only = hub.split(",")[0].strip()
            geo_res = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city_only, "count": 1, "language": "en", "format": "json"},
                timeout=8
            ).json()
            if not geo_res.get("results"):
                return local_results
            lat = geo_res["results"][0]["latitude"]
            lon = geo_res["results"][0]["longitude"]

            # Pull all named entities with a website OR phone OR social tag in a 25km radius
            overpass_query = f"""
            [out:json][timeout:18];
            (
              node(around:25000,{lat},{lon})["name"]["website"];
              way(around:25000,{lat},{lon})["name"]["website"];
              node(around:25000,{lat},{lon})["name"]["contact:website"];
              way(around:25000,{lat},{lon})["name"]["contact:website"];
            );
            out center 500;
            """
            ov_res = requests.post(
                "https://overpass-api.de/api/interpreter",
                data={"data": overpass_query},
                timeout=20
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
                if not domain or "." not in domain or any(b in domain for b in BLOCKED_DOMAINS):
                    continue

                local_results[domain] = {
                    "Business Name": name,
                    "Website": f"{parsed_w.scheme}://{parsed_w.netloc}",
                    "Domain": domain,
                    "Hub": hub,
                    "OSM Phone": tags.get("phone") or tags.get("contact:phone") or "",
                    "OSM Email": tags.get("email") or tags.get("contact:email") or "",
                    "OSM Facebook": tags.get("contact:facebook") or tags.get("facebook") or "",
                    "OSM Instagram": tags.get("contact:instagram") or tags.get("instagram") or "",
                    "OSM LinkedIn": tags.get("contact:linkedin") or tags.get("linkedin") or ""
                }
        except Exception:
            pass
        return local_results

    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = [ex.submit(fetch_hub_osm, h) for h in hubs[:max_hubs]]
        for f in as_completed(futures):
            osm_leads.update(f.result())

    return osm_leads

# ==========================================
# DISCOVERY ENGINE 2: HIGH-VOLUME DUCKDUCKGO WEB DISCOVERY
# ==========================================
def discover_ddg_leads(niche: str, hubs: list, target_count: int = 1000):
    ddg_leads = {}
    query_templates = [
        "{niche} {hub}",
        "{niche} in {hub}",
        "{niche} {hub} contact us",
        "{niche} {hub} about us",
        "best {niche} {hub}",
        "{niche} services {hub}",
        "{niche} company {hub}",
        "licensed {niche} {hub}"
    ]

    all_queries = []
    for tpl in query_templates:
        for hub in hubs:
            all_queries.append((hub, tpl.format(niche=niche, hub=hub)))

    # Cap total search calls sensibly so Streamlit doesn't time out while still harvesting 1,000+ domains
    max_queries = min(len(all_queries), 55 if target_count >= 500 else 28)

    with DDGS() as ddgs:
        for hub, q in all_queries[:max_queries]:
            if len(ddg_leads) >= target_count:
                break
            try:
                results = list(ddgs.text(q, max_results=30))
                for r in results:
                    href = r.get("href", "")
                    title = r.get("title", "")
                    if not href.startswith("http"):
                        continue
                    parsed = urlparse(href)
                    domain = parsed.netloc.lower().replace("www.", "")
                    if not domain or "." not in domain:
                        continue
                    if any(b in domain for b in BLOCKED_DOMAINS):
                        continue
                    if any(domain.endswith(ext) for ext in [".gov", ".edu", ".mil"]):
                        continue

                    clean_name = re.split(r"\s[|\-\–\—\:]\s", title)[0].strip()
                    if len(clean_name) < 2 or len(clean_name) > 75:
                        clean_name = domain.split(".")[0].replace("-", " ").title()

                    if domain not in ddg_leads:
                        ddg_leads[domain] = {
                            "Business Name": clean_name,
                            "Website": f"{parsed.scheme}://{parsed.netloc}",
                            "Domain": domain,
                            "Hub": hub,
                            "OSM Phone": "",
                            "OSM Email": "",
                            "OSM Facebook": "",
                            "OSM Instagram": "",
                            "OSM LinkedIn": ""
                        }
                time.sleep(0.2)
            except Exception:
                time.sleep(0.5)
                continue

    return ddg_leads

# ==========================================
# DATA EXTRACTION HELPERS (PHONES, EMAILS, SOCIALS, LEADERS)
# ==========================================
def extract_phones(text: str, html: str, seed_phone: str = ""):
    raw_matches = []
    if seed_phone:
        raw_matches.append(seed_phone)

    # Extract from tel: links first (highest accuracy)
    tel_matches = re.findall(r'href=["\']tel:([^"\']+)["\']', html, re.IGNORECASE)
    raw_matches.extend(tel_matches)

    # Extract from visible page text
    text_matches = re.findall(
        r"(?:\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{3,4}",
        text
    )
    raw_matches.extend(text_matches)

    valid_phones = []
    seen_digits = set()

    for m in raw_matches:
        cleaned = re.sub(r"\s+", " ", m).strip()
        digits = re.sub(r"\D", "", cleaned)

        if len(digits) < 10 or len(digits) > 15:
            continue
        if len(set(digits)) <= 2:
            continue
        if any(bad in digits for bad in ["1234567", "0000000", "9999999", "1111111", "55501", "8888888"]):
            continue
        if re.match(r"^(19|20)\d{2}(0[1-9]|1[0-2])", digits):
            continue

        key = digits[-10:]
        if key not in seen_digits:
            seen_digits.add(key)
            valid_phones.append(cleaned)

    primary = valid_phones[0] if valid_phones else "Not Found"
    alt = ", ".join(valid_phones[1:4]) if len(valid_phones) > 1 else "None"
    return primary, alt

def extract_emails(text: str, html: str, seed_email: str = ""):
    found = set()
    if seed_email and "@" in seed_email:
        found.add(seed_email.lower().strip())

    # Decode common obfuscations like [at] or (at)
    normalized_text = re.sub(r"\s*(?:\[at\]|\(at\)|\s+at\s+)\s*", "@", text, flags=re.IGNORECASE)
    normalized_text = re.sub(r"\s*(?:\[dot\]|\(dot\))\s*", ".", normalized_text, flags=re.IGNORECASE)

    mailto_matches = re.findall(r"mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})", html, re.IGNORECASE)
    text_matches = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", normalized_text)
    html_matches = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", html)

    for em in mailto_matches + text_matches + html_matches:
        em_l = em.lower().strip().rstrip(".")
        if any(em_l.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js", ".woff", ".ttf"]):
            continue
        if any(bad in em_l for bad in ["example.com", "domain.com", "sentry.io", "wixpress.com", "email.com", "@2x", "@3x", "yourdomain", "test.com", "company.com"]):
            continue
        if len(em_l.split("@")[0]) > 35 or len(em_l) > 65:
            continue
        found.add(em_l)

    return ", ".join(sorted(found)[:4]) if found else "Not Found"

def extract_socials_from_html(html: str, soup: BeautifulSoup, seed_socials: dict):
    socials = {
        "LinkedIn": seed_socials.get("LinkedIn", ""),
        "Instagram": seed_socials.get("Instagram", ""),
        "Facebook": seed_socials.get("Facebook", ""),
        "Threads": ""
    }

    junk_paths = ["/sharer", "/share", "/intent/", "/plugins/", "/tr?", "dialog/share", "addtoany", "sharethis"]

    candidate_urls = []
    for a in soup.find_all("a", href=True):
        candidate_urls.append(a["href"].strip())

    # Also scan raw HTML regex in case social links are inside JSON-LD schema or JS scripts
    raw_social_hits = re.findall(
        r'https?://(?:www\.)?(?:linkedin\.com|instagram\.com|facebook\.com|fb\.com|threads\.net)/[^"\'\s<>]+',
        html,
        re.IGNORECASE
    )
    candidate_urls.extend(raw_social_hits)

    for raw_u in candidate_urls:
        low_u = raw_u.lower()
        if any(j in low_u for j in junk_paths):
            continue
        clean_u = raw_u.split("?")[0].rstrip("/")

        if ("linkedin.com/company/" in low_u or "linkedin.com/in/" in low_u) and not socials["LinkedIn"]:
            socials["LinkedIn"] = clean_u
        elif "instagram.com/" in low_u and not socials["Instagram"]:
            if not low_u.endswith("instagram.com"):
                socials["Instagram"] = clean_u
        elif ("facebook.com/" in low_u or "fb.com/" in low_u) and not socials["Facebook"]:
            if not low_u.endswith("facebook.com"):
                socials["Facebook"] = clean_u
        elif "threads.net/" in low_u and not socials["Threads"]:
            if not low_u.endswith("threads.net"):
                socials["Threads"] = clean_u

    return socials

def extract_decision_makers(text: str):
    titles = r"(?:Founder|Co-Founder|CEO|Chief Executive Officer|Owner|President|Managing Director|Managing Partner|Principal|Executive Director)"
    patterns = [
        rf"([A-Z][a-z]{{1,15}}\s+[A-Z][a-z]{{1,18}})\s*(?:,|-|\–|\|)\s*{titles}",
        rf"{titles}\s*(?::|-|\–|\|)?\s*([A-Z][a-z]{{1,15}}\s+[A-Z][a-z]{{1,18}})"
    ]
    leaders = []
    for pat in patterns:
        for match in re.findall(pat, text):
            name = match.strip()
            if name not in leaders and len(name.split()) == 2:
                leaders.append(name)
        if leaders:
            break
    return ", ".join(leaders[:2]) if leaders else "Not Listed"

# ==========================================
# PARALLEL DEEP SITE CRAWLER (20 WORKERS)
# ==========================================
def enrich_single_business(lead: dict):
    base_url = lead["Website"]
    all_text = ""
    all_html = ""
    team_page = ""
    socials = {
        "LinkedIn": lead.get("OSM LinkedIn", ""),
        "Instagram": lead.get("OSM Instagram", ""),
        "Facebook": lead.get("OSM Facebook", ""),
        "Threads": ""
    }

    candidate_paths = ["", "/contact", "/contact-us", "/about", "/about-us", "/team", "/leadership", "/our-team"]
    visited = set()

    try:
        resp = requests.get(base_url, headers=HEADERS, timeout=6)
        if resp.status_code == 200:
            visited.add(base_url.rstrip("/"))
            all_html += resp.text
            soup = BeautifulSoup(resp.text, "html.parser")
            all_text += " " + soup.get_text(" ", strip=True)

            # Extract socials immediately from homepage
            socials = extract_socials_from_html(resp.text, soup, socials)

            discovered_subpages = []
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                full_url = urljoin(base_url, href)
                low_url = full_url.lower()

                if urlparse(full_url).netloc == urlparse(base_url).netloc:
                    if any(k in low_url for k in ["/team", "/leadership", "/about", "/staff", "/founders", "/management"]):
                        if not team_page:
                            team_page = full_url
                    if any(k in low_url for k in ["/contact", "/about", "/team", "/leadership"]):
                        clean_sub = full_url.split("#")[0].rstrip("/")
                        if clean_sub not in visited and clean_sub not in discovered_subpages:
                            discovered_subpages.append(clean_sub)

            for p in candidate_paths[1:]:
                guess = urljoin(base_url, p).rstrip("/")
                if guess not in visited and guess not in discovered_subpages:
                    discovered_subpages.append(guess)

            # Crawl up to 2 key subpages (Contact / About) for missing emails/phones/socials
            for sub_url in discovered_subpages[:2]:
                try:
                    sub_resp = requests.get(sub_url, headers=HEADERS, timeout=4)
                    if sub_resp.status_code == 200:
                        visited.add(sub_url)
                        all_html += " " + sub_resp.text
                        sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
                        all_text += " " + sub_soup.get_text(" ", strip=True)
                        sub_socials = extract_socials_from_html(sub_resp.text, sub_soup, socials)
                        for k, v in sub_socials.items():
                            if v and not socials[k]:
                                socials[k] = v
                except Exception:
                    continue
    except Exception:
        pass

    primary_phone, alt_phone = extract_phones(all_text, all_html, lead.get("OSM Phone", ""))
    emails = extract_emails(all_text, all_html, lead.get("OSM Email", ""))
    decision_maker = extract_decision_makers(all_text)

    return {
        "Business Name": lead["Business Name"],
        "Location Hub": lead.get("Hub", ""),
        "Website": base_url,
        "Primary Phone": primary_phone,
        "Alternate Phone(s)": alt_phone,
        "Emails": emails,
        "Decision-Maker / Leader": decision_maker,
        "LinkedIn": socials["LinkedIn"] or "Not Found",
        "Instagram": socials["Instagram"] or "Not Found",
        "Facebook": socials["Facebook"] or "Not Found",
        "Threads": socials["Threads"] or "Not Found",
        "Team / About Page": team_page or "Not Found"
    }

# ==========================================
# MAIN UI: UNIVERSAL DISCOVERY & ENRICHMENT PORTAL
# ==========================================
st.title("🌐 The Home of Data")
st.caption("High-Volume Universal B2B Lead Discovery & Deep Website Enrichment Engine")

with st.container():
    col1, col2, col3 = st.columns([3.5, 1.2, 1.3])
    with col1:
        query = st.text_input(
            "Universal Lead Search",
            placeholder='e.g. "home care agencies in Texas", "software houses in Lahore", "dental clinics in UAE"',
            label_visibility="collapsed"
        )
    with col2:
        max_leads = st.selectbox(
            "Target Volume",
            [100, 250, 500, 1000, 1500],
            index=3,
            format_func=lambda x: f"Target: {x:,} Leads",
            label_visibility="collapsed"
        )
    with col3:
        crawl_mode = st.selectbox(
            "Crawl Depth",
            ["Fast Full-Site Crawl (1k+)", "Discovery Only (Instant 1k+)"],
            index=0,
            label_visibility="collapsed"
        )

search_clicked = st.button("🚀 Discover & Deep-Enrich Leads", type="primary", use_container_width=True)

if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()

if search_clicked and query.strip():
    niche, hubs, region_label, is_large_region = parse_and_slice_query(query)
    mode_tag = "State/Country Multi-City Slicer" if is_large_region else "City Sub-Zone Expander"
    st.info(f"📍 **{mode_tag} Active ({region_label}):** Slicing **{niche}** across **{len(hubs)} hubs/zones** (`{', '.join(hubs[:6])}...`)")

    status_box = st.status("Running High-Volume Multi-Source Discovery & Parallel Crawler...", expanded=True)

    with status_box:
        st.write("🗺️ **Phase 1:** Querying OpenStreetMap Overpass & Open-Meteo across hubs...")
        osm_results = discover_osm_leads(niche, hubs, max_hubs=12 if is_large_region else 4)
        st.write(f"✅ Found **{len(osm_results)}** map-verified business domains.")

        st.write("🔎 **Phase 2:** Running high-volume multi-hub web discovery (filtering out directories)...")
        ddg_results = discover_ddg_leads(niche, hubs, target_count=max_leads)
        st.write(f"✅ Found **{len(ddg_results)}** web-discovered business domains.")

        combined = {**osm_results, **ddg_results}
        target_list = list(combined.values())[:max_leads]

        if not target_list:
            status_box.update(label="⚠️ No business websites returned.", state="error", expanded=False)
        elif crawl_mode == "Discovery Only (Instant 1k+)":
            st.write(f"⚡ **Phase 3:** Formatting **{len(target_list)}** discovered businesses instantly...")
            enriched_records = [
                {
                    "Business Name": item["Business Name"],
                    "Location Hub": item.get("Hub", ""),
                    "Website": item["Website"],
                    "Primary Phone": item.get("OSM Phone") or "Not Crawled",
                    "Alternate Phone(s)": "None",
                    "Emails": item.get("OSM Email") or "Not Crawled",
                    "Decision-Maker / Leader": "Not Crawled",
                    "LinkedIn": item.get("OSM LinkedIn") or "Not Crawled",
                    "Instagram": item.get("OSM Instagram") or "Not Crawled",
                    "Facebook": item.get("OSM Facebook") or "Not Crawled",
                    "Threads": "Not Crawled",
                    "Team / About Page": "Not Crawled"
                }
                for item in target_list
            ]
            status_box.update(label=f"✅ Instant Discovery Complete! Collected {len(enriched_records)} Businesses.", state="complete", expanded=False)
        else:
            st.write(f"⚡ **Phase 3:** Deep-crawling **{len(target_list)}** unique websites across 20 parallel workers for Emails, Phones & Socials...")
            progress_bar = st.progress(0)
            enriched_records = []

            with ThreadPoolExecutor(max_workers=20) as executor:
                futures = {executor.submit(enrich_single_business, item): item for item in target_list}
                for idx, future in enumerate(as_completed(futures), 1):
                    try:
                        enriched_records.append(future.result())
                    except Exception:
                        pass
                    if idx % 5 == 0 or idx == len(target_list):
                        progress_bar.progress(idx / max(len(target_list), 1))

            status_box.update(label=f"✅ Extraction Complete! Enriched {len(enriched_records)} B2B Leads.", state="complete", expanded=False)

    if target_list and enriched_records:
        st.session_state.leads_df = pd.DataFrame(enriched_records)
    else:
        st.warning("No matching business websites were extracted. Try simplifying your industry keyword (e.g., 'home care Texas' or 'software company Lahore').")

# ==========================================
# RESULTS DISPLAY (3 INTERACTIVE TABS + CSV)
# ==========================================
if not st.session_state.leads_df.empty:
    df = st.session_state.leads_df

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Businesses", f"{len(df):,}")
    m2.metric("With Phones", f"{len(df[~df['Primary Phone'].isin(['Not Found', 'Not Crawled'])]):,}")
    m3.metric("With Emails", f"{len(df[~df['Emails'].isin(['Not Found', 'Not Crawled'])]):,}")
    m4.metric("With Socials", f"{len(df[(~df['LinkedIn'].isin(['Not Found', 'Not Crawled'])) | (~df['Facebook'].isin(['Not Found', 'Not Crawled'])) | (~df['Instagram'].isin(['Not Found', 'Not Crawled']))]):,}")
    m5.metric("Leaders Found", f"{len(df[~df['Decision-Maker / Leader'].isin(['Not Listed', 'Not Crawled'])]):,}")

    csv_data = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"📥 Download Master CSV ({len(df):,} Leads)",
        data=csv_data,
        file_name="the_home_of_data_leads.csv",
        mime="text/csv"
    )

    tab1, tab2, tab3 = st.tabs([
        "📋 Tab 1: Core Contacts & Decision-Makers",
        "🔗 Tab 2: Social Profiles (LinkedIn, IG, FB, Threads)",
        "🪪 Tab 3: Click-to-Inspect Business Card"
    ])

    with tab1:
        core_cols = ["Business Name", "Location Hub", "Website", "Primary Phone", "Alternate Phone(s)", "Emails", "Decision-Maker / Leader"]
        st.dataframe(
            df[core_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Website": st.column_config.LinkColumn("Website")
            }
        )

    with tab2:
        social_cols = ["Business Name", "LinkedIn", "Instagram", "Facebook", "Threads", "Team / About Page"]
        st.dataframe(
            df[social_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "LinkedIn": st.column_config.LinkColumn("LinkedIn"),
                "Instagram": st.column_config.LinkColumn("Instagram"),
                "Facebook": st.column_config.LinkColumn("Facebook"),
                "Threads": st.column_config.LinkColumn("Threads"),
                "Team / About Page": st.column_config.LinkColumn("Team / About Page")
            }
        )

    with tab3:
        selected_biz = st.selectbox("Select a Business to Inspect", df["Business Name"].tolist())
        row = df[df["Business Name"] == selected_biz].iloc[0]

        st.markdown(f"### 🏢 {row['Business Name']}")
        st.caption(f"Discovered via: {row['Location Hub']}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**🌐 Website:** {row['Website']}")
            st.markdown(f"**📞 Primary Phone:** `{row['Primary Phone']}`")
            st.markdown(f"**📱 Alternate Phone(s):** `{row['Alternate Phone(s)']}`")
            st.markdown(f"**✉️ Public Email(s):** `{row['Emails']}`")
            st.markdown(f"**👤 Decision-Maker / Leader:** **{row['Decision-Maker / Leader']}**")
        with c2:
            st.markdown(f"**💼 LinkedIn:** {row['LinkedIn']}")
            st.markdown(f"**📸 Instagram:** {row['Instagram']}")
            st.markdown(f"**📘 Facebook:** {row['Facebook']}")
            st.markdown(f"**🧵 Threads:** {row['Threads']}")
            st.markdown(f"**👥 Team / About Page:** {row['Team / About Page']}")
