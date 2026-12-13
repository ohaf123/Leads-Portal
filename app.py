import streamlit as st
import re, requests, pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="The Home of Data", page_icon="🔎", layout="wide")
st.title("🔎 The Home of Data")
st.caption("Dual-Engine Universal B2B Search (Multi-City Map Registry + Live Web & Social Deep-Crawler)")

query_input = st.text_input("Search Bar", label_visibility="collapsed", placeholder="e.g., home care agencies in California, dental clinics in Pakistan, software houses in UAE")
c1, c2, c3 = st.columns(3)
only_verified = c1.checkbox("Hide empty rows (require Phone, Email, or Socials)", value=True)
hunt_owners = c2.checkbox("Deep-Hunt Owner / Founder / CEO + Socials", value=True)
scan_limit = c3.slider("Max businesses to extract", 20, 120, 60)

HUBS = {
    'california': ['Los Angeles', 'San Francisco', 'San Diego', 'Sacramento', 'San Jose'], 'texas': ['Houston', 'Dallas', 'Austin', 'San Antonio', 'Fort Worth'],
    'florida': ['Miami', 'Orlando', 'Tampa', 'Jacksonville'], 'new york': ['New York', 'Brooklyn', 'Buffalo'], 'usa': ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Miami'],
    'pakistan': ['Islamabad', 'Lahore', 'Karachi', 'Rawalpindi', 'Faisalabad'], 'uae': ['Dubai', 'Abu Dhabi', 'Sharjah'], 'uk': ['London', 'Manchester', 'Birmingham', 'Leeds'],
    'saudi arabia': ['Riyadh', 'Jeddah', 'Dammam'], 'canada': ['Toronto', 'Vancouver', 'Montreal', 'Calgary'], 'australia': ['Sydney', 'Melbourne', 'Brisbane', 'Perth'], 'india': ['Mumbai', 'Delhi', 'Bangalore']
}
BLOCKED = ('yelp.', 'yellowpages.', 'facebook.', 'instagram.', 'linkedin.', 'twitter.', 'x.com', 'google.', 'bing.', 'microsoft.', 'mapquest.', 'bbb.org', 'care.com', 'caring.com', 'indeed.', 'reddit.', 'wikipedia.', 'angi.', 'healthgrades.', 'zocdoc.', 'homes.com', 'zillow.', 'realtor.', 'amazon.', 'zoominfo.', 'apollo.io', 'dnb.com', 'aeroleads.', 'lusha.', 'rocketreach.', 'hunter.io', 'clutch.co', 'goodfirms.co', 'bark.com', 'thumbtack.')
EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}')
EXEC_RE = re.compile(r'([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})\s*[-–|,:]\s*(?:Founder|Co-Founder|CEO|Chief Executive Officer|Owner|President|Managing Director)', re.I)

def extract_contacts(text, emails, phones):
    for em in EMAIL_RE.findall(text):
        e = em.lower().strip()
        if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff')) and not any(b in e for b in ['sentry', 'example.com', 'wixpress', 'domain.com', 'noreply', 'no-reply', 'doe@']) and not (len(e.split('@')[0]) > 25 and re.fullmatch(r'[0-9a-f]+', e.split('@')[0])): emails.add(e)
    for ph in PHONE_RE.findall(text):
        p = ph.strip(); d = re.sub(r'\D', '', p)
        if '.' not in p and not re.match(r'^20\d{2}-\d{2}-\d{2}', p) and len(set(d)) > 3 and not any(f in d for f in ['1234567', '0000000', '9999999', '55501']): phones.add(p)

