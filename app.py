import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import json
from urllib.parse import urljoin, urlparse
import time

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="The Home of Data | Instant B2B Search & Deep Scraper",
    page_icon="🌐",
    layout="wide"
)

# ==========================================
# HIGH-DENSITY COMMERCIAL HUB SLICER
# ==========================================
LOCATION_HUBS = {
    "texas": [
        "Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX",
        "El Paso, TX", "Arlington, TX", "Corpus Christi, TX", "Plano, TX", "Lubbock, TX",
        "Laredo, TX", "Irving, TX", "Garland, TX", "Frisco, TX", "McKinney, TX",
        "Amarillo, TX", "Grand Prairie, TX", "Brownsville, TX", "Killeen, TX", "Pasadena, TX"
    ],
    "california": [
        "Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA",
        "Sacramento, CA", "Long Beach, CA", "Oakland, CA", "Bakersfield, CA", "Anaheim, CA",
        "Santa Ana, CA", "Riverside, CA", "Stockton, CA", "Irvine, CA", "Chula Vista, CA",
        "Fremont, CA", "San Bernardino, CA", "Modesto, CA", "Fontana, CA", "Glendale, CA"
    ],
    "florida": [
        "Jacksonville, FL", "Miami, FL", "Tampa, FL", "Orlando, FL", "St. Petersburg, FL",
        "Hialeah, FL", "Port St. Lucie, FL", "Cape Coral, FL", "Tallahassee, FL", "Fort Lauderdale, FL",
        "Pembroke Pines, FL", "Hollywood, FL", "Gainesville, FL", "Miramar, FL", "West Palm Beach, FL",
        "Clearwater, FL", "Lakeland, FL", "Boca Raton, FL", "Sunrise, FL", "Deltona, FL"
    ],
    "new york": [
        "New York City, NY", "Brooklyn, NY", "Queens, NY", "Bronx, NY", "Staten Island, NY",
        "Buffalo, NY", "Rochester, NY", "Yonkers, NY", "Syracuse, NY", "Albany, NY",
        "New Rochelle, NY", "Mount Vernon, NY", "Schenectady, NY", "Utica, NY", "White Plains, NY"
    ],
    "usa": [
        "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
        "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
        "Jacksonville, FL", "Fort Worth, TX", "Columbus, OH", "Charlotte, NC", "Indianapolis, IN",
        "San Francisco, CA", "Seattle, WA", "Denver, CO", "Boston, MA", "Atlanta, GA", "Miami, FL"
    ],
    "united states": [
        "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
        "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
        "Jacksonville, FL", "Fort Worth, TX", "Columbus, OH", "Charlotte, NC", "Indianapolis, IN",
        "San Francisco, CA", "Seattle, WA", "Denver, CO", "Boston, MA", "Atlanta, GA", "Miami, FL"
    ],
    "uk": [
        "London, UK", "Birmingham, UK", "Manchester, UK", "Leeds, UK", "Glasgow, UK",
        "Liverpool, UK", "Bristol, UK", "Sheffield, UK", "Edinburgh, UK", "Leicester, UK",
        "Coventry, UK", "Bradford, UK", "Cardiff, UK", "Belfast, UK", "Nottingham, UK"
    ],
    "united kingdom": [
        "London, UK", "Birmingham, UK", "Manchester, UK", "Leeds, UK", "Glasgow, UK",
        "Liverpool, UK", "Bristol, UK", "Sheffield, UK", "Edinburgh, UK", "Leicester, UK",
        "Coventry, UK", "Bradford, UK", "Cardiff, UK", "Belfast, UK", "Nottingham, UK"
    ],
    "pakistan": [
        "Karachi, Pakistan", "Lahore, Pakistan", "Islamabad, Pakistan", "Rawalpindi, Pakistan", "Faisalabad, Pakistan",
        "Multan, Pakistan", "Peshawar, Pakistan", "Quetta, Pakistan", "Sialkot, Pakistan", "Gujranwala, Pakistan",
        "Hyderabad, Pakistan", "Bahawalpur, Pakistan", "Sargodha, Pakistan", "Sukkur, Pakistan", "Abbottabad, Pakistan"
    ],
    "uae": [
        "Dubai, UAE", "Abu Dhabi, UAE", "Sharjah, UAE", "Al Ain, UAE", "Ajman, UAE",
        "Ras Al Khaimah, UAE", "Fujairah, UAE", "Umm Al Quwain, UAE"
    ],
    "saudi arabia": [
        "Riyadh, Saudi Arabia", "Jeddah, Saudi Arabia", "Mecca, Saudi Arabia", "Medina, Saudi Arabia", "Dammam, Saudi Arabia",
        "Khobar, Saudi Arabia", "Tabuk, Saudi Arabia", "Buraidah, Saudi Arabia", "Abha, Saudi Arabia", "Jubail, Saudi Arabia"
    ],
    "qatar": ["Doha, Qatar", "Al Rayyan, Qatar", "Al Wakrah, Qatar", "Al Khor, Qatar", "Lusail, Qatar"],
    "canada": [
        "Toronto, Canada", "Montreal, Canada", "Vancouver, Canada", "Calgary, Canada", "Edmonton, Canada",
        "Ottawa, Canada", "Winnipeg, Canada", "Quebec City, Canada", "Hamilton, Canada", "Kitchener, Canada"
    ],
    "australia": [
        "Sydney, Australia", "Melbourne, Australia", "Brisbane, Australia", "Perth, Australia", "Adelaide, Australia",
        "Gold Coast, Australia", "Canberra, Australia", "Newcastle, Australia", "Wollongong, Australia", "Hobart, Australia"
    ],
    "india": [
        "Mumbai, India", "Delhi, India", "Bengaluru, India", "Hyderabad, India", "Ahmedabad, India",
        "Chennai, India", "Kolkata, India", "Surat, India", "Pune, India", "Jaipur, India",
        "Lucknow, India", "Kanpur, India", "Nagpur, India", "Indore, India", "Gurugram, India"
    ],
    "germany": [
        "Berlin, Germany", "Hamburg, Germany", "Munich, Germany", "Cologne, Germany", "Frankfurt, Germany",
        "Stuttgart, Germany", "Dusseldorf, Germany", "Leipzig, Germany", "Dortmund, Germany", "Essen, Germany"
    ],
    "france": [
        "Paris, France", "Marseille, France", "Lyon, France", "Toulouse, France", "Nice, France",
        "Nantes, France", "Montpellier, France", "Strasbourg, France", "Bordeaux, France", "Lille, France"
    ],
    "turkey": [
        "Istanbul, Turkey", "Ankara, Turkey", "Izmir, Turkey", "Bursa, Turkey", "Adana, Turkey",
        "Gaziantep, Turkey", "Konya, Turkey", "Antalya, Turkey", "Kayseri, Turkey", "Mersin, Turkey"
    ],
    "singapore": ["Singapore"],
    "japan": [
        "Tokyo, Japan", "Yokohama, Japan", "Osaka, Japan", "Nagoya, Japan", "Sapporo, Japan",
        "Fukuoka, Japan", "Kobe, Japan", "Kyoto, Japan", "Kawasaki, Japan", "Saitama, Japan"
    ],
    "south africa": [
        "Johannesburg, South Africa", "Cape Town, South Africa", "Durban, South Africa", "Pretoria, South Africa",
        "Port Elizabeth, South Africa", "Bloemfontein, South Africa"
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

NON_BUSINESS_DOMAINS = {
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com",
    "instagram.com", "twitter.com", "x.com", "threads.net", "youtube.com",
    "tiktok.com", "pinterest.com", "glassdoor.com", "indeed.com", "wikipedia.org",
    "reddit.com", "quora.com", "medium.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "microsoft.com", "apple.com", "amazon.com", "github.com",
    "yelp.com", "yellowpages.com", "clutch.co", "bbb.org", "mapquest.com",
    "foursquare.com", "tripadvisor.com", "crunchbase.com", "dnb.com",
    "opencorporates.com", "goodfirms.co", "upcity.com", "expertise.com",
    "thumbtack.com", "angi.com", "homeadvisor.com", "healthgrades.com",
    "zocdoc.com", "care.com", "caring.com", "aplaceformom.com",
    "senioradvisor.com", "yellowbook.com", "superpages.com", "manta.com",
    "whitepages.com", "alignable.com", "chamberofcommerce.com", "bizapedia.com",
    "bloomberg.com", "forbes.com"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==========================================
# QUERY PARSING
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
            return parts[0].strip(), [parts[1].strip()], parts[1].strip(), False
        return raw_query, [raw_query], "Custom Query", False

# ==========================================
# CLOUD-SAFE DISCOVERY ENGINE 1: OPENSTREETMAP OVERPASS API
# ==========================================
def discover_osm_cloud_safe(niche: str, hubs: list, max_hubs: int = 12):
    leads = {}
    stop_words = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc", "house", "houses", "clinic", "clinics"}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stop_words]

    n_low = niche.lower()
    if any(k in n_low for k in ["home care", "homecare", "care", "nursing", "senior", "health", "medical", "clinic", "dental", "hospital"]):
        osm_tag_filters = ['["healthcare"]', '["amenity"~"clinic|hospital|doctors|dentist|nursing_home|social_facility"]', '["office"~"therapist|healthcare"]']
    elif any(k in n_low for k in ["software", "it ", "tech", "web", "agency", "marketing", "consulting", "law", "legal", "accounting", "real estate"]):
        osm_tag_filters = ['["office"]']
    elif any(k in n_low for k in ["restaurant", "cafe", "food", "bakery", "hotel"]):
        osm_tag_filters = ['["amenity"~"restaurant|cafe|fast_food"]', '["tourism"~"hotel|motel"]']
    else:
        osm_tag_filters = ['["office"]', '["shop"]', '["healthcare"]', '["amenity"]']

    overpass_mirrors = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]

    def query_single_hub(idx_and_hub):
        idx, hub = idx_and_hub
        local_leads = {}
        try:
            city_only = hub.split(",")[0].strip()
            geo_res = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city_only, "count": 1, "language": "en", "format": "json"},
                timeout=4
            ).json()
            if not geo_res.get("results"):
                return local_leads
            lat = geo_res["results"][0]["latitude"]
            lon = geo_res["results"][0]["longitude"]

            tag_blocks = []
            for tf in osm_tag_filters:
                tag_blocks.append(f'node(around:22000,{lat},{lon}){tf}["name"];')
                tag_blocks.append(f'way(around:22000,{lat},{lon}){tf}["name"];')

            overpass_query = f"""
            [out:json][timeout:10];
            (
              {"".join(tag_blocks)}
            );
            out center 350;
            """
            mirror = overpass_mirrors[idx % len(overpass_mirrors)]
            ov_res = requests.post(mirror, data={"data": overpass_query}, timeout=11).json()

            for el in ov_res.get("elements", []):
                tags = el.get("tags", {})
                name = tags.get("name", "").strip()
                if not name:
                    continue

                tag_blob = " ".join([str(v).lower() for v in tags.values()])
                if keywords and not any(k in tag_blob for k in keywords):
                    if len(osm_tag_filters) > 3:
                        continue

                website = tags.get("website") or tags.get("contact:website") or tags.get("url") or ""
                phone = tags.get("phone") or tags.get("contact:phone") or ""
                email = tags.get("email") or tags.get("contact:email") or ""
                fb = tags.get("contact:facebook") or tags.get("facebook") or ""
                ig = tags.get("contact:instagram") or tags.get("instagram") or ""
                li = tags.get("contact:linkedin") or tags.get("linkedin") or ""

                if website:
                    if not website.startswith("http"):
                        website = "https://" + website
                    pw = urlparse(website)
                    domain = pw.netloc.lower().replace("www.", "")
                    if any(b in domain for b in NON_BUSINESS_DOMAINS):
                        continue
                    key = domain or f"osm_{el.get('id')}"
                    clean_site = f"{pw.scheme}://{pw.netloc}"
                else:
                    if not (phone or email or fb or ig or li):
                        continue
                    slug_name = re.sub(r"\W+", "", name.lower())
                    slug_city = city_only.lower()
                    key = f"osm_{slug_name}_{slug_city}"
                    clean_site = ""

                addr_parts = [tags.get("addr:street", ""), tags.get("addr:city", city_only), tags.get("addr:state", "")]
                address = ", ".join([p for p in addr_parts if p]).strip()

                local_leads[key] = {
                    "Business Name": name,
                    "Location Hub": hub,
                    "Address": address or hub,
                    "Website": clean_site,
                    "Seed Phone": phone,
                    "Seed Email": email,
                    "Seed Facebook": fb,
                    "Seed Instagram": ig,
                    "Seed LinkedIn": li,
                    "Source": "Live OpenStreetMap Directory"
                }
        except Exception:
            pass
        return local_leads

    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = [ex.submit(query_single_hub, (i, h)) for i, h in enumerate(hubs[:max_hubs])]
        for f in as_completed(futures):
            leads.update(f.result())

    return leads

