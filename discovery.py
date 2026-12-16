import re
import time
import random
from urllib.parse import urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bs4 import BeautifulSoup
from geo_naics import NAICS_SECTORS, US_STATES_MAP, USA_STATE_HUBS, DEFAULT_TOP_HUBS

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

NON_BIZ = (
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "wikipedia.org", "reddit.com", "quora.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "yelp.com", "yellowpages.com", "clutch.co", "bbb.org", "tripadvisor.com",
    "crunchbase.com", "dnb.com", "manta.com", "whitepages.com", "alignable.com", "bizapedia.com",
    "care.com", "caring.com", "aplaceformom.com", "angi.com", "homeadvisor.com", "thumbtack.com",
    "indeed.com", "glassdoor.com", "bloomberg.com", "forbes.com", "mapquest.com", "foursquare.com",
    "goodfirms.co", "upcity.com", "expertise.com", "healthgrades.com", "zocdoc.com", "chamberofcommerce.com",
    "merriam-webster.com", "coursera.org", "udemy.com", "investopedia.com", "shopify.dev", "hubspot.com"
)

BAD_TITLE_WORDS = (
    "what is ", "definition", "meaning", "guide for", "how to ", "wiki",
    "shopify dev", "docs", "tutorial", "course", "basics:"
)

DIRECTORY_HINTS = (
    "top 10", "top 15", "top 20", "top 25", "top 30", "top 50", "best ",
    "directory", "companies in", "agencies in", "firms in", "providers in", "list of"
)

LI_IN = "linkedin.com" + "/in/"
LI_CO = "linkedin.com" + "/company/"
FB_DOM = "facebook.com" + "/"
FB_SHORT = "fb.com" + "/"
IG_DOM = "instagram.com" + "/"
TH_DOM = "threads.net" + "/"
NOMINATIM_URL = "https://" + "nominatim.openstreetmap.org" + "/search"
METEO_URL = "https://" + "geocoding-api." + "open-meteo.com" + "/v1/search"
NPI_API_URL = "https://" + "npiregistry.cms." + "hhs.gov" + "/api/"
OVERPASS_URLS = (
    "https://" + "overpass-api.de" + "/api/interpreter",
    "https://" + "overpass.kumi.systems" + "/api/interpreter"
)

HEALTH_KEYWORDS = (
    "home care", "home health", "hospice", "nursing", "assisted living", "senior care",
    "mental health", "behavioral health", "therapy", "therapist", "counseling", "psychiatr",
    "dental", "dentist", "orthodont", "clinic", "medical", "physician", "doctor", "hospital",
    "chiropract", "physical therapy", "rehab", "pharmacy", "pediatric", "dermatolog", "optometr",
    "urgent care", "health", "wellness", "cardio", "oncolog", "surgical", "podiatr"
)

OSM_TAG_MAP = {
    "real estate": (("office", "estate_agent"), ("office", "property_management")),
    "realtor": (("office", "estate_agent"),),
    "cleaning": (("craft", "cleaning"), ("shop", "laundry"), ("office", "company")),
    "plumb": (("craft", "plumber"), ("shop", "trade")),
    "roof": (("craft", "roofer"),),
    "electric": (("craft", "electrician"),),
    "hvac": (("craft", "hvac"),),
    "construct": (("office", "construction_company"), ("craft", "builder")),
    "marketing": (("office", "advertising_agency"), ("office", "company")),
    "agency": (("office", "advertising_agency"), ("office", "employment_agency"), ("office", "company")),
    "software": (("office", "it"), ("office", "company")),
    "it ": (("office", "it"),),
    "law": (("office", "lawyer"),),
    "attorney": (("office", "lawyer"),),
    "account": (("office", "accountant"),),
    "insurance": (("office", "insurance"),),
    "dental": (("amenity", "dentist"), ("healthcare", "dentist")),
    "dentist": (("amenity", "dentist"), ("healthcare", "dentist")),
    "clinic": (("amenity", "clinic"), ("healthcare", "clinic")),
    "mental": (("healthcare", "psychotherapist"), ("healthcare", "counselling"), ("amenity", "clinic")),
    "home care": (("social_facility", "assisted_living"), ("healthcare", "homecare"), ("office", "company")),
    "fitness": (("leisure", "fitness_centre"), ("leisure", "sports_centre")),
    "coach": (("leisure", "fitness_centre"), ("office", "company")),
    "gym": (("leisure", "fitness_centre"),),
    "restaurant": (("amenity", "restaurant"),),
    "cafe": (("amenity", "cafe"),),
    "salon": (("shop", "hairdresser"), ("shop", "beauty")),
    "auto": (("shop", "car"), ("shop", "car_repair")),
    "hotel": (("tourism", "hotel"),)
}

