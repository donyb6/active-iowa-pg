import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app import queries as q
from app import ui
from app.filters import current_filters
from app.ui import REGION_LABELS, country_name, pretty_category, pretty_city

IOWA_CENTER = {"lat": 41.9, "lon": -93.4}
ROLE = {"Head office": "HEAD_OFFICE", "Registered agent": "REGISTERED_AGENT"}
VIEWS = {
    "IOWA": (IOWA_CENTER, 6),
    "OTHER US STATE": ({"lat": 38.5, "lon": -96.0}, 3),
    "INTERNATIONAL": ({"lat": 30.0, "lon": 0.0}, 1),
    "US TERRITORY": ({"lat": 18.2, "lon": -66.0}, 5),
}
REGIONS = {
    "HEAD_OFFICE": ["IOWA", "OTHER US STATE", "INTERNATIONAL", "US TERRITORY"],
    "REGISTERED_AGENT": ["IOWA", "OTHER US STATE"],
}

   
def geography_page():
    flt = current_filters(st.session_state)
    meta = q.app_meta().iloc[0]
    ui.page_header("Where entities are based", "Geography", ui.freshness(meta["refreshed_at"]))
    ui.filter_note(flt)

    mode = st.segmented_control(
        "View", ["Density", "Cities", "World", "Find an organization"],
        default="Density", key="geo_mode", label_visibility="collapsed") or "Density"
    if mode == "Density":
        _density(flt)
    elif mode == "Cities":
        _cities(flt)
    elif mode == "World":
        _world(flt)
    else:
        _find(flt)