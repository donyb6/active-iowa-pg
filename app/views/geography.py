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
    

#cities
def _cities(flt):
    c1, c2, c3 = st.columns(3)
    role = ROLE[c1.radio("Location", list(ROLE), horizontal=True, key="cities_role")]
    region = c2.selectbox("Region", REGIONS[role], format_func=REGION_LABELS.get)
    n = c3.slider("Cities to show", 10, 200, 50, step=10)
    df = q.top_cities(role, region, n, flt).copy()
    if df.empty:
        st.info("Nothing to show for this selection.")
        return
    df["City"] = df["city"].map(pretty_city)
    df["State"] = df["state"]
    df["Country"] = df["country"].map(country_name)
    mapped = df.dropna(subset=["lat", "lon"])
    center, zoom = VIEWS[region]
    if not mapped.empty:
        fig = px.scatter_map(
            mapped, lat="lat", lon="lon", size="entities", color="entities",
            hover_name="City", hover_data={"State": True, "Country": True, "entities": ":,",
                                           "lat": False, "lon": False},
            size_max=45, center=center, zoom=zoom, height=620,
            color_continuous_scale=ui.palette()["ramp"])
        ui.show(fig, is_map=True)
    if len(mapped) < len(df):
        st.caption(f"{len(df) - len(mapped)} of these cities have no coordinates and are "
                   f"not on the map.")
    st.dataframe(df[["City", "State", "Country", "entities"]].rename(
        columns={"entities": "Entities"}), hide_index=True, width="stretch")
    

# world
def _world(flt):
    st.caption("Head offices only: registered-agent records have no country.")
    view = st.radio("Map", ["Countries", "US states", "Cities outside Iowa"], horizontal=True)
    if view == "Countries":
        df = q.country_counts(flt).copy()
        if df.empty:
            st.info("Nothing to show for this selection.")
            return
        df["Name"] = df["country"].map(country_name)
        fig = px.choropleth(df, locations="country", color="entities", hover_name="Name",
                            hover_data={"country": False, "entities": ":,"},
                            color_continuous_scale=ui.palette()["ramp"],
                            projection="natural earth")
        ui.show(ui.style_geo(fig), height=560)
        st.caption("Countries other than the US, plus US territories. Entities in Iowa "
                   "and other US states are on the next map.")
    elif view == "US states":
        df = q.state_counts(flt)
        if df.empty:
            st.info("Nothing to show for this selection.")
            return
        fig = px.choropleth(df, locations="state", locationmode="USA-states", scope="usa",
                            color="entities", hover_data={"entities": ":,"},
                            color_continuous_scale=ui.palette()["ramp"])
        ui.show(ui.style_geo(fig), height=560)
        st.caption("US states other than Iowa. Iowa is left off so the other states are "
                   "visible.")
    else:
        countries = q.country_counts(flt)["country"].tolist()
        pick = st.selectbox(
            "Place", ["All", "USA"] + countries,
            format_func=lambda c: {"All": "Everywhere outside Iowa",
                                   "USA": "Other US states"}.get(c, country_name(c)))
        df = q.cities_outside_iowa(None if pick == "All" else pick, 300, flt).copy()
        mapped = df.dropna(subset=["lat", "lon"])
        if mapped.empty:
            st.info("No cities with coordinates for this selection.")
            return
        mapped["City"] = mapped["city"].map(pretty_city)
        mapped["State"] = mapped["state"]
        mapped["Country"] = mapped["country"].map(country_name)
        if pick == "All":
            center, zoom = {"lat": 30.0, "lon": -30.0}, 1.2
        else:
            center = {"lat": float(mapped["lat"].median()), "lon": float(mapped["lon"].median())}
            zoom = 3
        fig = px.scatter_map(
            mapped, lat="lat", lon="lon", size="entities", color="entities",
            hover_name="City", hover_data={"State": True, "Country": True, "entities": ":,",
                                           "lat": False, "lon": False},
            size_max=40, center=center, zoom=zoom, height=620,
            color_continuous_scale=ui.palette()["ramp"])
        ui.show(fig, is_map=True)
        st.caption(f"{len(mapped)} of the top {len(df)} cities have coordinates.")
        

