"""The Home of Data: B2B Lead Intelligence Portal (single-file Streamlit app)."""
import hmac
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup
from ddgs import DDGS

st.set_page_config(page_title="The Home of Data", page_icon="🗂️", layout="wide")


def secret(key, default):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default


# ---------- CONFIG (Streamlit Secrets override these) ----------
ADMIN_USER = secret("ADMIN_USER", "admin")
ADMIN_PASS = secret("ADMIN_PASS", "ChangeMe123!")
DEFAULT_WEBHOOK = secret("WEBHOOK_URL", "")
UA = {"User-Agent": "Mozilla/5.0 (compatible; HomeOfData/1.0)"}

# ---------- REGIONS: name -> (country code, hub cities) ----------
COUNTRIES = {
    "usa": ("US", "New York,Los Angeles,Chicago,Houston,Phoenix,Dallas,Atlanta,Miami,Seattle,Denver"),
    "uk": ("GB", "London,Manchester,Birmingham,Leeds,Glasgow,Bristol,Liverpool"),
    "canada": ("CA", "Toronto,Montreal,Vancouver,Calgary,Ottawa,Edmonton"),
    "australia": ("AU", "Sydney,Melbourne,Brisbane,Perth,Adelaide"),
    "india": ("IN", "Mumbai,Delhi,Bengaluru,Hyderabad,Chennai,Pune"),
    "pakistan": ("PK", "Karachi,Lahore,Islamabad,Rawalpindi,Faisalabad,Multan,Peshawar,Sialkot"),
    "uae": ("AE", "Dubai,Abu Dhabi,Sharjah,Ajman,Al Ain"),
    "saudi arabia": ("SA", "Riyadh,Jeddah,Dammam,Mecca,Medina,Khobar"),
    "qatar": ("QA", "Doha,Al Rayyan,Al Wakrah,Lusail"),
    "germany": ("DE", "Berlin,Hamburg,Munich,Cologne,Frankfurt,Stuttgart"),
    "france": ("FR", "Paris,Lyon,Marseille,Toulouse,Lille,Nice"),
    "turkey": ("TR", "Istanbul,Ankara,Izmir,Bursa,Antalya"),
    "singapore": ("SG", "Singapore"),
    "japan": ("JP", "Tokyo,Osaka,Yokohama,Nagoya,Fukuoka"),
    "south africa": ("ZA", "Johannesburg,Cape Town,Durban,Pretoria"),
    "brazil": ("BR", "Sao Paulo,Rio de Janeiro,Brasilia,Curitiba,Belo Horizonte"),
    "mexico": ("MX", "Mexico City,Guadalajara,Monterrey,Puebla,Tijuana"),
    "italy": ("IT", "Rome,Milan,Naples,Turin,Bologna"),
    "spain": ("ES", "Madrid,Barcelona,Valencia,Seville,Malaga"),
    "netherlands": ("NL", "Amsterdam,Rotterdam,The Hague,Utrecht,Eindhoven"),
    "ireland": ("IE", "Dublin,Cork,Galway,Limerick"),
    "new zealand": ("NZ", "Auckland,Wellington,Christchurch,Hamilton"),
    "malaysia": ("MY", "Kuala Lumpur,George Town,Johor Bahru,Ipoh"),
    "indonesia": ("ID", "Jakarta,Surabaya,Bandung,Medan"),
    "philippines": ("PH", "Manila,Cebu,Davao,Makati"),
    "egypt": ("EG", "Cairo,Alexandria,Giza"),
    "nigeria": ("NG", "Lagos,Abuja,Port Harcourt,Ibadan"),
    "kenya": ("KE", "Nairobi,Mombasa,Kisumu"),
    "bangladesh": ("BD", "Dhaka,Chittagong,Sylhet"),
    "oman": ("OM", "Muscat,Salalah,Sohar"),
    "kuwait": ("KW", "Kuwait City,Hawalli,Salmiya"),
    "bahrain": ("BH", "Manama,Riffa,Muharraq"),
    "switzerland": ("CH", "Zurich,Geneva,Basel,Bern"),
    "sweden": ("SE", "Stockholm,Gothenburg,Malmo"),
    "poland": ("PL", "Warsaw,Krakow,Wroclaw,Gdansk"),
}
STATES = {
    "texas": "Houston,Dallas,Austin,San Antonio,Fort Worth,El Paso,Plano",
    "california": "Los Angeles,San Diego,San Jose,San Francisco,Sacramento,Fresno,Irvine",
    "florida": "Miami,Orlando,Tampa,Jacksonville,Fort Lauderdale,Tallahassee",
    "new york": "New York,Buffalo,Rochester,Albany,Syracuse,Yonkers",
    "illinois": "Chicago,Aurora,Naperville,Rockford,Springfield",
    "georgia": "Atlanta,Augusta,Savannah,Columbus,Macon",
    "ohio": "Columbus,Cleveland,Cincinnati,Toledo,Dayton",
    "arizona": "Phoenix,Tucson,Mesa,Scottsdale,Chandler",
    "washington": "Seattle,Spokane,Tacoma,Vancouver,Bellevue",
    "pennsylvania": "Philadelphia,Pittsburgh,Allentown,Harrisburg",
    "north carolina": "Charlotte,Raleigh,Greensboro,Durham",
    "michigan": "Detroit,Grand Rapids,Ann Arbor,Lansing",
    "colorado": "Denver,Colorado Springs,Aurora,Boulder",
    "new jersey": "Newark,Jersey City,Paterson,Edison",
    "virginia": "Virginia Beach,Richmond,Arlington,Norfolk",
    "massachusetts": "Boston,Worcester,Springfield,Cambridge",
}
ALIASES = {"united states": "usa", "us": "usa", "united kingdom": "uk", "england": "uk",
           "united arab emirates": "uae", "ksa": "saudi arabia"}
