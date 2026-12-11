import os
import sys
import base64

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

st.set_page_config(page_title="Iowa Business Atlas", page_icon=":material/map:",
                   layout="wide", initial_sidebar_state="expanded")

from pathlib import Path
from app import queries as q
from app import ui
from app.views import geography, overview

ui.inject_css()

# About me
AVATAR_URL = "data:image/jpeg;base64," + base64.b64encode(
    (Path(__file__).parent.parent / "img" / "avatar.jpg").read_bytes()).decode()

st.markdown("""
<style>
.st-key-about_me {
    position: fixed;
    bottom: 1.25rem;
    right: 1.25rem;
    z-index: 1000;
    width: auto;
}
.st-key-about_me button {
    width: 3.6rem;
    height: 3.6rem;
    padding: 0;
    border-radius: 50%;
    border: 2px solid rgba(255, 255, 255, 0.85);
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.4);
    background-image: url("__AVATAR__");
    background-size: cover;
    background-position: center;
    color: transparent;
}
.st-key-about_me button [data-testid="stIconMaterial"] {
    display: none;
}
</style>
""".replace("__AVATAR__", AVATAR_URL), unsafe_allow_html=True)

with st.container(key="about_me"):
    with st.popover("About me"):
        st.markdown("### Hello, I'm Desmond Boako Obeng!")
        st.write(
            "I enjoy data engineering and turning raw information into useful insights. "
            "Outside of data work, I am interested in networking and computer hardware. "
            "Iowa Business Atlas is the final stage of a data pipeline I built from the ground up: "
            "bronze, silver and gold layers in PostgreSQL, followed by this Streamlit app on Neon."
        )
        st.markdown(
            "[GitHub](https://github.com/donyb6) · "
            "[obengdboako@gmail.com](mailto:obengdboako@gmail.com) "
        )
        st.caption("FBI Crime Data Explorer")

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
    st.divider()
    ui.section_label("Map style")
    st.segmented_control("Map style", ["Auto", "Light", "Dark"], default="Auto",
                         key="map_mode", label_visibility="collapsed")
    st.caption(f"Auto currently detects: {ui.detected_theme() or 'nothing'}")
    st.caption("Only entities that are active today are included, so earlier years are "
               "undercounted.")

current.run()