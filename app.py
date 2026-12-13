import streamlit as st
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
import pandas as pd
import re
import json
from urllib.parse import urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# ==============================================================================
# 1. CONFIGURATION & CREDENTIALS (EDIT THESE AS NEEDED)
# ==============================================================================
APP_TITLE = "The Home of Data"
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "data2026"
DEFAULT_WEBHOOK_URL = ""  # Optional: Paste your Google Apps Script URL here to hardcode it

# ==============================================================================
# 2. PAGE SETUP & CUSTOM STYLING
# ==============================================================================
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        font-size: 2.4rem;
        font-weight: 800;
        color: #1E3A8A;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.05rem;
        color: #475569;
        margin-bottom: 1.5rem;
    }
    .inspect-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 20px;
        margin-top: 10px;
    }
    .badge-sync {
        background-color: #DCFCE7;
        color: #166534;
        padding: 8px 14px;
        border-radius: 6px;
        font-weight: 600;
        display: inline-block;
        margin-bottom: 12px;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 3. SESSION STATE INITIALIZATION
# ==============================================================================
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "results_df" not in st.session_state:
    st.session_state.results_df = pd.DataFrame()
if "webhook_url" not in st.session_state:
    st.session_state.webhook_url = DEFAULT_WEBHOOK_URL
if "last_sync_status" not in st.session_state:
    st.session_state.last_sync_status = ""

# ==============================================================================
# 4. ACCESS CONTROL & LOGIN PORTAL
# ==============================================================================
def render_login():
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown(f"<div class='main-header' style='text-align:center;'>🌐 {APP_TITLE}</div>", unsafe_allow_html=True)
        st.markdown("<div class='sub-header' style='text-align:center;'>Universal B2B Lead Intelligence & Deep Enrichment Portal</div>", unsafe_allow_html=True)
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="Enter username")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            submit = st.form_submit_button("Sign In to Portal", use_container_width=True, type="primary")
            if submit:
                if username == DEFAULT_USERNAME and password == DEFAULT_PASSWORD:
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

if not st.session_state.authenticated:
    render_login()
    st.stop()