_OVERTURE_CACHE = ""

def get_latest_overture_path() -> str:
    global _OVERTURE_CACHE
    if _OVERTURE_CACHE:
        return _OVERTURE_CACHE
    try:
        cat = requests.get("https://" + "stac.overturemaps.org" + "/catalog.json", timeout=5).json()
        latest = cat.get("latest") or ""
        if not latest:
            for link in cat.get("links", list()):
                href = str(link.get("href", ""))
                m = re.search(r"(202\d-\d{2}-\d{2}\.\d+)", href)
                if m:
                    latest = m.group(1)
        if latest:
            _OVERTURE_CACHE = f"s3://overturemaps-us-west-2/release/{latest}/theme=places/type=place/*"
            return _OVERTURE_CACHE
    except Exception:
        pass
    _OVERTURE_CACHE = "s3://overturemaps-us-west-2/release/2026-02-18.0/theme=places/type=place/*"
    return _OVERTURE_CACHE

def normalize_domain(url: str) -> str:
    if not url:
        return ""
    if not url.startswith("http"):
        url = "https://" + url
    return urlparse(url).netloc.lower().replace("www.", "").strip()

def clean_social_url(url: str, platform: str) -> str:
    if not url:
        return ""
    u = url.strip().split("?").pop(0).split("#").pop(0).rstrip("/")
    lu = u.lower()
    junk = (
        "/sharer", "/share", "/intent/", "/plugins/", "/tr?", "dialog/share",
        "addtoany", "sharethis", "/groups/", "/events/", "/posts/", "/p/", "/reel/", "/watch"
    )
    if any(j in lu for j in junk):
        return ""
    if platform == "LI":
        if (LI_CO in lu or LI_IN in lu) and not lu.endswith(("linkedin.com", "/company", "/in")):
            return u
    elif platform == "FB":
        if (FB_DOM in lu or FB_SHORT in lu) and not lu.endswith(("facebook.com", "fb.com")):
            return u
    elif platform == "IG":
        if IG_DOM in lu and not lu.endswith(("instagram.com", "/explore", "/accounts")):
            return u
    elif platform == "TH":
        if TH_DOM in lu and not lu.endswith("threads.net"):
            return u
    return ""

def clean_niche_text(text: str) -> str:
    t = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?|practices?|providers?|near\s+me)\b", "", text, flags=re.I)
    t = re.sub(r"\be\s+commerce\b", "ecommerce", t, flags=re.I)
    return " ".join(t.split()).strip(" ,-") or text.strip()

def build_search_variants(niche: str) -> list:
    base = clean_niche_text(niche)
    variants = list((base,))
    if re.search(r"\be-?commerce\b", base, flags=re.I):
        variants.extend(("ecommerce", "e-commerce", "online store", "shopify brand"))
    words = base.split()
    if len(words) >= 2:
        variants.append("".join(words))
        variants.append("-".join(words))
    return list(dict.fromkeys(v for v in variants if v))

