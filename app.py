import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import json
from urllib.parse import urljoin, urlparse
import time

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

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
@import url('https://googleapis.com');
.stApp { background:#E9E8E4; color:#1E2328; font-family:'IBM Plex Sans',sans-serif; }
h1,h2,h3 { font-family:'Big Shoulders Display',sans-serif !important; color:#1E2328; }
.quarry { position:relative; overflow:hidden; background:#1E2328; border-radius:6px; padding:36px 34px 44px; margin-bottom:24px; border-bottom:10px solid #F2B705; }
.quarry::after { content:""; position:absolute; right:0; bottom:0; width:58%; height:100%;
  background:#3A4047; clip-path:polygon(100% 0,78% 0,78% 24%,56% 24%,56% 48%,34% 48%,34% 72%,12% 72%,12% 100%,100% 100%); }
.quarry::before { content:""; position:absolute; z-index:1; right:0; bottom:0; width:40%; height:74%;
  background:repeating-linear-gradient(#6B7075 0 14px,#565C63 14px 17px,#7C8085 17px 34px,#4A5056 34px 37px);
  clip-path:polygon(100% 0,72% 0,72% 30%,46% 30%,46% 62%,20% 62%,20% 100%,100% 100%); }
.quarry h1 { position:relative; z-index:2; color:#F2B705 !important; font-size:clamp(3.2rem,9vw,6rem); line-height:.95; margin:0; padding:0; }
.quarry p { position:relative; z-index:2; color:#fff; margin:12px 0 0; max-width:28rem; font-size:1.1rem; text-shadow:0 1px 6px #1E2328; }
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
        '<p>Google-style business discovery: search any keyword, company, or location for websites, phones, emails &amp; social profiles.</p></div>',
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
        r = requests.post("https://googleapis.com",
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
    st.subheader("Google Maps live lookup (Optional API)")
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

    niche, hubs, _, _, _ = parse_query(query)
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
