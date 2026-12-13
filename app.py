import streamlit as st
import re
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from duckduckgo_search import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="Global B2B Lead Extractor", page_icon="🌍", layout="wide")

st.title("🌍 Worldwide B2B Deep Lead Portal")
st.markdown("Extract live business data, verified emails, social links, and leadership profiles across **any industry and location** worldwide.")

col1, col2 = st.columns(2)
with col1:
    location_input = st.text_input("📍 Location (City, State, Country, or comma-separated cities)", placeholder="e.g., Austin TX, Texas, London UK, Islamabad")
with col2:
    industry = st.text_input("🏢 Industry / Taxonomy", placeholder="e.g., home care agency, dentist, marketing agency, restaurant")

with st.expander("⚙️ Advanced Search Options"):
    find_founders = st.checkbox("Hunt for Founder / CEO / Owner LinkedIn (slower, deeper)", value=True)
    max_per_city = st.slider("Max results per city scan", min_value=15, max_value=50, value=30)

STATE_CITIES = {
    'texas': ['Houston TX', 'San Antonio TX', 'Dallas TX', 'Austin TX', 'Fort Worth TX', 'El Paso TX', 'Arlington TX', 'Plano TX', 'Frisco TX', 'McKinney TX'],
    'florida': ['Jacksonville FL', 'Miami FL', 'Tampa FL', 'Orlando FL', 'St Petersburg FL', 'Tallahassee FL', 'Fort Lauderdale FL'],
    'california': ['Los Angeles CA', 'San Diego CA', 'San Jose CA', 'San Francisco CA', 'Fresno CA', 'Sacramento CA', 'Oakland CA'],
    'new york': ['New York NY', 'Buffalo NY', 'Rochester NY', 'Yonkers NY', 'Syracuse NY', 'Albany NY'],
    'uk': ['London UK', 'Birmingham UK', 'Manchester UK', 'Glasgow UK', 'Liverpool UK', 'Leeds UK', 'Bristol UK'],
    'pakistan': ['Islamabad Pakistan', 'Lahore Pakistan', 'Karachi Pakistan', 'Rawalpindi Pakistan', 'Faisalabad Pakistan']
}

BLOCKED_DOMAINS = [
    'yelp.com', 'yellowpages.com', 'facebook.com', 'instagram.com', 'linkedin.com',
    'twitter.com', 'x.com', 'tiktok.com', 'youtube.com', 'mapquest.com', 'bbb.org',
    'care.com', 'caring.com', 'indeed.com', 'glassdoor.com', 'reddit.com', 'wikipedia.org',
    'tripadvisor.com', 'angi.com', 'thumbtack.com', 'expertise.com', 'forbes.com',
    'birdeye.com', 'nextdoor.com', 'healthgrades.com', 'zocdoc.com', 'google.com',
    'merriam-webster.com', 'dictionary.com', 'amazon.com', 'apple.com', 'microsoft.com',
    'bing.com', 'yahoo.com', 'pinterest.com', 'medium.com', 'quora.com'
]

def is_valid_email(em):
    em = em.lower().strip()
    if em.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff', '.ttf')):
        return False
    local_part = em.split('@')[0]
    if len(local_part) > 25 and re.fullmatch(r'[0-9a-f]+', local_part):
        return False
    if any(bad in em for bad in ['sentry.io', 'example.com', 'wixpress.com', 'domain.com', 'email.com']):
        return False
    return True

