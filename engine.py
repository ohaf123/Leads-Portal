import re
import random
from urllib.parse import urlparse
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
    "indeed.com", "glassdoor.com", "bloomberg.com", "forbes.com", "mapquest.com"
)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
]

ROLE_PATTERN = (
    r"(Owner|Co-Founder|Founder|Chief Executive Officer|CEO|President|Managing Director|"
    r"Executive Director|Associate Director|Administrator|Practice Manager|Principal|General Manager)"
)
PERSON_BEFORE_ROLE = re.compile(
    rf"\b([A-Z][a-z]{{1,15}}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{{1,18}})\s*(?:,|\-|\–|\||is\s+the|is)?\s*\b{ROLE_PATTERN}\b"
)
ROLE_BEFORE_PERSON = re.compile(
    rf"\b{ROLE_PATTERN}\s*(?::|\-|\–|\||,)?\s*\b([A-Z][a-z]{{1,15}}\s+(?:[A-Z]\.\s+)?[A-Z][a-z]{{1,18}})\b"
)

BAD_NAME_WORDS = {"our ", "the ", "meet ", "about ", "contact ", "home ", "read ", "view ", "click ", "learn "}

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }

def parse_query(raw_q: str, sector_choice: str = "All / Single Keyword Search", state_choice: str = "All U.S. States (Nationwide)"):
    q = raw_q.strip()
    ql = q.lower()
    terms = [q] if q else []

    if sector_choice in NAICS_SECTORS:
        sub_terms = NAICS_SECTORS[sector_choice]
        terms = [f"{q} {t}".strip() for t in sub_terms[:4]] if q else sub_terms

    matched_state = None
    if state_choice != "All U.S. States (Nationwide)":
        st_lower = state_choice.split("(")[0].strip().lower()
        if st_lower in USA_STATE_HUBS:
            matched_state = st_lower

    if not matched_state:
        for st_name in US_STATES_MAP:
            if re.search(rf"\b{re.escape(st_name)}\b", ql):
                matched_state = st_name
                q = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(st_name)}\b", "", q, flags=re.I).strip(" ,-")
                break

    if matched_state:
        hubs = USA_STATE_HUBS.get(matched_state, DEFAULT_TOP_HUBS)
        region_lbl = matched_state.title()
        st_code = US_STATES_MAP.get(matched_state, "US")
        niche = q or (terms[0] if terms else "business")
        return niche, terms or [niche], hubs, region_lbl, st_code, True

    parts = re.split(r"\b(?:in|near|around)\b", q, maxsplit=1, flags=re.I)
    if len(parts) == 2 and parts[1].strip():
        niche = parts[0].strip()
        city_str = parts[1].strip()
        return niche, [niche], [city_str], city_str, "US", True

    hubs = list(DEFAULT_TOP_HUBS)
    random.shuffle(hubs)
    niche = q or (terms[0] if terms else "business")
    return niche, terms or [niche], hubs[:15], "USA Nationwide", "US", False