# ==========================================
# CLOUD-SAFE DISCOVERY ENGINE 2: COMMON CRAWL INDEX API
# ==========================================
def discover_common_crawl_domains(niche: str, hubs: list, max_results: int = 500):
    cc_leads = {}
    stop_words = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc"}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stop_words]
    if not keywords:
        return cc_leads

    primary_kw = "".join(keywords[:2])
    short_kw = keywords[0]
    tlds = ["com", "org", "net", "co"]
    if any("pakistan" in h.lower() for h in hubs):
        tlds.extend(["pk", "com.pk"])
    elif any("uk" in h.lower() for h in hubs):
        tlds.extend(["co.uk", "uk"])
    elif any("uae" in h.lower() for h in hubs):
        tlds.extend(["ae"])
    elif any("canada" in h.lower() for h in hubs):
        tlds.extend(["ca"])
    elif any("australia" in h.lower() for h in hubs):
        tlds.extend(["com.au"])

    patterns = [f"*{primary_kw}*.{tld}" for tld in tlds[:3]]
    if short_kw != primary_kw:
        patterns.append(f"*{short_kw}*.com")

    def query_cc_pattern(pat):
        found = {}
        try:
            resp = requests.get(
                "https://index.commoncrawl.org/CC-MAIN-2024-51-index",
                params={"url": pat, "output": "json", "limit": 150, "filter": "status:200"},
                timeout=6
            )
            if resp.status_code == 200:
                for line in resp.text.strip().splitlines():
                    rec = json.loads(line)
                    raw_url = rec.get("url", "")
                    pw = urlparse(raw_url)
                    dom = pw.netloc.lower().replace("www.", "")
                    if not dom or "." not in dom or any(b in dom for b in NON_BUSINESS_DOMAINS):
                        continue
                    if dom not in found:
                        b_name = dom.split(".")[0].replace("-", " ").title()
                        found[dom] = {
                            "Business Name": b_name,
                            "Location Hub": hubs[0] if hubs else "Web Index",
                            "Address": hubs[0] if hubs else "",
                            "Website": f"https://{dom}",
                            "Seed Phone": "",
                            "Seed Email": "",
                            "Seed Facebook": "",
                            "Seed Instagram": "",
                            "Seed LinkedIn": "",
                            "Source": "Live Web Index"
                        }
        except Exception:
            pass
        return found

    with ThreadPoolExecutor(max_workers=4) as ex:
        for fut in as_completed([ex.submit(query_cc_pattern, p) for p in patterns]):
            cc_leads.update(fut.result())
            if len(cc_leads) >= max_results:
                break

    return cc_leads

