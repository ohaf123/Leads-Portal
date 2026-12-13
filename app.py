import streamlit as st
import re, time, requests, pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="The Home of Data | Universal Lead Engine", page_icon="🔎", layout="wide")
st.title("🔎 The Home of Data")
st.caption("Universal B2B Search Engine — Search any business, industry, city, state, or 30+ countries worldwide.")

query_input = st.text_input("Search Bar", label_visibility="collapsed", placeholder="Search anything... e.g., home care agencies in California, software houses in Pakistan, real estate in UAE")
c1, c2, c3 = st.columns(3)
only_verified = c1.checkbox("Hide empty rows (require Phone, Email, or Socials)", value=True)
hunt_owners = c2.checkbox("Deep-Hunt Owner / Founder / CEO", value=True)
scan_limit = c3.slider("Max businesses to scan", 10, 80, 45)

REGIONS = {
    'usa': ['New York NY', 'Los Angeles CA', 'Chicago IL', 'Houston TX', 'Miami FL'], 'united states': ['New York NY', 'Los Angeles CA', 'Houston TX', 'Miami FL'],
    'texas': ['Houston TX', 'Dallas TX', 'Austin TX', 'San Antonio TX', 'Fort Worth TX'], 'california': ['Los Angeles CA', 'San Francisco CA', 'San Diego CA', 'Sacramento CA', 'San Jose CA'],
    'florida': ['Miami FL', 'Orlando FL', 'Tampa FL', 'Jacksonville FL'], 'new york': ['New York NY', 'Brooklyn NY', 'Buffalo NY'],
    'uk': ['London UK', 'Manchester UK', 'Birmingham UK', 'Leeds UK'], 'united kingdom': ['London UK', 'Manchester UK', 'Birmingham UK'],
    'pakistan': ['Islamabad Pakistan', 'Lahore Pakistan', 'Karachi Pakistan', 'Rawalpindi Pakistan'], 'uae': ['Dubai UAE', 'Abu Dhabi UAE', 'Sharjah UAE'],
    'saudi arabia': ['Riyadh Saudi Arabia', 'Jeddah Saudi Arabia', 'Dammam Saudi Arabia'], 'qatar': ['Doha Qatar'], 'kuwait': ['Kuwait City Kuwait'],
    'oman': ['Muscat Oman'], 'bahrain': ['Manama Bahrain'], 'canada': ['Toronto Canada', 'Vancouver Canada', 'Montreal Canada', 'Calgary Canada'],
    'australia': ['Sydney Australia', 'Melbourne Australia', 'Brisbane Australia', 'Perth Australia'], 'india': ['Mumbai India', 'Delhi India', 'Bangalore India'],
    'germany': ['Berlin Germany', 'Munich Germany'], 'france': ['Paris France', 'Lyon France'], 'spain': ['Madrid Spain', 'Barcelona Spain'],
    'italy': ['Milan Italy', 'Rome Italy'], 'turkey': ['Istanbul Turkey', 'Ankara Turkey'], 'singapore': ['Singapore'], 'japan': ['Tokyo Japan'],
    'south africa': ['Johannesburg South Africa', 'Cape Town South Africa'], 'brazil': ['Sao Paulo Brazil'], 'mexico': ['Mexico City Mexico']
}
BLOCKED = ('yelp.', 'yellowpages.', 'facebook.', 'instagram.', 'linkedin.', 'twitter.', 'x.com', 'google.', 'bing.', 'microsoft.', 'mapquest.', 'bbb.org', 'care.com', 'caring.com', 'indeed.', 'reddit.', 'wikipedia.', 'angi.', 'healthgrades.', 'zocdoc.', 'homes.com', 'zillow.', 'realtor.', 'amazon.', 'zoominfo.', 'apollo.io', 'dnb.com', 'aeroleads.', 'lusha.', 'rocketreach.', 'hunter.io', 'snov.io', 'uplead.', 'homecarelists.', 'clutch.co', 'goodfirms.co', 'bark.com', 'thumbtack.')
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