def search_live_web(niche: str, terms: list, hubs: list, has_loc: bool, region_lbl: str):
    leads = {}
    if DDGS is None:
        return leads

    queries = []
    loc_tag = region_lbl if has_loc else "USA"
    for t in terms[:4]:
        queries.extend([
            f'"{t}" {loc_tag} official website contact',
            f'"{t}" {loc_tag} Owner OR Founder OR CEO OR "Executive Director" OR Administrator site:linkedin.com/in',
            f'"{t}" {loc_tag} site:linkedin.com/company',
            f'"{t}" {loc_tag} site:facebook.com',
            f'"{t}" {loc_tag} site:instagram.com'
        ])
    for h in hubs[:8]:
        queries.append(f'{niche} in {h}')

    unique_qs = list(dict.fromkeys(queries))
    random.shuffle(unique_qs)

    def worker(qs):
        out = {}
        try:
            with DDGS() as ddgs:
                for it in ddgs.text(qs, max_results=30):
                    href = it.get("href", "").strip()
                    title = it.get("title", "").strip()
                    body = it.get("body", "").strip()
                    if not href.startswith("http"):
                        continue
                    pw = urlparse(href)
                    dom = pw.netloc.lower().replace("www.", "")
                    ct = re.split(r"\s[\|\-\–\:]\s", title)[0].strip()
                    low = href.lower()

                    if "linkedin.com/in/" in low:
                        pts = [x for x in re.split(r"\s[\|\-\–]\s", title) if x.strip().lower() != "linkedin"]
                        slug = href.split("linkedin.com/in/")[-1].strip("/").split("/")[0]
                        p_name = pts[0].strip()[:50]
                        p_role = pts[1].strip()[:55] if len(pts) > 1 else "Executive / Director"
                        b_name = pts[2].strip()[:65] if len(pts) > 2 else f"{niche.title()} Group"
                        out[f"p_{slug.lower()}"] = {
                            "Business Name": b_name,
                            "Location": region_lbl,
                            "Website": "",
                            "Seed Phone": "",
                            "Seed Email": "",
                            "Seed FB": "",
                            "Seed IG": "",
                            "Seed LI": "",
                            "Leaders": [(p_name, p_role, href.split("?")[0].rstrip("/"))]
                        }
                    elif "linkedin.com/company/" in low:
                        slug = href.split("linkedin.com/company/")[-1].strip("/").split("/")[0]
                        out[f"c_{slug.lower()}"] = {
                            "Business Name": (ct or slug.replace("-", " ").title())[:65],
                            "Location": region_lbl,
                            "Website": "",
                            "Seed Phone": "",
                            "Seed Email": "",
                            "Seed FB": "",
                            "Seed IG": "",
                            "Seed LI": href.split("?")[0].rstrip("/"),
                            "Leaders": []
                        }
                    elif ("facebook.com" in low or "instagram.com" in low) and "/posts/" not in low and "/p/" not in low:
                        is_fb = "facebook.com" in low
                        part = pw.path.strip("/").split("/")[0]
                        if len(part) > 2:
                            out[f"s_{part.lower()}"] = {
                                "Business Name": (ct or part.title())[:65],
                                "Location": region_lbl,
                                "Website": "",
                                "Seed Phone": "",
                                "Seed Email": "",
                                "Seed FB": href.split("?")[0].rstrip("/") if is_fb else "",
                                "Seed IG": href.split("?")[0].rstrip("/") if not is_fb else "",
                                "Seed LI": "",
                                "Leaders": []
                            }
                    elif dom and "." in dom and not any(b in dom for b in NON_BIZ):
                        em = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", body)
                        ph = re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", body)
                        out[dom] = {
                            "Business Name": ct if 2 <= len(ct) <= 65 else dom.split(".")[0].replace("-", " ").title(),
                            "Location": region_lbl,
                            "Website": f"{pw.scheme}://{pw.netloc}",
                            "Seed Phone": ph[0] if ph else "",
                            "Seed Email": em[0] if em else "",
                            "Seed FB": "",
                            "Seed IG": "",
                            "Seed LI": "",
                            "Leaders": []
                        }
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=10) as ex:
        for fut in as_completed([ex.submit(worker, q) for q in unique_qs[:20]]):
            for k, v in fut.result().items():
                if k not in leads:
                    leads[k] = v
                else:
                    for f in ("Website", "Seed Phone", "Seed Email", "Seed FB", "Seed IG", "Seed LI"):
                        if v.get(f) and not leads[k].get(f):
                            leads[k][f] = v[f]
                    if v.get("Leaders"):
                        leads[k]["Leaders"].extend(v["Leaders"])
    return leads

