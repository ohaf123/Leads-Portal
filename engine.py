import requests, re
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

US_STATES = {"alabama":"AL","alaska":"AK","arizona":"AZ","arkansas":"AR","california":"CA","colorado":"CO","connecticut":"CT","delaware":"DE","florida":"FL","georgia":"GA","hawaii":"HI","idaho":"ID","illinois":"IL","indiana":"IN","iowa":"IA","kansas":"KS","kentucky":"KY","louisiana":"LA","maine":"ME","maryland":"MD","massachusetts":"MA","michigan":"MI","minnesota":"MN","mississippi":"MS","missouri":"MO","montana":"MT","nebraska":"NE","nevada":"NV","new hampshire":"NH","new jersey":"NJ","new mexico":"NM","new york":"NY","north carolina":"NC","north dakota":"ND","ohio":"OH","oklahoma":"OK","oregon":"OR","pennsylvania":"PA","rhode island":"RI","south carolina":"SC","south dakota":"SD","tennessee":"TN","texas":"TX","utah":"UT","vermont":"VT","virginia":"VA","washington":"WA","west virginia":"WV","wisconsin":"WI","wyoming":"WY"}
USA_HUBS = {"texas":["Houston, TX","Dallas, TX","Austin, TX","San Antonio, TX","Fort Worth, TX","El Paso, TX","Plano, TX","Arlington, TX"],"california":["Los Angeles, CA","San Diego, CA","San Jose, CA","San Francisco, CA","Fresno, CA","Sacramento, CA","Oakland, CA","Irvine, CA"],"florida":["Miami, FL","Orlando, FL","Tampa, FL","Jacksonville, FL","Fort Lauderdale, FL","West Palm Beach, FL","Boca Raton, FL"],"new york":["New York City, NY","Brooklyn, NY","Queens, NY","Buffalo, NY","Rochester, NY","Albany, NY"],"usa":["New York, NY","Los Angeles, CA","Chicago, IL","Houston, TX","Phoenix, AZ","Philadelphia, PA","San Antonio, TX","San Diego, CA","Dallas, TX","Austin, TX","Seattle, WA","Denver, CO","Boston, MA","Atlanta, GA","Miami, FL"]}
NON_BIZ = ("zoominfo.com","apollo.io","lusha.com","linkedin.com","facebook.com","instagram.com","twitter.com","x.com","threads.net","youtube.com","tiktok.com","pinterest.com","glassdoor.com","indeed.com","wikipedia.org","reddit.com","quora.com","medium.com","google.com","bing.com","yahoo.com","duckduckgo.com","microsoft.com","apple.com","amazon.com","github.com","yelp.com","yellowpages.com","clutch.co","bbb.org","mapquest.com","foursquare.com","tripadvisor.com","crunchbase.com","dnb.com","opencorporates.com","thumbtack.com","angi.com","homeadvisor.com","healthgrades.com","zocdoc.com","manta.com","whitepages.com","alignable.com","chamberofcommerce.com","bizapedia.com","bloomberg.com","forbes.com")
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"}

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
    return q, USA_HUBS["usa"][:12], "Global & Top US Hubs", None, False