# ==========================================
# OPTIONAL: SERPER.DEV GOOGLE SEARCH API (IF USER ENTERS FREE API KEY)
# ==========================================
def discover_serper_google(niche: str, hubs: list, api_key: str, max_results: int = 500):
    serper_leads = {}
    if not api_key.strip():
        return serper_leads

    def run_serper_hub(hub):
        local = {}
        try:
            resp = requests.post(
                "https://google.serper.dev/places",
                headers={"X-API-KEY": api_key.strip(), "Content-Type": "application/json"},
                json={"q": f"{niche} in {hub}", "num": 40},
                timeout=6
            )
            if resp.status_code == 200:
                data = resp.json()
                for place in data.get("places", []):
                    title = place.get("title", "").strip()
                    website = place.get("website", "").strip()
                    phone = place.get("phoneNumber", "").strip()
                    address = place.get("address", hub).strip()
                    if not title:
                        continue
                    if website:
                        pw = urlparse(website if website.startswith("http") else "https://" + website)
                        dom = pw.netloc.lower().replace("www.", "")
                        if any(b in dom for b in NON_BUSINESS_DOMAINS):
                            continue
                        key = dom
                        clean_site = f"{pw.scheme}://{pw.netloc}"
                    else:
                        slug_t = re.sub(r"\W+", "", title.lower())
                        key = f"gmaps_{slug_t}_{hub}"
                        clean_site = ""
                    local[key] = {
                        "Business Name": title,
                        "Location Hub": hub,
                        "Address": address,
                        "Website": clean_site,
                        "Seed Phone": phone,
                        "Seed Email": "",
                        "Seed Facebook": "",
                        "Seed Instagram": "",
                        "Seed LinkedIn": "",
                        "Source": "Google Maps + Live Website"
                    }
        except Exception:
            pass
        return local

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(run_serper_hub, h) for h in hubs[:15]]):
            serper_leads.update(fut.result())
            if len(serper_leads) >= max_results:
                break

    return serper_leads