def parse_query(
    raw_q: str,
    sector_choice: str = "All / Single Keyword Search",
    state_choice: str = "All U.S. States (Nationwide)"
):
    q = raw_q.strip()
    ql = q.lower()
    terms = build_search_variants(q) if q else list()

    if sector_choice in NAICS_SECTORS:
        sub_terms = NAICS_SECTORS.get(sector_choice, ())
        terms = list(f"{q} {t}".strip() for t in sub_terms[:6]) if q else list(sub_terms)

    matched_state = None
    if state_choice and state_choice != "All U.S. States (Nationwide)":
        st_lower = state_choice.split("(").pop(0).strip().lower()
        if st_lower in USA_STATE_HUBS:
            matched_state = st_lower

    if not matched_state:
        for st_name in US_STATES_MAP:
            if re.search(rf"\b{re.escape(st_name)}\b", ql):
                matched_state = st_name
                q = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(st_name)}\b", "", q, flags=re.I).strip(" ,-")
                break

    if not matched_state and re.search(r"\b(usa|united states)\b", ql):
        q = re.sub(r"\b(in|near|around|across)?\s*(usa|united states)\b", "", q, flags=re.I).strip(" ,-")
        hubs = list(DEFAULT_TOP_HUBS)
        random.shuffle(hubs)
        niche = q or next(iter(terms), "business")
        return niche, build_search_variants(niche) + terms, hubs[:28], "USA Nationwide", "US", False

    if matched_state:
        hubs = USA_STATE_HUBS.get(matched_state, DEFAULT_TOP_HUBS)
        region_lbl = matched_state.title()
        st_code = US_STATES_MAP.get(matched_state, "US")
        niche = q or next(iter(terms), "business")
        return niche, build_search_variants(niche) + terms, hubs, region_lbl, st_code, True

    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[-1].strip():
        niche = parts.pop(0).strip() or next(iter(terms), "business")
        city_str = parts.pop(0).strip()
        return niche, build_search_variants(niche) + terms, list((city_str,)), city_str, "US", True

    hubs = list(DEFAULT_TOP_HUBS)
    random.shuffle(hubs)
    niche = q or next(iter(terms), "business")
    return niche, build_search_variants(niche) + terms, hubs[:24], "USA Nationwide", "US", False

def find_place(query: str, region_lbl: str = ""):
    parts = re.split(r"\b(?:in|near|around)\b", query, maxsplit=1, flags=re.IGNORECASE)
    loc_q = parts[-1].strip() if len(parts) == 2 else (
        f"{region_lbl}, USA" if region_lbl and region_lbl != "USA Nationwide" else ""
    )
    if not loc_q:
        return None
    try:
        hits = requests.get(
            NOMINATIM_URL,
            params={"q": loc_q, "format": "json", "limit": 1, "addressdetails": 1},
            headers={"User-Agent": "QuarryLeadEngine/3.0"},
            timeout=8
        ).json()
        if not hits:
            return None
                    hit = next(iter(hits))
        raw_niche = parts.pop(0) if len(parts) == 2 else re.sub(re.escape(region_lbl), "", query, flags=re.I)
        hit["niche"] = clean_niche_text(raw_niche).lower()
        return hit
    except Exception:
        return None

def stem_word(w: str) -> str:
    w = w.lower().strip()
    for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "ers", "ies", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)]
    return w

def resolve_osm_tags_dynamically(niche: str) -> list:
    clean_n = clean_niche_text(niche).lower()
    matched = list()
    for key_phrase, tag_pairs in OSM_TAG_MAP.items():
        if key_phrase in clean_n:
            matched.extend(tag_pairs)
    if matched:
        return list(dict.fromkeys(matched))[:5]

    words = list(w for w in re.findall(r"[a-z]{4,}", clean_n) if w not in ("the", "and", "for", "with"))
    if not words:
        return list()
    taginfo_url = "https://" + "taginfo.openstreetmap.org" + "/api/4/search/by_value"
    valid_keys = {"office", "craft", "shop", "amenity", "healthcare", "leisure", "tourism", "industrial", "social_facility"}
    try:
        res = requests.get(taginfo_url, params={"query": words[0], "rp": 15, "page": 1}, timeout=4).json()
        for item in res.get("data", list()):
            k = item.get("key", "")
            v = item.get("value", "")
            if k in valid_keys and v and ":" not in v and item.get("count_all", 0) >= 50:
                matched.append((k, v))
    except Exception:
        pass
    return list(dict.fromkeys(matched))[:5]

