"""Data Hunter: runs original_app.py with the new design."""
import re
from pathlib import Path
import streamlit as st
import hunter

# Show the colours every time the banner is drawn
if not hasattr(hunter, "_plain_hero"):
    hunter._plain_hero = hunter.hero

def _hero():
    hunter.apply_theme()
    hunter._plain_hero()

hunter.hero = _hero

path = Path(__file__).parent / "original_app.py"
if not path.exists():
    st.error("original_app.py is missing from your GitHub project.")
    st.stop()
src = path.read_text(encoding="utf-8-sig")

# Remove setup lines that may have been added by hand (handled above)
src = re.sub(r"(?m)^[ \t]*(import hunter|hunter\.apply_theme\(\))[ \t]*$", "", src)

# Each change is skipped if it was already made
src = re.sub(r'page_title="[^\n]*"', 'page_title="Data Hunter"', src, count=1)
for start in (r'st\.markdown\("## ', r'st\.title\("'):
    src = re.sub(start + r'[^\n]*The Home of Data"\)\s*st\.caption\([^\n]*\)',
                 "hunter.hero()", src, count=1)
if "hunter.google_panel(" not in src:
    src += "\n\nhunter.google_panel(query, parse_usa_query, deep_enrich_business)\n"

try:
    code = compile(src, str(path), "exec")
except SyntaxError as e:
    st.error(f"original_app.py has a typing mistake near line {e.lineno}: {e.msg}")
    st.stop()
exec(code, globals())
