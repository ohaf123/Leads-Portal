import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import json
from urllib.parse import urljoin, urlparse
import time

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="QUARRY",
    page_icon="⛏️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ==========================================
# DESIGN AND GOOGLE MAPS LOOKUP
# ==========================================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@800&family=IBM+Plex+Sans:wght@400;600&display=swap');
.stApp { background:#E9E8E4; color:#1E2328; font-family:'IBM Plex Sans',sans-serif; }
h1,h2,h3 { font-family:'Big Shoulders Display',sans-serif !important; color:#1E2328; }
.quarry { position:relative; overflow:hidden; background:#1E2328; border-radius:6px; padding:36px 34px 44px; margin-bottom:24px; border-bottom:10px solid #F2B705; }
.quarry::after { content:""; position:absolute; right:0; bottom:0; width:58%; height:100%;
  background:#3A4047; clip-path:polygon(100% 0,78% 0,78% 24%,56% 24%,56% 48%,34% 48%,34% 72%,12% 72%,12% 100%,100% 100%); }
.quarry::before { content:""; position:absolute; z-index:1; right:0; bottom:0; width:40%; height:74%;
  background:repeating-linear-gradient(#6B7075 0 14px,#565C63 14px 17px,#7C8085 17px 34px,#4A5056 34px 37px);
  clip-path:polygon(100% 0,72% 0,72% 30%,46% 30%,46% 62%,20% 62%,20% 100%,100% 100%); }
.quarry h1 { position:relative; z-index:2; color:#F2B705 !important; font-size:clamp(3.2rem,9vw,6rem); line-height:.95; margin:0; padding:0; }
.quarry p { position:relative; z-index:2; color:#fff; margin:12px 0 0; max-width:25rem; font-size:1.1rem; text-shadow:0 1px 6px #1E2328; }
.stButton button, .stDownloadButton button { border-radius:4px; font-weight:600; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background:#F2B705 !important; border-color:#F2B705 !important; color:#1E2328 !important; }
[data-testid="stMetric"] { background:#fff; border-top:6px solid #1E2328; border-radius:4px; padding:12px 16px; }
[data-testid="stForm"] { background:#fff; border-radius:6px; }
[data-testid="stSidebar"] { background:#DAD8D2; }
</style>
"""

def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)

def hero():
    st.markdown(
        '<div class="quarry"><h1>QUARRY</h1>'
        '<p>Dig up businesses anywhere: websites, phones, emails and social profiles.</p></div>',
        unsafe_allow_html=True)

def _search_google(text, key):
    """One Text Search query, up to 3 pages (Google's cap is 60 results)."""
    places, token = [], None
    headers = {
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,"
                            "places.websiteUri,places.nationalPhoneNumber,nextPageToken",
    }
    for _ in range(3):
        body = {"textQuery": text, "regionCode": "US", "pageSize": 20}
        if token:
            body["pageToken"] = token
        r = requests.post("https://places.googleapis.com/v1/places:searchText",
                          json=body, headers=headers, timeout=12)
        if r.status_code != 200:
            raise RuntimeError(f"Google returned HTTP {r.status_code}: {r.text[:200]}")
        data = r.json()
        places += data.get("places", [])
        token = data.get("nextPageToken")
        if not token:
            break
    return places

def google_panel(query, parse_query, enrich):
    st.divider()
    st.subheader("Google Maps live lookup")
    st.caption("All industries. Shown on screen only, because Google's terms don't allow "
               "saving or exporting its listing data. Each search is billed to your API key.")
    try:
        saved = st.secrets.get("GOOGLE_MAPS_API_KEY", "")
    except Exception:
        saved = ""
    key = saved or st.text_input("Google Places API key", type="password")
    cities = st.slider("Cities to search", 1, 15, 3)
    if not st.button("Search Google Maps", use_container_width=True):
        return
    if not (query.strip() and key):
        st.warning("Enter a search above and a Google Places API key.")
        return

    niche, hubs, _, _ = parse_query(query)
    found = {}
    try:
        with st.spinner("Searching Google Maps and reading business websites..."):
            for hub in hubs[:cities]:
                for p in _search_google(f"{niche} in {hub}", key):
                    found[p["id"]] = p

            def row(p):
                name = p.get("displayName", {}).get("text", "")
                site = p.get("websiteUri", "")
                info = enrich({"Business Name": name, "Website": site}) if site else {}
                out = {"Business": name, "Address": p.get("formattedAddress", ""),
                       "Website": site or "Not listed",
                       "Phone": p.get("nationalPhoneNumber", "Not listed")}
                for col in ["Public Email", "LinkedIn", "Facebook", "Instagram", "Threads"]:
                    out[col] = info.get(col, "Not Found")
                return out

            with ThreadPoolExecutor(max_workers=20) as ex:
                rows = list(ex.map(row, found.values()))
    except Exception as exc:
        st.error(f"Google lookup failed. {exc}")
        return

    if not rows:
        st.info("Google Maps found nothing for that search. Try a broader term.")
        return
    st.markdown(f"**{len(rows):,} businesses** from Google Maps")
    st.table(rows)

apply_theme()

try:
    _ = "users" in st.secrets
    HAS_SECRETS = True
except Exception:
    HAS_SECRETS = False

# ==========================================
# MULTI-USER ACCESS CREDENTIALS & DEFAULT SHEET WEBHOOK
# ==========================================
DEFAULT_USERS = {
    "admin": "homeofdata2026",
    "osama": "Osama@2026",
    "team1": "Leads@2026"
}

DEFAULT_GSHEET_WEBHOOK = ""

USERS_DB = {
    k.strip().lower(): str(v)
    for k, v in (dict(st.secrets["users"]) if (HAS_SECRETS and "users" in st.secrets) else DEFAULT_USERS).items()
}

SECRET_WEBHOOK = st.secrets.get("GSHEET_WEBHOOK_URL", DEFAULT_GSHEET_WEBHOOK) if HAS_SECRETS else DEFAULT_GSHEET_WEBHOOK

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "current_user" not in st.session_state:
    st.session_state.current_user = ""
if "gsheet_webhook" not in st.session_state:
    st.session_state.gsheet_webhook = SECRET_WEBHOOK
if "last_sync_summary" not in st.session_state:
    st.session_state.last_sync_summary = None

def render_login_screen():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center_col, _ = st.columns([1.2, 1.4, 1.2])
    with center_col:
        hero()
        with st.form("login_form", clear_on_submit=False):
            username_input = st.text_input("Username", placeholder="Enter your username")
            password_input = st.text_input("Password", type="password", placeholder="Enter your password")
            submitted = st.form_submit_button("🔐 Sign In", type="primary", use_container_width=True)

            if submitted:
                user_clean = username_input.strip().lower()
                if user_clean in USERS_DB and USERS_DB[user_clean] == password_input:
                    st.session_state.authenticated = True
                    st.session_state.current_user = user_clean
                    st.rerun()
                else:
                    st.error("Invalid username or password. Please try again.")

if not st.session_state.authenticated:
    render_login_screen()
    st.stop()

# ==========================================
# GOOGLE SHEETS MASTER DATABASE AUTO-SYNC
# ==========================================
APPS_SCRIPT_CODE = r"""function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var payload = JSON.parse(e.postData.contents);
  var leads = payload.leads || [];
  var headers = ["Timestamp", "Added By", "Search Query", "Business Name", "Location", "Website", "Phone Number", "Alt Phone", "Public Email", "LinkedIn", "Facebook", "Instagram", "Threads"];
  if (sheet.getLastRow() === 0) { sheet.appendRow(headers); }
  var lastRow = sheet.getLastRow();
  var existingKeys = {};
  if (lastRow > 1) {
    var existingData = sheet.getRange(2, 4, lastRow - 1, 3).getValues();
    for (var i = 0; i < existingData.length; i++) {
      var k = (String(existingData[i][2]) || String(existingData[i][0])).toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      if (k && k !== "not listed") existingKeys[k] = true;
    }
  }
  var added = 0;
  var now = new Date().toISOString();
  for (var j = 0; j < leads.length; j++) {
    var r = leads[j];
    var key = (String(r["Website"]) || String(r["Business Name"])).toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
    if (key && !existingKeys[key]) {
      sheet.appendRow([now, payload.user || "", payload.query || "", r["Business Name"], r["Location"], r["Website"], r["Phone Number"], r["Alt Phone"], r["Public Email"], r["LinkedIn"], r["Facebook"], r["Instagram"], r["Threads"]]);
      existingKeys[key] = true;
      added++;
    }
  }
  return ContentService.createTextOutput(JSON.stringify({status: "ok", added: added, total_sent: leads.length})).setMimeType(ContentService.MimeType.JSON);
}"""

def sync_leads_to_google_sheets(df_to_sync: pd.DataFrame, query_text: str, user_name: str):
    webhook_url = st.session_state.gsheet_webhook.strip()
    if not webhook_url or df_to_sync.empty:
        return None
    try:
        records = df_to_sync.to_dict(orient="records")
        payload = {
            "user": user_name,
            "query": query_text,
            "leads": records
        }
        resp = requests.post(webhook_url, json=payload, timeout=15)
        if resp.status_code == 200:
            try:
                res_json = resp.json()
                return {
                    "ok": True,
                    "added": res_json.get("added", len(records)),
                    "total_sent": res_json.get("total_sent", len(records))
                }
            except Exception:
                return {"ok": True, "added": len(records), "total_sent": len(records)}
        return {"ok": False, "error": f"HTTP {resp.status_code}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

# ==========================================
# USA STATES & EXPANDED COMMERCIAL HUBS
# ==========================================
US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO",
    "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH",
    "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY"
}

USA_HUBS = {
    "texas": [
        "Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX",
        "El Paso, TX", "Plano, TX", "Arlington, TX", "Corpus Christi, TX", "Lubbock, TX",
        "Laredo, TX", "Irving, TX", "Garland, TX", "Frisco, TX", "McKinney, TX",
        "Amarillo, TX", "Grand Prairie, TX", "Brownsville, TX", "Killeen, TX", "Pasadena, TX",
        "Mesquite, TX", "McAllen, TX", "Denton, TX", "Waco, TX", "Midland, TX",
        "Carrollton, TX", "Round Rock, TX", "Abilene, TX", "Pearland, TX", "Richardson, TX"
    ],
    "california": [
        "Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA",
        "Sacramento, CA", "Long Beach, CA", "Oakland, CA", "Irvine, CA", "Riverside, CA",
        "Bakersfield, CA", "Anaheim, CA", "Santa Ana, CA", "Stockton, CA", "Chula Vista, CA",
        "Fremont, CA", "San Bernardino, CA", "Modesto, CA", "Fontana, CA", "Glendale, CA",
        "Huntington Beach, CA", "Santa Clarita, CA", "Garden Grove, CA", "Oceanside, CA", "Ontario, CA"
    ],
    "florida": [
        "Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "St. Petersburg, FL",
        "Fort Lauderdale, FL", "West Palm Beach, FL", "Tallahassee, FL", "Boca Raton, FL", "Sarasota, FL",
        "Hialeah, FL", "Port St. Lucie, FL", "Cape Coral, FL", "Clearwater, FL", "Lakeland, FL",
        "Pembroke Pines, FL", "Hollywood, FL", "Gainesville, FL", "Miramar, FL", "Coral Springs, FL"
    ],
    "new york": [
        "New York City, NY", "Brooklyn, NY", "Queens, NY", "Bronx, NY", "Staten Island, NY",
        "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY", "Yonkers, NY",
        "White Plains, NY", "New Rochelle, NY", "Mount Vernon, NY", "Schenectady, NY", "Utica, NY"
    ],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Joliet, IL", "Rockford, IL", "Springfield, IL", "Elgin, IL", "Peoria, IL"],
    "pennsylvania": ["Philadelphia, PA", "Pittsburgh, PA", "Allentown, PA", "Erie, PA", "Reading, PA", "Scranton, PA", "Bethlehem, PA"],
    "ohio": ["Columbus, OH", "Cleveland, OH", "Cincinnati, OH", "Toledo, OH", "Akron, OH", "Dayton, OH"],
    "georgia": ["Atlanta, GA", "Augusta, GA", "Columbus, GA", "Savannah, GA", "Macon, GA", "Athens, GA", "Sandy Springs, GA"],
    "north carolina": ["Charlotte, NC", "Raleigh, NC", "Greensboro, NC", "Durham, NC", "Winston-Salem, NC", "Fayetteville, NC", "Cary, NC"],
    "michigan": ["Detroit, MI", "Grand Rapids, MI", "Warren, MI", "Sterling Heights, MI", "Ann Arbor, MI", "Lansing, MI"],
    "new jersey": ["Newark, NJ", "Jersey City, NJ", "Paterson, NJ", "Elizabeth, NJ", "Edison, NJ", "Woodbridge, NJ", "Lakewood, NJ"],
    "virginia": ["Virginia Beach, VA", "Norfolk, VA", "Chesapeake, VA", "Richmond, VA", "Arlington, VA", "Newport News, VA", "Alexandria, VA"],
    "washington": ["Seattle, WA", "Spokane, WA", "Tacoma, WA", "Vancouver, WA", "Bellevue, WA", "Kent, WA", "Everett, WA"],
    "arizona": ["Phoenix, AZ", "Tucson, AZ", "Mesa, AZ", "Chandler, AZ", "Scottsdale, AZ", "Gilbert, AZ", "Tempe, AZ"],
    "massachusetts": ["Boston, MA", "Worcester, MA", "Springfield, MA", "Cambridge, MA", "Lowell, MA", "Brockton, MA"],
    "tennessee": ["Nashville, TN", "Memphis, TN", "Knoxville, TN", "Chattanooga, TN", "Clarksville, TN", "Murfreesboro, TN"],
    "indiana": ["Indianapolis, IN", "Fort Wayne, IN", "Evansville, IN", "South Bend, IN", "Carmel, IN"],
    "missouri": ["Kansas City, MO", "St. Louis, MO", "Springfield, MO", "Columbia, MO", "Independence, MO"],
    "maryland": ["Baltimore, MD", "Frederick, MD", "Rockville, MD", "Gaithersburg, MD", "Bowie, MD"],
    "wisconsin": ["Milwaukee, WI", "Madison, WI", "Green Bay, WI", "Kenosha, WI", "Racine, WI"],
    "colorado": ["Denver, CO", "Colorado Springs, CO", "Aurora, CO", "Fort Collins, CO", "Lakewood, CO"],
    "minnesota": ["Minneapolis, MN", "St. Paul, MN", "Rochester, MN", "Bloomington, MN", "Duluth, MN"],
    "usa": [
        "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
        "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
        "Jacksonville, FL", "Columbus, OH", "Charlotte, NC", "Seattle, WA", "Denver, CO",
        "Boston, MA", "Atlanta, GA", "Miami, FL", "Minneapolis, MN", "Detroit, MI",
        "Nashville, TN", "Portland, OR", "Las Vegas, NV", "Orlando, FL", "Tampa, FL"
    ]
}

NON_BUSINESS_DOMAINS = {
    "zoominfo.com", "apollo.io", "lusha.com", "linkedin.com", "facebook.com",
    "instagram.com", "twitter.com", "x.com", "threads.net", "youtube.com",
    "tiktok.com", "pinterest.com", "glassdoor.com", "indeed.com", "wikipedia.org",
    "reddit.com", "quora.com", "medium.com", "google.com", "bing.com", "yahoo.com",
    "duckduckgo.com", "microsoft.com", "apple.com", "amazon.com", "github.com",
    "yelp.com", "yellowpages.com", "clutch.co", "bbb.org", "mapquest.com",
    "foursquare.com", "tripadvisor.com", "crunchbase.com", "dnb.com",
    "opencorporates.com", "goodfirms.co", "upcity.com", "expertise.com",
    "thumbtack.com", "angi.com", "homeadvisor.com", "healthgrades.com",
    "zocdoc.com", "care.com", "caring.com", "aplaceformom.com",
    "senioradvisor.com", "yellowbook.com", "superpages.com", "manta.com",
    "whitepages.com", "alignable.com", "chamberofcommerce.com", "bizapedia.com",
    "bloomberg.com", "forbes.com"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==========================================
# QUERY PARSER (USA FOCUSED)
# ==========================================
def parse_usa_query(raw_query: str):
    q_lower = raw_query.lower().strip()
    matched_state_code = None
    matched_region = None

    for state_name, code in US_STATES.items():
        if re.search(rf"\b{re.escape(state_name)}\b", q_lower):
            matched_state_code = code
            matched_region = state_name
            break

    if not matched_region and re.search(r"\b(usa|united states|us)\b", q_lower):
        matched_region = "usa"

    if matched_region:
        niche = re.sub(rf"\b(in|near|around|across)?\s*{re.escape(matched_region)}\b", "", raw_query, flags=re.IGNORECASE).strip()
        niche = re.sub(r"\s+", " ", niche).strip(" ,-")
        hubs = USA_HUBS.get(matched_region, [matched_region.title()])
        return niche if niche else raw_query, hubs, matched_region.title(), matched_state_code
    else:
        parts = re.split(r"\b(?:in|near|around)\b", raw_query, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[1].strip():
            city = parts[1].strip()
            city_q = f"{city}, USA" if ("usa" not in city.lower() and "," not in city) else city
            return parts[0].strip(), [city_q], city, None
        return raw_query, USA_HUBS["usa"][:15], "USA", None

# ==========================================
# MULTI-SOURCE DISCOVERY LAYER
# ==========================================
def source_osm_businesses(niche: str, hubs: list):
    leads = {}
    stop_words = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc", "usa"}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stop_words]
    mirrors = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

    def fetch_hub(idx_hub):
        idx, hub = idx_hub
        local = {}
        try:
            city_only = hub.split(",")[0].strip()
            geo = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city_only, "count": 1, "language": "en", "format": "json"},
                timeout=3.5
            ).json()
            if not geo.get("results"):
                return local
            lat, lon = geo["results"][0]["latitude"], geo["results"][0]["longitude"]

            oq = f"""
            [out:json][timeout:12];
            (
              node(around:30000,{lat},{lon})["name"]["website"];
              way(around:30000,{lat},{lon})["name"]["website"];
              node(around:30000,{lat},{lon})["name"]["contact:website"];
              way(around:30000,{lat},{lon})["name"]["contact:website"];
              node(around:30000,{lat},{lon})["name"]["contact:facebook"];
              node(around:30000,{lat},{lon})["name"]["contact:instagram"];
            );
            out center 600;
            """
            res = requests.post(mirrors[idx % 2], data={"data": oq}, timeout=13).json()
            for el in res.get("elements", []):
                tags = el.get("tags", {})
                name = tags.get("name", "").strip()
                if not name:
                    continue
                blob = " ".join([str(v).lower() for v in tags.values()])
                if keywords and not any(k in blob for k in keywords):
                    continue

                website = tags.get("website") or tags.get("contact:website") or tags.get("url") or ""
                clean_site = ""
                if website:
                    if not website.startswith("http"):
                        website = "https://" + website
                    pw = urlparse(website)
                    dom = pw.netloc.lower().replace("www.", "")
                    if any(b in dom for b in NON_BUSINESS_DOMAINS):
                        continue
                    clean_site = f"{pw.scheme}://{pw.netloc}"
                    key = dom or f"osm_{el.get('id')}"
                else:
                    key = f"osm_{re.sub(r'[^a-z0-9]', '', name.lower())}_{city_only.lower()}"

                addr = ", ".join([p for p in [tags.get("addr:street", ""), tags.get("addr:city", city_only), tags.get("addr:state", "")] if p])
                local[key] = {
                    "Business Name": name,
                    "Location": addr or hub,
                    "Website": clean_site,
                    "Seed Phone": tags.get("phone") or tags.get("contact:phone") or "",
                    "Seed Email": tags.get("email") or tags.get("contact:email") or "",
                    "Seed Facebook": tags.get("contact:facebook") or tags.get("facebook") or "",
                    "Seed Instagram": tags.get("contact:instagram") or tags.get("instagram") or "",
                    "Seed LinkedIn": tags.get("contact:linkedin") or tags.get("linkedin") or ""
                }
        except Exception:
            pass
        return local

    with ThreadPoolExecutor(max_workers=10) as ex:
        for fut in as_completed([ex.submit(fetch_hub, (i, h)) for i, h in enumerate(hubs[:25])]):
            leads.update(fut.result())
    return leads

def source_common_crawl_usa(niche: str, hubs: list):
    cc_leads = {}
    stop_words = {"in", "the", "and", "for", "of", "services", "service", "agency", "agencies", "company", "companies", "solutions", "group", "inc", "llc", "usa"}
    keywords = [w.lower() for w in re.findall(r"\w+", niche) if len(w) > 2 and w.lower() not in stop_words]
    if not keywords:
        return cc_leads

    joined_kw = "".join(keywords[:2])
    hyphen_kw = "-".join(keywords[:2])
    first_kw = keywords[0]

    patterns = [
        f"*{joined_kw}*.com",
        f"*{joined_kw}*.org",
        f"*{joined_kw}*.net",
        f"*{hyphen_kw}*.com"
    ]
    if first_kw != joined_kw:
        patterns.extend([f"*{first_kw}*.com", f"*{first_kw}*.org"])

    if hubs:
        first_hub = hubs[0].lower()
        state_match = re.search(r",\s*([a-z]{2})$", first_hub)
        if state_match:
            st_abbr = state_match.group(1)
            patterns.append(f"*{joined_kw}*{st_abbr}*.com")
            patterns.append(f"*{st_abbr}*{joined_kw}*.com")

    unique_patterns = list(dict.fromkeys(patterns))

    def query_cc(pat):
        found = {}
        try:
            resp = requests.get(
                "https://index.commoncrawl.org/CC-MAIN-2026-47-index",
                params={"url": pat, "output": "json", "limit": 500, "filter": "status:200"},
                timeout=7
            )
            if resp.status_code == 200:
                for line in resp.text.strip().splitlines():
                    rec = json.loads(line)
                    pw = urlparse(rec.get("url", ""))
                    dom = pw.netloc.lower().replace("www.", "")
                    if not dom or "." not in dom or any(b in dom for b in NON_BUSINESS_DOMAINS):
                        continue
                    if dom not in found:
                        found[dom] = {
                            "Business Name": dom.split(".")[0].replace("-", " ").title(),
                            "Location": hubs[0] if hubs else "USA",
                            "Website": f"https://{dom}",
                            "Seed Phone": "",
                            "Seed Email": "",
                            "Seed Facebook": "",
                            "Seed Instagram": "",
                            "Seed LinkedIn": ""
                        }
        except Exception:
            pass
        return found

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(query_cc, p) for p in unique_patterns]):
            cc_leads.update(fut.result())
    return cc_leads

def source_us_registry(niche: str, hubs: list, state_code: str):
    leads = {}
    n_low = niche.lower()
    is_health = any(w in n_low for w in ["home care", "homecare", "home health", "nursing", "clinic", "dental", "medical", "health", "therapy", "hospice", "senior", "rehab"])
    if not is_health:
        return leads

    if "home" in n_low and "care" in n_low:
        terms = ["Home Health", "Home Care", "In Home Care", "Personal Care"]
    else:
        base_t = re.sub(r"\b(agencies|agency|centers|center|clinics|clinic|services)\b", "", niche, flags=re.IGNORECASE).strip()
        terms = [base_t or niche]

    query_pairs = []
    if state_code:
        for t in terms:
            query_pairs.append((t, state_code))
        for h in hubs[:10]:
            city_only = h.split(",")[0].strip()
            query_pairs.append((terms[0], f"{city_only} {state_code}"))
    else:
        for h in hubs[:10]:
            city_only = h.split(",")[0].strip()
            query_pairs.append((terms[0], city_only))

    def fetch_npi_batch(term_and_loc):
        term, loc = term_and_loc
        local = {}
        try:
            resp = requests.get(
                "https://clinicaltables.nlm.nih.gov/api/npi_org/v3/search",
                params={
                    "terms": f"{term} {loc}".strip(),
                    "maxList": 500,
                    "ef": "NPI,name.full,addr_practice.full,addr_practice.phone,addr_practice.state,addr_practice.city"
                },
                timeout=7
            )
            if resp.status_code == 200:
                data = resp.json()
                extra = data[2] if len(data) > 2 and isinstance(data[2], dict) else {}
                names = extra.get("name.full", [])
                addrs = extra.get("addr_practice.full", [])
                phones = extra.get("addr_practice.phone", [])
                states = extra.get("addr_practice.state", [])
                cities = extra.get("addr_practice.city", [])
                npis = extra.get("NPI", [])

                for i in range(len(names)):
                    st_val = states[i] if i < len(states) else ""
                    if state_code and st_val and st_val.upper() != state_code:
                        continue
                    b_name = names[i].strip().title()
                    b_city = cities[i].strip().title() if i < len(cities) and cities[i] else loc
                    npi_id = npis[i] if i < len(npis) else f"{b_name}_{b_city}"
                    local[npi_id] = {
                        "Business Name": b_name,
                        "Location": addrs[i].strip() if i < len(addrs) and addrs[i] else f"{b_city}, {st_val}",
                        "Website": "",
                        "Seed Phone": phones[i].strip() if i < len(phones) and phones[i] else "",
                        "Seed Email": "",
                        "Seed Facebook": "",
                        "Seed Instagram": "",
                        "Seed LinkedIn": ""
                    }
        except Exception:
            pass
        return local

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(fetch_npi_batch, qp) for qp in query_pairs]):
            leads.update(fut.result())
    return leads

# ==========================================
# WORLDWIDE SEARCH: ANY BUSINESS TYPE (OpenStreetMap)
# ==========================================
CATEGORIES = {
    "real estate": [("office","estate_agent")], "realtor": [("office","estate_agent")],
    "restaurant": [("amenity","restaurant")], "cafe": [("amenity","cafe")], "bakery": [("shop","bakery")],
    "dental": [("amenity","dentist")], "dentist": [("amenity","dentist")], "clinic": [("amenity","clinic")],
    "pharmacy": [("amenity","pharmacy")], "hospital": [("amenity","hospital")],
    "lawyer": [("office","lawyer")], "law": [("office","lawyer")], "account": [("office","accountant")],
    "insurance": [("office","insurance")], "software": [("office","it")], "it": [("office","it")],
    "roofing": [("craft","roofer")], "plumb": [("craft","plumber")], "electric": [("craft","electrician")],
    "construction": [("office","construction_company"),("craft","builder")],
    "salon": [("shop","hairdresser"),("shop","beauty")], "gym": [("leisure","fitness_centre")],
    "hotel": [("tourism","hotel")], "school": [("amenity","school")], "car dealer": [("shop","car")],
    "car repair": [("shop","car_repair")], "bank": [("amenity","bank")], "travel": [("shop","travel_agency")],
}

def find_place(query: str):
    parts = re.split(r"\b(?:in|near|around)\b", query, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2 or not parts[1].strip():
        return None
    try:
        hit = requests.get("https://nominatim.openstreetmap.org/search",
            params={"q": parts[1].strip(), "format": "json", "limit": 1, "addressdetails": 1},
            headers={"User-Agent": "Quarry/1.0"}, timeout=10).json()[0]
    except Exception:
        return None
    niche = re.sub(r"\b(busin\w*|compan\w*|agenc\w*|services?|firms?)\b", "", parts[0], flags=re.IGNORECASE)
    hit["niche"] = " ".join(niche.lower().split())
    return hit

def source_worldwide(place: dict):
    niche = place["niche"]
    tags = [t for k, v in CATEGORIES.items() if re.search(rf"\b{k}" + (r"\b" if len(k) < 4 else ""), niche) for t in v]
    filters = [f'["{k}"="{v}"]' for k, v in dict.fromkeys(tags)]
    if not filters:
        word = re.sub(r"[^\w ]", "", niche).strip()
        word = re.sub(r"(ies|s)$", "", word)
        if word:
            tag = word.replace(" ", "_")
            filters = [f'["{k}"="{tag}"]' for k in ("shop", "office", "amenity", "craft")]
            filters.append(f'["name"~"{word}",i]')
        else:
            filters = ['["office"]', '["shop"]']
    base = {"relation": 3600000000, "way": 2400000000}.get(place.get("osm_type"))
    if base:
        head, scope = f"area({base + int(place['osm_id'])})->.a;", "(area.a)"
    else:
        head, scope = "", f"(around:20000,{place['lat']},{place['lon']})"
    q = f"[out:json][timeout:60];{head}(" + "".join(f"nwr{f}{scope};" for f in filters) + ");out tags 3000;"
    for url in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            elements = requests.post(url, data={"data": q}, headers={"User-Agent": "Quarry/1.0"}, timeout=70).json()["elements"]
            break
        except Exception:
            elements = None
    if elements is None:
        st.warning("The free map server is busy. Wait a minute and search again, or try a smaller area.")
        return {}
    intl = place.get("address", {}).get("country_code") != "us"
    leads = {}
    for el in elements:
        t = el.get("tags", {})
        name = t.get("name", "").strip()
        if not name:
            continue
        site = t.get("website") or t.get("contact:website") or ""
        if site and not site.startswith("http"):
            site = "https://" + site
        address = ", ".join(x for x in (t.get("addr:street"), t.get("addr:city"), t.get("addr:state")) if x)
        key = urlparse(site).netloc.replace("www.", "") or f"world_{el['type']}{el['id']}"
        leads[key] = {
            "Business Name": name, "Location": address or place.get("display_name", ""), "Website": site,
            "Seed Phone": t.get("phone") or t.get("contact:phone") or "",
            "Seed Email": t.get("email") or t.get("contact:email") or "",
            "Seed Facebook": t.get("contact:facebook") or "", "Seed Instagram": t.get("contact:instagram") or "",
            "Seed LinkedIn": t.get("contact:linkedin") or "", "Intl": intl,
        }
    return leads

# ==========================================
# OVERTURE MAPS: OPEN DATA, ANY BUSINESS TYPE, NO API KEY
# Data (c) Overture Maps Foundation, overturemaps.org
# ==========================================
OVERTURE_PATH = "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*"

@st.cache_data(ttl=3600, show_spinner=False)
def overture_rows(word: str, south: float, north: float, west: float, east: float, region: str):
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    con.execute("SET memory_limit='600MB'; SET threads=4;")
    sql = f"""SELECT id, names.primary, addresses[1].freeform, addresses[1].locality,
        addresses[1].region, websites[1], phones[1], emails[1], socials
        FROM read_parquet('{OVERTURE_PATH}')
        WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
          AND (taxonomy.primary ILIKE ? OR basic_category ILIKE ? OR names.primary ILIKE ?)"""
    like = "%" + word.replace(" ", "_") + "%"
    args = [west, east, south, north, like, like, "%" + word + "%"]
    if region:
        sql += " AND addresses[1].region = ?"
        args.append(region)
    return con.execute(sql + " LIMIT 3000", args).fetchall()

def source_overture(place: dict):
    synonyms = {"dental": "dent", "dentists": "dent", "lawyers": "law", "roofing": "roof", "roofers": "roof",
                "plumbers": "plumb", "plumbing": "plumb", "realtors": "real estate", "salons": "salon"}
    word = place["niche"]
    word = synonyms.get(word, re.sub(r"s$", "", re.sub(r"ies$", "y", word)))
    if not word or "boundingbox" not in place:
        return {}
    south, north, west, east = (float(v) for v in place["boundingbox"])
    address = place.get("address", {})
    region = ""
    if address.get("country_code") == "us" and place.get("addresstype") == "state":
        region = address.get("ISO3166-2-lvl4", "").split("-")[-1]
    try:
        rows = overture_rows(word, south, north, west, east, region)
    except Exception as exc:
        st.warning(f"Overture Maps search failed: {str(exc)[:200]}")
        return {}
    leads = {}
    for pid, name, street, city, reg, site, phone, email, socials in rows:
        if not name:
            continue
        found = {k: next((u for u in (socials or []) if k in u.lower()), "") for k in ("facebook", "instagram", "linkedin")}
        site = site or ""
        if site and not site.startswith("http"):
            site = "https://" + site
        leads[pid] = {
            "Business Name": name, "Location": ", ".join(x for x in (street, city, reg) if x), "Website": site,
            "Seed Phone": phone or "", "Seed Email": email or "", "Seed Facebook": found["facebook"],
            "Seed Instagram": found["instagram"], "Seed LinkedIn": found["linkedin"],
            "Intl": address.get("country_code") != "us", "NoGuess": True,
        }
    return leads

# ==========================================
# DOMAIN RESOLVER + WEBSITE & FACEBOOK DEEP SCRAPER
# ==========================================
def resolve_domain_smart(biz_name: str):
    clean = re.sub(r"\b(inc|llc|corp|corporation|ltd|limited|co|company|group|services|the|and|of|pllc|pc|lp)\b", "", biz_name.lower())
    words = re.findall(r"[a-z0-9]+", clean)
    if not words:
        return ""

    slug_full = "".join(words)
    slug_hyphen = "-".join(words)
    slug_two = "".join(words[:2]) if len(words) >= 2 else slug_full

    candidates = [
        f"https://www.{slug_full}.com",
        f"https://{slug_full}.com",
        f"https://www.{slug_hyphen}.com"
    ]
    if slug_two != slug_full and len(slug_two) >= 6:
        candidates.append(f"https://www.{slug_two}.com")
    candidates.append(f"https://www.{slug_full}.org")

    seen = set()
    unique_candidates = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            unique_candidates.append(c)

    for url in unique_candidates[:4]:
        try:
            r = requests.head(url, headers=HEADERS, timeout=1.2, allow_redirects=True)
            if r.status_code < 400:
                return r.url
        except Exception:
            continue
    return ""

def extract_phones(text: str, html: str, seed_phone: str = ""):
    raw_matches = []
    if seed_phone:
        raw_matches.append(seed_phone)

    tel_matches = re.findall(r'href=["\']tel:([^"\']+)["\']', html, re.IGNORECASE)
    raw_matches.extend(tel_matches)

    text_matches = re.findall(
        r"(?:\+?1[\s\-.]?)?\(?[2-9]\d{2}\)?[\s\-.]?[2-9]\d{2}[\s\-.]?\d{4}",
        text
    )
    raw_matches.extend(text_matches)

    valid_phones = []
    seen_digits = set()

    for m in raw_matches:
        cleaned = re.sub(r"\s+", " ", m).strip()
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if len(digits) != 10:
            continue
        if len(set(digits)) <= 2:
            continue
        if any(bad in digits for bad in ["1234567", "0000000", "9999999", "1111111", "55501", "8888888"]):
            continue

        if digits not in seen_digits:
            seen_digits.add(digits)
            formatted = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
            valid_phones.append(formatted)

    primary = valid_phones[0] if valid_phones else "Not Found"
    alt = ", ".join(valid_phones[1:3]) if len(valid_phones) > 1 else "None"
    return primary, alt

def extract_emails(text: str, html: str, seed_email: str = ""):
    found = set()
    if seed_email and "@" in seed_email:
        found.add(seed_email.lower().strip())

    normalized = re.sub(r"\s*(?:\[at\]|\(at\)|\s+at\s+)\s*", "@", text, flags=re.IGNORECASE)
    normalized = re.sub(r"\s*(?:\[dot\]|\(dot\))\s*", ".", normalized, flags=re.IGNORECASE)

    mailto_matches = re.findall(r"mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})", html, re.IGNORECASE)
    text_matches = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", normalized)
    html_matches = re.findall(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", html)

    for em in mailto_matches + text_matches + html_matches:
        em_l = em.lower().strip().rstrip(".")
        if any(em_l.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js", ".woff", ".ttf"]):
            continue
        if any(bad in em_l for bad in ["example.com", "domain.com", "sentry.io", "wixpress.com", "email.com", "@2x", "@3x", "yourdomain", "test.com", "company.com", "facebook.com"]):
            continue
        if len(em_l.split("@")[0]) > 35 or len(em_l) > 65:
            continue
        found.add(em_l)

    return ", ".join(sorted(found)[:3]) if found else "Not Found"

def extract_socials(html: str, soup: BeautifulSoup, seed_socials: dict):
    socials = {
        "LinkedIn": seed_socials.get("LinkedIn", ""),
        "Facebook": seed_socials.get("Facebook", ""),
        "Instagram": seed_socials.get("Instagram", ""),
        "Threads": ""
    }

    junk_paths = ["/sharer", "/share", "/intent/", "/plugins/", "/tr?", "dialog/share", "addtoany", "sharethis", "/groups/", "/events/"]
    candidate_urls = [a["href"].strip() for a in soup.find_all("a", href=True)]
    raw_hits = re.findall(
        r'https?://(?:www\.)?(?:linkedin\.com|instagram\.com|facebook\.com|fb\.com|threads\.net)/[^"\'\s<>]+',
        html,
        re.IGNORECASE
    )
    candidate_urls.extend(raw_hits)

    for raw_u in candidate_urls:
        low_u = raw_u.lower()
        if any(j in low_u for j in junk_paths):
            continue
        clean_u = raw_u.split("?")[0].rstrip("/")

        if ("linkedin.com/company/" in low_u or "linkedin.com/in/" in low_u) and not socials["LinkedIn"]:
            socials["LinkedIn"] = clean_u
        elif ("facebook.com/" in low_u or "fb.com/" in low_u) and not socials["Facebook"]:
            if not low_u.endswith("facebook.com") and not low_u.endswith("fb.com"):
                socials["Facebook"] = clean_u
        elif "instagram.com/" in low_u and not socials["Instagram"]:
            if not low_u.endswith("instagram.com"):
                socials["Instagram"] = clean_u
        elif "threads.net/" in low_u and not socials["Threads"]:
            if not low_u.endswith("threads.net"):
                socials["Threads"] = clean_u

    return socials

def scrape_facebook_about_for_email(fb_url: str):
    if not fb_url:
        return "", ""
    try:
        parsed = urlparse(fb_url)
        path = parsed.path.rstrip("/")
        if not path:
            return "", ""
        mbasic_url = f"https://mbasic.facebook.com{path}/about"
        resp = requests.get(
            mbasic_url,
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"},
            timeout=2.0
        )
        if resp.status_code == 200:
            em = extract_emails(resp.text, resp.text)
            ph, _ = extract_phones(resp.text, resp.text)
            return (em if em != "Not Found" else ""), (ph if ph != "Not Found" else "")
    except Exception:
        pass
    return "", ""

def deep_enrich_business(lead: dict):
    base_url = lead.get("Website", "")
    if not base_url and not lead.get("Intl") and not lead.get("NoGuess"):
        base_url = resolve_domain_smart(lead["Business Name"])

    all_text = ""
    all_html = ""
    socials = {
        "LinkedIn": lead.get("Seed LinkedIn", ""),
        "Facebook": lead.get("Seed Facebook", ""),
        "Instagram": lead.get("Seed Instagram", ""),
        "Threads": ""
    }

    if base_url:
        visited = set()
        try:
            resp = requests.get(base_url, headers=HEADERS, timeout=2.5)
            if resp.status_code == 200:
                visited.add(base_url.rstrip("/"))
                all_html += resp.text
                soup = BeautifulSoup(resp.text, "html.parser")
                all_text += " " + soup.get_text(" ", strip=True)
                socials = extract_socials(resp.text, soup, socials)

                if lead["Business Name"].lower() in base_url.lower() and soup.title and soup.title.string:
                    real_t = re.split(r"\s[\|\-\–\—\:]\s", soup.title.string.strip())[0].strip()
                    if 2 <= len(real_t) <= 65:
                        lead["Business Name"] = real_t

                subpages = []
                for a in soup.find_all("a", href=True):
                    full_u = urljoin(base_url, a["href"].strip())
                    if urlparse(full_u).netloc == urlparse(base_url).netloc:
                        if any(k in full_u.lower() for k in ["/contact", "/about", "/team", "/connect"]):
                            clean_s = full_u.split("#")[0].rstrip("/")
                            if clean_s not in visited and clean_s not in subpages:
                                subpages.append(clean_s)

                for guess in ["/contact", "/contact-us", "/about", "/about-us"]:
                    g_url = urljoin(base_url, guess).rstrip("/")
                    if g_url not in visited and g_url not in subpages:
                        subpages.append(g_url)

                e_now = extract_emails(all_text, all_html, lead.get("Seed Email", ""))
                has_soc = any(socials.values())
                if e_now == "Not Found" or not has_soc:
                    for sub_u in subpages[:2]:
                        try:
                            sr = requests.get(sub_u, headers=HEADERS, timeout=1.8)
                            if sr.status_code == 200:
                                all_html += " " + sr.text
                                s_soup = BeautifulSoup(sr.text, "html.parser")
                                all_text += " " + s_soup.get_text(" ", strip=True)
                                sub_soc = extract_socials(sr.text, s_soup, socials)
                                for k, v in sub_soc.items():
                                    if v and not socials[k]:
                                        socials[k] = v
                                if extract_emails(all_text, all_html) != "Not Found" and any(socials.values()):
                                    break
                        except Exception:
                            continue
        except Exception:
            pass

    primary_phone, alt_phone = extract_phones(all_text, all_html, lead.get("Seed Phone", ""))
    emails = extract_emails(all_text, all_html, lead.get("Seed Email", ""))
    if lead.get("Intl"):
        tel = re.search(r'href=["\']tel:([+\d][\d\s().-]{6,})', all_html)
        primary_phone = lead.get("Seed Phone") or (tel.group(1).strip() if tel else "Not Found")
        primary_phone = re.sub(r"^\+(\d+)", r"(+\1)", primary_phone)  # keeps Google Sheets happy
        alt_phone = "None"

    if emails == "Not Found" and socials["Facebook"]:
        fb_email, fb_phone = scrape_facebook_about_for_email(socials["Facebook"])
        if fb_email:
            emails = f"{fb_email} (via Facebook)"
        if primary_phone == "Not Found" and fb_phone:
            primary_phone = fb_phone

    has_any_social = any([socials["LinkedIn"], socials["Facebook"], socials["Instagram"], socials["Threads"]])

    return {
        "Business Name": lead["Business Name"],
        "Location": lead.get("Location", ""),
        "Website": base_url or "Not Listed",
        "Phone Number": primary_phone,
        "Alt Phone": alt_phone,
        "Public Email": emails,
        "LinkedIn": socials["LinkedIn"] or "Not Found",
        "Facebook": socials["Facebook"] or "Not Found",
        "Instagram": socials["Instagram"] or "Not Found",
        "Threads": socials["Threads"] or "Not Found",
        "Has Social": has_any_social
    }

# ==========================================
# SIDEBAR: GOOGLE SHEETS MASTER DATABASE & LOGOUT
# ==========================================
with st.sidebar:
    st.markdown(f"**👤 Signed in as:** `{st.session_state.current_user}`")
    if st.button("🚪 Logout", key="sidebar_logout_btn", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.current_user = ""
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()

    st.divider()
    st.subheader("🗄️ Google Sheets Master DB")
    st.session_state.gsheet_webhook = st.text_input(
        "Apps Script Web App URL",
        value=st.session_state.gsheet_webhook,
        type="password",
        placeholder="https://script.google.com/macros/s/.../exec",
        help="Every completed search automatically pushes unique leads to your Master Google Sheet."
    )

    with st.expander("📋 60-Second Sheet Setup Guide"):
        st.markdown(
            "1. Open a new **Google Sheet** → click **Extensions → Apps Script**.\n"
            "2. Delete existing code, paste the script below, and click **Save**:"
        )
        st.code(APPS_SCRIPT_CODE, language="javascript")
        st.markdown(
            "3. Click **Deploy → New deployment → Web app**.\n"
            "4. Set **Execute as:** `Me` and **Who has access:** `Anyone`.\n"
            "5. Click **Deploy**, authorize permissions, copy the **Web App URL**, and paste it above (or save as `GSHEET_WEBHOOK_URL` in Streamlit Secrets)."
        )

# ==========================================
# HEADER BAR WITH TOP-RIGHT LOGOUT BUTTON
# ==========================================
title_col, logout_col = st.columns([6, 1])
with title_col:
    hero()
with logout_col:
    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
    if st.button("🚪 Logout", key="top_logout_btn", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.current_user = ""
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()

# ==========================================
# MAIN UI: HIGH-VOLUME USA BUSINESS SEARCH ENGINE
# ==========================================
with st.container():
    col1, col2 = st.columns([4.2, 1.3])
    with col1:
        query = st.text_input(
            "Search businesses",
            placeholder='Type a business and a place: "real estate in Texas", "bakeries in London", "software companies in Lahore"',
            label_visibility="collapsed"
        )
    with col2:
        max_leads = st.selectbox(
            "Target Volume",
            [250, 500, 1000, 2000, 3000],
            index=2,
            format_func=lambda x: f"Up to {x:,} Businesses",
            label_visibility="collapsed"
        )

c_opt1, c_opt2 = st.columns([2, 2])
with c_opt1:
    require_social = st.checkbox("✅ Must have at least 1 Social Profile (LinkedIn, Facebook, Instagram, or Threads)", value=True)
with c_opt2:
    require_contact = st.checkbox("📞 Prioritize businesses with Phone or Email", value=False)

search_clicked = st.button("🚀 Search", type="primary", use_container_width=True)

if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()

if search_clicked and query.strip():
    start_time = time.time()
    st.session_state.last_sync_summary = None
    niche, hubs, region_label, state_code = parse_usa_query(query)
    st.session_state.leads_df = pd.DataFrame()  # never show the previous search's results
    place = find_place(query)
    abroad = bool(place) and place.get("address", {}).get("country_code") != "us"

    status_line = st.empty()
    progress_bar = st.progress(0)
    live_preview = st.empty()

    status_line.markdown(f"⚡ **Step 1/2:** Harvesting maximum business records across **{len(hubs)} hubs** & multi-index sources for **{niche}** in **{region_label}**...")

    world_res = (source_overture(place) or source_worldwide(place)) if place else {}
    osm_res, cc_res, reg_res = {}, {}, {}
    if not abroad:
        with ThreadPoolExecutor(max_workers=3) as pool:
            f_osm = pool.submit(source_osm_businesses, niche, hubs)
            f_cc = pool.submit(source_common_crawl_usa, niche, hubs)
            f_reg = pool.submit(source_us_registry, niche, hubs, state_code)

            osm_res = f_osm.result()
            cc_res = f_cc.result()
            reg_res = f_reg.result()

    all_records = list({**world_res, **osm_res, **cc_res, **reg_res}.values())
    with_site = [r for r in all_records if r.get("Website")]
    without_site = [r for r in all_records if not r.get("Website")]
    ordered_records = with_site + without_site

    scan_cap = min(len(ordered_records), max(max_leads, 1800) if require_social else max_leads)
    target_list = ordered_records[:scan_cap]

    if not target_list:
        progress_bar.empty()
        status_line.error("No businesses found for that exact phrase. Try a broader term like 'home care Texas', 'roofing Florida', or 'dental California'.")
    else:
        status_line.markdown(
            f"🔥 **Step 2/2:** Discovered **{len(ordered_records):,}** total businesses in **{time.time()-start_time:.1f}s** (Websites: {len(with_site):,}, Registry/Map: {len(without_site):,})! Deep-scraping **{len(target_list):,}** businesses across **80 parallel workers**..."
        )
        enriched = []
        with ThreadPoolExecutor(max_workers=80) as executor:
            futures = {executor.submit(deep_enrich_business, item): item for item in target_list}
            total = len(target_list)
            for idx, fut in enumerate(as_completed(futures), 1):
                try:
                    rec = fut.result()
                    enriched.append(rec)
                except Exception:
                    pass

                if idx % 40 == 0 or idx == total:
                    progress_bar.progress(idx / total)
                    status_line.markdown(
                        f"⚡ **High-Speed Deep Scraping:** `{idx:,} / {total:,}` businesses scanned (**{time.time()-start_time:.1f}s**)..."
                    )
                    temp_df = pd.DataFrame(enriched)
                    if require_social and not temp_df.empty:
                        temp_df = temp_df[temp_df["Has Social"] == True]
                    if not temp_df.empty:
                        live_preview.dataframe(
                            temp_df[["Business Name", "Website", "Phone Number", "Public Email", "LinkedIn", "Facebook", "Instagram"]].head(max_leads),
                            use_container_width=True,
                            hide_index=True
                        )

        elapsed = time.time() - start_time
        raw_result_df = pd.DataFrame(enriched)
        st.session_state.leads_df = raw_result_df

        sync_df = raw_result_df.copy()
        sync_df["_dedup"] = sync_df.apply(
            lambda r: urlparse(str(r["Website"]).strip().lower()).netloc.replace("www.", "")
            if (str(r["Website"]).strip().lower().startswith("http"))
            else re.sub(r"\W+", "", str(r["Business Name"]).lower()),
            axis=1
        )
        sync_df = sync_df.drop_duplicates(subset=["_dedup"], keep="first").drop(columns=["_dedup"])
        if require_social:
            sync_df = sync_df[sync_df["Has Social"] == True]
        if require_contact:
            sync_df = sync_df[(sync_df["Phone Number"] != "Not Found") | (sync_df["Public Email"] != "Not Found")]
        sync_df = sync_df.head(max_leads)

        export_cols = [
            "Business Name", "Location", "Website", "Phone Number", "Alt Phone",
            "Public Email", "LinkedIn", "Facebook", "Instagram", "Threads"
        ]
        if st.session_state.gsheet_webhook.strip() and not sync_df.empty:
            status_line.markdown("☁️ **Auto-Syncing unique verified leads to your Google Sheets Master Database...**")
            st.session_state.last_sync_summary = sync_leads_to_google_sheets(
                sync_df[export_cols], query.strip(), st.session_state.current_user
            )

        progress_bar.empty()
        live_preview.empty()
        status_line.success(f"✅ **Max-Volume Search Complete in {elapsed:.1f} seconds!** Scanned **{len(enriched):,}** businesses.")

# ==========================================
# RESULTS DISPLAY (STRICTLY DEDUPLICATED BY DOMAIN/COMPANY)
# ==========================================
if st.session_state.last_sync_summary:
    sync_info = st.session_state.last_sync_summary
    if sync_info.get("ok"):
        st.success(f"☁️ **Google Sheets Auto-Sync Complete:** Added **{sync_info['added']:,} new unique leads** (out of {sync_info['total_sent']:,} scanned) to your Master Database.")
    else:
        st.warning(f"⚠️ Google Sheets Auto-Sync could not complete ({sync_info.get('error')}). Check your Apps Script Web App URL in the sidebar.")

if not st.session_state.leads_df.empty:
    raw_df = st.session_state.leads_df
    df = raw_df.copy()

    def get_dedup_key(row):
        site = str(row["Website"]).strip().lower()
        if site and site != "not listed" and site.startswith("http"):
            return urlparse(site).netloc.replace("www.", "")
        return re.sub(r"\W+", "", str(row["Business Name"]).lower())

    df["_dedup_key"] = df.apply(get_dedup_key, axis=1)
    df = df.drop_duplicates(subset=["_dedup_key"], keep="first").drop(columns=["_dedup_key"])

    if require_social:
        df = df[df["Has Social"] == True]
    if require_contact:
        df = df[(df["Phone Number"] != "Not Found") | (df["Public Email"] != "Not Found")]

    df = df.head(max_leads)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Unique Businesses", f"{len(df):,}")
    m2.metric("With Social Profiles", f"{len(df[df['Has Social'] == True]):,}")
    m3.metric("With Phone Numbers", f"{len(df[df['Phone Number'] != 'Not Found']):,}")
    m4.metric("With Public Emails", f"{len(df[df['Public Email'] != 'Not Found']):,}")
    m5.metric("Total Pool Scanned", f"{len(raw_df):,}")

    if df.empty and not raw_df.empty:
        st.warning(f"Scanned {len(raw_df):,} businesses, but none had a public social link exposed. Uncheck **'Must have at least 1 Social Profile'** above to view all {len(raw_df):,} businesses.")
    else:
        search_within = st.text_input("🔎 Filter these results by company name, city, email, or phone:", placeholder="Type to filter instantly...")
        if search_within.strip():
            mask = df.apply(lambda row: search_within.lower() in " ".join(row.astype(str)).lower(), axis=1)
            df = df[mask]

        display_cols = [
            "Business Name", "Location", "Website", "Phone Number", "Alt Phone",
            "Public Email", "LinkedIn", "Facebook", "Instagram", "Threads"
        ]

        action_c1, action_c2 = st.columns([2, 2])
        with action_c1:
            csv_data = df[display_cols].to_csv(index=False).encode("utf-8")
            st.download_button(
                label=f"📥 Download Unique Verified USA Leads CSV ({len(df):,} Businesses)",
                data=csv_data,
                file_name="quarry_leads.csv",
                mime="text/csv",
                use_container_width=True
            )
        with action_c2:
            if st.button("☁️ Sync Filtered Results to Google Sheets Now", use_container_width=True):
                if not st.session_state.gsheet_webhook.strip():
                    st.error("Open the sidebar (`>`) and paste your Google Apps Script Web App URL first.")
                else:
                    manual_res = sync_leads_to_google_sheets(df[display_cols], query.strip(), st.session_state.current_user)
                    if manual_res and manual_res.get("ok"):
                        st.success(f"☁️ Synced **{manual_res['added']:,} new unique leads** to Google Sheets!")
                    else:
                        st.error(f"Sync failed: {manual_res.get('error') if manual_res else 'Unknown error'}")

        st.dataframe(
            df[display_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Website": st.column_config.LinkColumn("Website"),
                "LinkedIn": st.column_config.LinkColumn("LinkedIn"),
                "Facebook": st.column_config.LinkColumn("Facebook"),
                "Instagram": st.column_config.LinkColumn("Instagram"),
                "Threads": st.column_config.LinkColumn("Threads")
            }
        )

google_panel(query, parse_usa_query, deep_enrich_business)