OSM_TAGS = {
    "dent": ['"amenity"="dentist"', '"healthcare"="dentist"'],
    "home care": ['"name"~"home ?(health ?)?care",i'],
    "software": ['"office"="it"', '"office"="software"'],
    "clinic": ['"amenity"="clinic"'], "pharmac": ['"amenity"="pharmacy"'],
    "restaurant": ['"amenity"="restaurant"'], "hotel": ['"tourism"="hotel"'],
    "law": ['"office"="lawyer"'], "real estate": ['"office"="estate_agent"'],
    "account": ['"office"="accountant"'], "gym": ['"leisure"="fitness_centre"'],
    "school": ['"amenity"="school"'], "salon": ['"shop"="hairdresser"', '"shop"="beauty"'],
    "plumb": ['"craft"="plumber"'], "electric": ['"craft"="electrician"'],
}
BLOCKED = ("yelp yellowpages zoominfo apollo.io lusha clutch.co goodfirms sortlist upwork fiverr "
           "indeed glassdoor facebook linkedin instagram threads twitter x.com youtube wikipedia "
           "reddit quora tripadvisor crunchbase bbb.org mapquest foursquare justdial indiamart "
           "thumbtack angi.com manta.com rocketreach signalhire dnb.com expertise.com care.com "
           "healthgrades zocdoc pinterest tiktok medium.com google. bing. amazon.").split()
