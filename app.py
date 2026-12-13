import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
from urllib.parse import urljoin, urlparse
import time

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="The Home of Data | B2B Lead Intelligence",
    page_icon="🌐",
    layout="wide"
)

# ==========================================
# MULTI-CITY COMMERCIAL HUB SLICER
# ==========================================
LOCATION_HUBS = {
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX", "El Paso, TX"],
    "california": ["Los Angeles, CA", "San Francisco, CA", "San Diego, CA", "San Jose, CA", "Sacramento, CA", "Fresno, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "Fort Lauderdale, FL", "St. Petersburg, FL"],
    "new york": ["New York City, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY"],
    "usa": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Miami, FL", "Dallas, TX", "Atlanta, GA"],
    "united states": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ", "Miami, FL", "Dallas, TX", "Atlanta, GA"],
    "uk": ["London, UK", "Manchester, UK", "Birmingham, UK", "Leeds, UK", "Glasgow, UK", "Bristol, UK"],
    "united kingdom": ["London, UK", "Manchester, UK", "Birmingham, UK", "Leeds, UK", "Glasgow, UK", "Bristol, UK"],
    "pakistan": ["Karachi, Pakistan", "Lahore, Pakistan", "Islamabad, Pakistan", "Rawalpindi, Pakistan", "Faisalabad, Pakistan", "Sialkot, Pakistan"],
    "uae": ["Dubai, UAE", "Abu Dhabi, UAE", "Sharjah, UAE", "Ajman, UAE", "Ras Al Khaimah, UAE"],
    "saudi arabia": ["Riyadh, Saudi Arabia", "Jeddah, Saudi Arabia", "Dammam, Saudi Arabia", "Khobar, Saudi Arabia", "Mecca, Saudi Arabia"],
    "qatar": ["Doha, Qatar", "Al Rayyan, Qatar", "Al Wakrah, Qatar"],
    "canada": ["Toronto, Canada", "Vancouver, Canada", "Montreal, Canada", "Calgary, Canada", "Ottawa, Canada", "Edmonton, Canada"],
    "australia": ["Sydney, Australia", "Melbourne, Australia", "Brisbane, Australia", "Perth, Australia", "Adelaide, Australia"],
    "india": ["Mumbai, India", "Bengaluru, India", "Delhi, India", "Hyderabad, India", "Pune, India", "Chennai, India"],
    "germany": ["Berlin, Germany", "Munich, Germany", "Hamburg, Germany", "Frankfurt, Germany", "Cologne, Germany"],
    "france": ["Paris, France", "Lyon, France", "Marseille, France", "Toulouse, France", "Nice, France"],
    "turkey": ["Istanbul, Turkey", "Ankara, Turkey", "Izmir, Turkey", "Bursa, Turkey", "Antalya, Turkey"],
    "singapore": ["Singapore Central", "Jurong, Singapore", "Tampines, Singapore", "Woodlands, Singapore"],
    "japan": ["Tokyo, Japan", "Osaka, Japan", "Yokohama, Japan", "Nagoya, Japan", "Fukuoka, Japan"],
    "south africa": ["Johannesburg, South Africa", "Cape Town, South Africa", "Durban, South Africa", "Pretoria, South Africa"],
    "brazil": ["Sao Paulo, Brazil", "Rio de Janeiro, Brazil", "Brasilia, Brazil", "Belo Horizonte, Brazil", "Curitiba, Brazil"],
    "mexico": ["Mexico City, Mexico", "Guadalajara, Mexico", "Monterrey, Mexico", "Puebla, Mexico", "Tijuana, Mexico"],
    "italy": ["Milan, Italy", "Rome, Italy", "Turin, Italy", "Naples, Italy", "Bologna, Italy"],
    "spain": ["Madrid, Spain", "Barcelona, Spain", "Valencia, Spain", "Seville, Spain", "Bilbao, Spain"],
    "netherlands": ["Amsterdam, Netherlands", "Rotterdam, Netherlands", "The Hague, Netherlands", "Utrecht, Netherlands"],
    "sweden": ["Stockholm, Sweden", "Gothenburg, Sweden", "Malmo, Sweden"],
    "switzerland": ["Zurich, Switzerland", "Geneva, Switzerland", "Basel, Switzerland"],
    "egypt": ["Cairo, Egypt", "Alexandria, Egypt", "Giza, Egypt"],
    "nigeria": ["Lagos, Nigeria", "Abuja, Nigeria", "Port Harcourt, Nigeria"],
    "kenya": ["Nairobi, Kenya", "Mombasa, Kenya", "Kisumu, Kenya"],
    "malaysia": ["Kuala Lumpur, Malaysia", "George Town, Malaysia", "Johor Bahru, Malaysia"],
    "indonesia": ["Jakarta, Indonesia", "Surabaya, Indonesia", "Bandung, Indonesia"],
    "philippines": ["Manila, Philippines", "Cebu City, Philippines", "Davao City, Philippines"]
}

BLOCKED_DOMAINS = {
    "yelp.com", "yellowpages.com", "zoominfo.com", "apollo.io", "lusha.com",
    "clutch.co", "linkedin.com", "facebook.com", "instagram.com", "twitter.com",
    "x.com", "threads.net", "youtube.com", "tiktok.com", "pinterest.com",
    "glassdoor.com", "indeed.com", "bbb.org", "mapquest.com", "foursquare.com",
    "tripadvisor.com", "crunchbase.com", "dnb.com", "opencorporates.com",
    "wikipedia.org", "reddit.com", "quora.com", "medium.com", "goodfirms.co",
    "upcity.com", "expertise.com", "thumbtack.com", "angi.com", "homeadvisor.com",
    "healthgrades.com", "zocdoc.com", "webmd.com", "care.com", "caring.com",
    "aplaceformom.com", "senioradvisor.com", "google.com", "bing.com", "yahoo.com"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==========================================
# QUERY PARSING & MULTI-CITY EXPANSION
# ==========================================
def parse_and_slice_query(raw_query: str):
    q_lower = raw_query.lower().strip()
    matched_region = None
    for region in sorted(LOCATION_HUBS.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(region)}\b", q_lower):
            matched_region = region
            break

    if matched_region:
        niche = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(matched_region)}\b", "", raw_query, flags=re.IGNORECASE).strip()
        niche = re.sub(r"\s+", " ", niche).strip(" ,-")
        hubs = LOCATION_HUBS[matched_region]
        return niche if niche else raw_query, hubs, matched_region.title()
    else:
        parts = re.split(r"\b(?:in|near|around)\b", raw_query, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[1].strip():
            return parts[0].strip(), [parts[1].strip()], parts[1].strip()
        return raw_query, [raw_query], "Custom Query"

# ==========================================
# DISCOVERY ENGINE 1: OPENSTREETMAP + OPEN-METEO
# ==========================================
def discover_osm_leads(niche: str, hubs: list):
    osm_leads = {}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2]

    for hub in hubs[:5]:
        try:
            geo_res = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": hub.split(",")[0], "count": 1, "language": "en", "format": "json"},
                timeout=6
            ).json()
            if not geo_res.get("results"):
                continue
            lat = geo_res["results"][0]["latitude"]
            lon = geo_res["results"][0]["longitude"]

            overpass_query = f"""
            [out:json][timeout:12];
            (
              node(around:18000,{lat},{lon})["name"]["website"];
              way(around:18000,{lat},{lon})["name"]["website"];
            );
            out center 150;
            """
            ov_res = requests.post(
                "https://overpass-api.de/api/interpreter",
                data={"data": overpass_query},
                timeout=14
            ).json()

            for el in ov_res.get("elements", []):
                tags = el.get("tags", {})
                name = tags.get("name", "").strip()
                website = tags.get("website") or tags.get("contact:website") or ""
                if not name or not website:
                    continue

                tag_blob = " ".join([str(v).lower() for v in tags.values()])
                if keywords and not any(k in tag_blob for k in keywords):
                    continue

                if not website.startswith("http"):
                    website = "https://" + website
                parsed_w = urlparse(website)
                domain = parsed_w.netloc.lower().replace("www.", "")
                if not domain or any(b in domain for b in BLOCKED_DOMAINS):
                    continue

                if domain not in osm_leads:
                    osm_leads[domain] = {
                        "Business Name": name,
                        "Website": f"{parsed_w.scheme}://{parsed_w.netloc}",
                        "Domain": domain,
                        "Hub": hub,
                        "OSM Phone": tags.get("phone") or tags.get("contact:phone") or "",
                        "OSM Email": tags.get("email") or tags.get("contact:email") or ""
                    }
        except Exception:
            continue

    return osm_leads

