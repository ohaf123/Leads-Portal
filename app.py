import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
from urllib.parse import urljoin, urlparse, parse_qs, unquote
import time

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="The Home of Data | Live B2B Search & Deep Scraper",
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
        "Ras Al Khaimah, UAE", "Fujairah, UAE", "Umm Al Quwain, UAE", "Dubai Marina, UAE", "Business Bay Dubai, UAE"
    ],
    "saudi arabia": [
        "Riyadh, Saudi Arabia", "Jeddah, Saudi Arabia", "Mecca, Saudi Arabia", "Medina, Saudi Arabia", "Dammam, Saudi Arabia",
        "Khobar, Saudi Arabia", "Tabuk, Saudi Arabia", "Buraidah, Saudi Arabia", "Abha, Saudi Arabia", "Jubail, Saudi Arabia"
    ],
    "qatar": [
        "Doha, Qatar", "Al Rayyan, Qatar", "Al Wakrah, Qatar", "Al Khor, Qatar", "Lusail, Qatar"
    ],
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

CITY_ZONES = ["", "Downtown", "North", "South", "East", "West", "Central", "Metro Area"]

NON_BUSINESS_DOMAINS = {
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com",
    "instagram.com", "twitter.com", "x.com", "threads.net", "youtube.com",
    "tiktok.com", "pinterest.com", "glassdoor.com", "indeed.com", "wikipedia.org",
    "reddit.com", "quora.com", "medium.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "microsoft.com", "apple.com", "amazon.com", "github.com"
}

DIRECTORY_DOMAINS = {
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
# SOURCE 1: OPENSTREETMAP + OPEN-METEO (BROAD + SMART FALLBACK)
# ==========================================
def discover_osm_leads(niche: str, hubs: list, max_hubs: int = 10):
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
                timeout=6
            ).json()
            if not geo_res.get("results"):
                return local_results
            lat = geo_res["results"][0]["latitude"]
            lon = geo_res["results"][0]["longitude"]

            overpass_query = f"""
            [out:json][timeout:14];
            (
              node(around:25000,{lat},{lon})["name"]["website"];
              way(around:25000,{lat},{lon})["name"]["website"];
              node(around:25000,{lat},{lon})["name"]["contact:website"];
              way(around:25000,{lat},{lon})["name"]["contact:website"];
            );
            out center 400;
            """
            ov_res = requests.post(
                "https://overpass-api.de/api/interpreter",
                data={"data": overpass_query},
                timeout=15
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
                if not domain or "." not in domain or any(b in domain for b in NON_BUSINESS_DOMAINS | DIRECTORY_DOMAINS):
                    continue

                local_results[domain] = {
                    "Business Name": name,
                    "Website": f"{parsed_w.scheme}://{parsed_w.netloc}",
                    "Domain": domain,
                    "Hub": hub,
                    "Source": "Live Map Directory",
                    "Seed Phone": tags.get("phone") or tags.get("contact:phone") or "",
                    "Seed Email": tags.get("email") or tags.get("contact:email") or "",
                    "Seed Facebook": tags.get("contact:facebook") or tags.get("facebook") or "",
                    "Seed Instagram": tags.get("contact:instagram") or tags.get("instagram") or "",
                    "Seed LinkedIn": tags.get("contact:linkedin") or tags.get("linkedin") or "",
                    "Snippet": ""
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
# SOURCE 2: DUAL-ENGINE WEB DISCOVERY (DDGS + DIRECT HTML SEARCH FALLBACK)
# ==========================================
def search_ddg_html_direct(query_str: str):
    """Direct HTML scraper fallback for DuckDuckGo when cloud IPs get blocked by the ddgs API wrapper."""
    hits = []
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query_str},
            headers=HEADERS,
            timeout=8
        )
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for res in soup.select(".result"):
                a = res.select_one("a.result__a")
                snip = res.select_one(".result__snippet")
                if not a:
                    continue
                raw_href = a.get("href", "")
                if "uddg=" in raw_href:
                    qs = parse_qs(urlparse(raw_href).query)
                    href = unquote(qs.get("uddg", [""])[0])
                else:
                    href = raw_href
                title = a.get_text(" ", strip=True)
                body = snip.get_text(" ", strip=True) if snip else ""
                if href.startswith("http"):
                    hits.append({"href": href, "title": title, "body": body})
    except Exception:
        pass
    return hits