SOCIALS = {"LinkedIn": "linkedin.com", "Instagram": "instagram.com",
           "Facebook": "facebook.com", "Threads": "threads."}
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?<![\w.])\+?\(?\d[\d \t().\-]{6,18}\d(?![\w])")
ROLE = r"(?i:co-?founder|founder|owner|chief executive officer|ceo|(?<!vice )president|managing director)"
NAME = r"[A-Z][a-z'\-]+(?: [A-Z]\.)?(?: [A-Z][a-z'\-]+){1,2}"
NOT_NAMES = set("our the about contact team read meet home care services us message from company "
                "business new your learn more and of founder owner president director".split())
SEARCH_ERRORS = []
SEARCH_GATE = threading.Semaphore(2)  # keeps DuckDuckGo from rate-limiting us


# ---------- HELPERS ----------
def ddg(query, n=10):
    for attempt in range(2):
        if sum(e.startswith(("Timeout", "Ratelimit")) for e in SEARCH_ERRORS) >= 4:
            return []
        try:
            with SEARCH_GATE:
                return list(DDGS().text(query, max_results=n))
        except Exception as e:
            SEARCH_ERRORS.append(f"{type(e).__name__}: {e}"[:200])
            time.sleep(1.5 * (attempt + 1))
    return []


def domain(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


def blocked(url):
    d = domain(url)
    return any(d == b or d.startswith(b if b.endswith(".") else b + ".") or d.endswith("." + b)
               or ("." + b) in d for b in BLOCKED)


def valid_phone(s):
    d = re.sub(r"\D", "", s)
    if not 8 <= len(d) <= 15 or len(set(d)) < 3:
        return False
    if any(x in d for x in ("123456", "9999999", "0000000")):
        return False
    return not re.search(r"(19|20)\d\d[-./ ]\d\d?[-./ ]\d\d?|\d\d?[-./]\d\d?[-./](19|20)\d\d|"
                         r"^(19|20)\d\d\s*-\s*(19|20)\d\d$", s)


def phones_from(soup, text):
    found = [a["href"][4:].replace("%20", " ") for a in soup.select('a[href^="tel:"]')]
    found += [p for p in PHONE_RE.findall(text) if p.startswith(("+", "(", "0"))
              or re.fullmatch(r"\d{3}[-. ]\d{3}[-. ]\d{4}", p)]
    return [p.strip() for p in found if valid_phone(p.strip())]


def emails_from(raw):
    out = []
    for e in EMAIL_RE.findall(raw):
        e = e.lower().strip(".")
        local, host = e.split("@", 1)
        if (not e.endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".js", ".css"))
                and not re.search(r"sentry|wixpress|example\.|yourdomain|domain\.com", host)
                and not re.fullmatch(r"[a-f0-9]{16,}", local)):
            out.append(e)
    return out


def people_from(text):
    out = []
    sep = r"[ \t]*[,|:\-–—\n][ \t]*"
    for pattern, name_first in ((rf"({NAME}){sep}({ROLE})\b", True), (rf"\b({ROLE}){sep}({NAME})", False)):
        for a, b in re.findall(pattern, text):
            name, role = (a, b) if name_first else (b, a)
            if not NOT_NAMES & set(name.lower().split()):
                out.append(f"{name} ({role.title()})")
    return out


def uniq(items, key=lambda x: x.lower()):
    seen = {}
    for item in items:
        seen.setdefault(key(item), item)
    return list(seen.values())


def fetch(url):
    try:
        r = requests.get(url, headers=UA, timeout=5)
        if r.ok and "html" in r.headers.get("content-type", ""):
            return r.text[:800_000], r.url
    except requests.RequestException:
        pass
    return None, url


# ---------- DISCOVERY ----------
def parse_query(q):
    low = q.lower().strip()
    places = sorted([*COUNTRIES, *STATES, *ALIASES], key=len, reverse=True)
    m = re.match(r"(.+?)\s+(?:in|near)\s+(.+)", low)
    niche, loc = (m.group(1), m.group(2)) if m else (low, "")
    if not loc:
        for p in places:
            if low.endswith(" " + p):
                niche, loc = low[: -len(p)].strip(), p
                break
    loc = ALIASES.get(loc, loc)
    if loc in STATES:
        return niche, loc.title(), "US", STATES[loc].split(",")
    if loc in COUNTRIES:
        cc, cities = COUNTRIES[loc]
        return niche, loc.upper() if len(loc) < 4 else loc.title(), cc, cities.split(",")
    return niche, "", "", [loc.title()] if loc else [""]


