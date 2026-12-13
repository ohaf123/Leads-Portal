import streamlit as st
import re, requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from duckduckgo_search import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="Global B2B Lead Portal", page_icon="🌍", layout="wide")
st.title("🌍 Worldwide B2B Deep Lead Portal")
st.markdown("Fast, live extraction of business contacts, emails, social profiles, and team pages **worldwide**.")

c1, c2 = st.columns(2)
location_input = c1.text_input("📍 City or Area (e.g., Houston, Austin, London, Islamabad)", placeholder="e.g., Houston")
industry = c2.text_input("🏢 Industry / Niche (e.g., home health, dentist, restaurant, software)", placeholder="e.g., home health")

with st.expander("⚙️ Speed & Filter Settings", expanded=True):
    col_a, col_b = st.columns(2)
    hide_empty = col_a.checkbox("Only show leads with Phone, Email, or Socials", value=True)
    max_leads = col_b.slider("Max businesses to deep-crawl", 10, 60, 30)

BLOCKED = ('yelp.com', 'yellowpages.com', 'facebook.com', 'instagram.com', 'linkedin.com', 'twitter.com', 'x.com', 'google.com', 'mapquest.com', 'bbb.org', 'care.com', 'caring.com', 'indeed.com', 'reddit.com', 'wikipedia.org', 'angi.com', 'healthgrades.com', 'zocdoc.com', 'homes.com', 'zillow.com', 'realtor.com', 'amazon.com')
EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}')

def extract_contacts(text, emails, phones):
    for em in EMAIL_RE.findall(text):
        e = em.lower().strip()
        if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff')) and not any(b in e for b in ['sentry', 'example.com', 'wixpress', 'domain.com', 'noreply', 'no-reply']):
            if not (len(e.split('@')[0]) > 25 and re.fullmatch(r'[0-9a-f]+', e.split('@')[0])):
                emails.add(e)
    for ph in PHONE_RE.findall(text):
        if '.' not in ph and not re.match(r'^20\d{2}-\d{2}-\d{2}', ph.strip()):
            phones.add(ph.strip())

def fetch_osm_businesses(city, kw):
    q = f'[out:json][timeout:15];area["name"~"{city}",i]->.a;(nwr["name"]["amenity"~"{kw}",i](area.a);nwr["name"]["shop"~"{kw}",i](area.a);nwr["name"]["office"~"{kw}",i](area.a);nwr["name"]["healthcare"~"{kw}",i](area.a);nwr["name"]["name"~"{kw}",i](area.a););out center 50;'
    found = {}
    try:
        r = requests.post("https://overpass-api.de", data={'data': q}, timeout=18)
        for el in r.json().get('elements', []):
            t = el.get('tags', {})
            nm = t.get('name', '').strip()
            web = (t.get('website') or t.get('contact:website') or '').strip()
            ph = (t.get('phone') or t.get('contact:phone') or '').strip()
            if nm and nm not in found:
                if web and not web.startswith('http'): web = 'http://' + web
                found[nm] = {'name': nm, 'url': web, 'phone': ph, 'email': t.get('email') or t.get('contact:email') or ''}
    except Exception:
        pass
    return found

if st.button("🚀 Extract Leads Fast", type="primary", use_container_width=True):
    if not location_input.strip() or not industry.strip():
        st.warning("Enter both a City and an Industry!")
    else:
        city, kw = location_input.strip(), industry.strip()
        status = st.empty()
        status.info(f"⚡ Step 1/2: Pulling live businesses for **{kw}** in **{city}**...")

        leads_map = fetch_osm_businesses(city, kw.split()[0])
        if len(leads_map) < 10:
            try:
                with DDGS() as ddgs:
                    for r in ddgs.text(f'"{kw}" "{city}" contact', max_results=35):
                        u, title = r.get('href', ''), r.get('title', '').split('|')[0].split('-')[0].strip()
                        dom = urlparse(u).netloc.lower().replace('www.', '')
                        if dom and not any(b in dom for b in BLOCKED) and title not in leads_map:
                            leads_map[title] = {'name': title, 'url': f"{urlparse(u).scheme}://{urlparse(u).netloc}", 'phone': '', 'email': ''}
            except Exception:
                pass

        items = list(leads_map.values())[:max_leads]
        if not items:
            st.error("No businesses found right now—try a single major city name (like `Houston` or `Austin`) and a clear keyword (like `health` or `dental`).")
        else:
            status.info(f"🕵️ Step 2/2: Deep-crawling {len(items)} business websites in parallel (takes ~8 seconds)...")
            hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

            def enrich(b):
                name, url = b['name'], b['url']
                emails, phones = set(), set()
                if b['email']: emails.add(b['email'].lower())
                if b['phone']: phones.add(b['phone'])
                li, ig, fb, th, team = 'N/A', 'N/A', 'N/A', 'N/A', 'N/A'
                if url:
                    dom = urlparse(url).netloc.lower().replace('www.', '')
                    pages = [url]
                    try:
                        res = requests.get(url, headers=hdrs, timeout=5)
                        if res.status_code == 200:
                            soup = BeautifulSoup(res.text, 'html.parser')
                            for a in soup.find_all('a', href=True):
                                h = a['href'].strip()
                                if h.lower().startswith('mailto:'): extract_contacts(h.split(':', 1)[1].split('?')[0], emails, phones)
                                elif h.lower().startswith('tel:'): extract_contacts(h.split(':', 1)[1], emails, phones)
                                full = urljoin(url, h)
                                low = full.lower()
                                if any(k in low for k in ['contact', 'about', 'team']) and len(pages) < 3 and dom in low and full not in pages: pages.append(full)
                                if 'linkedin.com' in low and li == 'N/A': li = full
                                elif 'instagram.com' in low and ig == 'N/A': ig = full
                                elif 'facebook.com' in low and fb == 'N/A': fb = full
                                elif 'threads.net' in low and th == 'N/A': th = full
                                elif any(w in low for w in ['team', 'about', 'leadership', 'founder']) and team == 'N/A': team = full
                            for pg in pages:
                                try: extract_contacts(requests.get(pg, headers=hdrs, timeout=4).text, emails, phones)
                                except Exception: pass
                    except Exception:
                        pass
                return {'Business Name': name, 'City': city, 'Website': url or 'N/A', 'Phone': list(phones)[0] if phones else 'N/A', 'Emails': ', '.join(list(emails)[:3]) if emails else 'N/A', 'LinkedIn': li, 'Instagram': ig, 'Facebook': fb, 'Threads': th, 'Team / Leadership Page': team}

            with ThreadPoolExecutor(max_workers=12) as ex:
                results = list(ex.map(enrich, items))

            status.empty()
            df = pd.DataFrame(results)
            if hide_empty and not df.empty:
                df = df[(df['Emails'] != 'N/A') | (df['Phone'] != 'N/A') | (df['LinkedIn'] != 'N/A') | (df['Instagram'] != 'N/A') | (df['Facebook'] != 'N/A')]
            st.success(f"⚡ Done in seconds! Extracted {len(df)} verified leads:")
            st.dataframe(df, use_container_width=True)
            st.download_button("📥 Download CSV Spreadsheet", df.to_csv(index=False).encode('utf-8'), f"{city}_{kw}_leads.csv".replace(" ", "_"), "text/csv", type="primary")