def search_osm(niche: str, hubs: list):
    leads = {}
    stops = {"in", "the", "and", "for", "of", "services", "service", "agency", "company", "solutions", "group", "inc", "llc", "usa"}
    kws = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stops]
    mirrors = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

    def worker(idx_hub):
        idx, hub = idx_hub
        out = {}
        try:
            city = hub.split(",")[0].strip()
            geo = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city, "count": 1, "language": "en", "format": "json"},
                timeout=4
            ).json()
            if not geo.get("results"):
                return out
            lat = geo["results"][0]["latitude"]
            lon = geo["results"][0]["longitude"]
            oq = f'[out:json][timeout:15];(node(around:35000,{lat},{lon})["name"]["website"];way(around:35000,{lat},{lon})["name"]["website"];node(around:35000,{lat},{lon})["name"]["phone"];);out center 800;'
            res = requests.post(mirrors[idx % 2], data={"data": oq}, timeout=16).json()
            for el in res.get("elements", []):
                t = el.get("tags", {})
                name = t.get("name", "").strip()
                if not name:
                    continue
                if kws and not any(k in " ".join(str(v).lower() for v in t.values()) for k in kws):
                    continue
                site = t.get("website") or t.get("contact:website") or ""
                if site and not site.startswith("http"):
                    site = "https://" + site
                dom = urlparse(site).netloc.lower().replace("www.", "") if site else ""
                if dom and any(b in dom for b in NON_BIZ):
                    continue
                addr = ", ".join(x for x in (t.get("addr:street"), t.get("addr:city"), t.get("addr:state")) if x)
                out[dom or f"osm_{el.get('id')}"] = {
                    "Business Name": name,
                    "Location": addr or hub,
                    "Website": site,
                    "Seed Phone": t.get("phone") or t.get("contact:phone") or "",
                    "Seed Email": t.get("email") or t.get("contact:email") or "",
                    "Seed FB": t.get("contact:facebook") or "",
                    "Seed IG": t.get("contact:instagram") or "",
                    "Seed LI": t.get("contact:linkedin") or "",
                    "Leaders": []
                }
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=10) as ex:
        for fut in as_completed([ex.submit(worker, (i, h)) for i, h in enumerate(hubs[:12])]):
            leads.update(fut.result())
    return leads

def extract_leaders_from_page(text: str, soup: BeautifulSoup):
    found = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if "linkedin.com/in/" in href.lower():
            pli = href.split("?")[0].rstrip("/")
            anchor = a.get_text(" ", strip=True)
            name = anchor if (4 <= len(anchor) <= 40 and "linkedin" not in anchor.lower()) else ""
            if pli not in seen:
                seen.add(pli)
                found.append((name, "Executive / Director", pli))

    for m in PERSON_BEFORE_ROLE.finditer(text):
        cand, role = m.group(1).strip(), m.group(2).strip()
        if not any(b in cand.lower() for b in BAD_NAME_WORDS) and cand.lower() not in seen:
            seen.add(cand.lower())
            found.append((cand, role, ""))

    for m in ROLE_BEFORE_PERSON.finditer(text):
        role, cand = m.group(1).strip(), m.group(2).strip()
        if not any(b in cand.lower() for b in BAD_NAME_WORDS) and cand.lower() not in seen:
            seen.add(cand.lower())
            found.append((cand, role, ""))

    return found