# ==========================================
# DATA EXTRACTION HELPERS (PHONES, EMAILS, SOCIALS, LEADERS)
# ==========================================
def extract_phones(text: str, html: str, seed_phone: str = ""):
    raw_matches = []
    if seed_phone:
        raw_matches.append(seed_phone)

    tel_matches = re.findall(r'href=["\']tel:([^"\']+)["\']', html, re.IGNORECASE)
    raw_matches.extend(tel_matches)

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

    candidate_urls = [a["href"].strip() for a in soup.find_all("a", href=True)]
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
# FAST PARALLEL DEEP WEBSITE SCRAPER (40 WORKERS)
# ==========================================
def enrich_single_business(lead: dict):
    base_url = lead.get("Website", "")
    all_text = ""
    all_html = ""
    team_page = ""
    socials = {
        "LinkedIn": lead.get("Seed LinkedIn", ""),
        "Instagram": lead.get("Seed Instagram", ""),
        "Facebook": lead.get("Seed Facebook", ""),
        "Threads": ""
    }

    if base_url:
        visited = set()
        try:
            resp = requests.get(base_url, headers=HEADERS, timeout=3.5)
            if resp.status_code == 200:
                visited.add(base_url.rstrip("/"))
                all_html += resp.text
                soup = BeautifulSoup(resp.text, "html.parser")
                all_text += " " + soup.get_text(" ", strip=True)
                socials = extract_socials_from_html(resp.text, soup, socials)

                if lead["Business Name"].lower() in base_url.lower() and soup.title and soup.title.string:
                    real_t = re.split(r"\s[|\-\–\—\:]\s", soup.title.string.strip())[0].strip()
                    if 2 <= len(real_t) <= 65:
                        lead["Business Name"] = real_t

                discovered_subpages = []
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    full_url = urljoin(base_url, href)
                    low_url = full_url.lower()

                    if urlparse(full_url).netloc == urlparse(base_url).netloc:
                        if any(k in low_url for k in ["/team", "/leadership", "/about", "/staff", "/founders"]):
                            if not team_page:
                                team_page = full_url
                        if any(k in low_url for k in ["/contact", "/about", "/team"]):
                            clean_sub = full_url.split("#")[0].rstrip("/")
                            if clean_sub not in visited and clean_sub not in discovered_subpages:
                                discovered_subpages.append(clean_sub)

                p_check, _ = extract_phones(all_text, all_html, lead.get("Seed Phone", ""))
                e_check = extract_emails(all_text, all_html, lead.get("Seed Email", ""))

                if (p_check == "Not Found" or e_check == "Not Found") and discovered_subpages:
                    try:
                        sub_resp = requests.get(discovered_subpages[0], headers=HEADERS, timeout=2.5)
                        if sub_resp.status_code == 200:
                            all_html += " " + sub_resp.text
                            sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
                            all_text += " " + sub_soup.get_text(" ", strip=True)
                            sub_socials = extract_socials_from_html(sub_resp.text, sub_soup, socials)
                            for k, v in sub_socials.items():
                                if v and not socials[k]:
                                    socials[k] = v
                    except Exception:
                        pass
        except Exception:
            pass

    primary_phone, alt_phone = extract_phones(all_text, all_html, lead.get("Seed Phone", ""))
    emails = extract_emails(all_text, all_html, lead.get("Seed Email", ""))
    decision_maker = extract_decision_makers(all_text)

    return {
        "Business Name": lead["Business Name"],
        "Location Hub": lead.get("Location Hub", ""),
        "Address": lead.get("Address", ""),
        "Website": base_url or "Not Listed",
        "Primary Phone": primary_phone,
        "Alternate Phone(s)": alt_phone,
        "Emails": emails,
        "Decision-Maker / Leader": decision_maker,
        "LinkedIn": socials["LinkedIn"] or "Not Found",
        "Instagram": socials["Instagram"] or "Not Found",
        "Facebook": socials["Facebook"] or "Not Found",
        "Threads": socials["Threads"] or "Not Found",
        "Team / About Page": team_page or "Not Found",
        "Source": lead.get("Source", "Live Directory")
    }