def geocode(city, cc, region):
    params = {"name": city, "count": 10, **({"countryCode": cc} if cc else {})}
    try:
        res = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                           params=params, timeout=10).json().get("results", [])
    except (requests.RequestException, ValueError):
        return None
    if region.lower() in STATES:
        res = [r for r in res if r.get("admin1") == region]
    return (res[0]["latitude"], res[0]["longitude"]) if res else None


def osm_search(niche, region, cc, cities, limit):
    points = [p for p in (geocode(c, cc, region) for c in cities if c) if p]
    if not points:
        return []
    safe = re.sub(r"[^a-z0-9 ]", "", niche).rstrip("s")
    tags = next((v for k, v in OSM_TAGS.items() if re.search(rf"\b{k}", niche)), [f'"name"~"{safe}",i'])
    body = "".join(f"nwr[{t}](around:15000,{la},{lo});" for t in tags for la, lo in points)
    data = {"data": f"[out:json][timeout:18];({body});out tags {limit};"}
    elements = None
    for server in ("https://overpass-api.de/api/interpreter",
                   "https://overpass.private.coffee/api/interpreter"):
        try:
            elements = requests.post(server, data=data, headers=UA, timeout=20).json()["elements"]
            break
        except (requests.RequestException, ValueError, KeyError):
            continue
    if elements is None:
        st.warning("OpenStreetMap is busy right now, so its map listings are missing from this run.")
        return []
    out = []
    for e in elements:
        t = e.get("tags", {})
        site = t.get("website") or t.get("contact:website") or ""
        if site and not site.startswith("http"):
            site = "https://" + site
        if t.get("name"):
            out.append({"name": t["name"], "url": site, "city": t.get("addr:city", region),
                        "phone": t.get("phone") or t.get("contact:phone") or "",
                        "email": t.get("email") or t.get("contact:email") or "", "source": "OpenStreetMap"})
    return out


def web_search(niche, region, cities):
    queries = [(q, c) for c in cities for q in (
        f"{niche} in {c} {region}", f"{niche} {c} {region} contact us", f"{niche} company {c} official website")]
    out = []
    stems = [w.rstrip("s")[:6] for w in niche.split() if w not in ("agencies", "agency", "companies", "company", "services")]
    with ThreadPoolExecutor(3) as pool:
        jobs = {pool.submit(ddg, q, 15): c for q, c in queries}
        for job in as_completed(jobs):
            for hit in job.result():
                url, title = hit.get("href", ""), hit.get("title", "")
                if any(x in (title + hit.get("body", "")).lower() for x in stems) and url.startswith("http") and not blocked(url) and not re.match(r"(?i)(the )?(top|best|\d+)\b", title):
                    root = f"{urlparse(url).scheme}://{urlparse(url).netloc}/"
                    out.append({"name": "", "title": title, "url": root, "city": jobs[job],
                                "phone": "", "email": "", "source": "Web search"})
    return out


# ---------- US HEALTHCARE REGISTRY (official CMS NPPES API) ----------
STATE_CODES = dict(zip(STATES, "TX CA FL NY IL GA OH AZ WA PA NC MI CO NJ VA MA".split()))
TAXONOMY = {"home care": ["Home Health", "In Home Supportive Care"], "home health": ["Home Health"],
            "hospice": ["Hospice"], "dent": ["Dentist"], "pharmac": ["Pharmacy"], "clinic": ["Clinic/Center"],
            "nursing": ["Skilled Nursing Facility"], "chiro": ["Chiropractor"]}


