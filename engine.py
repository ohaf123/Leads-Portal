import re
import json
import random
from urllib.parse import urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor
import requests
from bs4 import BeautifulSoup
from discovery import (
    DDGS, NON_BIZ, LI_IN, LI_CO, FB_DOM, IG_DOM,
    normalize_domain, clean_social_url, parse_query, find_place,
    search_overture, search_npi_registry, search_live_web, search_osm
)

USER_AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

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

def discover_all_businesses(niche: str, terms: list, hubs: list, has_loc: bool, region_lbl: str):
    place = find_place(f"{niche} in {region_lbl}" if has_loc else niche, region_lbl)
    st_code = ""
    if place and place.get("address", {}).get("country_code") == "us":
        st_code = place.get("address", {}).get("ISO3166-2-lvl4", "").split("-").pop()

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_ov = pool.submit(search_overture, place, terms)
        f_npi = pool.submit(search_npi_registry, niche, hubs, st_code)
        f_web = pool.submit(search_live_web, niche, terms, hubs, has_loc, region_lbl)
        f_osm = pool.submit(search_osm, niche, hubs, place)
        ov_res = f_ov.result()
        npi_res = f_npi.result()
        web_res = f_web.result()
        osm_res = f_osm.result()

    merged = {}
    for source_dict in (ov_res, npi_res, web_res, osm_res):
        for k, v in source_dict.items():
            if k not in merged:
                merged[k] = v
            else:
                for field in ("Website", "Seed Phone", "Seed Email", "Seed FB", "Seed IG", "Seed LI"):
                    if v.get(field) and not merged[k].get(field):
                        merged[k][field] = v[field]
                if v.get("Leaders"):
                    merged[k].setdefault("Leaders", list()).extend(v["Leaders"])
    return merged

def resolve_website_via_search(biz_name: str, location: str) -> str:
    if DDGS is None or not biz_name or len(biz_name) < 3:
        return ""
    clean_name = re.sub(r"\s*[\|\-\–\:]\s*.*$", "", biz_name).strip()
    if len(clean_name) < 3 or "group" in clean_name.lower():
        return ""
    city = location.split(",").pop(0).strip() if location else ""
    q = f'"{clean_name}" {city} official website'.strip()
    try:
        with DDGS() as ddgs:
            for it in ddgs.text(q, max_results=5):
                href = it.get("href", "").strip()
                if not href.startswith("http"):
                    continue
                pw = urlparse(href)
                dom = normalize_domain(href)
                if dom and "." in dom and not any(b in dom for b in NON_BIZ):
                    return f"{pw.scheme}://{pw.netloc}"
    except Exception:
        pass
    return ""

def find_domain_email_via_search(domain: str) -> str:
    if DDGS is None or not domain or "." not in domain:
        return ""
    try:
        with DDGS() as ddgs:
            for it in ddgs.text(f'"@{domain}" email OR contact', max_results=4):
                blob = f"{it.get('title', '')} {it.get('body', '')}"
                hits = re.findall(rf"\b[a-zA-Z0-9._%+\-]+@{re.escape(domain)}\b", blob, re.I)
                if hits:
                    return next(iter(hits)).lower().strip()
    except Exception:
        pass
    return ""

def extract_json_ld_contacts(soup: BeautifulSoup):
    emails = list()
    phones = list()
    socials = list()

    def walk(obj):
        if isinstance(obj, dict):
            em = obj.get("email")
            if isinstance(em, str) and "@" in em:
                emails.append(em.replace("mailto:", "").strip())
            tel = obj.get("telephone")
            if isinstance(tel, str):
                phones.append(tel.strip())
            same_as = obj.get("sameAs")
            if isinstance(same_as, str):
                socials.append(same_as.strip())
            elif isinstance(same_as, list):
                for s in same_as:
                    if isinstance(s, str):
                        socials.append(s.strip())
            for val in obj.values():
                walk(val)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            walk(json.loads(raw))
        except Exception:
            pass
    return emails, phones, socials

def extract_leaders_from_page(text: str, soup: BeautifulSoup):
    found = list()
    seen = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if LI_IN in href.lower():
            pli = href.split("?").pop(0).rstrip("/")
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

