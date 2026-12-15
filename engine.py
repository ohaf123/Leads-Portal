import requests, re
import streamlit as st
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    "california": ["Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA", "Sacramento, CA", "Long Beach, CA", "Oakland, CA", "Irvine, CA", "Riverside, CA", "Bakersfield, CA", "Anaheim, CA", "Santa Ana, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "St. Petersburg, FL", "Fort Lauderdale, FL", "West Palm Beach, FL", "Tallahassee, FL", "Boca Raton, FL", "Sarasota, FL"],
    "new york": ["New York City, NY", "Brooklyn, NY", "Queens, NY", "Bronx, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY"],
    "usa": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX", "Jacksonville, FL", "Columbus, OH", "Charlotte, NC", "Seattle, WA", "Denver, CO", "Boston, MA", "Atlanta, GA", "Miami, FL", "London, UK", "Dubai, UAE"]
}

NON_BIZ = (
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "wikipedia.org", "reddit.com", "quora.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "yelp.com", "yellowpages.com", "clutch.co", "bbb.org", "tripadvisor.com",
    "crunchbase.com", "dnb.com", "manta.com", "whitepages.com", "alignable.com", "bizapedia.com",
    "care.com", "caring.com", "aplaceformom.com", "angi.com", "homeadvisor.com", "thumbtack.com"
)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0"}

def parse_smart_query(raw_q):
    q = raw_q.strip()
    ql = q.lower()
    for s_name, code in US_STATES.items():
        if re.search(rf"\b{re.escape(s_name)}\b", ql):
            niche = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(s_name)}\b", "", q, flags=re.I).strip(" ,-")
            return (niche or q), USA_HUBS.get(s_name, [s_name.title()]), s_name.title(), code, True
    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[1].strip():
        return parts[0].strip(), [parts[1].strip()], parts[1].strip(), None, True
    return q, USA_HUBS["usa"][:12], "Global & Top Hubs", None, False

def find_place(query):
    parts = re.split(r"\b(?:in|near|around)\b", query, maxsplit=1, flags=re.I)
    if len(parts) != 2 or not parts[1].strip():
        return None
    try:
        hit = requests.get("https://openstreetmap.org", params={"q": parts[1].strip(), "format": "json", "limit": 1, "addressdetails": 1}, headers={"User-Agent": "Quarry/1.0"}, timeout=8).json()[0]
        niche = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?)\b", "", parts[0], flags=re.I)
        hit["niche"] = " ".join(niche.lower().split())
        return hit
    except Exception:
        return None

OVERTURE_PATH = "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*"

@st.cache_data(ttl=3600, show_spinner=False)
def overture_rows(word, south, north, west, east, region):
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='600MB'; SET threads=4;")
    sql = f"SELECT id, names.primary, addresses[1].freeform, addresses[1].locality, addresses[1].region, websites[1], phones[1], emails[1], socials FROM read_parquet('{OVERTURE_PATH}') WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ? AND (taxonomy.primary ILIKE ? OR basic_category ILIKE ? OR names.primary ILIKE ?)"
    like = "%" + word.replace(" ", "_") + "%"
    args = [west, east, south, north, like, like, "%" + word + "%"]
    if region:
        sql += " AND addresses[1].region = ?"
        args.append(region)
    return con.execute(sql + " LIMIT 2000", args).fetchall()

def source_overture(place):
    if not place or "boundingbox" not in place:
        return {}
    syn = {"dental": "dent", "dentists": "dent", "lawyers": "law", "roofing": "roof", "plumbers": "plumb", "realtors": "real estate", "home care": "home health"}
    word = syn.get(place["niche"], re.sub(r"s$", "", re.sub(r"ies$", "y", place["niche"])))
    if not word:
        return {}
    s, n, w, e = (float(v) for v in place["boundingbox"])
    addr = place.get("address", {})
    reg = addr.get("ISO3166-2-lvl4", "").split("-")[-1] if (addr.get("country_code") == "us" and place.get("addresstype") == "state") else ""
    try:
        rows = overture_rows(word, s, n, w, e, reg)
    except Exception:
        return {}
    leads = {}
    for pid, name, street, city, rg, site, phone, email, socials in rows:
        if not name:
            continue
        found = {k: next((u for u in (socials or []) if k in u.lower()), "") for k in ("facebook", "instagram", "linkedin")}
        site = ("https://" + site) if (site and not site.startswith("http")) else (site or "")
        leads[pid] = {
            "Business Name": name, "Location": ", ".join(x for x in (street, city, rg) if x), "Website": site,
            "Seed Phone": phone or "", "Seed Email": email or "",
            "Seed Facebook": found["facebook"], "Seed Instagram": found["instagram"], "Seed LinkedIn": found["linkedin"]
        }
    return leads