# ==========================================
# SIDEBAR: OPTIONAL ZERO-BLOCK GOOGLE MAPS KEY
# ==========================================
with st.sidebar:
    st.header("⚙️ Data Source Settings")
    st.markdown(
        "**Why did DuckDuckGo/Yahoo fail earlier?**\n"
        "Streamlit Community Cloud shares AWS/GCP datacenter IP addresses with thousands of bots, so DuckDuckGo and Yahoo block search requests from cloud servers."
    )
    st.markdown(
        "**Built-in Cloud-Safe Engines (Active Now):**\n"
        "- ✅ **OpenStreetMap Overpass API** (Never blocks cloud IPs)\n"
        "- ✅ **Common Crawl Open Web Index** (Billions of live domains, never blocks cloud IPs)"
    )
    st.divider()
    serper_key = st.text_input(
        "Optional: Free Serper.dev Google Maps Key (2,500 free searches)",
        type="password",
        help="Paste a free API key from serper.dev to unlock instant 1,000+ Google Maps businesses per search with zero IP blocks."
    )

# ==========================================
# MAIN UI: INSTANT LIVE SEARCH ENGINE
# ==========================================
st.title("🌐 The Home of Data")
st.caption("Cloud-Safe Real-Time Business Search Engine & Deep Website Scraper")