# ==========================================
# DISCOVERY ENGINE 2: DUCKDUCKGO WEB DISCOVERY
# ==========================================
def discover_ddg_leads(niche: str, hubs: list):
    ddg_leads = {}
    queries = []
    for hub in hubs:
        queries.append(f'"{niche}" "{hub}" contact OR about')
        queries.append(f'{niche} in {hub} official website')

    with DDGS() as ddgs:
        for q in queries[:10]:
            try:
                results = list(ddgs.text(q, max_results=15))
                for r in results:
                    href = r.get("href", "")
                    title = r.get("title", "")
                    if not href.startswith("http"):
                        continue
                    parsed = urlparse(href)
                    domain = parsed.netloc.lower().replace("www.", "")
                    if not domain or any(b in domain for b in BLOCKED_DOMAINS):
                        continue
                    if any(domain.endswith(ext) for ext in [".gov", ".edu", ".org"]):
                        continue

                    clean_name = re.split(r"\s[|\-\–\—\:]\s", title)[0].strip()
                    if len(clean_name) < 2 or len(clean_name) > 70:
                        clean_name = domain.split(".")[0].replace("-", " ").title()

                    if domain not in ddg_leads:
                        ddg_leads[domain] = {
                            "Business Name": clean_name,
                            "Website": f"{parsed.scheme}://{parsed.netloc}",
                            "Domain": domain,
                            "Hub": q,
                            "OSM Phone": "",
                            "OSM Email": ""
                        }
                time.sleep(0.35)
            except Exception:
                continue

    return ddg_leads