def npi_search(niche, region, cc, cities, limit):
    terms = next((v for k, v in TAXONOMY.items() if k in niche), None)
    if cc != "US" or not terms:
        return []
    state = STATE_CODES.get(region.lower())
    places = [{"state": state}] if state else [{"city": c} for c in cities]
    out = []
    for term in terms:
        for place in places:
            for skip in range(0, 1200, 200):
                if len(out) >= limit:
                    return out
                try:
                    res = requests.get("https://npiregistry.cms.hhs.gov/api/", timeout=15, params={
                        "version": "2.1", "enumeration_type": "NPI-2", "taxonomy_description": term,
                        "limit": 200, "skip": skip, **place}).json().get("results", [])
                except (requests.RequestException, ValueError):
                    break
                for r in res:
                    b = r.get("basic", {})
                    loc = next((a for a in r.get("addresses", []) if a.get("address_purpose") == "LOCATION"), {})
                    person = f"{b.get('authorized_official_first_name', '')} {b.get('authorized_official_last_name', '')}".title().strip()
                    title = b.get("authorized_official_title_or_position", "").title()
                    phones = [loc.get("telephone_number", ""), b.get("authorized_official_telephone_number", "")]
                    out.append({"name": b.get("organization_name", "").title(), "url": "", "email": "",
                                "city": loc.get("city", "").title(), "phone": ";".join(filter(None, phones)),
                                "person": f"{person} ({title or 'Authorized Official'}, NPI registry)" if person else "",
                                "source": "US NPI Registry"})
                if len(res) < 200:
                    break
    return out


# ---------- MATCHING: blank is better than wrong ----------
GENERIC = set("the and of for llc inc corp ltd company group services service agency agencies home care "
              "health healthcare clinic center medical dental solutions associates".split())


def squash(text):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(llc|inc|corp|ltd)\b", "", text.lower()))


def distinct(name, niche, city):
    words = re.findall(r"[a-z0-9]+", name.lower())
    return [w for w in words if len(w) > 2 and w not in GENERIC and w not in niche
            and w not in city.lower()] or [squash(name)]


def own_profile(link, tokens):
    parts = [x for x in urlparse(link).path.split("/") if x]
    if "linkedin" in domain(link):
        parts = parts[1:] if parts[:1] == ["company"] else []
    if not parts or parts[0].lower() in ("p", "pages", "sharer", "sharer.php", "share", "explore", "reel", "tr", "profile.php", "groups"):
        return False
    return any(t in squash(parts[0]) for t in tokens)


def find_website(name, city, phone, tokens):
    slug = squash(name)
    guess = [f"https://{slug}.com/"] if len(slug) >= 8 else []

    def candidates():
        yield from guess
        for hit in ddg(f'"{name}" {city}', 6):
            yield hit.get("href", "")

    for url in candidates():
        if not url.startswith("http") or blocked(url) or not any(t in squash(domain(url)) for t in tokens):
            continue
        root = f"{urlparse(url).scheme}://{urlparse(url).netloc}/"
        html, final = fetch(root)
        if not html:
            continue
        text = BeautifulSoup(html, "html.parser").get_text(" ")
        tail = re.sub(r"\D", "", phone.split(";")[0])[-10:]
        if (tail and tail in re.sub(r"\D", "", text)) or (squash(name) in squash(text) and city.lower() in text.lower()):
            return final
    return ""


