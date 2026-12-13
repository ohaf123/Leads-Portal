import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import json
import time
from urllib.parse import urljoin, urlparse

try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="LeadHunter Pro | Universal B2B & Social Intelligence",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# CUSTOM ENTERPRISE UI STYLING
# ==========================================
st.markdown("""
<style>
    /* Clean Modern Header & Typography */
    .main-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 1.6rem 2rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.35);
    }
    .brand-badge {
        display: inline-block;
        background: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(52, 211, 153, 0.35);
        font-size: 0.78rem;
        font-weight: 700;
        padding: 0.2rem 0.7rem;
        border-radius: 999px;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        margin-bottom: 0.5rem;
    }
    .brand-title {
        font-size: 2.1rem;
        font-weight: 800;
        color: #f8fafc;
        margin: 0;
        letter-spacing: -0.02em;
    }
    .brand-title span {
        color: #38bdf8;
    }
    .brand-subtitle {
        color: #94a3b8;
        font-size: 0.98rem;
        margin-top: 0.35rem;
        margin-bottom: 0;
    }

    /* Metric Cards */
    .metric-card {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        text-align: center;
    }
    .metric-val {
        font-size: 1.75rem;
        font-weight: 800;
        color: #38bdf8;
        line-height: 1.2;
    }
    .metric-val-green {
        font-size: 1.75rem;
        font-weight: 800;
        color: #34d399;
        line-height: 1.2;
    }
    .metric-lbl {
        font-size: 0.8rem;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-top: 0.25rem;
    }

    /* Business Inspect Card */
    .inspect-card {
        background: #0f172a;
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 1.5rem;
        margin-top: 0.8rem;
    }
    .inspect-header {
        font-size: 1.35rem;
        font-weight: 700;
        color: #f8fafc;
        border-bottom: 1px solid #1e293b;
        padding-bottom: 0.75rem;
        margin-bottom: 1rem;
    }
    .pill-tag {
        display: inline-block;
        background: #1e293b;
        color: #38bdf8;
        border: 1px solid #334155;
        border-radius: 6px;
        padding: 0.25rem 0.65rem;
        font-size: 0.82rem;
        margin-right: 0.4rem;
        margin-bottom: 0.4rem;
    }
</style>
""", unsafe_allow_html=True)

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
    for k, v in (dict(st.secrets["users"]) if (hasattr(st, "secrets") and "users" in st.secrets) else DEFAULT_USERS).items()
}

SECRET_WEBHOOK = st.secrets.get("GSHEET_WEBHOOK_URL", DEFAULT_GSHEET_WEBHOOK) if hasattr(st, "secrets") else DEFAULT_GSHEET_WEBHOOK

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "current_user" not in st.session_state:
    st.session_state.current_user = ""
if "gsheet_webhook" not in st.session_state:
    st.session_state.gsheet_webhook = SECRET_WEBHOOK
if "last_sync_summary" not in st.session_state:
    st.session_state.last_sync_summary = None
if "results_df" not in st.session_state:
    st.session_state.results_df = pd.DataFrame()
if "last_query" not in st.session_state:
    st.session_state.last_query = ""