def search_yahoo_html_direct(query_str: str):
    """Secondary search engine fallback (Yahoo Web Search HTML) for cloud IP resilience."""
    hits = []
    try:
        resp = requests.get(
            "https://search.yahoo.com/search",
            params={"p": query_str, "n": 30},
            headers=HEADERS,
            timeout=8
        )
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for item in soup.select("div.algo"):
                a = item.select_one("h3.title a") or item.select_one("a")
                snip = item.select_one("div.compText")
                if not a:
                    continue
                raw_href = a.get("href", "")
                if "RU=" in raw_href:
                    m = re.search(r"/RU=([^/]+)/", raw_href)
                    href = unquote(m.group(1)) if m else raw_href
                else:
                    href = raw_href
                title = a.get_text(" ", strip=True)
                body = snip.get_text(" ", strip=True) if snip else ""
                if href.startswith("http"):
                    hits.append({"href": href, "title": title, "body": body})
    except Exception:
        pass
    return hits

def discover_web_and_directories(niche: str, hubs: list, target_count: int = 1000):
    web_leads = {}
    directory_pages = []
    diag_counts = {"ddgs_api": 0, "ddg_html": 0, "yahoo_html": 0}

    query_templates = [
        "{niche} {hub}",
        "{niche} in {hub}",
        "{niche} {hub} contact email",
        "best {niche} {hub}"
    ]

    all_queries = []
    for tpl in query_templates:
        for hub in hubs:
            all_queries.append((hub, tpl.format(niche=niche, hub=hub)))

    max_queries = min(len(all_queries), 36 if target_count >= 500 else 20)

    def execute_resilient_search(hub_and_q):
        hub, q = hub_and_q
        hits = []
        # 1. Try ddgs library first
        try:
            with DDGS() as ddgs:
                api_hits = list(ddgs.text(q, max_results=25))
                if api_hits:
                    hits.extend(api_hits)
                    diag_counts["ddgs_api"] += len(api_hits)
        except Exception:
            pass

        # 2. If cloud IP was throttled by ddgs library, use direct DuckDuckGo HTML endpoint
        if not hits:
            html_hits = search_ddg_html_direct(q)
            if html_hits:
                hits.extend(html_hits)
                diag_counts["ddg_html"] += len(html_hits)

        # 3. Secondary fallback to Yahoo Search HTML if needed
        if not hits:
            y_hits = search_yahoo_html_direct(q)
            if y_hits:
                hits.extend(y_hits)
                diag_counts["yahoo_html"] += len(y_hits)

        return hub, hits

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(execute_resilient_search, item) for item in all_queries[:max_queries]]
        for future in as_completed(futures):
            if len(web_leads) >= target_count:
                break
            hub, results = future.result()
            for r in results:
                href = r.get("href", "")
                title = r.get("title", "")
                body = r.get("body", "")
                if not href.startswith("http"):
                    continue
                parsed = urlparse(href)
                domain = parsed.netloc.lower().replace("www.", "")
                if not domain or "." not in domain:
                    continue
                if any(b in domain for b in NON_BUSINESS_DOMAINS):
                    continue
                if any(domain.endswith(ext) for ext in [".gov", ".edu", ".mil"]):
                    continue

                if any(d in domain for d in DIRECTORY_DOMAINS):
                    if len(directory_pages) < 25:
                        directory_pages.append((hub, href))
                    continue

                clean_name = re.split(r"\s[|\-\–\—\:]\s", title)[0].strip()
                if len(clean_name) < 2 or len(clean_name) > 75:
                    clean_name = domain.split(".")[0].replace("-", " ").title()

                if domain not in web_leads:
                    web_leads[domain] = {
                        "Business Name": clean_name,
                        "Website": f"{parsed.scheme}://{parsed.netloc}",
                        "Domain": domain,
                        "Hub": hub,
                        "Source": "Live Search + Website",
                        "Seed Phone": "",
                        "Seed Email": "",
                        "Seed Facebook": "",
                        "Seed Instagram": "",
                        "Seed LinkedIn": "",
                        "Snippet": f"{title} {body}"
                    }

    # Harvest outbound official business websites listed inside public directories
    def scrape_directory_page(hub_and_url):
        hub, dir_url = hub_and_url
        extracted = {}
        try:
            resp = requests.get(dir_url, headers=HEADERS, timeout=4.5)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for a in soup.find_all("a", href=True):
                    link = a["href"].strip()
                    if not link.startswith("http"):
                        continue
                    p = urlparse(link)
                    dom = p.netloc.lower().replace("www.", "")
                    if not dom or "." not in dom:
                        continue
                    if any(bad in dom for bad in NON_BUSINESS_DOMAINS | DIRECTORY_DOMAINS):
                        continue
                    if any(dom.endswith(ext) for ext in [".gov", ".edu", ".mil"]):
                        continue
                    anchor_txt = a.get_text(" ", strip=True)
                    b_name = anchor_txt if 2 <= len(anchor_txt) <= 60 else dom.split(".")[0].replace("-", " ").title()
                    extracted[dom] = {
                        "Business Name": b_name,
                        "Website": f"{p.scheme}://{p.netloc}",
                        "Domain": dom,
                        "Hub": hub,
                        "Source": "Public Directory + Website",
                        "Seed Phone": "",
                        "Seed Email": "",
                        "Seed Facebook": "",
                        "Seed Instagram": "",
                        "Seed LinkedIn": "",
                        "Snippet": ""
                    }
        except Exception:
            pass
        return extracted

    if directory_pages and len(web_leads) < target_count:
        with ThreadPoolExecutor(max_workers=10) as ex:
            for fut in as_completed([ex.submit(scrape_directory_page, dp) for dp in directory_pages[:15]]):
                for dom, item in fut.result().items():
                    if dom not in web_leads:
                        web_leads[dom] = item

    return web_leads, diag_counts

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
# HIGH-SPEED PARALLEL DEEP WEBSITE SCRAPER (32 WORKERS)
# ==========================================
def enrich_single_business(lead: dict):
    base_url = lead["Website"]
    all_text = lead.get("Snippet", "")
    all_html = ""
    team_page = ""
    socials = {
        "LinkedIn": lead.get("Seed LinkedIn", ""),
        "Instagram": lead.get("Seed Instagram", ""),
        "Facebook": lead.get("Seed Facebook", ""),
        "Threads": ""
    }

    visited = set()

    try:
        resp = requests.get(base_url, headers=HEADERS, timeout=4.5)
        if resp.status_code == 200:
            visited.add(base_url.rstrip("/"))
            all_html += resp.text
            soup = BeautifulSoup(resp.text, "html.parser")
            all_text += " " + soup.get_text(" ", strip=True)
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

            for p in ["/contact", "/contact-us", "/about", "/about-us"]:
                guess = urljoin(base_url, p).rstrip("/")
                if guess not in visited and guess not in discovered_subpages:
                    discovered_subpages.append(guess)

            p_check, _ = extract_phones(all_text, all_html, lead.get("Seed Phone", ""))
            e_check = extract_emails(all_text, all_html, lead.get("Seed Email", ""))
            needs_more = (p_check == "Not Found") or (e_check == "Not Found") or (not socials["LinkedIn"] and not socials["Facebook"])

            if needs_more:
                for sub_url in discovered_subpages[:2]:
                    try:
                        sub_resp = requests.get(sub_url, headers=HEADERS, timeout=3.5)
                        if sub_resp.status_code == 200:
                            visited.add(sub_url)
                            all_html += " " + sub_resp.text
                            sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
                            all_text += " " + sub_soup.get_text(" ", strip=True)
                            sub_socials = extract_socials_from_html(sub_resp.text, sub_soup, socials)
                            for k, v in sub_socials.items():
                                if v and not socials[k]:
                                    socials[k] = v
                            if extract_emails(all_text, all_html) != "Not Found":
                                break
                    except Exception:
                        continue
    except Exception:
        pass

    primary_phone, alt_phone = extract_phones(all_text, all_html, lead.get("Seed Phone", ""))
    emails = extract_emails(all_text, all_html, lead.get("Seed Email", ""))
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
        "Team / About Page": team_page or "Not Found",
        "Data Source": lead.get("Source", "Live Website")
    }