# ==============================================================================
# 5. MULTI-CITY GEOGRAPHY SLICER (30+ COUNTRIES & US STATES)
# ==============================================================================
REGION_HUBS = {
    # Major US States
    "texas": ["Houston, TX", "Dallas, TX", "Austin, TX", "San Antonio, TX", "Fort Worth, TX"],
    "california": ["Los Angeles, CA", "San Francisco, CA", "San Diego, CA", "San Jose, CA", "Sacramento, CA"],
    "florida": ["Miami, FL", "Orlando, FL", "Tampa, FL", "Jacksonville, FL", "Fort Lauderdale, FL"],
    "new york": ["New York City, NY", "Buffalo, NY", "Rochester, NY", "Albany, NY", "Syracuse, NY"],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Joliet, IL", "Rockford, IL"],
    "pennsylvania": ["Philadelphia, PA", "Pittsburgh, PA", "Allentown, PA", "Erie, PA"],
    "ohio": ["Columbus, OH", "Cleveland, OH", "Cincinnati, OH", "Toledo, OH"],
    "georgia": ["Atlanta, GA", "Augusta, GA", "Savannah, GA", "Columbus, GA"],
    "north carolina": ["Charlotte, NC", "Raleigh, NC", "Greensboro, NC", "Durham, NC"],
    "michigan": ["Detroit, MI", "Grand Rapids, MI", "Ann Arbor, MI", "Lansing, MI"],
    "new jersey": ["Newark, NJ", "Jersey City, NJ", "Paterson, NJ", "Edison, NJ"],
    "virginia": ["Virginia Beach, VA", "Richmond, VA", "Arlington, VA", "Norfolk, VA"],
    "washington": ["Seattle, WA", "Spokane, WA", "Tacoma, WA", "Bellevue, WA"],
    "arizona": ["Phoenix, AZ", "Tucson, AZ", "Mesa, AZ", "Scottsdale, AZ"],
    "massachusetts": ["Boston, MA", "Worcester, MA", "Springfield, MA", "Cambridge, MA"],
    # Countries (30+ Global Commercial Hubs)
    "usa": ["New York, USA", "Los Angeles, USA", "Chicago, USA", "Houston, USA", "Miami, USA", "Atlanta, USA"],
    "united states": ["New York, USA", "Los Angeles, USA", "Chicago, USA", "Houston, USA", "Miami, USA"],
    "uk": ["London, UK", "Manchester, UK", "Birmingham, UK", "Leeds, UK", "Glasgow, UK"],
    "united kingdom": ["London, UK", "Manchester, UK", "Birmingham, UK", "Leeds, UK", "Edinburgh, UK"],
    "pakistan": ["Karachi, Pakistan", "Lahore, Pakistan", "Islamabad, Pakistan", "Rawalpindi, Pakistan", "Faisalabad, Pakistan"],
    "uae": ["Dubai, UAE", "Abu Dhabi, UAE", "Sharjah, UAE", "Ajman, UAE"],
    "united arab emirates": ["Dubai, UAE", "Abu Dhabi, UAE", "Sharjah, UAE"],
    "saudi arabia": ["Riyadh, Saudi Arabia", "Jeddah, Saudi Arabia", "Dammam, Saudi Arabia", "Mecca, Saudi Arabia"],
    "qatar": ["Doha, Qatar", "Al Rayyan, Qatar", "Al Wakrah, Qatar"],
    "kuwait": ["Kuwait City, Kuwait", "Hawalli, Kuwait", "Salmiya, Kuwait"],
    "oman": ["Muscat, Oman", "Salalah, Oman", "Sohar, Oman"],
    "bahrain": ["Manama, Bahrain", "Riffa, Bahrain", "Muharraq, Bahrain"],
    "canada": ["Toronto, Canada", "Vancouver, Canada", "Montreal, Canada", "Calgary, Canada", "Ottawa, Canada"],
    "australia": ["Sydney, Australia", "Melbourne, Australia", "Brisbane, Australia", "Perth, Australia", "Adelaide, Australia"],
    "india": ["Mumbai, India", "Bengaluru, India", "Delhi, India", "Hyderabad, India", "Pune, India", "Chennai, India"],
    "germany": ["Berlin, Germany", "Munich, Germany", "Frankfurt, Germany", "Hamburg, Germany", "Cologne, Germany"],
    "france": ["Paris, France", "Lyon, France", "Marseille, France", "Toulouse, France", "Nice, France"],
    "turkey": ["Istanbul, Turkey", "Ankara, Turkey", "Izmir, Turkey", "Bursa, Turkey"],
    "singapore": ["Singapore"],
    "japan": ["Tokyo, Japan", "Osaka, Japan", "Yokohama, Japan", "Nagoya, Japan"],
    "south africa": ["Johannesburg, South Africa", "Cape Town, South Africa", "Durban, South Africa", "Pretoria, South Africa"],
    "brazil": ["Sao Paulo, Brazil", "Rio de Janeiro, Brazil", "Brasilia, Brazil", "Belo Horizonte, Brazil"],
    "mexico": ["Mexico City, Mexico", "Guadalajara, Mexico", "Monterrey, Mexico", "Puebla, Mexico"],
    "spain": ["Madrid, Spain", "Barcelona, Spain", "Valencia, Spain", "Seville, Spain"],
    "italy": ["Milan, Italy", "Rome, Italy", "Turin, Italy", "Naples, Italy"],
    "netherlands": ["Amsterdam, Netherlands", "Rotterdam, Netherlands", "The Hague, Netherlands", "Utrecht, Netherlands"],
    "sweden": ["Stockholm, Sweden", "Gothenburg, Sweden", "Malmo, Sweden"],
    "switzerland": ["Zurich, Switzerland", "Geneva, Switzerland", "Basel, Switzerland"],
    "malaysia": ["Kuala Lumpur, Malaysia", "Penang, Malaysia", "Johor Bahru, Malaysia"],
    "indonesia": ["Jakarta, Indonesia", "Surabaya, Indonesia", "Bandung, Indonesia"],
    "philippines": ["Manila, Philippines", "Cebu City, Philippines", "Davao City, Philippines"],
    "nigeria": ["Lagos, Nigeria", "Abuja, Nigeria", "Port Harcourt, Nigeria"],
    "egypt": ["Cairo, Egypt", "Alexandria, Egypt", "Giza, Egypt"],
    "ireland": ["Dublin, Ireland", "Cork, Ireland", "Galway, Ireland"],
    "new zealand": ["Auckland, New Zealand", "Wellington, New Zealand", "Christchurch, New Zealand"],
    "south korea": ["Seoul, South Korea", "Busan, South Korea", "Incheon, South Korea"],
    "poland": ["Warsaw, Poland", "Krakow, Poland", "Wroclaw, Poland"]
}

BLOCKED_DOMAINS = {
    "yelp.com", "yellowpages.com", "zoominfo.com", "apollo.io", "lusha.com", "clutch.co",
    "linkedin.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "threads.net",
    "youtube.com", "tiktok.com", "pinterest.com", "wikipedia.org", "bbb.org", "mapquest.com",
    "angi.com", "homeadvisor.com", "thumbtack.com", "glassdoor.com", "indeed.com", "crunchbase.com",
    "dnb.com", "manta.com", "superpages.com", "whitepages.com", "foursquare.com", "tripadvisor.com",
    "trustpilot.com", "g2.com", "capterra.com", "goodfirms.co", "upcity.com", "expertise.com",
    "reddit.com", "quora.com", "medium.com", "amazon.com", "apple.com", "google.com", "bing.com"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==============================================================================
# 6. QUERY PARSING & MULTI-HUB SLICER
# ==============================================================================
def parse_query_and_hubs(raw_query: str):
    q_clean = raw_query.strip()
    lower_q = q_clean.lower()
    
    # Split industry and location if " in " is present
    if " in " in lower_q:
        parts = re.split(r"\s+in\s+", q_clean, maxsplit=1, flags=re.IGNORECASE)
        industry = parts[0].strip()