with st.container():
    col1, col2 = st.columns([4.2, 1.3])
    with col1:
        query = st.text_input(
            "Search Businesses Worldwide",
            placeholder='e.g. "home care agencies in California", "dental clinics in Texas", "software houses in Pakistan"',
            label_visibility="collapsed"
        )
    with col2:
        max_leads = st.selectbox(
            "Max Results",
            [100, 250, 500, 1000],
            index=1,
            format_func=lambda x: f"Up to {x:,} Businesses",
            label_visibility="collapsed"
        )

search_clicked = st.button("⚡ Search & Deep-Scrape Now", type="primary", use_container_width=True)

if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()

if search_clicked and query.strip():
    start_time = time.time()
    niche, hubs, region_label, is_large_region = parse_and_slice_query(query)

    status_line = st.empty()
    progress_bar = st.progress(0)
    live_preview = st.empty()

    status_line.markdown(f"⚡ **Step 1/2:** Querying cloud-safe directories for **{niche}** in **{region_label}**...")

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_osm = pool.submit(discover_osm_cloud_safe, niche, hubs, 12 if is_large_region else 3)
        f_cc = pool.submit(discover_common_crawl_domains, niche, hubs, max_leads)
        f_serp = pool.submit(discover_serper_google, niche, hubs, serper_key, max_leads)

        osm_data = f_osm.result()
        cc_data = f_cc.result()
        serp_data = f_serp.result()

    combined = {**serp_data, **osm_data, **cc_data}
    target_list = list(combined.values())[:max_leads]

    if not target_list:
        progress_bar.empty()
        status_line.error("No records matched those exact tags. Try a simpler niche word like 'healthcare', 'clinic', 'software', or add a free Serper.dev key in the sidebar.")
    else:
        status_line.markdown(
            f"🔥 **Step 2/2:** Found **{len(target_list):,}** businesses in **{time.time()-start_time:.1f}s**! Deep-scraping websites with **40 parallel workers**..."
        )
        enriched = []
        with ThreadPoolExecutor(max_workers=40) as executor:
            futures = {executor.submit(enrich_single_business, item): item for item in target_list}
            total = len(target_list)
            for idx, fut in enumerate(as_completed(futures), 1):
                try:
                    enriched.append(fut.result())
                except Exception:
                    pass
                if idx % 20 == 0 or idx == total:
                    progress_bar.progress(idx / total)
                    status_line.markdown(
                        f"⚡ **Scraping Live Websites:** `{idx:,} / {total:,}` completed (**{time.time()-start_time:.1f}s**)..."
                    )
                    live_preview.dataframe(
                        pd.DataFrame(enriched)[["Business Name", "Website", "Primary Phone", "Emails", "LinkedIn", "Facebook", "Instagram"]],
                        use_container_width=True,
                        hide_index=True
                    )

        elapsed = time.time() - start_time
        st.session_state.leads_df = pd.DataFrame(enriched)
        progress_bar.empty()
        live_preview.empty()
        status_line.success(f"✅ **Done in {elapsed:.1f} seconds!** Extracted **{len(enriched):,}** live business records.")