def enrich_lead(lead: dict):
    base = lead.get("Website", "")
    txt, html = "", ""
    soc = {
        "LI": lead.get("Seed LI", ""),
        "FB": lead.get("Seed FB", ""),
        "IG": lead.get("Seed IG", ""),
        "TH": ""
    }
    leaders = list(lead.get("Leaders", []))

    if base:
        hdrs = get_headers()
        for path in ("", "/about", "/about-us", "/team", "/leadership", "/staff", "/contact"):
            try:
                r = requests.get(base.rstrip("/") + path, headers=hdrs, timeout=2.2)
                if r.status_code == 200:
                    html += " " + r.text
                    soup = BeautifulSoup(r.text, "html.parser")
                    ptxt = soup.get_text(" ", strip=True)
                    txt += " " + ptxt

                    page_leaders = extract_leaders_from_page(ptxt, soup)
                    if page_leaders:
                        leaders.extend(page_leaders)

                    for a in soup.find_all("a", href=True):
                        u = a["href"].strip()
                        lu = u.lower()
                        if any(j in lu for j in ("/sharer", "/share", "/intent/", "/plugins/", "/groups/")):
                            continue
                        cu = u.split("?")[0].rstrip("/")
                        if "linkedin.com/company" in lu and not soc["LI"]:
                            soc["LI"] = cu
                        elif ("facebook.com" in lu or "fb.com" in lu) and not soc["FB"] and not lu.endswith(("facebook.com", "fb.com")):
                            soc["FB"] = cu
                        elif "instagram.com" in lu and not soc["IG"] and not lu.endswith("instagram.com"):
                            soc["IG"] = cu
                        elif "threads.net/" in lu and not soc["TH"] and not lu.endswith("threads.net"):
                            soc["TH"] = cu

                    if path in ("/about", "/team") and len(leaders) >= 2 and any(soc.values()) and "@" in txt:
                        break
            except Exception:
                pass

    clean_leaders = []
    seen_l = set()
    for name, role, pli in leaders:
        key = (name.lower() or pli.lower())
        if key and key not in seen_l:
            seen_l.add(key)
            clean_leaders.append((name or "Profile Listed", role or "Executive", pli))

    p1_name = clean_leaders[0][0] if len(clean_leaders) > 0 else "Not Listed"
    p1_role = clean_leaders[0][1] if len(clean_leaders) > 0 else "Not Listed"
    p1_li = clean_leaders[0][2] if (len(clean_leaders) > 0 and clean_leaders[0][2]) else "Not Found"
    p2_str = f"{clean_leaders[1][0]} ({clean_leaders[1][1]})" if len(clean_leaders) > 1 else "None"

    raw_p = (
        ([lead["Seed Phone"]] if lead.get("Seed Phone") else [])
        + re.findall(r'href=["\']tel:([^"\']+)["\']', html, re.I)
        + re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", txt)
    )
    phones = []
    seen_p = set()
    for m in raw_p:
        d = re.sub(r"\D", "", m)
        if len(d) == 11 and d.startswith("1"):
            d = d[1:]
        if len(d) == 10 and len(set(d)) > 2 and d not in seen_p:
            seen_p.add(d)
            phones.append(f"({d[:3]}) {d[3:6]}-{d[6:]}")

    emails = []
    seen_e = set()
    if lead.get("Seed Email") and "@" in lead["Seed Email"]:
        se = lead["Seed Email"].lower().strip()
        seen_e.add(se)
        emails.append(se)
    for em in re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", txt + " " + html):
        el = em.lower().strip().rstrip(".")
        if (
            el not in seen_e
            and not any(el.endswith(x) for x in (".png", ".jpg", ".gif", ".svg", ".webp", ".css", ".js"))
            and not any(b in el for b in ("example.com", "sentry.io", "wixpress.com", "@2x", "domain.com"))
        ):
            seen_e.add(el)
            emails.append(el)

    return {
        "Business Name": lead["Business Name"],
        "Primary Decision-Maker": p1_name,
        "Role / Responsibility": p1_role,
        "Personal LinkedIn": p1_li,
        "Alt Decision-Maker": p2_str,
        "Location": lead.get("Location", ""),
        "Website": base or "Not Listed",
        "Phone Number": phones[0] if phones else "Not Found",
        "Alt Phone": ", ".join(phones[1:3]) if len(phones) > 1 else "None",
        "Public Email": emails[0] if emails else "Not Found",
        "Alt Email": ", ".join(emails[1:3]) if len(emails) > 1 else "None",
        "Company LinkedIn": soc["LI"] or "Not Found",
        "Facebook": soc["FB"] or "Not Found",
        "Instagram": soc["IG"] or "Not Found",
        "Threads": soc["TH"] or "Not Found",
        "Has Social": bool(any(soc.values()) or p1_li != "Not Found")
    }
