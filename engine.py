import re
import random
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bs4 import BeautifulSoup

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

NAICS_MAP = {
    "agriculture": ["crop farming", "livestock farm", "greenhouse nursery", "timber forestry"],
    "mining": ["oil and gas drilling", "stone quarrying", "mining company"],
    "utilities": ["electric power utility", "natural gas distribution", "water utility"],
    "construction": ["general contractor", "home builder", "plumbing HVAC", "electrical contractor"],
    "manufacturing": ["food manufacturing", "chemical plant", "machinery manufacturer", "electronics"],
    "wholesale": ["wholesale distributor", "industrial supply", "medical equipment distributor"],
    "retail": ["grocery store", "clothing boutique", "auto dealer", "pharmacy"],
    "transportation": ["freight trucking", "logistics company", "courier service", "warehousing"],
    "information": ["software SaaS", "telecommunications", "media publisher", "data processing"],
    "finance": ["commercial bank", "credit union", "investment firm", "insurance agency"],
    "real estate": ["real estate brokerage", "property management", "commercial leasing"],
    "professional": ["law firm", "accounting CPA", "marketing agency", "IT consulting"],
    "management": ["corporate headquarters", "holding company", "management group"],
    "administrative": ["staffing agency", "janitorial services", "landscaping", "security agency"],
    "education": ["private school", "college university", "trade school", "tutoring center"],
    "healthcare": ["medical clinic", "dental office", "home health care", "hospital"],
    "arts": ["gym fitness center", "golf course", "museum theater", "recreation center"],
    "hospitality": ["hotel resort", "restaurant", "cafe bakery", "catering company"],
    "other services": ["auto repair", "hair salon", "dry cleaners", "nonprofit organization"],
    "public administration": ["government agency", "municipal office", "public works"]
}

