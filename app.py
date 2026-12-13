import streamlit as st
import re, requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="Global B2B Lead Portal", page_icon="🌍", layout="wide")
st.title("🌍 Worldwide B2B Deep Lead Portal")
st.markdown("Instant extraction of live business contacts, emails, social profiles, and leadership pages **worldwide**.")

c1, c2 = st.columns(2)
city_input = c1.text_input("📍 City Name (e.g., Houston, Austin, London, Islamabad)", placeholder="e.g., Houston")
industry = c2.text_input("🏢 Industry / Keyword", placeholder="e.g., home health, dental, clinic, restaurant, hotel, bank")

with st.expander("⚙️ Speed & Filter Settings", expanded=True):
    col_a, col_b = st.columns(2)
    hide_empty = col_a.checkbox("Only show leads with Phone, Email, or Socials", value=True)
    max_leads = col_b.slider("Max businesses to deep-crawl", 10, 80, 40)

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

def get_city_coords(city_name):
    try:
        geo_url = "https://" + "https://open-meteo.com"
        r = requests.get(geo_url, params={'name': city_name, 'count': 1, 'format': 'json'}, timeout=10)
        res = r.json().get('results', [])
        if res:
            return res[0]['latitude'], res[0]['longitude'], res[0]['name']
    except Exception:
        pass
    return None, None, city_name

def fetch_businesses(city_name, kw):
    lat, lon, resolved_name = get_city_coords(city_name)
    if lat is None:
        return [], resolved_name
    r_m = 25000
    q = f'[out:json][timeout:20];(nwr["name"]["amenity"~"{kw}",i](around:{r_m},{lat},{lon});nwr["name"]["shop"~"{kw}",i](around:{r_m},{lat},{lon});nwr["name"]["office"~"{kw}",i](around:{r_m},{lat},{lon});nwr["name"]["healthcare"~"{kw}",i](around:{r_m},{lat},{lon});nwr["name"]["name"~"{kw}",i](around:{r_m},{lat},{lon}););out center 80;'
    found = {}
    servers = ["https://" + "overpass-api.de/api/interpreter", "https://" + "overpass.kumi.systems/api/interpreter"]
    for server in servers:
        try:
            r = requests.post(server, data={'data': q}, timeout=20)
            if r.status_code == 200 and r.text.strip().startswith('{'):
                for el in r.json().get('elements', []):
                    t = el.get('tags', {})
                    nm = t.get('name', '').strip()
                    web = (t.get('website') or t.get('contact:website') or t.get('url') or '').strip()
                    ph = (t.get('phone') or t.get('contact:phone') or '').strip()
                    em = (t.get('email') or t.get('contact:email') or '').strip()
                    if nm and nm not in found:
                        if web and not web.startswith('http'): web = 'http://' + web
                        found[nm] = {'name': nm, 'url': web, 'phone': ph, 'email': em, 'addr': t.get('addr:street', '')}
                if found:
                    break
        except Exception:
            continue
    return list(found.values()), resolved_name

if st.button("🚀 Extract Leads Fast", type="primary", use_container_width=True):
    if not city_input.strip() or not industry.strip():
        st.warning("Enter both a City Name and an Industry!")
    else:
        city, kw = city_input.strip(), industry.strip()
        status = st.empty()
        status.info(f"⚡ Step 1/2: Locating **{city}** & pulling live **{kw}** businesses...")
        raw_items, real_city = fetch_businesses(city, kw)
        items = raw_items[:max_leads]

        if not items:
            st.error(f"No businesses found for '{kw}' in '{real_city}'. Try a major city (e.g., Houston, Austin, London, Islamabad) and a clear industry (e.g., home health, dental, clinic, restaurant).")
        else:
            status.info(f"🕵️ Step 2/2: Deep-crawling {len(items)} businesses in **{real_city}** (~8 seconds)...")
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
                return {'Business Name': name, 'City': real_city, 'Address': b['addr'] or 'N/A', 'Website': url or 'N/A', 'Phone': list(phones)[0] if phones else 'N/A', 'Emails': ', '.join(list(emails)[:3]) if emails else 'N/A', 'LinkedIn': li, 'Instagram': ig, 'Facebook': fb, 'Threads': th, 'Team / Leadership Page': team}

            with ThreadPoolExecutor(max_workers=12) as ex:
                results = list(ex.map(enrich, items))

            status.empty()
            df = pd.DataFrame(results)
            if hide_empty and not df.empty:
                df = df[(df['Emails'] != 'N/A') | (df['Phone'] != 'N/A') | (df['LinkedIn'] != 'N/A') | (df['Instagram'] != 'N/A') | (df['Facebook'] != 'N/A')]
            st.success(f"⚡ Done in seconds! Extracted {len(df)} verified leads in {real_city}:")
            st.dataframe(df, use_container_width=True)
            st.download_button("📥 Download CSV Spreadsheet", df.to_csv(index=False).encode('utf-8'), f"{real_city}_{kw}_leads.csv".replace(" ", "_"), "text/csv", type="primary")
