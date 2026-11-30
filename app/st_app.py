import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

st.set_page_config(page_title="Iowa Business Atlas", page_icon="📊",
                   layout="wide", initial_sidebar_state="expanded")

from app import queries as q
from app import ui
from app.views import geography, overview

ui.inject_css()

pages = [
    st.Page(overview.overview_page, title="Overview", icon=":material/dashboard:", default=True),
    st.Page(geography.geography_page, title="Geography", icon=":material/public:",
            url_path="geography"),
]
current = st.navigation(pages, position="hidden")

meta = q.app_meta().iloc[0]
year_min, year_max = int(meta["year_min"]), int(meta["year_max"])