USA_HUBS = {
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX", "El Paso, TX", "Plano, TX", "Arlington, TX", "Frisco, TX", "McKinney, TX", "Lubbock, TX", "Irving, TX"],
    "california": ["Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA", "Sacramento, CA", "Oakland, CA", "Irvine, CA", "Riverside, CA", "Anaheim, CA", "Bakersfield, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "Fort Lauderdale, FL", "West Palm Beach, FL", "St. Petersburg, FL", "Boca Raton, FL", "Sarasota, FL", "Tallahassee, FL"],
    "new york": ["New York City, NY", "Brooklyn, NY", "Queens, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY", "Yonkers, NY"],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Joliet, IL", "Rockford, IL", "Springfield, IL"],
    "georgia": ["Atlanta, GA", "Savannah, GA", "Augusta, GA", "Columbus, GA", "Macon, GA"],
    "usa": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX", "Jacksonville, FL", "Charlotte, NC", "Seattle, WA", "Denver, CO", "Boston, MA", "Atlanta, GA", "Miami, FL"]
}

NON_BIZ = ("zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "threads.net", "youtube.com", "tiktok.com", "wikipedia.org", "reddit.com", "google.com", "bing.com", "yelp.com", "yellowpages.com", "bbb.org", "crunchbase.com", "dnb.com", "manta.com", "indeed.com", "glassdoor.com")

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0"}

TITLE_RE = re.compile(
    r"\b([A-Z][a-z]{1,15}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{1,18})\s*(?:,|\-|\–|\||is\s+the|is)?\s*"
    r"\b(Founder|Co-Founder|CEO|Chief Executive Officer|President|Owner|Director|Executive Director|Managing Partner|Managing Director)\b"
)

def parse_query(raw_q):
    q = raw_q.strip()
    ql = q.lower()
    terms = [q]
    for sec, sub in NAICS_MAP.items():
        if sec in ql:
            terms = sub
            break
    for st_name, hubs in USA_HUBS.items():
        if st_name != "usa" and re.search(rf"\b{st_name}\b", ql):
            niche = re.sub(rf"\b(in|near|around)?\s*{st_name}\b", "", q, flags=re.I).strip(" ,-") or q
            return niche, terms, hubs, st_name.title(), True
    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[1].strip():
        return parts[0].strip(), [parts[0].strip()], [parts[1].strip()], parts[1].strip(), True
    hubs = list(USA_HUBS["usa"])
    random.shuffle(hubs)
    return q, terms, hubs[:12], "USA & Major Hubs", False

def search_live_web(niche, terms, hubs, has_loc, region_lbl):
    leads = {}
    if DDGS is None:
        return leads
    queries = []
    for t in terms[:3]:
        loc_tag = region_lbl if has_loc else ""
        queries.extend([
            f'"{t}" {loc_tag} official website contact',
            f'"{t}" {loc_tag} Owner OR Director OR "Executive Director" OR CEO site:https://linkedin.com',
            f'"{t}" {loc_tag} site:https://linkedin.com',
            f'"{t}" {loc_tag} site:facebook.com',
            f'"{t}" {loc_tag} site:instagram.com'
        ])
    for h in hubs[:8]:
        queries.append(f'{niche} in {h}')

    def worker(qs):
        out = {}
        try:
            with DDGS() as ddgs:
                for item in ddgs.text(qs, max_results=30):
                    href = item.get("href", "").strip()
                    title = item.get("title", "").strip()
                    body = item.get("body", "").strip()
                    if not href.startswith("http"):
                        continue
                    pw = urlparse(href)
                    dom = pw.netloc.lower().replace("www.", "")
                    ct = re.split(r"\s[\|\-\–\:]\s", title)[0].strip()
                    low = href.lower()
                    if "https://linkedin.com" in low:
                        pts = re.split(r"\s[\|\-\–]\s", title)
                        slug = href.split("https://linkedin.com")[-1].strip("/").split("/")[0]
                        out[f"p_{slug}"] = {
                            "Business Name": (pts[2] if len(pts) > 2 else f"{niche.title()} Co")[:65],
                            "Location": region_lbl, "Website": "", "Seed Phone": "", "Seed Email": "",
                            "Seed FB": "", "Seed IG": "", "Seed LI": "",
                            "Person": pts[0][:50], "Title": (pts[1] if len(pts) > 1 else "Director / Founder")[:50],
                            "Personal LI": href.split("?")[0].rstrip("/")
                        }
                    elif "https://linkedin.com" in low:
                        slug = href.split("https://linkedin.com")[-1].strip("/").split("/")[0]
                        out[f"c_{slug}"] = {
                            "Business Name": (ct or slug.title())[:65], "Location": region_lbl,
                            "Website": "", "Seed Phone": "", "Seed Email": "", "Seed FB": "", "Seed IG": "",
                            "Seed LI": href.split("?")[0].rstrip("/"), "Person": "", "Title": "", "Personal LI": ""
                        }
                    elif ("facebook.com" in low or "instagram.com" in low) and "/posts/" not in low and "/p/" not in low:
                        is_fb = "facebook.com" in low
                        part = pw.path.strip("/").split("/")[0]
                        if len(part) > 2:
                            out[f"s_{part}"] = {
                                "Business Name": (ct or part.title())[:65], "Location": region_lbl,
                                "Website": "", "Seed Phone": "", "Seed Email": "",
                                "Seed FB": href.split("?")[0].rstrip("/") if is_fb else "",
                                "Seed IG": href.split("?")[0].rstrip("/") if not is_fb else "",
                                "Seed LI": "", "Person": "", "Title": "", "Personal LI": ""
                            }
                    elif dom and "." in dom and not any(b in dom for b in NON_BIZ):
                        em = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", body)
                        ph = re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", body)
                        out[dom] = {
                            "Business Name": ct if 2 <= len(ct) <= 65 else dom.split(".")[0].title(),
                            "Location": region_lbl, "Website": f"{pw.scheme}://{pw.netloc}",
                            "Seed Phone": ph[0] if ph else "", "Seed Email": em[0] if em else "",
                            "Seed FB": "", "Seed IG": "", "Seed LI": "", "Person": "", "Title": "", "Personal LI": ""
                        }
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=10) as ex:
        for fut in as_completed([ex.submit(worker, q) for q in list(dict.fromkeys(queries))[:18]]):
            for k, v in fut.result().items():
                if k not in leads:
                    leads[k] = v
                else:
                    for f in ("Website", "Seed Phone", "Seed Email", "Seed FB", "Seed IG", "Seed LI", "Person", "Title", "Personal LI"):
                        if v.get(f) and not leads[k].get(f):
                            leads[k][f] = v[f]
    return leads

def search_osm(niche, hubs):
    leads = {}
    kws = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2]

    def worker(hub):
        out = {}
        try:
            city = hub.split(",")[0].strip()
            geo = requests.get("https://open-meteo.com", params={"name": city, "count": 1, "format": "json"}, timeout=4).json()
