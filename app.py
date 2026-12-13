import streamlit as st
import re, requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="The Home of Data | Universal Lead Engine", page_icon="🔎", layout="wide")
st.title("🔎 The Home of Data")
st.caption("Universal B2B Search Engine — Search any business, industry, city, state, or 30+ countries worldwide.")

query_input = st.text_input("Search Bar", label_visibility="collapsed", placeholder="Search anything... e.g., home care agencies in Texas, software houses in Pakistan, real estate in UAE")

c_opt1, c_opt2, c_opt3 = st.columns(3)
only_verified = c_opt1.checkbox("Hide empty rows (require Phone, Email, or Socials)", value=True)
hunt_owners = c_opt2.checkbox("Deep-Hunt Owner / Founder / CEO", value=True)
scan_limit = c_opt3.slider("Max businesses to scan", 10, 60, 30)

REGIONS = {
    'usa': ['New York NY', 'Los Angeles CA', 'Chicago IL', 'Houston TX'], 'united states': ['New York NY', 'Los Angeles CA', 'Houston TX', 'Miami FL'],
    'texas': ['Houston TX', 'Dallas TX', 'Austin TX', 'San Antonio TX'], 'california': ['Los Angeles CA', 'San Francisco CA', 'San Diego CA'],
    'florida': ['Miami FL', 'Orlando FL', 'Tampa FL', 'Jacksonville FL'], 'new york': ['New York NY', 'Brooklyn NY', 'Buffalo NY'],
    'uk': ['London UK', 'Manchester UK', 'Birmingham UK', 'Leeds UK'], 'united kingdom': ['London UK', 'Manchester UK', 'Birmingham UK'],
    'pakistan': ['Islamabad Pakistan', 'Lahore Pakistan', 'Karachi Pakistan', 'Rawalpindi Pakistan'],
    'uae': ['Dubai UAE', 'Abu Dhabi UAE', 'Sharjah UAE'], 'saudi arabia': ['Riyadh Saudi Arabia', 'Jeddah Saudi Arabia', 'Dammam Saudi Arabia'],
    'qatar': ['Doha Qatar'], 'kuwait': ['Kuwait City Kuwait'], 'oman': ['Muscat Oman'], 'bahrain': ['Manama Bahrain'],
    'canada': ['Toronto Canada', 'Vancouver Canada', 'Montreal Canada', 'Calgary Canada'],
    'australia': ['Sydney Australia', 'Melbourne Australia', 'Brisbane Australia', 'Perth Australia'],
    'new zealand': ['Auckland New Zealand', 'Wellington New Zealand'], 'india': ['Mumbai India', 'Delhi India', 'Bangalore India', 'Hyderabad India'],
    'germany': ['Berlin Germany', 'Munich Germany', 'Frankfurt Germany'], 'france': ['Paris France', 'Lyon France', 'Marseille France'],
    'spain': ['Madrid Spain', 'Barcelona Spain'], 'italy': ['Milan Italy', 'Rome Italy'], 'netherlands': ['Amsterdam Netherlands', 'Rotterdam Netherlands'],
    'turkey': ['Istanbul Turkey', 'Ankara Turkey'], 'malaysia': ['Kuala Lumpur Malaysia'], 'singapore': ['Singapore'],
    'indonesia': ['Jakarta Indonesia'], 'philippines': ['Manila Philippines'], 'japan': ['Tokyo Japan', 'Osaka Japan'],
    'south korea': ['Seoul South Korea'], 'south africa': ['Johannesburg South Africa', 'Cape Town South Africa'],
    'nigeria': ['Lagos Nigeria', 'Abuja Nigeria'], 'egypt': ['Cairo Egypt'], 'brazil': ['Sao Paulo Brazil', 'Rio de Janeiro Brazil'], 'mexico': ['Mexico City Mexico']
}