# ---------- ENRICHMENT ----------
def enrich(lead, deep, niche):
    name, url = lead["name"], lead["url"]
    phones = [p.strip() for p in lead["phone"].split(";") if p.strip() and valid_phone(p)]
    emails, people, social, team = emails_from(lead["email"]), [], {}, ""
    if lead.get("person"):
        people.append(lead["person"])
    if deep and not url and name:
        url = find_website(name, lead["city"], lead["phone"], distinct(name, niche, lead["city"]))
    html, final = fetch(url) if url else (None, url)
    pages = [(html, final)] if html else []
    if html:
        soup = BeautifulSoup(html, "html.parser")
        og = soup.find("meta", property="og:site_name")
        name = name or (og.get("content", "").strip() if og else "")
        links = {}
        for a in soup.find_all("a", href=True):
            link = urljoin(final, a["href"])
            label = (link + " " + a.get_text()).lower()
            for kind in ("contact", "about", "team", "leadership"):
                if kind in label and domain(link) == domain(final):
                    links.setdefault(kind, link)
        team = links.get("team") or links.get("leadership", "")
        pages += [fetch(u) for u in uniq(links.values())]
    for page, page_url in pages:
        if not page:
            continue
        soup = BeautifulSoup(page, "html.parser")
        for a in soup.find_all("a", href=True):
            for label, host in SOCIALS.items():
                if host in a["href"] and not re.search(r"share|intent|/p/|/posts/", a["href"]):
                    social.setdefault(label, a["href"])
        mailtos = " ".join(a["href"][7:].split("?")[0] for a in soup.select('a[href^="mailto:"]'))
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        text = soup.get_text("\n", strip=True)
        phones += phones_from(soup, text)
        emails += emails_from(mailtos + " " + text)
        people += people_from(text)
    name = name or re.split(r"\s[|\-–—:]\s|: ", lead.get("title", ""))[0].strip() or domain(url)
    tokens = distinct(name, niche, lead["city"])
    if url:
        tokens.append(squash(domain(url).split(".")[0]))
    social = {k: v for k, v in social.items() if own_profile(v, tokens)}

    if deep:
        for hit in ddg(f'site:linkedin.com/in "{name}" (founder OR CEO OR owner)', 5):
            title, blob = hit.get("title", ""), hit.get("title", "") + " " + hit.get("body", "")
            role = re.search(ROLE, blob)
            if "linkedin.com/in/" in hit.get("href", "") and squash(name) in squash(blob) and role:
                person = re.split(r"\s[\-–|]\s", title)[0].strip()
                people.append(f"{person} ({role.group().title()}, LinkedIn: verify)")
                break
        if len(social) < 2:
            for hit in ddg(f'"{name}" {lead["city"]} facebook instagram linkedin', 10):
                link = hit.get("href", "")
                blob = (hit.get("title", "") + " " + hit.get("body", "")).lower()
                for label, host in SOCIALS.items():
                    if host in domain(link) and own_profile(link, tokens) and lead["city"].lower() in blob:
                        social.setdefault(label, link)

    phones = uniq(phones, key=lambda p: re.sub(r"\D", "", p)[-10:])
    emails = uniq(emails)
    key = domain(url) if url else re.sub(r"\W", "", (name + lead["city"]).lower())
    return {"Key": key, "Business Name": name, "Website": url, "City": lead["city"],
            "Primary Phone": phones[0] if phones else "", "Alternate Phones": ", ".join(phones[1:4]),
            "Emails": ", ".join(emails[:4]), "Decision Makers": "; ".join(uniq(people)[:3]),
            **{label: social.get(label, "") for label in SOCIALS},
            "Team Page": team, "Source": lead["source"]}


def run_search(query, max_cities, max_leads, lookups):
    niche, region, cc, cities = parse_query(query)
    cities = cities[:max_cities]
    bar = st.progress(0.05, "Searching OpenStreetMap and the web")
    npi = npi_search(niche, region, cc, cities, max_leads)
    osm = osm_search(niche, region, cc, cities, max_leads)
    web = web_search(niche, region, cities)
    st.caption(f"Found {len(npi)} in the US registry, {len(osm)} listings on OpenStreetMap and {len(web)} on web search.")
    if not web and SEARCH_ERRORS:
        st.error(f"Web search is unavailable, so some websites and social profiles will be blank. Details: {SEARCH_ERRORS[-1]}")
    raw = npi + osm + web
    found = {}
    for lead in raw:
        key = domain(lead["url"]) if lead["url"] else lead["name"].lower() + lead["phone"]
        if not (lead["url"] and blocked(lead["url"])):
            found.setdefault(key, lead)
    batch, rows = list(found.values())[:max_leads], []
    with ThreadPoolExecutor(12) as pool:
        jobs = [pool.submit(enrich, lead, n < lookups, niche) for n, lead in enumerate(batch)]
        for i, job in enumerate(as_completed(jobs), 1):
            try:
                rows.append(job.result())
            except Exception:
                pass  # one broken website must not stop the run
            bar.progress(i / len(jobs), f"Enriched {i} of {len(jobs)} businesses")
    bar.empty()
    return rows