# ==========================================
# DATA EXTRACTION HELPERS (PHONES, EMAILS, LEADERS)
# ==========================================
def extract_phones(text: str, seed_phone: str = ""):
    raw_matches = re.findall(
        r"(?:\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{3,4}",
        text
    )
    if seed_phone:
        raw_matches.insert(0, seed_phone)

    valid_phones = []
    seen_digits = set()

    for m in raw_matches:
        cleaned = re.sub(r"\s+", " ", m).strip()
        digits = re.sub(r"\D", "", cleaned)

        if len(digits) < 10 or len(digits) > 15:
            continue
        if len(set(digits)) <= 2:
            continue
        if any(bad in digits for bad in ["1234567", "0000000", "9999999", "1111111", "55501"]):
            continue
        if re.match(r"^(19|20)\d{2}(0[1-9]|1[0-2])", digits):
            continue

        key = digits[-10:]
        if key not in seen_digits:
            seen_digits.add(key)
            valid_phones.append(cleaned)

    primary = valid_phones[0] if valid_phones else "Not Found"
    alt = ", ".join(valid_phones[1:4]) if len(valid_phones) > 1 else "None"
    return primary, alt

def extract_emails(text: str, html: str, seed_email: str = ""):
    found = set()
    if seed_email and "@" in seed_email:
        found.add(seed_email.lower().strip())

    mailto_matches = re.findall(r"mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})", html, re.IGNORECASE)
    text_matches = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", text)

    for em in mailto_matches + text_matches:
        em_l = em.lower().strip()
        if any(em_l.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js"]):
            continue
        if any(bad in em_l for bad in ["example.com", "domain.com", "sentry.io", "wixpress.com", "email.com", "@2x"]):
            continue
        if len(em_l.split("@")[0]) > 35:
            continue
        found.add(em_l)

    return ", ".join(sorted(found)[:4]) if found else "Not Found"

def extract_decision_makers(text: str, company_name: str):
    titles = r"(?:Founder|Co-Founder|CEO|Chief Executive Officer|Owner|President|Managing Director|Managing Partner|Principal)"
    patterns = [
        rf"([A-Z][a-z]{{1,15}}\s+[A-Z][a-z]{{1,18}})\s*(?:,|-|\–|\|)\s*{titles}",
        rf"{titles}\s*(?::|-|\–|\|)?\s*([A-Z][a-z]{{1,15}}\s+[A-Z][a-z]{{1,18}})"
    ]
    leaders = []
    for pat in patterns:
        for match in re.findall(pat, text):
            name = match.strip()
            if name not in leaders and len(name.split()) == 2:
                leaders.append(name)
        if leaders:
            break

    if not leaders:
        try:
            with DDGS() as ddgs:
                q = f'site:linkedin.com/in "{company_name}" (Founder OR CEO OR Owner OR President OR "Managing Director")'
                res = list(ddgs.text(q, max_results=2))
                for r in res:
                    t = r.get("title", "")
                    candidate = re.split(r"\s[-|\–]\s", t)[0].strip()
                    if 2 <= len(candidate.split()) <= 3 and all(w[0].isupper() for w in candidate.split() if w.isalpha()):
                        leaders.append(f"{candidate} (LinkedIn)")
                        break
        except Exception:
            pass

    return ", ".join(leaders[:2]) if leaders else "Not Listed"

# ==========================================
# PARALLEL DEEP SITE CRAWLER (12 WORKERS)
# ==========================================
def enrich_single_business(lead: dict):
    base_url = lead["Website"]
    all_text = ""
    all_html = ""
    socials = {"LinkedIn": "", "Instagram": "", "Facebook": "", "Threads": ""}
    team_page = ""

    candidate_paths = ["", "/contact", "/contact-us", "/about", "/about-us", "/team", "/leadership", "/our-team"]
    visited = set()

    try:
        resp = requests.get(base_url, headers=HEADERS, timeout=7)
        if resp.status_code == 200:
            visited.add(base_url.rstrip("/"))
            all_html += resp.text
            soup = BeautifulSoup(resp.text, "html.parser")
            all_text += " " + soup.get_text(" ", strip=True)

            discovered_subpages = []
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                full_url = urljoin(base_url, href)
                low_url = full_url.lower()

                if "linkedin.com/" in low_url and not socials["LinkedIn"]:
                    socials["LinkedIn"] = full_url
                elif "instagram.com/" in low_url and not socials["Instagram"]:
                    socials["Instagram"] = full_url
                elif "facebook.com/" in low_url and not socials["Facebook"]:
                    socials["Facebook"] = full_url
                elif "threads.net/" in low_url and not socials["Threads"]:
                    socials["Threads"] = full_url

                if urlparse(full_url).netloc == urlparse(base_url).netloc:
                    if any(k in low_url for k in ["/team", "/leadership", "/about", "/staff", "/founders", "/management"]):
                        if not team_page:
                            team_page = full_url
                    if any(k in low_url for k in ["/contact", "/about", "/team", "/leadership"]):
                        clean_sub = full_url.split("#")[0].rstrip("/")
                        if clean_sub not in visited and clean_sub not in discovered_subpages:
                            discovered_subpages.append(clean_sub)

            for p in candidate_paths[1:]:
                guess = urljoin(base_url, p).rstrip("/")
                if guess not in visited and guess not in discovered_subpages:
                    discovered_subpages.append(guess)

            for sub_url in discovered_subpages[:3]:
                try:
                    sub_resp = requests.get(sub_url, headers=HEADERS, timeout=5)
                    if sub_resp.status_code == 200:
                        visited.add(sub_url)
                        all_html += " " + sub_resp.text
                        sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
                        all_text += " " + sub_soup.get_text(" ", strip=True)
                except Exception:
                    continue
    except Exception:
        pass

    primary_phone, alt_phone = extract_phones(all_text, lead.get("OSM Phone", ""))
    emails = extract_emails(all_text, all_html, lead.get("OSM Email", ""))
    decision_maker = extract_decision_makers(all_text, lead["Business Name"])

    return {
        "Business Name": lead["Business Name"],
        "Website": base_url,
        "Primary Phone": primary_phone,
        "Alternate Phone(s)": alt_phone,
        "Emails": emails,
        "Decision-Maker / Leader": decision_maker,
        "LinkedIn": socials["LinkedIn"] or "Not Found",
        "Instagram": socials["Instagram"] or "Not Found",
        "Facebook": socials["Facebook"] or "Not Found",
        "Threads": socials["Threads"] or "Not Found",
        "Team / About Page": team_page or "Not Found"
    }

# ==========================================
# MAIN UI: UNIVERSAL DISCOVERY & ENRICHMENT PORTAL
# ==========================================
st.title("🌐 The Home of Data")
st.caption("High-Volume Universal B2B Lead Discovery & Deep Website Enrichment Engine")

with st.container():
    col1, col2 = st.columns([4, 1])
    with col1:
        query = st.text_input(
            "Universal Lead Search",
            placeholder='e.g. "home care agencies in Texas", "software houses in Pakistan", "dental clinics in UAE"',
            label_visibility="collapsed"
        )
    with col2:
        max_leads = st.selectbox("Target Volume", [25, 50, 100, 150], index=1, label_visibility="collapsed")

search_clicked = st.button("🚀 Discover & Deep-Enrich Leads", type="primary", use_container_width=True)

if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()

if search_clicked and query.strip():
    niche, hubs, region_label = parse_and_slice_query(query)
    st.info(f"📍 **Multi-City Slicer Active ({region_label}):** Expanding **{niche}** across `{', '.join(hubs)}`")

    status_box = st.status("Running Multi-Source Discovery & 12-Worker Deep Crawler...", expanded=True)

    with status_box:
        st.write("🗺️ **Phase 1:** Querying OpenStreetMap Overpass & Open-Meteo Geocoding API...")
        osm_results = discover_osm_leads(niche, hubs)
        st.write(f"✅ Found **{len(osm_results)}** map-verified business domains.")

        st.write("🔎 **Phase 2:** Running DuckDuckGo multi-hub web discovery (filtering out directories)...")
        ddg_results = discover_ddg_leads(niche, hubs)
        st.write(f"✅ Found **{len(ddg_results)}** web-discovered business domains.")

        combined = {**osm_results, **ddg_results}
        target_list = list(combined.values())[:max_leads]
        st.write(f"⚡ **Phase 3:** Deep-crawling **{len(target_list)}** unique websites across 12 parallel workers...")

        progress_bar = st.progress(0)
        enriched_records = []

        with ThreadPoolExecutor(max_workers=12) as executor:
            futures = {executor.submit(enrich_single_business, item): item for item in target_list}
            for idx, future in enumerate(as_completed(futures), 1):
                try:
                    enriched_records.append(future.result())
                except Exception:
                    pass
                progress_bar.progress(idx / max(len(target_list), 1))

        status_box.update(label=f"✅ Extraction Complete! Enriched {len(enriched_records)} B2B Leads.", state="complete", expanded=False)

    if enriched_records:
        st.session_state.leads_df = pd.DataFrame(enriched_records)
    else:
        st.warning("No matching business websites were extracted. Try broadening your location or industry keywords.")

# ==========================================
# RESULTS DISPLAY (3 INTERACTIVE TABS + CSV)
# ==========================================
if not st.session_state.leads_df.empty:
    df = st.session_state.leads_df

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Businesses", len(df))
    m2.metric("With Phone Numbers", len(df[df["Primary Phone"] != "Not Found"]))
    m3.metric("With Public Emails", len(df[df["Emails"] != "Not Found"]))
    m4.metric("Decision-Makers Found", len(df[df["Decision-Maker / Leader"] != "Not Listed"]))

    csv_data = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="📥 Download Master CSV",
        data=csv_data,
        file_name="the_home_of_data_leads.csv",
        mime="text/csv"
    )

    tab1, tab2, tab3 = st.tabs([
        "📋 Tab 1: Core Contacts & Decision-Makers",
        "🔗 Tab 2: Social Profiles & Leadership Pages",
        "🪪 Tab 3: Click-to-Inspect Business Card"
    ])

    with tab1:
        core_cols = ["Business Name", "Website", "Primary Phone", "Alternate Phone(s)", "Emails", "Decision-Maker / Leader"]
        st.dataframe(
            df[core_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Website": st.column_config.LinkColumn("Website")
            }
        )

    with tab2:
        social_cols = ["Business Name", "LinkedIn", "Instagram", "Facebook", "Threads", "Team / About Page"]
        st.dataframe(
            df[social_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "LinkedIn": st.column_config.LinkColumn("LinkedIn"),
                "Instagram": st.column_config.LinkColumn("Instagram"),
                "Facebook": st.column_config.LinkColumn("Facebook"),
                "Threads": st.column_config.LinkColumn("Threads"),
                "Team / About Page": st.column_config.LinkColumn("Team / About Page")
            }
        )

    with tab3:
        selected_biz = st.selectbox("Select a Business to Inspect", df["Business Name"].tolist())
        row = df[df["Business Name"] == selected_biz].iloc[0]

        st.markdown(f"### 🏢 {row['Business Name']}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**🌐 Website:** {row['Website']}")
            st.markdown(f"**📞 Primary Phone:** `{row['Primary Phone']}`")
            st.markdown(f"**📱 Alternate Phone(s):** `{row['Alternate Phone(s)']}`")
            st.markdown(f"**✉️ Public Email(s):** `{row['Emails']}`")
            st.markdown(f"**👤 Decision-Maker / Leader:** **{row['Decision-Maker / Leader']}**")
        with c2:
            st.markdown(f"**💼 LinkedIn:** {row['LinkedIn']}")
            st.markdown(f"**📸 Instagram:** {row['Instagram']}")
            st.markdown(f"**📘 Facebook:** {row['Facebook']}")
            st.markdown(f"**🧵 Threads:** {row['Threads']}")
            st.markdown(f"**👥 Team / About Page:** {row['Team / About Page']}")
