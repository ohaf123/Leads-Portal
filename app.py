import streamlit as st
import re, time, requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="The Home of Data | Universal Lead Engine", page_icon="🔎", layout="wide")
st.title("🔎 The Home of Data")
st.caption("Universal B2B Search Engine — Search any business, industry, city, state, or country worldwide.")

query_input = st.text_input("Search Bar", label_visibility="collapsed", placeholder="Search anything... e.g., home care agencies in Texas, dental clinics in Pakistan, software houses in UAE")

c_opt1, c_opt2, c_opt3 = st.columns(3)
only_verified = c_opt1.checkbox("Hide empty rows (require Phone, Email, or Socials)", value=True)
hunt_owners = c_opt2.checkbox("Deep-Hunt Owner / Founder / CEO", value=True)
scan_limit = c_opt3.slider("Max businesses to scan", 15, 100, 40)

COUNTRY_REGIONS = {
    'texas': ['Houston TX', 'Dallas TX', 'Austin TX', 'San Antonio TX', 'Fort Worth TX', 'El Paso TX', 'Plano TX', 'Arlington TX'],
    'california': ['Los Angeles CA', 'San Diego CA', 'San Jose CA', 'San Francisco CA', 'Fresno CA', 'Sacramento CA'],
    'florida': ['Miami FL', 'Orlando FL', 'Tampa FL', 'Jacksonville FL', 'Fort Lauderdale FL', 'St Petersburg FL'],
    'new york': ['New York NY', 'Brooklyn NY', 'Buffalo NY', 'Rochester NY', 'Albany NY'],
    'usa': ['New York NY', 'Los Angeles CA', 'Chicago IL', 'Houston TX', 'Phoenix AZ', 'Miami FL', 'Dallas TX', 'Atlanta GA'],
    'uk': ['London UK', 'Manchester UK', 'Birmingham UK', 'Leeds UK', 'Glasgow UK', 'Liverpool UK'],
    'uae': ['Dubai UAE', 'Abu Dhabi UAE', 'Sharjah UAE', 'Ajman UAE'],
    'pakistan': ['Islamabad Pakistan', 'Lahore Pakistan', 'Karachi Pakistan', 'Rawalpindi Pakistan', 'Faisalabad Pakistan'],
    'canada': ['Toronto Canada', 'Vancouver Canada', 'Montreal Canada', 'Calgary Canada', 'Ottawa Canada'],
    'australia': ['Sydney Australia', 'Melbourne Australia', 'Brisbane Australia', 'Perth Australia']
}

BLOCKED = (
    'yelp.', 'yellowpages.', 'facebook.', 'instagram.', 'linkedin.', 'twitter.', 'x.com', 'google.', 'bing.',
    'microsoft.', 'mapquest.', 'bbb.org', 'care.com', 'caring.com', 'indeed.', 'reddit.', 'wikipedia.',
    'angi.', 'healthgrades.', 'zocdoc.', 'homes.com', 'zillow.', 'realtor.', 'amazon.', 'zoominfo.',
    'apollo.io', 'dnb.com', 'aeroleads.', 'lusha.', 'rocketreach.', 'hunter.io', 'snov.io', 'uplead.',
    'homecarelists.', 'leads.', 'list.', 'directory.', 'clutch.co', 'goodfirms.co', 'bark.com', 'thumbtack.'
)

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}')
EXEC_RE = re.compile(r'([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})\s*[-–|,:]\s*(?:Founder|Co-Founder|CEO|Chief Executive Officer|Owner|President|Managing Director)', re.I)

def extract_contacts(text, emails, phones):
    for em in EMAIL_RE.findall(text):
        e = em.lower().strip()
        if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff')) and not any(b in e for b in ['sentry', 'example.com', 'wixpress', 'domain.com', 'noreply', 'no-reply', 'doe@']):
            if not (len(e.split('@')[0]) > 25 and re.fullmatch(r'[0-9a-f]+', e.split('@')[0])):
                emails.add(e)
    for ph in PHONE_RE.findall(text):
        if '.' not in ph and not re.match(r'^20\d{2}-\d{2}-\d{2}', ph.strip()):
            phones.add(ph.strip())

def expand_queries(raw_q):
    clean_q = re.sub(r'^[•\-\*\s]+', '', raw_q).strip()
    low_q = clean_q.lower()
    for region, cities in COUNTRY_REGIONS.items():
        if re.search(rf'\b{re.escape(region)}\b', low_q):
            base_niche = re.sub(rf'\b(in|across|near)?\s*{re.escape(region)}\b', '', low_q).strip()
            return [f"{base_niche} in {city}" for city in cities], f"Expanded '{region.title()}' into {len(cities)} major cities!"
    return [clean_q], None