# ==========================================
# 1. ACCESS CONTROL & LOGIN PORTAL
# ==========================================
def render_login_screen():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center_col, _ = st.columns([1.15, 1.45, 1.15])
    with center_col:
        st.markdown("""
        <div class="main-header" style="text-align:center;">
            <div class="brand-badge">Enterprise B2B Intelligence</div>
            <h1 class="brand-title">🎯 Lead<span>Hunter</span> Pro</h1>
            <p class="brand-subtitle">The Home of Data • Verified Business, Decision-Maker & Social Discovery</p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("login_form", clear_on_submit=False):
            username_input = st.text_input("Username", placeholder="Enter your username")
            password_input = st.text_input("Password", type="password", placeholder="Enter your password")
            submitted = st.form_submit_button("🔐 Access LeadHunter Pro", type="primary", use_container_width=True)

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
# GOOGLE APPS SCRIPT WEBHOOK TEMPLATE
# ==========================================
APPS_SCRIPT_CODE = """function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var payload = JSON.parse(e.postData.contents);
  var leads = payload.leads || [];
  var headers = ["Timestamp", "Added By", "Search Query", "Business Name", "Industry / Category", "Location / Address", "Website", "Primary Phone", "Alt Phone", "Public Email", "Decision Maker", "LinkedIn", "Facebook", "Instagram", "Threads", "Team / About Page"];
  if (sheet.getLastRow() === 0) { sheet.appendRow(headers); }
  var lastRow = sheet.getLastRow();
  var existingKeys = {};
  if (lastRow > 1) {
    var existingData = sheet.getRange(2, 4, lastRow - 1, 4).getValues();
    for (var i = 0; i < existingData.length; i++) {
      var k = (String(existingData[i][3]) || String(existingData[i][0])).toLowerCase().replace(/^https?:\\/\\/(www\\.)?/, "").replace(/\\/$/, "");
      if (k && k !== "not listed") existingKeys[k] = true;
    }
  }
  var added = 0;
  var now = new Date().toISOString();
  for (var j = 0; j < leads.length; j++) {
    var r = leads[j];
    var key = (String(r["Website"]) || String(r["Business Name"])).toLowerCase().replace(/^https?:\\/\\/(www\\.)?/, "").replace(/\\/$/, "");
    if (key && !existingKeys[key]) {
      sheet.appendRow([now, payload.user || "", payload.query || "", r["Business Name"], r["Industry / Category"], r["Location / Address"], r["Website"], r["Primary Phone"], r["Alt Phone"], r["Public Email"], r["Decision Maker"], r["LinkedIn"], r["Facebook"], r["Instagram"], r["Threads"], r["Team / About Page"]]);
      existingKeys[key] = true;
      added++;
    }
  }
  return ContentService.createTextOutput(JSON.stringify({status: "ok", added: added, total_sent: leads.length})).setMimeType(ContentService.MimeType.JSON);
}"""


# ==========================================
# GLOBAL MULTI-CITY SLICER (30+ COUNTRIES & US STATES)
# ==========================================
LOCATION_HUBS = {
    # Major US States
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX", "El Paso, TX", "Plano, TX"],
    "california": ["Los Angeles, CA", "San Francisco, CA", "San Diego, CA", "San Jose, CA", "Sacramento, CA", "Fresno, CA", "Irvine, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "Fort Lauderdale, FL", "St. Petersburg, FL", "West Palm Beach, FL"],
    "new york": ["New York, NY", "Brooklyn, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY", "Long Island, NY"],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Rockford, IL", "Peoria, IL"],
    "pennsylvania": ["Philadelphia, PA", "Pittsburgh, PA", "Allentown, PA", "Harrisburg, PA"],
    "ohio": ["Columbus, OH", "Cleveland, OH", "Cincinnati, OH", "Toledo, OH"],
    "georgia": ["Atlanta, GA", "Augusta, GA", "Savannah, GA", "Alpharetta, GA"],
    "north carolina": ["Charlotte, NC", "Raleigh, NC", "Greensboro, NC", "Durham, NC"],
    "michigan": ["Detroit, MI", "Grand Rapids, MI", "Ann Arbor, MI", "Lansing, MI"],
    "new jersey": ["Newark, NJ", "Jersey City, NJ", "Edison, NJ", "Trenton, NJ"],
    "virginia": ["Virginia Beach, VA", "Richmond, VA", "Arlington, VA", "Alexandria, VA"],
    "washington": ["Seattle, WA", "Spokane, WA", "Tacoma, WA", "Bellevue, WA"],
    "arizona": ["Phoenix, AZ", "Tucson, AZ", "Scottsdale, AZ", "Mesa, AZ"],
    "massachusetts": ["Boston, MA", "Worcester, MA", "Cambridge, MA", "Springfield, MA"],
    "tennessee": ["Nashville, TN", "Memphis, TN", "Knoxville, TN", "Chattanooga, TN"],
    "colorado": ["Denver, CO", "Colorado Springs, CO", "Aurora, CO", "Boulder, CO"],

    # 30+ Global Countries
    "usa": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Miami, FL", "Dallas, TX", "Atlanta, GA", "Seattle, WA"],
    "united states": ["New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Miami, FL", "Dallas, TX", "Atlanta, GA", "Seattle, WA"],