def dual_discover(raw_q, limit):
    found = {}
    clean_q = re.sub(r'^[•\-\*\s]+', '', raw_q).strip()
    parts = re.split(r'\s+(?:in|near|across)\s+', clean_q, maxsplit=1, flags=re.I)
    niche = parts[0].strip() if len(parts) == 2 else clean_q
    loc = parts[1].strip() if len(parts) == 2 else ""
    target_cities = HUBS.get(loc.lower(), [loc] if loc else [])
    for city in target_cities:
        if len(found) >= limit: break
        try:
            geo = requests.get("".join(["https://", "geocoding-api.", "open-meteo.com", "/v1/search"]), params={'name': city, 'count': 1, 'format': 'json'}, timeout=6).json().get('results', [])
            if geo:
                lat, lon = geo[0]['latitude'], geo[0]['longitude']
                kw = max(niche.split(), key=len)
                osm_q = f'[out:json][timeout:12];(nwr["name"]["amenity"~"{kw}",i](around:25000,{lat},{lon});nwr["name"]["shop"~"{kw}",i](around:25000,{lat},{lon});nwr["name"]["office"~"{kw}",i](around:25000,{lat},{lon});nwr["name"]["healthcare"~"{kw}",i](around:25000,{lat},{lon});nwr["name"]["name"~"{kw}",i](around:25000,{lat},{lon}););out center 50;'
                r = requests.post("".join(["https://", "overpass-api.de", "/api/interpreter"]), data={'data': osm_q}, timeout=12)
                if r.status_code == 200 and r.text.strip().startswith('{'):
                    for el in r.json().get('elements', []):
                        t = el.get('tags', {}); nm = t.get('name', '').strip()
                        web = (t.get('website') or t.get('contact:website') or '').strip()
                        if web and not web.startswith('http'): web = 'http://' + web
                        if nm and nm not in found: found[nm] = {'name': nm, 'url': web, 'phone': t.get('phone') or t.get('contact:phone') or '', 'email': t.get('email') or '', 'snip': ''}
        except Exception: pass
    queries = [f"{niche} {c}" for c in target_cities] if target_cities else [clean_q]
    for q_str in queries:
        if len(found) >= limit: break
        try:
            with DDGS() as ddgs:
                for r in ddgs.text(f"{q_str} contact", max_results=25):
                    href, title = r.get('href', ''), r.get('title', '').split('|')[0].split('-')[0].strip()
                    dom = urlparse(href).netloc.lower().replace('www.', '')
                    if href.startswith('http') and dom and not any(b in dom for b in BLOCKED) and dom not in found:
                        found[dom] = {'name': title, 'url': f"{urlparse(href).scheme}://{urlparse(href).netloc}", 'phone': '', 'email': '', 'snip': r.get('body', '')}
        except Exception: pass
    return list(found.values())[:limit]

if st.button("🔎 Search Universal Data", type="primary", use_container_width=True):
    if not query_input.strip(): st.warning("Type what you are looking for above!")
    else:
        status = st.empty(); status.info(f"🌐 Pulling multi-city map registry + web results for **{query_input.strip()}**...")
        items = dual_discover(query_input, scan_limit)
        if not items: status.empty(); st.error("No results returned—try phrasing as '[industry] in [city/country]' (e.g., 'dental clinics in Houston').")
        else:
            status.info(f"🕵️ Deep-crawling {len(items)} businesses & social profiles in parallel...")
            hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}
            def enrich(b):
                name, url = b['name'], b['url']; emails, phones = set(), set(); extract_contacts(b['snip'], emails, phones)
                if b['email']: emails.add(b['email'].lower())
                if b['phone']: phones.add(b['phone'])
                li, ig, fb, th, team, owner = None, None, None, None, None, 'N/A'
                if url:
                    dom = urlparse(url).netloc.lower().replace('www.', ''); pages = [url]
                    try:
                        res = requests.get(url, headers=hdrs, timeout=5)
                        if res.status_code == 200:
                            soup = BeautifulSoup(res.text, 'html.parser')
                            if soup.title and soup.title.string and 2 < len(soup.title.string.split('|')[0].strip()) < 55: name = soup.title.string.split('|')[0].split('-')[0].strip()
                            for a in soup.find_all('a', href=True):
                                h = a['href'].strip()
                                if h.lower().startswith('mailto:'): extract_contacts(h.split(':', 1)[1].split('?')[0], emails, phones)
                                elif h.lower().startswith('tel:'): extract_contacts(h.split(':', 1)[1], emails, phones)
                                full = urljoin(url, h); low = full.lower()
                                if any(k in low for k in ['contact', 'about', 'team', 'leadership']) and len(pages) < 3 and dom in low and full not in pages: pages.append(full)
                                if 'linkedin.com' in low and not li: li = full
                                elif 'instagram.com' in low and not ig: ig = full
                                elif 'facebook.com' in low and not fb: fb = full
                                elif 'threads.net' in low and not th: th = full
                                elif any(w in low for w in ['team', 'about', 'leadership', 'founder']) and not team: team = full
                            for pg in pages:
                                try:
                                    p_txt = requests.get(pg, headers=hdrs, timeout=4).text; extract_contacts(p_txt, emails, phones)
                                    if owner == 'N/A':
                                        m = EXEC_RE.search(BeautifulSoup(p_txt, 'html.parser').get_text(" ", strip=True))
                                        if m: owner = m.group(0).strip()
                                except Exception: pass
                    except Exception: pass
                if hunt_owners:
                    try:
                        with DDGS() as ddgs:
                            if owner == 'N/A':
                                li_in = "".join(["linkedin", ".com/in"])
                                ph = list(ddgs.text(f'"{name}" (Founder OR CEO OR Owner) site:{li_in}', max_results=1))
                                if ph and li_in in ph[0].get('href', ''): owner = f"{ph[0]['title'].split('-')[0].strip()} ({ph[0]['href']})"
                            if not li or not ig or not fb:
                                for sh in ddgs.text(f'"{name}" (site:linkedin.com OR site:instagram.com OR site:facebook.com)', max_results=3):
                                    su = sh.get('href', ''); sl = su.lower()
                                    if 'linkedin.com' in sl and not li: li = su
                                    elif 'instagram.com' in sl and not ig: ig = su