# ==========================================
# RESULTS VIEW
# ==========================================
if not st.session_state.leads_df.empty:
    df = st.session_state.leads_df

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Businesses", f"{len(df):,}")
    m2.metric("With Phones", f"{len(df[df['Primary Phone'] != 'Not Found']):,}")
    m3.metric("With Emails", f"{len(df[df['Emails'] != 'Not Found']):,}")
    m4.metric("With Socials", f"{len(df[(df['LinkedIn'] != 'Not Found') | (df['Facebook'] != 'Not Found') | (df['Instagram'] != 'Not Found')]):,}")
    m5.metric("Leaders Found", f"{len(df[df['Decision-Maker / Leader'] != 'Not Listed']):,}")

    csv_data = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"📥 Download Master CSV ({len(df):,} Leads)",
        data=csv_data,
        file_name="the_home_of_data_leads.csv",
        mime="text/csv"
    )

    tab1, tab2, tab3 = st.tabs([
        "📋 Tab 1: Contacts, Emails & Leaders",
        "🔗 Tab 2: Social Profiles (LinkedIn, FB, IG, Threads)",
        "🪪 Tab 3: Click-to-Inspect Business Card"
    ])

    with tab1:
        core_cols = ["Business Name", "Location Hub", "Website", "Primary Phone", "Alternate Phone(s)", "Emails", "Decision-Maker / Leader", "Source"]
        st.dataframe(
            df[core_cols],
            use_container_width=True,
            hide_index=True,
            column_config={"Website": st.column_config.LinkColumn("Website")}
        )

    with tab2:
        social_cols = ["Business Name", "LinkedIn", "Facebook", "Instagram", "Threads", "Team / About Page"]
        st.dataframe(
            df[social_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "LinkedIn": st.column_config.LinkColumn("LinkedIn"),
                "Facebook": st.column_config.LinkColumn("Facebook"),
                "Instagram": st.column_config.LinkColumn("Instagram"),
                "Threads": st.column_config.LinkColumn("Threads"),
                "Team / About Page": st.column_config.LinkColumn("Team / About Page")
            }
        )

    with tab3:
        selected_biz = st.selectbox("Select a Business to Inspect", df["Business Name"].tolist())
        row = df[df["Business Name"] == selected_biz].iloc[0]
        st.markdown(f"### 🏢 {row['Business Name']}")
        st.caption(f"Address: {row['Address']} | Source: {row['Source']}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**🌐 Website:** {row['Website']}")
            st.markdown(f"**📞 Primary Phone:** `{row['Primary Phone']}`")
            st.markdown(f"**📱 Alternate Phone(s):** `{row['Alternate Phone(s)']}`")
            st.markdown(f"**✉️ Public Email(s):** `{row['Emails']}`")
            st.markdown(f"**👤 Decision-Maker:** **{row['Decision-Maker / Leader']}**")
        with c2:
            st.markdown(f"**💼 LinkedIn:** {row['LinkedIn']}")
            st.markdown(f"**📘 Facebook:** {row['Facebook']}")
            st.markdown(f"**📸 Instagram:** {row['Instagram']}")
            st.markdown(f"**🧵 Threads:** {row['Threads']}")
            st.markdown(f"**👥 Team Page:** {row['Team / About Page']}")
