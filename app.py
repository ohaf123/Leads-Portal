import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
import streamlit as st
from geo_naics import NAICS_SECTORS, US_STATES_MAP
from engine import parse_query, discover_all_businesses, enrich_lead

st.set_page_config(page_title="QUARRY", page_icon="⛏️", layout="wide")

st.markdown("""
<style>
.stApp { background:#E9E8E4; color:#1E2328; }
.quarry { background:#1E2328; border-radius:6px; padding:28px 32px; margin-bottom:20px; border-bottom:8px solid #F2B705; }
.quarry h1 { color:#F2B705 !important; font-size:3.6rem; margin:0; }
.quarry p { color:#fff; margin:8px 0 0; font-size:1.05rem; }
button[kind="primary"] { background:#F2B705 !important; border-color:#F2B705 !important; color:#1E2328 !important; font-weight:700; }
[data-testid="stMetric"] { background:#fff; border-top:5px solid #1E2328; border-radius:4px; padding:12px 16px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="quarry"><h1>QUARRY</h1><p>High-volume B2B & local business intelligence engine: 1,000+ results in seconds.</p></div>', unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns((2.5, 1.3, 1.3, 1.1))
with c1:
    query = st.text_input("Keyword", placeholder='e.g. "roofing", "plumbing", "home health", "executive coach"', label_visibility="collapsed")
with c2:
    city_input = st.text_input("City", placeholder='City (e.g. "Houston", "Miami")', label_visibility="collapsed")
with c3:
    state_options = ["All U.S. States (Nationwide)"] + [f"{k.title()} ({v})" for k, v in US_STATES_MAP.items()]
    state_choice = st.selectbox("State", state_options, label_visibility="collapsed")
with c4:
    max_leads = st.selectbox("Volume", (100, 250, 500, 1000, 2000), index=3, format_func=lambda x: f"Up to {x:,} Leads", label_visibility="collapsed")

f1, f2, f3, f4 = st.columns((2.2, 1.3, 1.2, 1.3))
with f1:
    sector_choice = st.selectbox("Sector", ["All / Single Keyword Search"] + list(NAICS_SECTORS.keys()), label_visibility="collapsed")
with f2:
    require_social = st.checkbox("✅ Must have ≥ 1 Social", value=False)
with f3:
    require_email = st.checkbox("📧 Must have Email", value=False)
with f4:
    deep_social = st.checkbox("🔍 Deep Social Lookup", value=False)

if st.button("🚀 Search Businesses", type="primary", use_container_width=True):
    if not query.strip() and sector_choice == "All / Single Keyword Search":
        st.warning("Enter a keyword or select an Industry Sector.")
        st.stop()

    t0 = time.time()
    niche, terms, hubs, region_lbl, st_code, has_loc = parse_query(query, sector_choice, state_choice, city_input)
    status = st.empty()
    bar = st.progress(0)
    status.info(f"⚡ Querying Overture Maps, NPI Registry, OpenStreetMap & Live Web for **{niche}** in **{region_lbl}**...")

    discovered = discover_all_businesses(niche, terms, hubs, has_loc, region_lbl)
    records = list(discovered.values())[:max_leads]
    bar.progress(30)

    if not records:
        st.warning("No records matched. Try broadening the city or selecting a state.")
        st.stop()

    status.info(f"⚡ Found **{len(records):,}** businesses in {time.time() - t0:.1f}s — enriching websites, emails & socials...")
    enriched = []
    with ThreadPoolExecutor(max_workers=24) as pool:
        futures = [pool.submit(enrich_lead, rec, deep_social) for rec in records]
        for idx, fut in enumerate(as_completed(futures), 1):
            row = fut.result()
            if require_social and not row["Has Social"]:
                continue
            if require_email and row["Public Email"] == "Not Found":
                continue
            enriched.append(row)
            if idx % 25 == 0 or idx == len(records):
                bar.progress(30 + int((idx / len(records)) * 70))

    df = pd.DataFrame(enriched)
    bar.empty()
    status.success(f"✅ Loaded **{len(df):,}** businesses in **{time.time() - t0:.1f} seconds**.")

    if not df.empty:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Businesses", f"{len(df):,}")
        m2.metric("With Website", f"{(df['Website'] != 'Not Listed').sum():,}")
        m3.metric("With Public Email", f"{(df['Public Email'] != 'Not Found').sum():,}")
        m4.metric("With Social Profile", f"{df['Has Social'].sum():,}")

        st.download_button(
            "⬇️ Download CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=f"quarry_{niche.replace(' ', '_').lower()}_leads.csv",
            mime="text/csv",
            type="primary"
        )
        st.dataframe(df.drop(columns=["Social Count", "Has Social"]), use_container_width=True, height=560)
