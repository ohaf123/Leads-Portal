import streamlit as st
import re, time, requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from duckduckgo_search import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="Global B2B Lead Portal", page_icon="🌍", layout="wide")
st.title("🌍 Worldwide B2B Deep Lead Portal")
st.markdown("Extract verified business contacts, emails, social profiles, and decision-makers across **any industry and location** worldwide.")

c1, c2 = st.columns(2)
location_input = c1.text_input("📍 Location (City, State, Country)", placeholder="e.g., Houston TX, Texas, London UK, Islamabad")
industry = c2.text_input("🏢 Specific Industry / Niche", placeholder="e.g., home care agency, dental clinic, digital marketing agency, software house")

with st.expander("⚙️ Search & Quality Filters", expanded=True):
    col_a, col_b, col_c = st.columns(3)
    hide_empty = col_a.checkbox("Only show leads with Email, Phone, or Socials", value=True)
    find_founders = col_b.checkbox("Deep Hunt: Founder/CEO + Missing Socials", value=True)
    max_per_city = col_c.slider("Search depth per city", 20, 60, 35)

STATE_CITIES = {
    'texas': ['Houston TX', 'San Antonio TX', 'Dallas TX', 'Austin TX', 'Fort Worth TX', 'El Paso TX', 'Arlington TX', 'Plano TX'],
    'florida': ['Jacksonville FL', 'Miami FL', 'Tampa FL', 'Orlando FL', 'St Petersburg FL', 'Tallahassee FL', 'Fort Lauderdale FL'],
    'california': ['Los Angeles CA', 'San Diego CA', 'San Jose CA', 'San Francisco CA', 'Fresno CA', 'Sacramento CA'],
    'new york': ['New York NY', 'Buffalo NY', 'Rochester NY', 'Yonkers NY', 'Syracuse NY', 'Albany NY'],
    'uk': ['London UK', 'Birmingham UK', 'Manchester UK', 'Glasgow UK', 'Liverpool UK', 'Leeds UK'],
    'pakistan': ['Islamabad Pakistan', 'Lahore Pakistan', 'Karachi Pakistan', 'Rawalpindi Pakistan', 'Faisalabad Pakistan']
}

BLOCKED = [
    'yelp.com', 'yellowpages.com', 'facebook.com', 'instagram.com', 'linkedin.com', 'twitter.com', 'x.com',
    'tiktok.com', 'youtube.com', 'mapquest.com', 'bbb.org', 'care.com', 'caring.com', 'indeed.com',
    'glassdoor.com', 'reddit.com', 'wikipedia.org', 'tripadvisor.com', 'angi.com', 'thumbtack.com',
    'expertise.com', 'forbes.com', 'birdeye.com', 'nextdoor.com', 'healthgrades.com', 'zocdoc.com',
    'google.com', 'merriam-webster.com', 'dictionary.com', 'amazon.com', 'apple.com', 'microsoft.com',
    'bing.com', 'yahoo.com', 'pinterest.com', 'medium.com', 'quora.com', 'homes.com', 'homedepot.com',
    'realtor.com', 'zillow.com', 'trulia.com', 'redfin.com', 'apartments.com', 'lowes.com', 'walmart.com',
    'ebay.com', 'etsy.com', 'espn.com', 'si.com', 'athome.com', 'cnn.com', 'bbc.com', 'nytimes.com',
    'crunchbase.com', 'dnb.com', 'zoominfo.com', 'apollo.io', 'manta.com', 'chamberofcommerce.com'
]

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}')

def extract_contacts(text, emails, phones):
    for em in EMAIL_RE.findall(text):
        e = em.lower().strip()
        if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff')) and not any(b in e for b in ['sentry.io', 'example.com', 'wixpress.com', 'domain.com', 'email.com', 'noreply', 'no-reply']):
            if not (len(e.split('@')[0]) > 25 and re.fullmatch(r'[0-9a-f]+', e.split('@')[0])):
                emails.add(e)
    for ph in PHONE_RE.findall(text):
        clean_p = ph.strip()
        if '.' not in clean_p and not re.match(r'^20\d{2}-\d{2}-\d{2}', clean_p):
            phones.add(clean_p)