def extract_socials_from_html(html: str, soup: BeautifulSoup, soc: dict, extra_urls: list = None):
    urls = list(extra_urls) if extra_urls else list()
    urls.extend(a["href"].strip() for a in soup.find_all("a", href=True))
    urls.extend(re.findall(
        r'https?://(?:www\.)?(?:linkedin\.com|instagram\.com|facebook\.com|fb\.com|threads\.net)/[^"\'\s<>\\]+',
        html,
        re.IGNORECASE
    ))
    for u in urls:
        if not soc["LI"]:
            soc["LI"] = clean_social_url(u, "LI")
        if not soc["FB"]:
            soc["FB"] = clean_social_url(u, "FB")
        if not soc["IG"]:
            soc["IG"] = clean_social_url(u, "IG")
        if not soc["TH"]:
            soc["TH"] = clean_social_url(u, "TH")
    return soc

def find_missing_socials_via_search(biz_name: str, location: str, soc: dict):
    if DDGS is None:
        return soc
    missing_sites = list()
    if not soc["LI"]:
        missing_sites.append("site:" + LI_CO.rstrip("/"))
    if not soc["FB"]:
        missing_sites.append("site:" + FB_DOM.rstrip("/"))
    if not soc["IG"]:
        missing_sites.append("site:" + IG_DOM.rstrip("/"))
    if not missing_sites:
        return soc

    city = location.split(",").pop(0).strip() if location else ""
    q = f'"{biz_name}" {city} ({" OR ".join(missing_sites)})'.strip()
    try:
        with DDGS() as ddgs:
            for it in ddgs.text(q, max_results=6):
                href = it.get("href", "")
                if not soc["LI"]:
                    soc["LI"] = clean_social_url(href, "LI")
                if not soc["FB"]:
                    soc["FB"] = clean_social_url(href, "FB")
                if not soc["IG"]:
                    soc["IG"] = clean_social_url(href, "IG")
    except Exception:
        pass
    return soc

def scrape_facebook_about_email(fb_url: str):
    if not fb_url:
        return "", ""
    try:
        path = urlparse(fb_url).path.rstrip("/")
        if not path:
            return "", ""
        mbasic = "https://" + "mbasic." + "facebook.com" + f"{path}/about"
        r = requests.get(
            mbasic,
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 Chrome/124.0.0.0 Mobile Safari/537.36"},
            timeout=2.2
        )
        if r.status_code == 200:
            ems = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", r.text)
            valid_e = list(e.lower() for e in ems if "facebook.com" not in e.lower())
            phs = re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", r.text)
            return next(iter(valid_e), ""), next(iter(phs), "")
    except Exception:
        pass
    return "", ""

def enrich_lead(lead: dict, use_social_fallback: bool = True):
    base = lead.get("Website", "").strip()
    if not base and use_social_fallback:
        base = resolve_website_via_search(lead.get("Business Name", ""), lead.get("Location", ""))
        if base:
            lead["Website"] = base

    txt, html = "", ""
    json_emails = list()
    json_phones = list()
        soc = dict([
        ("LI", clean_social_url(lead.get("Seed LI", ""), "LI")),
        ("FB", clean_social_url(lead.get("Seed FB", ""), "FB")),
        ("IG", clean_social_url(lead.get("Seed IG", ""), "IG")),
        ("TH", "")
    ])
    leaders = list(lead.get("Leaders", list()))

    if base:
        hdrs = get_headers()
        visited = set()
        pages_to_check = list((base.rstrip("/"),)) + list(
            urljoin(base, p).rstrip("/") for p in ("/contact", "/contact-us", "/about", "/about-us", "/team")
        )
        for target_url in pages_to_check:
            if target_url in visited:
                continue
            visited.add(target_url)
            try:
                r = requests.get(target_url, headers=hdrs, timeout=3.2)
                if r.status_code == 200:
                    html += " " + r.text
                    soup = BeautifulSoup(r.text, "html.parser")
                    ptxt = soup.get_text(" ", strip=True)
                    txt += " " + ptxt

                    if target_url == base.rstrip("/") and soup.title and soup.title.string:
                        real_t = re.split(r"\s[\|\-\–\—\:]\s", soup.title.string.strip()).pop(0).strip()
                        if 2 <= len(real_t) <= 65 and lead["Business Name"].lower() in base.lower():
                            lead["Business Name"] = real_t

                    j_em, j_ph, j_soc = extract_json_ld_contacts(soup)
                    json_emails.extend(j_em)
                    json_phones.extend(j_ph)

                    page_leaders = extract_leaders_from_page(ptxt, soup)
                    if page_leaders:
                        leaders.extend(page_leaders)

                    soc = extract_socials_from_html(r.text, soup, soc, j_soc)

                    if target_url == base.rstrip("/"):
                        for a in soup.find_all("a", href=True):
                            fu = urljoin(base, a["href"].strip()).split("#").pop(0).rstrip("/")
                            if urlparse(fu).netloc == urlparse(base).netloc and any(k in fu.lower() for k in ("/contact", "/about", "/team")):
                                if fu not in pages_to_check:
                                    pages_to_check.insert(1, fu)

                    has_em = ("@" in (txt + " " + html)) or bool(json_emails)
                    if has_em and sum(bool(v) for v in (soc["LI"], soc["FB"], soc["IG"])) >= 2:
                        break
            except Exception:
                pass

    if use_social_fallback and sum(bool(v) for v in (soc["LI"], soc["FB"], soc["IG"])) < 2:
        soc = find_missing_socials_via_search(lead["Business Name"], lead.get("Location", ""), soc)

    clean_leaders = list()
    seen_l = set()
    for name, role, pli in leaders:
        key = (name.lower() or pli.lower())
        if key and key not in seen_l:
            seen_l.add(key)
            clean_leaders.append((name or "Profile Listed", role or "Executive", pli))

    first_leader = clean_leaders.pop(0) if clean_leaders else None
    second_leader = clean_leaders.pop(0) if clean_leaders else None

    p1_name = first_leader[0] if first_leader else "Not Listed"
    p1_role = first_leader[1] if first_leader else "Not Listed"
    p1_li = (first_leader[2] or "Not Found") if first_leader else "Not Found"
    p2_str = f"{second_leader[0]} ({second_leader[1]})" if second_leader else "None"

    raw_p = (
        (list((lead["Seed Phone"],)) if lead.get("Seed Phone") else list())
        + json_phones
        + re.findall(r'href=["\']tel:([^"\']+)["\']', html, re.I)
        + re.findall(r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}", txt)
    )
    phones = list()
    seen_p = set()
    for m in raw_p:
        d = re.sub(r"\D", "", m)
        if len(d) == 11 and d.startswith("1"):
            d = d[1:]
        if len(d) == 10 and len(set(d)) > 2 and d not in seen_p:
            seen_p.add(d)
            phones.append(f"({d[:3]}) {d[3:6]}-{d[6:]}")

    norm_txt = re.sub(r"\s*(?:\[at\]|\(at\)|\s+at\s+)\s*", "@", txt, flags=re.I)
    norm_txt = re.sub(r"\s*(?:\[dot\]|\(dot\))\s*", ".", norm_txt, flags=re.I)

    emails = list()
    seen_e = set()
    seed_list = (list((lead["Seed Email"],)) if lead.get("Seed Email") else list()) + json_emails
    for se in seed_list:
        if se and "@" in se:
            sel = se.lower().strip()
            if sel not in seen_e:
                seen_e.add(sel)
                emails.append(sel)

    mailto_hits = re.findall(r"mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})", html, re.I)
    all_em_hits = mailto_hits + re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", norm_txt + " " + html)

    for em in all_em_hits:
        el = em.lower().strip().rstrip(".")
        if (
            el not in seen_e
            and not any(el.endswith(x) for x in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js"))
            and not any(b in el for b in ("example.com", "sentry.io", "wixpress.com", "@2x", "@3x", "domain.com", "email.com", "facebook.com"))
            and len(el) <= 65
        ):
            seen_e.add(el)
            emails.append(el)

    if not emails and base and use_social_fallback:
        dom_em = find_domain_email_via_search(normalize_domain(base))
        if dom_em:
            emails.append(dom_em)

    if not emails and soc["FB"]:
        fb_em, fb_ph = scrape_facebook_about_email(soc["FB"])
        if fb_em:
            emails.append(fb_em)
        if not phones and fb_ph:
            phones.append(fb_ph)

    social_count = sum(bool(v) for v in (soc["LI"], soc["FB"], soc["IG"], soc["TH"]))

    return dict([
        ("Business Name", lead["Business Name"]),
        ("Primary Decision-Maker", p1_name),
        ("Role / Responsibility", p1_role),
        ("Personal LinkedIn", p1_li),
        ("Alt Decision-Maker", p2_str),
        ("Location", lead.get("Location", "")),
        ("Website", base or "Not Listed"),
        ("Phone Number", next(iter(phones), "Not Found")),
        ("Alt Phone", ", ".join(phones[1:3]) if len(phones) > 1 else "None"),
        ("Public Email", next(iter(emails), "Not Found")),
        ("Alt Email", ", ".join(emails[1:3]) if len(emails) > 1 else "None"),
        ("Company LinkedIn", soc["LI"] or "Not Found"),
        ("Facebook", soc["FB"] or "Not Found"),
        ("Instagram", soc["IG"] or "Not Found"),
        ("Threads", soc["TH"] or "Not Found"),
        ("Social Count", social_count),
        ("Has Social", bool(social_count > 0 or p1_li != "Not Found"))
    ])

