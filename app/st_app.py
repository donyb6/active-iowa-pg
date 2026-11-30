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

with st.sidebar:
    ui.sidebar_identity(meta["total_entities"])
    for page in pages:
        st.page_link(page)
    st.divider()
    ui.section_label("Filters")
    st.multiselect("Category", q.category_share()["category"].tolist(),
                   format_func=ui.pretty_category, key="f_categories",
                   placeholder="All categories")
    st.pills("Domestic or foreign", ["DOMESTIC", "FOREIGN", "N/A"], selection_mode="multi",
             format_func=str.title, key="f_dom")
    st.session_state["_year_bounds"] = (year_min, year_max)
    st.slider("Effective years", year_min, year_max, (year_min, year_max), key="f_years")
    st.caption("Only entities that are active today are included, so earlier years are "
               "undercounted.")

current.run()