# ==========================================
# SEARCH ENGINE UI: INSTANT LIVE B2B SCRAPER
# ==========================================
st.title("🌐 The Home of Data")
st.caption("Real-Time Business Search Engine & Deep Website Scraper — Live Public Data in Seconds")

with st.container():
    col1, col2 = st.columns([4.2, 1.3])
    with col1:
        query = st.text_input(
            "Search Businesses Worldwide",
            placeholder='Search anything: e.g. "home care agencies in California", "software houses in Lahore", "dental clinics in Dubai"',
            label_visibility="collapsed"
        )
    with col2:
        max_leads = st.selectbox(
            "Max Results",
            [100, 250, 500, 1000, 1500],
            index=2,
            format_func=lambda x: f"Up to {x:,} Businesses",
            label_visibility="collapsed"
        )

search_clicked = st.button("🔍 Search & Scrape Live Business Data", type="primary", use_container_width=True)

if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()
if "last_elapsed" not in st.session_state:
    st.session_state.last_elapsed = 0.0

if search_clicked and query.strip():
    start_time = time.time()
    niche, hubs, region_label, is_large_region = parse_and_slice_query(query)
    mode_tag = "State/Country Multi-Hub Slicer" if is_large_region else "City Sub-Zone Expander"

    st.info(f"⚡ **{mode_tag} ({region_label}):** Scanning **{niche}** across **{len(hubs)} hubs/zones** in real time...")

    status_line = st.empty()
    progress_bar = st.progress(0)
    live_table_placeholder = st.empty()

    status_line.markdown("⏳ **Step 1/2:** Querying Map Directories + Multi-Engine Web Discovery (DDG API, DDG HTML, Yahoo HTML)...")

    with ThreadPoolExecutor(max_workers=2) as discovery_pool:
        fut_osm = discovery_pool.submit(discover_osm_leads, niche, hubs, 10 if is_large_region else 4)
        fut_web = discovery_pool.submit(discover_web_and_directories, niche, hubs, max_leads)
        osm_results = fut_osm.result()
        web_results, diag_counts = fut_web.result()

    combined = {**osm_results, **web_results}
    target_list = list(combined.values())[:max_leads]

    if not target_list:
        progress_bar.empty()
        status_line.empty()
        st.error(
            f"0 domains returned across all engines (Map: {len(osm_results)}, DDG API: {diag_counts['ddgs_api']}, DDG HTML: {diag_counts['ddg_html']}, Yahoo HTML: {diag_counts['yahoo_html']}). "
            "Streamlit Cloud's shared IP may have temporarily rate-limited search engines—wait 30 seconds or try a broader keyword."
        )
    else:
        status_line.markdown(
            f"🔥 **Step 2/2:** Discovered **{len(target_list):,}** websites (Map: {len(osm_results)}, Web: {len(web_results)}). Deep-scraping across **32 parallel workers**..."
        )
        enriched_records = []

        with ThreadPoolExecutor(max_workers=32) as executor:
            futures = {executor.submit(enrich_single_business, item): item for item in target_list}
            total = len(target_list)
            for idx, future in enumerate(as_completed(futures), 1):
                try:
                    enriched_records.append(future.result())
                except Exception:
                    pass

                if idx % 15 == 0 or idx == total:
                    progress_bar.progress(idx / total)
                    elapsed_now = time.time() - start_time
                    status_line.markdown(
                        f"⚡ **Live Scraping in Progress:** `{idx:,} / {total:,}` websites scraped in **{elapsed_now:.1f}s**..."
                    )
                    preview_df = pd.DataFrame(enriched_records)
                    live_table_placeholder.dataframe(
                        preview_df[["Business Name", "Website", "Primary Phone", "Emails", "LinkedIn", "Facebook", "Instagram"]],
                        use_container_width=True,
                        hide_index=True
                    )

        total_elapsed = time.time() - start_time
        st.session_state.last_elapsed = total_elapsed
        st.session_state.leads_df = pd.DataFrame(enriched_records)

        progress_bar.empty()
        live_table_placeholder.empty()
        status_line.success(f"✅ **Live Scrape Complete:** Extracted **{len(enriched_records):,}** updated business records in **{total_elapsed:.1f} seconds**!")

