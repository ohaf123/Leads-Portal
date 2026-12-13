"""Data Hunter add-on: visual design + on-screen Google Maps lookup."""
from concurrent.futures import ThreadPoolExecutor
import requests
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Condensed:wght@700&display=swap');
.stApp { background:#F2F5F3; color:#10231C; font-family:'Barlow',sans-serif; }
h1,h2,h3 { font-family:'Barlow Condensed',sans-serif !important; color:#12372A; }
.hunt-hero { background:
    repeating-radial-gradient(circle at 88% 50%, transparent 0 26px, rgba(255,106,19,.35) 27px 28px),
    #12372A;
  border-bottom:6px solid #FF6A13; border-radius:14px; padding:28px 32px; margin-bottom:22px; }
.hunt-hero h1 { color:#fff !important; font-size:clamp(2.4rem,6vw,3.8rem); margin:0; padding:0; line-height:1; }
.hunt-hero p { color:#D5E3DC; margin:10px 0 0; max-width:34rem; font-size:1.05rem; }
.stButton button, .stDownloadButton button { border-radius:8px; font-weight:600; }
[data-testid="stMetric"] { background:#fff; border-left:5px solid #FF6A13; border-radius:8px; padding:12px 16px; }
[data-testid="stForm"] { background:#fff; border-radius:12px; }
[data-testid="stSidebar"] { background:#E3EBE6; }
</style>
"""

def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)

def hero():
    st.markdown(
        '<div class="hunt-hero"><h1>Data Hunter</h1>'
        '<p>Track down US businesses with their websites, phones, emails and social profiles.</p></div>',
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
    if not st.button("Hunt on Google Maps", use_container_width=True):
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