def harvest_directory_links(dir_url: str, region_lbl: str) -> dict:
    extracted = {}
    try:
        r = requests.get(
            dir_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/127.0.0.0 Safari/537.36"},
            timeout=4.0
        )
        if r.status_code != 200:
            return extracted
        soup = BeautifulSoup(r.text, "html.parser")
        dir_dom = normalize_domain(dir_url)
        for a in soup.find_all("a", href=True):
            href = urljoin(dir_url, a["href"].strip())
            if not href.startswith("http"):
                continue
            pw = urlparse(href)
            dom = normalize_domain(href)
            if not dom or "." not in dom or dom == dir_dom:
                continue
            if dom.endswith((".edu", ".gov", ".dev")) or any(b in dom for b in NON_BIZ):
                continue
            label = a.get_text(" ", strip=True)
            if len(label) < 2 or len(label) > 65 or any(bw in label.lower() for bw in ("read more", "visit", "website", "learn more", "click", "privacy", "terms", "contact")):
                label = dom.split(".").pop(0).replace("-", " ").title()
            extracted[dom] = dict([
                ("Business Name", label), ("Location", region_lbl),
                ("Website", f"{pw.scheme}://{pw.netloc}"),
                ("Seed Phone", ""), ("Seed Email", ""),
                ("Seed FB", ""), ("Seed IG", ""), ("Seed LI", ""), ("Leaders", list())
            ])
            if len(extracted) >= 35:
                break
    except Exception:
        pass
    return extracted

def search_overture(place: dict):
    if not place or "boundingbox" not in place:
        return {}
    word = place.get("niche", "").strip()
    if not word:
        return {}

    tokens = list(w for w in re.findall(r"[a-z]{4,}", word) if w not in ("the", "and", "for", "with"))
    if not tokens:
        return {}
    stems = list(dict.fromkeys(stem_word(t) for t in tokens))
    t1 = f"%{stems[0]}%"
    t2 = f"%{stems[1]}%" if len(stems) > 1 else t1
    want_chamber = "chamber" in word

    south, north, west, east = (float(v) for v in place["boundingbox"])
    if abs(north - south) < 0.30:
        south -= 0.25
        north += 0.25
        west -= 0.25
        east += 0.25

    address = place.get("address", {})
    region = ""
    if address.get("country_code") == "us" and place.get("addresstype") == "state":
        region = address.get("ISO3166-2-lvl4", "").split("-").pop()

    ov_path = get_latest_overture_path()
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
        con.execute("SET memory_limit='650MB'; SET threads=4;")
        q_parts = (
            "SELECT id, names.primary, addresses[1].freeform, addresses[1].locality, ",
            "addresses[1].region, websites[1], phones[1], emails[1], socials ",
            f"FROM read_parquet('{ov_path}') ",
            "WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ? ",
            "AND (taxonomy.primary ILIKE ? OR taxonomy.primary ILIKE ? OR basic_category ILIKE ? ",
            "OR basic_category ILIKE ? OR names.primary ILIKE ? OR names.primary ILIKE ?)"
        )
        sql = "".join(q_parts)
        args = list((west, east, south, north, t1, t2, t1, t2, t1, t2))
        if region:
            sql = sql + " AND addresses[1].region = ?"
            args.append(region)
        rows = con.execute(sql + " LIMIT 4000", args).fetchall()
    except Exception:
        return {}

    leads = {}
    for pid, name, street, city, reg, site, phone, email, socials in rows:
        if not name:
            continue
        if not want_chamber and "chamber of commerce" in name.lower():
            continue
        site = (site or "").strip()
        if site and not site.startswith("http"):
            site = "https://" + site
        dom = normalize_domain(site)
        if dom and any(b in dom for b in NON_BIZ):
            continue
        s_list = list(socials) if socials is not None else list()
        fb = next((clean_social_url(u, "FB") for u in s_list if "facebook" in u.lower() or "fb.com" in u.lower()), "")
        ig = next((clean_social_url(u, "IG") for u in s_list if "instagram" in u.lower()), "")
        li = next((clean_social_url(u, "LI") for u in s_list if "linkedin" in u.lower()), "")
        key = dom or f"ov_{pid}"
        leads[key] = dict([
            ("Business Name", name.strip()), ("Location", ", ".join(x for x in (street, city, reg) if x)),
            ("Website", site), ("Seed Phone", phone or ""), ("Seed Email", email or ""),
            ("Seed FB", fb), ("Seed IG", ig), ("Seed LI", li), ("Leaders", list())
        ])
    return leads