# ---------- INSTANT SEARCH (stored Texas data) ----------
DATA_FILE = Path(__file__).with_name("businesses.parquet")
SYNONYMS = {"home care": ["home care", "homecare", "home health"], "dent": ["dent"],
            "software": ["software", "information technology"], "law": ["lawyer", "law firm", "attorney"],
            "real estate": ["real estate", "realtor"], "plumb": ["plumb"]}


@st.cache_data
def load_data(modified):
    df = pd.read_parquet(DATA_FILE).fillna("")
    df["search"] = (df["name"] + " " + df["category"].str.replace("_", " ")).str.lower()
    return df


def local_search(query, limit):
    """Returns None when the stored data does not cover the query."""
    niche, region, cc, cities = parse_query(query)
    if not DATA_FILE.exists():
        return None
    df = load_data(DATA_FILE.stat().st_mtime)
    if region != "Texas":
        city = cities[0].split(",")[0].strip().lower()
        if region or not (df["city"].str.lower() == city).any():
            return None
        df = df[df["city"].str.lower() == city]
    base = re.sub(r"\b(agencies|agency|companies|company|services|centers?)\b", "", niche).strip()
    terms = next((v for k, v in SYNONYMS.items() if re.search(rf"\b{k}", base)), [base.rstrip("s")])
    hits = df[df["search"].str.contains("|".join(map(re.escape, terms)), regex=True)]
    hits = hits.sort_values("email", ascending=False)
    st.caption(f"{len(hits):,} matches in stored data. Showing up to {limit:,}. "
               "© Overture Maps Foundation, overturemaps.org")
    rows = []
    for r in hits.head(limit).to_dict("records"):
        links = {label: next((u for u in r["socials"].split() if host in domain(u)), "")
                 for label, host in SOCIALS.items()}
        rows.append({"Key": r["id"], "Business Name": r["name"], "Website": r["website"], "City": r["city"],
                     "Primary Phone": r["phone"], "Alternate Phones": r["alt_phones"], "Emails": r["email"],
                     "Decision Makers": "", **links, "Team Page": "", "Source": "Overture Maps"})
    return rows


def site_emails(url):
    found = []
    for page in (url, urljoin(url, "/contact"), urljoin(url, "/about")):
        html, _ = fetch(page)
        if html:
            found += emails_from(html)
    return ", ".join(uniq(found)[:3])


def sync_sheet(url, rows):
    try:
        r = requests.post(url, json={"leads": rows}, timeout=60)
        r.raise_for_status()
        return True, f"✅ {r.json()['added']} new leads synced to Google Sheets"
    except (requests.RequestException, ValueError, KeyError):
        return False, "Sheet sync failed. Check the /exec URL and that access is set to Anyone."


# ---------- LOGIN ----------
if not st.session_state.get("auth"):
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.title("🗂️ The Home of Data")
        with st.form("login"):
            user = st.text_input("Username")
            pwd = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", use_container_width=True):
                ok_user = hmac.compare_digest(user.encode(), str(ADMIN_USER).encode())
                ok_pwd = hmac.compare_digest(pwd.encode(), str(ADMIN_PASS).encode())
                if ok_user and ok_pwd:
                    st.session_state.auth = True
                    st.rerun()
                st.error("Wrong username or password.")
    st.stop()

# ---------- SIDEBAR ----------
APPS_SCRIPT = """function doPost(e) {
  const lock = LockService.getScriptLock(); lock.waitLock(30000);
  const sh = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
  const leads = JSON.parse(e.postData.contents).leads;
  const heads = Object.keys(leads[0]);
  if (sh.getLastRow() === 0) sh.appendRow(heads);
  const seen = new Set(sh.getDataRange().getValues().slice(1).map(r => r[0]));
  const rows = leads.filter(l => !seen.has(l.Key) && seen.add(l.Key))
                    .map(l => heads.map(h => "'" + (l[h] || "")));
  if (rows.length)
    sh.getRange(sh.getLastRow() + 1, 1, rows.length, heads.length).setValues(rows);
  lock.releaseLock();
  return ContentService.createTextOutput(JSON.stringify({added: rows.length}));
}"""

