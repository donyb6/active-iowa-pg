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
        df, center, zoom = q.density_grid(role, flt=flt), IOWA_CENTER, 6
    else:
        df = q.density_grid(role, -90, 90, -180, 180, precision=1, flt=flt)
        center, zoom = {"lat": 39.0, "lon": -98.0}, 2.6
    if df.empty:
        st.info("Nothing to show for this selection.")
        return
    ui.show(ui.density_map(df, "entity_count", center, zoom, 650, radius=8), is_map=True)
    cs = q.coord_status()
    cs = cs[cs["role"] == role_label]
    ok = int(cs.loc[cs["status"] == "OK", "entities"].sum())
    st.caption(f"{ok:,} of {int(cs['entities'].sum()):,} {role_label.lower()}s have usable "
               f"coordinates (all entities, before filters). Cells are about "
               f"{'1' if extent == 'Iowa' else '11'} km across. The colour scale is "
               f"logarithmic, so small towns stay visible next to Des Moines.")
    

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
        

# find an organisation
def _place(r):
    parts = [pretty_city(r["city"])] if r["city"] != "UNKNOWN" else []
    if r["state"] != "UNKNOWN":
        parts.append(r["state"])
    if r["country"] not in ("USA", "UNKNOWN"):
        parts.append(country_name(r["country"]))
    text = ", ".join(parts) or "Location unknown"
    return f"{text} {r['ho_zip']}" if pd.notna(r["ho_zip"]) and parts else text


def _choose(i):
    st.session_state["geo_pick"] = i


def _back():
    st.session_state["geo_pick"] = None


def _org_map(res, sel=None, height=560):
    mapped = res.dropna(subset=["lat", "lon"]).copy()
    if mapped.empty:
        st.info("None of these organizations has usable coordinates.")
        return
    mapped["Name"] = mapped["name"].map(ui.pretty_name)
    mapped["Category"] = mapped["category"].map(pretty_category)
    mapped["City"] = mapped["city"].map(pretty_city)
    if sel is not None and pd.notna(sel["lat"]):
        center, zoom = {"lat": float(sel["lat"]), "lon": float(sel["lon"])}, 10
    else:
        center = {"lat": float(mapped["lat"].median()), "lon": float(mapped["lon"].median())}
        zoom = 6
    fig = px.scatter_map(
        mapped, lat="lat", lon="lon", color="Category",
        color_discrete_map=ui.category_colors(), hover_name="Name",
        hover_data={"Category": True, "City": True, "lat": False, "lon": False},
        center=center, zoom=zoom, height=height)
    if sel is not None and pd.notna(sel["lat"]):
        fig.add_trace(go.Scattermap(
            lat=[sel["lat"]], lon=[sel["lon"]], mode="markers",
            marker=dict(size=18, color=ui.palette()["accent"]),
            hoverinfo="skip", showlegend=False))
    ui.show(fig, is_map=True)


def _org_card(sel):
    with st.container(border=True):
        ui.section_label("Selected organization")
        st.subheader(ui.pretty_name(sel["name"]))
        tag_list = [pretty_category(sel["category"])]
        if sel["domestic_foreign"] in ("DOMESTIC", "FOREIGN"):
            tag_list.append(sel["domestic_foreign"].title())
        st.markdown(ui.tags(tag_list), unsafe_allow_html=True)
        eff = sel["effective_date"]
        agent = sel["agent_name"] if pd.notna(sel["agent_name"]) else "Individual or small agent"
        served = (f"{int(sel['agent_entities']):,} entities" if pd.notna(sel["agent_entities"])
                  else "Fewer than 10 entities")
        ui.facts([
            ("Effective", pd.Timestamp(eff).strftime("%d %b %Y") if pd.notna(eff) else "Unknown"),
            ("Head office", _place(sel)),
            ("Registered agent", agent),
            ("Agent serves", served),
        ])
        notes = []
        if sel["ho_city_corrected"]:
            notes.append("City standardized")
        notes.append("On the map" if pd.notna(sel["lat"]) else "No usable coordinates")
        ui.section_label("Data notes")
        st.markdown(ui.tags(notes), unsafe_allow_html=True)


def _find(flt):
    term = st.text_input("Search by organization name", key="geo_search",
                         placeholder="Type at least three letters").strip()
    if len(term) < 3:
        st.session_state["geo_pick"] = None
        st.info("Type at least three letters to search.")
        return
    res = q.search_entities(term, flt).reset_index(drop=True)
    if res.empty:
        st.session_state["geo_pick"] = None
        st.warning("No organizations match that search with the current filters.")
        return

    sig = (term, flt)
    if st.session_state.get("geo_sig") != sig:
        st.session_state["geo_sig"] = sig
        st.session_state["geo_pick"] = None
    pick = st.session_state.get("geo_pick")
    if pick is not None and not 0 <= pick < len(res):
        pick = None

    if pick is None:
        left, right = st.columns([1, 2], gap="medium")
        with left:
            more = " (refine the search to narrow it)" if len(res) == 25 else ""
            st.caption(f"{len(res)} matches{more}. Select one to see it on the map.")
            with st.container(height=min(520, 56 * len(res) + 24), border=True):
                for i, r in res.iterrows():
                    st.button(f"{ui.pretty_name(r['name'])} · {pretty_city(r['city'])}",
                              key=f"geo_pick_{i}", on_click=_choose, args=(i,),
                              width="stretch")
        with right:
            _org_map(res)
    else:
        sel = res.iloc[pick]
        st.button("← Back to results", key="geo_back", on_click=_back)
        mid, card = st.columns([3, 1.1], gap="medium")
        with mid:
            _org_map(res, sel, height=620)
        with card:
            _org_card(sel)