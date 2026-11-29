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
        

#density
def _density(flt):
    c1, c2 = st.columns(2)
    role_label = c1.radio("Location", list(ROLE), horizontal=True, key="density_role")
    role = ROLE[role_label]
    extent = c2.radio("Extent", ["Iowa", "Everywhere"], horizontal=True)
    if extent == "Iowa":
        df = q.density_grid(role, flt=flt)
        center, zoom = IOWA_CENTER, 6
    else:
        df = q.density_grid(role, -90, 90, -180, 180, precision=1, flt=flt)
        center, zoom = {"lat": 39.0, "lon": -98.0}, 2.6
    if df.empty:
        st.info("Nothing to show for this selection.")
        return
    cap = max(float(df["entity_count"].quantile(0.99)), 1.0)
    fig = px.density_map(df, lat="lat", lon="lon", z="entity_count", radius=8,
                         center=center, zoom=zoom, range_color=(0, cap),
                         color_continuous_scale=ui.palette()["ramp"], height=650)
    fig.update_layout(coloraxis_colorbar_title="Entities per cell")
    ui.show(fig, is_map=True)
    cs = q.coord_status()
    cs = cs[cs["role"] == role_label]
    ok = int(cs.loc[cs["status"] == "OK", "entities"].sum())
    st.caption(f"{ok:,} of {int(cs['entities'].sum()):,} {role_label.lower()}s have usable "
               f"coordinates (all entities, before filters). Cells are about "
               f"{'1' if extent == 'Iowa' else '11'} km across, and the colour scale stops "
               f"at the 99th percentile so big cities don't wash out the rest.")
    

