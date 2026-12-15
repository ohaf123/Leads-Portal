import re
import time
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
import requests
import streamlit as st
from geo_naics import NAICS_SECTORS, US_STATES_MAP
from engine import parse_query, discover_all_businesses, enrich_lead

st.set_page_config(
    page_title="QUARRY",
    page_icon="⛏️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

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
.quarry p { position:relative; z-index:2; color:#fff; margin:12px 0 0; max-width:32rem; font-size:1.1rem; text-shadow:0 1px 6px #1E2328; }
.stButton button, .stDownloadButton button { border-radius:4px; font-weight:600; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background:#F2B705 !important; border-color:#F2B705 !important; color:#1E2328 !important; }
[data-testid="stMetric"] { background:#fff; border-top:6px solid #1E2328; border-radius:4px; padding:12px 16px; }
[data-testid="stForm"] { background:#fff; border-radius:6px; }
[data-testid="stSidebar"] { background:#DAD8D2; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def hero():
    st.markdown(
        '<div class="quarry"><h1>QUARRY</h1>'
        '<p>High-volume business discovery engine: websites, decision-makers, emails & verified social profiles.</p></div>',
        unsafe_allow_html=True
    )


try:
    _ = "users" in st.secrets
    HAS_SECRETS = True
except Exception:
    HAS_SECRETS = False

DEFAULT_USERS = {
    "admin": "homeofdata2026",
    "osama": "Osama@2026",
    "team1": "Leads@2026"
}
USERS_DB = {
    k.strip().lower(): str(v)
    for k, v in (dict(st.secrets["users"]) if (HAS_SECRETS and "users" in st.secrets) else DEFAULT_USERS).items()
}
SECRET_WEBHOOK = st.secrets.get("GSHEET_WEBHOOK_URL", "") if HAS_SECRETS else ""

for key, val in (
    ("authenticated", False),
    ("current_user", ""),
    ("gsheet_webhook", SECRET_WEBHOOK),
    ("last_sync_summary", None),
    ("leads_df", pd.DataFrame())
):
    if key not in st.session_state:
        st.session_state[key] = val

if not st.session_state.authenticated:
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center_col, _ = st.columns((1.2, 1.4, 1.2))
    with center_col:
        hero()
        with st.form("login_form", clear_on_submit=False):
            u_in = st.text_input("Username", placeholder="Enter your username")
            p_in = st.text_input("Password", type="password", placeholder="Enter your password")
            if st.form_submit_button("🔐 Sign In", type="primary", use_container_width=True):
                uc = u_in.strip().lower()
                if uc in USERS_DB and USERS_DB[uc] == p_in:
                    st.session_state.authenticated = True
                    st.session_state.current_user = uc
                    st.rerun()
                else:
                    st.error("Invalid username or password. Please try again.")
    st.stop()


APPS_SCRIPT_CODE = r"""function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var payload = JSON.parse(e.postData.contents);
  var leads = payload.leads || [];
  var headers = ["Timestamp", "Added By", "Search Query", "Business Name", "Location", "Website", "Phone Number", "Alt Phone", "Public Email", "Alt Email", "Company LinkedIn", "Facebook", "Instagram", "Threads"];
  if (sheet.getLastRow() === 0) { sheet.appendRow(headers); }
  var lastRow = sheet.getLastRow();
  var existingKeys = {};
  if (lastRow > 1) {
    var existingData = sheet.getRange(2, 4, lastRow - 1, 3).getValues();
    for (var i = 0; i < existingData.length; i++) {
      var k = (String(existingData[i].slice(2, 3)) || String(existingData[i].slice(0, 1))).toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      if (k && k !== "not listed") existingKeys[k] = true;
    }
  }
  var added = 0;
  var now = new Date().toISOString();
  for (var j = 0; j < leads.length; j++) {
    var r = leads[j];
    var key = (String(r["Website"]) || String(r["Business Name"])).toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
    if (key && !existingKeys[key]) {
      sheet.appendRow([now, payload.user || "", payload.query || "", r["Business Name"], r["Location"], r["Website"], r["Phone Number"], r["Alt Phone"], r["Public Email"], r["Alt Email"], r["Company LinkedIn"], r["Facebook"], r["Instagram"], r["Threads"]]);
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
        resp = requests.post(webhook_url, json={"user": user_name, "query": query_text, "leads": records}, timeout=15)
        if resp.status_code == 200:
            res_json = resp.json()
            return {"ok": True, "added": res_json.get("added", len(records)), "total_sent": res_json.get("total_sent", len(records))}
        return {"ok": False, "error": f"HTTP {resp.status_code}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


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
        placeholder="https://google.com"
    )
    with st.expander("📋 60-Second Sheet Setup Guide"):
        st.code(APPS_SCRIPT_CODE, language="javascript")

title_col, logout_col = st.columns((6, 1))
with title_col:
    hero()
with logout_col:
    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
    if st.button("🚪 Logout", key="top_logout_btn", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.current_user = ""
        st.session_state.leads_df = pd.DataFrame()
        st.rerun()


col1, col2, col3 = st.columns((3.2, 1.5, 1.3))
with col1:
    query = st.text_input(
        "Search keyword or niche",
        placeholder='e.g. "digital marketing agency in Texas", "dental clinic", "roofing in Florida"',
        label_visibility="collapsed"
    )
with col2:
    state_options = list(("All U.S. States (Nationwide)",)) + list(f"{k.title()} ({v})" for k, v in US_STATES_MAP.items())
    state_choice = st.selectbox("State / Region", state_options, label_visibility="collapsed")
with col3:
    volume_choices = (100, 250, 500, 1000, 2000)
    max_leads = st.selectbox(
        "Target Volume",
        volume_choices,
        index=1,
        format_func=lambda x: f"Up to {x:,} Leads",
        label_visibility="collapsed"
    )

f1, f2, f3, f4 = st.columns((2.0, 1.4, 1.2, 1.4))
with f1:
    sector_options = list(("All / Single Keyword Search",)) + list(NAICS_SECTORS.keys())
    sector_choice = st.selectbox("Industry Sector (Optional)", sector_options, label_visibility="collapsed")
with f2:
    require_social = st.checkbox("✅ Must have ≥ 1 Social (LI / FB / IG)", value=True)
with f3:
    require_email = st.checkbox("📧 Must have Public Email", value=False)
with f4:
    deep_social_search = st.checkbox("🔍 Deep Social Lookup (+30% socials)", value=True)

search_clicked = st.button("🚀 Search Businesses", type="primary", use_container_width=True)

if search_clicked and (query.strip() or sector_choice != "All / Single Keyword Search"):
    start_time = time.time()
    st.session_state.last_sync_summary = None
    st.session_state.leads_df = pd.DataFrame()

    niche, terms, hubs, region_lbl, st_code, has_loc = parse_query(query, sector_choice, state_choice)

    status_line = st.empty()
    progress_bar = st.progress(0)
    live_preview = st.empty()

    status_line.markdown(
        f"⚡ **Step 1/2:** Querying 5 live indexes across **{len(hubs)} hubs** for **{niche}** in **{region_lbl}**..."
    )

    discovered = discover_all_businesses(niche, terms, hubs, has_loc, region_lbl)
    all_records = list(discovered.values())

    scored = sorted(
        all_records,
        key=lambda r: (
            bool(r.get("Website")),
            bool(r.get("Seed LI") or r.get("Seed FB") or r.get("Seed IG")),
            bool(r.get("Seed Email") or r.get("Seed Phone"))
        ),
        reverse=True
    )
    scan_cap = min(len(scored), max(max_leads, 1200) if (require_social or require_email) else max_leads)
    target_list = scored[:scan_cap]

    if not target_list:
        progress_bar.empty()
        status_line.error("No businesses found for that query. Try a broader niche or select a specific state.")
    else:
        status_line.markdown(
            f"🔥 **Step 2/2:** Found **{len(all_records):,}** businesses in **{time.time() - start_time:.1f}s**! "
            f"Deep-crawling **{len(target_list):,}** profiles for emails & exact LinkedIn / Facebook / Instagram links..."
        )
        enriched = list()
        workers = 45 if deep_social_search else 80
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(enrich_lead, item, deep_social_search): item for item in target_list}
            total = len(target_list)
            for idx, fut in enumerate(as_completed(futures), 1):
                try:
                    enriched.append(fut.result())
                except Exception:
                    pass

                if idx % 25 == 0 or idx == total:
                    progress_bar.progress(idx / total)
                    status_line.markdown(
                        f"⚡ **Enriching Contacts & Socials:** `{idx:,} / {total:,}` scanned (**{time.time() - start_time:.1f}s**)..."
                    )
                    temp_df = pd.DataFrame(enriched)
                    if require_social and not temp_df.empty:
                        temp_df = temp_df.loc[temp_df["Has Social"] == True]
                    if require_email and not temp_df.empty:
                        temp_df = temp_df.loc[temp_df["Public Email"] != "Not Found"]
                    if not temp_df.empty:
                        preview_cols = list(("Business Name", "Location", "Website", "Public Email", "Company LinkedIn", "Facebook", "Instagram"))
                        live_preview.dataframe(
                            temp_df.loc[:, preview_cols].head(15),
                            use_container_width=True,
                            hide_index=True
                        )

        elapsed = time.time() - start_time
        raw_df = pd.DataFrame(enriched)
        if not raw_df.empty:
            raw_df = raw_df.sort_values(by=list(("Social Count", "Public Email")), ascending=list((False, True)))
        st.session_state.leads_df = raw_df

        progress_bar.empty()
        live_preview.empty()
        status_line.success(f"✅ **Search Complete in {elapsed:.1f}s!** Scanned **{len(enriched):,}** businesses.")

if not st.session_state.leads_df.empty:
    raw_df = st.session_state.leads_df
    df = raw_df.copy()

    def get_dedup_key(row):
        site = str(row["Website"]).strip().lower()
        if site and site != "not listed" and site.startswith("http"):
            return urlparse(site).netloc.replace("www.", "")
        return re.sub(r"\W+", "", str(row["Business Name"]).lower())

    df["_dedup"] = df.apply(get_dedup_key, axis=1)
    df = df.drop_duplicates(subset=list(("_dedup",)), keep="first").drop(columns=list(("_dedup",)))

    if require_social:
        df = df.loc[df["Has Social"] == True]
    if require_email:
        df = df.loc[df["Public Email"] != "Not Found"]

    df = df.head(max_leads)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Unique Businesses", f"{len(df):,}")
    m2.metric("With Socials (≥1)", f"{len(df.loc[df['Has Social'] == True]):,}")
    m3.metric("With 2+ Socials", f"{len(df.loc[df['Social Count'] >= 2]):,}")
    m4.metric("With Public Emails", f"{len(df.loc[df['Public Email'] != 'Not Found']):,}")
    m5.metric("Total Pool Scanned", f"{len(raw_df):,}")

    search_within = st.text_input("🔎 Instant Filter (company, city, email, or social):", placeholder="Type to filter...")
    if search_within.strip():
        mask = df.apply(lambda r: search_within.lower() in " ".join(r.astype(str)).lower(), axis=1)
        df = df.loc[mask]

    display_cols = list((
        "Business Name", "Location", "Website", "Phone Number", "Public Email",
        "Company LinkedIn", "Facebook", "Instagram", "Primary Decision-Maker",
        "Role / Responsibility", "Personal LinkedIn", "Alt Phone", "Alt Email", "Threads"
    ))

    c_dl, c_gs = st.columns(2)
    with c_dl:
        st.download_button(
            label=f"📥 Download Verified Leads CSV ({len(df):,} Businesses)",
            data=df.loc[:, display_cols].to_csv(index=False).encode("utf-8"),
            file_name="quarry_verified_leads.csv",
            mime="text/csv",
            use_container_width=True
        )
    with c_gs:
        if st.button("☁️ Sync Filtered Leads to Google Sheets", use_container_width=True):
            if not st.session_state.gsheet_webhook.strip():
                st.error("Open the sidebar (`>`) and paste your Apps Script Web App URL first.")
            else:
                res = sync_leads_to_google_sheets(df.loc[:, display_cols], query.strip(), st.session_state.current_user)
                if res and res.get("ok"):
                    st.success(f"☁️ Synced **{res['added']:,} new unique leads** to Google Sheets!")
                else:
                    st.error(f"Sync failed: {res.get('error') if res else 'Unknown error'}")

       st.dataframe(
        df.loc[:, display_cols],
        use_container_width=True,
        hide_index=True,
        column_config={
            "Website": st.column_config.LinkColumn("Website"),
            "Company LinkedIn": st.column_config.LinkColumn("Company LinkedIn"),
            "Facebook": st.column_config.LinkColumn("Facebook"),
            "Instagram": st.column_config.LinkColumn("Instagram"),
            "Personal LinkedIn": st.column_config.LinkColumn("Personal LinkedIn"),
            "Threads": st.column_config.LinkColumn("Threads")
        }
    )