BLOCKED = ('yelp.', 'yellowpages.', 'facebook.', 'instagram.', 'linkedin.', 'twitter.', 'x.com', 'google.', 'bing.', 'microsoft.', 'mapquest.', 'bbb.org', 'care.com', 'caring.com', 'indeed.', 'reddit.', 'wikipedia.', 'angi.', 'healthgrades.', 'zocdoc.', 'homes.com', 'zillow.', 'realtor.', 'amazon.', 'zoominfo.', 'apollo.io', 'dnb.com', 'aeroleads.', 'lusha.', 'rocketreach.', 'hunter.io', 'snov.io', 'uplead.', 'homecarelists.', 'clutch.co', 'goodfirms.co', 'bark.com', 'thumbtack.')
EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}')
EXEC_RE = re.compile(r'([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})\s*[-–|,:]\s*(?:Founder|Co-Founder|CEO|Chief Executive Officer|Owner|President|Managing Director)', re.I)

def extract_contacts(text, emails, phones):
    for em in EMAIL_RE.findall(text):
        e = em.lower().strip()
        if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff')) and not any(b in e for b in ['sentry', 'example.com', 'wixpress', 'domain.com', 'noreply', 'no-reply', 'doe@']):
            if not (len(e.split('@')[0]) > 25 and re.fullmatch(r'[0-9a-f]+', e.split('@')[0])): emails.add(e)
    for ph in PHONE_RE.findall(text):
        clean_p = ph.strip()
        digits = re.sub(r'\D', '', clean_p)
        if '.' not in clean_p and not re.match(r'^20\d{2}-\d{2}-\d{2}', clean_p) and len(set(digits)) > 3 and not any(f in digits for f in ['1234567', '0000000', '9999999', '55501']):
            phones.add(clean_p)

def expand_queries(raw_q):
    clean_q = re.sub(r'^[•\-\*\s]+', '', raw_q).strip()
    low_q = clean_q.lower()
    for reg, cities in sorted(REGIONS.items(), key=lambda x: -len(x[0])):
        if re.search(rf'\b{re.escape(reg)}\b', low_q):
            niche = re.sub(rf'\b(in|across|near)?\s*{re.escape(reg)}\b', '', low_q).strip()
            return [f"{niche} in {c}" for c in cities], f"Expanded '{reg.title()}' across {len(cities)} major hubs!"
    return [clean_q], None