def source_live_web(niche, hubs, has_loc, region_lbl):
    leads = {}
    if DDGS is None:
        return leads
    queries = [
        f'"{niche}" {region_lbl} contact email phone',
        f'{niche} {region_lbl} website',
        f'"{niche}" {region_lbl} site:linkedin.com',
        f'"{niche}" {region_lbl} site:facebook.com',
        f'"{niche}" {region_lbl} site:instagram.com'
    ] if has_loc else [
        f'"{niche}" official website contact',
        f'{niche} company phone email',
        f'"{niche}" site:linkedin.com',
        f'"{niche}" site:facebook.com',
        f'"{niche}" site:instagram.com'
    ]
    for h in hubs[:6]:
        queries.append(f'{niche} in {h}')

    def run_q(qs):
        loc = {}
        try:
            with DDGS() as ddgs:
                for it in ddgs.text(qs, max_results=30):
                    href, title, body = it.get("href", "").strip(), it.get("title", "").strip(), it.get("body", "").strip()
                    if not href.startswith("http"):
                        continue
                    pw = urlparse(href)
                    dom = pw.netloc.lower().replace("www.", "")
                    ct = re.split(r"\s[\|\-\–\:]\s", title)[0].strip()
                    low = href.lower()
                    if "linkedin.com" in low:
                        slug = href.split("linkedin.com")[-1].strip("/").split("/")[-1]
                        loc[f"li_{slug.lower()}"] = {"Business Name": (ct or slug.title())[:70], "Location": region_lbl if has_loc else "Web Discovery", "Website": "", "Seed Phone": "", "Seed Email": "", "Seed Facebook": "", "Seed Instagram": "", "Seed LinkedIn": href.split("?")[0].rstrip("/")}
                    elif ("facebook.com" in low or "instagram.com" in low) and "/posts/" not in low and "/p/" not in low:
                        is_fb = "facebook.com" in low
                        part = pw.path.strip("/").split("/")[0]
                        if len(part) > 2:
                            loc[f"soc_{part.lower()}"] = {"Business Name": (ct or part.title())[:70], "Location": region_lbl if has_loc else "Web Discovery", "Website": "", "Seed Phone": "", "Seed Email": "", "Seed Facebook": href.split("?")[0].rstrip("/") if is_fb else "", "Seed Instagram": href.split("?")[0].rstrip("/") if not is_fb else "", "Seed LinkedIn": ""}
                    elif dom and "." in dom and not any(b in dom for b in NON_BIZ):
                        em = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", body)
                        ph = re.findall(r"(?:\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{4}", body)
                        loc[dom] = {"Business Name": (ct if 2 <= len(ct) <= 65 else dom.split(".")[0].title()), "Location": region_lbl if has_loc else "Web Discovery", "Website": f"{pw.scheme}://{pw.netloc}", "Seed Phone": ph[0] if ph else "", "Seed Email": em[0] if em else "", "Seed Facebook": "", "Seed Instagram": "", "Seed LinkedIn": ""}
        except Exception:
            pass
        return loc

    with ThreadPoolExecutor(max_workers=6) as ex:
        for fut in as_completed([ex.submit(run_q, q) for q in list(dict.fromkeys(queries))]):
            for k, v in fut.result().items():
                if k not in leads:
                    leads[k] = v
                else:
                    for f in ("Website", "Seed Phone", "Seed Email", "Seed Facebook", "Seed Instagram", "Seed LinkedIn"):
                        if v.get(f) and not leads[k].get(f):
                            leads[k][f] = v[f]
    return leads

def source_osm(niche, hubs):
    leads = {}
    stops = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc", "usa"}
    kws = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stops]

    def fetch(hub):
        loc = {}
        try:
            city = hub.split(",")[0].strip()
            geo = requests.get("https://open-meteo.com", params={"name": city, "count": 1, "format": "json"}, timeout=4).json()
            if not geo.get("results"):
                return loc
            lat, lon = geo["results"][0]["latitude"], geo["results"][0]["longitude"]
            oq = f'[out:json][timeout:15];(node(around:30000,{lat},{lon})["name"]["website"];way(around:30000,{lat},{lon})["name"]["website"];node(around:30000,{lat},{lon})["name"]["phone"];);out center 500;'
            res = requests.post("https://overpass-api.de", data={"data": oq}, timeout=15).json()
            for el in res.get("elements", []):
                t = el.get("tags", {})
                name = t.get("name", "").strip()
                if not name or (kws and not any(k in " ".join(str(v).lower() for v in t.values()) for k in kws)):
                    continue
                site = t.get("website") or t.get("contact:website") or ""
                if site and not site.startswith("http"):
                    site = "https://" + site
                pw = urlparse(site)
                dom = pw.netloc.lower().replace("www.", "")
                if dom and any(b in dom for b in NON_BIZ):
                    continue
                loc[dom or f"osm_{el.get('id')}"] = {"Business Name": name, "Location": hub, "Website": f"{pw.scheme}://{pw.netloc}" if dom else "", "Seed Phone": t.get("phone") or t.get("contact:phone") or "", "Seed Email": t.get("email") or t.get("contact:email") or "", "Seed Facebook": t.get("contact:facebook") or "", "Seed Instagram": t.get("contact:instagram") or "", "Seed LinkedIn": t.get("contact:linkedin") or ""}
        except Exception:
            pass
        return loc

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(fetch, h) for h in hubs[:12]]):
            leads.update(fut.result())
    return leads

def deep_enrich(lead):
    base = lead.get("Website", "")
    txt, html = "", ""
    soc = {"LinkedIn": lead.get("Seed LinkedIn", ""), "Facebook": lead.get("Seed Facebook", ""), "Instagram": lead.get("Seed Instagram", ""), "Threads": ""}
    if base:
        for path in ("", "/contact", "/contact-us", "/about"):
            try:
                r = requests.get(base.rstrip("/") + path, headers=HEADERS, timeout=2.2)
                if r.status_code == 200:
                    html += " " + r.text
                    soup = BeautifulSoup(r.text, "html.parser")
                    txt += " " + soup.get_text(" ", strip=True)
                    for a in soup.find_all("a", href=True):
                        u = a["href"].strip()
                        lu = u.lower()
                        if any(j in lu for j in ("/sharer", "/share", "/intent/", "/plugins/", "/groups/")):
                            continue
                        cu = u.split("?")[0].rstrip("/")
                        if "linkedin.com" in lu and not soc["LinkedIn"]:
                            soc["LinkedIn"] = cu
                        elif ("facebook.com" in lu or "fb.com" in lu) and not soc["Facebook"] and not lu.endswith(("facebook.com", "fb.com")):
                            soc["Facebook"] = cu
                        elif "instagram.com" in lu and not soc["Instagram"] and not lu.endswith("instagram.com"):
                            soc["Instagram"] = cu
                        elif "threads.net/" in lu and not soc["Threads"] and not lu.endswith("threads.net"):
                            soc["Threads"] = cu
                if path == "" and any(soc.values()) and "@" in txt:
                    break
            except Exception:
                pass

    raw_p = ([lead["Seed Phone"]] if lead.get("Seed Phone") else []) + re.findall(r'href=["\']tel:([^"\']+)["\']', html, re.I) + re.findall(r"(?:\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{4}", txt)
    phones, seen = [], set()
    for m in raw_p:
        d = re.sub(r"\D", "", m)
        if 10 <= len(d) <= 13 and len(set(d)) > 2 and d not in seen:
            seen.add(d)
            phones.append(m.strip())

    emails = {lead["Seed Email"].lower().strip()} if (lead.get("Seed Email") and "@" in lead["Seed Email"]) else set()
    for em in re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", txt + " " + html):
        el = em.lower().strip().rstrip(".")
        if not any(el.endswith(x) for x in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")) and not any(b in el for b in ("example.com", "sentry.io", "wixpress.com", "@2x")):
            emails.add(el)

    return {
        "Business Name": lead["Business Name"], "Location": lead.get("Location", ""),
        "Website": base or "Not Listed", "Phone Number": phones[0] if phones else "Not Found",
        "Alt Phone": ", ".join(phones[1:3]) if len(phones) > 1 else "None",
        "Public Email": ", ".join(sorted(emails)[:3]) if emails else "Not Found",
        "LinkedIn": soc["LinkedIn"] or "Not Found", "Facebook": soc["Facebook"] or "Not Found",
        "Instagram": soc["Instagram"] or "Not Found", "Threads": soc["Threads"] or "Not Found",
        "Has Social": any(soc.values())
    }