def search_npi_registry(niche: str, hubs: list, st_code: str):
    nl = niche.lower()
    if not any(k in nl for k in HEALTH_KEYWORDS):
        return {}

    leads = {}
    tax_term = clean_niche_text(niche)
    cities = list(dict.fromkeys(h.split(",").pop(0).strip() for h in hubs[:18]))

    def query_npi(city_name):
        out = {}
        params = {
            "version": "2.1",
            "enumeration_type": "NPI-2",
            "taxonomy_description": tax_term,
            "limit": 200
        }
        if st_code and len(st_code) == 2 and st_code != "US":
            params["state"] = st_code
        if city_name:
            params["city"] = city_name
        try:
            res = requests.get(NPI_API_URL, params=params, timeout=8).json()
            for r in res.get("results", list()):
                basic = r.get("basic", {})
                b_name = (basic.get("organization_name") or "").strip().title()
                if not b_name:
                    continue
                addrs = r.get("addresses", list())
                loc_addr = next((a for a in addrs if a.get("address_purpose") == "LOCATION"), next(iter(addrs), {}))
                street = (loc_addr.get("address_1") or "").title()
                city = (loc_addr.get("city") or city_name).title()
                state = loc_addr.get("state") or st_code
                full_loc = ", ".join(x for x in (street, city, state) if x)

                ao_first = (basic.get("authorized_official_first_name") or "").strip().title()
                ao_last = (basic.get("authorized_official_last_name") or "").strip().title()
                ao_title = (basic.get("authorized_official_title_or_position") or "Authorized Official").strip().title()
                ao_phone = (basic.get("authorized_official_telephone_number") or loc_addr.get("telephone_number") or "").strip()

                leaders = list()
                if ao_first or ao_last:
                    leaders.append((f"{ao_first} {ao_last}".strip(), ao_title, ""))

                npi_num = str(r.get("number", ""))
                out[f"npi_{npi_num}"] = dict([
                    ("Business Name", b_name), ("Location", full_loc), ("Website", ""),
                    ("Seed Phone", ao_phone), ("Seed Email", ""),
                    ("Seed FB", ""), ("Seed IG", ""), ("Seed LI", ""),
                    ("Leaders", leaders)
                ])
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=10) as ex:
        for fut in as_completed(list(ex.submit(query_npi, c) for c in cities)):
            leads.update(fut.result())
    return leads