if st.button("🚀 Extract Worldwide Leads", type="primary", use_container_width=True):
    if not location_input.strip() or not industry.strip():
        st.warning("Please enter both a Location and a Specific Industry!")
    else:
        loc_low = location_input.strip().lower()
        cities = STATE_CITIES.get(loc_low, [c.strip() for c in location_input.split(',') if c.strip()] if ',' in location_input else [location_input.strip()])
        if loc_low in STATE_CITIES:
            st.info(f"🗺️ Auto-sliced **{location_input}** into **{len(cities)} major cities**!")

        sites, bar, status = {}, st.progress(0), st.empty()
        for i, city in enumerate(cities):
            status.text(f"🔍 Hunting '{industry}' businesses in {city} ({i+1}/{len(cities)})...")
            for pat in ['"{ind}" "{c}" "contact us"', '"{ind}" "{c}" "about us"', '"{ind}" "{c}" "services"']:
                try:
                    with DDGS() as ddgs:
                        for r in ddgs.text(pat.format(ind=industry.strip(), c=city), max_results=max_per_city):
                            url, title = r.get('href', ''), r.get('title', '').split('|')[0].split('-')[0].strip()
                            dom = urlparse(url).netloc.lower().replace('www.', '')
                            if dom and not any(b in dom for b in BLOCKED) and dom not in sites:
                                sites[dom] = {'name': title, 'url': f"{urlparse(url).scheme}://{urlparse(url).netloc}", 'city': city, 'snip': r.get('body', '')}
                    time.sleep(0.7)
                except Exception:
                    time.sleep(1.5)
            bar.progress((i + 1) / (len(cities) * 2))

        if not sites:
            st.error("No businesses found. Check spelling and use a specific 2-3 word industry (e.g., 'home care agency', 'dental clinic').")
        else:
            status.text(f"⚡ Extracting emails, phones, socials & leadership from {len(sites)} websites...")
            hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

            def scrape(item):
                dom, info = item
                name, url, city_tag = info['name'], info['url'], info['city']
                emails, phones = set(), set()
                li, ig, fb, th, team = 'N/A', 'N/A', 'N/A', 'N/A', 'N/A'
                extract_contacts(info['snip'], emails, phones)
                pages = [url]
                try:
                    res = requests.get(url, headers=hdrs, timeout=7)
                    if res.status_code == 200:
                        soup = BeautifulSoup(res.text, 'html.parser')
                        if soup.title and soup.title.string:
                            t = soup.title.string.split('|')[0].split('-')[0].strip()
                            if 2 < len(t) < 60 and not any(e in t.lower() for e in ['access denied', 'error', '403', '404', 'blocked']):
                                name = t
                        for a in soup.find_all('a', href=True):
                            h = a['href'].strip()
                            if h.lower().startswith('mailto:'):
                                extract_contacts(h.split(':', 1)[1].split('?')[0], emails, phones)
                            elif h.lower().startswith('tel:'):
                                extract_contacts(h.split(':', 1)[1], emails, phones)
                            full = urljoin(url, h)
                            low = full.lower()
                            if any(k in low for k in ['contact', 'about', 'team']) and len(pages) < 3 and dom in low and full not in pages:
                                pages.append(full)
                            if 'linkedin.com' in low and li == 'N/A': li = full
                            elif 'instagram.com' in low and ig == 'N/A': ig = full
                            elif 'facebook.com' in low and fb == 'N/A': fb = full
                            elif 'threads.net' in low and th == 'N/A': th = full
                            elif any(w in low for w in ['team', 'about', 'leadership', 'founder']) and team == 'N/A': team = full
                        for pg in pages:
                            try: extract_contacts(requests.get(pg, headers=hdrs, timeout=5).text, emails, phones)
                            except Exception: pass
                except Exception:
                    pass

                alt = 'N/A'
                if find_founders:
                    try:
                        with DDGS() as ddgs:
                            if 'N/A' in (li, ig, fb):
                                for sh in ddgs.text(f'"{name}" "{city_tag}" (site:linkedin.com OR site:instagram.com OR site:facebook.com)', max_results=4):
                                    su = sh.get('href', '')
                                    if 'linkedin.com' in su.lower() and li == 'N/A': li = su
                                    elif 'instagram.com' in su.lower() and ig == 'N/A': ig = su
                                    elif 'facebook.com' in su.lower() and fb == 'N/A': fb = su
                            if not emails:
                                for eh in ddgs.text(f'"{dom}" "@{dom}"', max_results=2):
                                    extract_contacts(eh.get('body', ''), emails, phones)
                            ph = list(ddgs.text(f'"{name}" (Founder OR CEO OR Owner) site:linkedin.com', max_results=1))
                            if ph and 'linkedin.com' in ph[0].get('href', ''):
                                alt = f"{ph[0]['title'].split('-')[0].strip()} | {ph[0]['href']}"
                    except Exception:
                        pass

                return {'Business Name': name, 'Location': city_tag, 'Website': url, 'Phone': list(phones)[0] if phones else 'N/A', 'Emails': ', '.join(list(emails)[:3]) if emails else 'N/A', 'Alt Person (Founder/CEO)': alt, 'LinkedIn': li, 'Instagram': ig, 'Facebook': fb, 'Threads': th, 'Team Page': team}

            with ThreadPoolExecutor(max_workers=6) as ex:
                results = list(ex.map(scrape, sites.items()))

            bar.progress(1.0)
            status.empty()
            df = pd.DataFrame(results)
            if hide_empty and not df.empty:
