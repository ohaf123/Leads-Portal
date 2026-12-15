import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import re, json, time
from urllib.parse import urljoin, urlparse

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

st.set_page_config(page_title="QUARRY", page_icon="⛏️", layout="wide", initial_sidebar_state="collapsed")

CSS = """<style>
@import url('https://googleapis.com');
.stApp { background:#E9E8E4; color:#1E2328; font-family:'IBM Plex Sans',sans-serif; }
h1,h2,h3 { font-family:'Big Shoulders Display',sans-serif !important; color:#1E2328; }
.quarry { position:relative; overflow:hidden; background:#1E2328; border-radius:6px; padding:36px 34px 44px; margin-bottom:24px; border-bottom:10px solid #F2B705; }
.quarry::after { content:""; position:absolute; right:0; bottom:0; width:58%; height:100%; background:#3A4047; clip-path:polygon(100% 0,78% 0,78% 24%,56% 24%,56% 48%,34% 48%,34% 72%,12% 72%,12% 100%,100% 100%); }
.quarry::before { content:""; position:absolute; z-index:1; right:0; bottom:0; width:40%; height:74%; background:repeating-linear-gradient(#6B7075 0 14px,#565C63 14px 17px,#7C8085 17px 34px,#4A5056 34px 37px); clip-path:polygon(100% 0,72% 0,72% 30%,46% 30%,46% 62%,20% 62%,20% 100%,100% 100%); }
.quarry h1 { position:relative; z-index:2; color:#F2B705 !important; font-size:clamp(3.2rem,9vw,6rem); line-height:.95; margin:0; }
.quarry p { position:relative; z-index:2; color:#fff; margin:12px 0 0; max-width:28rem; font-size:1.1rem; text-shadow:0 1px 6px #1E2328; }
.stButton button, .stDownloadButton button { border-radius:4px; font-weight:600; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background:#F2B705 !important; border-color:#F2B705 !important; color:#1E2328 !important; }
[data-testid="stMetric"] { background:#fff; border-top:6px solid #1E2328; border-radius:4px; padding:12px 16px; }
[data-testid="stForm"] { background:#fff; border-radius:6px; }
[data-testid="stSidebar"] { background:#DAD8D2; }
</style>"""

st.markdown(CSS, unsafe_allow_html=True)

def hero():
    st.markdown('<div class="quarry"><h1>QUARRY</h1><p>Google-style business discovery: search any keyword, company, or location for websites, phones, emails &amp; social profiles.</p></div>', unsafe_allow_html=True)

try:
    HAS_SECRETS = "users" in st.secrets
except Exception:
    HAS_SECRETS = False

DEFAULT_USERS = {"admin": "homeofdata2026", "osama": "Osama@2026", "team1": "Leads@2026"}
USERS_DB = {k.strip().lower(): str(v) for k, v in (dict(st.secrets["users"]) if HAS_SECRETS else DEFAULT_USERS).items()}
SECRET_WEBHOOK = st.secrets.get("GSHEET_WEBHOOK_URL", "") if HAS_SECRETS else ""

for k, v in [("authenticated", False), ("current_user", ""), ("gsheet_webhook", SECRET_WEBHOOK), ("last_sync_summary", None), ("leads_df", pd.DataFrame())]:
    if k not in st.session_state:
        st.session_state[k] = v

if not st.session_state.authenticated:
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, col_m, _ = st.columns([1.2, 1.4, 1.2])
    with col_m:
        hero()
        with st.form("login_form"):
            u = st.text_input("Username", placeholder="Enter your username")
            p = st.text_input("Password", type="password", placeholder="Enter your password")
            if st.form_submit_button("🔐 Sign In", type="primary", use_container_width=True):
                if u.strip().lower() in USERS_DB and USERS_DB[u.strip().lower()] == p:
                    st.session_state.authenticated = True
                    st.session_state.current_user = u.strip().lower()
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
    st.stop()

APPS_SCRIPT_CODE = r"""function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var payload = JSON.parse(e.postData.contents);
  var leads = payload.leads || [];
  var headers = ["Timestamp", "Added By", "Search Query", "Business Name", "Location", "Website", "Phone Number", "Alt Phone", "Public Email", "LinkedIn", "Facebook", "Instagram", "Threads"];
  if (sheet.getLastRow() === 0) { sheet.appendRow(headers); }
  var lastRow = sheet.getLastRow(), existingKeys = {};
  if (lastRow > 1) {
    var existingData = sheet.getRange(2, 4, lastRow - 1, 3).getValues();
    for (var i = 0; i < existingData.length; i++) {
      var k = (String(existingData[i][2]) || String(existingData[i][0])).toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      if (k && k !== "not listed") existingKeys[k] = true;
    }
  }
  var added = 0, now = new Date().toISOString();
  for (var j = 0; j < leads.length; j++) {
    var r = leads[j];
    var key = (String(r["Website"]) || String(r["Business Name"])).toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
    if (key && !existingKeys[key]) {
      sheet.appendRow([now, payload.user || "", payload.query || "", r["Business Name"], r["Location"], r["Website"], r["Phone Number"], r["Alt Phone"], r["Public Email"], r["LinkedIn"], r["Facebook"], r["Instagram"], r["Threads"]]);
      existingKeys[key] = true; added++;
    }
  }
  return ContentService.createTextOutput(JSON.stringify({status: "ok", added: added, total_sent: leads.length})).setMimeType(ContentService.MimeType.JSON);
}"""

def sync_sheets(df_sync, q_txt, user):
    url = st.session_state.gsheet_webhook.strip()
    if not url or df_sync.empty:
        return None
    try:
        r = requests.post(url, json={"user": user, "query": q_txt, "leads": df_sync.to_dict(orient="records")}, timeout=15)
        if r.status_code == 200:
            try:
                d = r.json()
                return {"ok": True, "added": d.get("added", len(df_sync)), "total_sent": d.get("total_sent", len(df_sync))}
            except Exception:
                return {"ok": True, "added": len(df_sync), "total_sent": len(df_sync)}
        return {"ok": False, "error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

US_STATES = {
    "alabama":"AL","alaska":"AK","arizona":"AZ","arkansas":"AR","california":"CA",
    "colorado":"CO","connecticut":"CT","delaware":"DE","florida":"FL","georgia":"GA",
    "hawaii":"HI","idaho":"ID","illinois":"IL","indiana":"IN","iowa":"IA",
    "kansas":"KS","kentucky":"KY","louisiana":"LA","maine":"ME","maryland":"MD",
    "massachusetts":"MA","michigan":"MI","minnesota":"MN","mississippi":"MS","missouri":"MO",
    "montana":"MT","nebraska":"NE","nevada":"NV","new hampshire":"NH","new jersey":"NJ",
    "new mexico":"NM","new york":"NY","north carolina":"NC","north dakota":"ND","ohio":"OH",
    "oklahoma":"OK","oregon":"OR","pennsylvania":"PA","rhode island":"RI","south carolina":"SC",
    "south dakota":"SD","tennessee":"TN","texas":"TX","utah":"UT","vermont":"VT",
    "virginia":"VA","washington":"WA","west virginia":"WV","wisconsin":"WI","wyoming":"WY"
}

USA_HUBS = {
    "texas": ["Houston, TX","Dallas, TX","Austin, TX","San Antonio, TX","Fort Worth, TX","El Paso, TX","Plano, TX","Arlington, TX","Corpus Christi, TX","Lubbock, TX","Irving, TX","Frisco, TX","McKinney, TX","Amarillo, TX","Waco, TX","Midland, TX","Round Rock, TX"],
    "california": ["Los Angeles, CA","San Diego, CA","San Jose, CA","San Francisco, CA","Fresno, CA","Sacramento, CA","Long Beach, CA","Oakland, CA","Irvine, CA","Riverside, CA","Bakersfield, CA","Anaheim, CA","Santa Ana, CA","Stockton, CA","Modesto, CA"],
    "florida": ["Miami, FL","Orlando, FL","Tampa, FL","Jacksonville, FL","St. Petersburg, FL","Fort Lauderdale, FL","West Palm Beach, FL","Tallahassee, FL","Boca Raton, FL","Sarasota, FL","Cape Coral, FL","Clearwater, FL","Lakeland, FL","Gainesville, FL"],
    "new york": ["New York City, NY","Brooklyn, NY","Queens, NY","Bronx, NY","Buffalo, NY","Rochester, NY","Albany, NY","Syracuse, NY","Yonkers, NY","White Plains, NY"],
    "illinois": ["Chicago, IL","Aurora, IL","Naperville, IL","Joliet, IL","Rockford, IL","Springfield, IL","Peoria, IL"],
    "pennsylvania": ["Philadelphia, PA","Pittsburgh, PA","Allentown, PA","Erie, PA","Reading, PA","Scranton, PA"],
    "ohio": ["Columbus, OH","Cleveland, OH","Cincinnati, OH","Toledo, OH","Akron, OH","Dayton, OH"],
    "georgia": ["Atlanta, GA","Augusta, GA","Columbus, GA","Savannah, GA","Macon, GA","Athens, GA"],
    "north carolina": ["Charlotte, NC","Raleigh, NC","Greensboro, NC","Durham, NC","Winston-Salem, NC","Fayetteville, NC"],
    "michigan": ["Detroit, MI","Grand Rapids, MI","Warren, MI","Ann Arbor, MI","Lansing, MI"],
    "new jersey": ["Newark, NJ","Jersey City, NJ","Paterson, NJ","Elizabeth, NJ","Edison, NJ","Woodbridge, NJ"],
    "virginia": ["Virginia Beach, VA","Norfolk, VA","Chesapeake, VA","Richmond, VA","Arlington, VA","Alexandria, VA"],
    "washington": ["Seattle, WA","Spokane, WA","Tacoma, WA","Vancouver, WA","Bellevue, WA","Everett, WA"],
    "arizona": ["Phoenix, AZ","Tucson, AZ","Mesa, AZ","Chandler, AZ","Scottsdale, AZ","Gilbert, AZ","Tempe, AZ"],
    "massachusetts": ["Boston, MA","Worcester, MA","Springfield, MA","Cambridge, MA","Lowell, MA"],
    "tennessee": ["Nashville, TN","Memphis, TN","Knoxville, TN","Chattanooga, TN","Clarksville, TN"],
    "usa": ["New York, NY","Los Angeles, CA","Chicago, IL","Houston, TX","Phoenix, AZ","Philadelphia, PA","San Antonio, TX","San Diego, CA","Dallas, TX","Austin, TX","Jacksonville, FL","Columbus, OH","Charlotte, NC","Seattle, WA","Denver, CO","Boston, MA","Atlanta, GA","Miami, FL","Minneapolis, MN","Detroit, MI","Nashville, TN","Portland, OR","Las Vegas, NV","Orlando, FL","Tampa, FL"]
}

NON_BIZ = {
    "zoominfo.com","apollo.io","lusha.com","linkedin.com","facebook.com","instagram.com",
    "twitter.com","x.com","threads.net","youtube.com","tiktok.com","pinterest.com",
    "glassdoor.com","indeed.com","wikipedia.org","reddit.com","quora.com","medium.com",