if st.button("🚀 Extract Worldwide Leads", type="primary", use_container_width=True):
    if not location_input.strip() or not industry.strip():
        st.warning("Please enter both a Location and an Industry!")
    else:
        loc_lower = location_input.strip().lower()
        if loc_lower in STATE_CITIES:
            target_cities = STATE_CITIES[loc_lower]
            st.info(f"🗺️ Auto-sliced **{location_input}** into **{len(target_cities)} major cities** to maximize lead volume!")
        elif ',' in location_input:
            target_cities = [c.strip() for c in location_input.split(',') if c.strip()]
        else:
            target_cities = [location_input.strip()]

        discovered_sites = {}
        progress_bar = st.progress(0)
        status_text = st.empty()

        for idx, city in enumerate(target_cities):
            status_text.text(f"🔍 Scanning {city} for '{industry}' ({idx+1}/{len(target_cities)})...")
            for pattern in ['"{industry}" "{city}" contact', '"{industry}" "{city}" about us']:
                q = pattern.format(industry=industry.strip(), city=city)
                try:
                    with DDGS() as ddgs:
                        hits = list(ddgs.text(q, max_results=max_per_city))
                        for r in hits:
                            url = r.get('href', '')
                            title = r.get('title', '').split('|')[0].split('-')[0].strip()
                            domain = urlparse(url).netloc.lower().replace('www.', '')
                            if domain and not any(b in domain for b in BLOCKED_DOMAINS):
                                base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
                                if domain not in discovered_sites:
                                    discovered_sites[domain] = {'name': title, 'website': base_url, 'city': city}
                    time.sleep(0.8)
                except Exception:
                    time.sleep(2)
            progress_bar.progress((idx + 1) / (len(target_cities) * 2))

        if not discovered_sites:
            st.error("No websites found. Try a broader city name or simpler industry keyword!")
        else:
            status_text.text(f"⚡ Deep-scraping {len(discovered_sites)} business websites for emails, socials & leadership...")
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

            def scrape_site(item):
                domain, info = item
                name = info['name']
                website = info['website']
                city_tag = info['city']
                emails, phones = set(), set()
                linkedin, insta, fb, threads, team_page = 'N/A', 'N/A', 'N/A', 'N/A', 'N/A'

                pages_to_check = [website]
                try:
                    res = requests.get(website, headers=headers, timeout=6)
                    soup = BeautifulSoup(res.text, 'html.parser')
                    if soup.title and soup.title.string:
                        clean_title = soup.title.string.split('|')[0].split('-')[0].strip()
                        if 2 < len(clean_title) < 60:
                            name = clean_title

                    for a in soup.find_all('a', href=True):
                        full_url = urljoin(website, a['href'].strip())
                        low = full_url.lower()
                        if any(k in low for k in ['contact', 'about', 'team']) and len(pages_to_check) < 3 and domain in low:
                            if full_url not in pages_to_check:
                                pages_to_check.append(full_url)
                        if 'linkedin.com' in low and linkedin == 'N/A':
                            linkedin = full_url
                        elif 'instagram.com' in low and insta == 'N/A':
                            insta = full_url
                        elif 'facebook.com' in low and fb == 'N/A':
                            fb = full_url
                        elif 'threads.net' in low and threads == 'N/A':
                            threads = full_url
                        elif any(w in low for w in ['team', 'about', 'leadership', 'founder', 'staff']) and team_page == 'N/A':
                            team_page = full_url

                    for page in pages_to_check:
                        try:
                            p_res = requests.get(page, headers=headers, timeout=5)
                            text = p_res.text
                            for em in re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text):
                                if is_valid_email(em):
                                    emails.add(em.lower())
                            for ph in re.findall(r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}', text):
                                phones.add(ph.strip())
                        except:
                            pass
                except:
                    pass

                alt_person = 'N/A'
                if find_founders:
                    try:
                        with DDGS() as ddgs:
                            p_hits = list(ddgs.text(f'"{name}" (Founder OR CEO OR Owner) site:https://linkedin.com', max_results=1))
                            if p_hits and 'https://linkedin.com' in p_hits[0].get('href', ''):
                                person_name = p_hits[0]['title'].split('-')[0].strip()
                                alt_person = f"{person_name} | {p_hits[0]['href']}"
                    except:
                        pass

                return {
                    'Business Name': name,
                    'Location': city_tag,
                    'Website': website,
                    'Phone': list(phones)[0] if phones else 'N/A',
                    'Emails': ', '.join(list(emails)[:3]) if emails else 'N/A',
                    'Alt Person (Founder/CEO)': alt_person,
                    'LinkedIn': linkedin,
                    'Instagram': insta,
                    'Facebook': fb,
                    'Threads': threads,
                    'Team Page': team_page
                }

            with ThreadPoolExecutor(max_workers=8) as executor:
                results = list(executor.map(scrape_site, discovered_sites.items()))

            progress_bar.progress(1.0)
            status_text.empty()

            df = pd.DataFrame(results)
            st.success(f"🎉 Extracted {len(df)} unique enriched businesses!")
            st.dataframe(df, use_container_width=True)

            csv_data = df.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Download Complete CSV Spreadsheet",
                data=csv_data,
                file_name=f"{location_input}_{industry}_leads.csv".replace(" ", "_"),
                mime="text/csv",
                type="primary"
            )