def source_live_web(niche, hubs, has_loc, region_lbl):
    leads = {}
    if DDGS is None:
        return leads
    queries = [f'"{niche}" {region_lbl} contact email phone', f'{niche} {region_lbl} website', f'"{niche}" {region_lbl} site:https://linkedin.com', f'"{niche}" {region_lbl} site:facebook.com', f'"{niche}" {region_lbl} site:instagram.com'] if has_loc else [f'"{niche}" official website contact', f'{niche} company phone email', f'"{niche}" site:https://linkedin.com', f'"{niche}" site:facebook.com', f'"{niche}" site:instagram.com']
    for h in hubs[:6]:
        queries.append(f'{niche} in {h}')
    def run_q(qs):
        loc = {}
        try:
            with DDGS() as ddgs:
                for it in ddgs.text(qs, max_results=25):
                    href, title, body = it.get("href","").strip(), it.get("title","").strip(), it.get("body","").strip()
                    if not href.startswith("http"): continue
                    pw = urlparse(href)
                    dom = pw.netloc.lower().replace("www.", "")
                    ct = re.split(r"\s[\|\-\–\—\:]\s", title)[0].strip()
                    if "https://linkedin.com" in href.lower() or "https://linkedin.com" in href.lower():
                        slug = href.split("linkedin.com")[-1].strip("/").split("/")[-1]
                        loc[f"li_{slug.lower()}"] = {"Business Name": (ct or slug.title())[:70], "Location": region_lbl if has_loc else "Web Discovery", "Website": "", "Seed Phone": "", "Seed Email": "", "Seed Facebook": "", "Seed Instagram": "", "Seed LinkedIn": href.split("?")[0].rstrip("/")}
                    elif ("https://facebook.com" in href.lower() or "https://instagram.com" in href.lower()) and not any(x in href.lower() for x in ("/posts/","/reel/","/p/","/watch","/share","/groups/")):
                        is_fb = "https://facebook.com" in href.lower()
                        part = pw.path.strip("/").split("/")[0]
                        if len(part) > 2:
                            loc[f"soc_{part.lower()}"] = {"Business Name": (ct or part.title())[:70], "Location": region_lbl if has_loc else "Web Discovery", "Website": "", "Seed Phone": "", "Seed Email": "", "Seed Facebook": href.split("?")[0].rstrip("/") if is_fb else "", "Seed Instagram": href.split("?")[0].rstrip("/") if not is_fb else "", "Seed LinkedIn": ""}
                    elif dom and "." in dom and not any(b in dom for b in NON_BIZ):
                        em = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", body)
                        ph = re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", body)
                        loc[dom] = {"Business Name": (ct if 2 <= len(ct) <= 65 else dom.split(".")[0].title()), "Location": region_lbl if has_loc else "Web Discovery", "Website": f"{pw.scheme}://{pw.netloc}", "Seed Phone": ph[0] if ph else "", "Seed Email": em[0] if em else "", "Seed Facebook": "", "Seed Instagram": "", "Seed LinkedIn": ""}
        except Exception:
            pass
        return loc
    with ThreadPoolExecutor(max_workers=6) as ex:
        for fut in as_completed([ex.submit(run_q, q) for q in list(dict.fromkeys(queries))]):
            for k, v in fut.result().items():
                if k not in leads: leads[k] = v
                else:
                    for f in ("Website","Seed Phone","Seed Email","Seed Facebook","Seed Instagram","Seed LinkedIn"):
                        if v.get(f) and not leads[k].get(f): leads[k][f] = v[f]
    return leads

def source_osm(niche, hubs):
    leads = {}
    kws = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2]
    def fetch(hub):
        loc = {}
        try:
            city = hub.split(",")[0].strip()
            geo = requests.get("https://open-meteo.com", params={"name": city, "count": 1, "format": "json"}, timeout=3.5).json()
            if not geo.get("results"): return loc
            lat, lon = geo["results"][0]["latitude"], geo["results"][0]["longitude"]
            oq = f'[out:json][timeout:12];(node(around:30000,{lat},{lon})["name"]["website"];way(around:30000,{lat},{lon})["name"]["website"];);out center 400;'
            res = requests.post("https://overpass-api.de", data={"data": oq}, timeout=12).json()
            for el in res.get("elements", []):
                t = el.get("tags", {})
                name = t.get("name", "").strip()
                if not name or (kws and not any(k in " ".join(str(v).lower() for v in t.values()) for k in kws)): continue
                site = t.get("website") or t.get("contact:website") or ""
                if site and not site.startswith("http"): site = "https://" + site
                pw = urlparse(site)
                dom = pw.netloc.lower().replace("www.", "")
                if dom and any(b in dom for b in NON_BIZ): continue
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
    soc = {"LinkedIn": lead.get("Seed LinkedIn",""), "Facebook": lead.get("Seed Facebook",""), "Instagram": lead.get("Seed Instagram",""), "Threads": ""}
    if base:
        try:
            r = requests.get(base, headers=HEADERS, timeout=2.5)
            if r.status_code == 200:
                html = r.text
                soup = BeautifulSoup(html, "html.parser")
                txt = soup.get_text(" ", strip=True)
                for a in soup.find_all("a", href=True):
                    u = a["href"].strip()
                    lu = u.lower()
                    if any(j in lu for j in ("/sharer","/share","/intent/","/plugins/","/groups/")): continue
                    cu = u.split("?")[0].rstrip("/")
                    if ("https://linkedin.com" in lu or "https://linkedin.com" in lu) and not soc["LinkedIn"]: soc["LinkedIn"] = cu
                    elif ("https://facebook.com" in lu or "https://fb.com" in lu) and not soc["Facebook"] and not lu.endswith(("facebook.com","fb.com")): soc["Facebook"] = cu
