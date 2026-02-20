from __future__ import annotations

from pathlib import Path
import re

import streamlit as st


PAGES_DIR = Path(__file__).parent / "pages"


def _title_from_path(path: Path) -> str:
    name = path.stem
    name = re.sub(r"^\d+_", "", name)
    name = name.replace("City_-_", "")
    name = name.replace("_", " ")
    name = name.replace("-", " ")
    name = " ".join(name.split())
    return name


overview_path = PAGES_DIR / "00_Overview.py"
city_paths = sorted(PAGES_DIR.glob("*_City_-_*.py"))

pages = {
    "": [
        st.Page(
            str(overview_path),
            title="Overview",
            icon="📊",
            default=True,
        )
    ],
    "Cities": [
        st.Page(
            str(path),
            title=_title_from_path(path),
            icon="📍",
        )
        for path in city_paths
    ],
}

nav = st.navigation(pages, position="top")
nav.run()
