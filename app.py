"""Data Hunter. Runs original_app.py with the new design and Google lookup added."""
import re
from pathlib import Path

_path = Path(__file__).parent / "original_app.py"
_src = _path.read_text(encoding="utf-8")

def _change(pattern, new):
    global _src
    _src, count = re.subn(pattern, lambda m: new(m), _src, count=1)
    if count != 1:
        raise RuntimeError(f"Could not apply a change to original_app.py: {pattern}")

# New browser tab name
_change(r'page_title="[^\n]*",', lambda m: 'page_title="Data Hunter",')
# Load the design right after the page setup
_change(r'initial_sidebar_state="collapsed"\s*\n\)',
        lambda m: m.group(0) + "\nimport hunter\nhunter.apply_theme()")
# New banner on the login page and the main page
_change(r'st\.markdown\("## [^\n]*The Home of Data"\)\s*\n\s*st\.caption\([^\n]*\)',
        lambda m: "hunter.hero()")
_change(r'st\.title\("[^\n]*The Home of Data"\)\s*\n\s*st\.caption\([^\n]*\)',
        lambda m: "hunter.hero()")
# Google Maps lookup at the bottom
_src += "\n\nhunter.google_panel(query, parse_usa_query, deep_enrich_business)\n"

exec(compile(_src, str(_path), "exec"), globals())