def universal_discover(raw_query, limit):
    found = {}
    sub_queries, note = expand_queries(raw_query)
    if note:
        st.info(f"🗺️ {note}")
    per_q = max(12, (limit // len(sub_queries)) + 8)
    for sq in sub_queries:
        for tag in ['"contact us"', '"about us"']:
            try:
                with DDGS() as ddgs:
                    for r in ddgs.text(f"{sq} {tag}", max_results=per_q):
                        href = r.get('href', '')
                        title = r.get('title', '').split('|')[0].split('-')[0].strip()
                        dom = urlparse(href).netloc.lower().replace('www.', '')
                        if href.startswith('http') and dom and not any(b in dom for b in BLOCKED) and dom not in found:
                            found[dom] = {'name': title, 'url': f"{urlparse(href).scheme}://{urlparse(href).netloc}", 'snip': r.get('body', '')}
                time.sleep(0.4)
            except Exception:
                pass
        if len(found) >= limit:
            break
    return list(found.values())

if st.button("🔎 Search Universal Data", type="primary", use_container_width=True):
    if not query_input.strip():
        st.warning("Type what you are looking for in the search bar above!")
    else:
        status = st.empty()
        status.info(f"🌐 Scanning global web for **{query_input.strip()}**...")
        items = universal_discover(query_input, scan_limit)[:scan_limit]
        if not items:
            st.error("Search engine rate-limited this request—wait 10 seconds and click Search again!")
        else:
            status.info(f"🕵️ Deep-crawling {len(items)} real business websites for Phones, Emails, Socials & Owner/CEO...")
            hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

            def enrich(b):
                name, url = b['name'], b['url']
                emails, phones = set(), set()
                extract_contacts(b['snip'], emails, phones)
                li, ig, fb, th, team, owner = 'N/A', 'N/A', 'N/A', 'N/A', 'N/A', 'N/A'
                dom = urlparse(url).netloc.lower().replace('www.', '')
                pages = [url]
                try:
                    res = requests.get(url, headers=hdrs, timeout=6)
                    if res.status_code == 200:
                        soup = BeautifulSoup(res.text, 'html.parser')
                        if soup.title and soup.title.string:
                            t = soup.title.string.split('|')[0].split('-')[0].strip()
                            if 2 < len(t) < 55 and not any(x in t.lower() for x in ['access denied', '403', '404', 'blocked']):
                                name = t
                        for a in soup.find_all('a', href=True):
                            h = a['href'].strip()
                            if h.lower().startswith('mailto:'): extract_contacts(h.split(':', 1)[1].split('?')[0], emails, phones)
                            elif h.lower().startswith('tel:'): extract_contacts(h.split(':', 1)[1], emails, phones)
                            full = urljoin(url, h)
                            low = full.lower()
                            if any(k in low for k in ['contact', 'about', 'team', 'leadership']) and len(pages) < 3 and dom in low and full not in pages: pages.append(full)
                            if 'linkedin.com' in low and li == 'N/A': li = full
                            elif 'instagram.com' in low and ig == 'N/A': ig = full
                            elif 'facebook.com' in low and fb == 'N/A': fb = full
                            elif 'threads.net' in low and th == 'N/A': th = full
                            elif any(w in low for w in ['team', 'about', 'leadership', 'founder']) and team == 'N/A': team = full
                        for pg in pages:
                            try:
                                p_txt = requests.get(pg, headers=hdrs, timeout=5).text
                                extract_contacts(p_txt, emails, phones)
                                if owner == 'N/A':
                                    m = EXEC_RE.search(BeautifulSoup(p_txt, 'html.parser').get_text(" ", strip=True))
                                    if m: owner = m.group(0).strip()
                            except Exception:
                                pass
                except Exception:
                    pass

                if hunt_owners and owner == 'N/A':
                    try:
                        li_dom = "".join(["linkedin", ".com/in"])
                        with DDGS() as ddgs:
                            ph = list(ddgs.text(f'"{name}" (Founder OR CEO OR Owner) site:{li_dom}', max_results=1))
                            if ph and li_dom in ph[0].get('href', ''):
                                owner = f"{ph[0]['title'].split('-')[0].strip()} ({ph[0]['href']})"
                    except Exception:
                        pass

                return {'Business Name': name, 'Owner / Founder / CEO': owner, 'Phone Number': list(phones)[0] if phones else 'N/A', 'Email Address': ', '.join(list(emails)[:3]) if emails else 'N/A', 'Website': url, 'LinkedIn': li, 'Instagram': ig, 'Facebook': fb, 'Threads': th, 'Team / About Page': team}

            with ThreadPoolExecutor(max_workers=10) as ex:
                results = list(ex.map(enrich, items))
            status.empty()
            df = pd.DataFrame(results)
            if only_verified and not df.empty:
                df = df[(df['Email Address'] != 'N/A') | (df['Phone Number'] != 'N/A') | (df['LinkedIn'] != 'N/A') | (df['Instagram'] != 'N/A') | (df['Facebook'] != 'N/A')]
            st.session_state['leads_df'] = df

if 'leads_df' in st.session_state and not st.session_state['leads_df'].empty:
    df = st.session_state['leads_df']
    st.success(f"✅ Found {len(df)} verified businesses!")