def expand_queries(raw_q):
    cq = re.sub(r'^[•\-\*\s]+', '', raw_q).strip(); lq = cq.lower()
    for reg, cities in sorted(REGIONS.items(), key=lambda x: -len(x[0])):
        if re.search(rf'\b{re.escape(reg)}\b', lq):
            niche = re.sub(rf'\b(in|across|near)?\s*{re.escape(reg)}\b', '', lq).strip()
            return [f"{niche} {c}" for c in cities], f"Expanded '{reg.title()}' across {len(cities)} major hubs!"
    return [cq], None

if st.button("🔎 Search Universal Data", type="primary", use_container_width=True):
    if not query_input.strip(): st.warning("Type what you are looking for in the search bar above!")
    else:
        status, found = st.empty(), {}
        sub_qs, note = expand_queries(query_input)
        for idx, sq in enumerate(sub_qs):
            status.info(f"🌐 {note or 'Scanning global web'} ({idx+1}/{len(sub_qs)}): **{sq}**...")
            for suffix in ["", "email phone"]:
                try:
                    with DDGS() as ddgs:
                        for r in ddgs.text(f"{sq} {suffix}".strip(), max_results=25):
                            href, title = r.get('href', ''), r.get('title', '').split('|')[0].split('-')[0].strip()
                            dom = urlparse(href).netloc.lower().replace('www.', '')
                            if href.startswith('http') and dom and not any(b in dom for b in BLOCKED) and dom not in found:
                                found[dom] = {'name': title, 'url': f"{urlparse(href).scheme}://{urlparse(href).netloc}", 'snip': r.get('body', '')}
                    time.sleep(0.3)
                except Exception: pass
            if len(found) >= scan_limit: break
        items = list(found.values())[:scan_limit]
        if not items: status.empty(); st.error("Search engine rate-limited—wait 10 seconds and click Search again!")
        else:
            status.info(f"🕵️ Deep-crawling {len(items)} websites in parallel (~8 seconds)...")
            hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}
            def enrich(b):
                name, url = b['name'], b['url']; emails, phones = set(), set(); extract_contacts(b['snip'], emails, phones)
                li, ig, fb, th, team, owner = None, None, None, None, None, 'N/A'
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
                if hunt_owners and owner == 'N/A':
                    try:
                        li_dom = "".join(["linkedin", ".com/in"])
                        with DDGS() as ddgs:
                            ph = list(ddgs.text(f'"{name}" (Founder OR CEO OR Owner) site:{li_dom}', max_results=1))
                            if ph and li_dom in ph[0].get('href', ''): owner = f"{ph[0]['title'].split('-')[0].strip()} ({ph[0]['href']})"
                    except Exception: pass
                return {'Business Name': name, 'Owner / Founder / CEO': owner, 'Phone Number': list(phones)[0] if phones else 'N/A', 'Email Address': ', '.join(list(emails)[:3]) if emails else 'N/A', 'Website': url, 'LinkedIn': li, 'Instagram': ig, 'Facebook': fb, 'Threads': th, 'Team / About Page': team}
            with ThreadPoolExecutor(max_workers=12) as ex: results = list(ex.map(enrich, items))
            status.empty(); df = pd.DataFrame(results)
            if only_verified and not df.empty: df = df[(df['Email Address'] != 'N/A') | (df['Phone Number'] != 'N/A') | df['LinkedIn'].notna() | df['Instagram'].notna() | df['Facebook'].notna()]
            st.session_state['leads_df'] = df

if 'leads_df' in st.session_state and not st.session_state['leads_df'].empty:
    df = st.session_state['leads_df']; st.success(f"✅ Found {len(df)} verified businesses!")
    lcols = {c: st.column_config.LinkColumn(c) for c in ['Website', 'LinkedIn', 'Instagram', 'Facebook', 'Threads', 'Team / About Page']}