def search_live_web(niche: str, terms: list, hubs: list, has_loc: bool, region_lbl: str):
    leads = {}
    if DDGS is None:
        return leads

    clean_n = clean_niche_text(niche)
    unique_terms = list(dict.fromkeys(terms))[:5]
    queries = list()
    loc_tag = region_lbl if has_loc else "USA"
    for t in unique_terms:
        queries.extend((
            f'"{t}" {loc_tag} contact email',
            f'"{t}" {loc_tag} site:{LI_CO.rstrip("/")}',
            f'"{t}" {loc_tag} site:{FB_DOM.rstrip("/")}',
            f'"{t}" {loc_tag} site:{IG_DOM.rstrip("/")}',
            f'"{t}" {loc_tag} Owner OR Founder OR CEO OR Director site:{LI_IN.rstrip("/")}'
        ))
    for h in hubs[:22]:
        queries.extend((
            f'{clean_n} in {h}',
            f'{clean_n} {h} site:{IG_DOM.rstrip("/")} OR site:{FB_DOM.rstrip("/")} OR site:{LI_CO.rstrip("/")}'
        ))

    unique_qs = list(dict.fromkeys(queries))
    random.shuffle(unique_qs)
    dir_urls = list()

    def worker(qs):
        out = {}
        local_dirs = list()
        time.sleep(random.uniform(0.05, 0.35))
        try:
            with DDGS() as ddgs:
                for it in ddgs.text(qs, max_results=35):
                    href = it.get("href", "").strip()
                    title = it.get("title", "").strip()
                    body = it.get("body", "").strip()
                    if not href.startswith("http"):
                        continue
                    pw = urlparse(href)
                    dom = pw.netloc.lower().replace("www.", "")
                    ct = re.split(r"\s[\|\-\–\:]\s", title).pop(0).strip()
                    low = href.lower()
                    em = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", body)
                    ph = re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", body)
                    seed_em = next(iter(em), "")
                    seed_ph = next(iter(ph), "")

                    if LI_IN in low:
                        pts = list(x for x in re.split(r"\s[\|\-\–]\s", title) if x.strip().lower() != "linkedin")
                        slug = href.split(LI_IN).pop().strip("/").split("/").pop(0)
                        p_name = pts.pop(0).strip()[:50] if pts else "Profile Listed"
                        p_role = pts.pop(0).strip()[:55] if pts else "Executive / Director"
                        b_name = pts.pop(0).strip()[:65] if pts else f"{clean_n.title()} Group"
                        out[f"p_{slug.lower()}"] = dict([
                            ("Business Name", b_name), ("Location", region_lbl), ("Website", ""),
                            ("Seed Phone", seed_ph), ("Seed Email", seed_em), ("Seed FB", ""),
                            ("Seed IG", ""), ("Seed LI", ""),
                            ("Leaders", list(((p_name, p_role, href.split("?").pop(0).rstrip("/")),)))
                        ])
                    elif LI_CO in low:
                        clean_li = clean_social_url(href, "LI")
                        if clean_li:
                            slug = clean_li.split(LI_CO).pop().strip("/").split("/").pop(0)
                            out[f"li_{slug.lower()}"] = dict([
                                ("Business Name", (ct or slug.replace("-", " ").title())[:65]),
                                ("Location", region_lbl), ("Website", ""), ("Seed Phone", seed_ph),
                                ("Seed Email", seed_em), ("Seed FB", ""), ("Seed IG", ""),
                                ("Seed LI", clean_li), ("Leaders", list())
                            ])
                    elif FB_DOM in low or FB_SHORT in low:
                        clean_fb = clean_social_url(href, "FB")
                        if clean_fb:
                            part = urlparse(clean_fb).path.strip("/").split("/").pop(0)
                            if len(part) > 2:
                                out[f"fb_{part.lower()}"] = dict([
                                    ("Business Name", (ct or part.title())[:65]),
                                    ("Location", region_lbl), ("Website", ""), ("Seed Phone", seed_ph),
                                    ("Seed Email", seed_em), ("Seed FB", clean_fb), ("Seed IG", ""),
                                    ("Seed LI", ""), ("Leaders", list())
                                ])
                    elif IG_DOM in low:
                        clean_ig = clean_social_url(href, "IG")
                        if clean_ig:
                            part = urlparse(clean_ig).path.strip("/").split("/").pop(0)
                            if len(part) > 2:
                                out[f"ig_{part.lower()}"] = dict([
                                    ("Business Name", (ct or part.title())[:65]),
                                    ("Location", region_lbl), ("Website", ""), ("Seed Phone", seed_ph),
                                    ("Seed Email", seed_em), ("Seed FB", ""), ("Seed IG", clean_ig),
                                    ("Seed LI", ""), ("Leaders", list())
                                ])
                    elif dom and "." in dom and not dom.endswith((".edu", ".gov", ".dev")) and not any(b in dom for b in NON_BIZ):
                        tl = ct.lower()
                        if any(dh in tl for dh in DIRECTORY_HINTS):
                            local_dirs.append(href)
                            continue
                        if any(bw in tl for bw in BAD_TITLE_WORDS):
                            continue
                        out[dom] = dict([
                            ("Business Name", ct if 2 <= len(ct) <= 65 else dom.split(".").pop(0).replace("-", " ").title()),
                            ("Location", region_lbl), ("Website", f"{pw.scheme}://{pw.netloc}"),
                            ("Seed Phone", seed_ph), ("Seed Email", seed_em),
                            ("Seed FB", ""), ("Seed IG", ""), ("Seed LI", ""), ("Leaders", list())
                        ])
        except Exception:
            pass
        return out, local_dirs

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed(list(ex.submit(worker, q) for q in unique_qs[:45])):
            res_dict, found_dirs = fut.result()
            dir_urls.extend(found_dirs)
            for k, v in res_dict.items():
                if k not in leads:
                    leads[k] = v
                else:
                    for f in ("Website", "Seed Phone", "Seed Email", "Seed FB", "Seed IG", "Seed LI"):
                        if v.get(f) and not leads[k].get(f):
                            leads[k][f] = v[f]
                    if v.get("Leaders"):
                        leads[k]["Leaders"].extend(v["Leaders"])

    unique_dirs = list(dict.fromkeys(dir_urls))[:10]
    if unique_dirs:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for fut in as_completed(list(ex.submit(harvest_directory_links, u, region_lbl) for u in unique_dirs)):
                for k, v in fut.result().items():
                    if k not in leads:
                        leads[k] = v
    return leads