with st.sidebar:
    if st.button("Log out", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    st.subheader("Search depth")
    max_cities = st.slider("Cities per search", 1, 10, 2)
    max_leads = st.slider("Maximum leads", 10, 1000, 200, 10)
    lookups = st.slider("Find websites and socials for first", 0, 100, 25, 5)
    st.subheader("Google Sheet sync")
    webhook = st.text_input("Apps Script web app URL", DEFAULT_WEBHOOK, type="password")
    with st.expander("Connect your sheet in 60 seconds"):
        st.markdown("1. Create a Google Sheet.\n2. Open **Extensions → Apps Script**.\n"
                    "3. Replace everything with this code and save.\n"
                    "4. **Deploy → New deployment → Web app**. Execute as **Me**, access **Anyone**.\n"
                    "5. Authorize, then paste the `/exec` URL above.")
        st.code(APPS_SCRIPT, language="javascript")

# ---------- MAIN ----------
st.title("🗂️ The Home of Data")
with st.form("search"):
    query = st.text_input("Search for businesses", placeholder="home care agencies in Texas")
    go = st.form_submit_button("Find leads", type="primary")

if go and query.strip():
    found = local_search(query, max_leads)
    st.session_state.rows = found if found is not None else run_search(query, max_cities, max_leads, lookups)
    st.session_state.sync = (sync_sheet(webhook.strip(), st.session_state.rows)
                             if webhook.strip() and st.session_state.rows else None)

rows = st.session_state.get("rows")
if rows is None:
    st.info("Type a business type and a place, then select Find leads.")
elif not rows:
    st.warning("No businesses found. Try a simpler business type or a larger location.")
else:
    if st.session_state.get("sync"):
        ok, message = st.session_state.sync
        (st.success if ok else st.error)(message)
    if st.button("Find missing emails on websites (next 50)"):
        todo = [r for r in rows if r["Website"] and not r["Emails"] and not r.get("checked")][:50]
        with st.spinner("Reading company websites"), ThreadPoolExecutor(12) as pool:
            for row, found in zip(todo, pool.map(lambda r: site_emails(r["Website"]), todo)):
                row["Emails"], row["checked"] = found, True
    df = pd.DataFrame(rows).drop(columns="checked", errors="ignore")
    st.caption(f"{len(df)} businesses. Check contacts and names before outreach.")
    safe = df.apply(lambda col: col.map(lambda v: "'" + v if str(v).startswith(("=", "+", "-", "@")) else v))
    st.download_button("Download master CSV", safe.to_csv(index=False).encode("utf-8-sig"),
                       "home_of_data_leads.csv", "text/csv")
    link = st.column_config.LinkColumn
    config = {c: link(c) for c in ["Website", "Team Page", *SOCIALS]}
    tab1, tab2, tab3 = st.tabs(["Contacts and decision-makers", "Social and leadership pages", "Business card"])
    with tab1:
        st.dataframe(df[["Business Name", "Website", "City", "Primary Phone", "Alternate Phones",
                         "Emails", "Decision Makers"]], column_config=config, hide_index=True)
    with tab2:
        st.dataframe(df[["Business Name", *SOCIALS, "Team Page"]], column_config=config, hide_index=True)
    with tab3:
        i = st.selectbox("Company", range(len(df)), format_func=lambda n: df.iloc[n]["Business Name"])
        with st.container(border=True):
            for field, value in df.iloc[i].items():
                if field != "Key" and value:
                    st.text(f"{field}: {value}")
                    if str(value).startswith("http"):
                        st.link_button(f"Open {field}", value)
