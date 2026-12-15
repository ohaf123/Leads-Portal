import re
import time
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
import requests
import streamlit as st

from geo_naics import NAICS_SECTORS, US_STATES_MAP
from engine import parse_query, search_live_web, search_osm, enrich_lead

st.set_page_config(
    page_title="QUARRY | 24/7 Live U.S. B2B Lead Portal",
    page_icon="⛏️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@700;800&family=IBM+Plex+Sans:wght@400;600&display=swap');.stApp { background:#E9E8E4; color:#1E2328; font-family:'IBM Plex Sans',sans-serif; }
h1,h2,h3 { font-family:'Big Shoulders Display',sans-serif !important; color:#1E2328; }
.quarry { position:relative; overflow:hidden; background:#1E2328; border-radius:6px; padding:30px 34px; margin-bottom:20px; border-bottom:10px solid #F2B705; }
.quarry h1 { color:#F2B705 !important; font-size:clamp(2.8rem,7vw,5rem); line-height:.95; margin:0; }
.quarry p { color:#fff; margin:10px 0 0; max-width:44rem; font-size:1.05rem; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background:#F2B705 !important; border-color:#F2B705 !important; color:#1E2328 !important; font-weight:600; }
[data-testid="stMetric"] { background:#fff; border-top:6px solid #1E2328; border-radius:4px; padding:12px 16px; }
</style>
""", unsafe_allow_html=True)

def hero():
    st.markdown(
        '<div class="quarry"><h1>QUARRY</h1>'
        '<p>24/7 Live U.S. B2B Lead & Decision-Maker Intelligence built for freelancers, solopreneurs & startups — all 20 NAICS industries & all 50 U.S. states in seconds.</p></div>',
        unsafe_allow_html=True
    )

USERS_DB = {"admin": "homeofdata2026", "osama": "Osama@2026", "team1": "Leads@2026"}
for k, v in [("authenticated", False), ("current_user", ""), ("gsheet_webhook", ""), ("last_sync", None)]:
    if k not in st.session_state:
        st.session_state[k] = v
if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()

if not st.session_state.authenticated:
    _, mid, _ = st.columns([1.2, 1.4, 1.2])
    with mid:
        hero()
        with st.form("login_form"):
            u_in = st.text_input("Username")
            p_in = st.text_input("Password", type="password")
            if st.form_submit_button("🔐 Sign In", type="primary", use_container_width=True):
                uc = u_in.strip().lower()
                if uc in USERS_DB and USERS_DB[uc] == p_in:
                    st.session_state.authenticated = True
                    st.session_state.current_user = uc
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
    st.stop()

with st.sidebar:
    st.markdown(f"**👤 Signed in as:** `{st.session_state.current_user}`")
    if st.button("🚪 Logout", key="sb_out", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()
    st.divider()
    st.subheader("🗄️ Google Sheets Master DB")
    st.session_state.gsheet_webhook = st.text_input(
        "Apps Script Web App URL",
        value=st.session_state.gsheet_webhook,
        type="password",
placeholder="https://script.google.com/macros/s/.../exec"    )

c_head, c_out = st.columns([6, 1])
with c_head:
    hero()
with c_out:
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    if st.button("🚪 Logout", key="top_out", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()

SECTOR_LIST = ["All / Single Keyword Search"] + list(NAICS_SECTORS.keys())
STATE_LIST = ["All U.S. States (Nationwide)"] + [f"{k.title()} ({v})" for k, v in US_STATES_MAP.items()]
VOLUMES = [250, 500, 1000, 2000, 3000]

r1_c1, r1_c2, r1_c3, r1_c4 = st.columns([1.6, 1.4, 2.2, 1.0])
with r1_c1:
    sel_sector = st.selectbox("NAICS Industry (All 20)", SECTOR_LIST, label_visibility="collapsed")
with r1_c2:
    sel_state = st.selectbox("U.S. State (All 50 + DC)", STATE_LIST, label_visibility="collapsed")
with r1_c3:
    kw_input = st.text_input(
        "Keyword or City",
        placeholder='Type keyword or city: "HVAC", "home health", "trucking Houston", "SaaS"',
        label_visibility="collapsed"
    )
with r1_c4:
    vol_cap = st.selectbox(
        "Target Volume",
        VOLUMES,
        index=2,
        format_func=lambda x: f"Up to {x:,}",
        label_visibility="collapsed"
    )

o1, o2, o3 = st.columns(3)
with o1:
    req_social = st.checkbox("✅ Must have Social Profile", value=False)
with o2:
    req_contact = st.checkbox("📞 Must have Phone or Email", value=False)
with o3:
    req_leader = st.checkbox("👤 Prioritize Owners / Directors", value=False)

search_btn = st.button("🚀 Search Live 24/7 U.S. Data", type="primary", use_container_width=True)

EXPORT_COLS = [
    "Business Name", "Primary Decision-Maker", "Role / Responsibility", "Personal LinkedIn",
    "Alt Decision-Maker", "Location", "Website", "Phone Number", "Alt Phone",
    "Public Email", "Alt Email", "Company LinkedIn", "Facebook", "Instagram", "Threads"
]

if search_btn and (kw_input.strip() or sel_sector != "All / Single Keyword Search"):
    t0 = time.time()
    st.session_state.leads_df = pd.DataFrame()
    niche, terms, hubs, region_lbl, st_code, has_loc = parse_query(kw_input, sel_sector, sel_state)

    status = st.empty()
    bar = st.progress(0)
    status.markdown(f"⚡ **Step 1/2:** Live-crawling **{niche}** across **{len(hubs)} hubs** in **{region_lbl}**...")

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_web = pool.submit(search_live_web, niche, terms, hubs, has_loc, region_lbl)
        f_osm = pool.submit(search_osm, niche, hubs)
        merged = {**f_osm.result(), **f_web.result()}

    records = list(merged.values())
    ordered = [r for r in records if r.get("Website")] + [r for r in records if not r.get("Website")]
    targets = ordered[:vol_cap]

    if not targets:
        bar.empty()
        status.error("No businesses found for that combination. Try broadening your keyword or selecting 'All U.S. States'.")
    else:
        status.markdown(f"🔥 **Step 2/2:** Found **{len(ordered):,}** live companies in **{time.time()-t0:.1f}s**! Extracting Decision-Makers, Alternate Contacts & Socials across **60 parallel workers**...")
        rows = []
        with ThreadPoolExecutor(max_workers=60) as ex:
            futs = [ex.submit(enrich_lead, item) for item in targets]
            for idx, fut in enumerate(as_completed(futs), 1):
                try:
                    rows.append(fut.result())
                except Exception:
                    pass
                if idx % 25 == 0 or idx == len(targets):
                    bar.progress(idx / len(targets))
                    status.markdown(f"⚡ Deep-scanning `{idx:,} / {len(targets):,}` companies ({time.time()-t0:.1f}s)...")

        bar.empty()
        st.session_state.leads_df = pd.DataFrame(rows)
        status.success(f"✅ **Live Discovery Complete in {time.time()-t0:.1f}s!** Retrieved **{len(rows):,}** verified records.")

if not st.session_state.leads_df.empty:
    df = st.session_state.leads_df.copy()
    df["_k"] = df.apply(
        lambda r: urlparse(str(r["Website"]).lower()).netloc.replace("www.", "")
        if str(r["Website"]).startswith("http")
        else re.sub(r"\W+", "", str(r["Business Name"]).lower()),
        axis=1
    )
    df = df.drop_duplicates(subset=["_k"]).drop(columns=["_k"])

    if req_social:
        df = df[df["Has Social"] == True]
    if req_contact:
        df = df[(df["Phone Number"] != "Not Found") | (df["Public Email"] != "Not Found")]
    if req_leader:
        df = df[df["Primary Decision-Maker"] != "Not Listed"]

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Unique Businesses", f"{len(df):,}")
    m2.metric("Decision-Makers", f"{len(df[df['Primary Decision-Maker'] != 'Not Listed']):,}")
    m3.metric("With Socials", f"{len(df[df['Has Social'] == True]):,}")
    m4.metric("With Phones", f"{len(df[df['Phone Number'] != 'Not Found']):,}")
    m5.metric("With Emails", f"{len(df[df['Public Email'] != 'Not Found']):,}")

    q_filter = st.text_input("🔎 Filter these results instantly:", placeholder="Filter by company, owner/director name, city, email, or phone...")
    if q_filter.strip():
        df = df[df.apply(lambda r: q_filter.lower() in " ".join(r.astype(str)).lower(), axis=1)]

    st.download_button(
        label=f"📥 Download Verified CSV ({len(df):,} Leads)",
        data=df[EXPORT_COLS].to_csv(index=False).encode("utf-8"),
        file_name="quarry_usa_leads.csv",
        mime="text/csv",
        use_container_width=True
    )

    st.dataframe(
        df[EXPORT_COLS],
        use_container_width=True,
        hide_index=True,
        column_config={
            "Personal LinkedIn": st.column_config.LinkColumn("Personal LinkedIn"),
            "Website": st.column_config.LinkColumn("Website"),
            "Company LinkedIn": st.column_config.LinkColumn("Company LinkedIn"),
            "Facebook": st.column_config.LinkColumn("Facebook"),
            "Instagram": st.column_config.LinkColumn("Instagram"),
            "Threads": st.column_config.LinkColumn("Threads")
        }
    )