def search_osm(niche: str, hubs: list, place: dict = None):
    leads = {}
    clean_n = clean_niche_text(niche).lower()
    kws = list(stem_word(w) for w in re.findall(r"[a-z]{4,}", clean_n) if w not in ("the", "and", "for", "with"))
    matched_tags = resolve_osm_tags_dynamically(niche)

    coords = list()
    for h in hubs[:24]:
        try:
            city = h.split(",").pop(0).strip()
            geo = requests.get(
                METEO_URL,
                params={"name": city, "count": 1, "language": "en", "format": "json"},
                timeout=4
            ).json()
            rlist = geo.get("results") or list()
            if rlist:
                fg = next(iter(rlist))
                coords.append((fg["latitude"], fg["longitude"], h))
        except Exception:
            pass

    if len(coords) == 1 and place and "lat" in place and "lon" in place:
        clat, clon = float(place["lat"]), float(place["lon"])
        base_lbl = coords[0][2]
        for dlat, dlon in ((0.14, 0), (-0.14, 0), (0, 0.14), (0, -0.14), (0.11, 0.11), (-0.11, -0.11)):
            coords.append((clat + dlat, clon + dlon, base_lbl))

    def worker(idx_item):
        idx, (lat, lon, hub_lbl) = idx_item
        out = {}
        try:
            clauses = list()
            if matched_tags:
                clauses.extend(f'nwr["{k}"="{v}"](around:45000,{lat},{lon});' for k, v in matched_tags[:4])
            if kws:
                pat = "|".join(re.escape(w) for w in kws[:2])
                clauses.append(f'nwr["name"~"{pat}",i](around:45000,{lat},{lon});')
            if not clauses:
                return out

            oq = f"[out:json][timeout:18];({''.join(clauses)});out center 1500;"
            res = requests.post(OVERPASS_URLS[idx % 2], data={"data": oq}, timeout=18).json()
            for el in res.get("elements", list()):
                t = el.get("tags", {})
                name = t.get("name", "").strip()
                if not name:
                    continue
                site = t.get("website") or t.get("contact:website") or t.get("url") or ""
                if site and not site.startswith("http"):
                    site = "https://" + site
                dom = normalize_domain(site)
                if dom and any(b in dom for b in NON_BIZ):
                    continue
                addr = ", ".join(x for x in (t.get("addr:street"), t.get("addr:city") or hub_lbl, t.get("addr:state")) if x)
                out[dom or f"osm_{el.get('id')}"] = dict([
                    ("Business Name", name), ("Location", addr or hub_lbl), ("Website", site),
                    ("Seed Phone", t.get("phone") or t.get("contact:phone") or ""),
                    ("Seed Email", t.get("email") or t.get("contact:email") or ""),
                    ("Seed FB", clean_social_url(t.get("contact:facebook") or t.get("facebook") or "", "FB")),
                    ("Seed IG", clean_social_url(t.get("contact:instagram") or t.get("instagram") or "", "IG")),
                    ("Seed LI", clean_social_url(t.get("contact:linkedin") or t.get("linkedin") or "", "LI")),
                    ("Leaders", list())
                ])
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=12) as ex:
        for fut in as_completed(list(ex.submit(worker, (i, c)) for i, c in enumerate(coords))):
            leads.update(fut.result())
    return leads