# ==========================================
# FULL SEARCH ENGINE RESULTS VIEW (3 TABS + CSV)
# ==========================================
if not st.session_state.leads_df.empty:
    df = st.session_state.leads_df

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Live Businesses", f"{len(df):,}")
    m2.metric("With Phones", f"{len(df[df['Primary Phone'] != 'Not Found']):,}")
    m3.metric("With Emails", f"{len(df[df['Emails'] != 'Not Found']):,}")
    m4.metric("With Social Profiles", f"{len(df[(df['LinkedIn'] != 'Not Found') | (df['Facebook'] != 'Not Found') | (df['Instagram'] != 'Not Found')]):,}")
    m5.metric("Leaders / Owners", f"{len(df[df['Decision-Maker / Leader'] != 'Not Listed']):,}")

    filter_col1, filter_col2 = st.columns([3, 1])
    with filter_col1:
        sub_filter = st.text_input("🔎 Filter extracted results by keyword, city, email, or phone:", placeholder="Type to filter live results...")
    with filter_col2:
        only_with_contact = st.checkbox("Only show leads with Phone or Email", value=False)

    filtered_df = df.copy()
    if sub_filter.strip():
        mask = filtered_df.apply(lambda row: sub_filter.lower() in " ".join(row.astype(str)).lower(), axis=1)
        filtered_df = filtered_df[mask]
    if only_with_contact:
        filtered_df = filtered_df[(filtered_df["Primary Phone"] != "Not Found") | (filtered_df["Emails"] != "Not Found")]

    csv_data = filtered_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"📥 Download Live Scraped CSV ({len(filtered_df):,} Records)",
        data=csv_data,
        file_name="the_home_of_data_live_leads.csv",
        mime="text/csv"
    )

    tab1, tab2, tab3 = st.tabs([
        "📋 Tab 1: Contacts, Emails & Decision-Makers",
        "🔗 Tab 2: Social Profiles (LinkedIn, Facebook, Instagram, Threads)",
        "🪪 Tab 3: Click-to-Inspect Full Business Profile"
    ])

    with tab1:
        core_cols = ["Business Name", "Location Hub", "Website", "Primary Phone", "Alternate Phone(s)", "Emails", "Decision-Maker / Leader", "Data Source"]
        st.dataframe(
            filtered_df[core_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Website": st.column_config.LinkColumn("Website")
            }
        )

    with tab2:
        social_cols = ["Business Name", "LinkedIn", "Facebook", "Instagram", "Threads", "Team / About Page"]
        st.dataframe(
            filtered_df[social_cols],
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
        if not filtered_df.empty:
            selected_biz = st.selectbox("Select a Business to Inspect", filtered_df["Business Name"].tolist())
            row = filtered_df[filtered_df["Business Name"] == selected_biz].iloc[0]

            st.markdown(f"### 🏢 {row['Business Name']}")
            st.caption(f"Hub: {row['Location Hub']} | Source: {row['Data Source']}")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**🌐 Website:** {row['Website']}")
                st.markdown(f"**📞 Primary Phone:** `{row['Primary Phone']}`")
                st.markdown(f"**📱 Alternate Phone(s):** `{row['Alternate Phone(s)']}`")
                st.markdown(f"**✉️ Public Email(s):** `{row['Emails']}`")
                st.markdown(f"**👤 Decision-Maker / Leader:** **{row['Decision-Maker / Leader']}**")
            with c2:
                st.markdown(f"**💼 LinkedIn:** {row['LinkedIn']}")
                st.markdown(f"**📘 Facebook:** {row['Facebook']}")
                st.markdown(f"**📸 Instagram:** {row['Instagram']}")
                st.markdown(f"**🧵 Threads:** {row['Threads']}")
                st.markdown(f"**👥 Team / About Page:** {row['Team / About Page']}")
