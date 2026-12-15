import streamlit as st
import pandas as pd
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
import re, time
from urllib.parse import urlparse
from engine import parse_smart_query, find_place, source_overture, source_live_web, source_osm, deep_enrich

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
    st.markdown('<div class="quarry"><h1>QUARRY</h1><p>Universal Google-style business discovery: search any keyword, company, or global location for websites, phones, emails &amp; social profiles.</p></div>', unsafe_allow_html=True)

try:
    HAS_SECRETS = "users" in st.secrets
except Exception:
    HAS_SECRETS = False

DEFAULT_USERS = {"admin": "homeofdata2026", "osama": "Osama@2026", "team1": "Leads@2026"}
USERS_DB = {k.strip().lower(): str(v) for k, v in (dict(st.secrets["users"]) if HAS_SECRETS else DEFAULT_USERS).items()}
SECRET_WEBHOOK = st.secrets.get("GSHEET_WEBHOOK_URL", "") if HAS_SECRETS else ""

for k, v in [("authenticated", False), ("current_user", ""), ("gsheet_webhook", SECRET_WEBHOOK), ("leads_df", pd.DataFrame())]:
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

def sync_sheets(df_sync, q_txt, user):
    url = st.session_state.gsheet_webhook.strip()
    if not url or df_sync.empty:
        return None
    try:
        r = requests.post(url, json={"user": user, "query": q_txt, "leads": df_sync.to_dict(orient="records")}, timeout=15)
        return {"ok": r.status_code == 200, "added": len(df_sync)}
    except Exception as e:
        return {"ok": False, "error": str(e)}

with st.sidebar:
    st.markdown(f"**👤 Signed in as:** `{st.session_state.current_user}`")
    if st.button("🚪 Logout", key="sb_out", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()
    st.divider()
    st.subheader("🗄️ Google Sheets Master DB")
    st.session_state.gsheet_webhook = st.text_input("Apps Script Web App URL", value=st.session_state.gsheet_webhook, type="password")

t_col, l_col = st.columns([6, 1])
with t_col:
    hero()
with l_col:
    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
    if st.button("🚪 Logout", key="top_out", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()

c1, c2 = st.columns([4.2, 1.3])
with c1:
    query = st.text_input("Search", placeholder='Search anything worldwide: "plumbers", "OnTime ITS", "home care agencies in Texas", "restaurants in London"', label_visibility="collapsed")
with c2:
    max_leads = st.selectbox("Vol", [250, 500, 1000, 2000], index=1, format_func=lambda x: f"Up to {x:,} Businesses", label_visibility="collapsed")

o1, o2 = st.columns(2)
with o1:
    req_soc = st.checkbox("✅ Must have at least 1 Social Profile (LinkedIn, Facebook, Instagram, Threads)", value=False)
with o2:
    req_con = st.checkbox("📞 Prioritize businesses with Phone or Email", value=False)

if st.button("🚀 Search", type="primary", use_container_width=True) and query.strip():
    t0 = time.time()
    niche, hubs, reg_lbl, st_code, has_loc = parse_smart_query(query)
    st.session_state.leads_df = pd.DataFrame()
    stat, bar, prev = st.empty(), st.progress(0), st.empty()
    stat.markdown(f"⚡ **Step 1/2:** Searching Global Maps, Overture Big Data & Live Web for **{niche}** ({reg_lbl})...")

    place = find_place(query) if has_loc else None
    ov_r = source_overture(place) if place else {}

    with ThreadPoolExecutor(max_workers=2) as pool:
        fw = pool.submit(source_live_web, niche, hubs, has_loc, reg_lbl)
        fo = pool.submit(source_osm, niche, hubs)
        web_r, osm_r = fw.result(), fo.result()

    merged = {}
    for src in (web_r, ov_r, osm_r):
        for k, v in src.items():
            if k not in merged:
                merged[k] = v
            else:
                for f in ("Website", "Seed Phone", "Seed Email", "Seed Facebook", "Seed Instagram", "Seed LinkedIn"):
                    if v.get(f) and not merged[k].get(f):
                        merged[k][f] = v[f]

    recs = list(merged.values())
    ordered = [r for r in recs if r.get("Website")] + [r for r in recs if not r.get("Website")]
    targets = ordered[:min(len(ordered), max(max_leads, 1200) if req_soc else max_leads)]

    if not targets:
        bar.empty()
        stat.error("No businesses found. Try a broader keyword.")
    else:
        stat.markdown(f"🔥 **Step 2/2:** Found **{len(ordered):,}** businesses in **{time.time()-t0:.1f}s**! Deep-scraping **{len(targets):,}** businesses...")
        enriched = []
        with ThreadPoolExecutor(max_workers=60) as ex:
            futs = [ex.submit(deep_enrich, it) for it in targets]
            for i, fut in enumerate(as_completed(futs), 1):
                try:
                    enriched.append(fut.result())
                except Exception:
                    pass
                if i % 40 == 0 or i == len(targets):
                    bar.progress(i / len(targets))
                    stat.markdown(f"⚡ **Deep Scraping:** `{i:,} / {len(targets):,}` scanned (**{time.time()-t0:.1f}s**)...")

        st.session_state.leads_df = pd.DataFrame(enriched)
        bar.empty()
        prev.empty()
        stat.success(f"✅ **Search Complete in {time.time()-t0:.1f}s!** Scanned **{len(enriched):,}** businesses.")

if not st.session_state.leads_df.empty:
    raw_df = st.session_state.leads_df
    df = raw_df.copy()
    df["_k"] = df.apply(lambda r: urlparse(str(r["Website"]).strip().lower()).netloc.replace("www.", "") if str(r["Website"]).strip().lower().startswith("http") else re.sub(r"\W+", "", str(r["Business Name"]).lower()), axis=1)
    df = df.drop_duplicates(subset=["_k"]).drop(columns=["_k"])
    if req_soc:
        df = df[df["Has Social"] == True]
    if req_con:
        df = df[(df["Phone Number"] != "Not Found") | (df["Public Email"] != "Not Found")]
    df = df.head(max_leads)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Unique Businesses", f"{len(df):,}")
    m2.metric("With Social Profiles", f"{len(df[df['Has Social'] == True]):,}")
    m3.metric("With Phones", f"{len(df[df['Phone Number'] != 'Not Found']):,}")
    m4.metric("With Emails", f"{len(df[df['Public Email'] != 'Not Found']):,}")
    m5.metric("Total Scanned", f"{len(raw_df):,}")

    if not df.empty:
        flt = st.text_input("🔎 Filter results:", placeholder="Filter by company, city, email, or phone...")
        if flt.strip():
            df = df[df.apply(lambda r: flt.lower() in " ".join(r.astype(str)).lower(), axis=1)]
        cols = ["Business Name", "Location", "Website", "Phone Number", "Alt Phone", "Public Email", "LinkedIn", "Facebook", "Instagram", "Threads"]
        ac1, ac2 = st.columns(2)
        with ac1:
            st.download_button(f"📥 Download CSV ({len(df):,} Leads)", df[cols].to_csv(index=False).encode("utf-8"), "quarry_leads.csv", "text/csv", use_container_width=True)
        with ac2:
            if st.button("☁️ Sync to Google Sheets", use_container_width=True):
                res = sync_sheets(df[cols], query.strip(), st.session_state.current_user)
                if res and res.get("ok"):
                    st.success(f"Synced **{res['added']:,} leads**!")
