import streamlit as st
import re, requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, quote_plus
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="The Home of Data | Universal Lead Engine", page_icon="🔎", layout="wide")
st.title("🔎 The Home of Data")
st.caption("Universal B2B Search Engine — Search any business, industry, city, or country naturally just like Google.")

query_input = st.text_input("", placeholder="Search anything... e.g., 'home health agencies in Houston', 'dental clinics in Islamabad', 'IT companies in Dubai'")

c_opt1, c_opt2, c_opt3 = st.columns(3)
only_verified = c_opt1.checkbox("Hide empty rows (require Phone, Email, or Socials)", value=True)
hunt_owners = c_opt2.checkbox("Deep-Hunt Owner / Founder / CEO", value=True)
scan_limit = c_opt3.slider("Max businesses to scan", 10, 60, 30)

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}')
EXEC_RE = re.compile(r'([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})\s*[-–|,:]\s*(?:Founder|Co-Founder|CEO|Chief Executive Officer|Owner|President|Managing Director)', re.I)
BLOCKED = ('yelp.', 'yellowpages.', 'facebook.', 'instagram.', 'linkedin.', 'twitter.', 'x.com', 'google.', 'bing.', 'microsoft.', 'mapquest.', 'bbb.org', 'care.com', 'caring.com', 'indeed.', 'reddit.', 'wikipedia.', 'angi.', 'healthgrades.', 'zocdoc.', 'homes.com', 'zillow.', 'realtor.', 'amazon.', 'zoominfo.', 'apollo.io', 'dnb.com')

def extract_contacts(text, emails, phones):
    for em in EMAIL_RE.findall(text):
        e = em.lower().strip()
        if not e.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.js', '.css', '.woff')) and not any(b in e for b in ['sentry', 'example.com', 'wixpress', 'domain.com', 'noreply', 'no-reply']):
            if not (len(e.split('@')[0]) > 25 and re.fullmatch(r'[0-9a-f]+', e.split('@')[0])):
                emails.add(e)
    for ph in PHONE_RE.findall(text):
        if '.' not in ph and not re.match(r'^20\d{2}-\d{2}-\d{2}', ph.strip()):
            phones.add(ph.strip())

def universal_discover(raw_query):
    found = {}
    hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}
    search_host = "".join(["https://www.", "bing.com", "/search?q="])
    for offset in range(1, 30, 10):
        try:
            q_enc = quote_plus(f"{raw_query} contact email phone")
            r = requests.get(f"{search_host}{q_enc}&first={offset}", headers=hdrs, timeout=10)
            soup = BeautifulSoup(r.text, 'html.parser')
            for li in soup.select('li.b_algo'):
                a = li.find('a', href=True)
                if not a: continue
                href = a['href']
                title = a.get_text(" ", strip=True).split('|')[0].split('-')[0].strip()
                dom = urlparse(href).netloc.lower().replace('www.', '')
                if href.startswith('http') and dom and not any(b in dom for b in BLOCKED) and dom not in found:
                    found[dom] = {'name': title, 'url': f"{urlparse(href).scheme}://{urlparse(href).netloc}", 'snip': li.get_text(" ", strip=True)}
        except Exception:
            pass
    return list(found.values())

if st.button("🔎 Search Universal Data", type="primary", use_container_width=True):
    if not query_input.strip():
        st.warning("Type what you are looking for in the search bar above!")
    else:
        q = query_input.strip()
        status = st.empty()
        status.info(f"🌐 Scanning global web for **{q}**...")
        items = universal_discover(q)[:scan_limit]
        if not items:
            st.error("No direct business sites returned right now—try rephrasing slightly (e.g., 'home health agency Houston TX').")
        else:
            status.info(f"🕵️ Deep-crawling {len(items)} websites for Phones, Emails, Socials & Owner/CEO...")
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
                        s_host = "".join(["https://www.", "bing.com", "/search?q="])
                        li_dom = "".join(["linkedin", ".com/in"])
                        pq = quote_plus(f'"{name}" (Founder OR CEO OR Owner) site:{li_dom}')
                        pr = requests.get(f"{s_host}{pq}", headers=hdrs, timeout=6)
                        first_hit = BeautifulSoup(pr.text, 'html.parser').select_one(f'li.b_algo a[href*="{li_dom}"]')
                        if first_hit:
                            owner = f"{first_hit.get_text(' ', strip=True).split('-')[0].strip()} ({first_hit['href']})"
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
    tab1, tab2, tab3 = st.tabs(["📋 Core Contacts & Decision-Makers", "🌐 Social Profiles & Team Pages", "🔍 Click-to-Inspect Business Card"])
    with tab1:
        st.dataframe(df[['Business Name', 'Owner / Founder / CEO', 'Phone Number', 'Email Address', 'Website']], use_container_width=True)
    with tab2:
        st.dataframe(df[['Business Name', 'LinkedIn', 'Instagram', 'Facebook', 'Threads', 'Team / About Page']], use_container_width=True)
    with tab3:
        selected_biz = st.selectbox("Click to select any business and view full contact card:", df['Business Name'].tolist())
        row = df[df['Business Name'] == selected_biz].iloc[0]
        c_left, c_right = st.columns(2)
        with c_left:
            st.subheader(row['Business Name'])
            st.write(f"**👤 Responsible Person (Owner/CEO):** {row['Owner / Founder / CEO']}")
            st.write(f"**📞 Phone Number:** {row['Phone Number']}")
            st.write(f"**✉️ Email Address:** {row['Email Address']}")
            st.write(f"**🌍 Website:** {row['Website']}")
        with c_right:
            st.subheader("Social & Leadership Links")
            st.write(f"**💼 LinkedIn:** {row['LinkedIn']}")
            st.write(f"**📸 Instagram:** {row['Instagram']}")
            st.write(f"**📘 Facebook:** {row['Facebook']}")
            st.write(f"**🧵 Threads:** {row['Threads']}")
            st.write(f"**👥 Team Page:** {row['Team / About Page']}")
