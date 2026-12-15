import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
from urllib.parse import urljoin, urlparse

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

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
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX", "El Paso, TX", "Plano, TX", "Arlington, TX", "Corpus Christi, TX", "Lubbock, TX", "Irving, TX", "Frisco, TX", "McKinney, TX", "Amarillo, TX", "Waco, TX"],
    "california": ["Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA", "Sacramento, CA", "Long Beach, CA", "Oakland, CA", "Irvine, CA", "Riverside, CA", "Bakersfield, CA", "Anaheim, CA", "Santa Ana, CA", "Stockton, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "St. Petersburg, FL", "Fort Lauderdale, FL", "West Palm Beach, FL", "Tallahassee, FL", "Boca Raton, FL", "Sarasota, FL", "Cape Coral, FL", "Clearwater, FL"],
    "new york": ["New York City, NY", "Brooklyn, NY", "Queens, NY", "Bronx, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY", "Yonkers, NY"],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Joliet, IL", "Rockford, IL", "Springfield, IL"],
    "usa": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX", "Jacksonville, FL", "Columbus, OH", "Charlotte, NC", "Seattle, WA", "Denver, CO", "Boston, MA", "Atlanta, GA", "Miami, FL", "Minneapolis, MN", "Detroit, MI"]
}

NON_BIZ = (
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "glassdoor.com", "indeed.com", "wikipedia.org", "reddit.com", "quora.com", "medium.com",
    "google.com", "bing.com", "yahoo.com", "duckduckgo.com", "microsoft.com", "apple.com",
    "amazon.com", "github.com", "yelp.com", "yellowpages.com", "clutch.co", "bbb.org",
    "mapquest.com", "foursquare.com", "tripadvisor.com", "crunchbase.com", "dnb.com",
    "opencorporates.com", "goodfirms.co", "upcity.com", "expertise.com", "thumbtack.com",
    "angi.com", "homeadvisor.com", "healthgrades.com", "zocdoc.com", "care.com", "caring.com",
    "aplaceformom.com", "manta.com", "whitepages.com", "alignable.com", "chamberofcommerce.com",
    "bizapedia.com", "bloomberg.com", "forbes.com"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}


def parse_smart_query(raw_q):
    q = raw_q.strip()
    ql = q.lower()
    st_code, region = None, None
    for s_name, code in US_STATES.items():
        if re.search(rf"\b{re.escape(s_name)}\b", ql):
            st_code, region = code, s_name
            break
    if not region and re.search(r"\b(usa|united states|us)\b", ql):
        region = "usa"
    if region:
        niche = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(region)}\b", "", q, flags=re.I).strip(" ,-")
        return (niche or q), USA_HUBS.get(region, [region.title()]), region.title(), st_code, True
    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[1].strip():
        city = parts[1].strip()
        return parts[0].strip(), [city], city, None, True
    return q, USA_HUBS["usa"][:15], "Global & Top US Hubs", None, False


def source_live_web(niche, hubs, has_loc, region_lbl):
    leads = {}
    if DDGS is None:
        return leads
    if has_loc:
        queries = [
            f'"{niche}" {region_lbl} contact email phone',
            f'{niche} companies in {region_lbl} website',
            f'"{niche}" {region_lbl} site:https://linkedin.com',
            f'"{niche}" {region_lbl} site:facebook.com',
            f'"{niche}" {region_lbl} site:instagram.com'
        ]
    else:
        queries = [
            f'"{niche}" official website contact',
            f'{niche} company phone email',
            f'"{niche}" site:https://linkedin.com',
            f'"{niche}" site:facebook.com',
            f'"{niche}" site:instagram.com'
        ]
    for h in hubs[:8]:
        queries.append(f'{niche} in {h}')

    def run_q(qs):
        local = {}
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
                    ctitle = re.split(r"\s[\|\-\–\—\:]\s", title)[0].strip()

                    if "https://linkedin.com" in href.lower() or "https://linkedin.com" in href.lower():
                        slug = href.split("linkedin.com")[-1].strip("/").split("/")[-1]
                        local[f"li_{slug.lower()}"] = {
                            "Business Name": (ctitle or slug.replace("-", " ").title())[:70],
                            "Location": region_lbl if has_loc else "Web Discovery",
                            "Website": "", "Seed Phone": "", "Seed Email": "",
                            "Seed Facebook": "", "Seed Instagram": "",
                            "Seed LinkedIn": href.split("?")[0].rstrip("/")
                        }
                        continue

                    if ("https://facebook.com" in href.lower() or "https://instagram.com" in href.lower()) and not any(
                        x in href.lower() for x in ["/posts/", "/reel/", "/p/", "/watch", "/share", "/groups/"]
                    ):
                        is_fb = "https://facebook.com" in href.lower()
                        part = pw.path.strip("/").split("/")[0]
                        if part and len(part) > 2:
                            local[f"soc_{part.lower()}"] = {
                                "Business Name": (ctitle or part.replace(".", " ").title())[:70],
                                "Location": region_lbl if has_loc else "Web Discovery",
                                "Website": "", "Seed Phone": "", "Seed Email": "",
                                "Seed Facebook": href.split("?")[0].rstrip("/") if is_fb else "",
                                "Seed Instagram": href.split("?")[0].rstrip("/") if not is_fb else "",
                                "Seed LinkedIn": ""
                            }
                        continue

                    if not dom or "." not in dom or any(b in dom for b in NON_BIZ):
                        continue
                    em = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", body)
                    ph = re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", body)
                    local[dom] = {
                        "Business Name": (ctitle if 2 <= len(ctitle) <= 65 else dom.split(".")[0].replace("-", " ").title()),
                        "Location": region_lbl if has_loc else "Web Discovery",
                        "Website": f"{pw.scheme}://{pw.netloc}",
                        "Seed Phone": ph[0] if ph else "",
                        "Seed Email": em[0] if em else "",
                        "Seed Facebook": "", "Seed Instagram": "", "Seed LinkedIn": ""
                    }
        except Exception:
            pass
        return local

    with ThreadPoolExecutor(max_workers=6) as ex:
        for fut in as_completed([ex.submit(run_q, q) for q in list(dict.fromkeys(queries))]):
            for k, v in fut.result().items():
                if k not in leads:
                    leads[k] = v
                else:
                    for f in ["Website", "Seed Phone", "Seed Email", "Seed Facebook", "Seed Instagram", "Seed LinkedIn"]:
                        if v.get(f) and not leads[k].get(f):
                            leads[k][f] = v[f]
    return leads


def source_osm(niche, hubs):
    leads = {}
    stops = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc", "usa"}
    kws = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stops]
    mirrors = ["https://overpass-api.de", "https://kumi.systems"]

    def fetch(ih):
        i, hub = ih
        loc = {}
        try:
            city = hub.split(",")[0].strip()
            geo = requests.get("https://open-meteo.com", params={"name": city, "count": 1, "format": "json"}, timeout=3.5).json()
            if not geo.get("results"):
                return loc
            lat, lon = geo["results"][0]["latitude"], geo["results"][0]["longitude"]