if st.button("🔎 Search Universal Data", type="primary", use_container_width=True):
    if not query_input.strip(): st.warning("Type what you are looking for in the search bar above!")
    else:
        status, found = st.empty(), {}
        sub_qs, note = expand_queries(query_input)
        per_q = max(12, (scan_limit // len(sub_qs)) + 6)
        for idx, sq in enumerate(sub_qs):
            status.info(f"🌐 {note or 'Scanning global web'} ({idx+1}/{len(sub_qs)}): **{sq}**...")
            try:
                with DDGS() as ddgs:
                    for r in ddgs.text(f'{sq} "contact us"', max_results=per_q):
                        href, title = r.get('href', ''), r.get('title', '').split('|')[0].split('-')[0].strip()
                        dom = urlparse(href).netloc.lower().replace('www.', '')
                        if href.startswith('http') and dom and not any(b in dom for b in BLOCKED) and dom not in found:
                            found[dom] = {'name': title, 'url': f"{urlparse(href).scheme}://{urlparse(href).netloc}", 'snip': r.get('body', '')}
            except Exception: pass
            if len(found) >= scan_limit: break

        items = list(found.values())[:scan_limit]
        if not items:
            status.empty(); st.error("Search engine asked for a brief cooldown—wait 10 seconds and click Search again!")
        else:
            status.info(f"🕵️ Fast-crawling {len(items)} websites in parallel (~8 seconds)...")
            hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}
            def enrich(b):
                name, url = b['name'], b['url']
                emails, phones = set(), set()
                extract_contacts(b['snip'], emails, phones)
                li, ig, fb, th, team, owner = None, None, None, None, None, 'N/A'
                dom = urlparse(url).netloc.lower().replace('www.', '')
                pages = [url]
                try:
                    res = requests.get(url, headers=hdrs, timeout=5)
                    if res.status_code == 200:
                        soup = BeautifulSoup(res.text, 'html.parser')
                        if soup.title and soup.title.string:
                            t = soup.title.string.split('|')[0].split('-')[0].strip()
                            if 2 < len(t) < 55 and not any(x in t.lower() for x in ['access denied', '403', '404', 'blocked']): name = t
                        for a in soup.find_all('a', href=True):
                            h = a['href'].strip()
                            if h.lower().startswith('mailto:'): extract_contacts(h.split(':', 1)[1].split('?')[0], emails, phones)
                            elif h.lower().startswith('tel:'): extract_contacts(h.split(':', 1)[1], emails, phones)
                            full = urljoin(url, h); low = full.lower()
                            if any(k in low for k in ['contact', 'about', 'team', 'leadership']) and len(pages) < 3 and dom in low and full not in pages: pages.append(full)
                            if 'linkedin.com' in low and not li: li = full
                            elif 'instagram.com' in low and not ig: ig = full
                            elif 'facebook.com' in low and not fb: fb = full
                          with ThreadPoolExecutor(max_workers=12) as ex: results = list(ex.map(enrich, items))
            status.empty()
            df = pd.DataFrame(results)
            if only_verified and not df.empty: df = df[(df['Email Address'] != 'N/A') | (df['Phone Number'] != 'N/A') | df['LinkedIn'].notna() | df['Instagram'].notna() | df['Facebook'].notna()]
            st.session_state['leads_df'] = df

if 'leads_df' in st.session_state and not st.session_state['leads_df'].empty:
    df = st.session_state['leads_df']
    st.success(f"✅ Found {len(df)} verified businesses!")
    link_cols = {c: st.column_config.LinkColumn(c) for c in ['Website', 'LinkedIn', 'Instagram', 'Facebook', 'Threads', 'Team / About Page']}
    t1, t2, t3 = st.tabs(["📋 Core Contacts & Decision-Makers", "🌐 Social Profiles & Team Pages", "🔍 Click-to-Inspect Business Card"])
    with t1: st.dataframe(df[['Business Name', 'Owner / Founder / CEO', 'Phone Number', 'Email Address', 'Website']], column_config=link_cols, use_container_width=True)
    with t2: st.dataframe(df[['Business Name', 'LinkedIn', 'Instagram', 'Facebook', 'Threads', 'Team / About Page']], column_config=link_cols, use_container_width=True)
    with t3:
        biz = st.selectbox("Click to select any business and view full contact card:", df['Business Name'].tolist())
        r = df[df['Business Name'] == biz].iloc[0]
        c1, c2 = st.columns(2)
        c1.subheader(r['Business Name']); c1.write(f"**👤 Owner/CEO:** {r['Owner / Founder / CEO']}"); c1.write(f"**📞 Phone:** {r['Phone Number']}"); c1.write(f"**✉️ Email:** {r['Email Address']}"); c1.write(f"**🌍 Website:** {r['Website']}")
        c2.subheader("Social & Team Links"); c2.write(f"**💼 LinkedIn:** {r['LinkedIn'] or 'N/A'}"); c2.write(f"**📸 Instagram:** {r['Instagram'] or 'N/A'}"); c2.write(f"**📘 Facebook:** {r['Facebook'] or 'N/A'}"); c2.write(f"**🧵 Threads:** {r['Threads'] or 'N/A'}"); c2.write(f"**👥 Team Page:** {r['Team / About Page'] or 'N/A'}")
    st.download_button("📥 Download Complete Master CSV", df.to_csv(index=False).encode('utf-8'), "the_home_of_data_leads.csv", "text/csv", type="primary")

                            ph = list(ddgs.text(f'"{name}" (Founder OR CEO OR Owner) site:{li_dom}', max_results=1))
                            if ph and li_dom in ph[0].get('href', ''): owner = f"{ph[0]['title'].split('-')[0].strip()} ({ph[0]['href']})"
                    except Exception: pass
                return {'Business Name': name, 'Owner / Founder / CEO': owner, 'Phone Number': list(phones)[0] if phones else 'N/A', 'Email Address': ', '.join(list(emails)[:3]) if emails else 'N/A', 'Website': url, 'LinkedIn': li, 'Instagram': ig, 'Facebook': fb, 'Threads': th, 'Team / About Page': team}
